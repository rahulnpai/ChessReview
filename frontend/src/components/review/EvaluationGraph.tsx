"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { evalLabel, evalToPawns } from "@/lib/format";
import type { MoveEval } from "@/types/api";

interface Point {
  ply: number;
  eval: number;
  label: string;
}

export function EvaluationGraph({
  moves,
  currentPly,
  onSelect,
}: {
  moves: MoveEval[];
  currentPly: number;
  onSelect: (ply: number) => void;
}) {
  const data: Point[] = moves.map((m) => ({
    ply: m.ply,
    eval: evalToPawns(m),
    label: evalLabel(m),
  }));

  return (
    <div className="h-40 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={data}
          margin={{ top: 6, right: 8, bottom: 0, left: -24 }}
          onClick={(e) => {
            const ply = (e?.activePayload?.[0]?.payload as Point | undefined)?.ply;
            if (ply) onSelect(ply);
          }}
        >
          <defs>
            <linearGradient id="evalUp" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="rgb(126,200,80)" stopOpacity={0.6} />
              <stop offset="100%" stopColor="rgb(126,200,80)" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" />
          <XAxis dataKey="ply" hide />
          <YAxis domain={[-10, 10]} tick={{ fontSize: 10, fill: "rgb(var(--muted))" }} width={32} />
          <ReferenceLine y={0} stroke="rgb(var(--muted))" />
          {currentPly > 0 && <ReferenceLine x={currentPly} stroke="rgb(var(--accent))" />}
          <Tooltip
            contentStyle={{
              background: "rgb(var(--surface))",
              border: "1px solid rgb(var(--border))",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelFormatter={(p) => `Move ${Math.ceil(Number(p) / 2)}`}
            formatter={(_v, _n, item) => [(item?.payload as Point).label, "Eval"]}
          />
          <Area type="monotone" dataKey="eval" stroke="rgb(126,200,80)" fill="url(#evalUp)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
