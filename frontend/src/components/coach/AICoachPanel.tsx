"use client";

import { useState } from "react";

import { Button, Card, CardHeader, Spinner, cx } from "@/components/ui";
import { Markdown } from "@/components/ui/Markdown";
import {
  ApiError,
  coachAdvice,
  coachStrengths,
  coachWeaknesses,
  explainMove,
} from "@/lib/api/client";
import type { Level, MoveEval, Phase, Side } from "@/types/api";

const LEVELS: Level[] = ["beginner", "intermediate", "advanced"];

export function AICoachPanel({
  analysisId,
  currentMove,
}: {
  analysisId: number | null;
  currentMove: MoveEval | null;
}) {
  const [level, setLevel] = useState<Level>("intermediate");
  const [side, setSide] = useState<Side>("white");
  const [text, setText] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(fn: () => Promise<{ text: string }>) {
    if (analysisId == null) return;
    setBusy(true);
    setError(null);
    setText("");
    try {
      const res = await fn();
      setText(res.text);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Coach unavailable. Is Ollama running?");
    } finally {
      setBusy(false);
    }
  }

  const disabled = busy || analysisId == null;

  return (
    <Card>
      <CardHeader
        title="AI Coach"
        action={
          <div className="flex gap-1">
            {LEVELS.map((l) => (
              <button
                key={l}
                onClick={() => setLevel(l)}
                className={cx(
                  "rounded px-2 py-0.5 text-[11px] capitalize transition",
                  level === l ? "bg-accent text-white" : "bg-surface2 text-muted hover:text-fg",
                )}
              >
                {l}
              </button>
            ))}
          </div>
        }
      />
      <div className="space-y-3 p-4">
        <div className="flex flex-wrap gap-2">
          <Button
            variant="primary"
            disabled={disabled || !currentMove}
            onClick={() => currentMove && run(() => explainMove(analysisId!, currentMove.ply, level))}
          >
            Explain move
          </Button>
          <Button disabled={disabled} onClick={() => run(() => coachStrengths(analysisId!, side, level))}>
            Strengths
          </Button>
          <Button disabled={disabled} onClick={() => run(() => coachWeaknesses(analysisId!, side, level))}>
            Weaknesses
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted">Advice:</span>
          {(["opening", "middlegame", "endgame"] as Phase[]).map((p) => (
            <Button key={p} disabled={disabled} onClick={() => run(() => coachAdvice(analysisId!, side, p, level))}>
              {p}
            </Button>
          ))}
          <select
            value={side}
            onChange={(e) => setSide(e.target.value as Side)}
            className="ml-auto rounded-lg border border-border bg-surface2 px-2 py-1 text-xs"
          >
            <option value="white">White</option>
            <option value="black">Black</option>
          </select>
        </div>

        <div className="min-h-[80px] rounded-lg bg-surface2 p-3 text-sm">
          {busy ? (
            <span className="flex items-center gap-2 text-muted">
              <Spinner /> Thinking locally…
            </span>
          ) : error ? (
            <span className="text-blunder">{error}</span>
          ) : text ? (
            <Markdown text={text} />
          ) : (
            <span className="text-muted">
              Ask the local coach (Qwen3) to explain a move or analyse strengths, weaknesses, and phase
              play. Runs entirely offline via Ollama.
            </span>
          )}
        </div>
      </div>
    </Card>
  );
}
