"use client";

import { classMeta } from "@/lib/format";
import type { Classification } from "@/types/api";
import { cx } from "@/components/ui";

export function ClassificationBadge({
  classification,
  showLabel = false,
}: {
  classification: Classification | null | undefined;
  showLabel?: boolean;
}) {
  const meta = classMeta(classification);
  if (!meta) return null;
  return (
    <span className={cx("inline-flex items-center gap-1 text-xs font-semibold", meta.color)}>
      <span>{meta.symbol}</span>
      {showLabel && <span>{meta.label}</span>}
    </span>
  );
}
