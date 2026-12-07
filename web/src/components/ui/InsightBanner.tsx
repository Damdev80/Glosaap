"use client";

import React from "react";
import { ArrowRight } from "lucide-react";
import type { SeverityLevel } from "@/lib/badges";

export interface InsightItem {
  id: string;
  severity: SeverityLevel;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

interface InsightBannerProps {
  insights: InsightItem[];
  className?: string;
}

export function InsightBanner({ insights, className = "" }: InsightBannerProps) {
  if (!insights || insights.length === 0) return null;

  const primary = insights[0];

  return (
    <div
      aria-label="Resumen"
      className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2.5 text-xs ${className}`}
    >
      <div className="flex min-w-0 items-center gap-2.5">
        <span className="h-2 w-2 shrink-0 rounded-full bg-[#188DCC]" aria-hidden="true" />
        <p className="truncate text-[var(--text-secondary)]">
          <span className="font-semibold text-[var(--text-primary)]">{primary.title}:</span>{" "}
          {primary.description}
        </p>
      </div>

      {primary.actionLabel && primary.onAction && (
        <button
          type="button"
          onClick={primary.onAction}
          className="focus-ring-clinical inline-flex shrink-0 items-center gap-1 text-xs font-medium text-[#188DCC] hover:underline"
        >
          <span>{primary.actionLabel}</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
