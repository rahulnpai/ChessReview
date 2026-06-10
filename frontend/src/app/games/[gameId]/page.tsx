"use client";

import Link from "next/link";
import { useState } from "react";

import { Chessboard } from "@/components/board/Chessboard";
import { AICoachPanel } from "@/components/coach/AICoachPanel";
import { AccuracyPanel } from "@/components/review/AccuracyPanel";
import { EvalBar } from "@/components/review/EvalBar";
import { EvaluationGraph } from "@/components/review/EvaluationGraph";
import { MoveList } from "@/components/review/MoveList";
import { ReviewPanel } from "@/components/review/ReviewPanel";
import { SummaryPanel } from "@/components/review/SummaryPanel";
import { Button, Card, CardHeader, ProgressBar, Spinner } from "@/components/ui";
import { useAnalysisStream } from "@/hooks/useAnalysisStream";
import { useGameReview } from "@/hooks/useGameReview";
import { useKeyboardNav } from "@/hooks/useKeyboardNav";

export default function GameReviewPage({ params }: { params: { gameId: string } }) {
  const gameId = Number(params.gameId);
  const r = useGameReview(gameId);
  const [orientation, setOrientation] = useState<"white" | "black">("white");

  const analyzing = r.analysis != null && r.analysis.status !== "done" && r.analysis.status !== "failed";
  const stream = useAnalysisStream(r.analysis?.id ?? null, analyzing, r.refresh);

  useKeyboardNav({
    onPrev: r.prev,
    onNext: r.next,
    onFirst: r.first,
    onLast: r.last,
    onFlip: () => setOrientation((o) => (o === "white" ? "black" : "white")),
  });

  if (r.loading) {
    return (
      <div className="flex justify-center py-20">
        <Spinner size={28} />
      </div>
    );
  }
  if (r.error) {
    return (
      <div className="mx-auto max-w-lg text-center">
        <p className="text-blunder">{r.error}</p>
        <Link href="/history" className="mt-3 inline-block text-sm text-accent">
          ← Back to history
        </Link>
      </div>
    );
  }

  const progress = analyzing ? (stream.progress || r.analysis?.progress || 0) : 1;

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">
            {(r.game?.white_name ?? "White")} vs {(r.game?.black_name ?? "Black")}
          </h1>
          <p className="text-sm text-muted">
            {r.game?.eco ? `${r.game.eco} · ` : ""}
            {r.game?.opening_name ?? "Unknown opening"} · {r.game?.result ?? "*"}
          </p>
        </div>
        <Link href="/history" className="text-sm text-accent">
          ← History
        </Link>
      </div>

      {/* Analysis progress */}
      {analyzing && (
        <Card className="p-3">
          <div className="mb-2 flex items-center justify-between text-sm">
            <span className="flex items-center gap-2">
              <Spinner /> Analysing game…
              {stream.lastPly ? ` move ${Math.ceil(stream.lastPly / 2)}` : ""}
            </span>
            <span className="tabular-nums text-muted">{Math.round(progress * 100)}%</span>
          </div>
          <ProgressBar value={progress} />
        </Card>
      )}
      {r.analysis?.status === "failed" && (
        <Card className="p-3 text-sm text-blunder">
          Analysis failed: {r.analysis.error_msg ?? "unknown error"}
        </Card>
      )}

      {/* Main 3-column layout */}
      <div className="grid gap-4 xl:grid-cols-3">
        {/* Board column */}
        <div className="space-y-3">
          <div className="flex gap-2">
            <div className="h-[clamp(280px,38vw,560px)] shrink-0">
              <EvalBar move={r.selectedMove} orientation={orientation} />
            </div>
            <div className="min-w-0 flex-1">
              <Chessboard
                fen={r.fen}
                orientation={orientation}
                lastMove={r.lastMove}
                bestMove={r.bestMove}
              />
            </div>
          </div>
          <div className="flex items-center justify-center gap-2">
            <Button onClick={r.first} aria-label="First">⏮</Button>
            <Button onClick={r.prev} aria-label="Previous">◀</Button>
            <Button onClick={r.next} aria-label="Next">▶</Button>
            <Button onClick={r.last} aria-label="Last">⏭</Button>
            <Button variant="ghost" onClick={() => setOrientation((o) => (o === "white" ? "black" : "white"))}>
              ⟲ Flip
            </Button>
          </div>
          <p className="text-center text-xs text-muted">
            Use ← → to step moves, ↑ ↓ to jump to start/end, F to flip.
          </p>
        </div>

        {/* Middle column: graph + move list + review */}
        <div className="space-y-4">
          <Card>
            <CardHeader title="Evaluation" />
            <div className="p-2">
              <EvaluationGraph moves={r.moves} currentPly={r.currentPly} onSelect={r.goTo} />
            </div>
          </Card>
          <Card>
            <CardHeader title="Moves" />
            <MoveList moves={r.moves} currentPly={r.currentPly} onSelect={r.goTo} />
          </Card>
          <ReviewPanel move={r.selectedMove} />
        </div>

        {/* Right column: accuracy + coach + summary */}
        <div className="space-y-4">
          <AccuracyPanel analysis={r.analysis} />
          <AICoachPanel analysisId={r.analysis?.id ?? null} currentMove={r.selectedMove} />
          <SummaryPanel reports={r.reports} />
        </div>
      </div>
    </div>
  );
}
