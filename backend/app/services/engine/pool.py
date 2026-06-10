"""Engine process pool.

Maintains ``size`` persistent :class:`UciEngine` processes and hands them out
via an ``asyncio.Queue``, which naturally bounds concurrency to the pool size
(excess callers wait for a free engine). A leased engine that dies or errors is
transparently restarted before being returned to the pool, so a single crashed
search never permanently shrinks capacity.

Position- and move-level evaluation (including mate/terminal handling and
cp-loss arithmetic) live here because they orchestrate one or more searches.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import chess

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.engine.types import MoveEval, PositionEval, PvLine, Score
from app.services.engine.uci import EngineError, UciEngine

logger = get_logger(__name__)


class EnginePool:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self.size = max(1, self._settings.engine_pool_size)
        self._engines: list[UciEngine] = []
        self._free: asyncio.Queue[UciEngine] = asyncio.Queue()
        self._running = False
        self._leased = 0

    # ── lifecycle ────────────────────────────────────────────────

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def engine_id(self) -> str | None:
        return self._engines[0].id_name if self._engines else None

    def _make_engine(self, idx: int) -> UciEngine:
        s = self._settings
        return UciEngine(
            binary=s.engine_binary_path,
            threads=s.engine_default_threads,
            hash_mb=s.engine_hash_mb,
            nnue_path=str(s.engine_nnue_path) if s.engine_nnue_path else None,
            start_timeout=s.engine_start_timeout,
            go_timeout=s.engine_go_timeout,
            label=f"sf-{idx}",
        )

    async def start(self) -> None:
        """Spawn all engines. Raises :class:`EngineError` if none come up."""
        if self._running:
            return
        engines = [self._make_engine(i) for i in range(self.size)]
        await asyncio.gather(*(e.start() for e in engines))
        self._engines = engines
        for e in engines:
            self._free.put_nowait(e)
        self._running = True
        logger.info("engine pool started: %d × %s", self.size, self.engine_id)

    async def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        await asyncio.gather(*(e.quit() for e in self._engines), return_exceptions=True)
        self._engines = []
        self._free = asyncio.Queue()
        logger.info("engine pool stopped")

    def status(self) -> dict:
        return {
            "available": self._running,
            "engine_id": self.engine_id,
            "pool_size": self.size,
            "idle": self._free.qsize() if self._running else 0,
            "busy": self._leased,
        }

    # ── leasing ──────────────────────────────────────────────────

    @asynccontextmanager
    async def lease(self) -> AsyncIterator[UciEngine]:
        """Borrow an engine; restart it on the way back if it died/errored."""
        if not self._running:
            raise EngineError("engine pool is not running")
        engine = await self._free.get()
        self._leased += 1
        crashed = False
        try:
            yield engine
        except EngineError:
            crashed = True
            raise
        finally:
            self._leased -= 1
            if crashed or not engine.alive:
                try:
                    await engine.restart()
                except EngineError:
                    logger.exception("failed to restart engine '%s'", engine.label)
            self._free.put_nowait(engine)

    # ── evaluation ───────────────────────────────────────────────

    async def analyse_position(
        self, fen: str, depth: int | None = None, multipv: int | None = None
    ) -> PositionEval:
        """Evaluate a position, returning the top ``multipv`` lines (White POV)."""
        depth = depth or self._settings.engine_default_depth
        multipv = multipv or self._settings.engine_default_multipv

        # Short-circuit terminal positions — no engine call needed.
        board = chess.Board(fen)
        terminal = _terminal_eval(board)
        if terminal is not None:
            return PositionEval(
                fen=fen,
                depth=depth,
                multipv=multipv,
                side_to_move="white" if board.turn == chess.WHITE else "black",
                engine=self.engine_id,
                score=terminal,
                lines=[],
            )

        async with self.lease() as engine:
            return await engine.analyse(fen, depth=depth, multipv=multipv)

    async def evaluate_move(
        self,
        fen_before: str,
        played_uci: str,
        depth: int | None = None,
        multipv: int | None = None,
    ) -> MoveEval:
        """Evaluate a played move: best vs. played, cp-loss, mate detection.

        Runs two searches on the *same* leased engine: the starting position
        (for the best move + top lines) and the position after the played move
        (for the played move's resulting evaluation).
        """
        depth = depth or self._settings.engine_default_depth
        multipv = multipv or self._settings.engine_default_multipv

        board = chess.Board(fen_before)
        white_mover = board.turn == chess.WHITE
        played = chess.Move.from_uci(played_uci)
        played_san = board.san(played) if played in board.legal_moves else None

        async with self.lease() as engine:
            before = await engine.analyse(fen_before, depth=depth, multipv=multipv)

            board.push(played)
            terminal = _terminal_eval(board)
            if terminal is not None:
                played_score = terminal
            else:
                # Search the resulting position one ply shallower; its score is
                # already White-POV and equals the value after the played move.
                after = await engine.analyse(board.fen(), depth=max(1, depth - 1), multipv=1)
                played_score = after.score

        best_cp = before.score.to_cp()
        played_cp = played_score.to_cp()
        raw_loss = (best_cp - played_cp) if white_mover else (played_cp - best_cp)
        cp_loss = max(0, raw_loss)

        return MoveEval(
            fen_before=fen_before,
            played_uci=played_uci,
            played_san=played_san,
            depth=depth,
            best_move_uci=before.best_move_uci,
            best_move_san=before.best_move_san,
            best_score=before.score,
            best_line=before.lines[0].pv if before.lines else [],
            lines=before.top(3),
            played_score=played_score,
            cp_loss=cp_loss,
            is_best=played_uci == before.best_move_uci,
            is_mate=played_score.is_mate,
            mate_in=played_score.mate,
        )

    async def play(
        self,
        fen: str,
        *,
        depth: int,
        multipv: int = 1,
        movetime_ms: int | None = None,
        limit_strength: bool = False,
        uci_elo: int | None = None,
        skill_level: int | None = None,
    ) -> PositionEval:
        """Lease an engine and run a strength-limited move search (White POV)."""
        async with self.lease() as engine:
            return await engine.play(
                fen,
                depth=depth,
                multipv=multipv,
                movetime_ms=movetime_ms,
                limit_strength=limit_strength,
                uci_elo=uci_elo,
                skill_level=skill_level,
            )


def _terminal_eval(board: chess.Board) -> Score | None:
    """Return a White-POV score for a game-over position, else None.

    Checkmate is encoded as mate-in-1 for the winning side (the position is
    already mated; a tiny non-zero distance keeps the sign unambiguous).
    """
    if board.is_checkmate():
        # The side to move is checkmated, so the other side delivered mate.
        white_delivered = board.turn == chess.BLACK
        return Score(mate=1 if white_delivered else -1)
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
    ):
        return Score(cp=0)
    return None
