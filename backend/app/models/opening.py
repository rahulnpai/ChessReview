"""Opening model — ECO opening book used to flag book moves and label games."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IntPKMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.game import Game


class Opening(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "openings"

    eco: Mapped[str] = mapped_column(String(3), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    variation: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Canonical line in UCI/SAN and the resulting position used for matching.
    moves: Mapped[str | None] = mapped_column(Text, nullable=True)
    fen: Mapped[str] = mapped_column(String(120), nullable=False)
    ply_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    games: Mapped[list[Game]] = relationship(back_populates="opening")

    __table_args__ = (
        # A position uniquely identifies a book entry — drives book detection.
        UniqueConstraint("fen", name="uq_openings_fen"),
        Index("ix_openings_eco", "eco"),
        Index("ix_openings_name", "name"),
    )
