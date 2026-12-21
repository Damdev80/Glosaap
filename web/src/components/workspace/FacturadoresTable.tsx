"use client";

import React, { useMemo, useState } from "react";
import type { GlosasReportResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM } from "@/components/workspace/shared";

type FacturadorSort = "valor" | "items" | "facturas";

// State lives in the container (via this hook) so it survives tab switches.
export function useFacturadoresState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const [facturadorSearch, setFacturadorSearch] = useState("");
  const [facturadorSort, setFacturadorSort] = useState<FacturadorSort>("valor");

  const searchLower = filters.search.trim().toLowerCase();

  const facturadoresFiltered = useMemo(() => {
    const q = facturadorSearch.trim().toLowerCase();
    const base = report.resumen_por_facturador.filter((row) => {
      const txt = `${row.usuario_facturador} ${row.nombre_facturador}`.toLowerCase();
      if (searchLower && !txt.includes(searchLower)) return false;
      if (q && !txt.includes(q)) return false;
      return true;
    });
    return [...base].sort((a, b) => {
      if (facturadorSort === "items") return b.cantidad_items_glosados - a.cantidad_items_glosados;
      if (facturadorSort === "facturas") return b.facturas_glosadas - a.facturas_glosadas;
      return b.total_valor_glosado - a.total_valor_glosado;
    });
  }, [report.resumen_por_facturador, facturadorSearch, facturadorSort, searchLower]);

  const facturadoresFiltersActive = facturadorSearch.trim() !== "" || searchLower !== "";

  return {
    facturadorSearch,
    setFacturadorSearch,
    facturadorSort,
    setFacturadorSort,
    facturadoresFiltered,
    facturadoresFiltersActive,
  };
}

export type FacturadoresState = ReturnType<typeof useFacturadoresState>;

interface FacturadoresProps {
  state: FacturadoresState;
}

export function FacturadoresTable({ state }: FacturadoresProps) {
  const {
    facturadorSearch,
    setFacturadorSearch,
    facturadorSort,
    setFacturadorSort,
    facturadoresFiltered,
    facturadoresFiltersActive,
  } = state;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={facturadorSearch}
            onChange={(e) => setFacturadorSearch(e.target.value)}
            placeholder="Filtrar usuario o facturador..."
            className="focus-ring-clinical h-7 w-56 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2.5 text-[11px] text-[var(--text-primary)]"
          />
          <select
            aria-label="Ordenar facturadores"
            value={facturadorSort}
            onChange={(e) => setFacturadorSort(e.target.value as FacturadorSort)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="valor">Orden: Valor Glosado ↓</option>
            <option value="items">Orden: Ítems ↓</option>
            <option value="facturas">Orden: Facturas ↓</option>
          </select>
        </div>
        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(facturadoresFiltered.length)} facturadores
        </span>
      </div>

      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
          <tr className="border-b border-[var(--border-subtle)]">
            <th className="px-4 py-2.5">Usuario</th>
            <th className="px-4 py-2.5">Nombre Facturador</th>
            <th className="px-4 py-2.5 text-right">Ítems</th>
            <th className="px-4 py-2.5 text-right">Facturas</th>
            <th className="px-4 py-2.5 text-right">Total Glosado</th>
            <th className="px-4 py-2.5">Participación</th>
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
        {facturadoresFiltered.length > 0 && (
          <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
            <tr>
              <td colSpan={2} className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                Total ({facturadoresFiltered.length} facturadores)
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                {formatInt(facturadoresFiltered.reduce((a, r) => a + r.cantidad_items_glosados, 0))}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                {NO_SUM}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                {formatCopCompact(facturadoresFiltered.reduce((a, r) => a + r.total_valor_glosado, 0))}
              </td>
              <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                {facturadoresFiltersActive
                  ? NO_SUM
                  : formatPct(facturadoresFiltered.reduce((a, r) => a + r.participacion_pct, 0))}
              </td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}
