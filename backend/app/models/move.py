"""Move model — one half-move (ply) with its engine evaluation merged in.

Each row stores both the *played* move (SAN/UCI, positions, clock) and the
*engine verdict* for that move (eval, best line, cp-loss, classification).
The evaluation columns are null until the game's analysis fills them in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IntPKMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.analysis import Analysis
    from app.models.game import Game
    from app.models.generated_puzzle import GeneratedPuzzle


class Move(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "moves"

    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=False
    )
    # Provenance of the evaluation; nulled if the analysis is deleted/re-run.
    analysis_id: Mapped[int | None] = mapped_column(
        ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True
    )

    ply: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based half-move
    move_number: Mapped[int] = mapped_column(Integer, nullable=False)  # full-move number
    side: Mapped[str] = mapped_column(String(5), nullable=False)  # white | black

    # Played move.
    san: Mapped[str] = mapped_column(String(10), nullable=False)
    uci: Mapped[str] = mapped_column(String(6), nullable=False)
    fen_before: Mapped[str] = mapped_column(String(120), nullable=False)
    fen_after: Mapped[str] = mapped_column(String(120), nullable=False)
    clock_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Engine evaluation (White's point of view, centipawns).
    eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mate_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    best_move_uci: Mapped[str | None] = mapped_column(String(6), nullable=True)
    best_line: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    played_eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cp_loss: Mapped[int | None] = mapped_column(Integer, nullable=True)
    win_prob_before: Mapped[float | None] = mapped_column(Float, nullable=True)
    win_prob_after: Mapped[float | None] = mapped_column(Float, nullable=True)

    classification: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_book: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    motifs: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)  # tactical motifs

    # ── Relationships ────────────────────────────────────────────
    game: Mapped[Game] = relationship(back_populates="moves")
    analysis: Mapped[Analysis | None] = relationship(back_populates="moves")
    puzzles: Mapped[list[GeneratedPuzzle]] = relationship(back_populates="move")

    __table_args__ = (
        UniqueConstraint("game_id", "ply", name="uq_moves_game_id_ply"),
        CheckConstraint("side IN ('white', 'black')", name="side_valid"),
        Index("ix_moves_game_id_ply", "game_id", "ply"),
        Index("ix_moves_analysis_id", "analysis_id"),
        Index("ix_moves_classification", "classification"),
    )
