"""Background analysis runner.

Walks a game's plies and evaluates every position through the engine service
(FEN-cache backed, so shared/repeated positions are reused). For each move it
derives cp-loss, win-probability deltas, accuracy, the full review
classification (Book … Brilliant … Blunder, incl. Great / Missed Win) and the
tactical motifs, persists results in batches, and streams progress over the
event bus for the SSE endpoint.
"""

from __future__ import annotations

import asyncio

import chess

from app.config import Settings, get_settings
from app.core.events import EventBus, event_bus
from app.core.logging import get_logger
from app.services.analysis import service as svc
from app.services.analysis.classifier import MoveContext, classify_move, detect_sacrifice
from app.services.analysis.motifs import detect_motifs
from app.services.analysis.openings import opening_book
from app.services.analysis.scoring import move_accuracy, win_pct_for, win_prob_white
from app.services.engine.service import EngineService
from app.services.engine.types import PositionEval

logger = get_logger(__name__)


def analysis_topic(analysis_id: int) -> str:
    return f"analysis:{analysis_id}"


class AnalysisRunner:
    def __init__(
        self,
        engine: EngineService,
        bus: EventBus | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.engine = engine
        self.bus = bus or event_bus
        self.settings = settings or get_settings()

    async def run(self, analysis_id: int) -> None:
        """Execute one full-game analysis job. Never raises to the caller."""
        ctx = await asyncio.to_thread(svc.load_context, analysis_id)
        if ctx is None or not ctx.moves:
            await asyncio.to_thread(svc.mark_failed, analysis_id, "no moves to analyse")
            await self._publish(analysis_id, {"type": "failed", "error": "no moves"})
            return
        if not self.engine.available:
            await asyncio.to_thread(svc.mark_failed, analysis_id, "engine unavailable")
            await self._publish(analysis_id, {"type": "failed", "error": "engine unavailable"})
            return

        # Opening detection (once per game) → ECO/name + which plies are "book".
        opening = opening_book.detect_opening([m.fen_after for m in ctx.moves])
        book_plies = opening.depth if opening else 0

        await asyncio.to_thread(svc.mark_running, analysis_id, self.engine.pool.engine_id)
        await self._publish(
            analysis_id,
            {
                "type": "started",
                "total": len(ctx.moves),
                "eco": opening.eco if opening else None,
                "opening": opening.name if opening else None,
            },
        )

        flush_every = max(1, self.settings.analysis_flush_every)
        total = len(ctx.moves)
        pending: list[dict] = []
        per_move: list[dict] = []

        try:
            for idx, mv in enumerate(ctx.moves):
                before = await self.engine.evaluate_position(
                    mv.fen_before, depth=ctx.depth, multipv=ctx.multipv
                )
                after = await self.engine.evaluate_position(
                    mv.fen_after, depth=ctx.depth, multipv=ctx.multipv
                )
                row = _build_row(mv, before, after, is_book=idx < book_plies)
                pending.append(row)
                per_move.append(
                    {
                        "side": mv.side,
                        "cp_loss": row["cp_loss"],
                        "classification": row["classification"],
                        "accuracy": row["accuracy"],
                        "win_white": row["win_white"],
                    }
                )
                progress = (idx + 1) / total

                if len(pending) >= flush_every or idx == total - 1:
                    await asyncio.to_thread(svc.persist_move_batch, analysis_id, pending)
                    await asyncio.to_thread(svc.update_progress, analysis_id, progress)
                    pending = []

                await self._publish(
                    analysis_id,
                    {
                        "type": "move",
                        "ply": mv.ply,
                        "eval_cp": row["eval_cp"],
                        "mate_in": row["mate_in"],
                        "cp_loss": row["cp_loss"],
                        "classification": row["classification"],
                        "motifs": row["motifs"],
                        "progress": round(progress, 4),
                    },
                )

            agg = await asyncio.to_thread(
                svc.finalize,
                analysis_id,
                per_move,
                opening.eco if opening else None,
                opening.name if opening else None,
            )

            # Best-effort: mine puzzles and build review reports. Never let a
            # post-processing failure mark the (successful) analysis as failed.
            try:
                from app.services.review import generate_review

                review = await asyncio.to_thread(generate_review, analysis_id)
                agg["puzzles"] = len(review["puzzle_ids"])
                agg["reports"] = len(review["report_ids"])
            except Exception:  # noqa: BLE001
                logger.exception("review generation failed for analysis %d", analysis_id)

            await self._publish(analysis_id, {"type": "done", **agg})
            logger.info("analysis %d complete (%d plies)", analysis_id, total)
        except Exception as exc:  # noqa: BLE001 - runner must not crash the worker
            logger.exception("analysis %d failed", analysis_id)
            await asyncio.to_thread(svc.mark_failed, analysis_id, str(exc))
            await self._publish(analysis_id, {"type": "failed", "error": str(exc)})

    async def _publish(self, analysis_id: int, event: dict) -> None:
        await self.bus.publish(analysis_topic(analysis_id), event)


def _build_row(
    mv: svc.MoveCtx, before: PositionEval, after: PositionEval, is_book: bool
) -> dict:
    """Derive the persisted per-move evaluation + classification + motifs."""
    white_mover = mv.side == "white"
    sign = 1 if white_mover else -1

    best_white = before.score.to_cp()
    played_white = after.score.to_cp()
    raw_loss = (best_white - played_white) if white_mover else (played_white - best_white)
    # Cap cp-loss so mate scores (±100000) don't blow up ACPL / averages —
    # standard practice; classification thresholds top out well below this.
    cp_loss = max(0, min(raw_loss, 1000))

    win_before = win_pct_for(before.score, white_mover)
    win_after = win_pct_for(after.score, white_mover)
    accuracy = move_accuracy(win_before, win_after)

    is_best = mv.uci == before.best_move_uci

    # Second-best line (for the "Great / only-move" test).
    second = before.lines[1] if len(before.lines) >= 2 else None
    second_cp_mover = second.score.to_cp() * sign if second else None
    second_win = win_pct_for(second.score, white_mover) if second else None

    # Best line is winning for the mover?
    best_is_winning = win_before >= 80.0 or (
        before.score.mate is not None and (before.score.mate > 0) == white_mover
    )

    # Sacrifice detection uses the PV that *starts with the played move*.
    played_line = next((ln for ln in before.lines if ln.move_uci == mv.uci), None)
    pv_for_sac = played_line.pv if played_line else (before.lines[0].pv if is_best else [])
    is_sacrifice = detect_sacrifice(mv.fen_before, pv_for_sac)

    motifs = detect_motifs(mv.fen_before, mv.uci)

    board = chess.Board(mv.fen_before)
    forced = board.legal_moves.count() == 1

    cls, _reason = classify_move(
        MoveContext(
            is_best=is_best,
            forced=forced,
            cp_loss=cp_loss,
            win_before=win_before,
            win_after=win_after,
            best_cp_mover=best_white * sign,
            best_is_winning=best_is_winning,
            is_book=is_book,
            is_sacrifice=is_sacrifice,
            second_cp_mover=second_cp_mover,
            second_win=second_win,
            motifs=motifs,
        )
    )

    return {
        "move_id": mv.id,
        "side": mv.side,
        "eval_cp": after.score.cp,
        "mate_in": after.score.mate,
        "best_move_uci": before.best_move_uci,
        "best_line": before.lines[0].pv if before.lines else [],
        "played_eval_cp": played_white if after.score.cp is not None else None,
        "cp_loss": cp_loss,
        "win_prob_before": round(win_before / 100.0, 4),
        "win_prob_after": round(win_after / 100.0, 4),
        "classification": cls.value,
        "is_book": is_book,
        "motifs": motifs,
        # carried for aggregates / accuracy (not persisted directly):
        "accuracy": accuracy,
        "win_white": round(100.0 * win_prob_white(max(-2000, min(2000, after.score.to_cp()))), 2),
    }
