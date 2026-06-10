"""FastAPI application factory and process entrypoint.

Startup sequence (managed by the lifespan context):
  1. Configure logging from settings.
  2. Initialise the database engine + session factory (applies SQLite PRAGMAs).
  3. Verify connectivity and warn if the schema is unmigrated.
Shutdown disposes the engine cleanly.

Run with:  uvicorn app.main:app   (or `python -m app.main`)
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import __version__
from app.api.v1 import api_router
from app.config import Settings, get_settings
from app.core.db import dispose_engine, get_engine, init_engine
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.migrations_meta import get_schema_revision
from app.services.analysis.runner import AnalysisRunner
from app.services.engine import EnginePool, EngineService
from app.services.engine.uci import EngineError
from app.services.llm import CoachService, ModelManager, OllamaClient
from app.workers import AnalysisQueue

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    configure_logging(settings)
    logger.info("starting %s v%s (%s)", settings.app_name, __version__, settings.app_env.value)

    init_engine(settings)
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    revision = get_schema_revision()
    if revision is None:
        logger.warning(
            "database has no alembic revision — run `alembic upgrade head` before use"
        )
    else:
        logger.info("database schema at revision %s", revision)

    # Start the Stockfish pool best-effort: if the binary is missing or fails
    # to launch, the app still serves (engine routes return 503) per the
    # graceful-degradation design.
    pool = EnginePool(settings)
    engine_service = EngineService(pool, settings)
    app.state.engine_service = engine_service
    try:
        await pool.start()
    except (EngineError, FileNotFoundError, OSError) as exc:
        logger.warning("engine pool unavailable: %s", exc)

    # Background analysis queue (consumes jobs, drives the engine via the cache).
    runner = AnalysisRunner(engine_service, settings=settings)
    queue = AnalysisQueue(runner, settings)
    app.state.analysis_queue = queue
    await queue.start(requeue_pending=True)

    # Local LLM coach (Ollama). Constructed unconditionally; reachability is
    # checked lazily so the app runs fine when Ollama is offline.
    ollama_client = OllamaClient(settings.ollama_host, settings.ollama_request_timeout)
    coach = CoachService(ollama_client, ModelManager(ollama_client, settings), settings)
    app.state.coach_service = coach
    logger.info("coach configured for %s (default model %s)",
                settings.ollama_host, settings.ollama_model)

    yield

    logger.info("shutting down")
    await queue.stop()
    await pool.stop()
    await ollama_client.aclose()
    dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = settings or get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs",
        openapi_url="/openapi.json",
    )
    app.state.settings = settings

    # Middleware (outermost added last; request-context wraps everything).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {"app": settings.app_name, "version": __version__, "docs": "/docs"}

    return app


# Module-level ASGI app for `uvicorn app.main:app`.
app = create_app()


def main() -> None:
    """Console entrypoint: `python -m app.main`."""
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_config=None,  # we configure logging ourselves
    )


if __name__ == "__main__":
    main()
