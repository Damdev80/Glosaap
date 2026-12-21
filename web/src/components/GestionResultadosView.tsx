"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  RefreshCw,
  Scale,
  ShieldCheck,
} from "lucide-react";
import type { InventarioGestionResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { KpiCard } from "@/components/ui/KpiCard";
import { DataBarCell } from "@/components/ui/DataBarCell";

interface GestionResultadosViewProps {
  data: InventarioGestionResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

type SubTab = "pendiente" | "aceptacion" | "conciliacion";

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
    label: "Al dia",
    cls: "bg-[#ECFDF5] text-[#15803D] dark:bg-emerald-950/50 dark:text-emerald-300",
  },
};

export function GestionResultadosView({
  data,
  loading,
  error,
  onRetry,
}: GestionResultadosViewProps) {
  const [subTab, setSubTab] = useState<SubTab>("pendiente");
  const [searchTerm, setSearchTerm] = useState("");
  const [semaforoFilter, setSemaforoFilter] = useState<string>("TODOS");

  const invRes = data?.inventario_pendiente?.resumen;
  const acepRes = data?.aceptacion_y_tramite?.resumen;
  const concRes = data?.conciliaciones?.resumen;

  const filteredPendientes = useMemo(() => {
    const rows = data?.inventario_pendiente?.pendientes ?? [];
    const q = searchTerm.trim().toLowerCase();
    return rows.filter((r) => {
      if (semaforoFilter !== "TODOS" && r.semaforo_termino !== semaforoFilter) {
        return false;
      }
      if (!q) return true;
      return (
        r.numero_factura.toLowerCase().includes(q) ||
        r.id_glosa.toLowerCase().includes(q) ||
        r.entidad_eps.toLowerCase().includes(q) ||
        r.nit_entidad.toLowerCase().includes(q)
      );
    });
  }, [data, searchTerm, semaforoFilter]);

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div
              key={idx}
              className="h-28 animate-pulse rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]"
            />
          ))}
        </div>
        <div className="h-64 animate-pulse rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-200">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>Error consultando Inventario y Gestion: {error}</span>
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
    <div className="space-y-4">
      {/* KPI Strip Puntos 2, 7 y 8 */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Inventario Pendiente"
          value={invRes?.valor_total_pendiente ?? 0}
          formatter={formatCopCompact}
          subtitle={`${formatInt(invRes?.total_recepciones_pendientes ?? 0)} recepciones · ${formatInt(invRes?.total_facturas_pendientes ?? 0)} facturas`}
          icon={<Clock className="h-4 w-4 text-amber-500" />}
          accentTone="amber"
          exactTooltip={`Acumulado histórico de glosas y devoluciones confirmadas que aún no tienen trámite o respuesta radicada. Valor exacto: ${formatCop(invRes?.valor_total_pendiente ?? 0)}`}
          critical
        />
        <KpiCard
          label="Vencimiento Pendiente (15d)"
          value={invRes?.vencidas_pendientes ?? 0}
          formatter={(n: number) => formatInt(Math.round(n))}
          subtitle={`Por vencer: ${formatInt(invRes?.por_vencer_pendientes ?? 0)} · sin trámite radicado`}
          icon={<AlertTriangle className="h-4 w-4 text-rose-500" />}
          accentTone="rose"
          exactTooltip="Recepciones pendientes sin trámite cuya fecha de glosa supera o está a 3 días o menos de cumplir los 15 días hábiles en Colombia."
        />
        <KpiCard
          label="Glosas Aceptadas (Pérdida)"
          value={acepRes?.valor_aceptado ?? 0}
          formatter={formatCopCompact}
          subtitle={`Tasa aceptación: ${formatPct(acepRes?.tasa_aceptacion_pct ?? 0)} · NC: ${formatCopCompact(acepRes?.valor_nota_credito ?? 0)}`}
          icon={<Scale className="h-4 w-4 text-rose-500" />}
          accentTone="rose"
          exactTooltip={`Suma de valores aceptados en trámites de respuesta confirmados y notas crédito aplicadas dentro del periodo. Valor exacto: ${formatCop(acepRes?.valor_aceptado ?? 0)}`}
        />
        <KpiCard
          label="Levantadas y Conciliadas"
          value={(acepRes?.valor_levantado ?? 0) + (concRes?.valor_conciliado ?? 0)}
          formatter={formatCopCompact}
          subtitle={`Levantado: ${formatCopCompact(acepRes?.valor_levantado ?? 0)} (${formatPct(acepRes?.tasa_levantamiento_pct ?? 0)}) · Conc: ${formatCopCompact(concRes?.valor_conciliado ?? 0)}`}
          icon={<ShieldCheck className="h-4 w-4 text-emerald-500" />}
          accentTone="emerald"
          exactTooltip={`Valores defendidos y levantados en respuesta más los valores conciliados en actas del periodo. Levantado ${formatCop(acepRes?.valor_levantado ?? 0)} + Conciliado ${formatCop(concRes?.valor_conciliado ?? 0)}`}
        />
      </div>

      {/* Cartera CXC Objetada / Devuelta */}
      {(invRes?.por_estado_cxc?.length ?? 0) > 0 && (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] p-3.5">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Cartera CXC en Riesgo (Objetada / Devuelta / Ratificada)
            </h3>
            <span className="text-[11px] text-[var(--text-muted)]">
              Corte acumulado CRNCXC
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {invRes?.por_estado_cxc.map((cxc) => (
              <div
                key={cxc.estado_codigo}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-3 py-2.5"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-[var(--text-primary)]">
                    {cxc.estado_nombre}
                  </span>
                  <span className="font-mono text-[11px] text-[var(--text-muted)]">
                    {formatInt(cxc.facturas)} fact.
                  </span>
                </div>
                <div className="mt-1 font-mono text-base font-bold tabular-nums text-[var(--text-primary)]">
                  {formatCopCompact(cxc.saldo_pendiente)}
                </div>
                <div className="text-[10px] text-[var(--text-muted)]">
                  {formatCop(cxc.saldo_pendiente)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Sub-tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] p-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setSubTab("pendiente")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              subTab === "pendiente"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            Inventario Pendiente ({formatInt(data?.inventario_pendiente?.pendientes?.length ?? 0)})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("aceptacion")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              subTab === "aceptacion"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
            }`}
          >
            <ClipboardCheck className="h-3.5 w-3.5" />
            Aceptadas y Levantadas ({formatInt(data?.aceptacion_y_tramite?.por_centro_costo?.length ?? 0)})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("conciliacion")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              subTab === "conciliacion"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
            }`}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            Conciliaciones ({formatInt(data?.conciliaciones?.detalle?.length ?? 0)})
          </button>
        </div>

        {subTab === "pendiente" && (
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Buscar factura, glosa o EPS..."
              className="h-8 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-2.5 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
            />
            <select
              value={semaforoFilter}
              onChange={(e) => setSemaforoFilter(e.target.value)}
              className="h-8 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-2 text-xs text-[var(--text-primary)] outline-none"
            >
              <option value="TODOS">Todos los terminos</option>
              <option value="VENCIDA">Vencidas</option>
              <option value="PROXIMA_A_VENCER">Por vencer</option>
              <option value="AL_DIA">Al dia</option>
            </select>
          </div>
        )}
      </div>

      {/* Tabla 1: Inventario Pendiente */}
      {subTab === "pendiente" && (
        <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                <tr>
                  <th className="px-3 py-2.5">Recepcion</th>
                  <th className="px-3 py-2.5">Factura</th>
                  <th className="px-3 py-2.5">Fecha Glosa</th>
                  <th className="px-3 py-2.5">Termino 15d</th>
                  <th className="px-3 py-2.5">Tipo / Estado</th>
                  <th className="px-3 py-2.5">Entidad EPS</th>
                  <th className="px-3 py-2.5 text-right">Items</th>
                  <th className="px-3 py-2.5 text-right">Valor Pendiente</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {filteredPendientes.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-8 text-center text-[var(--text-muted)]">
                      No hay recepciones pendientes sin tramite para los filtros seleccionados.
                    </td>
                  </tr>
                ) : (
                  filteredPendientes.map((item) => {
                    const badge = SEMAFORO_BADGE[item.semaforo_termino || "AL_DIA"] || SEMAFORO_BADGE.AL_DIA;
                    return (
                      <tr key={`${item.id_glosa}-${item.numero_factura}`} className="hover:bg-[var(--bg-surface-1)]/60">
                        <td className="px-3 py-2 font-mono font-semibold text-[var(--text-primary)]">
                          {item.id_glosa}
                        </td>
                        <td className="px-3 py-2 font-mono text-[var(--text-primary)]">
                          {item.numero_factura}
                        </td>
                        <td className="px-3 py-2 font-mono tabular-nums text-[var(--text-secondary)]">
                          {item.fecha_glosa}
                        </td>
                        <td className="px-3 py-2">
                          <span className={`inline-flex items-center gap-1 rounded-[6px] px-2.5 py-0.5 text-[11px] font-semibold ${badge.cls}`}>
                            {badge.label} ({item.dias_habiles_restantes ?? 0}d)
                          </span>
                        </td>
                        <td className="px-3 py-2">
                          <div className="font-medium text-[var(--text-primary)]">{item.tipo_objecion}</div>
                          <div className="text-[10px] text-[var(--text-muted)]">{item.estado_cxc}</div>
                        </td>
                        <td className="px-3 py-2">
                          <div className="font-medium text-[var(--text-primary)]">{item.entidad_eps}</div>
                          <div className="font-mono text-[10px] text-[var(--text-muted)]">{item.nit_entidad}</div>
                        </td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">
                          {formatInt(item.items_pendientes)}
                        </td>
                        <td
                          className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                          title={formatCop(item.valor_pendiente)}
                        >
                          {formatCopCompact(item.valor_pendiente)}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tabla 2: Aceptadas y Levantadas por Centro de Costo */}
      {subTab === "aceptacion" && (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
            <div className="border-b border-[var(--border-subtle)] px-3.5 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
              Aceptacion y Levantamiento por Centro de Costo
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                  <tr>
                    <th className="px-3 py-2.5">Codigo</th>
                    <th className="px-3 py-2.5">Centro de Costo</th>
                    <th className="px-3 py-2.5 text-right">Tramites</th>
                    <th className="px-3 py-2.5 text-right">Objetado</th>
                    <th className="px-3 py-2.5 text-right">Aceptado (Perdida)</th>
                    <th className="px-3 py-2.5 text-right">Nota Credito</th>
                    <th className="px-3 py-2.5 text-right">Levantado</th>
                    <th className="px-3 py-2.5">% Aceptacion</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {(data?.aceptacion_y_tramite?.por_centro_costo ?? []).length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-[var(--text-muted)]">
                        Sin tramites confirmados en el periodo seleccionado.
                      </td>
                    </tr>
                  ) : (
                    data?.aceptacion_y_tramite?.por_centro_costo.map((cc) => {
                      const pctAcep = cc.valor_objetado > 0 ? (cc.valor_aceptado / cc.valor_objetado) * 100 : 0;
                      return (
                        <tr key={cc.codigo_centro_costo} className="hover:bg-[var(--bg-surface-1)]/60">
                          <td className="px-3 py-2 font-mono font-semibold">{cc.codigo_centro_costo}</td>
                          <td className="px-3 py-2 font-medium text-[var(--text-primary)]">{cc.nombre_centro_costo}</td>
                          <td className="px-3 py-2 text-right font-mono tabular-nums">{formatInt(cc.tramites)}</td>
                          <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(cc.valor_objetado)}>
                            {formatCopCompact(cc.valor_objetado)}
                          </td>
                          <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-rose-600 dark:text-rose-400" title={formatCop(cc.valor_aceptado)}>
                            {formatCopCompact(cc.valor_aceptado)}
                          </td>
                          <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(cc.valor_nota_credito)}>
                            {formatCopCompact(cc.valor_nota_credito)}
                          </td>
                          <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-emerald-600 dark:text-emerald-400" title={formatCop(cc.valor_levantado)}>
                            {formatCopCompact(cc.valor_levantado)}
                          </td>
                          <td className="px-3 py-2">
                            <DataBarCell percentage={pctAcep} />
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Tabla 3: Conciliaciones */}
      {subTab === "conciliacion" && (
        <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                <tr>
                  <th className="px-3 py-2.5">Conciliacion</th>
                  <th className="px-3 py-2.5">Fecha</th>
                  <th className="px-3 py-2.5">Factura</th>
                  <th className="px-3 py-2.5">Entidad EPS</th>
                  <th className="px-3 py-2.5 text-right">Soportado</th>
                  <th className="px-3 py-2.5 text-right">Aceptado</th>
                  <th className="px-3 py-2.5 text-right">Conciliado</th>
                  <th className="px-3 py-2.5 text-right">Pendiente</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {(data?.conciliaciones?.detalle ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-8 text-center text-[var(--text-muted)]">
                      No hay actas de conciliacion registradas en el periodo.
                    </td>
                  </tr>
                ) : (
                  data?.conciliaciones?.detalle.map((c) => (
                    <tr key={`${c.numero_conciliacion}-${c.numero_factura}`} className="hover:bg-[var(--bg-surface-1)]/60">
                      <td className="px-3 py-2 font-mono font-semibold text-[var(--text-primary)]">
                        {c.numero_conciliacion}
                      </td>
                      <td className="px-3 py-2 font-mono tabular-nums text-[var(--text-secondary)]">
                        {c.fecha_conciliacion}
                      </td>
                      <td className="px-3 py-2 font-mono text-[var(--text-primary)]">{c.numero_factura}</td>
                      <td className="px-3 py-2">
                        <div className="font-medium text-[var(--text-primary)]">{c.entidad_eps}</div>
                        <div className="font-mono text-[10px] text-[var(--text-muted)]">{c.nit_entidad}</div>
                      </td>
                      <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(c.valor_soportado)}>
                        {formatCopCompact(c.valor_soportado)}
                      </td>
                      <td className="px-3 py-2 text-right font-mono tabular-nums text-rose-600 dark:text-rose-400" title={formatCop(c.valor_aceptado)}>
                        {formatCopCompact(c.valor_aceptado)}
                      </td>
                      <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-emerald-600 dark:text-emerald-400" title={formatCop(c.valor_conciliado)}>
                        {formatCopCompact(c.valor_conciliado)}
                      </td>
                      <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(c.valor_pendiente)}>
                        {formatCopCompact(c.valor_pendiente)}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
