"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  getAnalysis,
  getAnalysisMoves,
  getGame,
  listPuzzles,
  listReports,
  startAnalysis,
} from "@/lib/api/client";
import { START_FEN } from "@/lib/format";
import type { AnalysisOut, GameSummary, MoveEval, Puzzle, ReportOut } from "@/types/api";

export interface GameReview {
  game: GameSummary | null;
  analysis: AnalysisOut | null;
  moves: MoveEval[];
  reports: ReportOut[];
  puzzles: Puzzle[];
  loading: boolean;
  error: string | null;

  currentPly: number;
  fen: string;
  selectedMove: MoveEval | null;
  lastMove: [string, string] | null;
  bestMove: [string, string] | null;

  goTo: (ply: number) => void;
  next: () => void;
  prev: () => void;
  first: () => void;
  last: () => void;
  refresh: () => void;
}

export function useGameReview(gameId: number): GameReview {
  const [game, setGame] = useState<GameSummary | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisOut | null>(null);
  const [moves, setMoves] = useState<MoveEval[]>([]);
  const [reports, setReports] = useState<ReportOut[]>([]);
  const [puzzles, setPuzzles] = useState<Puzzle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPly, setCurrentPly] = useState(0);

  const loadResults = useCallback(async (analysisId: number, gid: number) => {
    const [mv, rep, pz] = await Promise.all([
      getAnalysisMoves(analysisId),
      listReports(gid).catch(() => []),
      listPuzzles(gid).catch(() => []),
    ]);
    setMoves(mv.moves);
    setReports(rep);
    setPuzzles(pz);
  }, []);

  const refresh = useCallback(async () => {
    if (!analysis) return;
    const fresh = await getAnalysis(analysis.id);
    setAnalysis(fresh);
    if (fresh.status === "done") await loadResults(fresh.id, fresh.game_id);
  }, [analysis, loadResults]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const g = await getGame(gameId);
        if (cancelled) return;
        setGame(g);
        // Idempotent: returns the completed analysis or starts a new one.
        const { analysis: a } = await startAnalysis(gameId);
        if (cancelled) return;
        setAnalysis(a);
        if (a.status === "done") await loadResults(a.id, a.game_id);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load game");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [gameId, loadResults]);

  const n = moves.length;
  const goTo = useCallback((ply: number) => setCurrentPly(Math.max(0, Math.min(n, ply))), [n]);
  const next = useCallback(() => setCurrentPly((p) => Math.min(n, p + 1)), [n]);
  const prev = useCallback(() => setCurrentPly((p) => Math.max(0, p - 1)), []);
  const first = useCallback(() => setCurrentPly(0), []);
  const last = useCallback(() => setCurrentPly(n), [n]);

  const selectedMove = currentPly > 0 ? moves[currentPly - 1] ?? null : null;
  const fen = selectedMove ? selectedMove.fen_after : START_FEN;
  const lastMove = useMemo<[string, string] | null>(
    () => (selectedMove ? [selectedMove.uci.slice(0, 2), selectedMove.uci.slice(2, 4)] : null),
    [selectedMove],
  );
  const bestMove = useMemo<[string, string] | null>(
    () =>
      selectedMove?.best_move_uci
        ? [selectedMove.best_move_uci.slice(0, 2), selectedMove.best_move_uci.slice(2, 4)]
        : null,
    [selectedMove],
  );

  return {
    game, analysis, moves, reports, puzzles, loading, error,
    currentPly, fen, selectedMove, lastMove, bestMove,
    goTo, next, prev, first, last, refresh,
  };
}
