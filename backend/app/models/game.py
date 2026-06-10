"""Game model — one chess game: raw PGN, parsed metadata, embedded players.

Player names/ratings are embedded directly (no separate players table) since
this is a single-user, import-driven library. ``pgn_hash`` enforces import
de-duplication via a unique constraint.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IntPKMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.analysis import Analysis
    from app.models.generated_puzzle import GeneratedPuzzle
    from app.models.generated_report import GeneratedReport
    from app.models.move import Move
    from app.models.opening import Opening


class Game(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "games"

    # Embedded player info (PGN seven-tag roster).
    white_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    black_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    white_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    black_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    white_title: Mapped[str | None] = mapped_column(String(10), nullable=True)
    black_title: Mapped[str | None] = mapped_column(String(10), nullable=True)

    event: Mapped[str | None] = mapped_column(String(255), nullable=True)
    site: Mapped[str | None] = mapped_column(String(255), nullable=True)
    round: Mapped[str | None] = mapped_column(String(50), nullable=True)
    date_played: Mapped[str | None] = mapped_column(String(20), nullable=True)
    result: Mapped[str | None] = mapped_column(String(10), nullable=True)
    time_control: Mapped[str | None] = mapped_column(String(50), nullable=True)

    eco: Mapped[str | None] = mapped_column(String(3), nullable=True)
    opening_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    opening_id: Mapped[int | None] = mapped_column(
        ForeignKey("openings.id", ondelete="SET NULL"), nullable=True
    )

    ply_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pgn_raw: Mapped[str] = mapped_column(Text, nullable=False)
    pgn_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="import")
    imported_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    # ── Relationships ────────────────────────────────────────────
    opening: Mapped[Opening | None] = relationship(back_populates="games")
    moves: Mapped[list[Move]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="Move.ply",
    )
    analysis: Mapped[Analysis | None] = relationship(
        back_populates="game", cascade="all, delete-orphan", uselist=False
    )
    reports: Mapped[list[GeneratedReport]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )
    puzzles: Mapped[list[GeneratedPuzzle]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("pgn_hash", name="uq_games_pgn_hash"),
        CheckConstraint(
            "result IN ('1-0', '0-1', '1/2-1/2', '*') OR result IS NULL",
            name="result_valid",
        ),
        Index("ix_games_imported_at", "imported_at"),
        Index("ix_games_white_name", "white_name"),
        Index("ix_games_black_name", "black_name"),
        Index("ix_games_eco", "eco"),
    )
