"""Database orchestration for game analysis.

Synchronous helpers (SQLAlchemy) used both by the API layer (create/enqueue)
and by the background runner (load context, persist results, finalise). The
runner calls these via ``asyncio.to_thread`` so SQLite IO never blocks the loop.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import session_scope
from app.core.logging import get_logger
from app.models.analysis import Analysis
from app.models.enums import AnalysisStatus
from app.models.game import Game
from app.models.move import Move
from app.services.analysis.scoring import acpl, game_accuracies

logger = get_logger(__name__)


@dataclass
class MoveCtx:
    id: int
    ply: int
    side: str  # "white" | "black"
    uci: str
    fen_before: str
    fen_after: str


@dataclass
class AnalysisContext:
    analysis_id: int
    game_id: int
    depth: int
    multipv: int
    moves: list[MoveCtx] = field(default_factory=list)


# ── create / enqueue (called from the API with the request session) ──


def create_or_reset_analysis(
    db: Session, game: Game, depth: int, multipv: int, threads: int
) -> tuple[Analysis, bool]:
    """Return ``(analysis, needs_run)`` for a game.

    Idempotent: if a completed analysis at depth ≥ requested already exists, it
    is returned untouched (``needs_run=False``). Otherwise an existing row is
    reset (or a new one created) to ``queued`` and must be (re)run.
    """
    analysis = db.scalar(select(Analysis).where(Analysis.game_id == game.id))

    if (
        analysis is not None
        and analysis.status == AnalysisStatus.done.value
        and analysis.depth >= depth
        and analysis.multipv >= multipv
    ):
        return analysis, False

    if analysis is None:
        analysis = Analysis(game_id=game.id)
        db.add(analysis)

    analysis.depth = depth
    analysis.multipv = multipv
    analysis.threads = threads
    analysis.status = AnalysisStatus.queued.value
    analysis.progress = 0.0
    analysis.error_msg = None
    analysis.started_at = None
    analysis.finished_at = None
    db.flush()
    return analysis, True


# ── runner-side helpers (own short-lived sessions) ───────────────


def load_context(analysis_id: int) -> AnalysisContext | None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return None
        moves = db.scalars(
            select(Move).where(Move.game_id == analysis.game_id).order_by(Move.ply)
        ).all()
        return AnalysisContext(
            analysis_id=analysis.id,
            game_id=analysis.game_id,
            depth=analysis.depth,
            multipv=analysis.multipv,
            moves=[
                MoveCtx(
                    id=m.id,
                    ply=m.ply,
                    side=m.side,
                    uci=m.uci,
                    fen_before=m.fen_before,
                    fen_after=m.fen_after,
                )
                for m in moves
            ],
        )


def mark_running(analysis_id: int, engine_id: str | None) -> None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return
        analysis.status = AnalysisStatus.running.value
        analysis.engine_version = engine_id
        analysis.started_at = datetime.now(timezone.utc)


def persist_move_batch(analysis_id: int, rows: list[dict]) -> None:
    """Write a batch of per-move evaluations onto their ``moves`` rows."""
    if not rows:
        return
    with session_scope() as db:
        for r in rows:
            move = db.get(Move, r["move_id"])
            if move is None:
                continue
            move.analysis_id = analysis_id
            move.eval_cp = r["eval_cp"]
            move.mate_in = r["mate_in"]
            move.best_move_uci = r["best_move_uci"]
            move.best_line = r["best_line"]
            move.played_eval_cp = r["played_eval_cp"]
            move.cp_loss = r["cp_loss"]
            move.win_prob_before = r["win_prob_before"]
            move.win_prob_after = r["win_prob_after"]
            move.classification = r["classification"]
            move.is_book = r["is_book"]
            move.motifs = r["motifs"]


def update_progress(analysis_id: int, progress: float) -> None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is not None:
            analysis.progress = round(progress, 4)


def finalize(
    analysis_id: int,
    per_move: list[dict],
    eco: str | None = None,
    opening_name: str | None = None,
) -> dict:
    """Compute and persist aggregate scores; mark the analysis done.

    Also stamps the detected opening (ECO/name) onto the parent game. Returns
    the aggregate summary (also used in the completion SSE event).
    """
    agg = _aggregate(per_move)
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is not None:
            analysis.status = AnalysisStatus.done.value
            analysis.progress = 1.0
            analysis.white_accuracy = agg["white_accuracy"]
            analysis.black_accuracy = agg["black_accuracy"]
            analysis.white_acpl = agg["white_acpl"]
            analysis.black_acpl = agg["black_acpl"]
            analysis.class_counts = agg["class_counts"]
            analysis.finished_at = datetime.now(timezone.utc)

            game = db.get(Game, analysis.game_id)
            if game is not None and eco:
                game.eco = eco
                game.opening_name = opening_name
    return {**agg, "eco": eco, "opening": opening_name}


def mark_failed(analysis_id: int, message: str) -> None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is not None:
            analysis.status = AnalysisStatus.failed.value
            analysis.error_msg = message[:2000]
            analysis.finished_at = datetime.now(timezone.utc)


def list_pending_analysis_ids() -> list[int]:
    """IDs of analyses left queued/running (e.g. after a crash) for resume."""
    with session_scope() as db:
        return list(
            db.scalars(
                select(Analysis.id).where(
                    Analysis.status.in_(
                        [AnalysisStatus.queued.value, AnalysisStatus.running.value]
                    )
                )
            ).all()
        )


def _aggregate(per_move: list[dict]) -> dict:
    # Volatility-weighted game accuracy from the win% sequence.
    w_acc, b_acc = game_accuracies(
        [r["win_white"] for r in per_move],
        [r["accuracy"] for r in per_move],
        [r["side"] for r in per_move],
    )

    def counts(side: str) -> dict:
        return dict(Counter(r["classification"] for r in per_move if r["side"] == side))

    return {
        "white_accuracy": w_acc,
        "black_accuracy": b_acc,
        "white_acpl": acpl([r["cp_loss"] for r in per_move if r["side"] == "white"]),
        "black_acpl": acpl([r["cp_loss"] for r in per_move if r["side"] == "black"]),
        "class_counts": {"white": counts("white"), "black": counts("black")},
    }
