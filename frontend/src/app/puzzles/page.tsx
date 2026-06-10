"use client";

import { Chess } from "chess.js";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Chessboard } from "@/components/board/Chessboard";
import { Button, Card, CardHeader, Spinner, cx } from "@/components/ui";
import { humanizeMotif } from "@/lib/format";
import { listGames, listPuzzles } from "@/lib/api/client";
import type { Puzzle } from "@/types/api";

type Verdict = "idle" | "progress" | "correct" | "wrong" | "revealed";

export default function PuzzlesPage() {
  const [puzzles, setPuzzles] = useState<Puzzle[]>([]);
  const [loading, setLoading] = useState(true);
  const [index, setIndex] = useState(0);
  const [verdict, setVerdict] = useState<Verdict>("idle");
  // Live board state: the position currently shown, and how many solution
  // half-moves have been played so far.
  const [fen, setFen] = useState<string>("");
  const [step, setStep] = useState(0);
  const replyTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const page = await listGames(25);
        const lists = await Promise.all(
          page.items.map((g) => listPuzzles(g.id).catch(() => [] as Puzzle[])),
        );
        setPuzzles(lists.flat());
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const puzzle = puzzles[index] ?? null;

  // Reset the live board to the starting position whenever the puzzle changes.
  useEffect(() => {
    if (replyTimer.current) clearTimeout(replyTimer.current);
    if (puzzle) {
      setFen(puzzle.fen);
      setStep(0);
      setVerdict("idle");
    }
  }, [puzzle]);

  // Clear any pending auto-reply on unmount.
  useEffect(() => () => {
    if (replyTimer.current) clearTimeout(replyTimer.current);
  }, []);

  const next = useCallback(() => {
    setIndex((i) => Math.min(puzzles.length - 1, i + 1));
  }, [puzzles.length]);
  const prev = useCallback(() => {
    setIndex((i) => Math.max(0, i - 1));
  }, []);
  const retry = useCallback(() => {
    if (replyTimer.current) clearTimeout(replyTimer.current);
    if (puzzle) {
      setFen(puzzle.fen);
      setStep(0);
      setVerdict("idle");
    }
  }, [puzzle]);

  // Apply a dropped move. If it matches the next solution move, commit it to the
  // board and auto-play the opponent's reply; otherwise snap back and flag it.
  const onMove = useCallback(
    (from: string, to: string): boolean => {
      if (!puzzle) return false;
      const expected = puzzle.solution_uci[step];
      if (!expected) return false; // line already complete

      const game = new Chess(fen || puzzle.fen);
      let move;
      try {
        move = game.move({ from, to, promotion: "q" });
      } catch {
        return false; // illegal move — snap back
      }
      if (!move) return false;

      const played = move.from + move.to + (move.promotion ?? "");
      const ok = played === expected || played.slice(0, 4) === expected.slice(0, 4);
      if (!ok) {
        setVerdict("wrong");
        return false; // wrong move — snap back, board unchanged
      }

      // Correct: commit the player's move so the piece actually moves.
      setFen(game.fen());
      const afterPlayer = step + 1;
      if (afterPlayer >= puzzle.solution_uci.length) {
        setStep(afterPlayer);
        setVerdict("correct");
        return true;
      }

      setStep(afterPlayer);
      setVerdict("progress");

      // Auto-play the opponent's reply after a short beat so the player sees
      // their move land first.
      const reply = puzzle.solution_uci[afterPlayer];
      const puzzleId = puzzle.id;
      replyTimer.current = setTimeout(() => {
        const g2 = new Chess(game.fen());
        try {
          const rm = g2.move({
            from: reply.slice(0, 2),
            to: reply.slice(2, 4),
            promotion: reply.slice(4) || "q",
          });
          if (!rm) return;
        } catch {
          return;
        }
        // Guard against the puzzle having been switched mid-timeout.
        setIndex((cur) => {
          if (puzzles[cur]?.id !== puzzleId) return cur;
          setFen(g2.fen());
          const afterReply = afterPlayer + 1;
          setStep(afterReply);
          if (afterReply >= puzzle.solution_uci.length) setVerdict("correct");
          return cur;
        });
      }, 350);

      return true;
    },
    [puzzle, fen, step, puzzles],
  );

  const orientation = puzzle?.side_to_move ?? "white";
  const solved = verdict === "correct" || verdict === "revealed";

  const verdictText = useMemo(() => {
    switch (verdict) {
      case "correct":
        return <span className="font-semibold text-best">✓ Correct! Solved.</span>;
      case "progress":
        return <span className="font-semibold text-best">✓ Good — keep going…</span>;
      case "wrong":
        return <span className="font-semibold text-blunder">✗ Not the best — try again.</span>;
      case "revealed":
        return <span className="font-semibold text-muted">Solution revealed.</span>;
      default:
        return <span className="text-muted">{puzzle?.side_to_move === "white" ? "White" : "Black"} to move — find the best move.</span>;
    }
  }, [verdict, puzzle]);

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <Spinner size={28} />
      </div>
    );
  }

  if (!puzzle) {
    return (
      <div className="mx-auto max-w-2xl text-center">
        <h1 className="text-2xl font-bold">Puzzle Training</h1>
        <p className="mt-4 text-sm text-muted">
          No puzzles yet. Review some games — puzzles are mined automatically from mistakes and
          blunders.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Puzzle Training</h1>
        <span className="text-sm text-muted">
          {index + 1} / {puzzles.length}
        </span>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(320px,520px)_1fr]">
        <div className="space-y-3">
          <Chessboard fen={fen || puzzle.fen} orientation={orientation} onMove={onMove} />
          <div className="flex items-center justify-between">
            <Button onClick={prev} disabled={index === 0}>
              ← Prev
            </Button>
            <span className="text-sm">{verdictText}</span>
            <Button onClick={next} disabled={index >= puzzles.length - 1}>
              Next →
            </Button>
          </div>
        </div>

        <Card>
          <CardHeader
            title="Puzzle"
            action={
              puzzle.rating ? (
                <span className="rounded bg-surface2 px-2 py-0.5 text-xs">Rating {puzzle.rating}</span>
              ) : null
            }
          />
          <div className="space-y-3 p-4 text-sm">
            {puzzle.themes && puzzle.themes.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {puzzle.themes.map((t) => (
                  <span key={t} className="rounded-full bg-surface2 px-2 py-0.5 text-xs">
                    {humanizeMotif(t)}
                  </span>
                ))}
              </div>
            )}

            <div className="flex gap-2">
              <Button variant="ghost" onClick={retry} disabled={step === 0 && verdict === "idle"}>
                Reset
              </Button>
              <Button variant="ghost" onClick={() => setVerdict("revealed")}>
                Show solution
              </Button>
            </div>

            <div className={cx("rounded-lg bg-surface2 p-3", !solved && "blur-sm select-none")}>
              <p className="text-xs text-muted">Solution</p>
              <p className="font-mono">{(puzzle.solution_san ?? puzzle.solution_uci).join(" ")}</p>
              {puzzle.explanation && <p className="mt-2 text-fg/90">{puzzle.explanation}</p>}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
