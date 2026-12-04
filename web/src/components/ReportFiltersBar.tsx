"use client";

import React from "react";
import { RefreshCw } from "lucide-react";
import type { EntidadCatalogoNit } from "@/lib/types";

export interface ReportQueryState {
  periodicity: string;
  mode: "rolling" | "calendar";
  fecha_desde: string;
  fecha_hasta: string;
  entidad_filter: string;
  group_by_entity: "entidad" | "plan";
}

interface ReportFiltersBarProps {
  query: ReportQueryState;
  entidades: EntidadCatalogoNit[];
  loading: boolean;
  onChange: (patch: Partial<ReportQueryState>) => void;
  onRefresh: () => void;
}

const PERIODICITIES = [
  { value: "SEMANAL", label: "Semanal (7 dias)" },
  { value: "QUINCENAL", label: "Quincenal (15 dias)" },
  { value: "MENSUAL", label: "Mensual (30 dias)" },
  { value: "TRIMESTRAL", label: "Trimestral (90 dias)" },
  { value: "SEMESTRAL", label: "Semestral (180 dias)" },
  { value: "PERSONALIZADO", label: "Personalizado" },
];

export function ReportFiltersBar({
  query,
  entidades,
  loading,
  onChange,
  onRefresh,
}: ReportFiltersBarProps) {
  return (
    <section className="rounded-[22px] border border-slate-200/70 bg-white px-4 py-3 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.05)] dark:border-slate-800 dark:bg-slate-900">
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-12 lg:items-center">
        <div className="lg:col-span-2">
          <select
            aria-label="Periodicidad"
            value={query.periodicity}
            onChange={(e) => onChange({ periodicity: e.target.value })}
            className="h-9 w-full rounded-full border border-slate-200 bg-[#F7F9FC] px-3.5 text-xs font-semibold text-[#0F294D] outline-none transition focus:border-[#2563EB] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            {PERIODICITIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <select
            aria-label="Calculo de rango"
            value={query.mode}
            onChange={(e) =>
              onChange({ mode: e.target.value as "rolling" | "calendar" })
            }
            className="h-9 w-full rounded-full border border-slate-200 bg-[#F7F9FC] px-3.5 text-xs font-semibold text-[#0F294D] outline-none transition focus:border-[#2563EB] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            <option value="rolling">Ultimos N dias</option>
            <option value="calendar">Calendario natural</option>
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2 lg:col-span-3">
          <input
            aria-label="Fecha desde"
            type="date"
            value={query.fecha_desde}
            onChange={(e) =>
              onChange({
                fecha_desde: e.target.value,
                periodicity: "PERSONALIZADO",
              })
            }
            className="h-9 w-full rounded-full border border-slate-200 bg-[#F7F9FC] px-3 text-xs font-medium text-[#0F294D] outline-none transition focus:border-[#2563EB] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          />
          <input
            aria-label="Fecha hasta"
            type="date"
            value={query.fecha_hasta}
            onChange={(e) =>
              onChange({
                fecha_hasta: e.target.value,
                periodicity: "PERSONALIZADO",
              })
            }
            className="h-9 w-full rounded-full border border-slate-200 bg-[#F7F9FC] px-3 text-xs font-medium text-[#0F294D] outline-none transition focus:border-[#2563EB] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          />
        </div>

        <div className="lg:col-span-2">
          <select
            aria-label="Entidad o EPS por NIT"
            value={query.entidad_filter}
            onChange={(e) => onChange({ entidad_filter: e.target.value })}
            className="h-9 w-full rounded-full border border-slate-200 bg-[#F7F9FC] px-3.5 text-xs font-semibold text-[#0F294D] outline-none transition focus:border-[#2563EB] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            <option value="TODAS">Todas las entidades (NIT)</option>
            {entidades.map((ent) => (
              <option key={ent.filter_key} value={ent.filter_key}>
                {ent.entidad} {ent.nit ? `(${ent.nit})` : ""} · {ent.cantidad_glosas}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <select
            aria-label="Agrupacion inicial"
            value={query.group_by_entity}
            onChange={(e) =>
              onChange({ group_by_entity: e.target.value as "entidad" | "plan" })
            }
            className="h-9 w-full rounded-full border border-slate-200 bg-[#F7F9FC] px-3.5 text-xs font-semibold text-[#0F294D] outline-none transition focus:border-[#2563EB] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            <option value="entidad">Agrupar: NIT / Entidad</option>
            <option value="plan">Agrupar: Plan Beneficios</option>
          </select>
        </div>

        <div className="lg:col-span-1">
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-full bg-[#0F294D] px-3 text-xs font-semibold text-white transition hover:bg-[#163868] disabled:opacity-60 dark:bg-blue-600"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span className="lg:hidden xl:inline">Aplicar</span>
          </button>
        </div>
      </div>
    </section>
  );
}
