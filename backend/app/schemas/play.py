"""Schemas for the Play-vs-Computer feature."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.services.engine.strength import SUPPORTED_ELOS


class PlayMoveRequest(BaseModel):
    """Ask the engine for its reply in a given position."""

    fen: str = Field(min_length=10, description="Position the engine must move in")
    elo: int = Field(description="Target playing strength (snapped to a supported rung)")


class PlayMoveResponse(BaseModel):
    """The engine's chosen move and the resulting position."""

    uci: str
    san: str | None = None
    fen_after: str
    eval_cp: int | None = None  # White POV centipawns, position before the move
    mate: int | None = None  # White POV mate distance, if any
    is_human: bool  # picked by the human-like sampler (Elo <= 1200)
    depth: int
    elo: int  # the (possibly snapped) Elo actually used


class SaveGameRequest(BaseModel):
    """Persist a completed/ongoing played game from its PGN."""

    pgn: str = Field(min_length=1, description="PGN of the played game (with headers)")


class SaveGameResponse(BaseModel):
    game_id: int
    duplicate: bool  # True if an identical game was already stored


class SupportedElos(BaseModel):
    elos: list[int] = Field(default_factory=lambda: list(SUPPORTED_ELOS))
