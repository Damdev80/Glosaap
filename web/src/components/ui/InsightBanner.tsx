"use client";

import React from "react";
import { motion } from "framer-motion";
import { ArrowRight, Sparkles } from "lucide-react";
import { TRANSITION_BASE, usePrefersReducedMotion } from "@/lib/motion";
import type { SeverityLevel } from "@/lib/badges";
import { SeverityChip } from "@/components/ui/SeverityChip";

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

const SEVERITY_ACCENT: Record<SeverityLevel, string> = {
  critical: "border-t-rose-500",
  high: "border-t-amber-500",
  medium: "border-t-[#188DCC]",
  low: "border-t-emerald-500",
};

export function InsightBanner({ insights, className = "" }: InsightBannerProps) {
  const reducedMotion = usePrefersReducedMotion();

  if (!insights || insights.length === 0) return null;

  return (
    <section
      aria-label="Hallazgos clave"
      className={`overflow-hidden rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] shadow-[var(--shadow-card)] ${className}`}
    >
      <div className="flex items-center justify-between border-b border-[var(--border-subtle)] bg-gradient-to-r from-[var(--accent-soft)]/70 via-indigo-50/50 to-teal-50/50 px-4 py-2.5 dark:from-[#188DCC]/10 dark:via-indigo-950/30 dark:to-teal-950/30">
        <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-md bg-indigo-600 text-white">
            <Sparkles className="h-3 w-3" aria-hidden="true" />
          </span>
          <span>Lectura Rapida · Que atender primero</span>
        </div>
        <span className="rounded-full border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-2.5 py-0.5 font-mono text-[10px] font-semibold text-[var(--text-secondary)]">
          {insights.length} hallazgos calculados
        </span>
      </div>

      {/* Restrained AnimatedList */}
      <div className="grid grid-cols-1 gap-3 p-3.5 lg:grid-cols-3">
        {insights.slice(0, 3).map((item, idx) => (
          <motion.div
            key={item.id}
            initial={reducedMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={
              reducedMotion
                ? { duration: 0 }
                : { ...TRANSITION_BASE, delay: idx * 0.04 }
            }
            className={`flex flex-col justify-between gap-2.5 rounded-xl border border-[var(--border-subtle)] border-t-2 ${
              SEVERITY_ACCENT[item.severity]
            } bg-[var(--bg-canvas)]/70 p-3.5 transition-colors hover:border-[var(--border-default)]`}
          >
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <SeverityChip variant="severity" value={item.severity} />
                <span className="text-[11px] font-bold text-[var(--text-primary)]">
                  {item.title}
                </span>
              </div>
              <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
                {item.description}
              </p>
            </div>

            {item.actionLabel && item.onAction && (
              <div>
                <button
                  type="button"
                  onClick={item.onAction}
                  className="focus-ring-clinical inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-bold text-indigo-700 transition-colors duration-150 hover:bg-indigo-600 hover:text-white dark:border-indigo-500/40 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-600 dark:hover:text-white"
                >
                  <span>{item.actionLabel}</span>
                  <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </button>
              </div>
            )}
          </motion.div>
        ))}
      </div>
    </section>
  );
}
