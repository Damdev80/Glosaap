"use client";

import React, { useEffect, useRef } from "react";
import gsap from "gsap";
import { Info } from "lucide-react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { CountUp } from "@/components/reactbits/CountUp";

interface KpiBarProps {
  report: GlosasReportResponse;
  refreshKey: string;
}

export function KpiBar({ report, refreshKey }: KpiBarProps) {
  const barRef = useRef<HTMLDivElement | null>(null);
  const { kpis } = report;

  useEffect(() => {
    if (!barRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        "[data-kpi-cell]",
        { opacity: 0, y: 6 },
        {
          opacity: 1,
          y: 0,
          duration: 0.32,
          stagger: 0.05,
          ease: "power2.out",
        }
      );
    }, barRef);
    return () => ctx.revert();
  }, [refreshKey]);

  const cells = [
    {
      label: "Total Glosas",
      tooltip: "Numero total de glosas confirmadas en el corte",
      value: kpis.total_glosas,
      formatter: (n: number) => formatInt(n),
      sub: "Promedio por glosa",
      badge: formatCopCompact(kpis.promedio_por_glosa),
      badgeTone: "bg-[#EAF5FC] text-[#188DCC] dark:bg-slate-800 dark:text-[#188DCC]",
    },
    {
      label: "Valor Total Glosado",
      tooltip: "Suma total glosada en pesos colombianos",
      value: kpis.valor_total_glosado,
      formatter: (n: number) => formatCop(n),
      sub: "Sobre facturado",
      badge: formatPct(kpis.porcentaje_glosado),
      badgeTone: "bg-[#188DCC] text-white",
    },
    {
      label: "Facturas Afectadas",
      tooltip: "Cantidad de facturas unicas con objecion",
      value: kpis.total_facturas,
      formatter: (n: number) => formatInt(n),
      sub: "Total facturado",
      badge: formatCopCompact(kpis.valor_total_facturado),
      badgeTone: "bg-[#EAF5FC] text-[#188DCC] dark:bg-slate-800 dark:text-[#188DCC]",
    },
    {
      label: "Servicios Glosados",
      tooltip: "Servicios distintos y centros de costo del corte",
      value: report.resumen_por_servicio.length,
      formatter: (n: number) => formatInt(n),
      sub: `${report.entidades_catalogo_nit.length} entidades NIT`,
      badge: `${report.resumen_por_centro_costo.length} centros`,
      badgeTone: "bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-200",
    },
  ];

  return (
    <section
      ref={barRef}
      className="grid grid-cols-1 divide-y divide-slate-200 rounded-none border border-slate-200 bg-white sm:grid-cols-2 sm:divide-x sm:divide-y-0 xl:grid-cols-4 dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900"
    >
      {cells.map((cell) => (
        <div
          key={cell.label}
          data-kpi-cell
          className="flex flex-col justify-between px-4 py-3.5"
        >
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>{cell.label}</span>
            <span title={cell.tooltip}>
              <Info className="h-3.5 w-3.5 text-slate-300 dark:text-slate-600" />
            </span>
          </div>

          <p className="mt-1.5 text-[22px] font-bold tracking-tight text-slate-900 dark:text-white">
            <CountUp to={cell.value} formatter={cell.formatter} />
          </p>

          <div className="mt-1.5 flex items-center gap-2 text-[11px]">
            <span className="text-slate-400">{cell.sub}</span>
            <span
              className={`rounded-none px-1.5 py-0.5 font-semibold ${cell.badgeTone}`}
            >
              {cell.badge}
            </span>
          </div>
        </div>
      ))}
    </section>
  );
}
