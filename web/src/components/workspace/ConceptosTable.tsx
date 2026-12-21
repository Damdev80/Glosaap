"use client";

import React, { useMemo, useState } from "react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM } from "@/components/workspace/shared";

type ConceptoSort = "valor" | "glosas";

// State lives in the container (via this hook) so it survives tab switches.
export function useConceptosState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const [conceptoClase, setConceptoClase] = useState("TODOS");
  const [conceptoMotivo, setConceptoMotivo] = useState("TODOS");
  const [conceptoSort, setConceptoSort] = useState<ConceptoSort>("valor");

  const searchLower = filters.search.trim().toLowerCase();

  const conceptosFiltered = useMemo(() => {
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
    return [...base].sort((a, b) =>
      conceptoSort === "glosas"
        ? b.cantidad_glosas - a.cantidad_glosas
        : b.total_valor_glosado - a.total_valor_glosado
    );
  }, [report.resumen_top_conceptos, conceptoClase, conceptoMotivo, conceptoSort, searchLower]);

  const conceptosFiltersActive =
    conceptoClase !== "TODOS" || conceptoMotivo !== "TODOS" || searchLower !== "";

  return {
    conceptoClase,
    setConceptoClase,
    conceptoMotivo,
    setConceptoMotivo,
    conceptoSort,
    setConceptoSort,
    conceptosFiltered,
    conceptosFiltersActive,
  };
}

export type ConceptosState = ReturnType<typeof useConceptosState>;

interface ConceptosProps {
  state: ConceptosState;
}

export function ConceptosTable({ state }: ConceptosProps) {
  const {
    conceptoClase,
    setConceptoClase,
    conceptoMotivo,
    setConceptoMotivo,
    conceptoSort,
    setConceptoSort,
    conceptosFiltered,
    conceptosFiltersActive,
  } = state;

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

          <select
            aria-label="Ordenar conceptos"
            value={conceptoSort}
            onChange={(e) => setConceptoSort(e.target.value as ConceptoSort)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="valor">Orden: Valor Glosado ↓</option>
            <option value="glosas">Orden: Glosas ↓</option>
          </select>
        </div>
        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(conceptosFiltered.length)} conceptos
        </span>
      </div>

      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
          <tr className="border-b border-[var(--border-subtle)]">
            <th className="px-4 py-2.5">Código</th>
            <th className="px-4 py-2.5">Concepto</th>
            <th className="px-4 py-2.5">Clase</th>
            <th className="px-4 py-2.5 text-right">Glosas</th>
            <th className="px-4 py-2.5 text-right">Total Glosado</th>
            <th className="px-4 py-2.5">Participación</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--border-subtle)]">
          {conceptosFiltered.map((row) => {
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
          })}
        </tbody>
        {conceptosFiltered.length > 0 && (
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
        )}
      </table>
    </div>
  );
}
