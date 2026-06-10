"""Game-related schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GameSummary(BaseModel):
    """Library list-row view of a game."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    white_name: str | None = None
    black_name: str | None = None
    white_rating: int | None = None
    black_rating: int | None = None
    event: str | None = None
    date_played: str | None = None
    result: str | None = None
    eco: str | None = None
    opening_name: str | None = None
    time_control: str | None = None
    source: str | None = None
    ply_count: int
    imported_at: datetime


class MoveOut(BaseModel):
    """A played move plus its engine evaluation (eval fields null until analysed)."""

    model_config = ConfigDict(from_attributes=True)

    ply: int
    move_number: int
    side: str
    san: str
    uci: str
    fen_before: str
    fen_after: str
    clock_ms: int | None = None
    eval_cp: int | None = None
    mate_in: int | None = None
    best_move_uci: str | None = None
    cp_loss: int | None = None
    classification: str | None = None
    is_book: bool = False


class GameDetail(GameSummary):
    """Full game view including the move list."""

    site: str | None = None
    round: str | None = None
    time_control: str | None = None
    pgn_raw: str
    moves: list[MoveOut] = Field(default_factory=list)


class ImportRequest(BaseModel):
    """Import games from a raw PGN payload (may contain multiple games)."""

    pgn: str = Field(min_length=1, description="Raw PGN text (one or more games)")
    source: str = Field(default="import", max_length=30)


class ImportItem(BaseModel):
    """Per-game outcome within an import batch."""

    model_config = ConfigDict(from_attributes=True)

    index: int
    status: Literal["imported", "duplicate", "error"]
    game_id: int | None = None
    white: str | None = None
    black: str | None = None
    result: str | None = None
    message: str | None = None


class ImportResponse(BaseModel):
    """Summary of a (possibly batch) import."""

    model_config = ConfigDict(from_attributes=True)

    imported: int
    duplicates: int
    failed: int
    game_ids: list[int]
    items: list[ImportItem]
