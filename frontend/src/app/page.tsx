"use client";

import { useCallback, useEffect, useState } from "react";

import { GameCard } from "@/components/games/GameCard";
import { PgnImport } from "@/components/import/PgnImport";
import { Card, CardHeader, Spinner } from "@/components/ui";
import { listGames } from "@/lib/api/client";
import type { GameSummary } from "@/types/api";

export default function DashboardPage() {
  const [games, setGames] = useState<GameSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const page = await listGames(12);
      setGames(page.items);
      setTotal(page.meta.total);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-sm text-muted">Import a game to start a full computer review.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader title={`Recent games (${total})`} />
          <div className="p-4">
            {loading ? (
              <div className="flex justify-center py-10">
                <Spinner size={24} />
              </div>
            ) : games.length === 0 ? (
              <p className="py-10 text-center text-sm text-muted">
                No games yet — import a PGN to begin.
              </p>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {games.map((g) => (
                  <GameCard key={g.id} game={g} />
                ))}
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Import PGN" />
          <div className="p-4">
            <PgnImport onImported={load} />
          </div>
        </Card>
      </div>
    </div>
  );
}
