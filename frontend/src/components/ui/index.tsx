"use client";

import Link from "next/link";
import type { ReactNode } from "react";

function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cx("rounded-xl border border-border bg-surface", className)}>{children}</div>
  );
}

export function CardHeader({ title, action }: { title: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex items-center justify-between border-b border-border px-4 py-3">
      <h3 className="text-sm font-semibold">{title}</h3>
      {action}
    </div>
  );
}

type BtnVariant = "primary" | "ghost" | "subtle" | "danger";
export function Button({
  children,
  onClick,
  variant = "subtle",
  disabled,
  className,
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: BtnVariant;
  disabled?: boolean;
  className?: string;
  type?: "button" | "submit";
}) {
  const styles: Record<BtnVariant, string> = {
    primary: "bg-accent text-white hover:opacity-90",
    ghost: "bg-transparent hover:bg-surface2 text-fg",
    subtle: "bg-surface2 text-fg hover:bg-border",
    danger: "bg-blunder text-white hover:opacity-90",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={cx(
        "inline-flex items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50",
        styles[variant],
        className,
      )}
    >
      {children}
    </button>
  );
}

export function Spinner({ size = 16 }: { size?: number }) {
  return (
    <span
      className="inline-block animate-spin rounded-full border-2 border-border border-t-accent"
      style={{ width: size, height: size }}
      aria-label="loading"
    />
  );
}

export function ProgressBar({ value }: { value: number }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-surface2">
      <div
        className="h-full bg-accent transition-all duration-300"
        style={{ width: `${pct}%` }}
        role="progressbar"
        aria-valuenow={pct}
      />
    </div>
  );
}

export function StatusDot({ status }: { status: "ok" | "degraded" | "down" }) {
  const color = status === "ok" ? "bg-best" : status === "degraded" ? "bg-inaccuracy" : "bg-blunder";
  return <span className={cx("inline-block h-2.5 w-2.5 rounded-full", color)} />;
}

export function NavItem({
  href,
  label,
  icon,
  active,
}: {
  href: string;
  label: string;
  icon: string;
  active: boolean;
}) {
  return (
    <Link
      href={href}
      className={cx(
        "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition",
        active ? "bg-accent/15 text-accent font-medium" : "text-muted hover:bg-surface2 hover:text-fg",
      )}
    >
      <span className="text-base">{icon}</span>
      <span>{label}</span>
    </Link>
  );
}

export { cx };
