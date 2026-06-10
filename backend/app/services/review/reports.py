"""Review report generator.

Produces five deterministic, markdown reports per analysed game and stores them
in ``generated_reports``:

    white_summary · black_summary · accuracy_report · mistake_report ·
    improvement_report

The text is rule-based (no LLM) so it works fully offline; an LLM coach can
later replace/augment any kind via the same table. Regeneration replaces prior
reports of the same kind for the game.
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass

from sqlalchemy import delete, select

from app.core.db import session_scope
from app.core.logging import get_logger
from app.models.analysis import Analysis
from app.models.enums import ReportKind
from app.models.game import Game
from app.models.generated_report import GeneratedReport
from app.models.move import Move
from app.services.analysis.scoring import move_accuracy
from app.services.review.helpers import ERROR_CLASSES, humanize_motifs, pawns, phase_of

logger = get_logger(__name__)

MODEL_TAG = "review-engine/v1"

# Display order for move-quality breakdowns.
_CLASS_ORDER = [
    "brilliant", "great", "best", "excellent", "good", "book",
    "inaccuracy", "miss", "mistake", "blunder",
]
_CLASS_LABEL = {
    "brilliant": "Brilliant", "great": "Great", "best": "Best",
    "excellent": "Excellent", "good": "Good", "book": "Book",
    "inaccuracy": "Inaccuracy", "miss": "Missed win", "mistake": "Mistake",
    "blunder": "Blunder",
}


@dataclass
class _MoveRow:
    ply: int
    move_number: int
    side: str
    san: str
    classification: str | None
    cp_loss: int
    eval_cp: int | None
    mate_in: int | None
    best_san: str | None
    is_book: bool
    motifs: list[str]
    accuracy: float
    phase: str


@dataclass
class _Data:
    analysis: dict
    white_name: str
    black_name: str
    eco: str | None
    opening: str | None
    moves: list[_MoveRow]


def _load(analysis_id: int) -> _Data | None:
    from app.services.review.helpers import uci_to_san_line

    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return None
        game = db.get(Game, analysis.game_id)
        moves = db.scalars(
            select(Move).where(Move.game_id == analysis.game_id).order_by(Move.ply)
        ).all()

        rows: list[_MoveRow] = []
        for m in moves:
            wb = (m.win_prob_before or 0.0) * 100
            wa = (m.win_prob_after or 0.0) * 100
            best_san = None
            if m.best_move_uci:
                san_line = uci_to_san_line(m.fen_before, [m.best_move_uci], max_plies=1)
                best_san = san_line[0] if san_line else m.best_move_uci
            rows.append(
                _MoveRow(
                    ply=m.ply,
                    move_number=m.move_number,
                    side=m.side,
                    san=m.san,
                    classification=m.classification,
                    cp_loss=m.cp_loss or 0,
                    eval_cp=m.eval_cp,
                    mate_in=m.mate_in,
                    best_san=best_san,
                    is_book=m.is_book,
                    motifs=list(m.motifs or []),
                    accuracy=move_accuracy(wb, wa),
                    phase=phase_of(m.fen_before, m.is_book),
                )
            )
        return _Data(
            analysis={
                "id": analysis.id,
                "white_accuracy": analysis.white_accuracy,
                "black_accuracy": analysis.black_accuracy,
                "white_acpl": analysis.white_acpl,
                "black_acpl": analysis.black_acpl,
                "depth": analysis.depth,
                "engine": analysis.engine_version,
            },
            white_name=game.white_name or "White",
            black_name=game.black_name or "Black",
            eco=game.eco,
            opening=game.opening_name,
            moves=rows,
        )


def _move_label(r: _MoveRow) -> str:
    num = f"{r.move_number}.{'' if r.side == 'white' else '..'}"
    return f"{num} {r.san}"


# ── individual reports ───────────────────────────────────────────


def _side_summary(data: _Data, side: str) -> tuple[ReportKind, str, str]:
    name = data.white_name if side == "white" else data.black_name
    acc = data.analysis[f"{side}_accuracy"]
    acpl = data.analysis[f"{side}_acpl"]
    rows = [r for r in data.moves if r.side == side]
    counts = Counter(r.classification for r in rows if r.classification)

    lines = [
        f"# {side.capitalize()} — {name}",
        "",
        f"- **Accuracy:** {acc if acc is not None else '—'}%",
        f"- **Average centipawn loss:** {acpl if acpl is not None else '—'}",
        f"- **Opening:** {data.eco or '—'} {data.opening or ''}".rstrip(),
        "",
        "## Move quality",
    ]
    for cls in _CLASS_ORDER:
        if counts.get(cls):
            lines.append(f"- {_CLASS_LABEL[cls]}: {counts[cls]}")

    highlights = [r for r in rows if r.classification in ("brilliant", "great")]
    if highlights:
        lines += ["", "## Highlights"]
        lines += [
            f"- {_move_label(r)} — {_CLASS_LABEL[r.classification]}"
            f"{(' (' + humanize_motifs(r.motifs) + ')') if r.motifs else ''}"
            for r in highlights
        ]

    errors = sorted(
        (r for r in rows if r.classification in ("mistake", "blunder", "miss")),
        key=lambda r: r.cp_loss,
        reverse=True,
    )[:3]
    if errors:
        lines += ["", "## Costliest moments"]
        for r in errors:
            best = f" — best was {r.best_san}" if r.best_san else ""
            lines.append(
                f"- {_move_label(r)} ({_CLASS_LABEL[r.classification]}, {pawns(-r.cp_loss)}){best}"
            )

    kind = ReportKind.white_summary if side == "white" else ReportKind.black_summary
    return kind, f"{side.capitalize()} Summary — {name}", "\n".join(lines)


def _accuracy_report(data: _Data) -> tuple[ReportKind, str, str]:
    a = data.analysis
    lines = [
        "# Accuracy Report",
        "",
        "| Side | Accuracy | ACPL |",
        "| --- | --- | --- |",
        f"| {data.white_name} | {a['white_accuracy'] or '—'}% | {a['white_acpl'] or '—'} |",
        f"| {data.black_name} | {a['black_accuracy'] or '—'}% | {a['black_acpl'] or '—'} |",
        "",
        "## Accuracy by phase",
        "| Phase | White | Black |",
        "| --- | --- | --- |",
    ]
    by_phase: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in data.moves:
        by_phase[(r.phase, r.side)].append(r.accuracy)

    def phase_acc(phase: str, side: str) -> str:
        vals = by_phase.get((phase, side))
        return f"{round(sum(vals) / len(vals), 1)}%" if vals else "—"

    for phase in ("opening", "middlegame", "endgame"):
        if any(k[0] == phase for k in by_phase):
            lines.append(f"| {phase.capitalize()} | {phase_acc(phase, 'white')} | {phase_acc(phase, 'black')} |")

    lines += ["", f"_Analysed at depth {a['depth']} with {a['engine'] or 'the engine'}._"]
    return ReportKind.accuracy_report, "Accuracy Report", "\n".join(lines)


def _mistake_report(data: _Data) -> tuple[ReportKind, str, str]:
    errors = [r for r in data.moves if r.classification in ERROR_CLASSES]
    lines = ["# Mistakes & Blunders", ""]
    if not errors:
        lines.append("_No inaccuracies, mistakes, or blunders — a clean game._")
    else:
        lines += ["| Move | Side | Verdict | Swing | Best | Motifs |", "| --- | --- | --- | --- | --- | --- |"]
        for r in errors:
            lines.append(
                f"| {_move_label(r)} | {r.side} | {_CLASS_LABEL[r.classification]} "
                f"| {pawns(-r.cp_loss)} | {r.best_san or '—'} | {humanize_motifs(r.motifs) or '—'} |"
            )
    return ReportKind.mistake_report, "Mistake Report", "\n".join(lines)


def _improvement_report(data: _Data) -> tuple[ReportKind, str, str]:
    lines = ["# Improvement Suggestions", ""]
    for side in ("white", "black"):
        name = data.white_name if side == "white" else data.black_name
        rows = [r for r in data.moves if r.side == side]
        errors = [r for r in rows if r.classification in ("mistake", "blunder", "miss")]
        acc = data.analysis[f"{side}_accuracy"]
        bullets: list[str] = []

        blunders = sum(1 for r in errors if r.classification == "blunder")
        if blunders >= 3:
            bullets.append(
                f"{blunders} blunders — slow down on critical moves and double-check "
                "for hanging pieces and opponent threats before committing."
            )
        elif blunders:
            bullets.append(f"{blunders} blunder(s) decided key moments — review them above.")

        # Which phase leaked the most centipawns?
        phase_loss: dict[str, int] = defaultdict(int)
        for r in rows:
            phase_loss[r.phase] += r.cp_loss
        if phase_loss:
            worst = max(phase_loss, key=phase_loss.get)
            if phase_loss[worst] > 0:
                bullets.append(f"Most accuracy was lost in the **{worst}** — focus study there.")

        # Recurring tactical themes the player missed (from their errors).
        missed_motifs = Counter(m for r in errors for m in r.motifs)
        if missed_motifs:
            top = ", ".join(humanize_motifs([m]) for m, _ in missed_motifs.most_common(3))
            bullets.append(f"Recurring tactical themes against you: {top} — drill these patterns.")

        if acc is not None:
            if acc >= 90:
                bullets.append("Excellent overall accuracy — keep converting winning positions.")
            elif acc < 70:
                bullets.append("Accuracy under 70% — prioritise tactical training and blunder-checking.")

        if not bullets:
            bullets.append("Solid, consistent play — no recurring weakness stood out.")

        lines.append(f"## {name} ({side})")
        lines += [f"- {b}" for b in bullets]
        lines.append("")

    return ReportKind.improvement_report, "Improvement Report", "\n".join(lines).rstrip()


# ── orchestration ────────────────────────────────────────────────


def generate_reports_for_analysis(analysis_id: int) -> list[int]:
    """Generate and persist all five reports; returns the new report ids."""
    data = _load(analysis_id)
    if data is None or not data.moves:
        return []

    builders = [
        _side_summary(data, "white"),
        _side_summary(data, "black"),
        _accuracy_report(data),
        _mistake_report(data),
        _improvement_report(data),
    ]

    created: list[int] = []
    with session_scope() as db:
        analysis = db.get(Analysis, analysis_id)
        for kind, title, content in builders:
            # Replace any prior report of this kind for the game.
            db.execute(
                delete(GeneratedReport).where(
                    GeneratedReport.game_id == analysis.game_id,
                    GeneratedReport.kind == kind.value,
                )
            )
            report = GeneratedReport(
                game_id=analysis.game_id,
                analysis_id=analysis.id,
                kind=kind.value,
                model=MODEL_TAG,
                title=title,
                content_md=content,
                prompt_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            )
            db.add(report)
            db.flush()
            created.append(report.id)

    logger.info("generated %d report(s) for analysis %d", len(created), analysis_id)
    return created
