"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowDown, ArrowUp, ArrowUpDown, Filter, X } from "lucide-react";
import { StateMessage } from "./StateMessage";

export interface TableColumn<T> {
  label: string;
  value: (row: T) => string | number | null | undefined;
  right?: boolean;
  search?: (row: T) => string;
}

const collator = new Intl.Collator("es", { numeric: true, sensitivity: "base" });

export function useTableRows<T>(
  source: T[],
  columns: TableColumn<T>[],
  initialDescending?: string
) {
  const [sort, setSort] = useState({ label: initialDescending, desc: true });
  const [filters, setFilters] = useState<Record<string, string>>({});
  const activeFilters = useMemo(() => columns.filter(c => filters[c.label] !== undefined), [columns, filters]);
  const filtered = useMemo(() => {
    const terms = activeFilters.map(column => ({
      column,
      query: filters[column.label].trim().toLowerCase(),
    })).filter(term => term.query);
    if (!terms.length) return source;
    return source.filter(row => terms.every(({ column, query }) =>
      String(column.search?.(row) ?? column.value(row) ?? "").toLowerCase().includes(query)
    ));
  }, [source, activeFilters, filters]);

  const rows = useMemo(() => {
    const column = columns.find(c => c.label === sort.label);
    if (!column) return filtered;
    return [...filtered].sort((a, b) => {
      const left = column.value(a);
      const right = column.value(b);
      if (left == null || right == null) return Number(left == null) - Number(right == null);
      const result = typeof left === "number" && typeof right === "number"
        ? left - right
        : collator.compare(String(left), String(right));
      return sort.desc ? -result : result;
    });
  }, [filtered, columns, sort]);

  function toggleSort(label: string) {
    setSort(prev => ({ label, desc: prev.label === label && !prev.desc }));
  }

  function changeFilter(label: string, value?: string) {
    setFilters(prev => {
      const next = { ...prev };
      if (value === undefined) delete next[label];
      else next[label] = value;
      return next;
    });
  }

  return {
    source, columns, filtered, rows, sort, toggleSort, filters, activeFilters, changeFilter,
    hasFilters: Object.values(filters).some(value => value.trim() !== ""),
    clearFilters: () => setFilters({}),
  };
}

type RowProps = React.ComponentPropsWithRef<"tr"> & { "data-index"?: number };

interface DataTableProps<T> {
  table: ReturnType<typeof useTableRows<T>>;
  label: string;
  leadingHeader?: React.ReactNode;
  footer?: React.ReactNode;
  onClearTableFilters?: () => void;
  onResetFilters?: () => void;
  children: (row: T, index: number) => React.ReactElement<RowProps>;
}

export function DataTable<T>({
  table, label, leadingHeader, footer, onClearTableFilters, onResetFilters, children,
}: DataTableProps<T>) {
  const { columns, rows, sort, filters, activeFilters, changeFilter } = table;
  const container = useRef<HTMLDivElement>(null);
  const virtual = rows.length > 200;
  // Clave estable por identidad de fila: la caché de alturas sobrevive al ordenar/filtrar.
  const rowIds = useMemo(() => {
    const ids = new Map<T, number>();
    table.source.forEach((row, i) => ids.set(row, i));
    return ids;
  }, [table.source]);
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => container.current,
    estimateSize: () => 48,
    getItemKey: index => rowIds.get(rows[index]) ?? `i${index}`,
    overscan: 10,
    enabled: virtual,
  });

  // Volver arriba solo cuando cambia el orden o el filtrado, no en cada render.
  useEffect(() => {
    if (container.current) container.current.scrollTop = 0;
  }, [rows]);

  const items = virtualizer.getVirtualItems();
  const paddingTop = items[0]?.start ?? 0;
  const paddingBottom = virtualizer.getTotalSize() - (items[items.length - 1]?.end ?? 0);
  const span = columns.length + (leadingHeader ? 1 : 0);
  const clear = table.hasFilters || onClearTableFilters
    ? () => {
        table.clearFilters();
        onClearTableFilters?.();
      }
    : undefined;

  return (
    <>
      {activeFilters.length > 0 && (
        <div className="flex flex-wrap gap-2 border-b border-[var(--border-default)] px-3 py-2">
          {activeFilters.map(({ label }) => (
            <div key={label} className="flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
              <span aria-hidden="true">{label}</span>
              <input
                type="search"
                aria-label={`Filtrar por ${label}`}
                value={filters[label]}
                onChange={e => changeFilter(label, e.target.value)}
                className="focus-ring-clinical h-7 w-32 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2"
              />
              <button type="button" className="focus-ring-clinical p-1" aria-label={`Quitar filtro de ${label}`} onClick={() => changeFilter(label)}>
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          ))}
        </div>
      )}
      {rows.length === 0 ? (
        <StateMessage variant="empty" onClearTableFilters={clear} onResetFilters={onResetFilters} />
      ) : (
        <div ref={container} className="max-h-[65vh] overflow-auto">
          <table
            aria-label={label}
            aria-rowcount={virtual ? rows.length + 1 + (footer ? 1 : 0) : undefined}
            className={`report-table w-full border-collapse text-left text-xs [&>tfoot]:sticky [&>tfoot]:bottom-0 [&>tfoot]:z-10 ${leadingHeader ? "report-table-controls" : ""}`}
          >
            <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr className="border-b border-[var(--border-subtle)]">
                {leadingHeader}
                {columns.map(({ label, right }) => {
                  const sorted = sort.label === label;
                  const Icon = !sorted ? ArrowUpDown : sort.desc ? ArrowDown : ArrowUp;
                  const open = filters[label] !== undefined;
                  return (
                    <th
                      key={label}
                      scope="col"
                      aria-sort={sorted ? (sort.desc ? "descending" : "ascending") : "none"}
                      className={`whitespace-nowrap px-3 py-2 ${right ? "text-right" : ""}`}
                    >
                      <button
                        type="button"
                        onClick={() => table.toggleSort(label)}
                        className={`focus-ring-clinical inline-flex items-center gap-1 align-middle hover:text-[var(--text-primary)] ${sorted ? "text-[var(--accent-primary)]" : ""}`}
                      >
                        {label}
                        <Icon className="h-3 w-3" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Filtro de ${label}`}
                        aria-pressed={open}
                        onClick={() => changeFilter(label, open ? undefined : "")}
                        className={`focus-ring-clinical ml-1 inline-flex p-1 align-middle hover:text-[var(--accent-primary)] ${open ? "text-[var(--accent-primary)]" : ""}`}
                      >
                        <Filter className="h-3 w-3" aria-hidden="true" />
                      </button>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {virtual && paddingTop > 0 && (
                <tr aria-hidden="true" className="border-0"><td colSpan={span} className="border-0 p-0" style={{ height: paddingTop }} /></tr>
              )}
              {virtual
                ? items.map(({ index }) => {
                    const element = children(rows[index], index);
                    // Un Fragment (fila + fila expandible) no admite ref ni atributos: se usa la altura estimada.
                    if (element.type === React.Fragment) return element;
                    return React.cloneElement(element, {
                      "data-index": index,
                      "aria-rowindex": index + 2,
                      ref: virtualizer.measureElement,
                    });
                  })
                : rows.map(children)}
              {virtual && paddingBottom > 0 && (
                <tr aria-hidden="true" className="border-0"><td colSpan={span} className="border-0 p-0" style={{ height: paddingBottom }} /></tr>
              )}
            </tbody>
            {footer}
          </table>
        </div>
      )}
    </>
  );
}
