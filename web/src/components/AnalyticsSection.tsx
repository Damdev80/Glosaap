"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Clock, Layers, RefreshCw } from "lucide-react";
import type { AnalyticsOverviewResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct, formatShortDate } from "@/lib/format";
import { CountUp } from "@/components/reactbits/CountUp";

interface AnalyticsSectionProps {
  mode: "trazabilidad" | "telemetria";
  data: AnalyticsOverviewResponse | null;
  loading: boolean;
  days: string;
  onDaysChange: (days: string) => void;
  onRefresh: () => void;
}

export function AnalyticsSection({
  mode,
  data,
  loading,
  days,
  onDaysChange,
  onRefresh,
}: AnalyticsSectionProps) {
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-[var(--text-muted)]">
          {mode === "trazabilidad"
            ? "Historial de lotes procesados e ingesta por EPS desde Mercurio"
            : "Metricas de rendimiento por modulo y fase operativa"}
        </p>

        <div className="flex items-center gap-2">
          <select
            aria-label="Periodo Mercurio"
            value={days}
            onChange={(e) => onDaysChange(e.target.value)}
            className="focus-ring-clinical h-8 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-3 text-xs font-medium text-[var(--text-primary)]"
          >
            <option value="7">Ultimos 7 dias</option>
            <option value="15">Ultimos 15 dias</option>
            <option value="30">Ultimos 30 dias</option>
            <option value="90">Ultimos 90 dias</option>
            <option value="ALL">Todo el historico</option>
          </select>

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="focus-ring-clinical inline-flex h-8 items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-3 text-xs font-medium text-[var(--text-primary)] hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin text-[#188DCC]" : "text-[var(--text-muted)]"}`} />
            Actualizar
          </button>
        </div>
      </div>

      {data && !data.connected && (
        <div className="flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
          <span>
            <strong>API Mercurio no disponible:</strong> {data.status_message}.
          </span>
        </div>
      )}

      {/* Minimalist KPI Strip */}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4">
          <p className="text-xs font-medium text-[var(--text-muted)]">Lotes Procesados</p>
          <p className="mt-2 font-mono text-[24px] font-semibold leading-none text-[var(--text-primary)]">
            <CountUp to={data?.kpis.total_lotes || 0} formatter={formatInt} />
          </p>
        </div>
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4">
          <p className="text-xs font-medium text-[var(--text-muted)]">Facturas en Lotes</p>
          <p className="mt-2 font-mono text-[24px] font-semibold leading-none text-[var(--text-primary)]">
            <CountUp to={data?.kpis.total_facturas || 0} formatter={formatInt} />
          </p>
        </div>
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4">
          <p className="text-xs font-medium text-[var(--text-muted)]">Valor Objetado</p>
          <p className="mt-2 font-mono text-[24px] font-semibold leading-none text-[#188DCC]">
            <CountUp to={data?.kpis.valor_total_objetado || 0} formatter={formatCopCompact} />
          </p>
        </div>
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-4">
          <p className="text-xs font-medium text-[var(--text-muted)]">Tasa Homologacion</p>
          <p className="mt-2 font-mono text-[24px] font-semibold leading-none text-[var(--text-primary)]">
            <CountUp
              to={data?.kpis.tasa_homologacion_promedio || 0}
              formatter={formatPct}
            />
          </p>
        </div>
      </div>

      {/* Clean Minimalist Table */}
      <div className="min-h-0 flex-1 overflow-auto rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]">
        {mode === "trazabilidad" ? (
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="px-4 py-2.5">ID Lote</th>
                <th className="px-4 py-2.5">Fecha Ingesta</th>
                <th className="px-4 py-2.5">EPS</th>
                <th className="px-4 py-2.5">Origen</th>
                <th className="px-4 py-2.5 text-right">Facturas</th>
                <th className="px-4 py-2.5 text-right">Total Objetado</th>
                <th className="px-4 py-2.5 text-right">Homologado</th>
                <th className="px-4 py-2.5">Archivo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {!data || data.lotes.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-[var(--text-muted)]">
                    No hay lotes registrados en el rango seleccionado.
                  </td>
                </tr>
              ) : (
                data.lotes.map((lote) => (
                  <tr
                    key={lote.id_lote}
                    className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                  >
                    <td className="px-4 py-2.5 font-mono font-semibold text-[var(--text-primary)]">
                      #{lote.id_lote}
                    </td>
                    <td className="px-4 py-2.5 font-mono tabular-nums text-[var(--text-muted)]">
                      {formatShortDate(lote.fecha_ingesta)}
                    </td>
                    <td className="px-4 py-2.5 font-semibold text-[#188DCC]">
                      {lote.codigo_eps || "-"}
                    </td>
                    <td className="px-4 py-2.5 text-[var(--text-secondary)]">
                      {lote.origen || "-"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(lote.total_facturas)}
                    </td>
                    <td
                      title={formatCop(lote.valor_total_objetado)}
                      className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                    >
                      {formatCopCompact(lote.valor_total_objetado)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[#188DCC]">
                      {formatPct(lote.tasa_homologacion_pct)}
                    </td>
                    <td
                      title={lote.nombre_archivo_objeciones || "N/A"}
                      className="max-w-[220px] truncate px-4 py-2.5 text-[var(--text-muted)]"
                    >
                      {lote.nombre_archivo_objeciones || "N/A"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        ) : (
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                <th className="px-4 py-2.5">Modulo</th>
                <th className="px-4 py-2.5">Fase Operacion</th>
                <th className="px-4 py-2.5 text-right">Ejecuciones</th>
                <th className="px-4 py-2.5 text-right">Items</th>
                <th className="px-4 py-2.5 text-right">Duracion Promedio</th>
                <th className="px-4 py-2.5 text-right">Tasa Exito</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {!data || data.metricas.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-[var(--text-muted)]">
                    No hay metricas de telemetria registradas.
                  </td>
                </tr>
              ) : (
                data.metricas.map((m, idx) => (
                  <tr
                    key={`${m.modulo}-${m.fase_operacion}-${idx}`}
                    className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                  >
                    <td className="px-4 py-2.5 font-semibold text-[var(--text-primary)]">
                      <span className="inline-flex items-center gap-1.5">
                        <Layers className="h-3.5 w-3.5 text-[#188DCC]" />
                        {m.modulo || "GENERAL"}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-[var(--text-secondary)]">
                      {m.fase_operacion || "-"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(m.total_ejecuciones)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(m.items_procesados)}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <span className="inline-flex items-center gap-1 font-mono tabular-nums text-[var(--text-secondary)]">
                        <Clock className="h-3 w-3 text-[var(--text-muted)]" />
                        {Number(m.duracion_promedio_seg || 0).toFixed(2)}s
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <span className="inline-flex items-center gap-1 font-mono font-semibold tabular-nums text-emerald-600 dark:text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {formatPct(m.tasa_exito_pct)}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
