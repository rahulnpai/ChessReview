"""Analysis endpoints: start a background review, poll status, fetch per-move
results, and stream live progress over SSE.
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Request, status
from sqlalchemy import select
from sse_starlette.sse import EventSourceResponse

from app.core.deps import AnalysisQueueDep, DBSession, EventBusDep, SettingsDep
from app.core.errors import NotFoundError, ValidationAppError
from app.core.logging import get_logger
from app.models.analysis import Analysis
from app.models.game import Game
from app.models.move import Move
from app.services.analysis import create_or_reset_analysis
from app.services.analysis.runner import analysis_topic
from app.schemas.analysis import (
    AnalysisMovesResponse,
    AnalysisOut,
    AnalyzeRequest,
    MoveEvalOut,
    StartAnalysisResponse,
)

logger = get_logger(__name__)
router = APIRouter()


@router.post(
    "/games/{game_id}/analyze",
    response_model=StartAnalysisResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start (or reuse) a full-game analysis",
)
async def start_analysis(
    game_id: int,
    payload: AnalyzeRequest,
    db: DBSession,
    queue: AnalysisQueueDep,
    settings: SettingsDep,
) -> StartAnalysisResponse:
    game = db.get(Game, game_id)
    if game is None:
        raise NotFoundError(f"game {game_id} not found")
    if not game.moves:
        raise ValidationAppError("game has no moves to analyse")

    depth = payload.depth or settings.engine_default_depth
    multipv = payload.multipv or settings.engine_default_multipv
    threads = payload.threads or settings.engine_default_threads

    analysis, needs_run = create_or_reset_analysis(db, game, depth, multipv, threads)
    db.commit()  # make the queued row visible to the worker's own session

    if needs_run:
        await queue.submit(analysis.id)

    return StartAnalysisResponse(
        analysis=AnalysisOut.model_validate(analysis), queued=needs_run
    )


@router.get("/analysis/{analysis_id}", response_model=AnalysisOut, summary="Analysis status")
def get_analysis(analysis_id: int, db: DBSession) -> AnalysisOut:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise NotFoundError(f"analysis {analysis_id} not found")
    return AnalysisOut.model_validate(analysis)


@router.get(
    "/analysis/{analysis_id}/moves",
    response_model=AnalysisMovesResponse,
    summary="Per-move evaluations",
)
def get_analysis_moves(analysis_id: int, db: DBSession) -> AnalysisMovesResponse:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise NotFoundError(f"analysis {analysis_id} not found")
    moves = db.scalars(
        select(Move).where(Move.game_id == analysis.game_id).order_by(Move.ply)
    ).all()
    return AnalysisMovesResponse(
        analysis_id=analysis_id,
        moves=[MoveEvalOut.model_validate(m) for m in moves],
    )


@router.get("/analysis/{analysis_id}/stream", summary="SSE progress stream")
async def stream_analysis(
    analysis_id: int, request: Request, db: DBSession, bus: EventBusDep
):
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise NotFoundError(f"analysis {analysis_id} not found")

    topic = analysis_topic(analysis_id)
    # Snapshot the current state so a late subscriber gets immediate context.
    snapshot = {
        "type": "snapshot",
        "status": analysis.status,
        "progress": analysis.progress,
    }
    terminal_now = analysis.status in ("done", "failed")

    async def event_gen():
        yield {"event": "snapshot", "data": json.dumps(snapshot)}
        if terminal_now:
            yield {"event": analysis.status, "data": json.dumps(snapshot)}
            return
        async with bus.subscribe(topic) as q:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield {"event": "ping", "data": "{}"}  # keep-alive
                    continue
                yield {"event": event.get("type", "message"), "data": json.dumps(event)}
                if event.get("type") in ("done", "failed"):
                    break

    return EventSourceResponse(event_gen())
