"""GeneratedReport model — LLM-authored narrative tied to a game/analysis.

Stores coaching prose (game summaries, opening reports, move explanations).
``prompt_hash`` keys the cache so identical prompts reuse a stored generation
instead of re-invoking the model.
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
from app.models.enums import ReportKind

if TYPE_CHECKING:
    from app.models.analysis import Analysis
    from app.models.game import Game


class GeneratedReport(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "generated_reports"

    game_id: Mapped[int] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), nullable=False
    )
    analysis_id: Mapped[int | None] = mapped_column(
        ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True
    )

    kind: Mapped[str] = mapped_column(
        String(30), nullable=False, default=ReportKind.game_summary.value
    )
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    game: Mapped[Game] = relationship(back_populates="reports")
    analysis: Mapped[Analysis | None] = relationship(back_populates="reports")

    __table_args__ = (
        # Reuse a cached report for the same (game, kind, prompt).
        UniqueConstraint(
            "game_id", "kind", "prompt_hash", name="uq_generated_reports_game_kind_prompt"
        ),
        Index("ix_generated_reports_game_id_kind", "game_id", "kind"),
    )
