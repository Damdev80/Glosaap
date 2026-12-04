"use client";

import React from "react";
import {
  getSeverityColors,
  getSeverityFromShare,
  type SeverityLevel,
} from "@/lib/badges";

interface DataBarCellProps {
  percentage: number;
  cumulativePct?: number;
  severity?: SeverityLevel;
  showParetoMark?: boolean;
}

export function DataBarCell({
  percentage,
  cumulativePct,
  severity,
  showParetoMark = false,
}: DataBarCellProps) {
  const safePct = Math.min(Math.max(Number(percentage || 0), 0), 100);
  const level = severity ?? getSeverityFromShare(safePct);
  const colors = getSeverityColors(level);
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
            className={`rounded-full px-1.5 font-mono text-[10px] font-semibold tabular-nums ${
              inPareto80
                ? "border border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-500/40 dark:bg-indigo-950/60 dark:text-indigo-300"
                : "text-[var(--text-muted)]"
            }`}
          >
            Ac. {cumulativePct.toFixed(0)}%
          </span>
        )}
      </div>

      <div
        className="relative h-2 w-full overflow-hidden rounded-full bg-[var(--bg-surface-2)]"
        role="progressbar"
        aria-valuenow={Math.round(safePct)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="h-full rounded-full transition-all duration-200"
          style={{
            width: `${Math.max(safePct, 2)}%`,
            backgroundColor: colors.barHex,
          }}
        />
      </div>
    </div>
  );
}
