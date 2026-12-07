"use client";

import React, { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { CalendarRange, Check, Copy, X } from "lucide-react";
import type { GlosasReportResponse, RegistroGlosa } from "@/lib/types";
import {
  formatCop,
  formatCopCompact,
  formatInt,
  formatPct,
  formatShortDate,
} from "@/lib/format";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { SeverityChip } from "@/components/ui/SeverityChip";
import { DataBarCell } from "@/components/ui/DataBarCell";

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
    <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]">
      <div className="flex-1 overflow-auto">
        {activeTab === "detalle" && (
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="w-10 px-3 py-2.5 text-center">
                  <button
                    type="button"
                    onClick={toggleAllVisible}
                    aria-label="Seleccionar todos"
                    className={`focus-ring-clinical inline-flex h-4 w-4 items-center justify-center rounded border transition ${
                      allVisibleSelected
                        ? "border-[#188DCC] bg-[#188DCC] text-white"
                        : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
                    }`}
                  >
                    {allVisibleSelected && <Check className="h-3 w-3" />}
                  </button>
                </th>
                <th className="px-3.5 py-2.5">N. Glosa / Ref</th>
                <th className="px-3.5 py-2.5">Factura</th>
                <th className="px-3.5 py-2.5">Entidad / NIT</th>
                <th className="px-3.5 py-2.5">Servicio / Cod</th>
                <th className="px-3.5 py-2.5">Centro Costo</th>
                <th className="px-3.5 py-2.5">Estado</th>
                <th className="px-3.5 py-2.5">F. Glosa</th>
                <th className="px-3.5 py-2.5 text-right">Valor Glosado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-14 text-center text-[var(--text-muted)]">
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
                          ? "bg-[var(--accent-soft)]/70"
                          : "hover:bg-[var(--bg-surface-1)]/60"
                      }`}
                    >
                      <td className="px-3 py-2.5 text-center">
                        <button
                          type="button"
                          onClick={() => toggleRow(key)}
                          aria-label={`Seleccionar glosa ${rec.id_glosa}`}
                          className={`focus-ring-clinical inline-flex h-4 w-4 items-center justify-center rounded border transition ${
                            isSelected
                              ? "border-[#188DCC] bg-[#188DCC] text-white"
                              : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
                          }`}
                        >
                          {isSelected && <Check className="h-3 w-3" />}
                        </button>
                      </td>
                      <td className="px-3.5 py-2.5">
                        <span className="font-mono font-semibold text-[var(--text-primary)]">
                          {rec.id_glosa || "-"}
                        </span>
                        {rec.referencia_glosa_eps && (
                          <p className="font-mono text-[10px] text-[var(--text-muted)]">
                            {rec.referencia_glosa_eps}
                          </p>
                        )}
                      </td>
                      <td className="px-3.5 py-2.5">
                        <span className="font-mono font-semibold text-[#188DCC]">
                          {rec.numero_factura || "-"}
                        </span>
                        <p className="font-mono text-[10px] text-[var(--text-muted)]">
                          {rec.dias_factura_glosa !== ""
                            ? `${rec.dias_factura_glosa}d dif.`
                            : "-"}
                        </p>
                      </td>
                      <td className="px-3.5 py-2.5">
                        <p
                          title={rec.entidad_eps}
                          className="max-w-[180px] truncate font-medium text-[var(--text-primary)]"
                        >
                          {rec.entidad_eps}
                        </p>
                        <p className="font-mono text-[10px] text-[var(--text-muted)]">
                          {rec.nit_entidad || "S/N"} · {rec.codigo_glosa}
                        </p>
                      </td>
                      <td className="px-3.5 py-2.5">
                        <div className="flex items-center gap-1.5">
                          <SeverityChip
                            variant="tipo"
                            value={rec.tipo_servicio || "Servicio"}
                          />
                          <span
                            title={rec.servicio_glosado || "-"}
                            className="max-w-[200px] truncate font-medium text-[var(--text-secondary)]"
                          >
                            {rec.servicio_glosado || "-"}
                          </span>
                        </div>
                        <p className="mt-0.5 font-mono text-[10px] text-[var(--text-muted)]">
                          Cod: {rec.codigo_servicio || "-"}
                          {rec.tipo_servicio === "Medicamento" && rec.codigo_cum
                            ? ` · CUM ${rec.codigo_cum}`
                            : ""}
                          {rec.tipo_servicio === "Medicamento" && rec.codigo_ium
                            ? ` · IUM ${rec.codigo_ium}`
                            : ""}
                        </p>
                      </td>
                      <td className="px-3.5 py-2.5 text-[var(--text-secondary)]">
                        <p title={rec.centro_costo || "-"} className="max-w-[140px] truncate">
                          {rec.centro_costo || "-"}
                        </p>
                      </td>
                      <td className="px-3.5 py-2.5">
                        <SeverityChip
                          variant="estado"
                          value={rec.estado_glosa || "-"}
                        />
                      </td>
                      <td className="whitespace-nowrap px-3.5 py-2.5 font-mono tabular-nums text-[var(--text-muted)]">
                        {formatShortDate(rec.fecha_glosa)}
                      </td>
                      <td
                        title={formatCop(rec.valor_glosado)}
                        className="px-3.5 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                      >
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
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="px-4 py-2.5">Codigo</th>
                <th className="px-4 py-2.5">Servicio Glosado</th>
                <th className="px-4 py-2.5">Tipo</th>
                <th className="px-4 py-2.5">CUM / IUM</th>
                <th className="px-4 py-2.5 text-right">Glosas</th>
                <th className="px-4 py-2.5 text-right">Facturas</th>
                <th className="px-4 py-2.5 text-right">Total Glosado</th>
                <th className="px-4 py-2.5">Participacion</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {serviciosFiltered.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-[var(--text-muted)]">
                    Sin servicios que coincidan con el filtro actual.
                  </td>
                </tr>
              ) : (
                serviciosFiltered.map((row, idx) => (
                  <tr
                    key={`${row.codigo_servicio}-${row.servicio_glosado}-${idx}`}
                    className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                  >
                    <td className="px-4 py-2.5 font-mono text-[var(--text-muted)]">
                      {row.codigo_servicio || "-"}
                    </td>
                    <td
                      title={row.servicio_glosado}
                      className="max-w-[260px] truncate px-4 py-2.5 font-medium text-[var(--text-primary)]"
                    >
                      {row.servicio_glosado}
                    </td>
                    <td className="px-4 py-2.5">
                      <SeverityChip variant="tipo" value={row.tipo_servicio} />
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-[var(--text-muted)]">
                      {row.codigo_cum || row.codigo_ium
                        ? [row.codigo_cum, row.codigo_ium].filter(Boolean).join(" / ")
                        : "-"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(row.cantidad_glosas)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(row.facturas_afectadas)}
                    </td>
                    <td
                      title={formatCop(row.total_valor_glosado)}
                      className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                    >
                      {formatCopCompact(row.total_valor_glosado)}
                    </td>
                    <td className="px-4 py-2.5">
                      <DataBarCell percentage={row.participacion_pct} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}

        {activeTab === "diferencias" && (
          <div className="space-y-4 p-4">
            {/* Minimalist Summary KPI Strip */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] p-3.5">
                <p className="text-xs font-medium text-[var(--text-muted)]">
                  Meses Comparados
                </p>
                <p className="mt-1.5 font-mono text-2xl font-semibold text-[var(--text-primary)]">
                  {report.diferencias_mensuales_resumen.total_meses}
                </p>
              </div>
              <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] p-3.5">
                <p className="text-xs font-medium text-[var(--text-muted)]">
                  Mes Mayor Glosa
                </p>
                <p className="mt-1.5 text-sm font-semibold text-rose-600 dark:text-rose-400">
                  {report.diferencias_mensuales_resumen.mes_mayor_glosa || "-"}
                </p>
                <p className="font-mono text-xs font-medium text-[var(--text-secondary)]">
                  {formatCopCompact(report.diferencias_mensuales_resumen.mes_mayor_valor)}
                </p>
              </div>
              <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] p-3.5">
                <p className="text-xs font-medium text-[var(--text-muted)]">
                  Mes Menor Glosa
                </p>
                <p className="mt-1.5 text-sm font-semibold text-emerald-600 dark:text-emerald-400">
                  {report.diferencias_mensuales_resumen.mes_menor_glosa || "-"}
                </p>
                <p className="font-mono text-xs font-medium text-[var(--text-secondary)]">
                  {formatCopCompact(report.diferencias_mensuales_resumen.mes_menor_valor)}
                </p>
              </div>
              <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] p-3.5">
                <p className="text-xs font-medium text-[var(--text-muted)]">
                  Variacion 1er vs Ultimo Mes
                </p>
                <p
                  className={`mt-1.5 font-mono text-sm font-semibold ${
                    report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0
                      ? "text-rose-600 dark:text-rose-400"
                      : report.diferencias_mensuales_resumen.dif_primero_ultimo_valor < 0
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-[var(--text-primary)]"
                  }`}
                >
                  {report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0 ? "+" : ""}
                  {formatCopCompact(report.diferencias_mensuales_resumen.dif_primero_ultimo_valor)}{" "}
                  ({report.diferencias_mensuales_resumen.var_primero_ultimo_pct > 0 ? "+" : ""}
                  {formatPct(report.diferencias_mensuales_resumen.var_primero_ultimo_pct)})
                </p>
              </div>
            </div>

            {/* Prompt to switch to Trimestral/Semestral when only 1 month is loaded */}
            {!report.diferencias_mensuales_resumen.es_multimes && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)]/60 px-4 py-3 text-xs">
                <div className="flex items-center gap-2 text-[var(--text-primary)]">
                  <CalendarRange className="h-4 w-4 text-[#188DCC]" />
                  <span>
                    El corte actual abarca{" "}
                    <strong>{report.diferencias_mensuales_resumen.total_meses}</strong> mes.
                    Cambia a <strong>Trimestral</strong> o <strong>Semestral</strong> para
                    comparar diferencias entre meses:
                  </span>
                </div>
                {onQuickPeriodicity && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onQuickPeriodicity("TRIMESTRAL")}
                      className="focus-ring-clinical rounded-lg border border-[var(--border-default)] bg-[var(--bg-canvas)] px-3 py-1.5 text-xs font-medium text-[#188DCC] hover:border-[#188DCC]"
                    >
                      Trimestral (90d)
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickPeriodicity("SEMESTRAL")}
                      className="focus-ring-clinical rounded-lg bg-[#188DCC] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1375AC]"
                    >
                      Semestral (180d)
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Month-over-Month Comparison Table */}
            <div className="overflow-x-auto rounded-xl border border-[var(--border-default)]">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
                  <tr className="border-b border-[var(--border-subtle)]">
                    <th className="px-4 py-2.5">Mes</th>
                    <th className="px-4 py-2.5 text-right">Glosas</th>
                    <th className="px-4 py-2.5 text-right">Dif. Glosas</th>
                    <th className="px-4 py-2.5 text-right">Facturas</th>
                    <th className="px-4 py-2.5 text-right">Total Glosado</th>
                    <th className="px-4 py-2.5 text-right">Dif. Valor ($)</th>
                    <th className="px-4 py-2.5 text-right">Var. %</th>
                    <th className="px-4 py-2.5">Top Motivo</th>
                    <th className="px-4 py-2.5">Top Entidad</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {report.diferencias_mensuales.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="px-4 py-10 text-center text-[var(--text-muted)]">
                        Sin registros en el periodo para calcular diferencias mensuales.
                      </td>
                    </tr>
                  ) : (
                    report.diferencias_mensuales.map((row) => {
                      const isFirst = row.dif_valor_glosado === null;
                      const valUp = (row.dif_valor_glosado || 0) > 0;
                      const valDown = (row.dif_valor_glosado || 0) < 0;
                      return (
                        <tr
                          key={row.mes}
                          className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                        >
                          <td className="px-4 py-2.5 font-semibold text-[var(--text-primary)]">
                            {row.mes_label}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {formatInt(row.cantidad_glosas)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {row.dif_glosas === null ? (
                              <span className="rounded-full bg-[var(--accent-soft)] px-2 py-0.5 text-[10px] font-medium text-[#188DCC]">
                                Base
                              </span>
                            ) : (
                              <span
                                className={
                                  row.dif_glosas > 0
                                    ? "font-medium text-rose-600 dark:text-rose-400"
                                    : row.dif_glosas < 0
                                    ? "font-medium text-emerald-600 dark:text-emerald-400"
                                    : "text-[var(--text-muted)]"
                                }
                              >
                                {row.dif_glosas > 0 ? `+${row.dif_glosas}` : row.dif_glosas}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {formatInt(row.facturas_afectadas)}
                          </td>
                          <td
                            title={formatCop(row.total_valor_glosado)}
                            className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                          >
                            {formatCopCompact(row.total_valor_glosado)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {isFirst ? (
                              <span className="text-[11px] text-[var(--text-muted)]">
                                Inicial
                              </span>
                            ) : (
                              <span
                                title={formatCop(row.dif_valor_glosado || 0)}
                                className={`inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                                  valUp
                                    ? "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-500/40 dark:bg-rose-950/60 dark:text-rose-300"
                                    : valDown
                                    ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/40 dark:bg-emerald-950/60 dark:text-emerald-300"
                                    : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)]"
                                }`}
                              >
                                {valUp ? "+" : ""}
                                {formatCopCompact(row.dif_valor_glosado || 0)}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-medium tabular-nums">
                            {row.variacion_valor_pct === null ? (
                              <span className="text-[var(--text-muted)]">-</span>
                            ) : (
                              <span
                                className={
                                  valUp
                                    ? "text-rose-600 dark:text-rose-400"
                                    : valDown
                                    ? "text-emerald-600 dark:text-emerald-400"
                                    : "text-[var(--text-muted)]"
                                }
                              >
                                {row.variacion_valor_pct > 0 ? "+" : ""}
                                {formatPct(row.variacion_valor_pct)}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5">
                            <SeverityChip variant="motivo" value={row.top_motivo_codigo} />
                          </td>
                          <td
                            title={row.top_entidad}
                            className="max-w-[180px] truncate px-4 py-2.5 font-medium text-[var(--text-secondary)]"
                          >
                            {row.top_entidad}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
                {report.diferencias_mensuales.length > 0 && (
                  <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 font-semibold text-[var(--text-primary)]">
                    <tr>
                      <td className="px-4 py-2.5">Total Periodo</td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(report.kpis.total_glosas)}
                      </td>
                      <td className="px-4 py-2.5" />
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(report.kpis.total_facturas)}
                      </td>
                      <td
                        title={formatCop(report.kpis.valor_total_glosado)}
                        className="px-4 py-2.5 text-right font-mono tabular-nums text-[#188DCC]"
                      >
                        {formatCopCompact(report.kpis.valor_total_glosado)}
                      </td>
                      <td colSpan={4} className="px-4 py-2.5 font-mono text-xs text-[var(--text-muted)]">
                        {report.meta.fecha_desde} .. {report.meta.fecha_hasta}
                      </td>
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
          </div>
        )}

        {activeTab === "motivos" && (
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="px-4 py-2.5">Codigo</th>
                <th className="px-4 py-2.5">Motivo General</th>
                <th className="px-4 py-2.5 text-right">Glosas</th>
                <th className="px-4 py-2.5 text-right">Facturas</th>
                <th className="px-4 py-2.5 text-right">Total Glosado</th>
                <th className="px-4 py-2.5">Participacion</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {motivosFiltered.map((row) => (
                <tr
                  key={row.codigo_motivo}
                  className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                >
                  <td className="px-4 py-2.5">
                    <SeverityChip variant="motivo" value={row.codigo_motivo} />
                  </td>
                  <td className="px-4 py-2.5 font-medium text-[var(--text-primary)]">
                    {row.motivo_general}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(row.cantidad_glosas)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(row.facturas_afectadas)}
                  </td>
                  <td
                    title={formatCop(row.total_valor_glosado)}
                    className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                  >
                    {formatCopCompact(row.total_valor_glosado)}
                  </td>
                  <td className="px-4 py-2.5">
                    <DataBarCell percentage={row.participacion_pct} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "conceptos" && (
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="px-4 py-2.5">Codigo</th>
                <th className="px-4 py-2.5">Concepto</th>
                <th className="px-4 py-2.5">Clase</th>
                <th className="px-4 py-2.5 text-right">Glosas</th>
                <th className="px-4 py-2.5 text-right">Total Glosado</th>
                <th className="px-4 py-2.5">Participacion</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {conceptosFiltered.map((row) => (
                <tr
                  key={`${row.codigo_concepto}-${row.nombre_concepto}`}
                  className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                >
                  <td className="px-4 py-2.5 font-mono text-[var(--text-muted)]">
                    {row.codigo_concepto}
                  </td>
                  <td
                    title={row.nombre_concepto}
                    className="max-w-[360px] truncate px-4 py-2.5 font-medium text-[var(--text-primary)]"
                  >
                    {row.nombre_concepto}
                  </td>
                  <td className="px-4 py-2.5 text-[var(--text-secondary)]">
                    {row.clase_objecion}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(row.cantidad_glosas)}
                  </td>
                  <td
                    title={formatCop(row.total_valor_glosado)}
                    className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                  >
                    {formatCopCompact(row.total_valor_glosado)}
                  </td>
                  <td className="px-4 py-2.5">
                    <DataBarCell percentage={row.participacion_pct} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {activeTab === "facturadores" && (
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="px-4 py-2.5">Usuario</th>
                <th className="px-4 py-2.5">Nombre Facturador</th>
                <th className="px-4 py-2.5 text-right">Items</th>
                <th className="px-4 py-2.5 text-right">Facturas</th>
                <th className="px-4 py-2.5 text-right">Total Glosado</th>
                <th className="px-4 py-2.5">Participacion</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {facturadoresFiltered.map((row) => (
                <tr
                  key={row.usuario_facturador}
                  className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                >
                  <td className="px-4 py-2.5 font-mono font-semibold text-[var(--text-primary)]">
                    {row.usuario_facturador}
                  </td>
                  <td className="px-4 py-2.5 font-medium text-[var(--text-secondary)]">
                    {row.nombre_facturador}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(row.cantidad_items_glosados)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(row.facturas_glosadas)}
                  </td>
                  <td
                    title={formatCop(row.total_valor_glosado)}
                    className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                  >
                    {formatCopCompact(row.total_valor_glosado)}
                  </td>
                  <td className="px-4 py-2.5">
                    <DataBarCell percentage={row.participacion_pct} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Floating Bottom Selection Bar */}
      <AnimatePresence>
        {activeTab === "detalle" && selectedRecords.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.16 }}
            style={{ boxShadow: "var(--shadow-popover)" }}
            className="pointer-events-auto absolute bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-3 rounded-xl border border-[#188DCC] bg-[var(--bg-surface-elevated)] px-4 py-2 text-xs"
          >
            <span className="font-semibold text-[var(--text-primary)]">
              {selectedRecords.length} seleccionadas
            </span>
            <span className="h-4 w-px bg-[var(--border-default)]" />
            <span className="font-mono font-semibold text-[#188DCC]">
              {formatCop(selectedSum)}
            </span>
            <button
              type="button"
              onClick={() => void handleCopyFacturas()}
              className="focus-ring-clinical inline-flex items-center gap-1 rounded-lg border border-[var(--border-default)] bg-[var(--accent-soft)] px-2.5 py-1 font-medium text-[#188DCC] hover:bg-[#188DCC] hover:text-white"
            >
              <Copy className="h-3 w-3" />
              {copiedNotice ? "Copiado" : "Copiar facturas"}
            </button>
            <button
              type="button"
              onClick={() => setSelectedKeys([])}
              aria-label="Limpiar seleccion"
              className="focus-ring-clinical rounded-lg p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
