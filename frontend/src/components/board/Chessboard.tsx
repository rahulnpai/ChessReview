"use client";

import { useEffect, useRef, useState } from "react";
import { Chessboard as ReactChessboard } from "react-chessboard";

import { useTheme } from "@/components/providers/ThemeProvider";

export interface BoardProps {
  fen: string;
  orientation?: "white" | "black";
  /** [from, to] squares of the move that produced this position (highlighted). */
  lastMove?: [string, string] | null;
  /** [from, to] for the engine's best-move arrow. */
  bestMove?: [string, string] | null;
  /** When provided, pieces are draggable and drops are reported (puzzle mode). */
  onMove?: (from: string, to: string) => boolean;
}

/** Responsive wrapper around react-chessboard with theme-aware styling. */
export function Chessboard({ fen, orientation = "white", lastMove, bestMove, onMove }: BoardProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(480);
  const { theme } = useTheme();

  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width ?? 480;
      setWidth(Math.floor(w));
    });
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);

  const dark = theme === "dark";
  const squareStyles: Record<string, React.CSSProperties> = {};
  if (lastMove) {
    const hl = { backgroundColor: "rgba(79,140,255,0.30)" };
    squareStyles[lastMove[0]] = hl;
    squareStyles[lastMove[1]] = hl;
  }

  return (
    <div ref={ref} className="w-full">
      <ReactChessboard
        position={fen}
        boardWidth={width}
        boardOrientation={orientation}
        arePiecesDraggable={Boolean(onMove)}
        onPieceDrop={(from, to) => (onMove ? onMove(from, to) : false)}
        customArrows={
          (bestMove ? [[bestMove[0], bestMove[1], "rgb(123,200,80)"]] : []) as React.ComponentProps<
            typeof ReactChessboard
          >["customArrows"]
        }
        customSquareStyles={squareStyles}
        customBoardStyle={{ borderRadius: "10px", boxShadow: "0 4px 24px rgba(0,0,0,0.25)" }}
        customDarkSquareStyle={{ backgroundColor: dark ? "#3a4150" : "#7d8aa0" }}
        customLightSquareStyle={{ backgroundColor: dark ? "#aab4c4" : "#e6ebf2" }}
      />
    </div>
  );
}
