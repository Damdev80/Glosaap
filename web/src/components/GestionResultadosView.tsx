"use client";

import { StateMessage } from "@/components/ui/StateMessage";
import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Scale,
  ShieldCheck,
} from "lucide-react";
import type { InventarioPendienteItem, AceptacionCentroCostoItem, ConciliacionItem, InventarioGestionResponse } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { KpiCard } from "@/components/ui/KpiCard";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { SemaforoBadge } from "@/components/ui/SemaforoBadge";

const pendientesColumns: TableColumn<InventarioPendienteItem>[] = [
  { label: "Recepción", value: r => r.id_glosa },
  { label: "Factura", value: r => r.numero_factura },
  { label: "Fecha glosa", value: r => r.fecha_glosa },
  { label: "Término 15d", value: r => r.dias_habiles_restantes, search: r => `${r.semaforo_termino ?? ""} ${r.dias_habiles_restantes ?? ""}` },
  { label: "Tipo / Estado", value: r => r.tipo_objecion, search: r => `${r.tipo_objecion} ${r.estado_cxc}` },
  { label: "Entidad EPS", value: r => r.entidad_eps, search: r => `${r.entidad_eps} ${r.nit_entidad}` },
  { label: "Ítems", value: r => r.items_pendientes, right: true },
  { label: "Valor pendiente", value: r => r.valor_pendiente, right: true },
];

const aceptacionColumns: TableColumn<AceptacionCentroCostoItem>[] = [
  { label: "Código", value: r => r.codigo_centro_costo },
  { label: "Centro de costo", value: r => r.nombre_centro_costo },
  { label: "Trámites", value: r => r.tramites, right: true },
  { label: "Objetado", value: r => r.valor_objetado, right: true },
  { label: "Aceptado (pérdida)", value: r => r.valor_aceptado, right: true },
  { label: "Nota crédito", value: r => r.valor_nota_credito, right: true },
  { label: "Levantado", value: r => r.valor_levantado, right: true },
  { label: "% Aceptación", value: r => (r.valor_objetado > 0 ? (r.valor_aceptado / r.valor_objetado) * 100 : 0) },
];

const conciliacionesColumns: TableColumn<ConciliacionItem>[] = [
  { label: "Conciliación", value: r => r.numero_conciliacion },
  { label: "Fecha", value: r => r.fecha_conciliacion },
  { label: "Factura", value: r => r.numero_factura },
  { label: "Entidad EPS", value: r => r.entidad_eps, search: r => `${r.entidad_eps} ${r.nit_entidad}` },
  { label: "Soportado", value: r => r.valor_soportado, right: true },
  { label: "Aceptado", value: r => r.valor_aceptado, right: true },
  { label: "Conciliado", value: r => r.valor_conciliado, right: true },
  { label: "Pendiente", value: r => r.valor_pendiente, right: true },
];

const EMPTY_PENDIENTES: InventarioPendienteItem[] = [];
const EMPTY_ACEPTACION: AceptacionCentroCostoItem[] = [];
const EMPTY_CONCILIACIONES: ConciliacionItem[] = [];

interface GestionResultadosViewProps {
  data: InventarioGestionResponse | null;
  loading: boolean;
  error: string | null;
  sqlDown: boolean;
  onRetry: () => void;
  onResetFilters?: () => void;
}

type SubTab = "pendiente" | "aceptacion" | "conciliacion";

export function GestionResultadosView({
  data,
  loading,
  error,
  sqlDown,
  onRetry,
  onResetFilters,
}: GestionResultadosViewProps) {
  const [subTab, setSubTab] = useState<SubTab>("pendiente");
  const [searchTerm, setSearchTerm] = useState("");
  const [semaforoFilter, setSemaforoFilter] = useState<string>("TODOS");

  const invRes = data?.inventario_pendiente?.resumen;
  const acepRes = data?.aceptacion_y_tramite?.resumen;
  const concRes = data?.conciliaciones?.resumen;

  const pendientesSource = data?.inventario_pendiente?.pendientes ?? EMPTY_PENDIENTES;
  const aceptacionSource = data?.aceptacion_y_tramite?.por_centro_costo ?? EMPTY_ACEPTACION;
  const conciliacionesSource = data?.conciliaciones?.detalle ?? EMPTY_CONCILIACIONES;

  const pendienteKeyByRow = useMemo(
    () =>
      new Map<InventarioPendienteItem, string>(
        pendientesSource.map((row, idx) => [row, String(idx)])
      ),
    [pendientesSource]
  );
  const aceptacionKeyByRow = useMemo(
    () =>
      new Map<AceptacionCentroCostoItem, string>(
        aceptacionSource.map((row, idx) => [row, String(idx)])
      ),
    [aceptacionSource]
  );
  const conciliacionKeyByRow = useMemo(
    () =>
      new Map<ConciliacionItem, string>(
        conciliacionesSource.map((row, idx) => [row, String(idx)])
      ),
    [conciliacionesSource]
  );

  const filteredPendientes = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return pendientesSource.filter((r) => {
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
  }, [pendientesSource, searchTerm, semaforoFilter]);

  const pendientes = useTableRows(filteredPendientes, pendientesColumns);

  const aceptacion = useTableRows(aceptacionSource, aceptacionColumns);

  const conciliaciones = useTableRows(conciliacionesSource, conciliacionesColumns);

  if (loading || (!data && !error)) {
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
          label="Objeciones aceptadas (pérdida)"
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
            aria-pressed={subTab === "pendiente"}
            onClick={() => setSubTab("pendiente")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              subTab === "pendiente"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            Inventario Pendiente ({formatInt(pendientesSource.length)})
          </button>
          <button
            type="button"
            aria-pressed={subTab === "aceptacion"}
            onClick={() => setSubTab("aceptacion")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              subTab === "aceptacion"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
            }`}
          >
            <ClipboardCheck className="h-3.5 w-3.5" />
            Aceptadas y Levantadas ({formatInt(aceptacionSource.length)})
          </button>
          <button
            type="button"
            aria-pressed={subTab === "conciliacion"}
            onClick={() => setSubTab("conciliacion")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              subTab === "conciliacion"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
            }`}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            Conciliaciones ({formatInt(conciliacionesSource.length)})
          </button>
        </div>

        {subTab === "pendiente" && (
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Buscar factura, glosa o EPS..."
              className="focus-ring-clinical h-8 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-2.5 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
            />
            <select
              aria-label="Filtrar por término de 15 días"
              value={semaforoFilter}
              onChange={(e) => setSemaforoFilter(e.target.value)}
              className="focus-ring-clinical h-8 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-2 text-xs text-[var(--text-primary)] outline-none"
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
          <DataTable
            label="Inventario pendiente"
            table={pendientes}
            onClearTableFilters={
              searchTerm.trim() || semaforoFilter !== "TODOS"
                ? () => { setSearchTerm(""); setSemaforoFilter("TODOS"); }
                : undefined
            }
            onResetFilters={onResetFilters}
          >
            {(item) => (
              <tr key={pendienteKeyByRow.get(item) ?? ""} className="hover:bg-[var(--bg-surface-1)]/60">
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
                  <SemaforoBadge
                    value={item.semaforo_termino}
                    dias={item.dias_habiles_restantes ?? 0}
                  />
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
            )}
          </DataTable>
        </div>
      )}

      {/* Tabla 2: Aceptadas y Levantadas por Centro de Costo */}
      {subTab === "aceptacion" && (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
            <div className="border-b border-[var(--border-subtle)] px-3.5 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
              Aceptacion y Levantamiento por Centro de Costo
            </div>
            <DataTable
              label="Aceptación y levantamiento por centro"
              table={aceptacion}
              onResetFilters={onResetFilters}
            >
              {(cc) => {
                const pctAcep = cc.valor_objetado > 0 ? (cc.valor_aceptado / cc.valor_objetado) * 100 : 0;
                return (
                  <tr key={aceptacionKeyByRow.get(cc) ?? ""} className="hover:bg-[var(--bg-surface-1)]/60">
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
              }}
            </DataTable>
          </div>
        </div>
      )}

      {/* Tabla 3: Conciliaciones */}
      {subTab === "conciliacion" && (
        <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
          <DataTable
            label="Conciliaciones"
            table={conciliaciones}
            onResetFilters={onResetFilters}
          >
            {(c) => (
              <tr key={conciliacionKeyByRow.get(c) ?? ""} className="hover:bg-[var(--bg-surface-1)]/60">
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
            )}
          </DataTable>
        </div>
      )}
    </div>
  );
}
