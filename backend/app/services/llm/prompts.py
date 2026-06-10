"""Prompt templates for the coaching features.

Every prompt injects *structured engine facts* and instructs the model to rely
only on them — the engine is the source of truth, the LLM only narrates. Three
audience levels (beginner / intermediate / advanced) tune tone and depth.

Each builder returns ``(system, user_prompt)``.
"""

from __future__ import annotations

from typing import Literal

Level = Literal["beginner", "intermediate", "advanced"]

_LEVEL_GUIDANCE: dict[str, str] = {
    "beginner": (
        "Your student is a BEGINNER (~800-1200). Use plain language, avoid jargon, "
        "explain any term you use, and keep it short (2-4 sentences)."
    ),
    "intermediate": (
        "Your student is an INTERMEDIATE player (~1400-1800). Use standard chess "
        "terminology and give concrete, practical reasoning (3-5 sentences)."
    ),
    "advanced": (
        "Your student is an ADVANCED player (2000+). Be precise and technical, "
        "reference concrete lines and imbalances, and don't over-explain basics."
    ),
}

_BASE_RULES = (
    "You are a chess coach. You are given engine analysis facts (evaluations, "
    "best moves, classifications). Base everything ONLY on these facts: never "
    "invent evaluations, moves, or lines, and never contradict the engine. "
    "Write clear prose without markdown headings."
)


def _system(level: Level) -> str:
    return f"{_BASE_RULES} {_LEVEL_GUIDANCE.get(level, _LEVEL_GUIDANCE['intermediate'])}"


# ── move explanation (beginner / intermediate / advanced) ────────


def explain_move(facts: dict, level: Level) -> tuple[str, str]:
    motif = facts.get("motifs_text")
    lines = [
        f"Position (FEN): {facts['fen']}",
        f"It is {facts['side']} to move (move {facts['move_number']}).",
        f"The player played {facts['played_san']}, which the engine classifies as "
        f"a {facts['classification']} (it lost about {facts['cp_loss_pawns']} pawns of "
        f"advantage).",
    ]
    if facts.get("best_san"):
        lines.append(f"The engine's best move was {facts['best_san']}.")
    if facts.get("best_line_san"):
        lines.append(f"Best line: {facts['best_line_san']}.")
    if motif:
        lines.append(f"The best move involves a {motif}.")
    if facts.get("eval_after_pawns") is not None:
        lines.append(
            f"Evaluation after the move played: {facts['eval_after_pawns']} "
            f"(positive favours White)."
        )
    lines.append(
        f"Explain why {facts['played_san']} is {_article(facts['classification'])} "
        f"{facts['classification']}, and what the better move achieves."
    )
    return _system(level), "\n".join(lines)


# ── strength / weakness analysis ─────────────────────────────────


def strength_analysis(facts: dict, level: Level) -> tuple[str, str]:
    lines = [
        f"Engine summary for {facts['name']} (playing {facts['side']}):",
        f"- Accuracy: {facts['accuracy']}%   Average centipawn loss: {facts['acpl']}",
        f"- Move quality: {facts['class_counts']}",
        f"- Accuracy by phase: {facts['phase_acc']}",
    ]
    if facts.get("highlights"):
        lines.append(f"- Best moments: {facts['highlights']}")
    lines.append(
        "Describe this player's main STRENGTHS in this game, based only on these facts."
    )
    return _system(level), "\n".join(lines)


def weakness_analysis(facts: dict, level: Level) -> tuple[str, str]:
    lines = [
        f"Engine summary for {facts['name']} (playing {facts['side']}):",
        f"- Accuracy: {facts['accuracy']}%   Average centipawn loss: {facts['acpl']}",
        f"- Move quality: {facts['class_counts']}",
        f"- Weakest phase: {facts['worst_phase']}",
    ]
    if facts.get("errors"):
        lines.append(f"- Key errors: {facts['errors']}")
    if facts.get("missed_motifs"):
        lines.append(f"- Tactical themes missed: {facts['missed_motifs']}")
    lines.append(
        "Identify this player's main WEAKNESSES and the concrete things to work on, "
        "based only on these facts."
    )
    return _system(level), "\n".join(lines)


# ── phase advice (opening / middlegame / endgame) ────────────────


def opening_advice(facts: dict, level: Level) -> tuple[str, str]:
    lines = [
        f"Opening played: {facts.get('eco') or '?'} {facts.get('opening') or ''}".rstrip(),
        f"Opening moves: {facts.get('opening_moves') or '—'}",
    ]
    if facts.get("early_errors"):
        lines.append(f"Inaccuracies in the opening: {facts['early_errors']}")
    lines.append(
        f"Give practical OPENING advice for {facts['side']} based only on these facts."
    )
    return _system(level), "\n".join(lines)


def phase_advice(facts: dict, level: Level, phase: str) -> tuple[str, str]:
    lines = [
        f"{phase.capitalize()} review for {facts['side']}:",
        f"- Accuracy in the {phase}: {facts.get('phase_accuracy', '—')}%",
    ]
    if facts.get("errors"):
        lines.append(f"- Errors: {facts['errors']}")
    if facts.get("motifs"):
        lines.append(f"- Tactical themes: {facts['motifs']}")
    lines.append(
        f"Give practical {phase.upper()} advice based only on these facts."
    )
    return _system(level), "\n".join(lines)


# ── free-form chat ───────────────────────────────────────────────


def chat_system(level: Level) -> str:
    return _system(level)


def _article(word: str | None) -> str:
    return "an" if word and word[0].lower() in "aeiou" else "a"
