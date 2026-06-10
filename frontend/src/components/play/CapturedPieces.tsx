"use client";

const WHITE_GLYPH: Record<string, string> = { p: "♙", n: "♘", b: "♗", r: "♖", q: "♕" };
const BLACK_GLYPH: Record<string, string> = { p: "♟", n: "♞", b: "♝", r: "♜", q: "♛" };
const ORDER = ["q", "r", "b", "n", "p"];

function sortPieces(pieces: string[]): string[] {
  return [...pieces].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
}

/**
 * Pieces a side has captured (i.e. the opponent's lost material), plus a +N
 * material-advantage badge. `color` is the *capturing* side.
 */
export function CapturedPieces({
  pieces,
  color,
  advantage,
}: {
  pieces: string[];
  color: "white" | "black";
  advantage: number; // material points this side is ahead by (>0 shown)
}) {
  // White captures black pieces (black glyphs) and vice-versa.
  const glyphs = color === "white" ? BLACK_GLYPH : WHITE_GLYPH;
  return (
    <div className="flex h-5 items-center gap-0.5 text-lg leading-none text-muted">
      {sortPieces(pieces).map((p, i) => (
        <span key={i}>{glyphs[p]}</span>
      ))}
      {advantage > 0 && <span className="ml-1 text-xs font-semibold text-fg/70">+{advantage}</span>}
    </div>
  );
}
