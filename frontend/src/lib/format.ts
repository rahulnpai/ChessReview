import type { Classification, MoveEval } from "@/types/api";

export const START_FEN =
  "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export interface ClassMeta {
  label: string;
  symbol: string;
  color: string; // tailwind text color class
  bg: string; // tailwind bg color class
}

export const CLASS_META: Record<Classification, ClassMeta> = {
  brilliant: { label: "Brilliant", symbol: "!!", color: "text-brilliant", bg: "bg-brilliant" },
  great: { label: "Great", symbol: "!", color: "text-great", bg: "bg-great" },
  best: { label: "Best", symbol: "★", color: "text-best", bg: "bg-best" },
  excellent: { label: "Excellent", symbol: "✓", color: "text-excellent", bg: "bg-excellent" },
  good: { label: "Good", symbol: "·", color: "text-good", bg: "bg-good" },
  book: { label: "Book", symbol: "♚", color: "text-book", bg: "bg-book" },
  inaccuracy: { label: "Inaccuracy", symbol: "?!", color: "text-inaccuracy", bg: "bg-inaccuracy" },
  miss: { label: "Missed win", symbol: "✗", color: "text-miss", bg: "bg-miss" },
  mistake: { label: "Mistake", symbol: "?", color: "text-mistake", bg: "bg-mistake" },
  blunder: { label: "Blunder", symbol: "??", color: "text-blunder", bg: "bg-blunder" },
};

export function classMeta(c: Classification | null | undefined): ClassMeta | null {
  return c ? CLASS_META[c] ?? null : null;
}

/** White-POV centipawns → a clamped value (pawns) for plotting. */
export function evalToPawns(m: Pick<MoveEval, "eval_cp" | "mate_in">): number {
  if (m.mate_in != null) return m.mate_in > 0 ? 10 : -10;
  if (m.eval_cp == null) return 0;
  return Math.max(-10, Math.min(10, m.eval_cp / 100));
}

/** Human eval string from White's POV, e.g. "+1.24" or "#5". */
export function evalLabel(m: Pick<MoveEval, "eval_cp" | "mate_in">): string {
  if (m.mate_in != null) return `#${Math.abs(m.mate_in)}${m.mate_in < 0 ? "-" : ""}`.replace("-", "");
  if (m.eval_cp == null) return "—";
  const v = m.eval_cp / 100;
  return `${v >= 0 ? "+" : ""}${v.toFixed(2)}`;
}

export function humanizeMotif(m: string): string {
  return m.replace(/_/g, " ");
}

export function moveNumberLabel(m: Pick<MoveEval, "ply" | "side">): string {
  const moveNo = Math.ceil(m.ply / 2);
  return m.side === "white" ? `${moveNo}.` : `${moveNo}...`;
}
