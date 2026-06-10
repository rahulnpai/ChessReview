"use client";

import type { ReactNode } from "react";

/**
 * Tiny, dependency-free markdown renderer for the report/coach text the
 * backend produces (headings, bullet lists, tables, bold, paragraphs).
 */
export function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  const lines = text.split("\n");
  let list: string[] = [];
  let table: string[] = [];

  const flushList = (key: string) => {
    if (!list.length) return;
    blocks.push(
      <ul key={key} className="my-2 list-disc space-y-1 pl-5 text-sm text-fg/90">
        {list.map((li, i) => (
          <li key={i}>{inline(li)}</li>
        ))}
      </ul>,
    );
    list = [];
  };
  const flushTable = (key: string) => {
    if (!table.length) return;
    const rows = table.map((r) => r.split("|").slice(1, -1).map((c) => c.trim()));
    const [head, , ...body] = rows; // row[1] is the --- separator
    blocks.push(
      <table key={key} className="my-2 w-full border-collapse text-sm">
        <thead>
          <tr>
            {head?.map((h, i) => (
              <th key={i} className="border-b border-border px-2 py-1 text-left text-muted">
                {inline(h)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {body.map((row, ri) => (
            <tr key={ri}>
              {row.map((c, ci) => (
                <td key={ci} className="border-b border-border px-2 py-1">
                  {inline(c)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>,
    );
    table = [];
  };

  lines.forEach((raw, i) => {
    const line = raw.trimEnd();
    if (line.startsWith("|")) {
      flushList(`l${i}`);
      table.push(line);
      return;
    }
    flushTable(`t${i}`);
    if (line.startsWith("- ")) {
      list.push(line.slice(2));
      return;
    }
    flushList(`l${i}`);
    if (line.startsWith("# ")) {
      blocks.push(<h2 key={i} className="mt-3 text-base font-bold">{inline(line.slice(2))}</h2>);
    } else if (line.startsWith("## ")) {
      blocks.push(<h3 key={i} className="mt-3 text-sm font-semibold text-accent">{inline(line.slice(3))}</h3>);
    } else if (line.trim() === "") {
      // skip blank
    } else {
      blocks.push(<p key={i} className="my-1 text-sm text-fg/90">{inline(line)}</p>);
    }
  });
  flushList("lend");
  flushTable("tend");

  return <div className="leading-relaxed">{blocks}</div>;
}

function inline(text: string): ReactNode {
  // Bold (**...**) only; everything else is plain.
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, i) =>
    p.startsWith("**") && p.endsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : <span key={i}>{p}</span>,
  );
}
