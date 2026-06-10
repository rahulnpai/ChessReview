"""Analysis endpoint schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeRequest(BaseModel):
    depth: int | None = Field(default=None, ge=1, le=60)
    multipv: int | None = Field(default=None, ge=1, le=10)
    threads: int | None = Field(default=None, ge=1, le=64)


class AnalysisOut(BaseModel):
    """Analysis status + aggregate summary."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    game_id: int
    status: str
    progress: float
    depth: int
    multipv: int
    engine_version: str | None = None
    white_accuracy: float | None = None
    black_accuracy: float | None = None
    white_acpl: int | None = None
    black_acpl: int | None = None
    class_counts: dict | None = None
    error_msg: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class StartAnalysisResponse(BaseModel):
    analysis: AnalysisOut
    queued: bool  # False if a cached completed analysis was returned


class MoveEvalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ply: int
    side: str
    san: str
    uci: str
    fen_before: str
    fen_after: str
    eval_cp: int | None = None
    mate_in: int | None = None
    best_move_uci: str | None = None
    best_line: list[str] | None = None
    cp_loss: int | None = None
    win_prob_before: float | None = None
    win_prob_after: float | None = None
    classification: str | None = None
    is_book: bool = False
    motifs: list[str] | None = None


class AnalysisMovesResponse(BaseModel):
    analysis_id: int
    moves: list[MoveEvalOut]
