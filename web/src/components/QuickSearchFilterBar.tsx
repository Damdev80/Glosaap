"use client";

import React from "react";
import { RotateCcw, Search, X } from "lucide-react";
import type { GlosasReportResponse } from "@/lib/types";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import {
  getEstadoColors,
  getMotivoColors,
  getServiceTypeColors,
} from "@/lib/badges";
import { formatInt } from "@/lib/format";

interface QuickSearchFilterBarProps {
  report: GlosasReportResponse | null;
  filters: LocalTableFilters;
  onFiltersChange: (patch: Partial<LocalTableFilters>) => void;
  onResetAll: () => void;
}

export function QuickSearchFilterBar({
  report,
  filters,
  onFiltersChange,
  onResetAll,
}: QuickSearchFilterBarProps) {
  const hasAnyFilter =
    Boolean(filters.search.trim()) ||
    filters.estado !== "TODOS" ||
    filters.tipo_servicio !== "TODOS" ||
    filters.motivo_general !== "TODOS";

  const estadosSummary = report?.resumen_por_estado || [];
  const availableEstados =
    estadosSummary.length > 0
      ? estadosSummary.map((e) => ({
          estado: e.estado,
          count: e.cantidad_glosas,
        }))
      : (report?.available_filters.estados || []).map((est) => ({
          estado: est,
          count: null as number | null,
        }));

  const availableTipos = report?.available_filters.tipos_servicio || [];
  const availableMotivos = report?.available_filters.motivos_general || [];

  return (
    <section className="space-y-2 rounded-none border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
      {/* Top Row: Search + Quick Selectors + Reset */}
      <div className="grid grid-cols-1 gap-2 lg:grid-cols-12 lg:items-center">
        <div className="relative lg:col-span-5">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#188DCC]" />
          <input
            type="text"
            value={filters.search}
            onChange={(e) => onFiltersChange({ search: e.target.value })}
            placeholder="Buscar factura, estado, medicamento, CUM/IUM, motivo, NIT, centro de costo..."
            className="h-8.5 w-full rounded-none border border-slate-200 bg-[#FAFAFA] pl-8 pr-8 text-xs font-medium text-slate-900 outline-none transition focus:border-[#188DCC] focus:bg-white dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
          {filters.search && (
            <button
              type="button"
              onClick={() => onFiltersChange({ search: "" })}
              aria-label="Limpiar busqueda"
              className="absolute right-2 top-2 p-0.5 text-slate-400 hover:text-slate-700 dark:hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        <div className="lg:col-span-2">
          <select
            aria-label="Selector rapido de estado"
            value={filters.estado}
            onChange={(e) => onFiltersChange({ estado: e.target.value })}
            className={`h-8.5 w-full rounded-none border px-2.5 text-xs font-semibold outline-none transition focus:border-[#188DCC] ${
              filters.estado !== "TODOS"
                ? "border-[#188DCC] bg-[#EAF5FC] text-[#188DCC] dark:bg-slate-800"
                : "border-slate-200 bg-white text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            }`}
          >
            <option value="TODOS">Estado: Todos</option>
            {(report?.available_filters.estados || []).map((est) => (
              <option key={est} value={est}>
                Estado: {est}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <select
            aria-label="Selector rapido de tipo de servicio"
            value={filters.tipo_servicio}
            onChange={(e) => onFiltersChange({ tipo_servicio: e.target.value })}
            className={`h-8.5 w-full rounded-none border px-2.5 text-xs font-semibold outline-none transition focus:border-[#188DCC] ${
              filters.tipo_servicio !== "TODOS"
                ? "border-[#188DCC] bg-[#EAF5FC] text-[#188DCC] dark:bg-slate-800"
                : "border-slate-200 bg-white text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            }`}
          >
            <option value="TODOS">Clasificacion: Todas</option>
            {availableTipos.map((tipo) => (
              <option key={tipo} value={tipo}>
                Tipo: {tipo}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2 lg:col-span-3">
          <select
            aria-label="Selector rapido de motivo general"
            value={filters.motivo_general}
            onChange={(e) => onFiltersChange({ motivo_general: e.target.value })}
            className={`h-8.5 w-full rounded-none border px-2.5 text-xs font-semibold outline-none transition focus:border-[#188DCC] ${
              filters.motivo_general !== "TODOS"
                ? "border-[#188DCC] bg-[#EAF5FC] text-[#188DCC] dark:bg-slate-800"
                : "border-slate-200 bg-white text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            }`}
          >
            <option value="TODOS">Motivo General: Todos</option>
            {availableMotivos.map((mot) => (
              <option key={mot.codigo} value={mot.codigo}>
                {mot.codigo} - {mot.label}
              </option>
            ))}
          </select>

          {hasAnyFilter && (
            <button
              type="button"
              onClick={onResetAll}
              title="Limpiar filtros y busqueda"
              className="inline-flex h-8.5 shrink-0 items-center gap-1 rounded-none border border-rose-500 bg-rose-50 px-2.5 text-xs font-bold text-rose-700 transition hover:bg-rose-600 hover:text-white dark:bg-rose-950/60 dark:text-rose-300"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Limpiar
            </button>
          )}
        </div>
      </div>

      {/* Bottom Row: Vivid Semantic Chips for Estados, Tipos y Motivos */}
      <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2 dark:border-slate-800">
        <span className="mr-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
          Estados:
        </span>

        <button
          type="button"
          onClick={() => onFiltersChange({ estado: "TODOS" })}
          className={`inline-flex items-center gap-1.5 rounded-none border px-2.5 py-1 text-[11px] font-bold transition ${
            filters.estado === "TODOS"
              ? "border-[#188DCC] bg-[#188DCC] text-white"
              : "border-slate-300 bg-white text-slate-600 hover:border-[#188DCC] hover:text-[#188DCC] dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300"
          }`}
        >
          Todos
        </button>

        {availableEstados.map((item) => {
          const isActive =
            filters.estado.toLowerCase() === item.estado.toLowerCase();
          const colors = getEstadoColors(item.estado);
          return (
            <button
              key={item.estado}
              type="button"
              onClick={() =>
                onFiltersChange({ estado: isActive ? "TODOS" : item.estado })
              }
              className={`inline-flex items-center gap-1.5 rounded-none border px-2.5 py-1 text-[11px] font-bold transition ${
                isActive ? colors.active : colors.idle
              }`}
            >
              <span
                className={`h-2 w-2 shrink-0 rounded-none ${
                  isActive ? "bg-white" : colors.dot
                }`}
              />
              <span>{item.estado}</span>
              {item.count !== null && (
                <span
                  className={`px-1 text-[10px] font-bold ${
                    isActive
                      ? "bg-white/20 text-white"
                      : "bg-white/80 text-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  }`}
                >
                  {formatInt(item.count)}
                </span>
              )}
            </button>
          );
        })}

        {availableTipos.length > 0 && (
          <>
            <span className="mx-1.5 h-4 w-px bg-slate-200 dark:bg-slate-700" />
            <span className="mr-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Tipo:
            </span>
            {availableTipos.map((tipo) => {
              const isActive =
                filters.tipo_servicio.toLowerCase() === tipo.toLowerCase();
              const colors = getServiceTypeColors(tipo);
              return (
                <button
                  key={tipo}
                  type="button"
                  onClick={() =>
                    onFiltersChange({
                      tipo_servicio: isActive ? "TODOS" : tipo,
                    })
                  }
                  className={`inline-flex items-center gap-1.5 rounded-none border px-2.5 py-1 text-[11px] font-bold transition ${
                    isActive ? colors.active : colors.idle
                  }`}
                >
                  <span
                    className={`h-2 w-2 shrink-0 rounded-none ${
                      isActive ? "bg-white" : colors.dot
                    }`}
                  />
                  {tipo}
                </button>
              );
            })}
          </>
        )}

        {availableMotivos.length > 0 && (
          <>
            <span className="mx-1.5 h-4 w-px bg-slate-200 dark:bg-slate-700" />
            <span className="mr-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Motivo:
            </span>
            {availableMotivos.map((mot) => {
              const isActive =
                filters.motivo_general.toUpperCase() ===
                mot.codigo.toUpperCase();
              const colors = getMotivoColors(mot.codigo);
              return (
                <button
                  key={mot.codigo}
                  type="button"
                  onClick={() =>
                    onFiltersChange({
                      motivo_general: isActive ? "TODOS" : mot.codigo,
                    })
                  }
                  title={mot.label}
                  className={`inline-flex items-center gap-1.5 rounded-none border px-2.5 py-1 text-[11px] font-bold transition ${
                    isActive ? colors.active : colors.idle
                  }`}
                >
                  <span
                    className={`h-2 w-2 shrink-0 rounded-none ${
                      isActive ? "bg-white" : colors.dot
                    }`}
                  />
                  {mot.codigo}
                </button>
              );
            })}
          </>
        )}
      </div>
    </section>
  );
}
