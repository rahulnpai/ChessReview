"""Stockfish 17 NNUE engine integration.

Layers:
  * ``types``   — serialisable evaluation result models (Score / PvLine / ...).
  * ``uci``     — async UCI protocol driver wrapping one engine subprocess.
  * ``pool``    — process pool: bounded concurrency + crash recovery.
  * ``cache``   — read-through persistence into the ``engine_cache`` table.
  * ``service`` — high-level facade: cached position/move evaluation.
"""

from app.services.engine.pool import EnginePool
from app.services.engine.service import EngineService
from app.services.engine.strength import SUPPORTED_ELOS, params_for_elo
from app.services.engine.types import (
    ChosenMove,
    MoveEval,
    PositionEval,
    PvLine,
    Score,
)
from app.services.engine.uci import EngineError, UciEngine

__all__ = [
    "EnginePool",
    "EngineService",
    "UciEngine",
    "EngineError",
    "Score",
    "PvLine",
    "PositionEval",
    "MoveEval",
    "ChosenMove",
    "SUPPORTED_ELOS",
    "params_for_elo",
]
