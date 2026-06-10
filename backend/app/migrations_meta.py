"""Helper to read the current Alembic schema revision from the database.

Used by ``/system/version`` so clients/ops can confirm the DB has been
migrated to the expected revision. Returns ``None`` if the alembic version
table does not exist yet (fresh, unmigrated database).
"""

from __future__ import annotations

from sqlalchemy import text

from app.core.db import get_engine
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_schema_revision() -> str | None:
    try:
        with get_engine().connect() as conn:
            row = conn.execute(text("SELECT version_num FROM alembic_version")).first()
            return row[0] if row else None
    except Exception:
        logger.debug("alembic_version table not present yet")
        return None
