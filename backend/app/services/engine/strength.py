"""Elo-to-engine-parameter mapping and human-like move selection.

Two regimes, split at :data:`HUMAN_MAX_ELO`:

* **Engine tier (>= 1400)** — Stockfish's own ``UCI_LimitStrength`` + ``UCI_Elo``
  do the work. ``UCI_Elo`` is clamped to the binary's supported range
  (1320–3190 on Stockfish 16), so the very top ratings all play at ceiling.

* **Human tier (<= 1200)** — ``UCI_Elo`` cannot go below 1320, so weakening it
  there is impossible. Instead we search **shallow** for a wide set of candidate
  moves (MultiPV) at *full* strength — giving us honest evaluations — and then
  deliberately sample a move from that set according to a per-Elo error profile.
  The result is realistic beginner play: occasional inaccuracies, mistakes and
  outright blunders, plus the weak tactics/endgames that fall out naturally from
  a 1–8 ply search. This is the "play like a human" goal, not merely a throttled
  engine.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from app.services.engine.types import MATE_SCORE, PvLine

# Ratings at or below this use the human-like sampler; above it use UCI_Elo.
HUMAN_MAX_ELO = 1200

# Stockfish's UCI_Elo accepts only this range; requests are clamped.
SF_ELO_MIN = 1320
SF_ELO_MAX = 3190

# The Elo rungs the UI offers (kept in sync with the frontend).
SUPPORTED_ELOS: tuple[int, ...] = (
    200, 400, 600, 800, 1000, 1200,
    1400, 1600, 1800, 2000, 2200,
    2500, 2800, 3000, 3200, 3500,
)


@dataclass(frozen=True)
class HumanProfile:
    """Per-Elo weak-play parameters for the human-like sampler.

    ``depth`` is the (shallow) search depth. The probabilities are the chance of
    *intending* a blunder / mistake / inaccuracy on a given move; whatever
    probability is left over is a "best" (near-optimal) move. Centipawn-loss
    bands define which candidate moves qualify for each error class.
    """

    depth: int
    p_blunder: float
    p_mistake: float
    p_inaccuracy: float


# Tuned so that lower ratings blunder more, mistake more and search shallower.
_HUMAN_PROFILES: dict[int, HumanProfile] = {
    200:  HumanProfile(depth=1, p_blunder=0.45, p_mistake=0.27, p_inaccuracy=0.15),
    400:  HumanProfile(depth=2, p_blunder=0.34, p_mistake=0.28, p_inaccuracy=0.18),
    600:  HumanProfile(depth=3, p_blunder=0.24, p_mistake=0.26, p_inaccuracy=0.22),
    800:  HumanProfile(depth=4, p_blunder=0.15, p_mistake=0.23, p_inaccuracy=0.26),
    1000: HumanProfile(depth=6, p_blunder=0.09, p_mistake=0.18, p_inaccuracy=0.28),
    1200: HumanProfile(depth=8, p_blunder=0.05, p_mistake=0.13, p_inaccuracy=0.28),
}

# Centipawn-loss bands (relative to the best candidate, mover's POV).
_INACCURACY = (50, 150)
_MISTAKE = (150, 350)
_BLUNDER_MIN = 350

# How many candidate lines to ask for in the human tier (wide enough that bad
# moves are actually available to choose from at shallow depth).
HUMAN_MULTIPV = 8


@dataclass(frozen=True)
class EngineParams:
    """Resolved engine settings for one move request."""

    is_human: bool
    depth: int
    multipv: int
    limit_strength: bool
    uci_elo: int | None
    movetime_ms: int | None


def nearest_supported_elo(elo: int) -> int:
    """Snap an arbitrary Elo to the closest supported rung."""
    return min(SUPPORTED_ELOS, key=lambda e: abs(e - elo))


def params_for_elo(elo: int) -> EngineParams:
    """Translate a target Elo into concrete engine search parameters."""
    if elo <= HUMAN_MAX_ELO:
        profile = _HUMAN_PROFILES.get(elo) or _HUMAN_PROFILES[nearest_human_elo(elo)]
        return EngineParams(
            is_human=True,
            depth=profile.depth,
            multipv=HUMAN_MULTIPV,
            limit_strength=False,
            uci_elo=None,
            movetime_ms=None,
        )
    # Engine tier: let Stockfish limit itself. Give stronger settings more time
    # so high ratings feel deliberate without ever blocking the request.
    uci_elo = max(SF_ELO_MIN, min(SF_ELO_MAX, elo))
    movetime = 150 + int((elo - HUMAN_MAX_ELO) / 3500 * 1200)  # ~150..~1200 ms
    return EngineParams(
        is_human=False,
        depth=24,  # ceiling; movetime is the real limiter
        multipv=1,
        limit_strength=True,
        uci_elo=uci_elo,
        movetime_ms=movetime,
    )


def nearest_human_elo(elo: int) -> int:
    human = [e for e in SUPPORTED_ELOS if e <= HUMAN_MAX_ELO]
    return min(human, key=lambda e: abs(e - elo))


def _mover_cp(line: PvLine, white_to_move: bool) -> int:
    """Collapse a White-POV line score to centipawns from the mover's POV."""
    cp = line.score.to_cp(MATE_SCORE)
    return cp if white_to_move else -cp


def choose_human_move(
    lines: list[PvLine],
    elo: int,
    side_to_move: str,
    rng: random.Random | None = None,
) -> PvLine:
    """Pick a move for the human tier from MultiPV candidates.

    Rolls the per-Elo error profile to decide whether this move should be a
    blunder / mistake / inaccuracy / best, then chooses a candidate whose
    centipawn loss (vs. the best line, mover's POV) falls in the matching band.
    Falls back to progressively milder bands when the intended one is empty
    (e.g. in forced positions), guaranteeing a legal return.
    """
    rng = rng or random
    if not lines:
        raise ValueError("no candidate lines to choose from")

    white_to_move = side_to_move == "white"
    best_cp = _mover_cp(lines[0], white_to_move)
    # (line, centipawn loss vs best) — loss >= 0, best line has loss 0.
    scored = [(ln, best_cp - _mover_cp(ln, white_to_move)) for ln in lines]

    profile = _HUMAN_PROFILES.get(elo) or _HUMAN_PROFILES[nearest_human_elo(elo)]

    in_band = lambda lo, hi: [ln for ln, loss in scored if lo <= loss < hi]
    buckets = {
        "blunder": [ln for ln, loss in scored if loss >= _BLUNDER_MIN],
        "mistake": in_band(*_MISTAKE),
        "inaccuracy": in_band(*_INACCURACY),
        "best": [ln for ln, loss in scored if loss < _INACCURACY[0]],
    }

    roll = rng.random()
    if roll < profile.p_blunder:
        order = ("blunder", "mistake", "inaccuracy", "best")
    elif roll < profile.p_blunder + profile.p_mistake:
        order = ("mistake", "inaccuracy", "blunder", "best")
    elif roll < profile.p_blunder + profile.p_mistake + profile.p_inaccuracy:
        order = ("inaccuracy", "mistake", "best", "blunder")
    else:
        order = ("best", "inaccuracy", "mistake", "blunder")

    for name in order:
        if buckets[name]:
            return rng.choice(buckets[name])
    return lines[0]  # unreachable: "best" always contains lines[0]
