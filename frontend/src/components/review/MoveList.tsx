"use client";

import { useEffect, useRef } from "react";

import { ClassificationBadge } from "@/components/review/ClassificationBadge";
import { cx } from "@/components/ui";
import type { MoveEval } from "@/types/api";

interface Row {
  moveNo: number;
  white?: MoveEval;
  black?: MoveEval;
}

function toRows(moves: MoveEval[]): Row[] {
  const rows: Row[] = [];
  for (const m of moves) {
    const moveNo = Math.ceil(m.ply / 2);
    let row = rows[rows.length - 1];
    if (!row || row.moveNo !== moveNo) {
      row = { moveNo };
      rows.push(row);
    }
    if (m.side === "white") row.white = m;
    else row.black = m;
  }
  return rows;
}

export function MoveList({
  moves,
  currentPly,
  onSelect,
}: {
  moves: MoveEval[];
  currentPly: number; // 0 = start, else the ply currently shown
  onSelect: (ply: number) => void;
}) {
  const rows = toRows(moves);
  const activeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest" });
  }, [currentPly]);

  const Cell = ({ m }: { m?: MoveEval }) => {
    if (!m) return <span className="px-2" />;
    const active = m.ply === currentPly;
    return (
      <button
        ref={active ? activeRef : undefined}
        onClick={() => onSelect(m.ply)}
        className={cx(
          "flex items-center gap-1 rounded px-2 py-0.5 text-left text-sm tabular-nums transition",
          active ? "bg-accent/20 font-semibold" : "hover:bg-surface2",
        )}
      >
        <span>{m.san}</span>
        <ClassificationBadge classification={m.classification} />
      </button>
    );
  };

  return (
    <div className="max-h-[420px] overflow-y-auto px-2 py-1">
      {rows.map((r) => (
        <div key={r.moveNo} className="grid grid-cols-[2rem_1fr_1fr] items-center gap-1 py-0.5">
          <span className="text-right text-xs text-muted">{r.moveNo}.</span>
          <Cell m={r.white} />
          <Cell m={r.black} />
        </div>
      ))}
      {rows.length === 0 && <p className="px-2 py-4 text-sm text-muted">No moves yet.</p>}
    </div>
  );
}
