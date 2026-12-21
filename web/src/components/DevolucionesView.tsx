"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  Clock,
  FileWarning,
  RefreshCw,
  RotateCcw,
  Search,
} from "lucide-react";
import type { DevolucionesResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt } from "@/lib/format";
import { DataBarCell } from "@/components/ui/DataBarCell";

interface DevolucionesViewProps {
  data: DevolucionesResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

const SEMAFORO_BADGE: Record<string, { label: string; cls: string }> = {
  VENCIDA: {
    label: "Vencida",
    cls: "bg-[#FEE2E2]/80 text-[#DC2626] dark:bg-rose-950/50 dark:text-rose-300",
  },
  PROXIMA_A_VENCER: {
    label: "Por vencer",
    cls: "bg-[#FEF3C7]/75 text-[#B45309] dark:bg-amber-950/50 dark:text-amber-300",
  },
  AL_DIA: {
    label: "Al día",
    cls: "bg-[#ECFDF5] text-[#15803D] dark:bg-emerald-950/50 dark:text-emerald-300",
  },
};

export function DevolucionesView({
  data,
  loading,
  error,
  onRetry,
}: DevolucionesViewProps) {
  const [search, setSearch] = useState("");
  const [semaforoFilter, setSemaforoFilter] = useState("TODOS");

  const res = data?.resumen;

  const filteredDetalle = useMemo(() => {
    const list = data?.detalle ?? [];
    const q = search.trim().toLowerCase();
    return list.filter((item) => {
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
  }, [data, search, semaforoFilter]);

  if (loading && !data) {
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

  if (error) {
    return (
      <div className="rounded-[11px] border border-rose-500/35 bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-200">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>Error consultando Devoluciones: {error}</span>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 px-3 py-1.5 text-xs font-semibold hover:bg-rose-500/15"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Reintentar
          </button>
        </div>
      </div>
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
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[11px] font-semibold text-[var(--text-muted)]">
                <tr>
                  <th className="px-3 py-2">Código</th>
                  <th className="px-3 py-2">Descripción</th>
                  <th className="px-3 py-2 text-right">Cant.</th>
                  <th className="px-3 py-2 text-right">Devuelto</th>
                  <th className="px-3 py-2">Participación</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {(data?.por_motivo ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-[var(--text-muted)]">
                      Sin devoluciones en el periodo.
                    </td>
                  </tr>
                ) : (
                  data?.por_motivo.map((m) => (
                    <tr key={m.codigo_concepto} className="hover:bg-[var(--bg-surface-1)]/60">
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
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          className="overflow-hidden rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
        >
          <div className="border-b border-[var(--border-default)] px-4 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
            Por Entidad / EPS
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[11px] font-semibold text-[var(--text-muted)]">
                <tr>
                  <th className="px-3 py-2">Entidad EPS</th>
                  <th className="px-3 py-2 text-right">Fact.</th>
                  <th className="px-3 py-2 text-right">Devuelto</th>
                  <th className="px-3 py-2">Participación</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {(data?.por_entidad ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-4 py-6 text-center text-[var(--text-muted)]">
                      Sin entidades con devolución en el periodo.
                    </td>
                  </tr>
                ) : (
                  data?.por_entidad.map((e, idx) => (
                    <tr key={`${e.nit_entidad}-${idx}`} className="hover:bg-[var(--bg-surface-1)]/60">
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
                  ))
                )}
              </tbody>
            </table>
          </div>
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
            {formatInt(filteredDetalle.length)} devoluciones
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[11px] font-semibold text-[var(--text-muted)]">
              <tr>
                <th className="px-3 py-2.5">Recepción</th>
                <th className="px-3 py-2.5">Factura</th>
                <th className="px-3 py-2.5">Fecha Dev.</th>
                <th className="px-3 py-2.5">Término 15d</th>
                <th className="px-3 py-2.5">Entidad EPS</th>
                <th className="px-3 py-2.5">Causal</th>
                <th className="px-3 py-2.5 text-right">Facturado</th>
                <th className="px-3 py-2.5 text-right">Devuelto</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {filteredDetalle.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-[var(--text-muted)]">
                    No hay devoluciones que coincidan con el filtro.
                  </td>
                </tr>
              ) : (
                filteredDetalle.map((item, idx) => {
                  const badge =
                    SEMAFORO_BADGE[item.semaforo_termino || "AL_DIA"] ||
                    SEMAFORO_BADGE.AL_DIA;
                  return (
                    <tr
                      key={`${item.id_glosa}-${item.numero_factura}-${idx}`}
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
                        <span
                          title={`Vence: ${item.fecha_vencimiento || "-"}`}
                          className={`inline-flex items-center rounded-[6px] px-2.5 py-0.5 text-[11px] font-semibold ${badge.cls}`}
                        >
                          {badge.label} ({item.dias_habiles_restantes ?? 0}d)
                        </span>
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
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
