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
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {mode === "trazabilidad"
            ? "Historial de lotes procesados e ingesta por EPS desde Mercurio"
            : "Metricas de rendimiento por modulo y fase operativa"}
        </p>

        <div className="flex items-center gap-2">
          <select
            aria-label="Periodo Mercurio"
            value={days}
            onChange={(e) => onDaysChange(e.target.value)}
            className="h-9 rounded-xl border border-slate-200 bg-white px-3 text-xs font-medium text-slate-900 outline-none focus:border-[#188DCC] dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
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
            className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-violet-600 px-3.5 text-xs font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Actualizar
          </button>
        </div>
      </div>

      {data && !data.connected && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
          <span>
            <strong>API Mercurio no disponible:</strong> {data.status_message}.
          </span>
        </div>
      )}

      {/* Multi-color Rounded KPI Cards */}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 border-t-[3px] border-t-[#188DCC] bg-white px-4 py-3.5 shadow-[var(--shadow-card)] dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500">Lotes Procesados</p>
          <p className="mt-1.5 font-mono text-[22px] font-bold text-slate-900 dark:text-white">
            <CountUp to={data?.kpis.total_lotes || 0} formatter={formatInt} />
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 border-t-[3px] border-t-indigo-500 bg-white px-4 py-3.5 shadow-[var(--shadow-card)] dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500">Facturas en Lotes</p>
          <p className="mt-1.5 font-mono text-[22px] font-bold text-slate-900 dark:text-white">
            <CountUp to={data?.kpis.total_facturas || 0} formatter={formatInt} />
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 border-t-[3px] border-t-rose-500 bg-white px-4 py-3.5 shadow-[var(--shadow-card)] dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500">Valor Objetado</p>
          <p className="mt-1.5 font-mono text-[22px] font-bold text-slate-900 dark:text-white">
            <CountUp to={data?.kpis.valor_total_objetado || 0} formatter={formatCopCompact} />
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 border-t-[3px] border-t-teal-500 bg-white px-4 py-3.5 shadow-[var(--shadow-card)] dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium text-slate-500">Tasa Homologacion</p>
          <p className="mt-1.5 font-mono text-[22px] font-bold text-teal-600 dark:text-teal-400">
            <CountUp
              to={data?.kpis.tasa_homologacion_promedio || 0}
              formatter={formatPct}
            />
          </p>
        </div>
      </div>

      {/* Rounded Table */}
      <div className="min-h-0 flex-1 overflow-auto rounded-2xl border border-slate-200 bg-white shadow-[var(--shadow-card)] dark:border-slate-800 dark:bg-slate-900">
        {mode === "trazabilidad" ? (
          <table className="w-full min-w-[780px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  ID Lote
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Fecha Ingesta
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  EPS
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Origen
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Facturas
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Total Objetado
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Homologado
                </th>
                <th className="px-3.5 py-2.5">Archivo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {!data || data.lotes.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-slate-400">
                    No hay lotes registrados en el rango seleccionado.
                  </td>
                </tr>
              ) : (
                data.lotes.map((lote) => (
                  <tr
                    key={lote.id_lote}
                    className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                  >
                    <td className="border-r border-slate-100 px-3.5 py-2.5 font-mono font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                      #{lote.id_lote}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-slate-500 dark:border-slate-800/70 dark:text-slate-400">
                      {formatShortDate(lote.fecha_ingesta)}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 font-semibold text-[#188DCC] dark:border-slate-800/70">
                      {lote.codigo_eps || "-"}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 dark:border-slate-800/70">
                      {lote.origen || "-"}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                      {formatInt(lote.total_facturas)}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-bold text-slate-900 dark:border-slate-800/70 dark:text-white">
                      {formatCop(lote.valor_total_objetado)}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-right font-semibold text-[#188DCC] dark:border-slate-800/70">
                      {formatPct(lote.tasa_homologacion_pct)}
                    </td>
                    <td className="max-w-[220px] truncate px-3.5 py-2.5 text-slate-500 dark:text-slate-400">
                      {lote.nombre_archivo_objeciones || "N/A"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        ) : (
          <table className="w-full min-w-[700px] border-collapse text-left text-xs">
            <thead className="sticky top-0 z-10 bg-[#FAFAFA] text-[11px] font-semibold text-slate-500 dark:bg-slate-950 dark:text-slate-400">
              <tr className="border-b border-slate-200 dark:border-slate-800">
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Modulo
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Fase Operacion
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Ejecuciones
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Items
                </th>
                <th className="border-r border-slate-200 px-3.5 py-2.5 text-right dark:border-slate-800">
                  Duracion Promedio
                </th>
                <th className="px-3.5 py-2.5 text-right">Tasa Exito</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {!data || data.metricas.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-slate-400">
                    No hay metricas de telemetria registradas.
                  </td>
                </tr>
              ) : (
                data.metricas.map((m, idx) => (
                  <tr
                    key={`${m.modulo}-${m.fase_operacion}-${idx}`}
                    className="hover:bg-[#F8FAFC] dark:hover:bg-slate-800/40"
                  >
                    <td className="border-r border-slate-100 px-3.5 py-2.5 font-semibold text-slate-900 dark:border-slate-800/70 dark:text-white">
                      <span className="inline-flex items-center gap-1.5">
                        <Layers className="h-3.5 w-3.5 text-[#188DCC]" />
                        {m.modulo || "GENERAL"}
                      </span>
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-slate-600 dark:border-slate-800/70 dark:text-slate-300">
                      {m.fase_operacion || "-"}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                      {formatInt(m.total_ejecuciones)}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                      {formatInt(m.items_procesados)}
                    </td>
                    <td className="border-r border-slate-100 px-3.5 py-2.5 text-right dark:border-slate-800/70">
                      <span className="inline-flex items-center gap-1 font-mono text-slate-600 dark:text-slate-300">
                        <Clock className="h-3 w-3 text-slate-400" />
                        {Number(m.duracion_promedio_seg || 0).toFixed(2)}s
                      </span>
                    </td>
                    <td className="px-3.5 py-2.5 text-right">
                      <span className="inline-flex items-center gap-1 font-semibold text-[#188DCC]">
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
