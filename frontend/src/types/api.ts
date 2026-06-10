// Types mirroring the FastAPI backend schemas.

export type Classification =
  | "brilliant"
  | "great"
  | "best"
  | "excellent"
  | "good"
  | "book"
  | "inaccuracy"
  | "miss"
  | "mistake"
  | "blunder";

export type AnalysisStatus = "queued" | "running" | "done" | "failed";
export type Level = "beginner" | "intermediate" | "advanced";
export type Side = "white" | "black";
export type Phase = "opening" | "middlegame" | "endgame";

export interface PageMeta {
  total: number;
  limit: number;
  offset: number;
}
export interface Page<T> {
  items: T[];
  meta: PageMeta;
}

export interface GameSummary {
  id: number;
  white_name: string | null;
  black_name: string | null;
  white_rating: number | null;
  black_rating: number | null;
  event: string | null;
  date_played: string | null;
  result: string | null;
  eco: string | null;
  opening_name: string | null;
  time_control: string | null;
  source: string | null;
  ply_count: number;
  imported_at: string;
}

export interface MoveEval {
  ply: number;
  side: Side;
  san: string;
  uci: string;
  fen_before: string;
  fen_after: string;
  clock_ms: number | null;
  eval_cp: number | null;
  mate_in: number | null;
  best_move_uci: string | null;
  best_line: string[] | null;
  cp_loss: number | null;
  win_prob_before: number | null;
  win_prob_after: number | null;
  classification: Classification | null;
  is_book: boolean;
  motifs: string[] | null;
}

export interface AnalysisOut {
  id: number;
  game_id: number;
  status: AnalysisStatus;
  progress: number;
  depth: number;
  multipv: number;
  engine_version: string | null;
  white_accuracy: number | null;
  black_accuracy: number | null;
  white_acpl: number | null;
  black_acpl: number | null;
  class_counts: Record<string, Record<string, number>> | null;
  error_msg: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface StartAnalysisResponse {
  analysis: AnalysisOut;
  queued: boolean;
}

export interface ReportOut {
  id: number;
  game_id: number;
  kind: string;
  title: string | null;
  content_md: string;
  model: string;
  created_at: string;
}

export interface Puzzle {
  id: number;
  game_id: number | null;
  move_id: number | null;
  fen: string;
  side_to_move: Side;
  solution_uci: string[];
  solution_san: string[] | null;
  themes: string[] | null;
  rating: number | null;
  explanation: string | null;
}

export interface CoachResponse {
  text: string;
  model: string;
  cached: boolean;
  tokens: number | null;
}

export interface ModelInfo {
  tag: string;
  label: string;
  params: string;
  context: number;
  notes: string;
  installed: boolean;
  default: boolean;
}
export interface CoachStatus {
  available: boolean;
  host: string;
  default_model: string;
  default_installed: boolean;
  models: ModelInfo[];
}

export interface SubsystemHealth {
  name: string;
  status: "ok" | "degraded" | "down";
  detail: string | null;
}
export interface HealthResponse {
  status: "ok" | "degraded" | "down";
  subsystems: SubsystemHealth[];
}

// Import (kept compatible with the existing import components).
export type ImportItemStatus = "imported" | "duplicate" | "error";
export interface ImportItem {
  index: number;
  status: ImportItemStatus;
  game_id: number | null;
  white: string | null;
  black: string | null;
  result: string | null;
  message: string | null;
}
export interface ImportResponse {
  imported: number;
  duplicates: number;
  failed: number;
  game_ids: number[];
  items: ImportItem[];
}

export interface ApiErrorBody {
  type: string;
  title: string;
  status: number;
  detail: string | null;
  request_id: string | null;
}

// ── engine / play vs computer ───────────────────────────────────
export interface EngineStatus {
  available: boolean;
  engine_id?: string | null;
  pool_size?: number;
  idle?: number;
  busy?: number;
  detail?: string;
}

export interface ScoreOut {
  cp: number | null;
  mate: number | null;
}
export interface PositionEval {
  fen: string;
  depth: number;
  side_to_move: Side;
  score: ScoreOut;
  best_move_uci: string | null;
  best_move_san: string | null;
}

export interface PlayMoveResponse {
  uci: string;
  san: string | null;
  fen_after: string;
  eval_cp: number | null;
  mate: number | null;
  is_human: boolean;
  depth: number;
  elo: number;
}

export interface SaveGameResponse {
  game_id: number;
  duplicate: boolean;
}
