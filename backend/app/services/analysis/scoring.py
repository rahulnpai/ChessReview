"""Deterministic move scoring: win probability, cp-loss, classification.

All inputs are White-POV centipawn values; helpers convert to the mover's
perspective where needed. This module is pure (no IO) and unit-testable.

Note: ``brilliant`` / ``great`` / ``miss`` / ``book`` require extra signals
(sacrifice detection, opening book, opponent-blunder context) and are produced
by a later milestone. This baseline classifier covers the cp-loss spectrum.
"""

from __future__ import annotations

import math

from app.services.engine.types import Score

# Logistic constant from the Lichess win%/centipawn fit.
_K = 0.00368208


def win_prob_white(cp: int) -> float:
    """White win expectancy in [0, 1] from a White-POV centipawn score."""
    return 1.0 / (1.0 + math.exp(-_K * cp))


def win_pct_for(score: Score, white_to_move: bool) -> float:
    """Mover-POV win percentage (0..100) from a White-POV score."""
    cp = max(-2000, min(2000, score.to_cp()))  # clamp mate/huge for a sane %
    white_pct = 100.0 * win_prob_white(cp)
    return white_pct if white_to_move else 100.0 - white_pct


def move_accuracy(win_before: float, win_after: float) -> float:
    """Per-move accuracy (0..100) from the mover's win% before/after.

    Uses the Lichess accuracy curve over the win-percent drop. A move that does
    not lose win% scores ~100.
    """
    delta = max(0.0, win_before - win_after)
    acc = 103.1668 * math.exp(-0.04354 * delta) - 3.1669
    return max(0.0, min(100.0, acc))


def acpl(cp_losses: list[int]) -> int | None:
    """Average centipawn loss for a set of moves (one side)."""
    if not cp_losses:
        return None
    return round(sum(cp_losses) / len(cp_losses))


def _stdev(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mean = sum(xs) / n
    return math.sqrt(sum((x - mean) ** 2 for x in xs) / n)


def _harmonic_mean(xs: list[float]) -> float:
    safe = [max(x, 1e-6) for x in xs]
    return len(safe) / sum(1.0 / x for x in safe)


def game_accuracies(
    win_white: list[float], accuracies: list[float], sides: list[str]
) -> tuple[float | None, float | None]:
    """Per-side game accuracy (0..100) using a volatility-weighted scheme.

    Following the Lichess approach: weight each move by the local volatility
    (rolling stdev of the White-POV win% sequence), then average the weighted
    mean with the harmonic mean of move accuracies. Volatile phases (sharp
    positions) count more, so a single blunder in a calm game is penalised.

    ``win_white`` / ``accuracies`` / ``sides`` are per-ply and aligned.
    """
    n = len(win_white)
    if n == 0:
        return None, None

    window = max(2, min(8, n // 10))
    weights: list[float] = []
    for i in range(n):
        hi = min(n, max(i + 1, window))
        lo = max(0, hi - window)
        weights.append(min(12.0, max(0.5, _stdev(win_white[lo:hi]))))

    def side_acc(side: str) -> float | None:
        idx = [i for i in range(n) if sides[i] == side]
        if not idx:
            return None
        accs = [accuracies[i] for i in idx]
        ws = [weights[i] for i in idx]
        weighted = sum(a * w for a, w in zip(accs, ws)) / sum(ws) if sum(ws) else sum(accs) / len(accs)
        harmonic = _harmonic_mean(accs)
        return round(max(0.0, min(100.0, (weighted + harmonic) / 2)), 1)

    return side_acc("white"), side_acc("black")
