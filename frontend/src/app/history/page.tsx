"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button, Card, Spinner } from "@/components/ui";
import { deleteGame, listGames } from "@/lib/api/client";
import type { GameSummary } from "@/types/api";

const PAGE = 25;

export default function HistoryPage() {
  const [games, setGames] = useState<GameSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (off: number) => {
    setLoading(true);
    try {
      const page = await listGames(PAGE, off);
      setGames(page.items);
      setTotal(page.meta.total);
      setOffset(off);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(0);
  }, [load]);

  const onDelete = async (id: number) => {
    await deleteGame(id);
    load(offset);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <h1 className="text-2xl font-bold">Analysis History</h1>

      <Card className="overflow-hidden">
        {loading ? (
          <div className="flex justify-center py-12">
            <Spinner size={24} />
          </div>
        ) : games.length === 0 ? (
          <p className="py-12 text-center text-sm text-muted">No games imported yet.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-surface2 text-left text-xs text-muted">
              <tr>
                <th className="px-4 py-2">Players</th>
                <th className="px-4 py-2">Opening</th>
                <th className="px-4 py-2">Result</th>
                <th className="px-4 py-2">Date</th>
                <th className="px-4 py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {games.map((g) => (
                <tr key={g.id} className="border-t border-border hover:bg-surface2">
                  <td className="px-4 py-2">
                    {(g.white_name ?? "White")} vs {(g.black_name ?? "Black")}
                  </td>
                  <td className="px-4 py-2 text-muted">
                    {g.eco ? `${g.eco} ` : ""}
                    {g.opening_name ?? "—"}
                  </td>
                  <td className="px-4 py-2 tabular-nums">{g.result ?? "*"}</td>
                  <td className="px-4 py-2 text-muted">{g.date_played ?? "—"}</td>
                  <td className="px-4 py-2">
                    <div className="flex justify-end gap-2">
                      <Link href={`/games/${g.id}`}>
                        <Button variant="primary">Review</Button>
                      </Link>
                      <Button variant="danger" onClick={() => onDelete(g.id)}>
                        Delete
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <div className="flex items-center justify-between text-sm text-muted">
        <span>
          {total === 0 ? 0 : offset + 1}–{Math.min(offset + PAGE, total)} of {total}
        </span>
        <div className="flex gap-2">
          <Button disabled={offset === 0} onClick={() => load(Math.max(0, offset - PAGE))}>
            Previous
          </Button>
          <Button disabled={offset + PAGE >= total} onClick={() => load(offset + PAGE)}>
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
