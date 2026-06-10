"""Serialisable evaluation result models.

All scores are normalised to **White's point of view** (positive = good for
White) so that stored values are comparable across positions regardless of
whose turn it is. The raw UCI score (side-to-move relative) is converted once,
in the UCI driver, before these objects are constructed.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

# Centipawn value assigned to a forced mate when a single number is needed
# (e.g. for cp-loss arithmetic). Distance is subtracted so faster mates rank
# higher: mate in 1 => 99999, mate in 5 => 99995.
MATE_SCORE = 100_000


class Score(BaseModel):
    """An evaluation: either a centipawn value or a mate distance (White POV)."""

    cp: int | None = None
    mate: int | None = None  # +N => White mates in N; -N => Black mates in N

    @property
    def is_mate(self) -> bool:
        return self.mate is not None

    def to_cp(self, mate_score: int = MATE_SCORE) -> int:
        """Collapse to a single signed centipawn number for comparisons."""
        if self.cp is not None:
            return self.cp
        if self.mate is not None:
            if self.mate > 0:
                return mate_score - self.mate
            return -mate_score - self.mate
        return 0

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        if self.mate is not None:
            return f"#{self.mate}"
        return f"{(self.cp or 0) / 100:+.2f}"


class PvLine(BaseModel):
    """One MultiPV line: a candidate move and its principal variation."""

    rank: int  # 1 = engine's best line
    move_uci: str
    move_san: str | None = None
    score: Score
    pv: list[str] = Field(default_factory=list)  # UCI moves, move_uci first


class PositionEval(BaseModel):
    """Full evaluation of a single position."""

    fen: str
    depth: int
    multipv: int
    side_to_move: str  # "white" | "black"
    engine: str | None = None

    score: Score  # == lines[0].score (best line), White POV
    best_move_uci: str | None = None
    best_move_san: str | None = None
    lines: list[PvLine] = Field(default_factory=list)

    nodes: int | None = None
    nps: int | None = None
    time_ms: int | None = None

    def top(self, n: int = 3) -> list[PvLine]:
        """Top-N candidate lines (default the top 3 moves)."""
        return self.lines[:n]


class ChosenMove(BaseModel):
    """A move selected by the opponent engine for a live game (Play vs Computer)."""

    uci: str
    san: str | None = None
    fen_after: str
    score: Score  # White POV, of the position before the move
    is_human: bool  # True if picked by the human-like sampler (Elo <= 1200)
    depth: int
    elo: int


class MoveEval(BaseModel):
    """Evaluation of a specific *played* move against the engine's best."""

    fen_before: str
    played_uci: str
    played_san: str | None = None
    depth: int

    # The engine's recommendation in the starting position.
    best_move_uci: str | None = None
    best_move_san: str | None = None
    best_score: Score
    best_line: list[str] = Field(default_factory=list)
    lines: list[PvLine] = Field(default_factory=list)  # top 3 of the position

    # The played move's resulting evaluation.
    played_score: Score
    cp_loss: int  # centipawns lost vs. best, from the mover's POV (>= 0)
    is_best: bool = False
    is_mate: bool = False
    mate_in: int | None = None  # mate distance after the played move (White POV)
