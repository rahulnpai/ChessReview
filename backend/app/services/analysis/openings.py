"""Opening detection and ECO lookup.

A compact, position-keyed opening book. Each known line is replayed once at
load time and every position along it is indexed by a *normalised* FEN
(placement + side-to-move + castling + en-passant — move counters dropped) so a
game can be matched regardless of move-order transpositions.

The built-in set covers common ECO codes; a larger book can be dropped in via a
TSV file (``eco<TAB>name<TAB>SAN moves``) pointed at by ``OPENINGS_TSV`` — if
present it is merged on top of the built-ins.

API:
* ``detect_opening(fen_after_list)`` — deepest opening a game follows.
* ``is_book_position(fen)`` — membership test (used for the Book classification).
* ``lookup_eco(code)`` — names registered under an ECO code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import chess

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class OpeningMatch:
    eco: str
    name: str
    depth: int  # number of plies that are "in book"


# (eco, name, SAN move sequence). Kept human-readable; FENs are derived on load.
ECO_LINES: list[tuple[str, str, str]] = [
    ("A00", "Uncommon Opening", "g3"),
    ("A04", "Réti Opening", "Nf3"),
    ("A10", "English Opening", "c4"),
    ("A40", "Queen's Pawn", "d4"),
    ("A45", "Trompowsky Attack", "d4 Nf6 Bg5"),
    ("B00", "King's Pawn", "e4"),
    ("B01", "Scandinavian Defense", "e4 d5"),
    ("B02", "Alekhine Defense", "e4 Nf6"),
    ("B07", "Pirc Defense", "e4 d6 d4 Nf6 Nc3 g6"),
    ("B10", "Caro-Kann Defense", "e4 c6"),
    ("B12", "Caro-Kann, Advance", "e4 c6 d4 d5 e5"),
    ("B20", "Sicilian Defense", "e4 c5"),
    ("B21", "Sicilian, Smith-Morra Gambit", "e4 c5 d4 cxd4 c3"),
    ("B22", "Sicilian, Alapin", "e4 c5 c3"),
    ("B27", "Sicilian, Hyperaccelerated Dragon", "e4 c5 Nf3 g6"),
    ("B30", "Sicilian, Rossolimo", "e4 c5 Nf3 Nc6 Bb5"),
    ("B33", "Sicilian, Sveshnikov", "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 Nf6 Nc3 e5"),
    ("B50", "Sicilian, Najdorf prep", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6"),
    ("C00", "French Defense", "e4 e6"),
    ("C02", "French, Advance", "e4 e6 d4 d5 e5"),
    ("C20", "King's Pawn Game", "e4 e5"),
    ("C23", "Bishop's Opening", "e4 e5 Bc4"),
    ("C25", "Vienna Game", "e4 e5 Nc3"),
    ("C30", "King's Gambit", "e4 e5 f4"),
    ("C42", "Petrov Defense", "e4 e5 Nf3 Nf6"),
    ("C44", "Scotch Game", "e4 e5 Nf3 Nc6 d4"),
    ("C45", "Scotch, main line", "e4 e5 Nf3 Nc6 d4 exd4 Nxd4"),
    ("C46", "Four Knights Game", "e4 e5 Nf3 Nc6 Nc3 Nf6"),
    ("C50", "Italian Game", "e4 e5 Nf3 Nc6 Bc4"),
    ("C53", "Giuoco Piano", "e4 e5 Nf3 Nc6 Bc4 Bc5 c3"),
    ("C55", "Two Knights Defense", "e4 e5 Nf3 Nc6 Bc4 Nf6"),
    ("C60", "Ruy Lopez", "e4 e5 Nf3 Nc6 Bb5"),
    ("C65", "Ruy Lopez, Berlin Defense", "e4 e5 Nf3 Nc6 Bb5 Nf6"),
    ("C68", "Ruy Lopez, Exchange", "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6"),
    ("C84", "Ruy Lopez, Closed", "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7"),
    ("D00", "Queen's Pawn Game", "d4 d5"),
    ("D02", "London System", "d4 d5 Nf3 Nf6 Bf4"),
    ("D06", "Queen's Gambit", "d4 d5 c4"),
    ("D10", "Slav Defense", "d4 d5 c4 c6"),
    ("D20", "Queen's Gambit Accepted", "d4 d5 c4 dxc4"),
    ("D30", "Queen's Gambit Declined", "d4 d5 c4 e6"),
    ("D70", "Neo-Grünfeld", "d4 Nf6 c4 g6 g3 d5"),
    ("D80", "Grünfeld Defense", "d4 Nf6 c4 g6 Nc3 d5"),
    ("E00", "Catalan / Indian", "d4 Nf6 c4 e6"),
    ("E12", "Queen's Indian Defense", "d4 Nf6 c4 e6 Nf3 b6"),
    ("E20", "Nimzo-Indian Defense", "d4 Nf6 c4 e6 Nc3 Bb4"),
    ("E60", "King's Indian Defense", "d4 Nf6 c4 g6 Nc3 Bg7"),
    ("E90", "King's Indian, Classical", "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O"),
]


def _normalise(fen: str) -> str:
    """Drop halfmove/fullmove counters: keep placement, turn, castling, ep."""
    return " ".join(fen.split(" ")[:4])


class OpeningBook:
    def __init__(self) -> None:
        # Every position along every line — used for book-move membership.
        self._positions: set[str] = set()
        # Only *final* positions of lines -> (eco, name, line_length). The game
        # is labelled by the deepest line it fully reaches, so a shared prefix
        # position is never mislabelled with an arbitrary deeper variation.
        self._endpoints: dict[str, tuple[str, str, int]] = {}
        # eco -> set of names
        self._by_eco: dict[str, set[str]] = {}
        self._load(ECO_LINES)
        self._load_tsv(os.environ.get("OPENINGS_TSV"))

    def _register(self, eco: str, name: str, san_moves: str) -> None:
        board = chess.Board()
        ply = 0
        last_key = None
        for san in san_moves.split():
            try:
                board.push_san(san)
            except ValueError:
                logger.warning("bad opening line %s %s at '%s'", eco, name, san)
                return
            ply += 1
            last_key = _normalise(board.fen())
            self._positions.add(last_key)
        if last_key is None:
            return
        # Register the line's terminal position as an endpoint (prefer the
        # longer line if two lines share a final position via transposition).
        existing = self._endpoints.get(last_key)
        if existing is None or ply > existing[2]:
            self._endpoints[last_key] = (eco, name, ply)
        self._by_eco.setdefault(eco, set()).add(name)

    def _load(self, lines: list[tuple[str, str, str]]) -> None:
        for eco, name, moves in lines:
            self._register(eco, name, moves)

    def _load_tsv(self, path: str | None) -> None:
        if not path or not os.path.exists(path):
            return
        try:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) >= 3:
                        self._register(parts[0], parts[1], parts[2])
            logger.info("loaded opening book from %s", path)
        except OSError as exc:
            logger.warning("could not read openings TSV %s: %s", path, exc)

    # ── public API ───────────────────────────────────────────────

    def is_book_position(self, fen: str) -> bool:
        return _normalise(fen) in self._positions

    def detect_opening(self, fen_after_list: list[str]) -> OpeningMatch | None:
        """Deepest *complete* opening the game reaches (scanning from the end)."""
        for idx in range(len(fen_after_list) - 1, -1, -1):
            hit = self._endpoints.get(_normalise(fen_after_list[idx]))
            if hit is not None:
                eco, name, _ = hit
                return OpeningMatch(eco=eco, name=name, depth=idx + 1)
        return None

    def lookup_eco(self, code: str) -> list[str]:
        return sorted(self._by_eco.get(code.upper(), set()))


# Process-wide singleton.
opening_book = OpeningBook()
