"use client";

import React from "react";
import { ArrowDownRight, ArrowUpRight, Info, Minus } from "lucide-react";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { getSeverityColors, type SeverityLevel } from "@/lib/badges";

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
  severity?: SeverityLevel;
  className?: string;
}

const TONE_MAP: Record<
  KpiAccentTone,
  {
    topBorder: string;
    iconBg: string;
    sparkHex: string;
    progressText: string;
    progressFill: string;
    spotlight: string;
  }
> = {
  blue: {
    topBorder: "border-t-[#188DCC]",
    iconBg: "bg-[#E9F5FC] text-[#188DCC] dark:bg-[#10293E] dark:text-[#4BB8F0]",
    sparkHex: "#188DCC",
    progressText: "text-[#188DCC] dark:text-[#4BB8F0]",
    progressFill: "bg-[#188DCC]",
    spotlight: "rgba(24, 141, 204, 0.11)",
  },
  indigo: {
    topBorder: "border-t-indigo-500",
    iconBg: "bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-300",
    sparkHex: "#4F46E5",
    progressText: "text-indigo-600 dark:text-indigo-300",
    progressFill: "bg-indigo-600",
    spotlight: "rgba(79, 70, 229, 0.10)",
  },
  teal: {
    topBorder: "border-t-teal-500",
    iconBg: "bg-teal-50 text-teal-600 dark:bg-teal-950/60 dark:text-teal-300",
    sparkHex: "#0D9488",
    progressText: "text-teal-600 dark:text-teal-300",
    progressFill: "bg-teal-600",
    spotlight: "rgba(13, 148, 136, 0.10)",
  },
  rose: {
    topBorder: "border-t-rose-500",
    iconBg: "bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-300",
    sparkHex: "#E11D48",
    progressText: "text-rose-600 dark:text-rose-300",
    progressFill: "bg-rose-500",
    spotlight: "rgba(225, 29, 72, 0.10)",
  },
  amber: {
    topBorder: "border-t-amber-500",
    iconBg: "bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-300",
    sparkHex: "#D97706",
    progressText: "text-amber-600 dark:text-amber-300",
    progressFill: "bg-amber-500",
    spotlight: "rgba(217, 119, 6, 0.10)",
  },
  emerald: {
    topBorder: "border-t-emerald-500",
    iconBg: "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-300",
    sparkHex: "#059669",
    progressText: "text-emerald-600 dark:text-emerald-300",
    progressFill: "bg-emerald-600",
    spotlight: "rgba(5, 150, 105, 0.10)",
  },
};

function MiniSparkline({
  points,
  strokeColor = "#188DCC",
}: {
  points: number[];
  strokeColor?: string;
}) {
  if (points.length < 2) return null;
  const width = 76;
  const height = 24;
  const min = Math.min(...points);
  const max = Math.max(...points);
  const span = max - min || 1;

  const coords = points
    .map((p, idx) => {
      const x = (idx / (points.length - 1)) * width;
      const y = height - 2 - ((p - min) / span) * (height - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  const last = coords.split(" ").pop()?.split(",") || ["0", "12"];

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      aria-hidden="true"
      className="shrink-0 overflow-visible"
    >
      <polyline
        fill="none"
        stroke={strokeColor}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={coords}
      />
      <circle
        cx={Number(last[0])}
        cy={Number(last[1])}
        r="3"
        fill={strokeColor}
      />
    </svg>
  );
}

export function KpiCard({
  label,
  value,
  formatter,
  exactTooltip,
  subtitle,
  critical = false,
  accentTone = "blue",
  icon,
  deltaPct,
  deltaLabel,
  deltaInvertGood = true,
  sparkline,
  progressPct,
  progressLabel,
  severity,
  className = "",
}: KpiCardProps) {
  const tone = TONE_MAP[accentTone];
  const hasDelta = deltaPct !== undefined && deltaPct !== null && Number.isFinite(deltaPct);
  const deltaUp = (deltaPct || 0) > 0;
  const deltaDown = (deltaPct || 0) < 0;

  // Para glosas: bajar es favorable (emerald), subir es critico (rose)
  const deltaGood = deltaInvertGood ? deltaDown : deltaUp;
  const deltaBad = deltaInvertGood ? deltaUp : deltaDown;

  const deltaStyle = deltaGood
    ? "border-[var(--sev-low-border)] bg-[var(--sev-low-bg)] text-[var(--sev-low-fg)]"
    : deltaBad
    ? "border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] text-[var(--sev-critical-fg)]"
    : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)]";

  const sevStyle = severity ? getSeverityColors(severity) : null;

  const content = (
    <div
      className={`flex h-full flex-col justify-between border-t-[3px] ${tone.topBorder} p-4 ${
        critical
          ? "bg-gradient-to-br from-[#E9F5FC]/55 via-[var(--bg-surface-elevated)] to-[var(--bg-surface-elevated)] dark:from-[#10293E]/40"
          : "bg-[var(--bg-surface-elevated)]"
      }`}
      data-kpi-card
    >
      {/* Top row: Icon + Label + Critical / Severity badge */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          {icon && (
            <span
              className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-xl ${tone.iconBg}`}
            >
              {icon}
            </span>
          )}
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
            <span>{label}</span>
            {exactTooltip && (
              <span title={exactTooltip} className="cursor-help text-[var(--text-muted)]">
                <Info className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            )}
          </div>
        </div>

        {sevStyle ? (
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${sevStyle.idle}`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${sevStyle.dot}`} aria-hidden="true" />
            {sevStyle.label}
          </span>
        ) : (
          critical && (
            <span className="rounded-full border border-[var(--accent-border)] bg-[var(--accent-soft)] px-2 py-0.5 text-[10px] font-bold uppercase text-[var(--accent-primary)]">
              Foco
            </span>
          )
        )}
      </div>

      {/* Middle row: Main value + Sparkline */}
      <div className="mt-3 flex items-end justify-between gap-3">
        <p
          title={exactTooltip}
          className={`font-mono font-bold leading-none tracking-tight text-[var(--text-primary)] ${
            critical ? "text-[30px]" : "text-[24px]"
          }`}
        >
          <CountUp to={value} formatter={formatter} />
        </p>

        {sparkline && sparkline.length >= 2 && (
          <MiniSparkline points={sparkline} strokeColor={tone.sparkHex} />
        )}
      </div>

      {/* Optional progress bar (e.g. % sobre facturado) */}
      {progressPct !== undefined && progressPct !== null && (
        <div className="mt-3 space-y-1">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-[var(--text-muted)]">
              {progressLabel || "Sobre facturado"}
            </span>
            <span className={`font-mono font-bold tabular-nums ${tone.progressText}`}>
              {progressPct.toFixed(1)}%
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--bg-surface-2)]">
            <div
              className={`h-full rounded-full transition-all duration-200 ${tone.progressFill}`}
              style={{ width: `${Math.min(Math.max(progressPct, 2), 100)}%` }}
            />
          </div>
        </div>
      )}

      {/* Bottom row: Delta vs periodo anterior + subtitle */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px]">
        {hasDelta ? (
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono font-semibold tabular-nums ${deltaStyle}`}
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
            {deltaLabel ? ` ${deltaLabel}` : ""}
          </span>
        ) : (
          <span className="text-[var(--text-muted)]">{deltaLabel || ""}</span>
        )}

        {subtitle && (
          <span className="truncate font-mono text-[11px] tabular-nums text-[var(--text-secondary)]">
            {subtitle}
          </span>
        )}
      </div>
    </div>
  );

  if (critical) {
    return (
      <SpotlightCard
        spotlightColor={tone.spotlight}
        className={`h-full ${className}`}
      >
        {content}
      </SpotlightCard>
    );
  }

  return (
    <div
      className={`h-full overflow-hidden rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] shadow-[var(--shadow-card)] ${className}`}
    >
      {content}
    </div>
  );
}
