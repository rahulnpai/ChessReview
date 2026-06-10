"use client";

import { useState } from "react";

import { ApiError, importPgnText } from "@/lib/api/client";
import type { ImportResponse } from "@/types/import";
import { ImportResult } from "./ImportResult";
import styles from "./import.module.css";

interface Props {
  onImported?: (result: ImportResponse) => void;
}

/** Paste-a-PGN import surface: textarea + submit. */
export function PgnPaste({ onImported }: Props) {
  const [pgn, setPgn] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResponse | null>(null);

  const canSubmit = pgn.trim().length > 0 && !busy;

  async function handleImport() {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await importPgnText(pgn, "paste");
      setResult(res);
      onImported?.(res);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to import PGN");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <textarea
        className={styles.textarea}
        placeholder={'Paste PGN here…\n\n[Event "..."]\n1. e4 e5 2. Nf3 ...'}
        value={pgn}
        onChange={(e) => setPgn(e.target.value)}
        spellCheck={false}
        disabled={busy}
      />
      <div className={styles.row}>
        <span className={styles.count}>{pgn.length.toLocaleString()} chars</span>
        <button className={styles.button} onClick={handleImport} disabled={!canSubmit}>
          {busy ? "Importing…" : "Import PGN"}
        </button>
      </div>

      {error && <div className={styles.error}>{error}</div>}
      {result && <ImportResult result={result} />}
    </div>
  );
}
