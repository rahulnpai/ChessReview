"""Build structured engine facts for the coach from persisted analysis.

These synchronous readers turn DB rows into the small fact dicts the prompt
templates consume. The coach service calls them via ``asyncio.to_thread``.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from sqlalchemy import select

from app.core.db import session_scope
from app.models.analysis import Analysis
from app.models.game import Game
from app.models.move import Move
from app.services.analysis.scoring import move_accuracy
from app.services.review.helpers import (
    humanize_motifs,
    pawns,
    phase_of,
    uci_to_san_line,
)


def _move_label(move_number: int, side: str, san: str) -> str:
    return f"{move_number}.{'' if side == 'white' else '..'} {san}"


def move_facts(analysis_id: int, ply: int) -> dict | None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return None
        move = db.scalar(
            select(Move).where(Move.game_id == analysis.game_id, Move.ply == ply)
        )
        if move is None:
            return None
        best_line_san = (
            uci_to_san_line(move.fen_before, move.best_line) if move.best_line else []
        )
        best_san = best_line_san[0] if best_line_san else None
        return {
            "game_id": analysis.game_id,
            "analysis_id": analysis.id,
            "ply": move.ply,
            "move_number": move.move_number,
            "side": move.side,
            "played_san": move.san,
            "classification": move.classification or "move",
            "cp_loss_pawns": pawns(move.cp_loss),
            "best_san": best_san,
            "best_line_san": " ".join(best_line_san) if best_line_san else None,
            "eval_after_pawns": pawns(move.eval_cp) if move.eval_cp is not None else None,
            "motifs_text": humanize_motifs(move.motifs),
            "fen": move.fen_before,
        }


def _side_rows(db, analysis: Analysis, side: str) -> list[Move]:
    return list(
        db.scalars(
            select(Move)
            .where(Move.game_id == analysis.game_id, Move.side == side)
            .order_by(Move.ply)
        ).all()
    )


def side_facts(analysis_id: int, side: str) -> dict | None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return None
        game = db.get(Game, analysis.game_id)
        rows = _side_rows(db, analysis, side)
        if not rows:
            return None

        name = (game.white_name if side == "white" else game.black_name) or side
        counts = Counter(r.classification for r in rows if r.classification)

        # Accuracy per phase.
        phase_acc: dict[str, list[float]] = defaultdict(list)
        phase_loss: dict[str, int] = defaultdict(int)
        for r in rows:
            ph = phase_of(r.fen_before, r.is_book)
            acc = move_accuracy((r.win_prob_before or 0) * 100, (r.win_prob_after or 0) * 100)
            phase_acc[ph].append(acc)
            phase_loss[ph] += r.cp_loss or 0
        phase_acc_str = {p: round(sum(v) / len(v), 1) for p, v in phase_acc.items()}

        highlights = [
            _move_label(r.move_number, r.side, r.san)
            for r in rows
            if r.classification in ("brilliant", "great")
        ]
        errors = sorted(
            (r for r in rows if r.classification in ("mistake", "blunder", "miss")),
            key=lambda r: r.cp_loss or 0,
            reverse=True,
        )[:4]
        err_str = [
            f"{_move_label(r.move_number, r.side, r.san)} "
            f"({r.classification}, {pawns(-(r.cp_loss or 0))})"
            for r in errors
        ]
        missed = Counter(m for r in errors for m in (r.motifs or []))
        worst_phase = max(phase_loss, key=phase_loss.get) if phase_loss else "—"

        acc = analysis.white_accuracy if side == "white" else analysis.black_accuracy
        acpl = analysis.white_acpl if side == "white" else analysis.black_acpl
        return {
            "game_id": analysis.game_id,
            "name": name,
            "side": side,
            "accuracy": acc,
            "acpl": acpl,
            "class_counts": dict(counts),
            "phase_acc": phase_acc_str,
            "highlights": ", ".join(highlights) if highlights else None,
            "errors": "; ".join(err_str) if err_str else None,
            "worst_phase": worst_phase,
            "missed_motifs": humanize_motifs([m for m, _ in missed.most_common(3)]) or None,
        }


def opening_facts(analysis_id: int, side: str) -> dict | None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return None
        game = db.get(Game, analysis.game_id)
        rows = list(
            db.scalars(
                select(Move).where(Move.game_id == analysis.game_id).order_by(Move.ply)
            ).all()
        )
        opening_sans = [r.san for r in rows if r.is_book][:12]
        early_errors = [
            _move_label(r.move_number, r.side, r.san)
            for r in rows
            if r.side == side
            and not r.is_book
            and r.move_number <= 12
            and r.classification in ("inaccuracy", "mistake", "blunder")
        ]
        return {
            "game_id": analysis.game_id,
            "side": side,
            "eco": game.eco,
            "opening": game.opening_name,
            "opening_moves": " ".join(opening_sans) if opening_sans else None,
            "early_errors": ", ".join(early_errors) if early_errors else None,
        }


def phase_facts(analysis_id: int, side: str, phase: str) -> dict | None:
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return None
        rows = _side_rows(db, analysis, side)
        phase_rows = [r for r in rows if phase_of(r.fen_before, r.is_book) == phase]
        if not phase_rows:
            return {"game_id": analysis.game_id, "side": side, "phase_accuracy": None,
                    "errors": None, "motifs": None}
        accs = [
            move_accuracy((r.win_prob_before or 0) * 100, (r.win_prob_after or 0) * 100)
            for r in phase_rows
        ]
        errors = [
            f"{_move_label(r.move_number, r.side, r.san)} ({r.classification})"
            for r in phase_rows
            if r.classification in ("inaccuracy", "mistake", "blunder", "miss")
        ]
        motifs = Counter(m for r in phase_rows for m in (r.motifs or []))
        return {
            "game_id": analysis.game_id,
            "side": side,
            "phase_accuracy": round(sum(accs) / len(accs), 1),
            "errors": "; ".join(errors) if errors else None,
            "motifs": humanize_motifs([m for m, _ in motifs.most_common(3)]) or None,
        }
