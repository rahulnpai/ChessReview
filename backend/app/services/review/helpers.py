"""Shared helpers for review generation: SAN rendering, phase, motif prose."""

from __future__ import annotations

import chess

# Classifications that constitute a "learnable error" worth a puzzle / report.
ERROR_CLASSES = {"inaccuracy", "mistake", "blunder", "miss"}
PUZZLE_CLASSES = {"mistake", "blunder", "miss"}

_MOTIF_LABEL = {
    "fork": "fork",
    "pin": "pin",
    "skewer": "skewer",
    "discovered_attack": "discovered attack",
    "double_attack": "double attack",
    "deflection": "deflection",
    "attraction": "attraction",
    "clearance": "clearance",
    "back_rank": "back-rank tactic",
}


def uci_to_san_line(fen: str, uci_list: list[str], max_plies: int = 8) -> list[str]:
    """Render a UCI line as SAN from a starting FEN (stops at first illegal)."""
    board = chess.Board(fen)
    out: list[str] = []
    for u in uci_list[:max_plies]:
        try:
            move = chess.Move.from_uci(u)
        except ValueError:
            break
        if move not in board.legal_moves:
            break
        out.append(board.san(move))
        board.push(move)
    return out


def humanize_motifs(motifs: list[str] | None) -> str:
    """'fork and pin' from ['fork','pin']."""
    if not motifs:
        return ""
    labels = [_MOTIF_LABEL.get(m, m) for m in motifs]
    if len(labels) == 1:
        return labels[0]
    return ", ".join(labels[:-1]) + " and " + labels[-1]


def phase_of(fen: str, is_book: bool) -> str:
    """Coarse game phase: opening (book) / endgame (light material) / middlegame."""
    if is_book:
        return "opening"
    board = chess.Board(fen)
    non_pawn = sum(
        len(board.pieces(pt, c))
        for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
        for c in (chess.WHITE, chess.BLACK)
    )
    return "endgame" if non_pawn <= 6 else "middlegame"


def pawns(cp: int | None) -> str:
    """Render centipawns as a signed pawn string."""
    if cp is None:
        return "?"
    return f"{cp / 100:+.2f}"
