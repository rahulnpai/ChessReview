"""FastAPI dependency-injection providers.

These are the seams the rest of the app depends on. Tests override them via
``app.dependency_overrides`` to inject in-memory databases or fakes.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.db import get_session_factory
from app.core.errors import ServiceUnavailableError
from app.core.events import EventBus, event_bus
from app.services.engine import EngineService

if TYPE_CHECKING:
    from app.services.llm import CoachService
    from app.workers import AnalysisQueue


def get_db() -> Iterator[Session]:
    """Yield a request-scoped DB session.

    The session is committed if the handler returns normally and rolled back
    on any exception, then always closed.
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


def get_event_bus() -> EventBus:
    return event_bus


def get_engine_service_optional(request: Request) -> EngineService | None:
    """Return the engine service if it was created at startup, else None.

    Used by status endpoints that must report availability without erroring.
    """
    return getattr(request.app.state, "engine_service", None)


def get_engine_service(request: Request) -> EngineService:
    """Return a *running* engine service, or 503 if unavailable.

    Honours the graceful-degradation design: if Stockfish never started, engine
    routes return 503 while the rest of the app keeps working.
    """
    service = get_engine_service_optional(request)
    if service is None or not service.available:
        raise ServiceUnavailableError("engine is not available")
    return service


def get_analysis_queue(request: Request):
    """Return the running analysis queue, or 503 if unavailable."""
    queue = getattr(request.app.state, "analysis_queue", None)
    if queue is None or not queue.is_running:
        raise ServiceUnavailableError("analysis queue is not running")
    return queue


def get_coach_service_optional(request: Request):
    """Return the coach service if constructed (status endpoints), else None."""
    return getattr(request.app.state, "coach_service", None)


def get_coach_service(request: Request):
    """Return the coach service; 503 if not constructed.

    Note: this does not check Ollama reachability — generation calls raise 503
    themselves if the server/model is unavailable, so status stays informative.
    """
    service = get_coach_service_optional(request)
    if service is None:
        raise ServiceUnavailableError("coach service is not available")
    return service


# Annotated aliases for concise handler signatures.
DBSession = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
EventBusDep = Annotated[EventBus, Depends(get_event_bus)]
EngineServiceDep = Annotated[EngineService, Depends(get_engine_service)]
OptionalEngineDep = Annotated["EngineService | None", Depends(get_engine_service_optional)]
AnalysisQueueDep = Annotated["AnalysisQueue", Depends(get_analysis_queue)]
CoachServiceDep = Annotated["CoachService", Depends(get_coach_service)]
OptionalCoachDep = Annotated["CoachService | None", Depends(get_coach_service_optional)]
