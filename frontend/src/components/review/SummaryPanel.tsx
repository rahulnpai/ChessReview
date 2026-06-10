"use client";

import { useState } from "react";

import { Card, CardHeader, cx } from "@/components/ui";
import { Markdown } from "@/components/ui/Markdown";
import type { ReportOut } from "@/types/api";

const TABS: { kind: string; label: string }[] = [
  { kind: "white_summary", label: "White" },
  { kind: "black_summary", label: "Black" },
  { kind: "accuracy_report", label: "Accuracy" },
  { kind: "mistake_report", label: "Mistakes" },
  { kind: "improvement_report", label: "Improve" },
];

export function SummaryPanel({ reports }: { reports: ReportOut[] }) {
  const byKind = new Map(reports.map((r) => [r.kind, r]));
  const available = TABS.filter((t) => byKind.has(t.kind));
  const [active, setActive] = useState(available[0]?.kind ?? "white_summary");

  return (
    <Card>
      <CardHeader title="Review report" />
      <div className="p-3">
        {available.length === 0 ? (
          <p className="text-sm text-muted">Reports are generated when analysis completes.</p>
        ) : (
          <>
            <div className="mb-3 flex flex-wrap gap-1">
              {available.map((t) => (
                <button
                  key={t.kind}
                  onClick={() => setActive(t.kind)}
                  className={cx(
                    "rounded-lg px-2.5 py-1 text-xs font-medium transition",
                    active === t.kind ? "bg-accent text-white" : "bg-surface2 text-muted hover:text-fg",
                  )}
                >
                  {t.label}
                </button>
              ))}
            </div>
            <div className="max-h-[360px] overflow-y-auto pr-1">
              {byKind.get(active) && <Markdown text={byKind.get(active)!.content_md} />}
            </div>
          </>
        )}
      </div>
    </Card>
  );
}
