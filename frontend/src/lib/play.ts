// Shared helpers and presets for Play vs Computer.

export type TimeCategory = "Bullet" | "Blitz" | "Rapid" | "Classical" | "Unlimited";

export interface TimeControl {
  id: string;
  label: string;
  category: TimeCategory;
  baseSec: number;
  incSec: number;
  unlimited?: boolean;
}

/** Presets grouped by category (base minutes + increment seconds). */
export const TIME_CONTROLS: TimeControl[] = [
  { id: "1+0", label: "1 + 0", category: "Bullet", baseSec: 60, incSec: 0 },
  { id: "2+1", label: "2 + 1", category: "Bullet", baseSec: 120, incSec: 1 },
  { id: "3+0", label: "3 + 0", category: "Blitz", baseSec: 180, incSec: 0 },
  { id: "3+2", label: "3 + 2", category: "Blitz", baseSec: 180, incSec: 2 },
  { id: "5+0", label: "5 + 0", category: "Blitz", baseSec: 300, incSec: 0 },
  { id: "5+3", label: "5 + 3", category: "Blitz", baseSec: 300, incSec: 3 },
  { id: "10+0", label: "10 + 0", category: "Rapid", baseSec: 600, incSec: 0 },
  { id: "10+5", label: "10 + 5", category: "Rapid", baseSec: 600, incSec: 5 },
  { id: "15+10", label: "15 + 10", category: "Rapid", baseSec: 900, incSec: 10 },
  { id: "30+0", label: "30 + 0", category: "Classical", baseSec: 1800, incSec: 0 },
  { id: "60+0", label: "60 + 0", category: "Classical", baseSec: 3600, incSec: 0 },
  { id: "unlimited", label: "Unlimited", category: "Unlimited", baseSec: 0, incSec: 0, unlimited: true },
];

export const TIME_CATEGORIES: TimeCategory[] = [
  "Bullet",
  "Blitz",
  "Rapid",
  "Classical",
  "Unlimited",
];

export const SUPPORTED_ELOS = [
  200, 400, 600, 800, 1000, 1200, 1400, 1600, 1800, 2000, 2200, 2500, 2800, 3000, 3200, 3500,
];

/** PGN TimeControl tag value, e.g. "300+3" or "-" for unlimited. */
export function pgnTimeControl(tc: TimeControl): string {
  if (tc.unlimited) return "-";
  return `${tc.baseSec}+${tc.incSec}`;
}

/** Format a clock in ms as m:ss, or s.t under 20s for urgency. */
export function formatClock(ms: number): string {
  const safe = Math.max(0, ms);
  if (safe < 20_000) {
    return (safe / 1000).toFixed(1);
  }
  const total = Math.floor(safe / 1000);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

// Standard piece values for the material-difference readout.
export const PIECE_VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
