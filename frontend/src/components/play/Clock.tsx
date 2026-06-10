"use client";

import { cx } from "@/components/ui";
import { formatClock } from "@/lib/play";

/** A single player's countdown clock. Highlights when it's that side's turn. */
export function Clock({
  ms,
  active,
  unlimited,
  low,
}: {
  ms: number;
  active: boolean;
  unlimited: boolean;
  low?: boolean;
}) {
  return (
    <div
      className={cx(
        "min-w-[5.5rem] rounded-lg px-3 py-1.5 text-center font-mono text-xl tabular-nums transition",
        active ? "bg-accent/20 text-fg ring-1 ring-accent/50" : "bg-surface2 text-muted",
        low && active && !unlimited && "bg-blunder/20 text-blunder ring-blunder/50",
      )}
    >
      {unlimited ? "∞" : formatClock(ms)}
    </div>
  );
}
