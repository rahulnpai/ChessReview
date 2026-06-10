"""UserPreference model — key/value settings store for the single local user.

A flexible key/value table (values stored as JSON) keeps the schema stable as
new preferences are added — no migration needed to introduce a new setting.
Typical keys: ``board_theme``, ``default_depth``, ``coach_enabled``,
``piece_set``, ``sound_enabled``.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IntPKMixin, TimestampMixin


class UserPreference(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "user_preferences"

    key: Mapped[str] = mapped_column(String(80), nullable=False)
    value: Mapped[Any | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (UniqueConstraint("key", name="uq_user_preferences_key"),)
