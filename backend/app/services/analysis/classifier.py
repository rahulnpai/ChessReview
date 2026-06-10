"""Move classification — the full Chess.com-style review labels.

Produces exactly one label per move from a :class:`MoveContext`, plus a short
human reason. The decision is deterministic and engine-driven (the LLM never
participates), built from win-probability deltas (mover POV) backed by
centipawn loss, with structural signals for the special labels:

    Book            move is in the opening book
    Brilliant (!!)  a sound sacrifice that keeps the game good
    Great (!)       the only move that holds the advantage
    Missed Win      a clearly winning chance was let slip
    Best            the engine's top move
    Excellent / Good / Inaccuracy / Mistake / Blunder  — by win% lost

Win% is on a 0..100 scale from the mover's perspective. ``win_before`` is the
position's value with best play; ``win_after`` is its value after the move.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import chess

from app.models.enums import MoveClassification

# Material values for sacrifice detection (king excluded).
_MAT = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def _material_balance(board: chess.Board, color: bool) -> int:
    own = sum(_MAT[pt] * len(board.pieces(pt, color)) for pt in _MAT)
    opp = sum(_MAT[pt] * len(board.pieces(pt, not color)) for pt in _MAT)
    return own - opp


def detect_sacrifice(
    fen_before: str, pv_uci: list[str], max_plies: int = 8, threshold: int = 2
) -> bool:
    """True if the mover's material balance dips by >= ``threshold`` along the PV.

    Replays the principal variation (which begins with the played move) and
    tracks the mover's material balance. A real sacrifice shows a dip of at
    least a couple of points — temporary (regained) or permanent — distinct
    from a normal capture, which only ever improves the balance.
    """
    if not pv_uci:
        return False
    board = chess.Board(fen_before)
    mover = board.turn
    start = _material_balance(board, mover)
    min_balance = start
    for uci in pv_uci[:max_plies]:
        try:
            board.push(chess.Move.from_uci(uci))
        except (ValueError, AssertionError):
            break
        min_balance = min(min_balance, _material_balance(board, mover))
    return (start - min_balance) >= threshold

# Win% drop thresholds (mover POV, percentage points) for the main spectrum.
T_EXCELLENT = 2.0
T_GOOD = 5.0
T_INACCURACY = 10.0
T_MISTAKE = 20.0

# Special-label gates.
WINNING_WIN_PCT = 80.0       # "clearly winning" threshold
LOST_WINNING_PCT = 55.0      # below this the win is considered let slip
GREAT_GAP_CP = 120           # best must beat 2nd-best by this (mover POV cp)
GREAT_2ND_MAX_WIN = 55.0     # ...and the 2nd-best must be only ~equal at best
BRILLIANT_MAX_CPLOSS = 30    # a brilliancy must be (near-)best
BRILLIANT_MIN_WIN = 45.0     # ...and not leave the mover worse than ~equal


@dataclass
class MoveContext:
    is_best: bool
    forced: bool                 # only one legal move
    cp_loss: int                 # centipawns lost vs. best (mover POV, >= 0)
    win_before: float            # mover-POV win% with best play
    win_after: float             # mover-POV win% after the played move
    best_cp_mover: int           # mover-POV cp of the best line
    best_is_winning: bool        # best move keeps a clearly winning position
    is_book: bool = False
    is_sacrifice: bool = False
    second_cp_mover: int | None = None   # mover-POV cp of the 2nd-best line
    second_win: float | None = None      # mover-POV win% of the 2nd-best line
    motifs: list[str] = field(default_factory=list)

    @property
    def win_drop(self) -> float:
        return max(0.0, self.win_before - self.win_after)

    @property
    def has_only_move(self) -> bool:
        """True when exactly one move holds the advantage (others are much worse)."""
        if self.second_cp_mover is None or self.second_win is None:
            return False
        gap = self.best_cp_mover - self.second_cp_mover
        return (
            gap >= GREAT_GAP_CP
            and self.second_win <= GREAT_2ND_MAX_WIN
            and (self.win_before - self.second_win) >= 15.0
        )


def classify_move(ctx: MoveContext) -> tuple[MoveClassification, str]:
    """Return ``(classification, reason)`` for a move."""
    C = MoveClassification

    if ctx.is_book:
        return C.book, "opening theory"

    # Brilliant: a sound sacrifice that is (near-)best and keeps the game good.
    if (
        ctx.is_sacrifice
        and (ctx.is_best or ctx.cp_loss <= BRILLIANT_MAX_CPLOSS)
        and ctx.win_after >= BRILLIANT_MIN_WIN
    ):
        return C.brilliant, "a strong sacrifice"

    # Great: the only move that preserves the advantage.
    if ctx.is_best and not ctx.forced and ctx.has_only_move:
        return C.great, "the only move that holds"

    # Missed win: a clearly winning chance was thrown away (but not necessarily
    # losing). Takes precedence over the mistake/blunder labels in this context.
    if (
        not ctx.is_best
        and ctx.best_is_winning
        and ctx.win_after <= LOST_WINNING_PCT
        and ctx.win_drop >= T_INACCURACY
    ):
        return C.miss, "missed a winning continuation"

    if ctx.is_best or ctx.forced:
        return C.best, "best move" if not ctx.forced else "only legal move"

    drop = ctx.win_drop
    if drop <= T_EXCELLENT:
        return C.excellent, "nearly best"
    if drop <= T_GOOD:
        return C.good, "a good move"
    if drop <= T_INACCURACY:
        return C.inaccuracy, "an inaccuracy"
    if drop <= T_MISTAKE:
        return C.mistake, "a mistake"
    return C.blunder, "a blunder"
