"use client";

import { useCallback, useRef, useState } from "react";

import { ApiError, importPgnFiles } from "@/lib/api/client";
import type { ImportResponse } from "@/types/import";
import { ImportResult } from "./ImportResult";
import styles from "./import.module.css";

interface Props {
  onImported?: (result: ImportResponse) => void;
}

const ACCEPT = ".pgn,.txt";
const MAX_FILES = 50;

function isPgnFile(file: File): boolean {
  const name = file.name.toLowerCase();
  return name.endsWith(".pgn") || name.endsWith(".txt");
}

/** Drag-and-drop + file-picker PGN upload supporting batch (multiple files). */
export function PgnUpload({ onImported }: Props) {
  const [dragging, setDragging] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResponse | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const addFiles = useCallback((incoming: FileList | File[]) => {
    const valid = Array.from(incoming).filter(isPgnFile);
    const rejected = Array.from(incoming).length - valid.length;
    setError(rejected > 0 ? `${rejected} file(s) skipped (only .pgn/.txt)` : null);
    setFiles((prev) => {
      // De-dupe by name+size and cap the batch size.
      const seen = new Set(prev.map((f) => `${f.name}:${f.size}`));
      const merged = [...prev];
      for (const f of valid) {
        const key = `${f.name}:${f.size}`;
        if (!seen.has(key)) {
          seen.add(key);
          merged.push(f);
        }
      }
      return merged.slice(0, MAX_FILES);
    });
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      if (e.dataTransfer.files?.length) addFiles(e.dataTransfer.files);
    },
    [addFiles],
  );

  function removeFile(index: number) {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  }

  async function handleUpload() {
    if (files.length === 0) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await importPgnFiles(files);
      setResult(res);
      onImported?.(res);
      setFiles([]);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div
        className={`${styles.dropzone} ${dragging ? styles.dropzoneActive : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
        }}
      >
        <p className={styles.dropHint}>
          {dragging ? "Drop PGN files to add them" : "Drag & drop PGN files here"}
        </p>
        <p className={styles.dropSub}>or click to browse · .pgn / .txt · up to {MAX_FILES} files</p>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          multiple
          hidden
          onChange={(e) => {
            if (e.target.files) addFiles(e.target.files);
            e.target.value = ""; // allow re-selecting the same file
          }}
        />
      </div>

      {files.length > 0 && (
        <ul className={styles.fileList}>
          {files.map((f, i) => (
            <li key={`${f.name}:${f.size}`} className={styles.fileRow}>
              <span>
                {f.name} <span className={styles.count}>({(f.size / 1024).toFixed(1)} KB)</span>
              </span>
              <button
                className={styles.removeBtn}
                onClick={() => removeFile(i)}
                aria-label={`Remove ${f.name}`}
                disabled={busy}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className={styles.row}>
        <span className={styles.count}>
          {files.length} file{files.length === 1 ? "" : "s"} queued
        </span>
        <button
          className={styles.button}
          onClick={handleUpload}
          disabled={files.length === 0 || busy}
        >
          {busy ? "Uploading…" : "Import files"}
        </button>
      </div>

      {error && <div className={styles.error}>{error}</div>}
      {result && <ImportResult result={result} />}
    </div>
  );
}
