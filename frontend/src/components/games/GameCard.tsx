"use client";

import Link from "next/link";

import type { GameSummary } from "@/types/api";

function resultBadge(result: string | null): string {
  if (result === "1-0") return "1–0";
  if (result === "0-1") return "0–1";
  if (result === "1/2-1/2") return "½–½";
  return "*";
}

export function GameCard({ game }: { game: GameSummary }) {
  return (
    <Link
      href={`/games/${game.id}`}
      className="block rounded-xl border border-border bg-surface p-4 transition hover:border-accent hover:shadow-lg"
    >
      <div className="flex items-center justify-between text-sm">
        <span className="font-semibold">
          {game.white_name ?? "White"}
          {game.white_rating ? ` (${game.white_rating})` : ""}
        </span>
        <span className="rounded bg-surface2 px-2 py-0.5 text-xs tabular-nums">
          {resultBadge(game.result)}
        </span>
      </div>
      <div className="text-sm font-semibold">
        {game.black_name ?? "Black"}
        {game.black_rating ? ` (${game.black_rating})` : ""}
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-muted">
        <span className="truncate">
          {game.eco ? `${game.eco} · ` : ""}
          {game.opening_name ?? "Unknown opening"}
        </span>
        <span>{Math.ceil(game.ply_count / 2)} moves</span>
      </div>
    </Link>
  );
}
