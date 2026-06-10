"use client";

import { useMemo, useState } from "react";

import { Button, Card, CardHeader, cx } from "@/components/ui";
import type { PlayConfig } from "@/hooks/usePlayGame";
import {
  SUPPORTED_ELOS,
  TIME_CATEGORIES,
  TIME_CONTROLS,
  type TimeCategory,
  type TimeControl,
} from "@/lib/play";
import type { Side } from "@/types/api";

type ColorChoice = Side | "random";

function eloTone(elo: number): string {
  if (elo <= 600) return "text-best"; // beginner
  if (elo <= 1200) return "text-inaccuracy";
  if (elo <= 2000) return "text-miss";
  return "text-blunder"; // master+
}

function eloLabel(elo: number): string {
  if (elo <= 1200) return "Human-like";
  if (elo >= 2500) return "Master";
  return "Club";
}

export function GameSetup({ onStart }: { onStart: (config: PlayConfig) => void }) {
  const [elo, setElo] = useState(1200);
  const [color, setColor] = useState<ColorChoice>("white");
  const [category, setCategory] = useState<TimeCategory>("Blitz");
  const [tcId, setTcId] = useState("5+0");

  const presets = useMemo(
    () => TIME_CONTROLS.filter((t) => t.category === category),
    [category],
  );

  const selectedTc: TimeControl =
    TIME_CONTROLS.find((t) => t.id === tcId) ??
    TIME_CONTROLS.find((t) => t.category === category) ??
    TIME_CONTROLS[0];

  function pickCategory(c: TimeCategory) {
    setCategory(c);
    const first = TIME_CONTROLS.find((t) => t.category === c);
    if (first) setTcId(first.id);
  }

  function handleStart() {
    const resolved: Side = color === "random" ? (Math.random() < 0.5 ? "white" : "black") : color;
    onStart({ elo, playerColor: resolved, timeControl: selectedTc });
  }

  return (
    <Card className="mx-auto max-w-2xl">
      <CardHeader title="New Game vs Computer" />
      <div className="space-y-6 p-5">
        {/* Elo */}
        <section>
          <div className="mb-2 flex items-baseline justify-between">
            <h4 className="text-sm font-semibold">Engine strength (Elo)</h4>
            <span className={cx("text-xs font-medium", eloTone(elo))}>
              {elo} · {eloLabel(elo)}
            </span>
          </div>
          <div className="grid grid-cols-4 gap-2 sm:grid-cols-8">
            {SUPPORTED_ELOS.map((e) => (
              <button
                key={e}
                onClick={() => setElo(e)}
                className={cx(
                  "rounded-md py-1.5 text-sm tabular-nums transition",
                  e === elo
                    ? "bg-accent text-white font-semibold"
                    : "bg-surface2 text-fg hover:bg-border",
                )}
              >
                {e}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted">
            200–1200 play with human-like inaccuracies, mistakes and blunders. 1400+ use Stockfish’s
            own strength limiter.
          </p>
        </section>

        {/* Color */}
        <section>
          <h4 className="mb-2 text-sm font-semibold">Play as</h4>
          <div className="flex gap-2">
            {(["white", "black", "random"] as ColorChoice[]).map((c) => (
              <button
                key={c}
                onClick={() => setColor(c)}
                className={cx(
                  "flex-1 rounded-md py-2 text-sm capitalize transition",
                  c === color ? "bg-accent text-white font-semibold" : "bg-surface2 hover:bg-border",
                )}
              >
                {c === "white" ? "♔ White" : c === "black" ? "♚ Black" : "⁇ Random"}
              </button>
            ))}
          </div>
        </section>

        {/* Time control */}
        <section>
          <h4 className="mb-2 text-sm font-semibold">Time control</h4>
          <div className="mb-2 flex flex-wrap gap-1">
            {TIME_CATEGORIES.map((c) => (
              <button
                key={c}
                onClick={() => pickCategory(c)}
                className={cx(
                  "rounded-full px-3 py-1 text-xs transition",
                  c === category ? "bg-accent/20 text-accent font-medium" : "bg-surface2 text-muted hover:text-fg",
                )}
              >
                {c}
              </button>
            ))}
          </div>
          {category !== "Unlimited" && (
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
              {presets.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTcId(t.id)}
                  className={cx(
                    "rounded-md py-1.5 text-sm tabular-nums transition",
                    t.id === tcId ? "bg-accent text-white font-semibold" : "bg-surface2 hover:bg-border",
                  )}
                >
                  {t.label}
                </button>
              ))}
            </div>
          )}
          {category === "Unlimited" && (
            <p className="text-xs text-muted">No clock — take as long as you like.</p>
          )}
        </section>

        <Button variant="primary" onClick={handleStart} className="w-full py-2.5 text-base">
          Start game
        </Button>
      </div>
    </Card>
  );
}
