"use client";

import React, { useEffect, useRef } from "react";
import gsap from "gsap";
import { Building2, Plus } from "lucide-react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";

interface BottomInsightsColumnProps {
  report: GlosasReportResponse;
  onJumpToCentros: () => void;
}

export function BottomInsightsColumn({
  report,
  onJumpToCentros,
}: BottomInsightsColumnProps) {
  const barRef = useRef<HTMLDivElement | null>(null);
  const pct = Math.min(Math.max(report.kpis.porcentaje_glosado, 3), 100);
  const topCentros = report.resumen_por_centro_costo.slice(0, 2);

  useEffect(() => {
    if (!barRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        "[data-limit-fill]",
        { scaleX: 0 },
        {
          scaleX: 1,
          duration: 0.75,
          ease: "power3.out",
          transformOrigin: "left center",
        }
      );
    }, barRef);
    return () => ctx.revert();
  }, [report.meta.generated_at, pct]);

  return (
    <div ref={barRef} className="flex flex-col gap-5">
      {/* Card 1: Monthly Spending Limit equivalent -> Relacion Glosado vs Facturado */}
      <section className="rounded-[24px] border border-slate-200/70 bg-white p-5 shadow-[0_4px_24px_-6px_rgba(15,41,77,0.06)] dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h3 className="text-[14px] font-bold text-[#0F294D] dark:text-white">
            Relacion Glosado vs Facturado
          </h3>
          <span className="rounded-full bg-[#EFF6FF] px-2.5 py-0.5 text-[11px] font-bold text-[#1D4ED8] dark:bg-blue-950 dark:text-sky-300">
            {formatPct(report.kpis.porcentaje_glosado)}
          </span>
        </div>

        <div className="striped-blue-track mt-4 h-3 w-full overflow-hidden rounded-full">
          <div
            data-limit-fill
            className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#0F294D]"
            style={{ width: `${pct}%` }}
          />
        </div>

        <div className="mt-2.5 flex items-center justify-between text-xs">
          <p className="text-slate-500 dark:text-slate-400">
            <span className="font-bold text-[#0F294D] dark:text-white">
              {formatCop(report.kpis.valor_total_glosado)}
            </span>{" "}
            glosado de
          </p>
          <p className="font-bold text-[#0F294D] dark:text-white">
            {formatCopCompact(report.kpis.valor_total_facturado)}
          </p>
        </div>
      </section>

      {/* Card 2: My Cards equivalent -> Top 2 Centros de Costo in Clinical Blue */}
      <section className="rounded-[24px] border border-slate-200/70 bg-white p-5 shadow-[0_4px_24px_-6px_rgba(15,41,77,0.06)] dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-xl bg-[#F4F7FC] text-[#0F294D] dark:bg-slate-800 dark:text-sky-300">
              <Building2 className="h-3.5 w-3.5" />
            </span>
            <h3 className="text-[14px] font-bold text-[#0F294D] dark:text-white">
              Top Centros de Costo
            </h3>
          </div>

          <button
            type="button"
            onClick={onJumpToCentros}
            className="inline-flex items-center gap-1 rounded-full bg-[#F4F7FC] px-3 py-1 text-[11px] font-semibold text-[#0F294D] transition hover:bg-[#E7EFFB] dark:bg-slate-800 dark:text-slate-200"
          >
            <Plus className="h-3 w-3" />
            Ver tabla
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {topCentros.length === 0 ? (
            <div className="col-span-2 rounded-[20px] bg-[#F7F9FC] p-5 text-center text-xs text-slate-400 dark:bg-slate-800/60">
              Sin centros de costo registrados
            </div>
          ) : (
            topCentros.map((cc, idx) => {
              const isPrimary = idx === 0;
              return (
                <div
                  key={`${cc.codigo_centro_costo}-${cc.nombre_centro_costo}`}
                  className={`relative overflow-hidden rounded-[20px] p-4 text-white shadow-sm ${
                    isPrimary
                      ? "bg-gradient-to-br from-[#0F294D] via-[#153666] to-[#1E3A8A]"
                      : "bg-gradient-to-br from-[#2563EB] via-[#1D4ED8] to-[#1E40AF]"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-semibold backdrop-blur-xs">
                      Top #{idx + 1}
                    </span>
                    <span className="font-mono text-[10px] text-blue-100">
                      {cc.codigo_centro_costo}
                    </span>
                  </div>

                  <p className="mt-4 line-clamp-1 text-xs font-bold">
                    {cc.nombre_centro_costo}
                  </p>
                  <p className="mt-1 text-lg font-bold tracking-tight">
                    {formatCopCompact(cc.total_valor_glosado)}
                  </p>

                  <div className="mt-3 flex items-center justify-between text-[10px] text-blue-100">
                    <span>{formatInt(cc.cantidad_glosas)} glosas</span>
                    <span className="font-semibold text-white">
                      {formatPct(cc.participacion_pct)}
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </section>
    </div>
  );
}
