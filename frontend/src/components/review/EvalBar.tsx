"use client";

import { evalLabel, evalToPawns } from "@/lib/format";
import type { MoveEval } from "@/types/api";

/** Vertical evaluation bar (White advantage at the bottom). */
export function EvalBar({ move, orientation = "white" }: { move: MoveEval | null; orientation?: "white" | "black" }) {
  const pawns = move ? evalToPawns(move) : 0; // -10..10, White POV
  // Map to 0..100% white share.
  const whitePct = ((pawns + 10) / 20) * 100;
  const label = move ? evalLabel(move) : "0.00";
  const flip = orientation === "black";

  return (
    <div className="flex h-full w-6 flex-col overflow-hidden rounded-md border border-border bg-[#3a4150]">
      <div className="relative flex-1">
        {/* White fills from the bottom (or top if flipped). */}
        <div
          className="absolute inset-x-0 bg-[#e6ebf2] transition-all duration-300"
          style={flip ? { top: 0, height: `${whitePct}%` } : { bottom: 0, height: `${whitePct}%` }}
        />
        <span
          className="absolute inset-x-0 text-center text-[10px] font-bold text-fg/80"
          style={flip ? { bottom: 2 } : { top: 2 }}
        >
          {label}
        </span>
      </div>
    </div>
  );
}
