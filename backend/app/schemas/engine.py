"""Engine endpoint request schemas (responses reuse the engine result models)."""

from __future__ import annotations

import chess
from pydantic import BaseModel, Field, field_validator


class EvaluateRequest(BaseModel):
    """Evaluate an arbitrary position."""

    fen: str = Field(description="Position in Forsyth-Edwards Notation")
    depth: int | None = Field(default=None, ge=1, le=60)
    multipv: int | None = Field(default=None, ge=1, le=10)

    @field_validator("fen")
    @classmethod
    def _valid_fen(cls, v: str) -> str:
        try:
            chess.Board(v)
        except ValueError as exc:
            raise ValueError(f"invalid FEN: {exc}") from exc
        return v


class EvaluateMoveRequest(EvaluateRequest):
    """Evaluate a specific played move from a position."""

    move: str = Field(description="Played move in UCI (e.g. e2e4)")

    @field_validator("move")
    @classmethod
    def _valid_uci(cls, v: str) -> str:
        try:
            chess.Move.from_uci(v)
        except ValueError as exc:
            raise ValueError(f"invalid UCI move: {exc}") from exc
        return v
