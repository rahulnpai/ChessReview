"""Persistent, FEN-keyed evaluation cache (SQLite-backed).

One row per ``(fen, engine_version)`` in the ``engine_cache`` table, holding the
**deepest** evaluation seen for that position. Design points:

* **Cache by FEN** — the logical key is the position, not the search params.
* **Depth-aware reuse** — a request for depth *d* is satisfied by any cached
  eval at depth ≥ *d* with at least as many MultiPV lines. Shallower/narrower
  cached rows are treated as a miss and upgraded on insert.
* **Automatic lookup / insert** — callers go through :class:`FenCache` (or the
  engine service that wraps it); they never touch the table directly.
* **Stores depth, evaluation, and principal variation** — scalars live in
  dedicated columns; the full top-N lines (with PV) live in ``pv_json``.

Methods are synchronous (SQLAlchemy + SQLite). Async callers offload them to a
worker thread via ``asyncio.to_thread`` so the event loop never blocks on IO.
"""

from __future__ import annotations

import hashlib
import threading

from sqlalchemy import select

from app.core.db import session_scope
from app.core.logging import get_logger
from app.models.engine_cache import EngineCache
from app.services.engine.types import PositionEval, PvLine, Score

logger = get_logger(__name__)


class FenCache:
    """Read-through cache over the ``engine_cache`` table."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0
        self.inserts = 0
        self.upgrades = 0

    @staticmethod
    def key(fen: str, engine_version: str | None) -> str:
        """Logical cache key — by position + engine build (not search depth)."""
        raw = f"{fen}|{engine_version or 'unknown'}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    # ── lookup ───────────────────────────────────────────────────

    def lookup(
        self, fen: str, depth: int, multipv: int, engine_version: str | None
    ) -> PositionEval | None:
        """Return a cached eval good enough for ``(depth, multipv)``, or None.

        "Good enough" = stored depth ≥ requested and stored MultiPV ≥ requested.
        On a hit the row's ``hit_count`` is incremented.
        """
        cache_key = self.key(fen, engine_version)
        with session_scope() as db:
            row = db.scalar(select(EngineCache).where(EngineCache.cache_key == cache_key))
            if row is None or row.depth < depth or row.multipv < multipv:
                with self._lock:
                    self.misses += 1
                return None
            row.hit_count += 1
            with self._lock:
                self.hits += 1
            return _row_to_eval(row)

    # ── insert / upgrade ─────────────────────────────────────────

    def insert(self, ev: PositionEval, engine_version: str | None) -> None:
        """Insert a new position eval, or upgrade an existing shallower one.

        Idempotent and race-tolerant: if another worker already stored a deeper
        (or equal) evaluation, this is a no-op.
        """
        if not ev.lines:  # don't cache empty/terminal evaluations
            return
        cache_key = self.key(ev.fen, engine_version)
        with session_scope() as db:
            row = db.scalar(select(EngineCache).where(EngineCache.cache_key == cache_key))
            if row is None:
                db.add(_eval_to_row(cache_key, ev, engine_version))
                with self._lock:
                    self.inserts += 1
                return
            # Only replace if the new eval is deeper, or as deep but wider.
            deeper = ev.depth > row.depth
            wider = ev.depth == row.depth and ev.multipv > row.multipv
            if deeper or wider:
                _apply_eval(row, ev, engine_version)
                with self._lock:
                    self.upgrades += 1

    # ── introspection ────────────────────────────────────────────

    def size(self) -> int:
        with session_scope() as db:
            return db.scalar(select(EngineCache.id).order_by(EngineCache.id.desc())) or 0

    def stats(self) -> dict:
        total = self.hits + self.misses
        return {
            "hits": self.hits,
            "misses": self.misses,
            "inserts": self.inserts,
            "upgrades": self.upgrades,
            "hit_rate": round(self.hits / total, 3) if total else 0.0,
        }


# ── row <-> model mapping ────────────────────────────────────────


def _eval_to_row(cache_key: str, ev: PositionEval, engine_version: str | None) -> EngineCache:
    row = EngineCache(cache_key=cache_key)
    _apply_eval(row, ev, engine_version)
    return row


def _apply_eval(row: EngineCache, ev: PositionEval, engine_version: str | None) -> None:
    row.fen = ev.fen
    row.depth = ev.depth
    row.multipv = ev.multipv
    row.engine_version = engine_version or ev.engine or "unknown"
    row.eval_cp = ev.score.cp
    row.mate_in = ev.score.mate
    row.best_move_uci = ev.best_move_uci
    row.pv_json = [line.model_dump() for line in ev.lines]
    row.nodes = ev.nodes
    row.time_ms = ev.time_ms


def _row_to_eval(row: EngineCache) -> PositionEval:
    lines = [PvLine.model_validate(pv) for pv in (row.pv_json or [])]
    best = lines[0].score if lines else Score(cp=row.eval_cp, mate=row.mate_in)
    return PositionEval(
        fen=row.fen,
        depth=row.depth,
        multipv=row.multipv,
        side_to_move="white" if row.fen.split(" ")[1] == "w" else "black",
        engine=row.engine_version,
        score=best,
        best_move_uci=row.best_move_uci,
        best_move_san=lines[0].move_san if lines else None,
        lines=lines,
        nodes=row.nodes,
        time_ms=row.time_ms,
    )


# Process-wide singleton.
fen_cache = FenCache()
