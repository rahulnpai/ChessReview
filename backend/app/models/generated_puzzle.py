"""GeneratedPuzzle model — tactics extracted from analysed games.

A puzzle is a position (``fen``) plus the engine's solution line. It optionally
references the source game and the critical move it was mined from.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IntPKMixin, TimestampMixin
from app.models.enums import PuzzleSource

if TYPE_CHECKING:
    from app.models.game import Game
    from app.models.move import Move


class GeneratedPuzzle(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "generated_puzzles"

    game_id: Mapped[int | None] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=True
    )
    move_id: Mapped[int | None] = mapped_column(
        ForeignKey("moves.id", ondelete="SET NULL"), nullable=True
    )

    fen: Mapped[str] = mapped_column(String(120), nullable=False)
    side_to_move: Mapped[str] = mapped_column(String(5), nullable=False)  # white | black
    solution_uci: Mapped[list[str]] = mapped_column(JSON, nullable=False)  # PV solution
    solution_san: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)  # readable PV
    themes: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)  # fork, pin, ...
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)  # difficulty estimate
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)  # why this is the answer
    source: Mapped[str] = mapped_column(
        String(30), nullable=False, default=PuzzleSource.generated.value
    )

    game: Mapped[Game | None] = relationship(back_populates="puzzles")
    move: Mapped[Move | None] = relationship(back_populates="puzzles")

    __table_args__ = (
        # Avoid duplicate puzzles mined from the same position in a game.
        UniqueConstraint("game_id", "fen", name="uq_generated_puzzles_game_fen"),
        Index("ix_generated_puzzles_game_id", "game_id"),
        Index("ix_generated_puzzles_rating", "rating"),
    )
