"""Game library endpoints: list / get / delete / import (paste + upload).

Import supports two transports that share one service:
  * ``POST /games/import``        — JSON body with a pasted PGN string.
  * ``POST /games/import/upload`` — multipart upload of one or more PGN files
                                    (drag-and-drop / batch).
Both accept payloads containing many games and return a per-game summary.
"""

from __future__ import annotations

from fastapi import APIRouter, File, Query, Response, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select

from app.core.deps import DBSession
from app.core.errors import NotFoundError, ValidationAppError
from app.core.logging import get_logger
from app.models.game import Game
from app.schemas.common import Page, PageMeta
from app.schemas.game import (
    GameDetail,
    GameSummary,
    ImportRequest,
    ImportResponse,
)
from app.services.pgn import import_pgn
from app.services.pgn.parser import PgnParseError

logger = get_logger(__name__)
router = APIRouter()

# Reject absurdly large uploads early (10 MB ≈ tens of thousands of games).
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.get("", response_model=Page[GameSummary], summary="List games")
def list_games(
    db: DBSession,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Page[GameSummary]:
    total = db.scalar(select(func.count()).select_from(Game)) or 0
    rows = db.scalars(
        select(Game).order_by(Game.imported_at.desc()).limit(limit).offset(offset)
    ).all()
    return Page[GameSummary](
        items=[GameSummary.model_validate(g) for g in rows],
        meta=PageMeta(total=total, limit=limit, offset=offset),
    )


@router.get("/{game_id}", response_model=GameDetail, summary="Get a game with moves")
def get_game(game_id: int, db: DBSession) -> GameDetail:
    game = db.get(Game, game_id)
    if game is None:
        raise NotFoundError(f"game {game_id} not found")
    return GameDetail.model_validate(game)


@router.get(
    "/{game_id}/pgn",
    response_class=PlainTextResponse,
    summary="Export a game as a downloadable PGN file",
)
def export_game_pgn(game_id: int, db: DBSession) -> PlainTextResponse:
    game = db.get(Game, game_id)
    if game is None:
        raise NotFoundError(f"game {game_id} not found")
    return PlainTextResponse(
        game.pgn_raw,
        media_type="application/x-chess-pgn",
        headers={"Content-Disposition": f'attachment; filename="game-{game_id}.pgn"'},
    )


@router.delete(
    "/{game_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a game (cascades analysis)",
)
def delete_game(game_id: int, db: DBSession) -> Response:
    game = db.get(Game, game_id)
    if game is None:
        raise NotFoundError(f"game {game_id} not found")
    db.delete(game)
    db.commit()  # commit in-request: the get_db teardown commit runs post-response
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/import",
    response_model=ImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import games from a pasted PGN string",
)
def import_games(payload: ImportRequest, db: DBSession) -> ImportResponse:
    try:
        summary = import_pgn(db, payload.pgn, source=payload.source)
    except PgnParseError as exc:
        raise ValidationAppError(str(exc)) from exc
    db.commit()  # ensure the games are durable before we return their ids
    return ImportResponse.model_validate(summary)


@router.post(
    "/import/upload",
    response_model=ImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import games from one or more uploaded PGN files (batch)",
)
async def import_upload(
    db: DBSession,
    files: list[UploadFile] = File(..., description="One or more .pgn/.txt files"),
) -> ImportResponse:
    if not files:
        raise ValidationAppError("no files uploaded")

    # Concatenate file contents into a single payload; PGN games are
    # whitespace-separated so this is safe and lets one batch span files.
    chunks: list[str] = []
    total_bytes = 0
    for f in files:
        raw = await f.read()
        total_bytes += len(raw)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise ValidationAppError(
                f"upload exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit"
            )
        # PGN is ASCII/Latin-1/UTF-8 in practice; decode leniently.
        chunks.append(raw.decode("utf-8", errors="replace"))

    payload = "\n\n".join(chunks)
    try:
        summary = import_pgn(db, payload, source="upload")
    except PgnParseError as exc:
        raise ValidationAppError(str(exc)) from exc
    db.commit()  # ensure the games are durable before we return their ids
    return ImportResponse.model_validate(summary)
