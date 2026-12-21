"use client";

import React from "react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { CountUp } from "@/components/reactbits/CountUp";

export type KpiAccentTone = "blue" | "indigo" | "teal" | "rose" | "amber" | "emerald";

interface KpiCardProps {
  label: string;
  value: number;
  formatter: (val: number) => string;
  exactTooltip?: string;
  subtitle?: string;
  critical?: boolean;
  accentTone?: KpiAccentTone;
  icon?: React.ReactNode;
  deltaPct?: number | null;
  deltaLabel?: string;
  deltaInvertGood?: boolean;
  sparkline?: number[];
  progressPct?: number | null;
  progressLabel?: string;
  severity?: string;
  className?: string;
}

export function KpiCard({
  label,
  value,
  formatter,
  exactTooltip,
  subtitle,
  critical = false,
  deltaPct,
  deltaLabel,
  deltaInvertGood = true,
  progressPct,
  progressLabel,
  className = "",
}: KpiCardProps) {
  const hasDelta = deltaPct !== undefined && deltaPct !== null && Number.isFinite(deltaPct);
  const deltaUp = (deltaPct || 0) > 0;
  const deltaDown = (deltaPct || 0) < 0;

  const deltaGood = deltaInvertGood ? deltaDown : deltaUp;
  const deltaBad = deltaInvertGood ? deltaUp : deltaDown;

  const deltaColor = deltaGood
    ? "text-emerald-600 dark:text-emerald-400"
    : deltaBad
    ? "text-rose-600 dark:text-rose-400"
    : "text-[var(--text-muted)]";

  return (
    <div
      data-kpi-card
      title={exactTooltip}
      className={`flex h-full flex-col justify-between rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4 ${className}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-[var(--text-muted)]">
          {label}
        </span>
        {hasDelta && (
          <span
            title="Comparación contra el periodo anterior"
            className={`inline-flex items-center gap-0.5 font-mono text-[11px] font-medium tabular-nums ${deltaColor}`}
          >
            {deltaUp ? (
              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
            ) : deltaDown ? (
              <ArrowDownRight className="h-3 w-3" aria-hidden="true" />
            ) : (
              <Minus className="h-3 w-3" aria-hidden="true" />
            )}
            {(deltaPct || 0) > 0 ? "+" : ""}
            {Number(deltaPct).toFixed(1)}%
            <span className="ml-0.5 font-sans text-[10px] font-normal text-[var(--text-muted)]">
              vs. ant.
            </span>
          </span>
        )}
      </div>

      <p
        title={exactTooltip}
        className={`mt-2.5 font-mono font-semibold leading-none tracking-tight ${
          critical
            ? "text-[26px] text-[#188DCC]"
            : "text-[24px] text-[var(--text-primary)]"
        }`}
      >
        <CountUp to={value} formatter={formatter} />
      </p>

      {progressPct !== undefined && progressPct !== null && (
        <div className="mt-3 space-y-1.5">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-surface-2)]">
            <div
              className="h-full rounded-full bg-[#188DCC] transition-all duration-200"
              style={{ width: `${Math.min(Math.max(progressPct, 2), 100)}%` }}
            />
          </div>
          <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
            <span>{progressLabel || "Sobre facturado"}</span>
            <span className="font-mono font-medium tabular-nums text-[var(--text-secondary)]">
              {progressPct.toFixed(1)}%
            </span>
          </div>
        </div>
      )}

      {(subtitle || (!hasDelta && deltaLabel)) && (
        <div className="mt-3 flex items-center justify-between gap-2 text-[11px] text-[var(--text-muted)]">
          <span className="truncate">{subtitle || deltaLabel}</span>
          {subtitle && deltaLabel && (
            <span className="shrink-0">{deltaLabel}</span>
          )}
        </div>
      )}
    </div>
  );
}
