"""EngineCache model — reusable engine evaluations keyed by position + params.

``cache_key`` is ``sha256(fen + depth + multipv + engine_version)``. A hit
avoids re-running the engine on identical positions (repeated openings,
re-analysis), which is the dominant performance lever. ``hit_count`` and
``last_used_at`` support LRU-style eviction if the cache ever needs pruning.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IntPKMixin


class EngineCache(Base, IntPKMixin):
    __tablename__ = "engine_cache"

    cache_key: Mapped[str] = mapped_column(String(64), nullable=False)
    fen: Mapped[str] = mapped_column(String(120), nullable=False)
    depth: Mapped[int] = mapped_column(Integer, nullable=False)
    multipv: Mapped[int] = mapped_column(Integer, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(50), nullable=False)

    eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mate_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    best_move_uci: Mapped[str | None] = mapped_column(String(6), nullable=True)
    pv_json: Mapped[list | None] = mapped_column(JSON, nullable=True)

    nodes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("cache_key", name="uq_engine_cache_cache_key"),
        Index("ix_engine_cache_fen", "fen"),
    )
