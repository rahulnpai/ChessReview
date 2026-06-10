"""Async UCI protocol driver for a single Stockfish process.

One :class:`UciEngine` owns one subprocess and serialises access with an
``asyncio.Lock`` (UCI is a stateful, one-search-at-a-time protocol). The driver
handles the handshake, option configuration (Threads / Hash / MultiPV / NNUE),
``go depth`` searches, MultiPV parsing, and mate detection.

Scores are converted to White's point of view before leaving this module.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

import chess

from app.core.logging import get_logger
from app.services.engine.types import PositionEval, PvLine, Score

logger = get_logger(__name__)


class EngineError(RuntimeError):
    """Raised when the engine process misbehaves, dies, or times out."""


@dataclass
class _InfoLine:
    rank: int = 1
    cp: int | None = None
    mate: int | None = None
    pv: list[str] = field(default_factory=list)


def _san_safe(board: chess.Board, uci: str) -> str | None:
    """SAN for a UCI move, or None if it isn't legal in this position."""
    try:
        move = chess.Move.from_uci(uci)
        if move in board.legal_moves:
            return board.san(move)
    except (ValueError, AssertionError):
        pass
    return None


class UciEngine:
    def __init__(
        self,
        binary: str,
        args: list[str] | None = None,
        *,
        threads: int = 1,
        hash_mb: int = 128,
        nnue_path: str | None = None,
        start_timeout: float = 15.0,
        go_timeout: float = 180.0,
        label: str = "engine",
    ) -> None:
        self.binary = binary
        self.args = args or []
        self.threads = threads
        self.hash_mb = hash_mb
        self.nnue_path = nnue_path
        self.start_timeout = start_timeout
        self.go_timeout = go_timeout
        self.label = label

        self.id_name: str | None = None
        self._proc: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()

    # ── lifecycle ────────────────────────────────────────────────

    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.returncode is None

    async def start(self) -> None:
        """Spawn the process and complete the UCI handshake + configuration."""
        self._proc = await asyncio.create_subprocess_exec(
            self.binary,
            *self.args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            await asyncio.wait_for(self._handshake(), timeout=self.start_timeout)
        except (asyncio.TimeoutError, EngineError) as exc:
            await self.quit()
            raise EngineError(f"engine start failed: {exc}") from exc
        logger.info("engine '%s' ready: %s", self.label, self.id_name)

    async def _handshake(self) -> None:
        await self._send("uci")
        while True:
            line = await self._readline()
            if line.startswith("id name "):
                self.id_name = line[len("id name ") :].strip()
            elif line == "uciok":
                break
        # Core options.
        await self._set_option("Threads", self.threads)
        await self._set_option("Hash", self.hash_mb)
        if self.nnue_path:
            await self._set_option("EvalFile", self.nnue_path)
        await self._ready()

    async def quit(self) -> None:
        if self._proc is None:
            return
        try:
            if self.alive:
                self._proc.stdin.write(b"quit\n")  # type: ignore[union-attr]
                await self._proc.stdin.drain()  # type: ignore[union-attr]
                await asyncio.wait_for(self._proc.wait(), timeout=3.0)
        except (asyncio.TimeoutError, ProcessLookupError, ConnectionResetError):
            pass
        finally:
            if self.alive:
                self._proc.kill()
            self._proc = None

    async def restart(self) -> None:
        await self.quit()
        await self.start()

    # ── low-level IO ─────────────────────────────────────────────

    async def _send(self, command: str) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise EngineError("engine not running")
        self._proc.stdin.write(f"{command}\n".encode())
        await self._proc.stdin.drain()

    async def _readline(self) -> str:
        if self._proc is None or self._proc.stdout is None:
            raise EngineError("engine not running")
        raw = await self._proc.stdout.readline()
        if not raw:
            raise EngineError("engine closed its output stream (process died)")
        return raw.decode(errors="replace").strip()

    async def _set_option(self, name: str, value: object) -> None:
        await self._send(f"setoption name {name} value {value}")

    async def _ready(self) -> None:
        """Block until the engine acknowledges with ``readyok``."""
        await self._send("isready")
        while True:
            if await self._readline() == "readyok":
                return

    # ── analysis ─────────────────────────────────────────────────

    @staticmethod
    def _parse_info(tokens: list[str]) -> tuple[_InfoLine | None, dict]:
        """Parse one ``info`` line into a PV record + search-meta fields."""
        info = _InfoLine()
        meta: dict = {}
        has_pv = False
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok == "multipv":
                info.rank = int(tokens[i + 1]); i += 2
            elif tok == "score":
                kind = tokens[i + 1]
                if kind == "cp":
                    info.cp = int(tokens[i + 2])
                elif kind == "mate":
                    info.mate = int(tokens[i + 2])
                i += 3
            elif tok in ("nodes", "nps", "time"):
                meta[tok] = int(tokens[i + 1]); i += 2
            elif tok == "pv":
                info.pv = tokens[i + 1 :]
                has_pv = True
                break
            else:
                i += 1  # skip depth/seldepth/hashfull/tbhits/currmove/etc.
        return (info if has_pv else None, meta)

    async def analyse(
        self,
        fen: str,
        depth: int,
        multipv: int = 1,
        movetime_ms: int | None = None,
    ) -> PositionEval:
        """Search ``fen`` and return a White-POV :class:`PositionEval`.

        ``multipv`` controls how many candidate lines (top moves) are returned.
        ``movetime_ms`` overrides ``depth`` when provided.
        """
        async with self._lock:
            if not self.alive:
                raise EngineError("engine is not running")
            board = chess.Board(fen)  # validates the FEN; raises ValueError if bad
            return await self._run_search(board, fen, depth, multipv, movetime_ms)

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
        """Search for a *move-selection* context with optional strength limits.

        Configures Stockfish's ``UCI_LimitStrength`` / ``UCI_Elo`` / ``Skill
        Level`` for this one search, then **resets them** in a ``finally`` so the
        pooled engine returns to full strength for any subsequent analysis call.
        Returns the same White-POV :class:`PositionEval` as :meth:`analyse`;
        callers pick which of ``lines`` to actually play.
        """
        async with self._lock:
            if not self.alive:
                raise EngineError("engine is not running")
            board = chess.Board(fen)
            try:
                await self._set_option(
                    "UCI_LimitStrength", "true" if limit_strength else "false"
                )
                if limit_strength and uci_elo is not None:
                    await self._set_option("UCI_Elo", int(uci_elo))
                if skill_level is not None:
                    await self._set_option("Skill Level", int(skill_level))
                return await self._run_search(board, fen, depth, multipv, movetime_ms)
            finally:
                # Restore full strength — engines are shared with the analysis
                # pool and must not stay weakened after a game move.
                await self._set_option("UCI_LimitStrength", "false")
                await self._set_option("Skill Level", 20)

    async def _run_search(
        self,
        board: chess.Board,
        fen: str,
        depth: int,
        multipv: int,
        movetime_ms: int | None,
    ) -> PositionEval:
        """Run one ``go`` search (lock already held) and build a PositionEval."""
        white_to_move = board.turn == chess.WHITE
        mult = 1 if white_to_move else -1

        await self._send("ucinewgame")
        await self._set_option("MultiPV", max(1, multipv))
        await self._send(f"position fen {fen}")
        await self._send(
            f"go movetime {movetime_ms}" if movetime_ms else f"go depth {depth}"
        )

        best_lines: dict[int, _InfoLine] = {}
        meta: dict = {}
        try:
            while True:
                line = await asyncio.wait_for(self._readline(), timeout=self.go_timeout)
                if line.startswith("info"):
                    parsed, line_meta = self._parse_info(line.split())
                    meta.update(line_meta)
                    if parsed is not None:
                        best_lines[parsed.rank] = parsed
                elif line.startswith("bestmove"):
                    break
        except asyncio.TimeoutError as exc:
            raise EngineError(f"search timed out after {self.go_timeout}s") from exc

        # Build White-POV PV lines, ordered by MultiPV rank.
        pv_lines: list[PvLine] = []
        for rank in sorted(best_lines):
            info = best_lines[rank]
            cp = info.cp * mult if info.cp is not None else None
            mate = info.mate * mult if info.mate is not None else None
            first = info.pv[0] if info.pv else None
            pv_lines.append(
                PvLine(
                    rank=rank,
                    move_uci=first or "",
                    move_san=_san_safe(board, first) if first else None,
                    score=Score(cp=cp, mate=mate),
                    pv=info.pv,
                )
            )

        best = pv_lines[0] if pv_lines else None
        return PositionEval(
            fen=fen,
            depth=depth,
            multipv=max(1, multipv),
            side_to_move="white" if white_to_move else "black",
            engine=self.id_name,
            score=best.score if best else Score(cp=0),
            best_move_uci=best.move_uci if best else None,
            best_move_san=best.move_san if best else None,
            lines=pv_lines,
            nodes=meta.get("nodes"),
            nps=meta.get("nps"),
            time_ms=meta.get("time"),
        )
