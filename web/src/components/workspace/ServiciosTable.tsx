"use client";

import React, { useMemo, useState } from "react";
import type { GlosasReportResponse } from "@/lib/types";
import {
  formatCop,
  formatCopCompact,
  formatInt,
  formatPct,
} from "@/lib/format";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { SeverityChip } from "@/components/ui/SeverityChip";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM } from "@/components/workspace/shared";

type ServicioSort = "valor" | "glosas" | "facturas" | "nombre";

// State lives in the container (via this hook) so it survives tab switches.
export function useServiciosState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const [servicioTipo, setServicioTipo] = useState("TODOS");
  const [servicioSoloCum, setServicioSoloCum] = useState(false);
  const [servicioSort, setServicioSort] = useState<ServicioSort>("valor");

  const searchLower = filters.search.trim().toLowerCase();

  const serviciosFiltered = useMemo(() => {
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
    return [...base].sort((a, b) => {
      if (servicioSort === "glosas") return b.cantidad_glosas - a.cantidad_glosas;
      if (servicioSort === "facturas") return b.facturas_afectadas - a.facturas_afectadas;
      if (servicioSort === "nombre") return a.servicio_glosado.localeCompare(b.servicio_glosado);
      return b.total_valor_glosado - a.total_valor_glosado;
    });
  }, [report.resumen_por_servicio, filters.tipo_servicio, servicioTipo, servicioSoloCum, servicioSort, searchLower]);

  const serviciosFiltersActive =
    servicioTipo !== "TODOS" ||
    servicioSoloCum ||
    filters.tipo_servicio !== "TODOS" ||
    searchLower !== "";

  return {
    servicioTipo,
    setServicioTipo,
    servicioSoloCum,
    setServicioSoloCum,
    servicioSort,
    setServicioSort,
    serviciosFiltered,
    serviciosFiltersActive,
  };
}

export type ServiciosState = ReturnType<typeof useServiciosState>;

interface ServiciosProps {
  state: ServiciosState;
}

export function ServiciosTable({ state }: ServiciosProps) {
  const {
    servicioTipo,
    setServicioTipo,
    servicioSoloCum,
    setServicioSoloCum,
    servicioSort,
    setServicioSort,
    serviciosFiltered,
    serviciosFiltersActive,
  } = state;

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

          <select
            aria-label="Ordenar servicios"
            value={servicioSort}
            onChange={(e) => setServicioSort(e.target.value as ServicioSort)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="valor">Orden: Valor Glosado ↓</option>
            <option value="glosas">Orden: Glosas ↓</option>
            <option value="facturas">Orden: Facturas ↓</option>
            <option value="nombre">Orden: Nombre A-Z</option>
          </select>
        </div>
        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(serviciosFiltered.length)} servicios
        </span>
      </div>

      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
          <tr className="border-b border-[var(--border-subtle)]">
            <th className="px-4 py-2.5">Código</th>
            <th className="px-4 py-2.5">Servicio Glosado</th>
            <th className="px-4 py-2.5">Tipo</th>
            <th className="px-4 py-2.5">CUM / IUM</th>
            <th className="px-4 py-2.5 text-right">Glosas</th>
            <th className="px-4 py-2.5 text-right">Facturas</th>
            <th className="px-4 py-2.5 text-right">Total Glosado</th>
            <th className="px-4 py-2.5">Participación</th>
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
        {serviciosFiltered.length > 0 && (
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
        )}
      </table>
    </div>
  );
}
