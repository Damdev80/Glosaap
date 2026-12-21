"use client";

import React from "react";

export function KpiStripSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3"
    >
      {[0, 1, 2, 3, 4, 5].map((idx) => (
        <div
          key={idx}
          className="space-y-3 rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4 shadow-[var(--shadow-card)]"
        >
          <div className="flex justify-between">
            <div className="h-3 w-28 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="h-5 w-12 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
          </div>
          <div className="flex items-end justify-between">
            <div className="h-7 w-32 animate-pulse rounded-lg bg-[var(--bg-surface-2)]" />
            <div className="h-6 w-16 animate-pulse rounded-lg bg-[var(--bg-surface-2)]" />
          </div>
          <div className="h-3 w-24 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
        </div>
      ))}
    </div>
  );
}

export function InsightBannerSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="overflow-hidden rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] shadow-[var(--shadow-card)]"
    >
      <div className="border-b border-[var(--border-subtle)] px-4 py-2.5">
        <div className="h-3 w-48 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
      </div>
      <div className="grid grid-cols-1 gap-3 p-3.5 lg:grid-cols-3">
        {[0, 1, 2].map((idx) => (
          <div
            key={idx}
            className="space-y-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3.5"
          >
            <div className="h-4 w-24 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="h-3 w-full animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="h-3 w-3/4 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function ParetoChartSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4 shadow-[var(--shadow-card)]"
    >
      <div className="mb-4 flex items-center justify-between">
        <div className="h-4 w-52 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
        <div className="h-7 w-28 animate-pulse rounded-xl bg-[var(--bg-surface-2)]" />
      </div>
      <div className="flex h-52 items-end gap-3 border-b border-l border-[var(--border-subtle)] p-3">
        {[85, 62, 44, 38, 28, 22, 18, 12].map((h, i) => (
          <div
            key={i}
            className="flex-1 animate-pulse rounded-t-lg bg-[var(--bg-surface-2)]"
            style={{ height: `${h}%` }}
          />
        ))}
      </div>
    </div>
  );
}

export function TableRowsSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div
      aria-hidden="true"
      className="overflow-hidden rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] shadow-[var(--shadow-card)]"
    >
      <div className="border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] px-4 py-2.5">
        <div className="h-3 w-64 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
      </div>
      <div className="divide-y divide-[var(--border-subtle)]">
        {Array.from({ length: rows }).map((_, idx) => (
          <div key={idx} className="grid grid-cols-6 items-center gap-4 px-4 py-3">
            <div className="h-3.5 w-16 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="col-span-2 h-3.5 w-44 animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="h-3.5 w-12 justify-self-end animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="h-3.5 w-20 justify-self-end animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
            <div className="h-2.5 w-24 justify-self-end animate-pulse rounded-full bg-[var(--bg-surface-2)]" />
          </div>
        ))}
      </div>
    </div>
  );
}
