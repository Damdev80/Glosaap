"use client";

import React from "react";
import { CalendarRange } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { SeverityChip } from "@/components/ui/SeverityChip";

interface DiferenciasMensualesViewProps {
  report: GlosasReportResponse;
  onQuickPeriodicity?: (periodicity: string) => void;
}

export function DiferenciasMensualesView({
  report,
  onQuickPeriodicity,
}: DiferenciasMensualesViewProps) {
  return (
    <div className="space-y-4 p-4">
      {/* Summary KPI Strip */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
            Meses Comparados
          </p>
          <p className="mt-1.5 font-mono text-2xl font-bold tabular-nums text-[var(--text-primary)]">
            {report.diferencias_mensuales_resumen.total_meses}
          </p>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            {report.meta.fecha_desde} .. {report.meta.fecha_hasta}
          </p>
        </div>
        <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
            Mes Mayor Glosa
          </p>
          <p className="mt-1.5 text-sm font-semibold text-rose-600 dark:text-rose-400">
            {report.diferencias_mensuales_resumen.mes_mayor_glosa || "-"}
          </p>
          <p className="font-mono text-xs font-semibold tabular-nums text-[var(--text-primary)]">
            {formatCop(report.diferencias_mensuales_resumen.mes_mayor_valor)}
          </p>
        </div>
        <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
            Mes Menor Glosa
          </p>
          <p className="mt-1.5 text-sm font-semibold text-emerald-600 dark:text-emerald-400">
            {report.diferencias_mensuales_resumen.mes_menor_glosa || "-"}
          </p>
          <p className="font-mono text-xs font-semibold tabular-nums text-[var(--text-primary)]">
            {formatCop(report.diferencias_mensuales_resumen.mes_menor_valor)}
          </p>
        </div>
        <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
            Variación 1er vs. Último Mes
          </p>
          <p
            className={`mt-1.5 font-mono text-sm font-bold tabular-nums ${
              report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0
                ? "text-rose-600 dark:text-rose-400"
                : report.diferencias_mensuales_resumen.dif_primero_ultimo_valor < 0
                ? "text-emerald-600 dark:text-emerald-400"
                : "text-[var(--text-primary)]"
            }`}
          >
            {report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0 ? "+" : ""}
            {formatCop(report.diferencias_mensuales_resumen.dif_primero_ultimo_valor)}
          </p>
          <p className="mt-0.5 font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
            {report.diferencias_mensuales_resumen.var_primero_ultimo_pct > 0 ? "+" : ""}
            {formatPct(report.diferencias_mensuales_resumen.var_primero_ultimo_pct)} en el periodo
          </p>
        </div>
      </div>

      {/* Prompt to switch to Trimestral/Semestral when only 1 month is loaded */}
      {!report.diferencias_mensuales_resumen.es_multimes && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)]/60 px-4 py-3 text-xs">
          <div className="flex items-center gap-2 text-[var(--text-primary)]">
            <CalendarRange className="h-4 w-4 text-[var(--accent-primary)]" />
            <span>
              El corte actual solo incluye{" "}
              <strong>{report.diferencias_mensuales_resumen.total_meses}</strong> mes.
              Cambia a <strong>Trimestral</strong> o <strong>Semestral</strong> para
              comparar la evolución entre varios meses:
            </span>
          </div>
          {onQuickPeriodicity && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onQuickPeriodicity("TRIMESTRAL")}
                className="focus-ring-clinical rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--accent-primary)] hover:border-[var(--accent-primary)]"
              >
                Trimestral (90 días)
              </button>
              <button
                type="button"
                onClick={() => onQuickPeriodicity("SEMESTRAL")}
                className="focus-ring-clinical rounded-lg bg-[var(--accent-primary)] px-3 py-1.5 text-xs font-medium text-white hover:bg-[var(--accent-hover)]"
              >
                Semestral (180 días)
              </button>
            </div>
          )}
        </div>
      )}

      {/* Monthly Bar Chart in COP */}
      {report.diferencias_mensuales.length > 0 && (
        <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-3.5">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-[var(--text-primary)]">
              Evolución Mensual
            </span>
          </div>
          <div className="h-[200px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={report.diferencias_mensuales}
                margin={{ top: 12, right: 16, left: 8, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border-subtle)" />
                <XAxis
                  dataKey="mes_label"
                  tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, (dataMax: number) => Math.ceil(dataMax * 1.15)]}
                  tickFormatter={(v) => formatCopCompact(Number(v))}
                  tick={{ fill: "var(--text-muted)", fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <RechartsTooltip
                  formatter={(val: unknown) => [formatCop(Number(val)), "Total Glosado"]}
                  labelFormatter={(label) => `${String(label)}`}
                />
                <Bar
                  dataKey="total_valor_glosado"
                  barSize={38}
                  radius={[6, 6, 0, 0]}
                  fill="var(--accent-primary)"
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Month-over-Month Comparison Table */}
      <div className="overflow-x-auto rounded-[11px] border border-[var(--border-default)]">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
            <tr className="border-b border-[var(--border-subtle)]">
              <th className="px-4 py-2.5">Mes</th>
              <th className="px-4 py-2.5 text-right">Glosas (Dif.)</th>
              <th className="px-4 py-2.5 text-right">Facturas</th>
              <th className="px-4 py-2.5 text-right">Total Glosado</th>
              <th className="px-4 py-2.5 text-right">Diferencia vs. Mes Ant.</th>
              <th className="px-4 py-2.5 text-right">Var. %</th>
              <th className="px-4 py-2.5">Motivo Líder</th>
              <th className="px-4 py-2.5">EPS Líder</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {report.diferencias_mensuales.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-10 text-center text-[var(--text-muted)]">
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
                      <span className="font-semibold text-[var(--text-primary)]">
                        {formatInt(row.cantidad_glosas)}
                      </span>
                      {row.dif_glosas !== null && (
                        <span
                          className={`ml-1.5 text-[10px] font-medium ${
                            row.dif_glosas > 0
                              ? "text-rose-600 dark:text-rose-400"
                              : row.dif_glosas < 0
                              ? "text-emerald-600 dark:text-emerald-400"
                              : "text-[var(--text-muted)]"
                          }`}
                        >
                          ({row.dif_glosas > 0 ? `+${formatInt(row.dif_glosas)}` : formatInt(row.dif_glosas)})
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(row.facturas_afectadas)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]">
                      {formatCop(row.total_valor_glosado)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {isFirst ? (
                        <span className="rounded-full bg-[var(--accent-soft)] px-2 py-0.5 text-[10px] font-semibold text-[var(--accent-primary)]">
                          Mes base
                        </span>
                      ) : (
                        <span
                          className={`inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                            valUp
                              ? "border-rose-200 bg-[#FEF2F2] text-[#DC2626] dark:border-rose-500/40 dark:bg-rose-950/60 dark:text-rose-300"
                              : valDown
                              ? "border-emerald-200 bg-[#ECFDF5] text-[#059669] dark:border-emerald-500/40 dark:bg-emerald-950/60 dark:text-emerald-300"
                              : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)]"
                          }`}
                        >
                          {valUp ? "+" : ""}
                          {formatCop(row.dif_valor_glosado || 0)}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono font-medium tabular-nums">
                      {row.variacion_valor_pct === null ? (
                        <span className="text-[var(--text-muted)]">—</span>
                      ) : (
                        <span
                          className={
                            valUp
                              ? "text-[#DC2626] dark:text-rose-400"
                              : valDown
                              ? "text-[#059669] dark:text-emerald-400"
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
            <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
              <tr>
                <td className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                  Total Periodo
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                  {formatInt(report.kpis.total_glosas)}
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                  {formatInt(report.kpis.total_facturas)}
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                  {formatCop(report.kpis.valor_total_glosado)}
                </td>
                <td colSpan={4} className="px-4 py-2.5 font-mono text-[11px] font-normal text-[var(--text-muted)]">
                  {report.meta.fecha_desde} .. {report.meta.fecha_hasta}
                </td>
              </tr>
            </tfoot>
          )}
        </table>
      </div>
    </div>
  );
}
