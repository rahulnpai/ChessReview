"use client";

import { ClassificationBadge } from "@/components/review/ClassificationBadge";
import { Card, CardHeader } from "@/components/ui";
import { classMeta, evalLabel, humanizeMotif, moveNumberLabel } from "@/lib/format";
import type { MoveEval } from "@/types/api";

export function ReviewPanel({ move }: { move: MoveEval | null }) {
  return (
    <Card>
      <CardHeader title="Move review" />
      <div className="space-y-3 p-4 text-sm">
        {!move ? (
          <p className="text-muted">Select a move to see its review.</p>
        ) : (
          <>
            <div className="flex items-center justify-between">
              <span className="font-semibold">
                {moveNumberLabel(move)} {move.san}
              </span>
              <span className="flex items-center gap-2">
                <ClassificationBadge classification={move.classification} showLabel />
              </span>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <Stat label="Evaluation" value={evalLabel(move)} />
              <Stat
                label="Centipawn loss"
                value={move.cp_loss != null ? `${(move.cp_loss / 100).toFixed(2)}` : "—"}
              />
              <Stat
                label="Win chance"
                value={
                  move.win_prob_after != null ? `${Math.round(move.win_prob_after * 100)}%` : "—"
                }
              />
              <Stat label="Best move" value={move.best_move_uci ?? "—"} />
            </div>

            {move.motifs && move.motifs.length > 0 && (
              <div>
                <p className="mb-1 text-xs text-muted">Tactical motifs</p>
                <div className="flex flex-wrap gap-1">
                  {move.motifs.map((m) => (
                    <span key={m} className="rounded-full bg-surface2 px-2 py-0.5 text-xs">
                      {humanizeMotif(m)}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {move.best_line && move.best_line.length > 0 && (
              <div>
                <p className="mb-1 text-xs text-muted">Best line</p>
                <p className="rounded-lg bg-surface2 px-2 py-1 font-mono text-xs">
                  {move.best_line.slice(0, 8).join(" ")}
                </p>
              </div>
            )}
          </>
        )}
      </div>
    </Card>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-surface2 px-2 py-1.5">
      <div className="text-muted">{label}</div>
      <div className="font-semibold tabular-nums">{value}</div>
    </div>
  );
}
