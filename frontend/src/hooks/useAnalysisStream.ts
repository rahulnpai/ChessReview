"use client";

import { useEffect, useRef, useState } from "react";

import { API_BASE } from "@/lib/api/client";
import type { AnalysisStatus } from "@/types/api";

export interface StreamState {
  status: AnalysisStatus | "connecting";
  progress: number;
  lastPly: number | null;
  eco: string | null;
  opening: string | null;
  error: string | null;
}

/**
 * Subscribe to the analysis SSE progress stream. When `enabled` is true and an
 * `analysisId` is given, it opens an EventSource and reports live progress;
 * calls `onDone` once the analysis finishes.
 */
export function useAnalysisStream(
  analysisId: number | null,
  enabled: boolean,
  onDone?: () => void,
): StreamState {
  const [state, setState] = useState<StreamState>({
    status: "connecting",
    progress: 0,
    lastPly: null,
    eco: null,
    opening: null,
    error: null,
  });
  const doneRef = useRef(onDone);
  doneRef.current = onDone;

  useEffect(() => {
    if (!enabled || analysisId == null) return;
    const es = new EventSource(`${API_BASE}/analysis/${analysisId}/stream`);

    const onMove = (e: MessageEvent) => {
      const d = JSON.parse(e.data);
      setState((s) => ({ ...s, status: "running", progress: d.progress ?? s.progress, lastPly: d.ply ?? s.lastPly }));
    };
    es.addEventListener("snapshot", (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      setState((s) => ({ ...s, status: d.status ?? s.status, progress: d.progress ?? s.progress }));
    });
    es.addEventListener("started", (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      setState((s) => ({ ...s, status: "running", eco: d.eco ?? null, opening: d.opening ?? null }));
    });
    es.addEventListener("move", onMove as EventListener);
    es.addEventListener("done", () => {
      setState((s) => ({ ...s, status: "done", progress: 1 }));
      es.close();
      doneRef.current?.();
    });
    es.addEventListener("failed", (e) => {
      const d = JSON.parse((e as MessageEvent).data || "{}");
      setState((s) => ({ ...s, status: "failed", error: d.error ?? "analysis failed" }));
      es.close();
    });
    es.onerror = () => {
      // The browser auto-reconnects; surface a transient connecting state.
      setState((s) => (s.status === "done" || s.status === "failed" ? s : { ...s, status: "connecting" }));
    };

    return () => es.close();
  }, [analysisId, enabled]);

  return state;
}
