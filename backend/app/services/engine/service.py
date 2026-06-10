"""High-level engine facade used by API routes and the analysis worker.

Wraps the :class:`EnginePool` with the persistent, FEN-keyed evaluation cache
(:class:`app.services.cache.FenCache`): position evaluation is automatically
served from cache (depth-aware) and inserted on miss. Move evaluation is
uncached (cp-loss depends on the played move) but is built from cached position
evals when driven by the analysis worker.
"""

from __future__ import annotations

import asyncio

import chess

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.cache import fen_cache
from app.services.engine.pool import EnginePool
from app.services.engine.strength import choose_human_move, params_for_elo
from app.services.engine.types import ChosenMove, MoveEval, PositionEval
from app.services.engine.uci import EngineError

logger = get_logger(__name__)


class EngineService:
    def __init__(self, pool: EnginePool, settings: Settings | None = None) -> None:
        self.pool = pool
        self._settings = settings or get_settings()
        self.cache = fen_cache

    @property
    def available(self) -> bool:
        return self.pool.is_running

    def status(self) -> dict:
        return {**self.pool.status(), "cache": self.cache.stats()}

    async def evaluate_position(
        self,
        fen: str,
        depth: int | None = None,
        multipv: int | None = None,
        use_cache: bool = True,
    ) -> PositionEval:
        """Evaluate a position with automatic cache lookup + insert."""
        depth = depth or self._settings.engine_default_depth
        multipv = multipv or self._settings.engine_default_multipv
        engine_id = self.pool.engine_id

        if use_cache:
            cached = await asyncio.to_thread(
                self.cache.lookup, fen, depth, multipv, engine_id
            )
            if cached is not None:
                return cached

        result = await self.pool.analyse_position(fen, depth=depth, multipv=multipv)

        if use_cache:
            await asyncio.to_thread(self.cache.insert, result, engine_id)
        return result

    async def evaluate_move(
        self,
        fen_before: str,
        played_uci: str,
        depth: int | None = None,
        multipv: int | None = None,
    ) -> MoveEval:
        return await self.pool.evaluate_move(
            fen_before, played_uci, depth=depth, multipv=multipv
        )

    async def play_move(self, fen: str, elo: int) -> ChosenMove:
        """Choose a move for an opponent playing at the given Elo.

        For the engine tier this is Stockfish's own ``UCI_Elo`` best move; for
        the human tier it is a deliberately imperfect pick sampled from shallow
        MultiPV candidates (see :mod:`app.services.engine.strength`). Returns the
        chosen move plus the resulting FEN and the position's White-POV score.
        """
        board = chess.Board(fen)  # validates FEN
        params = params_for_elo(elo)

        result = await self.pool.play(
            fen,
            depth=params.depth,
            multipv=params.multipv,
            movetime_ms=params.movetime_ms,
            limit_strength=params.limit_strength,
            uci_elo=params.uci_elo,
        )
        if not result.lines:
            raise EngineError("engine returned no candidate moves")

        if params.is_human:
            chosen = choose_human_move(result.lines, elo, result.side_to_move)
        else:
            chosen = result.lines[0]

        move = chess.Move.from_uci(chosen.move_uci)
        san = board.san(move) if move in board.legal_moves else chosen.move_san
        board.push(move)
        return ChosenMove(
            uci=chosen.move_uci,
            san=san,
            fen_after=board.fen(),
            score=chosen.score,
            is_human=params.is_human,
            depth=params.depth,
            elo=elo,
        )
