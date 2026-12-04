"use client";

import React from "react";
import { ArrowDownToLine, ArrowUpRight, Database } from "lucide-react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { CountUp } from "@/components/reactbits/CountUp";

interface HeroSummaryCardProps {
  report: GlosasReportResponse;
  selectedFilter: string;
  onSelectEntity: (filterKey: string) => void;
  onExportExcel: () => void;
  onExportPdf: () => void;
}

export function HeroSummaryCard({
  report,
  selectedFilter,
  onSelectEntity,
  onExportExcel,
  onExportPdf,
}: HeroSummaryCardProps) {
  const topThreeEntities = report.resumen_por_entidad.slice(0, 3);

  return (
    <section className="flex h-full flex-col justify-between rounded-[24px] border border-slate-200/70 bg-white p-5 shadow-[0_4px_24px_-6px_rgba(15,41,77,0.06)] dark:border-slate-800 dark:bg-slate-900">
      {/* Top header + DB pill */}
      <div>
        <div className="flex items-center justify-between gap-2">
          <span className="text-[13px] font-semibold text-slate-600 dark:text-slate-300">
            Valor Total Glosado
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200/80 bg-[#F7F9FC] px-2.5 py-1 text-[11px] font-semibold text-[#0F294D] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
            <Database className="h-3 w-3 text-[#2563EB] dark:text-sky-400" />
            {report.meta.database_name}
          </span>
        </div>

        {/* Hero figure */}
        <p className="mt-2 text-[30px] font-bold tracking-tight text-[#0F294D] dark:text-white">
          <CountUp
            to={report.kpis.valor_total_glosado}
            formatter={(val) => formatCop(val)}
          />
        </p>

        {/* Trend chip */}
        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-0.5 rounded-full bg-blue-50 px-2 py-0.5 font-bold text-[#1D4ED8] dark:bg-blue-950/80 dark:text-sky-300">
            {formatPct(report.kpis.porcentaje_glosado)}
          </span>
          <span className="text-slate-400 dark:text-slate-400">
            sobre facturado · {report.meta.period_label}
          </span>
        </div>

        {/* Two Action Pills (matching reference Transfer / Request) */}
        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={onExportExcel}
            className="inline-flex h-10 items-center justify-center gap-1.5 rounded-full bg-[#0F294D] px-4 text-xs font-semibold text-white transition hover:bg-[#163868] dark:bg-blue-600 dark:hover:bg-blue-700"
          >
            <ArrowDownToLine className="h-3.5 w-3.5" />
            Exportar Excel
          </button>

          <button
            type="button"
            onClick={onExportPdf}
            className="inline-flex h-10 items-center justify-center gap-1.5 rounded-full bg-[#F4F7FC] px-4 text-xs font-semibold text-[#0F294D] transition hover:bg-[#E7EFFB] dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700"
          >
            <ArrowUpRight className="h-3.5 w-3.5 text-[#2563EB] dark:text-sky-400" />
            PDF Ejecutivo
          </button>
        </div>
      </div>

      {/* Bottom 3 Entities Strip (matching Wallets mini-cards) */}
      <div className="mt-5">
        <div className="mb-2.5 flex items-center justify-between text-xs">
          <div className="flex items-center gap-2">
            <span className="font-bold text-[#0F294D] dark:text-white">
              Entidades
            </span>
            <span className="text-slate-300 dark:text-slate-700">|</span>
            <span className="text-slate-500 dark:text-slate-400">
              {report.entidades_catalogo_nit.length} NIT activos
            </span>
          </div>
          {selectedFilter !== "TODAS" && (
            <button
              type="button"
              onClick={() => onSelectEntity("TODAS")}
              className="text-[11px] font-semibold text-[#2563EB] hover:underline dark:text-sky-400"
            >
              Ver todas
            </button>
          )}
        </div>

        <div className="grid grid-cols-3 gap-2">
          {topThreeEntities.length === 0 ? (
            <div className="col-span-3 rounded-2xl bg-[#F7F9FC] p-3 text-center text-xs text-slate-400 dark:bg-slate-800/60">
              Sin entidades en este corte
            </div>
          ) : (
            topThreeEntities.map((ent, index) => {
              const isSelected = selectedFilter === ent.filter_key;
              return (
                <button
                  key={`${ent.filter_key}-${index}`}
                  type="button"
                  onClick={() =>
                    onSelectEntity(isSelected ? "TODAS" : ent.filter_key)
                  }
                  className={`rounded-2xl border p-2.5 text-left transition ${
                    isSelected
                      ? "border-[#2563EB] bg-[#EFF6FF] dark:border-sky-500 dark:bg-blue-950/60"
                      : "border-slate-200/60 bg-[#F7F9FC] hover:border-blue-300 hover:bg-white dark:border-slate-800 dark:bg-slate-800/70 dark:hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-white text-[10px] font-bold text-[#1D4ED8] shadow-xs dark:bg-slate-900 dark:text-sky-300">
                      {index + 1}
                    </span>
                    <span className="text-[10px] font-bold text-[#2563EB] dark:text-sky-400">
                      {formatPct(ent.participacion_pct)}
                    </span>
                  </div>

                  <p className="mt-2 truncate text-[11px] font-bold text-[#0F294D] dark:text-white">
                    {ent.entidad}
                  </p>
                  <p className="mt-0.5 text-xs font-bold text-slate-800 dark:text-slate-100">
                    {formatCopCompact(ent.valor_glosado)}
                  </p>
                  <p className="mt-1 truncate text-[10px] text-emerald-600 dark:text-emerald-400">
                    {formatInt(ent.cantidad_glosas)} glosas
                  </p>
                </button>
              );
            })
          )}
        </div>
      </div>
    </section>
  );
}
