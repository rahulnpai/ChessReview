"""PGN parsing + validation + metadata extraction.

Built on python-chess. Responsibilities:

* Split a PGN payload into individual games (batch import).
* Validate each game's move legality (python-chess raises/records on illegal
  SAN; we surface those as per-game errors rather than failing the whole batch).
* Walk the mainline to produce per-ply records with FEN-before / FEN-after,
  clocks (from ``[%clk ...]`` annotations), SAN and UCI.
* Extract the seven-tag roster plus ratings/titles/ECO/opening/time-control.
* Compute a stable de-duplication hash from the canonical move sequence.

Variations and comments are intentionally ignored — only the mainline is
imported. The parser never touches the database; persistence lives in
``importer.py``.
"""

from __future__ import annotations

import hashlib
import io
import logging
from dataclasses import dataclass, field

import chess
import chess.pgn

from app.core.logging import get_logger

logger = get_logger(__name__)

# python-chess logs illegal-move parse errors to its own logger at ERROR level.
# We already collect these via ``game.errors`` and report them per-game, so
# silence its logger to avoid duplicate noise on stderr.
logging.getLogger("chess.pgn").setLevel(logging.CRITICAL)

# Safety caps to bound a single import request.
MAX_GAMES = 1000
MAX_PLIES = 800  # ~400 full moves; longer games are almost certainly corrupt

_VALID_RESULTS = {"1-0", "0-1", "1/2-1/2", "*"}


@dataclass
class ParsedMove:
    ply: int  # 1-based half-move index
    move_number: int  # full-move number
    side: str  # "white" | "black"
    san: str
    uci: str
    fen_before: str
    fen_after: str
    clock_ms: int | None = None


@dataclass
class ParsedGame:
    white_name: str | None
    black_name: str | None
    white_rating: int | None
    black_rating: int | None
    white_title: str | None
    black_title: str | None
    event: str | None
    site: str | None
    round: str | None
    date_played: str | None
    result: str | None
    time_control: str | None
    eco: str | None
    opening_name: str | None
    ply_count: int
    pgn_raw: str
    pgn_hash: str
    moves: list[ParsedMove] = field(default_factory=list)


@dataclass
class ParseError:
    """A game that could not be parsed/validated, with its batch position."""

    index: int
    message: str
    white: str | None = None
    black: str | None = None


class PgnParseError(Exception):
    """Raised when the entire payload is unusable (e.g. contains no games)."""


# ── helpers ──────────────────────────────────────────────────────


def _clean(value: str | None) -> str | None:
    """Normalise a PGN header value, treating placeholders as missing."""
    if value is None:
        return None
    value = value.strip()
    if not value or value in {"?", "??", "????.??.??", "-"}:
        return None
    return value


def _parse_rating(value: str | None) -> int | None:
    value = _clean(value)
    if value and value.isdigit():
        return int(value)
    return None


def _normalise_result(value: str | None) -> str | None:
    value = _clean(value)
    return value if value in _VALID_RESULTS else None


def _canonical_hash(game: chess.pgn.Game, uci_moves: list[str]) -> str:
    """Stable hash for de-duplication.

    Combines the players/date/result/start-position with the full UCI move
    list so that re-importing the same game (even re-annotated) collapses to
    one row, while genuinely different games stay distinct.
    """
    h = game.headers
    start_fen = h.get("FEN", chess.STARTING_FEN)
    canonical = "|".join(
        [
            (h.get("White") or "").strip(),
            (h.get("Black") or "").strip(),
            (h.get("Date") or "").strip(),
            (h.get("Result") or "").strip(),
            start_fen,
            " ".join(uci_moves),
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _export_pgn(game: chess.pgn.Game) -> str:
    """Re-serialise a single game to a clean, normalised PGN string."""
    exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
    return game.accept(exporter)


def _parse_one(game: chess.pgn.Game, index: int) -> ParsedGame:
    """Convert a python-chess game into a :class:`ParsedGame`.

    Raises :class:`PgnParseError` for games that are empty or contain an
    illegal move (python-chess records these on ``game.errors``).
    """
    if game.errors:
        # python-chess collects move-parsing errors here (e.g. illegal SAN).
        raise PgnParseError(f"illegal/invalid move(s): {game.errors[0]}")

    headers = game.headers
    board = game.board()  # respects a [FEN] setup header if present

    moves: list[ParsedMove] = []
    uci_moves: list[str] = []
    node: chess.pgn.GameNode = game
    ply = 0

    while node.variations:
        next_node = node.variation(0)  # mainline only
        move = next_node.move
        if move is None:
            break
        if not board.is_legal(move):
            raise PgnParseError(f"illegal move at ply {ply + 1}")

        side = "white" if board.turn == chess.WHITE else "black"
        move_number = board.fullmove_number
        san = board.san(move)
        fen_before = board.fen()
        board.push(move)
        fen_after = board.fen()

        clock = next_node.clock()  # seconds from [%clk], or None
        clock_ms = int(round(clock * 1000)) if clock is not None else None

        ply += 1
        uci_moves.append(move.uci())
        moves.append(
            ParsedMove(
                ply=ply,
                move_number=move_number,
                side=side,
                san=san,
                uci=move.uci(),
                fen_before=fen_before,
                fen_after=fen_after,
                clock_ms=clock_ms,
            )
        )
        if ply > MAX_PLIES:
            raise PgnParseError(f"game exceeds {MAX_PLIES} plies")
        node = next_node

    if not moves:
        raise PgnParseError("game has no moves")

    return ParsedGame(
        white_name=_clean(headers.get("White")),
        black_name=_clean(headers.get("Black")),
        white_rating=_parse_rating(headers.get("WhiteElo")),
        black_rating=_parse_rating(headers.get("BlackElo")),
        white_title=_clean(headers.get("WhiteTitle")),
        black_title=_clean(headers.get("BlackTitle")),
        event=_clean(headers.get("Event")),
        site=_clean(headers.get("Site")),
        round=_clean(headers.get("Round")),
        date_played=_clean(headers.get("Date")),
        result=_normalise_result(headers.get("Result")),
        time_control=_clean(headers.get("TimeControl")),
        eco=_clean(headers.get("ECO")),
        opening_name=_clean(headers.get("Opening")),
        ply_count=len(moves),
        pgn_raw=_export_pgn(game),
        pgn_hash=_canonical_hash(game, uci_moves),
        moves=moves,
    )


def parse_pgn(text: str) -> tuple[list[ParsedGame], list[ParseError]]:
    """Parse a PGN payload into games and per-game errors.

    Returns ``(parsed_games, errors)``. A malformed game is recorded in
    ``errors`` and does not abort parsing of the remaining games. Raises
    :class:`PgnParseError` only when the payload contains no games at all.
    """
    if not text or not text.strip():
        raise PgnParseError("empty PGN payload")

    # Strip a UTF-8 BOM if present; python-chess is picky about leading bytes.
    text = text.lstrip("﻿")
    stream = io.StringIO(text)

    parsed: list[ParsedGame] = []
    errors: list[ParseError] = []
    index = 0

    while True:
        if index >= MAX_GAMES:
            errors.append(
                ParseError(index=index, message=f"import capped at {MAX_GAMES} games")
            )
            break
        try:
            game = chess.pgn.read_game(stream)
        except Exception as exc:  # defensive: reader should not raise, but guard
            logger.warning("PGN reader failed at index %d: %s", index, exc)
            errors.append(ParseError(index=index, message=f"unreadable game: {exc}"))
            break

        if game is None:
            break  # end of stream

        try:
            parsed.append(_parse_one(game, index))
        except PgnParseError as exc:
            errors.append(
                ParseError(
                    index=index,
                    message=str(exc),
                    white=_clean(game.headers.get("White")),
                    black=_clean(game.headers.get("Black")),
                )
            )
        index += 1

    if not parsed and not errors:
        raise PgnParseError("no games found in payload")

    return parsed, errors
