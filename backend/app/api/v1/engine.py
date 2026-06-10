"""Engine endpoints: health, position evaluation, move evaluation.

Backed by the Stockfish process pool (``EngineService``). Endpoints return 503
when the engine is unavailable, so the rest of the app degrades gracefully.
"""

from __future__ import annotations

import chess
from fastapi import APIRouter

from app.core.deps import EngineServiceDep, OptionalEngineDep
from app.core.errors import ValidationAppError
from app.schemas.engine import EvaluateMoveRequest, EvaluateRequest
from app.services.engine.types import MoveEval, PositionEval

router = APIRouter()


@router.get("/status", summary="Engine pool health")
def engine_status(engine: OptionalEngineDep) -> dict:
    if engine is None:
        return {"available": False, "detail": "engine not configured"}
    return engine.status()


@router.post("/evaluate", response_model=PositionEval, summary="Evaluate a position")
async def evaluate_position(
    payload: EvaluateRequest, engine: EngineServiceDep
) -> PositionEval:
    return await engine.evaluate_position(
        payload.fen, depth=payload.depth, multipv=payload.multipv
    )


@router.post("/evaluate-move", response_model=MoveEval, summary="Evaluate a played move")
async def evaluate_move(
    payload: EvaluateMoveRequest, engine: EngineServiceDep
) -> MoveEval:
    # The move must be legal in the given position.
    board = chess.Board(payload.fen)
    if chess.Move.from_uci(payload.move) not in board.legal_moves:
        raise ValidationAppError(f"move {payload.move} is not legal in this position")
    return await engine.evaluate_move(
        payload.fen, payload.move, depth=payload.depth, multipv=payload.multipv
    )
