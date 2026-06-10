"use client";

import { useEffect, useState } from "react";

import { Chessboard } from "@/components/board/Chessboard";
import { CapturedPieces } from "@/components/play/CapturedPieces";
import { Clock } from "@/components/play/Clock";
import { GameSetup } from "@/components/play/GameSetup";
import { GameStatusBadge } from "@/components/play/GameStatusBadge";
import { MatchHistory } from "@/components/play/MatchHistory";
import { EvalBar } from "@/components/review/EvalBar";
import { MoveList } from "@/components/review/MoveList";
import { Button, Card, CardHeader, Spinner } from "@/components/ui";
import { usePlayGame } from "@/hooks/usePlayGame";
import type { MoveEval, Side } from "@/types/api";

/** Name + clock + captured pieces for one side of the board. */
function PlayerBar({
  name,
  sub,
  color,
  clockMs,
  active,
  unlimited,
  captured,
  advantage,
}: {
  name: string;
  sub?: string;
  color: Side;
  clockMs: number;
  active: boolean;
  unlimited: boolean;
  captured: string[];
  advantage: number;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-base">{color === "white" ? "♔" : "♚"}</span>
          <span className="truncate font-medium">{name}</span>
          {sub && <span className="text-xs text-muted">{sub}</span>}
        </div>
        <CapturedPieces pieces={captured} color={color} advantage={advantage} />
      </div>
      <Clock ms={clockMs} active={active} unlimited={unlimited} low={clockMs < 30_000} />
    </div>
  );
}

export default function PlayPage() {
  const g = usePlayGame();
  const [historyKey, setHistoryKey] = useState(0);

  // Re-fetch match history whenever a game is saved (auto-save or manual).
  useEffect(() => {
    if (g.savedGameId != null) setHistoryKey((k) => k + 1);
  }, [g.savedGameId]);

  if (g.phase === "setup") {
    return (
      <div className="mx-auto max-w-5xl space-y-6">
        <h1 className="text-2xl font-bold">Play vs Computer</h1>
        <div className="grid gap-6 lg:grid-cols-[1fr_minmax(280px,360px)]">
          <GameSetup onStart={g.start} />
          <MatchHistory refreshKey={historyKey} />
        </div>
      </div>
    );
  }

  const cfg = g.config!;
  const engineColor: Side = cfg.playerColor === "white" ? "black" : "white";
  const topColor = engineColor; // board is oriented to the player → opponent on top
  const bottomColor = cfg.playerColor;

  const elo = cfg.elo;
  const nameFor = (c: Side) => (c === cfg.playerColor ? "You" : `Stockfish ${elo}`);
  const subFor = (c: Side) => (c === cfg.playerColor ? undefined : g.thinking && g.turn === c ? "thinking…" : "engine");
  const clockFor = (c: Side) => (c === "white" ? g.clock.whiteMs : g.clock.blackMs);
  const advFor = (c: Side) => (c === "white" ? Math.max(0, g.captured.diff) : Math.max(0, -g.captured.diff));
  const capturedBy = (c: Side) => (c === "white" ? g.captured.byWhite : g.captured.byBlack);

  const evalMove = { eval_cp: g.evalScore?.cp ?? null, mate_in: g.evalScore?.mate ?? null } as MoveEval;
  const canAct = g.phase === "playing" && !g.status.over && !g.thinking;

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">Play vs Computer</h1>
        <span className="text-sm text-muted">
          {nameFor("white")} vs {nameFor("black")} · {cfg.timeControl.label}
        </span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(320px,560px)_1fr]">
        {/* Board column */}
        <div className="space-y-3">
          <PlayerBar
            name={nameFor(topColor)}
            sub={subFor(topColor)}
            color={topColor}
            clockMs={clockFor(topColor)}
            active={g.turn === topColor && !g.status.over}
            unlimited={g.clock.unlimited}
            captured={capturedBy(topColor)}
            advantage={advFor(topColor)}
          />

          <div className="flex gap-2">
            <div className="h-[clamp(280px,46vw,560px)] shrink-0">
              <EvalBar move={evalMove} orientation={cfg.playerColor} />
            </div>
            <div className="min-w-0 flex-1">
              <Chessboard
                fen={g.fen}
                orientation={cfg.playerColor}
                lastMove={g.lastMove}
                onMove={g.onMove}
              />
            </div>
          </div>

          <PlayerBar
            name={nameFor(bottomColor)}
            sub={subFor(bottomColor)}
            color={bottomColor}
            clockMs={clockFor(bottomColor)}
            active={g.turn === bottomColor && !g.status.over}
            unlimited={g.clock.unlimited}
            captured={capturedBy(bottomColor)}
            advantage={advFor(bottomColor)}
          />
        </div>

        {/* Side column */}
        <div className="space-y-4">
          <GameStatusBadge
            status={g.status}
            turn={g.turn}
            thinking={g.thinking}
            playerColor={cfg.playerColor}
          />

          {g.error && (
            <Card className="flex items-center justify-between gap-2 p-3 text-sm text-blunder">
              <span>Engine error: {g.error}</span>
              <Button onClick={g.retry}>Retry</Button>
            </Card>
          )}
          {g.message && <p className="text-center text-sm text-muted">{g.message}</p>}

          {/* Controls */}
          <div className="grid grid-cols-3 gap-2">
            <Button variant="danger" onClick={g.resign} disabled={!canAct}>
              Resign
            </Button>
            <Button onClick={g.offerDraw} disabled={!canAct}>
              Offer Draw
            </Button>
            <Button onClick={g.restart}>Restart</Button>
            <Button onClick={g.saveGame} disabled={g.moves.length === 0}>
              Save Game
            </Button>
            <Button onClick={g.exportPgn} disabled={g.moves.length === 0}>
              Export PGN
            </Button>
            <Button variant="primary" onClick={g.exit}>
              New Game
            </Button>
          </div>

          <Card>
            <CardHeader
              title="Moves"
              action={g.thinking ? <Spinner size={14} /> : undefined}
            />
            <MoveList moves={g.moves} currentPly={g.moves.length} onSelect={() => {}} />
          </Card>

          <MatchHistory refreshKey={historyKey} />
        </div>
      </div>
    </div>
  );
}
