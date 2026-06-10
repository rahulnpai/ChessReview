"use client";

import { Chess } from "chess.js";
import { useCallback, useEffect, useRef, useState } from "react";

import { getEngineMove, evaluatePosition, savePlayedGame } from "@/lib/api/client";
import { PIECE_VALUE, pgnTimeControl, type TimeControl } from "@/lib/play";
import type { MoveEval, Side } from "@/types/api";

export type Phase = "setup" | "playing" | "over";

export interface PlayConfig {
  elo: number;
  playerColor: Side;
  timeControl: TimeControl;
}

export interface PlayStatus {
  over: boolean;
  result: string | null; // "1-0" | "0-1" | "1/2-1/2" | null
  reason: string | null; // checkmate, stalemate, resignation, time, ...
  inCheck: boolean;
  winner: Side | "draw" | null;
}

export interface CapturedState {
  byWhite: string[]; // black pieces white has captured
  byBlack: string[]; // white pieces black has captured
  diff: number; // material balance (>0 = white ahead)
}

export interface EvalScore {
  cp: number | null;
  mate: number | null;
}

const EMPTY_STATUS: PlayStatus = {
  over: false,
  result: null,
  reason: null,
  inCheck: false,
  winner: null,
};

function computeStatus(game: Chess): PlayStatus {
  const inCheck = game.inCheck();
  if (game.isCheckmate()) {
    const winner: Side = game.turn() === "w" ? "black" : "white";
    return {
      over: true,
      result: winner === "white" ? "1-0" : "0-1",
      reason: "checkmate",
      inCheck: true,
      winner,
    };
  }
  const draw = (reason: string): PlayStatus => ({
    over: true,
    result: "1/2-1/2",
    reason,
    inCheck: false,
    winner: "draw",
  });
  if (game.isStalemate()) return draw("stalemate");
  if (game.isThreefoldRepetition()) return draw("threefold repetition");
  if (game.isInsufficientMaterial()) return draw("insufficient material");
  if (game.isDrawByFiftyMoves()) return draw("fifty-move rule");
  if (game.isDraw()) return draw("draw");
  return { over: false, result: null, reason: inCheck ? "check" : null, inCheck, winner: null };
}

function toMoveEvals(game: Chess): MoveEval[] {
  return game.history({ verbose: true }).map((m, i) => ({
    ply: i + 1,
    side: (m.color === "w" ? "white" : "black") as Side,
    san: m.san,
    uci: m.from + m.to + (m.promotion ?? ""),
    fen_before: m.before,
    fen_after: m.after,
    clock_ms: null,
    eval_cp: null,
    mate_in: null,
    best_move_uci: null,
    best_line: null,
    cp_loss: null,
    win_prob_before: null,
    win_prob_after: null,
    classification: null,
    is_book: false,
    motifs: null,
  }));
}

function computeCaptured(game: Chess): CapturedState {
  const byWhite: string[] = [];
  const byBlack: string[] = [];
  let diff = 0;
  for (const m of game.history({ verbose: true })) {
    if (!m.captured) continue;
    if (m.color === "w") {
      byWhite.push(m.captured);
      diff += PIECE_VALUE[m.captured] ?? 0;
    } else {
      byBlack.push(m.captured);
      diff -= PIECE_VALUE[m.captured] ?? 0;
    }
  }
  return { byWhite, byBlack, diff };
}

export interface PlayGame {
  phase: Phase;
  config: PlayConfig | null;
  fen: string;
  orientation: Side;
  moves: MoveEval[];
  turn: Side;
  status: PlayStatus;
  thinking: boolean;
  evalScore: EvalScore | null;
  lastMove: [string, string] | null;
  clock: { whiteMs: number; blackMs: number; unlimited: boolean };
  captured: CapturedState;
  savedGameId: number | null;
  message: string | null;
  error: string | null;

  start: (config: PlayConfig) => void;
  restart: () => void;
  exit: () => void;
  onMove: (from: string, to: string) => boolean;
  resign: () => void;
  offerDraw: () => void;
  saveGame: () => void;
  exportPgn: () => void;
  retry: () => void;
}

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export function usePlayGame(): PlayGame {
  const gameRef = useRef(new Chess());
  const configRef = useRef<PlayConfig | null>(null);

  const [phase, setPhase] = useState<Phase>("setup");
  const [fen, setFen] = useState(START_FEN);
  const [moves, setMoves] = useState<MoveEval[]>([]);
  const [turn, setTurn] = useState<Side>("white");
  const [status, setStatus] = useState<PlayStatus>(EMPTY_STATUS);
  const [thinking, setThinking] = useState(false);
  const [evalScore, setEvalScore] = useState<EvalScore | null>(null);
  const [lastMove, setLastMove] = useState<[string, string] | null>(null);
  const [captured, setCaptured] = useState<CapturedState>({ byWhite: [], byBlack: [], diff: 0 });
  const [clock, setClock] = useState({ whiteMs: 0, blackMs: 0, unlimited: true });
  const [savedGameId, setSavedGameId] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0); // bumps to retrigger the engine effect

  // Clock refs (authoritative; display derived on each tick).
  const clockRef = useRef({ whiteMs: 0, blackMs: 0 });
  const turnStartRef = useRef<number>(0);
  const engineBusyRef = useRef(false);
  const savedRef = useRef(false);
  const evalSeqRef = useRef(0);
  const endRef = useRef<(s: PlayStatus) => void>(() => {});

  const engineColor = (): Side =>
    configRef.current?.playerColor === "white" ? "black" : "white";

  // ── PGN + persistence ──────────────────────────────────────────
  const buildPgn = useCallback((result: string): string => {
    const cfg = configRef.current;
    const g = gameRef.current;
    const date = new Date().toISOString().slice(0, 10).replace(/-/g, ".");
    const whiteIsPlayer = cfg?.playerColor === "white";
    const elo = String(cfg?.elo ?? "");
    g.header(
      "Event", "Play vs Computer",
      "Site", "Local",
      "Date", date,
      "Round", "-",
      "White", whiteIsPlayer ? "You" : `Stockfish (${elo})`,
      "Black", whiteIsPlayer ? `Stockfish (${elo})` : "You",
      "WhiteElo", whiteIsPlayer ? "?" : elo,
      "BlackElo", whiteIsPlayer ? elo : "?",
      "Result", result,
      "TimeControl", cfg ? pgnTimeControl(cfg.timeControl) : "-",
    );
    return g.pgn();
  }, []);

  const persist = useCallback(
    async (result: string, announce: boolean) => {
      try {
        const pgn = buildPgn(result);
        const res = await savePlayedGame(pgn);
        setSavedGameId(res.game_id);
        if (announce) setMessage(res.duplicate ? "Game already saved." : "Game saved to match history.");
      } catch (e) {
        setMessage(e instanceof Error ? `Save failed: ${e.message}` : "Save failed.");
      }
    },
    [buildPgn],
  );

  // ── end of game ────────────────────────────────────────────────
  const endGame = useCallback(
    (final: PlayStatus) => {
      setStatus(final);
      setPhase("over");
      setThinking(false);
      engineBusyRef.current = false;
      if (!savedRef.current && gameRef.current.history().length > 0) {
        savedRef.current = true;
        void persist(final.result ?? "*", false); // auto-save completed games
      }
    },
    [persist],
  );
  endRef.current = endGame;

  // ── eval bar fetch (full strength, debounced by seq) ───────────
  const fetchEval = useCallback(async (position: string) => {
    const seq = ++evalSeqRef.current;
    try {
      const ev = await evaluatePosition(position, 12, 1);
      if (seq === evalSeqRef.current) setEvalScore({ cp: ev.score.cp, mate: ev.score.mate });
    } catch {
      /* eval is best-effort; ignore */
    }
  }, []);

  // ── commit a move that has already been pushed to gameRef ──────
  const afterMove = useCallback(() => {
    const g = gameRef.current;
    const cfg = configRef.current;
    const now = Date.now();

    // Clock accounting: the side that just moved is the opposite of whose turn it now is.
    if (cfg && !cfg.timeControl.unlimited) {
      const mover: Side = g.turn() === "w" ? "black" : "white";
      const elapsed = now - turnStartRef.current;
      const key = mover === "white" ? "whiteMs" : "blackMs";
      clockRef.current[key] = Math.max(0, clockRef.current[key] - elapsed) + cfg.timeControl.incSec * 1000;
      turnStartRef.current = now;
      setClock({ ...clockRef.current, unlimited: false });
    }

    const verbose = g.history({ verbose: true });
    const last = verbose[verbose.length - 1];
    setFen(g.fen());
    setMoves(toMoveEvals(g));
    setCaptured(computeCaptured(g));
    setTurn(g.turn() === "w" ? "white" : "black");
    setLastMove(last ? [last.from, last.to] : null);

    const st = computeStatus(g);
    setStatus(st);
    if (st.over) {
      endGame(st);
    } else {
      void fetchEval(g.fen());
      setVersion((v) => v + 1); // let the engine effect re-evaluate whose turn it is
    }
  }, [endGame, fetchEval]);

  // ── player move (from the board) ───────────────────────────────
  const onMove = useCallback(
    (from: string, to: string): boolean => {
      const cfg = configRef.current;
      const g = gameRef.current;
      if (!cfg || phase !== "playing" || status.over || thinking) return false;
      const playerTurn: Side = g.turn() === "w" ? "white" : "black";
      if (playerTurn !== cfg.playerColor) return false;
      try {
        g.move({ from, to, promotion: "q" });
      } catch {
        return false; // illegal — snap back
      }
      setMessage(null);
      afterMove();
      return true;
    },
    [phase, status.over, thinking, afterMove],
  );

  // ── engine move ────────────────────────────────────────────────
  const requestEngineMove = useCallback(async () => {
    const cfg = configRef.current;
    const g = gameRef.current;
    if (!cfg) return;
    engineBusyRef.current = true;
    setThinking(true);
    const fenNow = g.fen();
    try {
      const res = await getEngineMove(fenNow, cfg.elo);
      // Position may have been reset (new game) while we were thinking.
      if (gameRef.current !== g || g.fen() !== fenNow) return;
      g.move({ from: res.uci.slice(0, 2), to: res.uci.slice(2, 4), promotion: res.uci.slice(4) || "q" });
      setThinking(false);
      engineBusyRef.current = false;
      afterMove();
    } catch (e) {
      setThinking(false);
      engineBusyRef.current = false;
      setError(e instanceof Error ? e.message : "Engine error");
    }
  }, [afterMove]);

  // Trigger the engine whenever it is its turn.
  useEffect(() => {
    if (phase !== "playing" || status.over || thinking || error) return;
    if (engineBusyRef.current) return;
    if (turn === engineColor()) void requestEngineMove();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, turn, status.over, thinking, error, version, requestEngineMove]);

  // ── clock ticking ──────────────────────────────────────────────
  useEffect(() => {
    if (phase !== "playing" || status.over) return;
    const cfg = configRef.current;
    if (!cfg || cfg.timeControl.unlimited) return;
    const id = setInterval(() => {
      const active: Side = gameRef.current.turn() === "w" ? "white" : "black";
      const key = active === "white" ? "whiteMs" : "blackMs";
      const remaining = clockRef.current[key] - (Date.now() - turnStartRef.current);
      if (remaining <= 0) {
        clockRef.current[key] = 0;
        setClock({ ...clockRef.current, unlimited: false });
        const winner: Side = active === "white" ? "black" : "white";
        endRef.current({
          over: true,
          result: winner === "white" ? "1-0" : "0-1",
          reason: "time",
          inCheck: false,
          winner,
        });
        return;
      }
      setClock({
        whiteMs: active === "white" ? remaining : clockRef.current.whiteMs,
        blackMs: active === "black" ? remaining : clockRef.current.blackMs,
        unlimited: false,
      });
    }, 200);
    return () => clearInterval(id);
  }, [phase, status.over]);

  // ── lifecycle ──────────────────────────────────────────────────
  const start = useCallback(
    (config: PlayConfig) => {
      configRef.current = config;
      gameRef.current = new Chess();
      const baseMs = config.timeControl.unlimited ? 0 : config.timeControl.baseSec * 1000;
      clockRef.current = { whiteMs: baseMs, blackMs: baseMs };
      turnStartRef.current = Date.now();
      engineBusyRef.current = false;
      savedRef.current = false;
      evalSeqRef.current++;
      setClock({ whiteMs: baseMs, blackMs: baseMs, unlimited: !!config.timeControl.unlimited });
      setFen(gameRef.current.fen());
      setMoves([]);
      setCaptured({ byWhite: [], byBlack: [], diff: 0 });
      setTurn("white");
      setStatus(EMPTY_STATUS);
      setThinking(false);
      setEvalScore({ cp: 20, mate: null });
      setLastMove(null);
      setSavedGameId(null);
      setMessage(null);
      setError(null);
      setPhase("playing");
      setVersion((v) => v + 1);
    },
    [],
  );

  const restart = useCallback(() => {
    if (configRef.current) start(configRef.current);
  }, [start]);

  const exit = useCallback(() => {
    setPhase("setup");
    setError(null);
    setMessage(null);
  }, []);

  const retry = useCallback(() => {
    engineBusyRef.current = false;
    setError(null);
    setVersion((v) => v + 1);
  }, []);

  const resign = useCallback(() => {
    const cfg = configRef.current;
    if (!cfg || status.over) return;
    const winner: Side = cfg.playerColor === "white" ? "black" : "white";
    endGame({
      over: true,
      result: winner === "white" ? "1-0" : "0-1",
      reason: "resignation",
      inCheck: false,
      winner,
    });
  }, [status.over, endGame]);

  const offerDraw = useCallback(async () => {
    const cfg = configRef.current;
    if (!cfg || status.over || thinking) return;
    setMessage("Offering a draw…");
    // Decide acceptance from the engine's perspective.
    let score = evalScore;
    if (!score) {
      try {
        const ev = await evaluatePosition(gameRef.current.fen(), 10, 1);
        score = { cp: ev.score.cp, mate: ev.score.mate };
      } catch {
        score = { cp: 0, mate: null };
      }
    }
    const eng = engineColor();
    const sign = eng === "white" ? 1 : -1;
    const engMate = score.mate != null ? score.mate * sign : null;
    const engCp = score.cp != null ? score.cp * sign : 0;
    const accepts = engMate == null && engCp <= 60; // engine isn't clearly better
    if (accepts) {
      endGame({ over: true, result: "1/2-1/2", reason: "draw agreed", inCheck: false, winner: "draw" });
      setMessage("Stockfish accepts the draw.");
    } else {
      setMessage("Stockfish declines the draw and plays on.");
    }
  }, [status.over, thinking, evalScore, endGame]);

  const saveGame = useCallback(() => {
    if (gameRef.current.history().length === 0) return;
    void persist(status.result ?? "*", true);
  }, [persist, status.result]);

  const exportPgn = useCallback(() => {
    const pgn = buildPgn(status.result ?? "*");
    const blob = new Blob([pgn], { type: "application/x-chess-pgn" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `play-vs-computer-${Date.now()}.pgn`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }, [buildPgn, status.result]);

  return {
    phase,
    config: configRef.current,
    fen,
    orientation: configRef.current?.playerColor ?? "white",
    moves,
    turn,
    status,
    thinking,
    evalScore,
    lastMove,
    clock,
    captured,
    savedGameId,
    message,
    error,
    start,
    restart,
    exit,
    onMove,
    resign,
    offerDraw,
    saveGame,
    exportPgn,
    retry,
  };
}
