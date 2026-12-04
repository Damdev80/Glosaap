"use client";

import React, { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Building2,
  CalendarRange,
  Check,
  Copy,
  Layers,
  Minus,
  Plus,
  X,
} from "lucide-react";
import type { GlosasReportResponse, RegistroGlosa } from "@/lib/types";
import { formatCop, formatInt, formatPct, formatShortDate } from "@/lib/format";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import {
  getEstadoColors,
  getMotivoColors,
  getServiceTypeColors,
} from "@/lib/badges";

export type ReportTableTab =
  | "detalle"
  | "servicios"
  | "centros"
  | "diferencias"
  | "motivos"
  | "conceptos"
  | "facturadores";

interface DataWorkspaceTableProps {
  report: GlosasReportResponse;
  activeTab: ReportTableTab;
  filters: LocalTableFilters;
  onQuickPeriodicity?: (periodicity: string) => void;
}

function rowKey(rec: RegistroGlosa, idx: number): string {
  return `${rec.id_glosa}-${rec.numero_factura}-${rec.codigo_servicio}-${idx}`;
}

export function DataWorkspaceTable({
  report,
  activeTab,
  filters,
  onQuickPeriodicity,
}: DataWorkspaceTableProps) {
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [copiedNotice, setCopiedNotice] = useState(false);
  const [expandedCentros, setExpandedCentros] = useState<Record<string, boolean>>({});
  const [expandedConceptos, setExpandedConceptos] = useState<Record<string, boolean>>({});

  const toggleCentro = (ccKey: string) => {
    setExpandedCentros((prev) => ({ ...prev, [ccKey]: !prev[ccKey] }));
  };

  const toggleConcepto = (conKey: string) => {
    setExpandedConceptos((prev) => ({ ...prev, [conKey]: !prev[conKey] }));
  };

  const searchLower = filters.search.trim().toLowerCase();
  const { items } = report.registros_page;

  const selectedRecords = useMemo(() => {
    const keySet = new Set(selectedKeys);
    return items.filter((rec, idx) => keySet.has(rowKey(rec, idx)));
  }, [items, selectedKeys]);

  const selectedSum = useMemo(
    () =>
      selectedRecords.reduce(
        (acc, rec) => acc + Number(rec.valor_glosado || 0),
        0
      ),
    [selectedRecords]
  );

  const allVisibleSelected =
    items.length > 0 &&
    items.every((rec, idx) => selectedKeys.includes(rowKey(rec, idx)));

  const toggleAllVisible = () => {
    if (allVisibleSelected) {
      setSelectedKeys([]);
    } else {
      setSelectedKeys(items.map((rec, idx) => rowKey(rec, idx)));
    }
  };

  const toggleRow = (key: string) => {
    setSelectedKeys((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    );
  };

  const handleCopyFacturas = async () => {
    const facturas = Array.from(
      new Set(selectedRecords.map((r) => r.numero_factura).filter(Boolean))
    );
    if (facturas.length === 0) return;
    try {
      await navigator.clipboard.writeText(facturas.join(", "));
      setCopiedNotice(true);
      setTimeout(() => setCopiedNotice(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const serviciosFiltered = useMemo(() => {
    return report.resumen_por_servicio.filter((row) => {
      if (
        filters.tipo_servicio !== "TODOS" &&
        row.tipo_servicio.toLowerCase() !== filters.tipo_servicio.toLowerCase()
      ) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_servicio} ${row.servicio_glosado} ${row.tipo_servicio} ${row.codigo_cum} ${row.codigo_ium}`
        .toLowerCase()
        .includes(searchLower);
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

  return (
    <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[var(--shadow-card)] dark:border-slate-800 dark:bg-slate-900">
      <div className="flex-1 overflow-auto">
        {activeTab === "detalle" && (
          <table className="w-full min-w-[1120px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="w-10 border-r border-slate-200 px-3 py-2.5 text-center dark:border-slate-800">
                  <button
                    type="button"
                    onClick={toggleAllVisible}
                    aria-label="Seleccionar todos"
                    className={`inline-flex h-4 w-4 items-center justify-center rounded border transition ${
                      allVisibleSelected
                        ? "border-[#188DCC] bg-[#188DCC] text-white"
                        : "border-slate-300 bg-white dark:border-slate-700 dark:bg-slate-900"
                    }`}
                  >
                    {allVisibleSelected && <Check className="h-3 w-3" />}
                  </button>
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  N. Glosa / Ref
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  Factura
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  Entidad / NIT
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  Servicio / Cod / CUM / IUM
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  Centro Costo
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  Estado
                </th>
                <th className="border-r border-slate-200 px-3 py-2.5 dark:border-slate-800">
                  F. Glosa
                </th>
                <th className="px-3 py-2.5 text-right">Valor Glosado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-14 text-center text-slate-400">
                    No se encontraron registros con los filtros actuales.
                  </td>
                </tr>
              ) : (
                items.map((rec, idx) => {
                  const key = rowKey(rec, idx);
                  const isSelected = selectedKeys.includes(key);
                  return (
                    <tr
                      key={key}
                      className={`transition-colors ${
                        isSelected
                          ? "bg-[#EAF5FC] dark:bg-slate-800/80"
                          : "hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                      }`}
                    >
                      <td className="border-r border-slate-100 px-3 py-2.5 text-center dark:border-slate-800/70">
                        <button
                          type="button"
                          onClick={() => toggleRow(key)}
                          aria-label={`Seleccionar glosa ${rec.id_glosa}`}
                          className={`inline-flex h-4 w-4 items-center justify-center rounded border transition ${
                            isSelected
                              ? "border-[#188DCC] bg-[#188DCC] text-white"
                              : "border-slate-300 bg-white dark:border-slate-700 dark:bg-slate-900"
                          }`}
                        >
                          {isSelected && <Check className="h-3 w-3" />}
                        </button>
                      </td>
                      <td className="border-r border-slate-100 px-3 py-2.5 dark:border-slate-800/70">
                        <span className="font-mono font-semibold text-slate-900 dark:text-white">
                          {rec.id_glosa || "-"}
                        </span>
                        {rec.referencia_glosa_eps && (
                          <p className="text-[10px] text-slate-400">
                            {rec.referencia_glosa_eps}
                          </p>
                        )}
                      </td>
                      <td className="border-r border-slate-100 px-3 py-2.5 dark:border-slate-800/70">
                        <span className="font-semibold text-[#188DCC]">
                          {rec.numero_factura || "-"}
                        </span>
                        <p className="text-[10px] text-slate-400">
                          {rec.dias_factura_glosa !== ""
                            ? `${rec.dias_factura_glosa}d dif.`
                            : "-"}
                        </p>
                      </td>
                      <td className="border-r border-slate-100 px-3 py-2.5 dark:border-slate-800/70">
                        <p className="max-w-[180px] truncate font-medium text-slate-900 dark:text-slate-100">
                          {rec.entidad_eps}
                        </p>
                        <p className="text-[10px] text-slate-400">
                          {rec.nit_entidad || "S/N"} · {rec.codigo_glosa}
                        </p>
                      </td>
                      <td className="border-r border-slate-100 px-3 py-2.5 dark:border-slate-800/70">
                        <div className="flex items-center gap-1.5">
                          {(() => {
                            const srvStyle = getServiceTypeColors(
                              rec.tipo_servicio || "Servicio"
                            );
                            return (
                              <span
                                className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold ${srvStyle.idle}`}
                              >
                                <span
                                  className={`h-1.5 w-1.5 rounded-full ${srvStyle.dot}`}
                                />
                                {rec.tipo_servicio || "Servicio"}
                              </span>
                            );
                          })()}
                          <span className="max-w-[200px] truncate font-medium text-slate-700 dark:text-slate-200">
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
                      <td className="border-r border-slate-100 px-3 py-2.5 text-slate-600 dark:border-slate-800/70 dark:text-slate-300">
                        <p className="max-w-[150px] truncate">
                          {rec.centro_costo || "-"}
                        </p>
                      </td>
                      <td className="border-r border-slate-100 px-3 py-2.5 dark:border-slate-800/70">
                        {(() => {
                          const estStyle = getEstadoColors(rec.estado_glosa || "");
                          return (
                            <span
                              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-bold ${estStyle.idle}`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${estStyle.dot}`}
                              />
                              {rec.estado_glosa || "-"}
                            </span>
                          );
                        })()}
                      </td>
                      <td className="border-r border-slate-100 px-3 py-2.5 whitespace-nowrap text-slate-500 dark:border-slate-800/70 dark:text-slate-400">
                        {formatShortDate(rec.fecha_glosa)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-bold text-slate-900 dark:text-white">
                        {formatCop(rec.valor_glosado)}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        )}

        {activeTab === "servicios" && (
          <table className="w-full min-w-[820px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Codigo
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Servicio Glosado
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Tipo
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  CUM
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  IUM
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Glosas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Facturas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Total Glosado
                </th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {serviciosFiltered.map((row, idx) => (
                <tr
                  key={`${row.codigo_servicio}-${row.servicio_glosado}-${idx}`}
                  className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                >
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono text-slate-600 dark:border-slate-800/70 dark:text-slate-300">
                    {row.codigo_servicio || "-"}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-medium text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {row.servicio_glosado}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 dark:border-slate-800/70">
                    {(() => {
                      const srvStyle = getServiceTypeColors(row.tipo_servicio);
                      return (
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-bold ${srvStyle.idle}`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${srvStyle.dot}`} />
                          {row.tipo_servicio}
                        </span>
                      );
                    })()}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono text-slate-500 dark:border-slate-800/70 dark:text-slate-400">
                    {row.codigo_cum || "-"}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono text-slate-500 dark:border-slate-800/70 dark:text-slate-400">
                    {row.codigo_ium || "-"}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.cantidad_glosas)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.facturas_afectadas)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#188DCC]">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "centros" && (
          <table className="w-full min-w-[700px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Codigo
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Centro de Costos
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Glosas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Facturas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Total Glosado
                </th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {centrosFiltered.map((row) => {
                const ccKey = `${row.codigo_centro_costo}::${row.nombre_centro_costo}`;
                const isExpanded = Boolean(expandedCentros[ccKey]);
                const conceptos = row.conceptos || [];
                const entidades = row.entidades || [];

                return (
                  <React.Fragment key={ccKey}>
                    <tr
                      className={`transition-colors ${
                        isExpanded
                          ? "bg-[#EAF5FC]/70 dark:bg-slate-800/70"
                          : "hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                      }`}
                    >
                      <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono text-slate-700 dark:border-slate-800/70 dark:text-slate-200">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => toggleCentro(ccKey)}
                            aria-label={`Ver conceptos y entidades de ${row.nombre_centro_costo}`}
                            title={
                              isExpanded
                                ? "Ocultar conceptos y entidades"
                                : "Ver conceptos glosados y entidades"
                            }
                            className={`inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-lg border text-xs font-bold transition ${
                              isExpanded
                                ? "border-[#188DCC] bg-[#188DCC] text-white"
                                : "border-[#188DCC] bg-white text-[#188DCC] hover:bg-[#188DCC] hover:text-white dark:bg-slate-900"
                            }`}
                          >
                            {isExpanded ? (
                              <Minus className="h-3 w-3" />
                            ) : (
                              <Plus className="h-3 w-3" />
                            )}
                          </button>
                          <span>{row.codigo_centro_costo}</span>
                        </div>
                      </td>
                      <td className="border-r border-slate-100 px-3.5 py-2.5 font-semibold text-slate-900 dark:border-slate-800/70 dark:text-white">
                        <button
                          type="button"
                          onClick={() => toggleCentro(ccKey)}
                          className="text-left hover:text-[#188DCC]"
                        >
                          {row.nombre_centro_costo}
                        </button>
                      </td>
                      <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                        {formatInt(row.cantidad_glosas)}
                      </td>
                      <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                        {formatInt(row.facturas_afectadas)}
                      </td>
                      <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                        {formatCop(row.total_valor_glosado)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-semibold text-[#188DCC]">
                        {formatPct(row.participacion_pct)}
                      </td>
                    </tr>

                    {isExpanded && (
                      <tr className="bg-[#FAFAFA] dark:bg-slate-950/70">
                        <td
                          colSpan={6}
                          className="border-l-[3px] border-l-[#188DCC] p-4"
                        >
                          <div className="space-y-4">
                            {/* 1. Conceptos glosados */}
                            <div>
                              <div className="mb-2 flex items-center justify-between">
                                <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-[#188DCC]">
                                  <Layers className="h-3.5 w-3.5" />
                                  1. Conceptos glosados en {row.nombre_centro_costo} ({conceptos.length})
                                </span>
                                <span className="text-[11px] font-semibold text-slate-500">
                                  Total centro: {formatCop(row.total_valor_glosado)}
                                </span>
                              </div>

                              {conceptos.length === 0 ? (
                                <p className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-[11px] text-slate-400 dark:border-slate-800 dark:bg-slate-900">
                                  Sin desglose de conceptos registrado para este centro.
                                </p>
                              ) : (
                                <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                                  <table className="w-full border-collapse text-left text-[11px]">
                                    <thead className="bg-[#EAF5FC] text-[10px] font-bold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                                      <tr className="border-b border-slate-200 dark:border-slate-700">
                                        <th className="border-r border-slate-200 px-3 py-2 dark:border-slate-700">
                                          Cod.
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 dark:border-slate-700">
                                          Motivo
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 dark:border-slate-700">
                                          Concepto Glosado
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 text-right dark:border-slate-700">
                                          Glosas
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 text-right dark:border-slate-700">
                                          Facturas
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 text-right dark:border-slate-700">
                                          Valor Glosado
                                        </th>
                                        <th className="px-3 py-2 text-right">% Centro</th>
                                      </tr>
                                    </thead>
                                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                                      {conceptos.map((con) => {
                                        const conKey = `${ccKey}::${con.codigo_concepto}::${con.nombre_concepto}`;
                                        const conOpen = Boolean(expandedConceptos[conKey]);
                                        const motStyle = getMotivoColors(con.motivo_general_codigo);
                                        const conEnts = con.entidades || [];
                                        return (
                                          <React.Fragment key={conKey}>
                                            <tr className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/50">
                                              <td className="border-r border-slate-100 px-3 py-2 font-mono font-semibold text-slate-700 dark:border-slate-800 dark:text-slate-200">
                                                <div className="flex items-center gap-1.5">
                                                  {conEnts.length > 0 && (
                                                    <button
                                                      type="button"
                                                      onClick={() => toggleConcepto(conKey)}
                                                      title="Ver entidades de este concepto"
                                                      className={`inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-md border text-[10px] font-bold ${
                                                        conOpen
                                                          ? "border-[#188DCC] bg-[#188DCC] text-white"
                                                          : "border-slate-300 bg-white text-[#188DCC] hover:border-[#188DCC]"
                                                      }`}
                                                    >
                                                      {conOpen ? "-" : "+"}
                                                    </button>
                                                  )}
                                                  <span>{con.codigo_concepto}</span>
                                                </div>
                                              </td>
                                              <td className="border-r border-slate-100 px-3 py-2 dark:border-slate-800">
                                                <span
                                                  className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${motStyle.idle}`}
                                                >
                                                  <span className={`h-1.5 w-1.5 rounded-full ${motStyle.dot}`} />
                                                  {con.motivo_general_codigo}
                                                </span>
                                              </td>
                                              <td className="border-r border-slate-100 px-3 py-2 font-medium text-slate-900 dark:border-slate-800 dark:text-white">
                                                {con.nombre_concepto}
                                              </td>
                                              <td className="border-r border-slate-100 px-3 py-2 text-right dark:border-slate-800">
                                                {formatInt(con.cantidad_glosas)}
                                              </td>
                                              <td className="border-r border-slate-100 px-3 py-2 text-right dark:border-slate-800">
                                                {formatInt(con.facturas_afectadas)}
                                              </td>
                                              <td className="border-r border-slate-100 px-3 py-2 text-right font-bold text-slate-900 dark:border-slate-800 dark:text-white">
                                                {formatCop(con.total_valor_glosado)}
                                              </td>
                                              <td className="px-3 py-2 text-right font-bold text-[#188DCC]">
                                                {formatPct(con.participacion_pct)}
                                              </td>
                                            </tr>

                                            {conOpen && conEnts.length > 0 && (
                                              <tr className="bg-[#EAF5FC]/45 dark:bg-slate-950/60">
                                                <td colSpan={7} className="px-6 py-2">
                                                  <div className="flex flex-wrap gap-2">
                                                    {conEnts.map((ce) => (
                                                      <span
                                                        key={`${conKey}::${ce.nit}::${ce.entidad}`}
                                                        className="inline-flex items-center gap-1.5 border border-[#188DCC]/30 bg-white px-2.5 py-1 text-[10px] font-semibold text-slate-800 dark:bg-slate-900 dark:text-slate-200"
                                                      >
                                                        <span className="h-1.5 w-1.5 bg-[#188DCC]" />
                                                        <span>{ce.entidad}</span>
                                                        <span className="text-slate-400">
                                                          ({ce.nit || "S/N"})
                                                        </span>
                                                        <span className="font-bold text-[#188DCC]">
                                                          {formatCop(ce.total_valor_glosado)}
                                                        </span>
                                                      </span>
                                                    ))}
                                                  </div>
                                                </td>
                                              </tr>
                                            )}
                                          </React.Fragment>
                                        );
                                      })}
                                    </tbody>
                                  </table>
                                </div>
                              )}
                            </div>

                            {/* 2. Entidades mas abajo de los conceptos */}
                            <div>
                              <div className="mb-2 flex items-center justify-between">
                                <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                                  <Building2 className="h-3.5 w-3.5" />
                                  2. Entidades (EPS / NIT) en {row.nombre_centro_costo} ({entidades.length})
                                </span>
                              </div>

                              {entidades.length === 0 ? (
                                <p className="border border-slate-200 bg-white px-3 py-2 text-[11px] text-slate-400 dark:border-slate-800 dark:bg-slate-900">
                                  Sin entidades asociadas para este centro.
                                </p>
                              ) : (
                                <div className="overflow-x-auto border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                                  <table className="w-full border-collapse text-left text-[11px]">
                                    <thead className="bg-emerald-50 text-[10px] font-bold uppercase text-emerald-900 dark:bg-slate-800 dark:text-emerald-300">
                                      <tr className="border-b border-slate-200 dark:border-slate-700">
                                        <th className="border-r border-slate-200 px-3 py-2 dark:border-slate-700">
                                          NIT
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 dark:border-slate-700">
                                          Entidad / EPS
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 text-right dark:border-slate-700">
                                          Glosas
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 text-right dark:border-slate-700">
                                          Facturas
                                        </th>
                                        <th className="border-r border-slate-200 px-3 py-2 text-right dark:border-slate-700">
                                          Valor Glosado
                                        </th>
                                        <th className="px-3 py-2 text-right">% Centro</th>
                                      </tr>
                                    </thead>
                                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                                      {entidades.map((ent) => (
                                        <tr
                                          key={`${ccKey}::ent::${ent.nit}::${ent.entidad}`}
                                          className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/50"
                                        >
                                          <td className="border-r border-slate-100 px-3 py-2 font-mono text-slate-600 dark:border-slate-800 dark:text-slate-300">
                                            {ent.nit || "S/N"}
                                          </td>
                                          <td className="border-r border-slate-100 px-3 py-2 font-semibold text-slate-900 dark:border-slate-800 dark:text-white">
                                            {ent.entidad}
                                          </td>
                                          <td className="border-r border-slate-100 px-3 py-2 text-right dark:border-slate-800">
                                            {formatInt(ent.cantidad_glosas)}
                                          </td>
                                          <td className="border-r border-slate-100 px-3 py-2 text-right dark:border-slate-800">
                                            {formatInt(ent.facturas_afectadas)}
                                          </td>
                                          <td className="border-r border-slate-100 px-3 py-2 text-right font-bold text-slate-900 dark:border-slate-800 dark:text-white">
                                            {formatCop(ent.total_valor_glosado)}
                                          </td>
                                          <td className="px-3 py-2 text-right font-bold text-emerald-700 dark:text-emerald-400">
                                            {formatPct(ent.participacion_pct)}
                                          </td>
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                              )}
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        )}

        {activeTab === "diferencias" && (
          <div className="space-y-4 p-4">
            {/* Summary strip */}
            <div className="grid grid-cols-1 divide-y divide-slate-200 border border-slate-200 bg-[#FAFAFA] sm:grid-cols-2 sm:divide-x sm:divide-y-0 xl:grid-cols-4 dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-950">
              <div className="px-4 py-3">
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Meses Comparados
                </p>
                <p className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                  {report.diferencias_mensuales_resumen.total_meses}
                </p>
              </div>
              <div className="px-4 py-3">
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Mes Mayor Glosa
                </p>
                <p className="mt-1 text-sm font-bold text-rose-700 dark:text-rose-400">
                  {report.diferencias_mensuales_resumen.mes_mayor_glosa || "-"}
                </p>
                <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {formatCop(report.diferencias_mensuales_resumen.mes_mayor_valor)}
                </p>
              </div>
              <div className="px-4 py-3">
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Mes Menor Glosa
                </p>
                <p className="mt-1 text-sm font-bold text-emerald-700 dark:text-emerald-400">
                  {report.diferencias_mensuales_resumen.mes_menor_glosa || "-"}
                </p>
                <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {formatCop(report.diferencias_mensuales_resumen.mes_menor_valor)}
                </p>
              </div>
              <div className="px-4 py-3">
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Variacion 1er vs Ultimo Mes
                </p>
                <p
                  className={`mt-1 text-sm font-bold ${
                    report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0
                      ? "text-rose-700 dark:text-rose-400"
                      : report.diferencias_mensuales_resumen.dif_primero_ultimo_valor < 0
                      ? "text-emerald-700 dark:text-emerald-400"
                      : "text-slate-700 dark:text-slate-300"
                  }`}
                >
                  {report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0 ? "+" : ""}
                  {formatCop(report.diferencias_mensuales_resumen.dif_primero_ultimo_valor)} (
                  {report.diferencias_mensuales_resumen.var_primero_ultimo_pct > 0 ? "+" : ""}
                  {formatPct(report.diferencias_mensuales_resumen.var_primero_ultimo_pct)})
                </p>
              </div>
            </div>

            {/* Prompt to switch to Trimestral/Semestral when only 1 month is loaded */}
            {!report.diferencias_mensuales_resumen.es_multimes && (
              <div className="flex flex-wrap items-center justify-between gap-3 border border-[#188DCC] bg-[#EAF5FC] px-4 py-3 text-xs dark:bg-slate-800">
                <div className="flex items-center gap-2 text-slate-800 dark:text-slate-100">
                  <CalendarRange className="h-4 w-4 text-[#188DCC]" />
                  <span>
                    El corte actual solo abarca{" "}
                    <strong>{report.diferencias_mensuales_resumen.total_meses}</strong> mes.
                    Cambia a <strong>Trimestral</strong> o <strong>Semestral</strong> para
                    comparar diferencias entre varios meses:
                  </span>
                </div>
                {onQuickPeriodicity && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onQuickPeriodicity("TRIMESTRAL")}
                      className="border border-[#188DCC] bg-white px-3 py-1.5 text-xs font-bold text-[#188DCC] hover:bg-[#188DCC] hover:text-white"
                    >
                      Consultar Trimestral (90d)
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickPeriodicity("SEMESTRAL")}
                      className="bg-[#188DCC] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#1375AC]"
                    >
                      Consultar Semestral (180d)
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Month-over-Month Comparison Table */}
            <div className="overflow-x-auto border border-slate-200 dark:border-slate-800">
              <table className="w-full min-w-[920px] border-collapse text-left text-xs">
                <thead className="bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                      Mes
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Glosas
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Dif. Glosas
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Facturas
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Dif. Facturas
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Total Glosado
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Dif. Valor ($)
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                      Var. %
                    </th>
                    <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                      Top Motivo
                    </th>
                    <th className="px-3.5 py-2.5">Top Entidad</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                  {report.diferencias_mensuales.length === 0 ? (
                    <tr>
                      <td colSpan={10} className="px-4 py-10 text-center text-slate-400">
                        Sin registros en el periodo para calcular diferencias mensuales.
                      </td>
                    </tr>
                  ) : (
                    report.diferencias_mensuales.map((row) => {
                      const motStyle = getMotivoColors(row.top_motivo_codigo);
                      const isFirst = row.dif_valor_glosado === null;
                      const valUp = (row.dif_valor_glosado || 0) > 0;
                      const valDown = (row.dif_valor_glosado || 0) < 0;
                      return (
                        <tr
                          key={row.mes}
                          className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                        >
                          <td className="border-r border-slate-100 px-3.5 py-2.5 font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                            {row.mes_label}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-semibold dark:border-slate-800/70">
                            {formatInt(row.cantidad_glosas)}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                            {row.dif_glosas === null ? (
                              <span className="bg-[#EAF5FC] px-1.5 py-0.5 text-[10px] font-bold text-[#188DCC]">
                                Base
                              </span>
                            ) : (
                              <span
                                className={`font-bold ${
                                  row.dif_glosas > 0
                                    ? "text-rose-700 dark:text-rose-400"
                                    : row.dif_glosas < 0
                                    ? "text-emerald-700 dark:text-emerald-400"
                                    : "text-slate-500"
                                }`}
                              >
                                {row.dif_glosas > 0 ? `+${row.dif_glosas}` : row.dif_glosas}
                              </span>
                            )}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                            {formatInt(row.facturas_afectadas)}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                            {row.dif_facturas === null ? (
                              <span className="text-slate-400">-</span>
                            ) : (
                              <span
                                className={`font-semibold ${
                                  row.dif_facturas > 0
                                    ? "text-rose-700 dark:text-rose-400"
                                    : row.dif_facturas < 0
                                    ? "text-emerald-700 dark:text-emerald-400"
                                    : "text-slate-500"
                                }`}
                              >
                                {row.dif_facturas > 0 ? `+${row.dif_facturas}` : row.dif_facturas}
                              </span>
                            )}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                            {formatCop(row.total_valor_glosado)}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                            {isFirst ? (
                              <span className="bg-[#EAF5FC] px-2 py-0.5 text-[10px] font-bold text-[#188DCC]">
                                Mes inicial
                              </span>
                            ) : (
                              <span
                                className={`inline-block border px-2 py-0.5 text-[11px] font-bold ${
                                  valUp
                                    ? "border-rose-500 bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                                    : valDown
                                    ? "border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                                    : "border-slate-300 bg-slate-100 text-slate-700"
                                }`}
                              >
                                {valUp ? "▲ +" : valDown ? "▼ " : ""}
                                {formatCop(row.dif_valor_glosado)}
                              </span>
                            )}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold dark:border-slate-800/70">
                            {row.variacion_valor_pct === null ? (
                              <span className="text-slate-400">-</span>
                            ) : (
                              <span
                                className={
                                  valUp
                                    ? "text-rose-700 dark:text-rose-400"
                                    : valDown
                                    ? "text-emerald-700 dark:text-emerald-400"
                                    : "text-slate-500"
                                }
                              >
                                {row.variacion_valor_pct > 0 ? "+" : ""}
                                {formatPct(row.variacion_valor_pct)}
                              </span>
                            )}
                          </td>
                          <td className="border-r border-slate-100 px-3.5 py-2.5 dark:border-slate-800/70">
                            <span
                              className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${motStyle.idle}`}
                            >
                              <span className={`h-1.5 w-1.5 rounded-full ${motStyle.dot}`} />
                              {row.top_motivo_codigo}
                            </span>
                          </td>
                          <td className="max-w-[190px] truncate px-3.5 py-2.5 font-medium text-slate-700 dark:text-slate-200">
                            {row.top_entidad}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
                {report.diferencias_mensuales.length > 0 && (
                  <tfoot className="border-t-2 border-slate-300 bg-[#EAF5FC]/70 font-bold text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white">
                    <tr>
                      <td className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-700">
                        TOTAL PERIODO
                      </td>
                      <td className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-700">
                        {formatInt(report.kpis.total_glosas)}
                      </td>
                      <td className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-700" />
                      <td className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-700">
                        {formatInt(report.kpis.total_facturas)}
                      </td>
                      <td className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-700" />
                      <td className="border-r border-slate-200 px-3.5 py-2.5 text-right text-[#188DCC] dark:border-slate-700">
                        {formatCop(report.kpis.valor_total_glosado)}
                      </td>
                      <td colSpan={4} className="px-3.5 py-2.5 text-xs text-slate-600 dark:text-slate-300">
                        {report.meta.fecha_desde} al {report.meta.fecha_hasta}
                      </td>
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
          </div>
        )}

        {activeTab === "motivos" && (
          <table className="w-full min-w-[600px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Codigo
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Motivo General
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Glosas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Facturas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Total Glosado
                </th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {motivosFiltered.map((row) => (
                <tr
                  key={row.codigo_motivo}
                  className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                >
                  <td className="border-r border-slate-100 px-3.5 py-2.5 dark:border-slate-800/70">
                    {(() => {
                      const motStyle = getMotivoColors(row.codigo_motivo);
                      return (
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-bold ${motStyle.idle}`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${motStyle.dot}`} />
                          {row.codigo_motivo}
                        </span>
                      );
                    })()}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-semibold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {row.motivo_general}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.cantidad_glosas)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.facturas_afectadas)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#188DCC]">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "conceptos" && (
          <table className="w-full min-w-[660px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Codigo
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Concepto
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Clase
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Glosas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Total Glosado
                </th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {conceptosFiltered.map((row) => (
                <tr
                  key={`${row.codigo_concepto}-${row.nombre_concepto}`}
                  className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                >
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono text-slate-600 dark:border-slate-800/70 dark:text-slate-300">
                    {row.codigo_concepto}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-semibold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {row.nombre_concepto}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-slate-500 dark:border-slate-800/70 dark:text-slate-400">
                    {row.clase_objecion}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.cantidad_glosas)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#188DCC]">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "facturadores" && (
          <table className="w-full min-w-[600px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Usuario
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Nombre Facturador
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Items
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Facturas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Total Glosado
                </th>
                <th className="px-3.5 py-2.5 text-right">%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {facturadoresFiltered.map((row) => (
                <tr
                  key={row.usuario_facturador}
                  className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                >
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {row.usuario_facturador}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 font-medium text-slate-700 dark:border-slate-800/70 dark:text-slate-200">
                    {row.nombre_facturador}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.cantidad_items_glosados)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                    {formatInt(row.facturas_glosadas)}
                  </td>
                  <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                    {formatCop(row.total_valor_glosado)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold text-[#188DCC]">
                    {formatPct(row.participacion_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Floating Bottom Selection Bar (Sharp 0px) */}
      <AnimatePresence>
        {activeTab === "detalle" && selectedRecords.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            transition={{ duration: 0.18 }}
            className="pointer-events-auto absolute bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-3 rounded-2xl border border-[#188DCC] bg-white px-4 py-2 text-xs shadow-lg dark:bg-slate-900"
          >
            <span className="font-bold text-slate-900 dark:text-white">
              {selectedRecords.length} seleccionadas
            </span>
            <span className="h-4 w-px bg-slate-200 dark:bg-slate-700" />
            <span className="font-bold text-[#188DCC]">
              {formatCop(selectedSum)}
            </span>
            <button
              type="button"
              onClick={() => void handleCopyFacturas()}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-[#EAF5FC] px-2.5 py-1 font-semibold text-[#188DCC] hover:bg-[#188DCC] hover:text-white dark:border-slate-700 dark:bg-slate-800"
            >
              <Copy className="h-3 w-3" />
              {copiedNotice ? "Copiado" : "Copiar facturas"}
            </button>
            <button
              type="button"
              onClick={() => setSelectedKeys([])}
              aria-label="Limpiar seleccion"
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
