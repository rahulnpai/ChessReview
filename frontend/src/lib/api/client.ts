// Typed API client for the chess-analysis backend.
// Base URL is configurable so the same build works in dev, Docker, and Electron.

import type {
  AnalysisOut,
  ApiErrorBody,
  CoachResponse,
  CoachStatus,
  EngineStatus,
  GameSummary,
  HealthResponse,
  ImportResponse,
  Level,
  MoveEval,
  Page,
  Phase,
  PlayMoveResponse,
  PositionEval,
  Puzzle,
  ReportOut,
  SaveGameResponse,
  Side,
  StartAnalysisResponse,
} from "@/types/api";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  body: ApiErrorBody | null;
  constructor(message: string, status: number, body: ApiErrorBody | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (!res.ok) {
    let body: ApiErrorBody | null = null;
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      /* non-JSON */
    }
    throw new ApiError(body?.detail || body?.title || `HTTP ${res.status}`, res.status, body);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const json = (data: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(data) });

// ── system ──────────────────────────────────────────────────────
export const getHealth = () => request<HealthResponse>("/system/health");

// ── games ───────────────────────────────────────────────────────
export const listGames = (limit = 50, offset = 0) =>
  request<Page<GameSummary>>(`/games?limit=${limit}&offset=${offset}`);
export const getGame = (id: number) => request<GameSummary>(`/games/${id}`);
export const deleteGame = (id: number) =>
  request<void>(`/games/${id}`, { method: "DELETE" });

export async function importPgnText(pgn: string, source = "paste"): Promise<ImportResponse> {
  return request<ImportResponse>("/games/import", json({ pgn, source }));
}
export async function importPgnFiles(files: File[]): Promise<ImportResponse> {
  const form = new FormData();
  for (const f of files) form.append("files", f, f.name);
  return request<ImportResponse>("/games/import/upload", { method: "POST", body: form });
}

// ── analysis ────────────────────────────────────────────────────
export const startAnalysis = (gameId: number, depth?: number, multipv?: number) =>
  request<StartAnalysisResponse>(`/games/${gameId}/analyze`, json({ depth, multipv }));
export const getAnalysis = (id: number) => request<AnalysisOut>(`/analysis/${id}`);
export const getAnalysisMoves = (id: number) =>
  request<{ analysis_id: number; moves: MoveEval[] }>(`/analysis/${id}/moves`);

// ── review (reports + puzzles) ──────────────────────────────────
export const generateReview = (gameId: number) =>
  request<{ puzzles: number; reports: number }>(`/games/${gameId}/review`, { method: "POST" });
export const listReports = (gameId: number) =>
  request<ReportOut[]>(`/games/${gameId}/reports`);
export const listPuzzles = (gameId: number) =>
  request<Puzzle[]>(`/games/${gameId}/puzzles`);

// ── engine ──────────────────────────────────────────────────────
export const getEngineStatus = () => request<EngineStatus>("/engine/status");
export const evaluatePosition = (fen: string, depth?: number, multipv?: number) =>
  request<PositionEval>("/engine/evaluate", json({ fen, depth, multipv }));

// ── play vs computer ────────────────────────────────────────────
export const getSupportedElos = () => request<{ elos: number[] }>("/play/elos");
export const getEngineMove = (fen: string, elo: number) =>
  request<PlayMoveResponse>("/play/move", json({ fen, elo }));
export const savePlayedGame = (pgn: string) =>
  request<SaveGameResponse>("/play/games", json({ pgn }));
export const listPlayedGames = (limit = 50, offset = 0) =>
  request<Page<GameSummary>>(`/play/games?limit=${limit}&offset=${offset}`);
/** Absolute URL for downloading a stored game's PGN. */
export const gamePgnUrl = (id: number) => `${API_BASE}/games/${id}/pgn`;

// ── coach (LLM) ─────────────────────────────────────────────────
export const getCoachStatus = () => request<CoachStatus>("/coach/status");
export const explainMove = (analysisId: number, ply: number, level: Level, model?: string) =>
  request<CoachResponse>("/coach/explain", json({ analysis_id: analysisId, ply, level, model }));
export const coachStrengths = (analysisId: number, side: Side, level: Level) =>
  request<CoachResponse>("/coach/strengths", json({ analysis_id: analysisId, side, level }));
export const coachWeaknesses = (analysisId: number, side: Side, level: Level) =>
  request<CoachResponse>("/coach/weaknesses", json({ analysis_id: analysisId, side, level }));
export const coachAdvice = (analysisId: number, side: Side, phase: Phase, level: Level) =>
  request<CoachResponse>("/coach/advice", json({ analysis_id: analysisId, side, phase, level }));
export const coachChat = (message: string, gameId?: number, ply?: number, level: Level = "intermediate") =>
  request<CoachResponse>("/coach/chat", json({ message, game_id: gameId, ply, level }));
