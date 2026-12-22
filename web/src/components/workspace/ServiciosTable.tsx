"use client";

import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import React, { useMemo, useState } from "react";
import type { GlosasReportResponse, LocalTableFilters, ResumenServicio } from "@/lib/types";
import {
  formatCop,
  formatCopCompact,
  formatInt,
  formatPct,
} from "@/lib/format";
import { SeverityChip } from "@/components/ui/SeverityChip";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM, type EmptyActions } from "@/components/workspace/shared";


const columns: TableColumn<ResumenServicio>[] = [
  { label: "Código", value: r => r.codigo_servicio },
  { label: "Servicio glosado", value: r => r.servicio_glosado },
  { label: "Tipo", value: r => r.tipo_servicio },
  { label: "CUM / IUM", value: r => (r.codigo_cum + " / " + r.codigo_ium) },
  { label: "Glosas", value: r => r.cantidad_glosas, right: true },
  { label: "Facturas", value: r => r.facturas_afectadas, right: true },
  { label: "Total glosado", value: r => r.total_valor_glosado, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

// State lives in the container (via this hook) so it survives tab switches.
export function useServiciosState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const keyByRow = useMemo(
    () =>
      new Map<ResumenServicio, string>(
        report.resumen_por_servicio.map((row, idx) => [row, String(idx)])
      ),
    [report.resumen_por_servicio]
  );
  const rowKey = (row: ResumenServicio): string => keyByRow.get(row) ?? "";

  const [servicioTipo, setServicioTipo] = useState("TODOS");
  const [servicioSoloCum, setServicioSoloCum] = useState(false);

  const searchLower = filters.search.trim().toLowerCase();

  const baseRows = useMemo(() => {
    const base = report.resumen_por_servicio.filter((row) => {
      const effectiveTipo = servicioTipo !== "TODOS" ? servicioTipo : filters.tipo_servicio;
      if (
        effectiveTipo !== "TODOS" &&
        row.tipo_servicio.toLowerCase() !== effectiveTipo.toLowerCase()
      ) {
        return false;
      }
      if (servicioSoloCum && !row.codigo_cum && !row.codigo_ium) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_servicio} ${row.servicio_glosado} ${row.tipo_servicio} ${row.codigo_cum} ${row.codigo_ium}`
        .toLowerCase()
        .includes(searchLower);
    });
    return base;
  }, [report.resumen_por_servicio, filters.tipo_servicio, servicioTipo, servicioSoloCum, searchLower]);

  const table = useTableRows(baseRows, columns, "Total glosado");
  const serviciosFiltersActive = table.hasFilters ||
    servicioTipo !== "TODOS" ||
    servicioSoloCum ||
    filters.tipo_servicio !== "TODOS" ||
    searchLower !== "";

  return {
    servicioTipo,
    setServicioTipo,
    servicioSoloCum,
    setServicioSoloCum,
    table,
    rowKey,
    serviciosFiltered: table.rows,
    serviciosFiltersActive,
  };
}

export type ServiciosState = ReturnType<typeof useServiciosState>;

interface ServiciosProps extends EmptyActions {
  state: ServiciosState;
}

export function ServiciosTable({ state, onClearTableFilters, onResetFilters }: ServiciosProps) {
  const {
    servicioTipo,
    setServicioTipo,
    servicioSoloCum,
    setServicioSoloCum,
    table,
    rowKey,
    serviciosFiltered,
    serviciosFiltersActive,
  } = state;
  const hasLocalFilters = servicioTipo !== "TODOS" || servicioSoloCum;
  const clearFilters =
    hasLocalFilters || onClearTableFilters
      ? () => {
          setServicioTipo("TODOS");
          setServicioSoloCum(false);
          onClearTableFilters?.();
        }
      : undefined;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filtrar por tipo de servicio"
            value={servicioTipo}
            onChange={(e) => setServicioTipo(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Tipo: Todos</option>
            <option value="Medicamento">Medicamento</option>
            <option value="Insumo">Insumo</option>
            <option value="Procedimiento">Procedimiento</option>
            <option value="Estancia">Estancia</option>
            <option value="Consulta">Consulta</option>
            <option value="Servicio">Servicio</option>
          </select>

          <button
            type="button"
            onClick={() => setServicioSoloCum((p) => !p)}
            className={`focus-ring-clinical h-7 rounded-full border px-2.5 text-[11px] font-medium transition-colors ${
              servicioSoloCum
                ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            Solo con CUM / IUM
          </button>

        </div>
        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(serviciosFiltered.length)} servicios
        </span>
      </div>

      <DataTable
        label="Servicios"
        table={table}
        onClearTableFilters={clearFilters}
        onResetFilters={onResetFilters}
        footer={
          <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
            <tr>
              <td colSpan={4} className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                Total ({serviciosFiltered.length} servicios)
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                {formatInt(serviciosFiltered.reduce((a, r) => a + r.cantidad_glosas, 0))}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                {NO_SUM}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                {formatCopCompact(serviciosFiltered.reduce((a, r) => a + r.total_valor_glosado, 0))}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                {serviciosFiltersActive
                  ? NO_SUM
                  : formatPct(serviciosFiltered.reduce((a, r) => a + r.participacion_pct, 0))}
              </td>
            </tr>
          </tfoot>
        }
      >
        {(row) => (
          <tr
            key={rowKey(row)}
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
        )}
      </DataTable>
    </div>
  );
}
