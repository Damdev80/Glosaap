"use client";

import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import React, { useMemo, useState } from "react";
import type { GlosasReportResponse, LocalTableFilters, ResumenFacturador } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { NO_SUM, type EmptyActions } from "@/components/workspace/shared";


const columns: TableColumn<ResumenFacturador>[] = [
  { label: "Usuario", value: r => r.usuario_facturador },
  { label: "Nombre facturador", value: r => r.nombre_facturador },
  { label: "Ítems", value: r => r.cantidad_items_glosados, right: true },
  { label: "Facturas", value: r => r.facturas_glosadas, right: true },
  { label: "Total glosado", value: r => r.total_valor_glosado, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

// State lives in the container (via this hook) so it survives tab switches.
export function useFacturadoresState(report: GlosasReportResponse, filters: LocalTableFilters) {
  const [facturadorSearch, setFacturadorSearch] = useState("");

  const searchLower = filters.search.trim().toLowerCase();

  const baseRows = useMemo(() => {
    const q = facturadorSearch.trim().toLowerCase();
    const base = report.resumen_por_facturador.filter((row) => {
      const txt = `${row.usuario_facturador} ${row.nombre_facturador}`.toLowerCase();
      if (searchLower && !txt.includes(searchLower)) return false;
      if (q && !txt.includes(q)) return false;
      return true;
    });
    return base;
  }, [report.resumen_por_facturador, facturadorSearch, searchLower]);

  const table = useTableRows(baseRows, columns, "Total glosado");
  const facturadoresFiltersActive = table.hasFilters || facturadorSearch.trim() !== "" || searchLower !== "";

  return {
    facturadorSearch,
    setFacturadorSearch,
    table,
    facturadoresFiltered: table.rows,
    facturadoresFiltersActive,
  };
}

export type FacturadoresState = ReturnType<typeof useFacturadoresState>;

interface FacturadoresProps extends EmptyActions {
  state: FacturadoresState;
}

export function FacturadoresTable({ state, onClearTableFilters, onResetFilters }: FacturadoresProps) {
  const {
    facturadorSearch,
    setFacturadorSearch,
    table,
    facturadoresFiltered,
    facturadoresFiltersActive,
  } = state;
  const hasLocalFilters = facturadorSearch.trim() !== "";
  const clearFilters =
    hasLocalFilters || onClearTableFilters
      ? () => {
          setFacturadorSearch("");
          onClearTableFilters?.();
        }
      : undefined;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={facturadorSearch}
            onChange={(e) => setFacturadorSearch(e.target.value)}
            aria-label="Filtrar usuario o facturador"
            placeholder="Filtrar usuario o facturador..."
            className="focus-ring-clinical h-7 w-56 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2.5 text-[11px] text-[var(--text-primary)]"
          />
        </div>
        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(facturadoresFiltered.length)} facturadores
        </span>
      </div>

      <DataTable
        label="Facturadores"
        table={table}
        onClearTableFilters={clearFilters}
        onResetFilters={onResetFilters}
        footer={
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
        }
      >
        {(row) => (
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
        )}
      </DataTable>
    </div>
  );
}
