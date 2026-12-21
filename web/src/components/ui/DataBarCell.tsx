"use client";

import React from "react";
import type { SeverityLevel } from "@/lib/badges";

interface DataBarCellProps {
  percentage: number;
  cumulativePct?: number;
  severity?: SeverityLevel;
  showParetoMark?: boolean;
}

export function DataBarCell({
  percentage,
  cumulativePct,
  showParetoMark = false,
}: DataBarCellProps) {
  const safePct = Math.min(Math.max(Number(percentage || 0), 0), 100);
  const inPareto80 = cumulativePct !== undefined && cumulativePct <= 80.5;

  return (
    <div className="flex min-w-[140px] items-center gap-2.5">
      <div
        className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--bg-surface-2)]"
        role="progressbar"
        aria-valuenow={Math.round(safePct)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="h-full rounded-full transition-all duration-200"
          style={{
            width: `${Math.max(safePct, 2)}%`,
            backgroundColor: safePct >= 20 ? "var(--accent-primary)" : "#64748b",
          }}
        />
      </div>

      <span className="w-11 shrink-0 text-right font-mono text-xs font-semibold tabular-nums text-[var(--text-primary)]">
        {safePct.toFixed(1)}%
      </span>

      {showParetoMark && cumulativePct !== undefined && (
        <span
          title={`Acumulado Pareto: ${cumulativePct.toFixed(1)}%`}
          className={`shrink-0 font-mono text-[10px] tabular-nums ${
            inPareto80
              ? "font-semibold text-[var(--accent-primary)]"
              : "text-[var(--text-muted)]"
          }`}
        >
          {cumulativePct.toFixed(0)}%
        </span>
      )}
    </div>
  );
}
