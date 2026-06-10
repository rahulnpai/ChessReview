"use client";

import type { ImportItem, ImportResponse } from "@/types/import";
import styles from "./import.module.css";

const statusClass: Record<ImportItem["status"], string> = {
  imported: styles.statusImported,
  duplicate: styles.statusDuplicate,
  error: styles.statusError,
};

/** Renders the per-game outcome of an import batch. */
export function ImportResult({ result }: { result: ImportResponse }) {
  return (
    <div className={styles.summary}>
      <div className={styles.badges}>
        <span className={`${styles.badge} ${styles.badgeOk}`}>
          {result.imported} imported
        </span>
        <span className={`${styles.badge} ${styles.badgeDup}`}>
          {result.duplicates} duplicate
        </span>
        <span className={`${styles.badge} ${styles.badgeErr}`}>
          {result.failed} failed
        </span>
      </div>

      {result.items.length > 0 && (
        <table className={styles.itemTable}>
          <thead>
            <tr>
              <th>#</th>
              <th>Status</th>
              <th>White</th>
              <th>Black</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {result.items.map((item) => (
              <tr key={`${item.index}-${item.status}`}>
                <td>{item.index + 1}</td>
                <td className={statusClass[item.status]}>{item.status}</td>
                <td>{item.white ?? "—"}</td>
                <td>{item.black ?? "—"}</td>
                <td>{item.message ?? (item.game_id ? `#${item.game_id}` : "")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
