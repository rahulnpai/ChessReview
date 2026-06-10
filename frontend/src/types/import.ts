// Types mirroring the backend import schema (app/schemas/game.py).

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

// RFC7807-style error body returned by the backend.
export interface ApiErrorBody {
  type: string;
  title: string;
  status: number;
  detail: string | null;
  request_id: string | null;
}
