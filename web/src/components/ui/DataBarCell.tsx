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
    <div className="flex min-w-[140px] flex-col gap-1">
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-xs font-bold tabular-nums text-[var(--text-primary)]">
          {safePct.toFixed(1)}%
        </span>

        {showParetoMark && cumulativePct !== undefined && (
          <span
            title={`Acumulado Pareto: ${cumulativePct.toFixed(1)}%`}
            className={`font-mono text-[10px] tabular-nums ${
              inPareto80
                ? "font-semibold text-[var(--accent-primary)]"
                : "text-[var(--text-muted)]"
            }`}
          >
            Ac. {cumulativePct.toFixed(0)}%
          </span>
        )}
      </div>

      <div
        className="relative h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-surface-2)]"
        role="progressbar"
        aria-valuenow={Math.round(safePct)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="h-full rounded-full transition-all duration-200"
          style={{
            width: `${Math.max(safePct, 2)}%`,
            backgroundColor: safePct >= 20 ? "#188dcc" : "#64748b",
          }}
        />
      </div>
    </div>
  );
}
