"""Coach (LLM) endpoint schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Level = Literal["beginner", "intermediate", "advanced"]
Side = Literal["white", "black"]
Phase = Literal["opening", "middlegame", "endgame"]


class ExplainRequest(BaseModel):
    analysis_id: int
    ply: int = Field(ge=1)
    level: Level = "intermediate"
    model: str | None = None
    stream: bool = False


class SideCoachRequest(BaseModel):
    """Strengths / weaknesses for one side."""

    analysis_id: int
    side: Side
    level: Level = "intermediate"
    model: str | None = None
    stream: bool = False


class AdviceRequest(BaseModel):
    analysis_id: int
    side: Side
    phase: Phase
    level: Level = "intermediate"
    model: str | None = None
    stream: bool = False


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    game_id: int | None = None
    ply: int | None = None
    level: Level = "intermediate"
    model: str | None = None


class CoachResponse(BaseModel):
    text: str
    model: str
    cached: bool = False
    tokens: int | None = None


class PullRequest(BaseModel):
    model: str
