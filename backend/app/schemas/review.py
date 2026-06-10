"""Puzzle and review-report schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PuzzleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    game_id: int | None = None
    move_id: int | None = None
    fen: str
    side_to_move: str
    solution_uci: list[str]
    solution_san: list[str] | None = None
    themes: list[str] | None = None
    rating: int | None = None
    explanation: str | None = None


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    game_id: int
    kind: str
    title: str | None = None
    content_md: str
    model: str
    created_at: datetime


class GenerateReviewResponse(BaseModel):
    puzzles: int
    reports: int
    puzzle_ids: list[int]
    report_ids: list[int]
