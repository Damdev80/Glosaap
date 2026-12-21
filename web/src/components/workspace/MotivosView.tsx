"use client";

import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import { StateMessage } from "@/components/ui/StateMessage";
import React, { useMemo, useState } from "react";
import { PieChart as PieIcon, Table2 } from "lucide-react";
import {
  Cell,
  Pie,
  PieChart as RechartsPieChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
} from "recharts";
import type { GlosasReportResponse, LocalTableFilters, ResumenMotivoGeneral } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { MOTIVO_HEX } from "@/lib/badges";
import { SeverityChip } from "@/components/ui/SeverityChip";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM, type EmptyActions } from "@/components/workspace/shared";

type MotivosViewMode = "tabla" | "torta";

const columns: TableColumn<ResumenMotivoGeneral>[] = [
  { label: "Código", value: r => r.codigo_motivo },
  { label: "Motivo general", value: r => r.motivo_general },
  { label: "Categoría causal", value: r => (r.categoria_causal ?? "Administrativa") },
  { label: "Glosas", value: r => r.cantidad_glosas, right: true },
  { label: "Facturas", value: r => r.facturas_afectadas, right: true },
  { label: "Total glosado", value: r => r.total_valor_glosado, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

// State lives in the container (via this hook) so it survives tab switches.
export function useMotivosState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const [motivosView, setMotivosView] = useState<MotivosViewMode>("tabla");
  const [motivoCatFilter, setMotivoCatFilter] = useState("TODOS");

  const searchLower = filters.search.trim().toLowerCase();

  const baseRows = useMemo(() => {
    return report.resumen_top_motivos.filter((row) => {
      if (
        filters.motivo_general !== "TODOS" &&
        row.codigo_motivo.toUpperCase() !== filters.motivo_general.toUpperCase()
      ) {
        return false;
      }
      if (
        motivoCatFilter !== "TODOS" &&
        (row.categoria_causal || "Administrativa") !== motivoCatFilter
      ) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_motivo} ${row.motivo_general}`
        .toLowerCase()
        .includes(searchLower);
    });
  }, [report.resumen_top_motivos, filters.motivo_general, motivoCatFilter, searchLower]);

  const table = useTableRows(baseRows, columns, "Total glosado");
  const motivosFiltersActive = table.hasFilters ||
    motivoCatFilter !== "TODOS" ||
    filters.motivo_general !== "TODOS" ||
    searchLower !== "";

  return {
    motivosView,
    setMotivosView,
    motivoCatFilter,
    setMotivoCatFilter,
    table,
    motivosFiltered: table.rows,
    motivosFiltersActive,
  };
}

export type MotivosState = ReturnType<typeof useMotivosState>;

interface MotivosViewProps extends EmptyActions {
  state: MotivosState;
}

export function MotivosView({ state, onClearTableFilters, onResetFilters }: MotivosViewProps) {
  const {
    motivosView,
    setMotivosView,
    motivoCatFilter,
    setMotivoCatFilter,
    table,
    motivosFiltered,
    motivosFiltersActive,
  } = state;
  const hasLocalFilters = motivoCatFilter !== "TODOS" || table.hasFilters;
  const clearFilters =
    hasLocalFilters || onClearTableFilters
      ? () => {
          setMotivoCatFilter("TODOS");
          table.clearFilters();
          onClearTableFilters?.();
        }
      : undefined;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="text-xs font-semibold text-[var(--text-primary)]">
            Top Motivos Generales ({motivosFiltered.length})
          </span>
          <select
            aria-label="Filtrar por categoría causal"
            value={motivoCatFilter}
            onChange={(e) => setMotivoCatFilter(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Categoría: Todas</option>
            <option value="Asistencial">Asistencial</option>
            <option value="Contractual">Contractual</option>
            <option value="Administrativa">Administrativa</option>
          </select>
        </div>
        <div className="inline-flex rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] p-0.5">
          <button
            type="button"
            aria-pressed={motivosView === "tabla"}
            onClick={() => setMotivosView("tabla")}
            className={`focus-ring-clinical inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              motivosView === "tabla"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Tabla</span>
          </button>
          <button
            type="button"
            aria-pressed={motivosView === "torta"}
            onClick={() => setMotivosView("torta")}
            className={`focus-ring-clinical inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              motivosView === "torta"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <PieIcon className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Gráfico de torta</span>
          </button>
        </div>
      </div>

      {motivosView === "torta" ? (
        <div className="grid grid-cols-1 items-center gap-6 p-4 lg:grid-cols-12">
          <div className="h-[300px] w-full lg:col-span-6">
            {motivosFiltered.length === 0 ? (
              <StateMessage
                variant="empty"
                onClearTableFilters={clearFilters}
                onResetFilters={onResetFilters}
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <RechartsPieChart>
                  <Pie
                    data={motivosFiltered}
                    dataKey="total_valor_glosado"
                    nameKey="motivo_general"
                    cx="50%"
                    cy="50%"
                    innerRadius={68}
                    outerRadius={112}
                    paddingAngle={2}
                  >
                    {motivosFiltered.map((entry) => (
                      <Cell
                        key={entry.codigo_motivo}
                        fill={MOTIVO_HEX[entry.codigo_motivo] || MOTIVO_HEX.OT}
                      />
                    ))}
                  </Pie>
                  <RechartsTooltip
                    formatter={(val: unknown, _name: unknown, item: { payload?: { codigo_motivo?: string; participacion_pct?: number } }) => [
                      `${formatCop(Number(val))} (${formatPct(item?.payload?.participacion_pct ?? 0)})`,
                      item?.payload?.codigo_motivo || "Motivo",
                    ]}
                  />
                </RechartsPieChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="space-y-2 lg:col-span-6">
            {motivosFiltered.map((row) => {
              const color = MOTIVO_HEX[row.codigo_motivo] || MOTIVO_HEX.OT;
              return (
                <div
                  key={row.codigo_motivo}
                  className="flex items-center justify-between gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)]/60 px-3 py-2 text-xs"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span
                      className="h-3 w-3 shrink-0 rounded-full"
                      style={{ backgroundColor: color }}
                      aria-hidden="true"
                    />
                    <span className="font-mono font-bold text-[var(--text-primary)]">
                      {row.codigo_motivo}
                    </span>
                    <span className="truncate font-medium text-[var(--text-secondary)]">
                      {row.motivo_general}
                    </span>
                    <span className="hidden rounded bg-[var(--bg-surface-elevated)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)] sm:inline">
                      {row.categoria_causal || "Administrativa"}
                    </span>
                  </div>
                  <div className="flex shrink-0 items-center gap-3 font-mono tabular-nums">
                    <span
                      title={formatCop(row.total_valor_glosado)}
                      className="font-semibold text-[var(--text-primary)]"
                    >
                      {formatCopCompact(row.total_valor_glosado)}
                    </span>
                    <span className="w-12 text-right font-semibold text-[var(--accent-primary)]">
                      {formatPct(row.participacion_pct)}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <DataTable
          label="Motivos"
          table={table}
          onClearTableFilters={clearFilters}
          onResetFilters={onResetFilters}
          footer={
            <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
              <tr>
                <td colSpan={3} className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                  Total ({motivosFiltered.length} motivos)
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                  {formatInt(motivosFiltered.reduce((a, r) => a + r.cantidad_glosas, 0))}
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                  {NO_SUM}
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                  {formatCopCompact(motivosFiltered.reduce((a, r) => a + r.total_valor_glosado, 0))}
                </td>
                <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                  {motivosFiltersActive
                    ? NO_SUM
                    : formatPct(motivosFiltered.reduce((a, r) => a + r.participacion_pct, 0))}
                </td>
              </tr>
            </tfoot>
          }
        >
          {(row) => (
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
              <td className="px-4 py-2.5 text-xs text-[var(--text-secondary)]">
                {row.categoria_causal || "Administrativa"}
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
          )}
        </DataTable>
      )}
    </div>
  );
}
