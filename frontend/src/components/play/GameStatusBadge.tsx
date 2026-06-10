"use client";

import { cx } from "@/components/ui";
import type { PlayStatus } from "@/hooks/usePlayGame";
import type { Side } from "@/types/api";

/** One-line current game status (turn / check / result). */
export function GameStatusBadge({
  status,
  turn,
  thinking,
  playerColor,
}: {
  status: PlayStatus;
  turn: Side;
  thinking: boolean;
  playerColor: Side;
}) {
  let text: string;
  let tone: "neutral" | "good" | "bad" | "draw" = "neutral";

  if (status.over) {
    if (status.winner === "draw") {
      text = `Draw — ${status.reason}`;
      tone = "draw";
    } else {
      const youWon = status.winner === playerColor;
      const who = status.winner === "white" ? "White" : "Black";
      text = `${who} wins by ${status.reason}${youWon ? " — you win!" : ""}`;
      tone = youWon ? "good" : "bad";
    }
  } else if (thinking) {
    text = "Stockfish is thinking…";
  } else {
    const toMove = turn === "white" ? "White" : "Black";
    const yours = turn === playerColor ? " (your move)" : "";
    text = status.inCheck ? `${toMove} to move — check!${yours}` : `${toMove} to move${yours}`;
    if (status.inCheck) tone = "bad";
  }

  return (
    <div
      className={cx(
        "rounded-lg px-3 py-2 text-center text-sm font-medium",
        tone === "good" && "bg-best/20 text-best",
        tone === "bad" && "bg-blunder/15 text-blunder",
        tone === "draw" && "bg-surface2 text-fg",
        tone === "neutral" && "bg-surface2 text-fg",
      )}
    >
      {text}
    </div>
  );
}
