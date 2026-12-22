"use client";

import { StateMessage } from "@/components/ui/StateMessage";
import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import React, { useMemo, useState } from "react";
import {
  Building2,
  Clock,
  FileWarning,
  RotateCcw,
  Search,
} from "lucide-react";
import type { DevolucionMotivoItem, DevolucionEntidadItem, DevolucionDetalleItem, DevolucionesResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt } from "@/lib/format";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { SemaforoBadge } from "@/components/ui/SemaforoBadge";

const motivosColumns: TableColumn<DevolucionMotivoItem>[] = [
  { label: "Código", value: r => r.codigo_concepto },
  { label: "Descripción", value: r => r.nombre_concepto },
  { label: "Cant.", value: r => r.cantidad, right: true },
  { label: "Devuelto", value: r => r.valor_devuelto, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

const entidadesColumns: TableColumn<DevolucionEntidadItem>[] = [
  { label: "Entidad EPS", value: r => r.entidad_eps, search: r => `${r.entidad_eps} ${r.nit_entidad}` },
  { label: "Fact.", value: r => r.facturas, right: true },
  { label: "Devuelto", value: r => r.valor_devuelto, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

const detalleColumns: TableColumn<DevolucionDetalleItem>[] = [
  { label: "Recepción", value: r => r.id_glosa },
  { label: "Factura", value: r => r.numero_factura },
  { label: "Fecha dev.", value: r => r.fecha_glosa },
  { label: "Término 15d", value: r => r.dias_habiles_restantes, search: r => `${r.semaforo_termino ?? ""} ${r.dias_habiles_restantes ?? ""}` },
  { label: "Entidad EPS", value: r => r.entidad_eps, search: r => `${r.entidad_eps} ${r.nit_entidad}` },
  { label: "Causal", value: r => r.codigo_glosa, search: r => `${r.codigo_glosa} ${r.concepto_glosa}` },
  { label: "Facturado", value: r => r.valor_facturado, right: true },
  { label: "Devuelto", value: r => r.valor_devuelto, right: true },
];

const EMPTY_MOTIVOS: DevolucionMotivoItem[] = [];
const EMPTY_ENTIDADES: DevolucionEntidadItem[] = [];
const EMPTY_DETALLE: DevolucionDetalleItem[] = [];

interface DevolucionesViewProps {
  data: DevolucionesResponse | null;
  loading: boolean;
  error: string | null;
  sqlDown: boolean;
  onRetry: () => void;
  onResetFilters?: () => void;
}

export function DevolucionesView({
  data,
  loading,
  error,
  sqlDown,
  onRetry,
  onResetFilters,
}: DevolucionesViewProps) {
  const [search, setSearch] = useState("");
  const [semaforoFilter, setSemaforoFilter] = useState("TODOS");

  const res = data?.resumen;
  const porMotivo = data?.por_motivo ?? EMPTY_MOTIVOS;
  const porEntidad = data?.por_entidad ?? EMPTY_ENTIDADES;
  const detalleList = data?.detalle ?? EMPTY_DETALLE;

  const motivoKeyByRow = useMemo(
    () =>
      new Map<DevolucionMotivoItem, string>(
        porMotivo.map((row, idx) => [row, String(idx)])
      ),
    [porMotivo]
  );
  const entidadKeyByRow = useMemo(
    () =>
      new Map<DevolucionEntidadItem, string>(
        porEntidad.map((row, idx) => [row, String(idx)])
      ),
    [porEntidad]
  );
  const detalleKeyByRow = useMemo(
    () =>
      new Map<DevolucionDetalleItem, string>(
        detalleList.map((row, idx) => [row, String(idx)])
      ),
    [detalleList]
  );

  const filteredDetalle = useMemo(() => {
    const q = search.trim().toLowerCase();
    return detalleList.filter((item) => {
      if (semaforoFilter !== "TODOS" && item.semaforo_termino !== semaforoFilter) {
        return false;
      }
      if (!q) return true;
      return (
        item.numero_factura.toLowerCase().includes(q) ||
        item.id_glosa.toLowerCase().includes(q) ||
        item.codigo_glosa.toLowerCase().includes(q) ||
        item.concepto_glosa.toLowerCase().includes(q) ||
        item.entidad_eps.toLowerCase().includes(q) ||
        item.nit_entidad.toLowerCase().includes(q)
      );
    });
  }, [detalleList, search, semaforoFilter]);

  const motivos = useTableRows(porMotivo, motivosColumns);

  const entidades = useTableRows(porEntidad, entidadesColumns);

  const detalle = useTableRows(filteredDetalle, detalleColumns);

  if (loading || (!data && !error)) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div
              key={idx}
              className="h-20 animate-pulse rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
            />
          ))}
        </div>
        <div className="h-72 animate-pulse rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]" />
      </div>
    );
  }

  if (error || data?.connected === false) {
    return (
      <StateMessage
        variant="error"
        sqlDown={sqlDown || (!error && data?.connected === false)}
        message={error || data?.error || "No se pudo completar la consulta."}
        onRetry={onRetry}
      />
    );
  }

  return (
    <div className="space-y-3.5 pb-6">
      {/* Compact Horizontal KPI Strip */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title={`Suma del valor de todas las facturas devueltas en el periodo seleccionado. Valor exacto: ${formatCop(res?.valor_total_devuelto ?? 0)}`}
          className="flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Valor Total Devuelto
            </p>
            <p className="mt-1 font-mono text-xl font-bold leading-none tabular-nums text-[var(--accent-primary)]">
              {formatCopCompact(res?.valor_total_devuelto ?? 0)}
            </p>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              Prom: {formatCopCompact(res?.promedio_por_devolucion ?? 0)} por devolución
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#FFFBEB] text-[#D97706] dark:bg-amber-950/50 dark:text-amber-300">
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title="Cantidad total de recepciones registradas como devolución de factura completa y facturas únicas afectadas."
          className="flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Facturas Devueltas
            </p>
            <p className="mt-1 font-mono text-xl font-bold leading-none tabular-nums text-[var(--text-primary)]">
              {formatInt(res?.total_facturas ?? 0)}
            </p>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              {formatInt(res?.total_devoluciones ?? 0)} recepciones registradas
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent-primary)]">
            <FileWarning className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title="Devoluciones cuya fecha supera o está próxima a cumplir el plazo de 15 días hábiles en Colombia."
          className="flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Vencimiento (15d hábiles)
            </p>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="font-mono text-xl font-bold leading-none tabular-nums text-[#DC2626] dark:text-rose-400">
                {formatInt(res?.vencidas ?? 0)}
              </span>
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                vencidas
              </span>
            </div>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              Por vencer: {formatInt(res?.por_vencer ?? 0)}
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#FEF2F2] text-[#DC2626] dark:bg-rose-950/50 dark:text-rose-300">
            <Clock className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title="Cantidad de entidades pagadoras (EPS) con facturas devueltas en el periodo."
          className="flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Entidades con Devolución
            </p>
            <p className="mt-1 font-mono text-xl font-bold leading-none tabular-nums text-[var(--text-primary)]">
              {formatInt(data?.por_entidad?.length ?? 0)}
            </p>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              {formatInt(data?.por_motivo?.length ?? 0)} causales activas
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB] dark:bg-blue-950/50 dark:text-blue-300">
            <Building2 className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>
      </div>

      {/* Breakdown Grid: Por Causal y Por Entidad */}
      <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          className="overflow-hidden rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
        >
          <div className="border-b border-[var(--border-default)] px-4 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
            Por Causal de Devolución
          </div>
          <DataTable
            label="Devoluciones por causal"
            table={motivos}
            onResetFilters={onResetFilters}
          >
            {(m) => (
              <tr key={motivoKeyByRow.get(m) ?? ""} className="hover:bg-[var(--bg-surface-1)]/60">
                <td className="px-3 py-2 font-mono font-semibold text-[#D97706]">
                  {m.codigo_concepto}
                </td>
                <td
                  title={m.nombre_concepto}
                  className="max-w-[220px] truncate px-3 py-2 text-[var(--text-secondary)]"
                >
                  {m.nombre_concepto}
                </td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">
                  {formatInt(m.cantidad)}
                </td>
                <td
                  title={formatCop(m.valor_devuelto)}
                  className="px-3 py-2 text-right font-mono font-semibold tabular-nums"
                >
                  {formatCopCompact(m.valor_devuelto)}
                </td>
                <td className="px-3 py-2">
                  <DataBarCell percentage={m.participacion_pct} />
                </td>
              </tr>
            )}
          </DataTable>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          className="overflow-hidden rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
        >
          <div className="border-b border-[var(--border-default)] px-4 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
            Por Entidad / EPS
          </div>
          <DataTable
            label="Devoluciones por entidad"
            table={entidades}
            onResetFilters={onResetFilters}
          >
            {(e) => (
              <tr key={entidadKeyByRow.get(e) ?? ""} className="hover:bg-[var(--bg-surface-1)]/60">
                <td className="px-3 py-2">
                  <div className="font-medium text-[var(--text-primary)]">{e.entidad_eps}</div>
                  <div className="font-mono text-[10px] text-[var(--text-muted)]">
                    NIT {e.nit_entidad || "S/N"}
                  </div>
                </td>
                <td className="px-3 py-2 text-right font-mono tabular-nums">
                  {formatInt(e.facturas)}
                </td>
                <td
                  title={formatCop(e.valor_devuelto)}
                  className="px-3 py-2 text-right font-mono font-semibold tabular-nums"
                >
                  {formatCopCompact(e.valor_devuelto)}
                </td>
                <td className="px-3 py-2">
                  <DataBarCell percentage={e.participacion_pct} />
                </td>
              </tr>
            )}
          </DataTable>
        </div>
      </div>

      {/* Main Executive Table: Facturas Devueltas */}
      <section
        style={{ boxShadow: "var(--shadow-card)" }}
        className="overflow-hidden rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
      >
        <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-[var(--border-default)] px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-64">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[var(--text-muted)]"
                aria-hidden="true"
              />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Buscar factura, causal o EPS"
                placeholder="Buscar factura, causal o EPS..."
                className="focus-ring-clinical h-8 w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] pl-8 pr-3 text-xs text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:bg-[var(--bg-surface-elevated)]"
              />
            </div>

            <select
              aria-label="Filtrar por término 15 días"
              value={semaforoFilter}
              onChange={(e) => setSemaforoFilter(e.target.value)}
              className="focus-ring-clinical h-8 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2.5 text-xs font-medium text-[var(--text-primary)]"
            >
              <option value="TODOS">Todos los términos (15d)</option>
              <option value="VENCIDA">Vencidas</option>
              <option value="PROXIMA_A_VENCER">Por vencer</option>
              <option value="AL_DIA">Al día</option>
            </select>
          </div>

          <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
            {formatInt(detalle.rows.length)} devoluciones
          </span>
        </div>

        <DataTable
          label="Facturas devueltas"
          table={detalle}
          onClearTableFilters={
            search.trim() || semaforoFilter !== "TODOS"
              ? () => { setSearch(""); setSemaforoFilter("TODOS"); }
              : undefined
          }
          onResetFilters={onResetFilters}
        >
          {(item) => (
            <tr
              key={detalleKeyByRow.get(item) ?? ""}
              className="h-[44px] border-l-[3px] border-l-[#D97706] hover:bg-[var(--bg-surface-1)]/60"
            >
              <td className="px-3 py-2 font-mono font-semibold text-[var(--text-primary)]">
                {item.id_glosa}
              </td>
              <td className="px-3 py-2 font-mono font-semibold text-[var(--accent-primary)]">
                {item.numero_factura}
              </td>
              <td className="px-3 py-2 font-mono tabular-nums text-[var(--text-secondary)]">
                {item.fecha_glosa}
              </td>
              <td className="px-3 py-2">
                <SemaforoBadge
                  value={item.semaforo_termino}
                  dias={item.dias_habiles_restantes ?? 0}
                  title={`Vence: ${item.fecha_vencimiento || "-"}`}
                />
              </td>
              <td className="px-3 py-2">
                <div className="font-medium text-[var(--text-primary)]">
                  {item.entidad_eps}
                </div>
                <div className="font-mono text-[10px] text-[var(--text-muted)]">
                  NIT {item.nit_entidad || "S/N"}
                </div>
              </td>
              <td className="px-3 py-2">
                <span className="mr-1.5 rounded bg-[#FFFBEB] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#D97706] dark:bg-amber-950/50 dark:text-amber-300">
                  {item.codigo_glosa}
                </span>
                <span
                  title={item.concepto_glosa}
                  className="inline-block max-w-[260px] truncate align-middle text-[var(--text-secondary)]"
                >
                  {item.concepto_glosa}
                </span>
              </td>
              <td
                title={formatCop(item.valor_facturado)}
                className="px-3 py-2 text-right font-mono tabular-nums text-[var(--text-secondary)]"
              >
                {formatCopCompact(item.valor_facturado)}
              </td>
              <td
                title={formatCop(item.valor_devuelto)}
                className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
              >
                {formatCopCompact(item.valor_devuelto)}
              </td>
            </tr>
          )}
        </DataTable>
      </section>
    </div>
  );
}
