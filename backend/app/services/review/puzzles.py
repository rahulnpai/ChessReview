"""Puzzle generator.

For every mistake / blunder / missed-win in an analysed game, mine a tactics
puzzle from the position *before* the error: the side to move is the player who
erred, and the solution is the engine's best line (what should have been
played). Each puzzle stores the FEN, the UCI + SAN solution, detected themes, a
difficulty estimate, and a deterministic explanation.

Idempotent: de-duplicates on ``(game_id, fen)`` so re-running adds nothing new.
"""

from __future__ import annotations

from sqlalchemy import select

from app.core.db import session_scope
from app.core.logging import get_logger
from app.models.analysis import Analysis
from app.models.generated_puzzle import GeneratedPuzzle
from app.models.move import Move
from app.services.analysis.motifs import detect_motifs
from app.services.review.helpers import (
    PUZZLE_CLASSES,
    humanize_motifs,
    pawns,
    uci_to_san_line,
)

logger = get_logger(__name__)

# Skip near-trivial errors — only mine positions with a clear better move.
MIN_CP_LOSS = 100
# Strong tactical themes that make a puzzle harder to spot.
_HARD_MOTIFS = {"fork", "skewer", "discovered_attack", "double_attack"}
_MEDIUM_MOTIFS = {"back_rank", "deflection", "attraction", "clearance", "pin"}


def _estimate_rating(cp_loss: int, solution_uci: list[str], motifs: list[str]) -> int:
    """Heuristic difficulty (≈ puzzle rating). Documented as approximate."""
    rating = 1100
    if len(solution_uci) >= 3:
        rating += 150
    if len(solution_uci) >= 5:
        rating += 150
    if any(m in _HARD_MOTIFS for m in motifs):
        rating += 200
    elif any(m in _MEDIUM_MOTIFS for m in motifs):
        rating += 120
    # A very large swing usually means a more obvious tactic.
    if cp_loss >= 500:
        rating -= 150
    return max(700, min(2200, rating))


def _build_explanation(move: Move, best_san: str, motifs: list[str], solution_san: list[str]) -> str:
    swing = pawns(move.cp_loss)
    cls = move.classification
    if cls == "miss":
        lead = (
            f"Move {move.move_number}: {move.san} missed a winning chance "
            f"(evaluation swing {swing})."
        )
    else:
        article = "an" if cls and cls[0] in "aeiou" else "a"
        lead = f"Move {move.move_number}: {move.san} was {article} {cls} ({swing})."

    best_part = f" The best move was {best_san}"
    if motifs:
        best_part += f", exploiting a {humanize_motifs(motifs)}"
    best_part += "."

    line_part = ""
    if len(solution_san) > 1:
        line_part = " Best line: " + " ".join(solution_san) + "."
    return lead + best_part + line_part


def generate_puzzles_for_analysis(analysis_id: int) -> list[int]:
    """Create puzzles for all qualifying errors in the analysed game."""
    created: list[int] = []
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return []

        moves = db.scalars(
            select(Move).where(Move.game_id == analysis.game_id).order_by(Move.ply)
        ).all()

        for m in moves:
            if m.classification not in PUZZLE_CLASSES:
                continue
            if not m.best_move_uci or not m.best_line:
                continue
            if (m.cp_loss or 0) < MIN_CP_LOSS:
                continue
            # De-dup on position within the game.
            exists = db.scalar(
                select(GeneratedPuzzle.id).where(
                    GeneratedPuzzle.game_id == analysis.game_id,
                    GeneratedPuzzle.fen == m.fen_before,
                )
            )
            if exists is not None:
                continue

            solution_uci = list(m.best_line) if m.best_line else [m.best_move_uci]
            solution_san = uci_to_san_line(m.fen_before, solution_uci)
            # Themes come from the *solution* move (the tactic to find).
            sol_motifs = detect_motifs(m.fen_before, m.best_move_uci)
            best_san = solution_san[0] if solution_san else m.best_move_uci

            puzzle = GeneratedPuzzle(
                game_id=analysis.game_id,
                move_id=m.id,
                fen=m.fen_before,
                side_to_move=m.side,
                solution_uci=solution_uci,
                solution_san=solution_san,
                themes=sol_motifs or None,
                rating=_estimate_rating(m.cp_loss or 0, solution_uci, sol_motifs),
                explanation=_build_explanation(m, best_san, sol_motifs, solution_san),
                source="generated",
            )
            db.add(puzzle)
            db.flush()
            created.append(puzzle.id)

    logger.info("generated %d puzzle(s) for analysis %d", len(created), analysis_id)
    return created
