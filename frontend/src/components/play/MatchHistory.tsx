"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Card, CardHeader, Spinner, cx } from "@/components/ui";
import { gamePgnUrl, listPlayedGames } from "@/lib/api/client";
import type { GameSummary } from "@/types/api";

function resultClass(result: string | null): string {
  if (result === "1-0") return "text-best";
  if (result === "0-1") return "text-blunder";
  return "text-muted";
}

/** Recent Play-vs-Computer games, newest first. `refreshKey` re-fetches. */
export function MatchHistory({ refreshKey }: { refreshKey: number }) {
  const [games, setGames] = useState<GameSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const page = await listPlayedGames(20);
      setGames(page.items);
    } catch {
      setGames([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  return (
    <Card>
      <CardHeader title="Match History" action={<span className="text-xs text-muted">{games.length}</span>} />
      {loading ? (
        <div className="flex justify-center p-6">
          <Spinner />
        </div>
      ) : games.length === 0 ? (
        <p className="p-4 text-sm text-muted">No games yet. Finish a game and it’s saved here.</p>
      ) : (
        <ul className="max-h-[420px] divide-y divide-border overflow-y-auto">
          {games.map((g) => (
            <li key={g.id} className="flex items-center justify-between gap-2 px-4 py-2 text-sm">
              <div className="min-w-0">
                <div className="truncate">
                  <span className="text-fg">{g.white_name ?? "White"}</span>
                  <span className="text-muted"> vs </span>
                  <span className="text-fg">{g.black_name ?? "Black"}</span>
                </div>
                <div className="text-xs text-muted">
                  {g.time_control && g.time_control !== "-" ? `${g.time_control}s · ` : ""}
                  {g.ply_count} ply · {g.date_played ?? ""}
                </div>
              </div>
              <div className="flex items-center gap-3">
                <span className={cx("font-mono text-xs", resultClass(g.result))}>{g.result ?? "*"}</span>
                <Link href={`/games/${g.id}`} className="text-xs text-accent hover:underline">
                  Review
                </Link>
                <a href={gamePgnUrl(g.id)} className="text-xs text-muted hover:text-fg" title="Download PGN">
                  PGN
                </a>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
