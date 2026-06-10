"""Play-vs-Computer endpoints.

The live game runs client-side (the browser owns the board, clocks and rules
via chess.js); the backend provides two services:

  * ``POST /play/move``   — the engine's reply at a chosen Elo (with human-like
                            weakening below 1320, where ``UCI_Elo`` can't reach).
  * ``POST /play/games``  — persist a finished game (reuses the PGN import
                            pipeline with ``source="vs_computer"``; idempotent
                            on the canonical PGN hash).
  * ``GET  /play/games``  — match history (the stored ``vs_computer`` games).
"""

from __future__ import annotations

import chess
from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.core.deps import DBSession, EngineServiceDep
from app.core.errors import ValidationAppError
from app.core.logging import get_logger
from app.models.game import Game
from app.schemas.common import Page, PageMeta
from app.schemas.game import GameSummary
from app.schemas.play import (
    PlayMoveRequest,
    PlayMoveResponse,
    SaveGameRequest,
    SaveGameResponse,
    SupportedElos,
)
from app.services.engine.strength import nearest_supported_elo
from app.services.pgn.parser import PgnParseError, parse_pgn

logger = get_logger(__name__)
router = APIRouter()

PLAY_SOURCE = "vs_computer"


@router.get("/elos", response_model=SupportedElos, summary="Supported engine Elo rungs")
def supported_elos() -> SupportedElos:
    return SupportedElos()


@router.post("/move", response_model=PlayMoveResponse, summary="Engine reply at a target Elo")
async def play_move(payload: PlayMoveRequest, engine: EngineServiceDep) -> PlayMoveResponse:
    try:
        board = chess.Board(payload.fen)
    except ValueError as exc:
        raise ValidationAppError(f"invalid FEN: {exc}") from exc
    if board.is_game_over():
        raise ValidationAppError("position is already terminal — no move to make")

    elo = nearest_supported_elo(payload.elo)
    chosen = await engine.play_move(payload.fen, elo)
    return PlayMoveResponse(
        uci=chosen.uci,
        san=chosen.san,
        fen_after=chosen.fen_after,
        eval_cp=chosen.score.cp,
        mate=chosen.score.mate,
        is_human=chosen.is_human,
        depth=chosen.depth,
        elo=chosen.elo,
    )


@router.post("/games", response_model=SaveGameResponse, summary="Save a played game")
def save_game(payload: SaveGameRequest, db: DBSession) -> SaveGameResponse:
    try:
        parsed, _errors = parse_pgn(payload.pgn)
    except PgnParseError as exc:
        raise ValidationAppError(str(exc)) from exc
    if not parsed:
        raise ValidationAppError("no game found in PGN")

    pgn_hash = parsed[0].pgn_hash
    existing = db.scalar(select(Game).where(Game.pgn_hash == pgn_hash))
    if existing is not None:
        return SaveGameResponse(game_id=existing.id, duplicate=True)

    # Reuse the import pipeline (parse → Game + Move rows + opening detection).
    from app.services.pgn import import_pgn

    summary = import_pgn(db, payload.pgn, source=PLAY_SOURCE)
    db.commit()  # durable before we hand back the id
    game_id = (
        summary.game_ids[0]
        if summary.game_ids
        else db.scalar(select(Game.id).where(Game.pgn_hash == pgn_hash))
    )
    if game_id is None:
        raise ValidationAppError("failed to persist game")
    return SaveGameResponse(game_id=game_id, duplicate=False)


@router.get("/games", response_model=Page[GameSummary], summary="Match history (vs computer)")
def list_played_games(
    db: DBSession,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Page[GameSummary]:
    where = Game.source == PLAY_SOURCE
    total = db.scalar(select(func.count()).select_from(Game).where(where)) or 0
    rows = db.scalars(
        select(Game)
        .where(where)
        .order_by(Game.imported_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return Page[GameSummary](
        items=[GameSummary.model_validate(g) for g in rows],
        meta=PageMeta(total=total, limit=limit, offset=offset),
    )
