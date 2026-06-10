"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { useTheme } from "@/components/providers/ThemeProvider";
import { Button, NavItem, StatusDot } from "@/components/ui";
import { getHealth } from "@/lib/api/client";
import type { HealthResponse } from "@/types/api";

const NAV = [
  { href: "/", label: "Dashboard", icon: "▦" },
  { href: "/play", label: "Play vs Computer", icon: "♟" },
  { href: "/history", label: "Analysis History", icon: "≣" },
  { href: "/puzzles", label: "Puzzle Training", icon: "✦" },
  { href: "/settings", label: "Settings", icon: "⚙" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { theme, toggle } = useTheme();
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    const load = () => getHealth().then(setHealth).catch(() => setHealth(null));
    load();
    const id = setInterval(load, 15000);
    return () => clearInterval(id);
  }, []);

  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <div className="flex min-h-screen">
      {/* Sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-surface p-3 md:flex">
        <div className="mb-6 flex items-center gap-2 px-2 pt-2">
          <span className="text-xl">♞</span>
          <span className="font-bold">Chess Review</span>
        </div>
        <nav className="flex flex-col gap-1">
          {NAV.map((n) => (
            <NavItem key={n.href} {...n} active={isActive(n.href)} />
          ))}
        </nav>
        <div className="mt-auto space-y-2 px-2 pt-4 text-xs text-muted">
          {health?.subsystems.map((s) => (
            <div key={s.name} className="flex items-center gap-2" title={s.detail ?? ""}>
              <StatusDot status={s.status} />
              <span className="capitalize">{s.name}</span>
            </div>
          ))}
        </div>
      </aside>

      {/* Main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-border bg-surface px-4 py-2.5">
          <div className="flex items-center gap-2 md:hidden">
            <span className="text-lg">♞</span>
            <span className="font-bold">Chess Review</span>
          </div>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden items-center gap-2 text-xs text-muted sm:flex">
              <StatusDot status={health?.status ?? "down"} />
              {health?.status === "ok" ? "All systems go" : "Degraded"}
            </span>
            <Button variant="ghost" onClick={toggle} aria-label="Toggle theme">
              {theme === "dark" ? "☀" : "☾"}
            </Button>
          </div>
        </header>
        <main className="flex-1 overflow-x-hidden p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
