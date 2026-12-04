"use client";

import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { ChevronLeft, ChevronRight, Search, SlidersHorizontal } from "lucide-react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatInt, formatPct, formatShortDate } from "@/lib/format";

export type ReportTableTab =
  | "detalle"
  | "servicios"
  | "centros"
  | "motivos"
  | "conceptos"
  | "facturadores";

export interface LocalTableFilters {
  search: string;
  estado: string;
  tipo_servicio: string;
  motivo_general: string;
}

interface ReportTablesPanelProps {
  report: GlosasReportResponse;
  activeTab: ReportTableTab;
  onTabChange: (tab: ReportTableTab) => void;
  filters: LocalTableFilters;
  onFiltersChange: (patch: Partial<LocalTableFilters>) => void;
  onPageChange: (nextPage: number) => void;
  searchInputRef?: React.RefObject<HTMLInputElement | null>;
}

const TABS: Array<{ key: ReportTableTab; label: string }> = [
  { key: "detalle", label: "Detalle" },
  { key: "servicios", label: "Servicios" },
  { key: "centros", label: "Centros" },
  { key: "motivos", label: "Motivos" },
  { key: "conceptos", label: "Conceptos" },
  { key: "facturadores", label: "Facturadores" },
];

function getServiceBadgeClass(tipo: string): string {
  switch (tipo) {
    case "Medicamento":
      return "bg-[#EFF6FF] text-[#1D4ED8] dark:bg-blue-950/70 dark:text-sky-300";
    case "Insumo":
      return "bg-sky-50 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300";
    case "Consulta":
      return "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300";
    case "Estancia":
      return "bg-cyan-50 text-cyan-800 dark:bg-cyan-950/70 dark:text-cyan-300";
    case "Procedimiento":
      return "bg-teal-50 text-teal-700 dark:bg-teal-950/70 dark:text-teal-300";
    default:
      return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";
  }
}

function getStatusDotClass(estado: string): string {
  const norm = estado.toLowerCase();
  if (norm.includes("confirm")) return "bg-emerald-500";
  if (norm.includes("pend") || norm.includes("anul")) return "bg-rose-500";
  if (norm.includes("proc") || norm.includes("resp")) return "bg-amber-500";
  return "bg-blue-600";
}

export function ReportTablesPanel({
  report,
  activeTab,
  onTabChange,
  filters,
  onFiltersChange,
  onPageChange,
  searchInputRef,
}: ReportTablesPanelProps) {
  const [showDropdownFilters, setShowDropdownFilters] = useState(false);

  const searchLower = filters.search.trim().toLowerCase();

  const serviciosFiltered = useMemo(() => {
    return report.resumen_por_servicio.filter((row) => {
      if (
        filters.tipo_servicio !== "TODOS" &&
        row.tipo_servicio.toLowerCase() !== filters.tipo_servicio.toLowerCase()
      ) {
        return false;
      }
      if (!searchLower) return true;
      const text = `${row.codigo_servicio} ${row.servicio_glosado} ${row.tipo_servicio} ${row.codigo_cum} ${row.codigo_ium}`.toLowerCase();
      return text.includes(searchLower);
    });
  }, [report.resumen_por_servicio, filters.tipo_servicio, searchLower]);

  const centrosFiltered = useMemo(() => {
    if (!searchLower) return report.resumen_por_centro_costo;
    return report.resumen_por_centro_costo.filter((row) =>
      `${row.codigo_centro_costo} ${row.nombre_centro_costo}`
        .toLowerCase()
        .includes(searchLower)
    );
  }, [report.resumen_por_centro_costo, searchLower]);

  const motivosFiltered = useMemo(() => {
    return report.resumen_top_motivos.filter((row) => {
      if (
        filters.motivo_general !== "TODOS" &&
        row.codigo_motivo.toUpperCase() !== filters.motivo_general.toUpperCase()
      ) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_motivo} ${row.motivo_general}`
        .toLowerCase()
        .includes(searchLower);
    });
  }, [report.resumen_top_motivos, filters.motivo_general, searchLower]);

  const conceptosFiltered = useMemo(() => {
    if (!searchLower) return report.resumen_top_conceptos;
    return report.resumen_top_conceptos.filter((row) =>
      `${row.codigo_concepto} ${row.nombre_concepto} ${row.clase_objecion}`
        .toLowerCase()
        .includes(searchLower)
    );
  }, [report.resumen_top_conceptos, searchLower]);

  const facturadoresFiltered = useMemo(() => {
    if (!searchLower) return report.resumen_por_facturador;
    return report.resumen_por_facturador.filter((row) =>
      `${row.usuario_facturador} ${row.nombre_facturador}`
        .toLowerCase()
        .includes(searchLower)
    );
  }, [report.resumen_por_facturador, searchLower]);

  const { items, page, total_pages, total_filtered, total_records } =
    report.registros_page;

  const activeFiltersCount = [
    filters.estado !== "TODOS",
    filters.tipo_servicio !== "TODOS",
    filters.motivo_general !== "TODOS",
  ].filter(Boolean).length;

  return (
    <section className="flex h-full flex-col rounded-[24px] border border-slate-200/70 bg-white p-5 shadow-[0_4px_24px_-6px_rgba(15,41,77,0.06)] dark:border-slate-800 dark:bg-slate-900">
      {/* Header Row matching "Recent Activities + Search + Filter" */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-[15px] font-bold text-[#0F294D] dark:text-white">
            Actividad y Desglose
          </h3>

          {/* Pill Subtabs */}
          <div className="flex flex-wrap items-center gap-1 rounded-full bg-[#F4F7FC] p-1 dark:bg-slate-800">
            {TABS.map((tab) => {
              const isActive = activeTab === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => onTabChange(tab.key)}
                  className={`relative rounded-full px-3 py-1 text-[11px] font-semibold transition-colors ${
                    isActive
                      ? "text-white"
                      : "text-slate-500 hover:text-[#0F294D] dark:text-slate-400 dark:hover:text-white"
                  }`}
                >
                  {isActive && (
                    <motion.span
                      layoutId="tableSubTabPill"
                      transition={{ type: "spring", stiffness: 420, damping: 32 }}
                      className="absolute inset-0 rounded-full bg-[#0F294D] dark:bg-blue-600"
                    />
                  )}
                  <span className="relative z-10">{tab.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Right Search & Filter Pill */}
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              ref={searchInputRef}
              type="text"
              value={filters.search}
              onChange={(e) => onFiltersChange({ search: e.target.value })}
              placeholder="Buscar factura, CUM, servicio..."
              className="h-9 w-48 rounded-full border border-slate-200/90 bg-[#F7F9FC] pl-8 pr-3 text-xs text-[#0F294D] outline-none transition focus:w-60 focus:border-[#2563EB] focus:bg-white sm:w-56 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>

          <button
            type="button"
            onClick={() => setShowDropdownFilters((prev) => !prev)}
            className={`inline-flex h-9 items-center gap-1.5 rounded-full border px-3.5 text-xs font-semibold transition ${
              showDropdownFilters || activeFiltersCount > 0
                ? "border-[#2563EB] bg-[#EFF6FF] text-[#1D4ED8] dark:border-sky-500 dark:bg-blue-950/60 dark:text-sky-300"
                : "border-slate-200/90 bg-[#F7F9FC] text-[#0F294D] hover:bg-[#EFF6FF] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Filtros
            {activeFiltersCount > 0 && (
              <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-[#2563EB] text-[10px] text-white">
                {activeFiltersCount}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* Expandable Filter Strip */}
      {showDropdownFilters && (
        <div className="mt-3 grid grid-cols-1 gap-2 rounded-2xl bg-[#F7F9FC] p-3 sm:grid-cols-3 dark:bg-slate-800/70">
          <select
            aria-label="Filtrar por estado"
            value={filters.estado}
            onChange={(e) => onFiltersChange({ estado: e.target.value })}
            className="h-8 rounded-full border border-slate-200 bg-white px-3 text-xs font-medium text-[#0F294D] outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            <option value="TODOS">Estado: Todos</option>
            {report.available_filters.estados.map((est) => (
              <option key={est} value={est}>
                {est}
              </option>
            ))}
          </select>

          <select
            aria-label="Filtrar por tipo de servicio"
            value={filters.tipo_servicio}
            onChange={(e) => onFiltersChange({ tipo_servicio: e.target.value })}
            className="h-8 rounded-full border border-slate-200 bg-white px-3 text-xs font-medium text-[#0F294D] outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            <option value="TODOS">Clasificacion: Todas</option>
            {report.available_filters.tipos_servicio.map((tipo) => (
              <option key={tipo} value={tipo}>
                {tipo}
              </option>
            ))}
          </select>

          <select
            aria-label="Filtrar por motivo general"
            value={filters.motivo_general}
            onChange={(e) => onFiltersChange({ motivo_general: e.target.value })}
            className="h-8 rounded-full border border-slate-200 bg-white px-3 text-xs font-medium text-[#0F294D] outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            <option value="TODOS">Motivo General: Todos</option>
            {report.available_filters.motivos_general.map((mot) => (
              <option key={mot.codigo} value={mot.codigo}>
                {mot.codigo} - {mot.label}
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Clean Rounded Table Container */}
      <div className="mt-4 flex-1 overflow-x-auto rounded-2xl border border-slate-100 dark:border-slate-800">
        {activeTab === "detalle" && (
          <table className="w-full min-w-[960px] text-left text-xs">
            <thead>
              <tr className="bg-[#F7F9FC] text-[11px] font-semibold text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                <th className="px-3.5 py-2.5">N. Glosa / Ref</th>
                <th className="px-3.5 py-2.5">Factura</th>
                <th className="px-3.5 py-2.5">Entidad / NIT</th>
                <th className="px-3.5 py-2.5">Servicio (Cod / CUM / IUM)</th>
                <th className="px-3.5 py-2.5">Centro Costo</th>
                <th className="px-3.5 py-2.5">Estado</th>
                <th className="px-3.5 py-2.5">Fecha</th>
                <th className="px-3.5 py-2.5 text-right">Valor Glosado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-slate-400">
                    Sin registros para los filtros seleccionados.
                  </td>
                </tr>
              ) : (
                items.map((rec, idx) => (
                  <tr
                    key={`${rec.id_glosa}-${rec.numero_factura}-${idx}`}
                    className="transition-colors hover:bg-[#F7F9FC]/90 dark:hover:bg-slate-800/40"
                  >
                    <td className="px-3.5 py-2.5">
                      <p className="font-mono font-bold text-[#0F294D] dark:text-white">
                        {rec.id_glosa || "-"}
                      </p>
                      <p className="text-[10px] text-slate-400">
                        {rec.referencia_glosa_eps || "Sin ref."}
                      </p>
                    </td>
                    <td className="px-3.5 py-2.5">
                      <p className="font-semibold text-[#2563EB] dark:text-sky-400">
                        {rec.numero_factura || "-"}
                      </p>
                      <p className="text-[10px] text-slate-400">
                        {rec.dias_factura_glosa !== "" ? `${rec.dias_factura_glosa}d dif.` : "-"}
                      </p>
                    </td>
                    <td className="px-3.5 py-2.5">
                      <p className="max-w-[170px] truncate font-semibold text-[#0F294D] dark:text-slate-100">
                        {rec.entidad_eps}
                      </p>
                      <p className="text-[10px] text-slate-400">
                        {rec.nit_entidad || "S/N"} · {rec.codigo_glosa}
                      </p>
                    </td>
                    <td className="px-3.5 py-2.5">
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`inline-block shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${getServiceBadgeClass(
                            rec.tipo_servicio
                          )}`}
                        >
                          {rec.tipo_servicio || "Servicio"}
                        </span>
                        <span className="max-w-[180px] truncate font-medium text-slate-700 dark:text-slate-200">
                          {rec.servicio_glosado || "-"}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[10px] text-slate-400">
                        Cod: {rec.codigo_servicio || "-"}
                        {rec.tipo_servicio === "Medicamento" && rec.codigo_cum
                          ? ` · CUM ${rec.codigo_cum}`
                          : ""}
                        {rec.tipo_servicio === "Medicamento" && rec.codigo_ium
                          ? ` · IUM ${rec.codigo_ium}`
                          : ""}
                      </p>
                    </td>
                    <td className="px-3.5 py-2.5 text-slate-600 dark:text-slate-300">
                      <p className="max-w-[140px] truncate">{rec.centro_costo || "-"}</p>
                    </td>
                    <td className="px-3.5 py-2.5">
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 dark:text-slate-300">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${getStatusDotClass(
                            rec.estado_glosa || ""
                          )}`}
                        />
                        {rec.estado_glosa || "-"}
                      </span>
                    </td>
                    <td className="px-3.5 py-2.5 whitespace-nowrap text-slate-500 dark:text-slate-400">
                      {formatShortDate(rec.fecha_glosa)}
                    </td>
                    <td className="px-3.5 py-2.5 text-right font-bold text-[#0F294D] dark:text-white">
                      {formatCop(rec.valor_glosado)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}

        {activeTab === "servicios" && (
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead>
              <tr className="bg-[#F7F9FC] text-[11px] font-semibold text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                <th className="px-3.5 py-2.5">Codigo</th>
                <th className="px-3.5 py-2.5">Servicio Glosado</th>
                <th className="px-3.5 py-2.5">Tipo</th>
                <th className="px-3.5 py-2.5">CUM</th>
                <th className="px-3.5 py-2.5">IUM</th>
                <th className="px-3.5 py-2.5 text-right">Glosas</th>
                <th className="px-3.5 py-2.5 text-right">Total Glosado</th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {serviciosFiltered.map((row, idx) => (
                <tr
                  key={`${row.codigo_servicio}-${row.servicio_glosado}-${idx}`}
                  className="hover:bg-[#F7F9FC] dark:hover:bg-slate-800/40"
                >
                  <td className="px-3.5 py-2.5 font-mono text-slate-600 dark:text-slate-300">
                    {row.codigo_servicio || "-"}
                  </td>
                  <td className="px-3.5 py-2.5 font-semibold text-[#0F294D] dark:text-white">
                    {row.servicio_glosado}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <span
                      className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-bold ${getServiceBadgeClass(
                        row.tipo_servicio
                      )}`}
                    >
                      {row.tipo_servicio}
                    </span>
                  </td>
                  <td className="px-3.5 py-2.5 font-mono text-slate-500 dark:text-slate-400">
                    {row.codigo_cum || "-"}
                  </td>
                  <td className="px-3.5 py-2.5 font-mono text-slate-500 dark:text-slate-400">
                    {row.codigo_ium || "-"}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">{formatInt(row.cantidad_glosas)}</td>
                  <td className="px-3.5 py-2.5 text-right font-bold text-[#0F294D] dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#2563EB] dark:text-sky-400">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "centros" && (
          <table className="w-full min-w-[620px] text-left text-xs">
            <thead>
              <tr className="bg-[#F7F9FC] text-[11px] font-semibold text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                <th className="px-3.5 py-2.5">Codigo</th>
                <th className="px-3.5 py-2.5">Centro de Costos</th>
                <th className="px-3.5 py-2.5 text-right">Glosas</th>
                <th className="px-3.5 py-2.5 text-right">Facturas</th>
                <th className="px-3.5 py-2.5 text-right">Total Glosado</th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {centrosFiltered.map((row) => (
                <tr
                  key={`${row.codigo_centro_costo}-${row.nombre_centro_costo}`}
                  className="hover:bg-[#F7F9FC] dark:hover:bg-slate-800/40"
                >
                  <td className="px-3.5 py-2.5 font-mono text-slate-600 dark:text-slate-300">
                    {row.codigo_centro_costo}
                  </td>
                  <td className="px-3.5 py-2.5 font-semibold text-[#0F294D] dark:text-white">
                    {row.nombre_centro_costo}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">{formatInt(row.cantidad_glosas)}</td>
                  <td className="px-3.5 py-2.5 text-right">{formatInt(row.facturas_afectadas)}</td>
                  <td className="px-3.5 py-2.5 text-right font-bold text-[#0F294D] dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#2563EB] dark:text-sky-400">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "motivos" && (
          <table className="w-full min-w-[600px] text-left text-xs">
            <thead>
              <tr className="bg-[#F7F9FC] text-[11px] font-semibold text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                <th className="px-3.5 py-2.5">Codigo</th>
                <th className="px-3.5 py-2.5">Motivo General</th>
                <th className="px-3.5 py-2.5 text-right">Glosas</th>
                <th className="px-3.5 py-2.5 text-right">Facturas</th>
                <th className="px-3.5 py-2.5 text-right">Total Glosado</th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {motivosFiltered.map((row) => (
                <tr
                  key={row.codigo_motivo}
                  className="hover:bg-[#F7F9FC] dark:hover:bg-slate-800/40"
                >
                  <td className="px-3.5 py-2.5 font-mono font-bold text-[#2563EB] dark:text-sky-400">
                    {row.codigo_motivo}
                  </td>
                  <td className="px-3.5 py-2.5 font-semibold text-[#0F294D] dark:text-white">
                    {row.motivo_general}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">{formatInt(row.cantidad_glosas)}</td>
                  <td className="px-3.5 py-2.5 text-right">{formatInt(row.facturas_afectadas)}</td>
                  <td className="px-3.5 py-2.5 text-right font-bold text-[#0F294D] dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#2563EB] dark:text-sky-400">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "conceptos" && (
          <table className="w-full min-w-[660px] text-left text-xs">
            <thead>
              <tr className="bg-[#F7F9FC] text-[11px] font-semibold text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                <th className="px-3.5 py-2.5">Codigo</th>
                <th className="px-3.5 py-2.5">Concepto</th>
                <th className="px-3.5 py-2.5">Clase</th>
                <th className="px-3.5 py-2.5 text-right">Glosas</th>
                <th className="px-3.5 py-2.5 text-right">Total Glosado</th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {conceptosFiltered.map((row) => (
                <tr
                  key={`${row.codigo_concepto}-${row.nombre_concepto}`}
                  className="hover:bg-[#F7F9FC] dark:hover:bg-slate-800/40"
                >
                  <td className="px-3.5 py-2.5 font-mono text-slate-600 dark:text-slate-300">
                    {row.codigo_concepto}
                  </td>
                  <td className="px-3.5 py-2.5 font-semibold text-[#0F294D] dark:text-white">
                    {row.nombre_concepto}
                  </td>
                  <td className="px-3.5 py-2.5 text-slate-500 dark:text-slate-400">
                    {row.clase_objecion}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">{formatInt(row.cantidad_glosas)}</td>
                  <td className="px-3.5 py-2.5 text-right font-bold text-[#0F294D] dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#2563EB] dark:text-sky-400">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "facturadores" && (
          <table className="w-full min-w-[600px] text-left text-xs">
            <thead>
              <tr className="bg-[#F7F9FC] text-[11px] font-semibold text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                <th className="px-3.5 py-2.5">Usuario</th>
                <th className="px-3.5 py-2.5">Nombre Facturador</th>
                <th className="px-3.5 py-2.5 text-right">Items</th>
                <th className="px-3.5 py-2.5 text-right">Facturas</th>
                <th className="px-3.5 py-2.5 text-right">Total Glosado</th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {facturadoresFiltered.map((row) => (
                <tr
                  key={row.usuario_facturador}
                  className="hover:bg-[#F7F9FC] dark:hover:bg-slate-800/40"
                >
                  <td className="px-3.5 py-2.5 font-mono font-bold text-[#0F294D] dark:text-white">
                    {row.usuario_facturador}
                  </td>
                  <td className="px-3.5 py-2.5 font-medium text-slate-700 dark:text-slate-200">
                    {row.nombre_facturador}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">
                    {formatInt(row.cantidad_items_glosados)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">
                    {formatInt(row.facturas_glosadas)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-bold text-[#0F294D] dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#2563EB] dark:text-sky-400">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination Footer */}
      {activeTab === "detalle" && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <p>
            Mostrando <span className="font-bold text-[#0F294D] dark:text-slate-200">{items.length}</span> de{" "}
            <span className="font-bold text-[#0F294D] dark:text-slate-200">{formatInt(total_filtered)}</span>{" "}
            registros ({formatInt(total_records)} totales)
          </p>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="inline-flex h-8 items-center gap-1 rounded-full border border-slate-200 bg-[#F7F9FC] px-3 font-semibold text-[#0F294D] transition hover:bg-[#EFF6FF] disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Ant.
            </button>
            <span className="px-2 font-semibold text-[#0F294D] dark:text-slate-200">
              {page} / {total_pages}
            </span>
            <button
              type="button"
              disabled={page >= total_pages}
              onClick={() => onPageChange(page + 1)}
              className="inline-flex h-8 items-center gap-1 rounded-full border border-slate-200 bg-[#F7F9FC] px-3 font-semibold text-[#0F294D] transition hover:bg-[#EFF6FF] disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              Sig.
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
