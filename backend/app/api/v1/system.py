"""System endpoints: health/readiness and version info."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app import __version__ as app_version
from app.core.deps import DBSession, OptionalCoachDep, OptionalEngineDep, SettingsDep
from app.core.logging import get_logger
from app.migrations_meta import get_schema_revision
from app.schemas.system import HealthResponse, SubsystemHealth, VersionResponse

logger = get_logger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="Liveness/readiness probe")
async def health(db: DBSession, engine: OptionalEngineDep, coach: OptionalCoachDep) -> HealthResponse:
    """Aggregate readiness across subsystems.

    The database check exercises a real query; the engine reports its pool
    state. Ollama remains a placeholder until integrated. Overall status is
    driven by the database — the app stays usable even if the engine is down.
    """
    subsystems: list[SubsystemHealth] = []

    try:
        db.execute(text("SELECT 1"))
        subsystems.append(SubsystemHealth(name="database", status="ok"))
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("database health check failed")
        subsystems.append(
            SubsystemHealth(name="database", status="down", detail=str(exc))
        )

    if engine is not None and engine.available:
        st = engine.status()
        subsystems.append(
            SubsystemHealth(
                name="engine",
                status="ok",
                detail=f"{st['engine_id']} ({st['idle']}/{st['pool_size']} idle)",
            )
        )
    else:
        subsystems.append(
            SubsystemHealth(name="engine", status="down", detail="engine unavailable")
        )

    if coach is not None and await coach.is_available():
        st = await coach.status()
        installed = "installed" if st["default_installed"] else "not pulled"
        subsystems.append(
            SubsystemHealth(
                name="ollama",
                status="ok" if st["default_installed"] else "degraded",
                detail=f"{st['default_model']} ({installed})",
            )
        )
    else:
        subsystems.append(
            SubsystemHealth(name="ollama", status="down", detail="ollama unreachable")
        )

    db_ok = any(s.name == "database" and s.status == "ok" for s in subsystems)
    overall = "ok" if db_ok else "down"
    return HealthResponse(status=overall, subsystems=subsystems)


@router.get("/version", response_model=VersionResponse, summary="Component versions")
def version(settings: SettingsDep, engine: OptionalEngineDep) -> VersionResponse:
    return VersionResponse(
        app=app_version,
        api="v1",
        schema_revision=get_schema_revision(),
        engine=engine.pool.engine_id if engine and engine.available else None,
        model=settings.ollama_model,
    )
