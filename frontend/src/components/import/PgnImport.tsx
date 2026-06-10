"use client";

import { useState } from "react";

import type { ImportResponse } from "@/types/import";
import { PgnPaste } from "./PgnPaste";
import { PgnUpload } from "./PgnUpload";
import styles from "./import.module.css";

type Tab = "paste" | "upload";

interface Props {
  /** Called after any successful import (paste or upload). */
  onImported?: (result: ImportResponse) => void;
}

/**
 * Top-level import widget combining the paste and upload surfaces behind a
 * simple tab switch. Drop this into the import page.
 */
export function PgnImport({ onImported }: Props) {
  const [tab, setTab] = useState<Tab>("paste");

  return (
    <div className={styles.container}>
      <div className={styles.tabs}>
        <button
          className={`${styles.tab} ${tab === "paste" ? styles.tabActive : ""}`}
          onClick={() => setTab("paste")}
        >
          Paste PGN
        </button>
        <button
          className={`${styles.tab} ${tab === "upload" ? styles.tabActive : ""}`}
          onClick={() => setTab("upload")}
        >
          Upload files
        </button>
      </div>

      {tab === "paste" ? (
        <PgnPaste onImported={onImported} />
      ) : (
        <PgnUpload onImported={onImported} />
      )}
    </div>
  );
}

export default PgnImport;
