"use client";

import React from "react";

const SEMAFORO_BADGE: Record<string, { label: string; cls: string }> = {
  VENCIDA: {
    label: "Vencida",
    cls: "bg-[#FEE2E2]/80 text-[#DC2626] dark:bg-rose-950/50 dark:text-rose-300",
  },
  PROXIMA_A_VENCER: {
    label: "Por vencer",
    cls: "bg-[#FEF3C7]/75 text-[#B45309] dark:bg-amber-950/50 dark:text-amber-300",
  },
  AL_DIA: {
    label: "Al día",
    cls: "bg-[#ECFDF5] text-[#15803D] dark:bg-emerald-950/50 dark:text-emerald-300",
  },
};

export interface SemaforoBadgeProps {
  value: string | null | undefined;
  dias?: number | null;
  title?: string;
}

export function SemaforoBadge({ value, dias, title }: SemaforoBadgeProps) {
  const badge = SEMAFORO_BADGE[value || "AL_DIA"] || SEMAFORO_BADGE.AL_DIA;
  const text =
    dias !== undefined && dias !== null
      ? `${badge.label} (${dias}d)`
      : badge.label;

  return (
    <span
      title={title}
      className={`inline-flex items-center rounded-[6px] px-2.5 py-0.5 text-[11px] font-semibold ${badge.cls}`}
    >
      {text}
    </span>
  );
}
