"""Tactical motif detection.

Given a position and the move just played, detect the tactical motifs the move
creates: fork, pin, skewer, discovered attack, double attack, deflection,
attraction, clearance, and back-rank tactics.

Detection is structural (python-chess board geometry), not engine-based, so it
is fast enough to run on every ply. The geometric motifs (fork / pin / skewer /
discovered / double-attack / back-rank) are precise; the "intent" motifs
(deflection / attraction / clearance) are necessarily heuristic and are
documented as such — they flag likely patterns, not proofs.

Every detector is defensive: any internal error is swallowed so motif detection
can never break analysis.
"""

from __future__ import annotations

import chess

from app.core.logging import get_logger

logger = get_logger(__name__)

PIECE_VALUE = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100,
}

# Motif name constants.
FORK = "fork"
PIN = "pin"
SKEWER = "skewer"
DISCOVERED_ATTACK = "discovered_attack"
DOUBLE_ATTACK = "double_attack"
DEFLECTION = "deflection"
ATTRACTION = "attraction"
CLEARANCE = "clearance"
BACK_RANK = "back_rank"


# ── low-level helpers ────────────────────────────────────────────


def _value(board: chess.Board, sq: int) -> int:
    piece = board.piece_at(sq)
    return PIECE_VALUE[piece.piece_type] if piece else 0


def _is_hanging(board: chess.Board, sq: int) -> bool:
    """True if the piece on ``sq`` can be profitably captured by the opponent."""
    piece = board.piece_at(sq)
    if piece is None:
        return False
    enemy = not piece.color
    attackers = board.attackers(enemy, sq)
    if not attackers:
        return False
    defenders = board.attackers(piece.color, sq)
    least_attacker = min(_value(board, a) for a in attackers)
    if least_attacker < PIECE_VALUE[piece.piece_type]:
        return True
    return len(attackers) > len(defenders)


def _valuable_target(board: chess.Board, sq: int, enemy: bool, by_value: int) -> bool:
    """Is the enemy piece on ``sq`` worth attacking (king / major-ish / hanging)?"""
    piece = board.piece_at(sq)
    if piece is None or piece.color != enemy:
        return False
    if piece.piece_type == chess.KING:
        return True
    if PIECE_VALUE[piece.piece_type] >= 3:
        return True
    # A lesser piece is worth winning only if it is at least as valuable as the
    # attacker, or undefended.
    if PIECE_VALUE[piece.piece_type] >= by_value:
        return True
    return not board.attackers(enemy, sq)


def _attacked_enemy_squares(board: chess.Board, from_sq: int, enemy: bool) -> set[int]:
    return {sq for sq in board.attacks(from_sq) if board.color_at(sq) == enemy}


def _newly_attacked(before: chess.Board, after: chess.Board, mover: bool) -> set[int]:
    """Enemy pieces attacked by the mover after the move but not before."""
    enemy = not mover
    out: set[int] = set()
    for sq in chess.SQUARES:
        if after.color_at(sq) == enemy and after.is_attacked_by(mover, sq):
            if not before.is_attacked_by(mover, sq):
                out.add(sq)
    return out


def _xray_pairs(board: chess.Board, color: bool) -> set[tuple[str, int, int]]:
    """Find (kind, front_sq, behind_sq) pin/skewer pairs for ``color``'s sliders.

    For each sliding piece, scan each ray: the first enemy piece is the
    *front*, the next piece behind it on the same ray is *behind*. If the
    behind piece is more valuable → pin (front shields a bigger piece); if the
    front piece is more valuable → skewer (front must move, exposing behind).
    """
    enemy = not color
    pairs: set[tuple[str, int, int]] = set()
    for sq in board.pieces(chess.BISHOP, color) | board.pieces(chess.ROOK, color) | board.pieces(chess.QUEEN, color):
        ptype = board.piece_type_at(sq)
        if ptype == chess.BISHOP:
            deltas = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        elif ptype == chess.ROOK:
            deltas = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        else:
            deltas = [(1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1)]
        f0, r0 = chess.square_file(sq), chess.square_rank(sq)
        for df, dr in deltas:
            f, r = f0 + df, r0 + dr
            front = None
            while 0 <= f <= 7 and 0 <= r <= 7:
                cur = chess.square(f, r)
                piece = board.piece_at(cur)
                if piece is not None:
                    if front is None:
                        if piece.color != enemy:
                            break  # blocked by own piece — no x-ray
                        front = cur
                    else:
                        if piece.color == enemy:
                            fv, bv = _value(board, front), _value(board, cur)
                            # Only count meaningful alignments: a pin shields a
                            # rook/queen/king; a skewer wins a >= minor behind a
                            # major/king. This filters pawn-tail noise.
                            if bv > fv and bv >= 5:
                                pairs.add((PIN, front, cur))
                            elif fv > bv and fv >= 5 and bv >= 3:
                                pairs.add((SKEWER, front, cur))
                        break
                f += df
                r += dr
    return pairs


# ── motif detectors ──────────────────────────────────────────────


def _detect_fork(after: chess.Board, to_sq: int, mover: bool) -> bool:
    if _is_hanging(after, to_sq):  # a "fork" that hangs the forker is just a blunder
        return False
    moved_val = _value(after, to_sq)
    enemy = not mover
    targets = [
        sq
        for sq in _attacked_enemy_squares(after, to_sq, enemy)
        if _valuable_target(after, sq, enemy, moved_val)
    ]
    return len(targets) >= 2


def _detect_double_attack(newly: set[int]) -> bool:
    return len(newly) >= 2


def _detect_discovered(
    before: chess.Board, after: chess.Board, move: chess.Move, mover: bool, newly: set[int]
) -> bool:
    """A newly attacked target reached by a slider *through* the vacated square."""
    sliders = (
        after.pieces(chess.BISHOP, mover)
        | after.pieces(chess.ROOK, mover)
        | after.pieces(chess.QUEEN, mover)
    )
    for target in newly:
        for s in sliders:
            if s == move.to_square:
                continue  # that's the moved piece (direct, not discovered)
            between = chess.SquareSet(chess.between(s, target))
            if target in after.attacks(s) and move.from_square in between:
                return True
    return False


def _detect_back_rank(after: chess.Board, mover: bool) -> bool:
    enemy = not mover
    king_sq = after.king(enemy)
    if king_sq is None:
        return False
    back_rank = 7 if enemy == chess.BLACK else 0
    if chess.square_rank(king_sq) != back_rank:
        return False
    # King's forward escape squares (one rank toward the centre).
    fwd = 6 if enemy == chess.BLACK else 1
    kf = chess.square_file(king_sq)
    escapes = [chess.square(f, fwd) for f in (kf - 1, kf, kf + 1) if 0 <= f <= 7]
    trapped = all(
        after.piece_at(sq) is not None or after.is_attacked_by(mover, sq) for sq in escapes
    )
    if not trapped:
        return False
    # A major piece giving check along the back rank.
    if after.is_check():
        for checker in after.attackers(mover, king_sq):
            if (
                after.piece_type_at(checker) in (chess.ROOK, chess.QUEEN)
                and chess.square_rank(checker) == back_rank
            ):
                return True
    return False


def _detect_deflection(before: chess.Board, after: chess.Board, mover: bool) -> bool:
    """Attacking the *sole* defender of a valuable attacked enemy piece (overload).

    Tight by design: the guarded piece must be worth winning and have exactly
    one defender, which the move then attacks — the textbook deflection.
    """
    enemy = not mover
    for e_sq in chess.SQUARES:
        if before.color_at(e_sq) != enemy or not before.is_attacked_by(mover, e_sq):
            continue
        if _value(before, e_sq) < 3:  # only bother for >= minor pieces
            continue
        defenders = before.attackers(enemy, e_sq)
        if len(defenders) != 1:
            continue
        d = next(iter(defenders))
        if after.color_at(d) == enemy and after.is_attacked_by(mover, d):
            return True
    return False


def _detect_attraction(after: chess.Board, to_sq: int, mover: bool) -> bool:
    """A sacrificial check — luring a defender/king onto the capturing square."""
    return after.is_check() and _is_hanging(after, to_sq)


def _detect_clearance(
    before: chess.Board, after: chess.Board, move: chess.Move, mover: bool
) -> bool:
    """A capture/sacrifice that vacates a square for a friendly piece to use.

    Restricted to captures (the classic clearance sacrifice) and to enabling an
    attack on a real target (king or >= minor), to avoid flagging quiet moves.
    """
    if not before.is_capture(move):
        return False
    from_sq = move.from_square
    if after.piece_at(from_sq) is not None:
        return False
    enemy = not mover
    for s in (
        after.pieces(chess.BISHOP, mover)
        | after.pieces(chess.ROOK, mover)
        | after.pieces(chess.QUEEN, mover)
        | after.pieces(chess.KNIGHT, mover)
    ):
        if s == move.to_square or from_sq not in after.attacks(s):
            continue  # piece can't move to the vacated square
        # Would it hit a valuable enemy target from there?
        probe = after.copy(stack=False)
        piece = probe.piece_at(s)
        probe.remove_piece_at(s)
        probe.set_piece_at(from_sq, piece)
        for tgt in probe.attacks(from_sq):
            if _valuable_target(probe, tgt, enemy, _value(probe, from_sq)):
                return True
    return False


def detect_motifs(fen_before: str, uci_move: str) -> list[str]:
    """Return the list of tactical motifs created by ``uci_move`` in the position."""
    motifs: list[str] = []
    try:
        before = chess.Board(fen_before)
        move = chess.Move.from_uci(uci_move)
        if move not in before.legal_moves:
            return []
        mover = before.turn
        after = before.copy(stack=False)
        after.push(move)
        to_sq = move.to_square

        newly = _newly_attacked(before, after, mover)

        if _detect_fork(after, to_sq, mover):
            motifs.append(FORK)
        if _detect_double_attack(newly):
            motifs.append(DOUBLE_ATTACK)
        if _detect_discovered(before, after, move, mover, newly):
            motifs.append(DISCOVERED_ATTACK)

        new_pairs = _xray_pairs(after, mover) - _xray_pairs(before, mover)
        if any(kind == PIN for kind, _, _ in new_pairs):
            motifs.append(PIN)
        if any(kind == SKEWER for kind, _, _ in new_pairs):
            motifs.append(SKEWER)

        if _detect_back_rank(after, mover):
            motifs.append(BACK_RANK)
        if _detect_deflection(before, after, mover):
            motifs.append(DEFLECTION)
        if _detect_attraction(after, to_sq, mover):
            motifs.append(ATTRACTION)
        if _detect_clearance(before, after, move, mover):
            motifs.append(CLEARANCE)
    except Exception:  # noqa: BLE001 - detection must never break analysis
        logger.debug("motif detection failed for %s / %s", fen_before, uci_move, exc_info=True)
        return motifs
    return motifs
