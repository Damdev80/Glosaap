"use client";

import React, { useEffect, useRef } from "react";
import gsap from "gsap";
import { Building2, FileCheck2, Layers, Percent } from "lucide-react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { CountUp } from "@/components/reactbits/CountUp";

interface KpiGridProps {
  report: GlosasReportResponse;
  refreshKey: string;
}

export function KpiGrid({ report, refreshKey }: KpiGridProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { kpis } = report;

  useEffect(() => {
    if (!containerRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        "[data-kpi-card]",
        { opacity: 0, y: 12, scale: 0.98 },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          duration: 0.42,
          stagger: 0.07,
          ease: "power3.out",
        }
      );
    }, containerRef);

    return () => ctx.revert();
  }, [refreshKey]);

  return (
    <section
      ref={containerRef}
      className="grid h-full grid-cols-2 gap-3 rounded-[24px] border border-slate-200/70 bg-white p-4 shadow-[0_4px_24px_-6px_rgba(15,41,77,0.06)] dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Featured Hero Tile (matching orange tile, rendered in Clinical Royal Blue gradient) */}
      <div
        data-kpi-card
        className="flex flex-col justify-between rounded-[20px] bg-gradient-to-br from-[#2563EB] via-[#1D4ED8] to-[#0F294D] p-4 text-white shadow-sm"
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-medium text-blue-100">Total Glosas</span>
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white/15 text-white">
            <Layers className="h-4 w-4" />
          </span>
        </div>

        <div className="mt-3">
          <p className="text-[26px] font-bold leading-tight tracking-tight">
            <CountUp to={kpis.total_glosas} formatter={(n) => formatInt(n)} />
          </p>
          <p className="mt-1.5 inline-flex items-center rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-semibold text-blue-50">
            Prom: {formatCop(kpis.promedio_por_glosa)}
          </p>
        </div>
      </div>

      {/* Tile 2 */}
      <div
        data-kpi-card
        className="flex flex-col justify-between rounded-[20px] bg-[#F7F9FC] p-4 dark:bg-slate-800/70"
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Facturas Afectadas
          </span>
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#1D4ED8] shadow-xs dark:bg-slate-900 dark:text-sky-400">
            <FileCheck2 className="h-4 w-4" />
          </span>
        </div>

        <div className="mt-3">
          <p className="text-[26px] font-bold leading-tight tracking-tight text-[#0F294D] dark:text-white">
            <CountUp to={kpis.total_facturas} formatter={(n) => formatInt(n)} />
          </p>
          <p className="mt-1.5 truncate text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Facturado: {formatCopCompact(kpis.valor_total_facturado)}
          </p>
        </div>
      </div>

      {/* Tile 3 */}
      <div
        data-kpi-card
        className="flex flex-col justify-between rounded-[20px] bg-[#F7F9FC] p-4 dark:bg-slate-800/70"
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Tasa Glosada
          </span>
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#1D4ED8] shadow-xs dark:bg-slate-900 dark:text-sky-400">
            <Percent className="h-4 w-4" />
          </span>
        </div>

        <div className="mt-3">
          <p className="text-[26px] font-bold leading-tight tracking-tight text-[#0F294D] dark:text-white">
            <CountUp to={kpis.porcentaje_glosado} formatter={(n) => formatPct(n)} />
          </p>
          <p className="mt-1.5 truncate text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
            Glosado vs facturado
          </p>
        </div>
      </div>

      {/* Tile 4 */}
      <div
        data-kpi-card
        className="flex flex-col justify-between rounded-[20px] bg-[#F7F9FC] p-4 dark:bg-slate-800/70"
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Servicios / Centros
          </span>
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#1D4ED8] shadow-xs dark:bg-slate-900 dark:text-sky-400">
            <Building2 className="h-4 w-4" />
          </span>
        </div>

        <div className="mt-3">
          <p className="text-[26px] font-bold leading-tight tracking-tight text-[#0F294D] dark:text-white">
            <CountUp
              to={report.resumen_por_servicio.length}
              formatter={(n) => formatInt(n)}
            />
          </p>
          <p className="mt-1.5 truncate text-[11px] font-medium text-slate-500 dark:text-slate-400">
            {report.resumen_por_centro_costo.length} centros de costo
          </p>
        </div>
      </div>
    </section>
  );
}
