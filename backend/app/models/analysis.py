"""Analysis model — one engine review of a game (1:1 with Game).

Holds engine provenance, run status/progress, and the aggregate scores
(accuracy, CAPS, ACPL, per-class counts). Per-move detail lives on ``moves``.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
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
from app.models.enums import AnalysisStatus

if TYPE_CHECKING:
    from app.models.game import Game
    from app.models.generated_report import GeneratedReport
    from app.models.move import Move


class Analysis(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "analyses"

    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=False
    )

    # Engine provenance — pins reproducibility of the evaluation set.
    engine_name: Mapped[str] = mapped_column(String(50), nullable=False, default="stockfish")
    engine_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    nnue_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    depth: Mapped[int] = mapped_column(Integer, nullable=False)
    multipv: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    threads: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    hash_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=128)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=AnalysisStatus.queued.value
    )
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)  # 0..1
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Aggregate scores (filled when status == done).
    white_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    black_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    white_caps: Mapped[float | None] = mapped_column(Float, nullable=True)
    black_caps: Mapped[float | None] = mapped_column(Float, nullable=True)
    white_acpl: Mapped[int | None] = mapped_column(Integer, nullable=True)
    black_acpl: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Per-classification counts, e.g. {"blunder": 2, "mistake": 1, ...}.
    class_counts: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # ── Relationships ────────────────────────────────────────────
    game: Mapped[Game] = relationship(back_populates="analysis")
    moves: Mapped[list[Move]] = relationship(
        back_populates="analysis", order_by="Move.ply"
    )
    reports: Mapped[list[GeneratedReport]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("game_id", name="uq_analyses_game_id"),
        CheckConstraint("progress >= 0 AND progress <= 1", name="progress_range"),
        Index("ix_analyses_status", "status"),
    )
