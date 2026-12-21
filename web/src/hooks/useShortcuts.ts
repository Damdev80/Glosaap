"use client";

import { useEffect, useRef } from "react";
import type { ReportTableTab } from "@/components/DataWorkspaceTable";

interface ShortcutCallbacks {
  onEscape: () => void;
  onFocusSearch: () => void;
  onSelectDevoluciones: () => void;
  onSelectReportTab: (tab: ReportTableTab) => void;
  onRefresh: () => void;
  onToggleHelp: () => void;
}

const TAB_ORDER: ReportTableTab[] = [
  "centros",
  "detalle",
  "servicios",
  "diferencias",
  "motivos",
  "conceptos",
  "facturadores",
];

// Global keyboard shortcuts (Ctrl+K, Alt+1..8, Alt+R, ?, Esc)
export function useShortcuts(callbacks: ShortcutCallbacks): void {
  // Latest callbacks are read through a ref so the listener is registered once
  const callbacksRef = useRef<ShortcutCallbacks>(callbacks);
  useEffect(() => {
    callbacksRef.current = callbacks;
  });

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const cb = callbacksRef.current;
      if (e.key === "Escape") {
        cb.onEscape();
      }
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT");

      if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (!inInput && e.key === "/")) {
        e.preventDefault();
        cb.onFocusSearch();
        return;
      }

      if (e.altKey && e.key >= "1" && e.key <= "8") {
        e.preventDefault();
        if (e.key === "8") {
          cb.onSelectDevoluciones();
          return;
        }
        const nextTab = TAB_ORDER[Number(e.key) - 1];
        if (nextTab) {
          cb.onSelectReportTab(nextTab);
        }
        return;
      }

      if (e.altKey && e.key.toLowerCase() === "r") {
        e.preventDefault();
        cb.onRefresh();
        return;
      }

      if (!inInput && e.key === "?") {
        e.preventDefault();
        cb.onToggleHelp();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);
}
