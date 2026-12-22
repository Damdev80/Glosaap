"use client";

import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import React, { useMemo, useState } from "react";
import type { GlosasReportResponse, LocalTableFilters, ResumenConcepto } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM, type EmptyActions } from "@/components/workspace/shared";


const columns: TableColumn<ResumenConcepto>[] = [
  { label: "Código", value: r => r.codigo_concepto },
  { label: "Concepto", value: r => r.nombre_concepto },
  { label: "Clase", value: r => (r.clase_objecion ?? "Administrativa") },
  { label: "Glosas", value: r => r.cantidad_glosas, right: true },
  { label: "Total glosado", value: r => r.total_valor_glosado, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

// State lives in the container (via this hook) so it survives tab switches.
export function useConceptosState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const [conceptoClase, setConceptoClase] = useState("TODOS");
  const [conceptoMotivo, setConceptoMotivo] = useState("TODOS");

  const searchLower = filters.search.trim().toLowerCase();

  const baseRows = useMemo(() => {
    const base = report.resumen_top_conceptos.filter((row) => {
      if (conceptoClase !== "TODOS" && (row.clase_objecion || "Administrativa") !== conceptoClase) {
        return false;
      }
      if (conceptoMotivo !== "TODOS" && !row.codigo_concepto.toUpperCase().startsWith(conceptoMotivo)) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_concepto} ${row.nombre_concepto} ${row.clase_objecion}`
        .toLowerCase()
        .includes(searchLower);
    });
    return base;
  }, [report.resumen_top_conceptos, conceptoClase, conceptoMotivo, searchLower]);

  const table = useTableRows(baseRows, columns, "Total glosado");
  const conceptosFiltersActive = table.hasFilters ||
    conceptoClase !== "TODOS" || conceptoMotivo !== "TODOS" || searchLower !== "";

  return {
    conceptoClase,
    setConceptoClase,
    conceptoMotivo,
    setConceptoMotivo,
    table,
    conceptosFiltered: table.rows,
    conceptosFiltersActive,
  };
}

export type ConceptosState = ReturnType<typeof useConceptosState>;

interface ConceptosProps extends EmptyActions {
  state: ConceptosState;
}

export function ConceptosTable({ state, onClearTableFilters, onResetFilters }: ConceptosProps) {
  const {
    conceptoClase,
    setConceptoClase,
    conceptoMotivo,
    setConceptoMotivo,
    table,
    conceptosFiltered,
    conceptosFiltersActive,
  } = state;
  const hasLocalFilters = conceptoClase !== "TODOS" || conceptoMotivo !== "TODOS";
  const clearFilters =
    hasLocalFilters || onClearTableFilters
      ? () => {
          setConceptoClase("TODOS");
          setConceptoMotivo("TODOS");
          onClearTableFilters?.();
        }
      : undefined;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filtrar por clase de concepto"
            value={conceptoClase}
            onChange={(e) => setConceptoClase(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Clase: Todas</option>
            <option value="Asistencial">Asistencial</option>
            <option value="Contractual">Contractual</option>
            <option value="Administrativa">Administrativa</option>
          </select>

          <select
            aria-label="Filtrar conceptos por motivo"
            value={conceptoMotivo}
            onChange={(e) => setConceptoMotivo(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Motivo: Todos</option>
            <option value="CL">CL · Calidad</option>
            <option value="SO">SO · Soportes</option>
            <option value="TA">TA · Tarifas</option>
            <option value="AU">AU · Autorizaciones</option>
            <option value="FA">FA · Facturación</option>
            <option value="CO">CO · Cobertura</option>
          </select>

        </div>
        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(conceptosFiltered.length)} conceptos
        </span>
      </div>

      <DataTable
        label="Conceptos"
        table={table}
        onClearTableFilters={clearFilters}
        onResetFilters={onResetFilters}
        footer={
          <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
            <tr>
              <td colSpan={3} className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                Total ({conceptosFiltered.length} conceptos)
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                {formatInt(conceptosFiltered.reduce((a, r) => a + r.cantidad_glosas, 0))}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                {formatCopCompact(conceptosFiltered.reduce((a, r) => a + r.total_valor_glosado, 0))}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                {conceptosFiltersActive
                  ? NO_SUM
                  : formatPct(conceptosFiltered.reduce((a, r) => a + r.participacion_pct, 0))}
              </td>
            </tr>
          </tfoot>
        }
      >
        {(row) => {
          const cl = row.clase_objecion || "Administrativa";
          const clBadge =
            cl === "Asistencial"
              ? "bg-[#FDF2F8] text-[#BE185D] dark:bg-pink-950/50 dark:text-pink-300"
              : cl === "Contractual"
              ? "bg-[#ECFDF5] text-[#059669] dark:bg-emerald-950/50 dark:text-emerald-300"
              : "bg-[#FFFBEB] text-[#D97706] dark:bg-amber-950/50 dark:text-amber-300";
          return (
            <tr
              key={`${row.codigo_concepto}-${row.nombre_concepto}`}
              className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
            >
              <td className="px-4 py-2.5 font-mono font-semibold text-[var(--text-primary)]">
                {row.codigo_concepto}
              </td>
              <td
                title={row.nombre_concepto}
                className="max-w-[360px] truncate px-4 py-2.5 font-medium text-[var(--text-primary)]"
              >
                {row.nombre_concepto}
              </td>
              <td className="px-4 py-2.5">
                <span className={`inline-flex rounded-[6px] px-2.5 py-0.5 text-[11px] font-semibold ${clBadge}`}>
                  {cl}
                </span>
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
          );
        }}
      </DataTable>
    </div>
  );
}
