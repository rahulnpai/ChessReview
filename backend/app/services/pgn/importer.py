"""Persist parsed PGN games into the database.

Maps :class:`ParsedGame`/:class:`ParsedMove` onto the ``Game``/``Move`` ORM
models, de-duplicating against ``games.pgn_hash``. The function is transaction
agnostic: it flushes (to obtain ids) but leaves the final commit to the caller
(the request-scoped session in ``deps.get_db`` commits on success).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.game import Game
from app.models.move import Move
from app.services.pgn.parser import ParsedGame, parse_pgn

logger = get_logger(__name__)

ItemStatus = Literal["imported", "duplicate", "error"]


@dataclass
class ImportItem:
    index: int
    status: ItemStatus
    game_id: int | None = None
    white: str | None = None
    black: str | None = None
    result: str | None = None
    message: str | None = None


@dataclass
class ImportSummary:
    imported: int
    duplicates: int
    failed: int
    game_ids: list[int]
    items: list[ImportItem]


def _to_game(pg: ParsedGame, source: str) -> Game:
    game = Game(
        white_name=pg.white_name,
        black_name=pg.black_name,
        white_rating=pg.white_rating,
        black_rating=pg.black_rating,
        white_title=pg.white_title,
        black_title=pg.black_title,
        event=pg.event,
        site=pg.site,
        round=pg.round,
        date_played=pg.date_played,
        result=pg.result,
        time_control=pg.time_control,
        eco=pg.eco,
        opening_name=pg.opening_name,
        ply_count=pg.ply_count,
        pgn_raw=pg.pgn_raw,
        pgn_hash=pg.pgn_hash,
        source=source,
    )
    game.moves = [
        Move(
            ply=m.ply,
            move_number=m.move_number,
            side=m.side,
            san=m.san,
            uci=m.uci,
            fen_before=m.fen_before,
            fen_after=m.fen_after,
            clock_ms=m.clock_ms,
        )
        for m in pg.moves
    ]
    return game


def import_pgn(db: Session, text: str, source: str = "import") -> ImportSummary:
    """Parse and persist a PGN payload (one or many games).

    De-duplicates within the batch and against existing rows via ``pgn_hash``.
    Raises :class:`PgnParseError` only if the payload contains no games.
    """
    parsed_games, parse_errors = parse_pgn(text)

    items: list[ImportItem] = []
    game_ids: list[int] = []
    imported = duplicates = failed = 0

    # Surface parse-level failures first, preserving their batch position.
    for err in parse_errors:
        failed += 1
        items.append(
            ImportItem(
                index=err.index,
                status="error",
                white=err.white,
                black=err.black,
                message=err.message,
            )
        )

    seen_hashes: set[str] = set()
    for idx, pg in enumerate(parsed_games):
        # Dedup within this batch...
        if pg.pgn_hash in seen_hashes:
            duplicates += 1
            items.append(
                ImportItem(
                    index=idx,
                    status="duplicate",
                    white=pg.white_name,
                    black=pg.black_name,
                    result=pg.result,
                    message="duplicate within batch",
                )
            )
            continue
        # ...and against the database.
        existing = db.scalar(select(Game.id).where(Game.pgn_hash == pg.pgn_hash))
        if existing is not None:
            duplicates += 1
            items.append(
                ImportItem(
                    index=idx,
                    status="duplicate",
                    game_id=existing,
                    white=pg.white_name,
                    black=pg.black_name,
                    result=pg.result,
                    message="already imported",
                )
            )
            continue

        seen_hashes.add(pg.pgn_hash)
        game = _to_game(pg, source)
        db.add(game)
        db.flush()  # assign game.id without committing
        imported += 1
        game_ids.append(game.id)
        items.append(
            ImportItem(
                index=idx,
                status="imported",
                game_id=game.id,
                white=pg.white_name,
                black=pg.black_name,
                result=pg.result,
            )
        )

    logger.info(
        "PGN import: %d imported, %d duplicates, %d failed",
        imported,
        duplicates,
        failed,
    )
    return ImportSummary(
        imported=imported,
        duplicates=duplicates,
        failed=failed,
        game_ids=game_ids,
        items=items,
    )
