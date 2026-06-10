"use client";

import { useEffect } from "react";

export interface NavHandlers {
  onPrev?: () => void;
  onNext?: () => void;
  onFirst?: () => void;
  onLast?: () => void;
  onFlip?: () => void;
}

/**
 * Wire up review keyboard shortcuts:
 *   ← / →  previous / next move
 *   ↑ / ↓ (or Home/End)  jump to first / last move
 *   f      flip the board
 * Ignored while typing in an input/textarea.
 */
export function useKeyboardNav(handlers: NavHandlers, enabled = true): void {
  useEffect(() => {
    if (!enabled) return;
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      switch (e.key) {
        case "ArrowLeft":
          e.preventDefault();
          handlers.onPrev?.();
          break;
        case "ArrowRight":
          e.preventDefault();
          handlers.onNext?.();
          break;
        case "ArrowUp":
        case "Home":
          e.preventDefault();
          handlers.onFirst?.();
          break;
        case "ArrowDown":
        case "End":
          e.preventDefault();
          handlers.onLast?.();
          break;
        case "f":
        case "F":
          handlers.onFlip?.();
          break;
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [handlers, enabled]);
}
