"""Coach (LLM) endpoints — local Ollama inference, no cloud.

Provides multi-level move explanations, strength/weakness analysis, phase
advice (opening/middlegame/endgame), model management, and chat. Generation
endpoints return JSON by default or a token SSE stream when ``stream=true``.
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Request
from sqlalchemy import select
from sse_starlette.sse import EventSourceResponse

from app.core.deps import CoachServiceDep, DBSession, OptionalCoachDep
from app.core.errors import NotFoundError
from app.models.enums import ReportKind
from app.models.move import Move
from app.schemas.coach import (
    AdviceRequest,
    ChatRequest,
    CoachResponse,
    ExplainRequest,
    PullRequest,
    SideCoachRequest,
)
from app.services.llm import facts as fact_builders
from app.services.llm import prompts

router = APIRouter()


# ── model management / status ────────────────────────────────────


@router.get("/status", summary="Coach / model availability")
async def coach_status(coach: OptionalCoachDep) -> dict:
    if coach is None:
        return {"available": False, "detail": "coach not configured"}
    return await coach.status()


@router.get("/models", summary="List supported models + install state")
async def list_models(coach: CoachServiceDep) -> dict:
    return await coach.status()


@router.post("/models/pull", summary="Download a model (SSE progress)")
async def pull_model(payload: PullRequest, coach: CoachServiceDep):
    async def gen():
        try:
            async for status in coach.client.pull(payload.model):
                yield {"event": "progress", "data": json.dumps(status)}
        except Exception as exc:  # noqa: BLE001
            yield {"event": "error", "data": json.dumps({"error": str(exc)})}
        else:
            yield {"event": "done", "data": json.dumps({"model": payload.model})}

    return EventSourceResponse(gen())


# ── generation helpers ───────────────────────────────────────────


async def _respond(coach, request: Request, *, kind, system, prompt, stream, **meta):
    """Return JSON (buffered) or an SSE token stream depending on ``stream``."""
    if not stream:
        result = await coach.complete(kind=kind, system=system, prompt=prompt, **meta)
        return CoachResponse(
            text=result.text, model=result.model, cached=result.cached, tokens=result.tokens
        )

    async def gen():
        async for chunk in coach.stream(kind=kind, system=system, prompt=prompt, **meta):
            if await request.is_disconnected():
                break
            yield {"event": "token", "data": json.dumps({"t": chunk})}
        yield {"event": "done", "data": "{}"}

    return EventSourceResponse(gen())


# ── explanations (beginner / intermediate / advanced) ────────────


@router.post("/explain", summary="Explain a move at a chosen level")
async def explain(payload: ExplainRequest, coach: CoachServiceDep, request: Request):
    facts = await asyncio.to_thread(fact_builders.move_facts, payload.analysis_id, payload.ply)
    if facts is None:
        raise NotFoundError(f"move ply {payload.ply} not found for analysis {payload.analysis_id}")
    system, prompt = prompts.explain_move(facts, payload.level)
    return await _respond(
        coach, request,
        kind=ReportKind.move_explanation.value, system=system, prompt=prompt,
        stream=payload.stream,
        game_id=facts["game_id"], analysis_id=facts["analysis_id"],
        model=payload.model, title=f"Move {facts['move_number']} ({payload.level})",
        meta={"level": payload.level, "ply": payload.ply},
    )


# ── strength / weakness analysis ─────────────────────────────────


@router.post("/strengths", summary="Strength analysis for one side")
async def strengths(payload: SideCoachRequest, coach: CoachServiceDep, request: Request):
    facts = await asyncio.to_thread(fact_builders.side_facts, payload.analysis_id, payload.side)
    if facts is None:
        raise NotFoundError(f"no moves for {payload.side} in analysis {payload.analysis_id}")
    system, prompt = prompts.strength_analysis(facts, payload.level)
    return await _respond(
        coach, request,
        kind=ReportKind.strengths.value, system=system, prompt=prompt, stream=payload.stream,
        game_id=facts["game_id"], analysis_id=payload.analysis_id, model=payload.model,
        title=f"{payload.side.capitalize()} strengths", meta={"side": payload.side, "level": payload.level},
    )


@router.post("/weaknesses", summary="Weakness analysis for one side")
async def weaknesses(payload: SideCoachRequest, coach: CoachServiceDep, request: Request):
    facts = await asyncio.to_thread(fact_builders.side_facts, payload.analysis_id, payload.side)
    if facts is None:
        raise NotFoundError(f"no moves for {payload.side} in analysis {payload.analysis_id}")
    system, prompt = prompts.weakness_analysis(facts, payload.level)
    return await _respond(
        coach, request,
        kind=ReportKind.weaknesses.value, system=system, prompt=prompt, stream=payload.stream,
        game_id=facts["game_id"], analysis_id=payload.analysis_id, model=payload.model,
        title=f"{payload.side.capitalize()} weaknesses", meta={"side": payload.side, "level": payload.level},
    )


# ── phase advice (opening / middlegame / endgame) ────────────────


@router.post("/advice", summary="Opening / middlegame / endgame advice")
async def advice(payload: AdviceRequest, coach: CoachServiceDep, request: Request):
    if payload.phase == "opening":
        facts = await asyncio.to_thread(
            fact_builders.opening_facts, payload.analysis_id, payload.side
        )
        if facts is None:
            raise NotFoundError(f"analysis {payload.analysis_id} not found")
        system, prompt = prompts.opening_advice(facts, payload.level)
        kind = ReportKind.opening_advice.value
    else:
        facts = await asyncio.to_thread(
            fact_builders.phase_facts, payload.analysis_id, payload.side, payload.phase
        )
        if facts is None:
            raise NotFoundError(f"analysis {payload.analysis_id} not found")
        system, prompt = prompts.phase_advice(facts, payload.level, payload.phase)
        kind = (
            ReportKind.middlegame_advice.value
            if payload.phase == "middlegame"
            else ReportKind.endgame_advice.value
        )
    return await _respond(
        coach, request,
        kind=kind, system=system, prompt=prompt, stream=payload.stream,
        game_id=facts["game_id"], analysis_id=payload.analysis_id, model=payload.model,
        title=f"{payload.side.capitalize()} {payload.phase} advice",
        meta={"side": payload.side, "phase": payload.phase, "level": payload.level},
    )


# ── chat ─────────────────────────────────────────────────────────


@router.post("/chat", response_model=CoachResponse, summary="Ask the coach a question")
async def chat(payload: ChatRequest, coach: CoachServiceDep, db: DBSession) -> CoachResponse:
    context = ""
    if payload.game_id is not None and payload.ply is not None:
        move = db.scalar(
            select(Move).where(Move.game_id == payload.game_id, Move.ply == payload.ply)
        )
        if move is not None:
            context = f"\nCurrent position (FEN): {move.fen_before}"
    system = prompts.chat_system(payload.level) + context
    result = await coach.chat(payload.message, system, model=payload.model)
    return CoachResponse(text=result.text, model=result.model, cached=False, tokens=result.tokens)
