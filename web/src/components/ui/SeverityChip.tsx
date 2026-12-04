"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, CircleDot, Info, X } from "lucide-react";
import {
  getEstadoColors,
  getMotivoColors,
  getServiceTypeColors,
  getSeverityColors,
  type BadgeStylePair,
  type SeverityLevel,
} from "@/lib/badges";

export type ChipVariant = "severity" | "motivo" | "tipo" | "estado" | "neutral";

interface SeverityChipProps {
  variant?: ChipVariant;
  value: string;
  label?: string;
  count?: number | string | null;
  active?: boolean;
  onClick?: () => void;
  onRemove?: () => void;
  title?: string;
  className?: string;
}

function resolveStyle(variant: ChipVariant, value: string): BadgeStylePair {
  switch (variant) {
    case "severity": {
      const lvl = (
        ["critical", "high", "medium", "low"].includes(value) ? value : "medium"
      ) as SeverityLevel;
      return getSeverityColors(lvl);
    }
    case "motivo":
      return getMotivoColors(value);
    case "tipo":
      return getServiceTypeColors(value);
    case "estado":
      return getEstadoColors(value);
    default:
      return {
        idle: "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)]",
        active: "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white",
        dot: "bg-[var(--text-muted)]",
      };
  }
}

function SeverityGlyph({
  variant,
  value,
  dotClass,
}: {
  variant: ChipVariant;
  value: string;
  dotClass: string;
}) {
  if (variant === "severity") {
    if (value === "critical") return <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />;
    if (value === "high") return <CircleDot className="h-3 w-3 shrink-0" aria-hidden="true" />;
    if (value === "low") return <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />;
    return <Info className="h-3 w-3 shrink-0" aria-hidden="true" />;
  }
  return <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dotClass}`} aria-hidden="true" />;
}

export function SeverityChip({
  variant = "neutral",
  value,
  label,
  count,
  active = false,
  onClick,
  onRemove,
  title,
  className = "",
}: SeverityChipProps) {
  const palette = resolveStyle(variant, value);
  const displayLabel = label ?? palette.label ?? value;
  const colorClasses = active ? palette.active : palette.idle;
  const dotClass = active ? "bg-white" : palette.dot;

  const baseClasses = `focus-ring-clinical inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold leading-tight transition-colors duration-150 ${colorClasses} ${className}`;

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        title={title}
        aria-pressed={active}
        className={`${baseClasses} cursor-pointer hover:opacity-90`}
      >
        <SeverityGlyph variant={variant} value={value} dotClass={dotClass} />
        <span className="truncate">{displayLabel}</span>
        {count !== undefined && count !== null && (
          <span
            className={`rounded-full px-1.5 font-mono text-[10px] tabular-nums ${
              active ? "bg-white/20 text-white" : "bg-[var(--bg-canvas)]/80 text-[var(--text-primary)]"
            }`}
          >
            {count}
          </span>
        )}
      </button>
    );
  }

  return (
    <span title={title} className={baseClasses}>
      <SeverityGlyph variant={variant} value={value} dotClass={dotClass} />
      <span className="truncate">{displayLabel}</span>
      {count !== undefined && count !== null && (
        <span className="rounded-full bg-[var(--bg-canvas)]/80 px-1.5 font-mono text-[10px] tabular-nums text-[var(--text-primary)]">
          {count}
        </span>
      )}
      {onRemove && (
        <button
          type="button"
          onClick={onRemove}
          aria-label={`Quitar filtro ${displayLabel}`}
          className="focus-ring-clinical ml-0.5 inline-flex h-3.5 w-3.5 items-center justify-center rounded-full hover:opacity-75"
        >
          <X className="h-3 w-3" />
        </button>
      )}
    </span>
  );
}
