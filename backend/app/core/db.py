"""Database engine, session factory, and SQLite tuning.

SQLite is configured for a concurrent-read / serialized-write workload:

* **WAL** journal so analysis writes don't block library reads.
* ``synchronous=NORMAL`` — safe under WAL, much faster than FULL.
* ``foreign_keys=ON`` — SQLite disables FK enforcement by default.
* ``busy_timeout`` — wait instead of immediately raising "database is locked".

These pragmas are applied per-connection via an engine event listener, which
is the only reliable way to set them for every pooled connection.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Module-level singletons, initialised by ``init_engine``.
_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def _configure_sqlite(dbapi_connection, _record) -> None:
    """Apply per-connection PRAGMAs. Bound to the engine 'connect' event."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA temp_store=MEMORY")
    cursor.close()


def init_engine(settings: Settings | None = None) -> Engine:
    """Create the engine + session factory (idempotent). Returns the engine."""
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine

    settings = settings or get_settings()
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)

    _engine = create_engine(
        settings.database_url,
        echo=settings.db_echo,
        future=True,
        # check_same_thread=False is required because FastAPI may use the
        # connection from a different thread than the one that created it.
        connect_args={"check_same_thread": False},
        # NullPool: hand out a fresh connection per session instead of pooling.
        # SQLite connect is cheap, and pooled connections can hand a reader a
        # snapshot taken before a concurrent writer's commit — which produced a
        # read-after-write miss (a just-imported game briefly "not found")
        # under the threaded ASGI server. A fresh connection always sees the
        # latest committed state.
        poolclass=NullPool,
    )
    event.listen(_engine, "connect", _configure_sqlite)

    _SessionLocal = sessionmaker(
        bind=_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        future=True,
    )
    logger.info("database engine initialised at %s", settings.db_path)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        return init_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None  # for type-checkers
    return _SessionLocal


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for use outside request handlers (e.g. workers).

    Commits on success, rolls back on exception, always closes.
    """
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def dispose_engine() -> None:
    """Dispose the engine (called on application shutdown)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        logger.info("database engine disposed")
    _engine = None
    _SessionLocal = None
