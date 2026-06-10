"use client";

import { Card, CardHeader } from "@/components/ui";
import { CLASS_META } from "@/lib/format";
import type { AnalysisOut, Classification } from "@/types/api";

const ORDER: Classification[] = [
  "brilliant", "great", "best", "excellent", "good", "book",
  "inaccuracy", "miss", "mistake", "blunder",
];

function AccuracyRing({ label, value }: { label: string; value: number | null }) {
  const pct = value ?? 0;
  return (
    <div className="flex flex-col items-center">
      <div
        className="grid h-20 w-20 place-items-center rounded-full"
        style={{
          background: `conic-gradient(rgb(var(--accent)) ${pct * 3.6}deg, rgb(var(--surface2)) 0deg)`,
        }}
      >
        <div className="grid h-15 w-15 place-items-center rounded-full bg-surface px-3 py-3">
          <span className="text-lg font-bold tabular-nums">{value != null ? value : "—"}</span>
        </div>
      </div>
      <span className="mt-1 text-xs text-muted">{label}</span>
    </div>
  );
}

export function AccuracyPanel({ analysis }: { analysis: AnalysisOut | null }) {
  return (
    <Card>
      <CardHeader title="Accuracy" />
      <div className="p-4">
        {!analysis || analysis.status !== "done" ? (
          <p className="text-sm text-muted">Run analysis to see accuracy.</p>
        ) : (
          <>
            <div className="flex items-center justify-around">
              <AccuracyRing label="White" value={analysis.white_accuracy} />
              <AccuracyRing label="Black" value={analysis.black_accuracy} />
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 text-center text-xs text-muted">
              <div>ACPL (W): <span className="font-semibold text-fg">{analysis.white_acpl ?? "—"}</span></div>
              <div>ACPL (B): <span className="font-semibold text-fg">{analysis.black_acpl ?? "—"}</span></div>
            </div>

            {analysis.class_counts && (
              <div className="mt-4 space-y-1">
                {ORDER.map((c) => {
                  const w = analysis.class_counts?.white?.[c] ?? 0;
                  const b = analysis.class_counts?.black?.[c] ?? 0;
                  if (!w && !b) return null;
                  return (
                    <div key={c} className="grid grid-cols-[1fr_2rem_2rem] items-center gap-2 text-xs">
                      <span className="flex items-center gap-1">
                        <span className={`inline-block h-2 w-2 rounded-full ${CLASS_META[c].bg}`} />
                        {CLASS_META[c].label}
                      </span>
                      <span className="text-right tabular-nums">{w}</span>
                      <span className="text-right tabular-nums text-muted">{b}</span>
                    </div>
                  );
                })}
                <div className="grid grid-cols-[1fr_2rem_2rem] gap-2 border-t border-border pt-1 text-[10px] text-muted">
                  <span />
                  <span className="text-right">W</span>
                  <span className="text-right">B</span>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </Card>
  );
}
