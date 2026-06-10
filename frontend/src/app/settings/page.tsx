"use client";

import { useEffect, useState } from "react";

import { useTheme } from "@/components/providers/ThemeProvider";
import { Card, CardHeader, StatusDot, cx } from "@/components/ui";
import { getCoachStatus } from "@/lib/api/client";
import type { CoachStatus, Level } from "@/types/api";

function useLocalPref(key: string, fallback: string): [string, (v: string) => void] {
  const [value, setValue] = useState(fallback);
  useEffect(() => {
    const v = localStorage.getItem(key);
    if (v != null) setValue(v);
  }, [key]);
  const set = (v: string) => {
    setValue(v);
    localStorage.setItem(key, v);
  };
  return [value, set];
}

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [depth, setDepth] = useLocalPref("pref.depth", "18");
  const [multipv, setMultipv] = useLocalPref("pref.multipv", "3");
  const [level, setLevel] = useLocalPref("pref.level", "intermediate");
  const [coach, setCoach] = useState<CoachStatus | null>(null);

  useEffect(() => {
    getCoachStatus().then(setCoach).catch(() => setCoach(null));
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>

      <Card>
        <CardHeader title="Appearance" />
        <div className="space-y-4 p-4">
          <Field label="Theme">
            <div className="flex gap-2">
              {(["dark", "light"] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setTheme(t)}
                  className={cx(
                    "rounded-lg px-3 py-1.5 text-sm capitalize",
                    theme === t ? "bg-accent text-white" : "bg-surface2 text-muted",
                  )}
                >
                  {t}
                </button>
              ))}
            </div>
          </Field>
        </div>
      </Card>

      <Card>
        <CardHeader title="Analysis defaults" />
        <div className="grid gap-4 p-4 sm:grid-cols-3">
          <Field label="Engine depth">
            <input
              type="number"
              min={6}
              max={40}
              value={depth}
              onChange={(e) => setDepth(e.target.value)}
              className="w-full rounded-lg border border-border bg-surface2 px-2 py-1.5 text-sm"
            />
          </Field>
          <Field label="MultiPV (lines)">
            <input
              type="number"
              min={1}
              max={5}
              value={multipv}
              onChange={(e) => setMultipv(e.target.value)}
              className="w-full rounded-lg border border-border bg-surface2 px-2 py-1.5 text-sm"
            />
          </Field>
          <Field label="Coach level">
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value as Level)}
              className="w-full rounded-lg border border-border bg-surface2 px-2 py-1.5 text-sm capitalize"
            >
              {["beginner", "intermediate", "advanced"].map((l) => (
                <option key={l} value={l}>
                  {l}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <p className="px-4 pb-4 text-xs text-muted">
          Preferences are stored locally in your browser. Everything runs on your machine — no cloud
          services are used.
        </p>
      </Card>

      <Card>
        <CardHeader
          title="AI Coach (Ollama)"
          action={
            <span className="flex items-center gap-2 text-xs text-muted">
              <StatusDot status={coach?.available ? "ok" : "down"} />
              {coach?.available ? "online" : "offline"}
            </span>
          }
        />
        <div className="p-4">
          {!coach ? (
            <p className="text-sm text-muted">Could not reach the coach service.</p>
          ) : (
            <>
              <p className="mb-3 text-xs text-muted">
                Host: <span className="font-mono">{coach.host}</span> · Default:{" "}
                <span className="font-semibold text-fg">{coach.default_model}</span>
              </p>
              <div className="space-y-1">
                {coach.models.map((m) => (
                  <div key={m.tag} className="flex items-center justify-between rounded-lg bg-surface2 px-3 py-2 text-sm">
                    <span>
                      <span className="font-medium">{m.label}</span>{" "}
                      <span className="text-xs text-muted">({m.tag})</span>
                      {m.default && <span className="ml-2 rounded bg-accent/20 px-1.5 text-[10px] text-accent">default</span>}
                    </span>
                    <span className={cx("text-xs", m.installed ? "text-best" : "text-muted")}>
                      {m.installed ? "installed" : "not pulled"}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </Card>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs text-muted">{label}</span>
      {children}
    </label>
  );
}
