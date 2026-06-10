"""Shared enumerations stored as strings in the database.

Stored as ``String`` columns (not native SQLite enums) so values are portable
and migrations stay simple; validity is enforced by CHECK constraints where it
matters and by Pydantic at the API boundary.
"""

from __future__ import annotations

import enum


class Color(str, enum.Enum):
    white = "white"
    black = "black"


class AnalysisStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class MoveClassification(str, enum.Enum):
    brilliant = "brilliant"
    great = "great"
    best = "best"
    excellent = "excellent"
    good = "good"
    book = "book"
    inaccuracy = "inaccuracy"
    mistake = "mistake"
    miss = "miss"
    blunder = "blunder"


class ReportKind(str, enum.Enum):
    game_summary = "game_summary"
    opening_report = "opening_report"
    move_explanation = "move_explanation"
    coaching = "coaching"
    # Review report kinds.
    white_summary = "white_summary"
    black_summary = "black_summary"
    accuracy_report = "accuracy_report"
    mistake_report = "mistake_report"
    improvement_report = "improvement_report"
    # LLM coaching kinds.
    strengths = "strengths"
    weaknesses = "weaknesses"
    opening_advice = "opening_advice"
    middlegame_advice = "middlegame_advice"
    endgame_advice = "endgame_advice"


class PuzzleSource(str, enum.Enum):
    generated = "generated"
    imported = "imported"
