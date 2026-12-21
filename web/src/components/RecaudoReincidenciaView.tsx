"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Banknote,
  CalendarClock,
  CheckCircle2,
  Coins,
  Plus,
  RefreshCw,
  Repeat,
  Trash2,
} from "lucide-react";
import type {
  CompromisoItem,
  RecaudoReincidenciaResponse,
} from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { KpiCard } from "@/components/ui/KpiCard";
import { DataBarCell } from "@/components/ui/DataBarCell";

interface RecaudoReincidenciaViewProps {
  data: RecaudoReincidenciaResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

type SubTab = "recaudo" | "reincidencia" | "compromisos";

const COMPROMISO_ESTADOS = [
  "PENDIENTE",
  "EN_PROGRESO",
  "CUMPLIDO",
  "VENCIDO",
] as const;

const ESTADO_STYLE: Record<string, string> = {
  PENDIENTE: "border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-300",
  EN_PROGRESO: "border-sky-500/40 bg-sky-500/15 text-sky-700 dark:text-sky-300",
  CUMPLIDO: "border-emerald-500/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  VENCIDO: "border-rose-500/40 bg-rose-500/15 text-rose-700 dark:text-rose-300",
};

export function RecaudoReincidenciaView({
  data,
  loading,
  error,
  onRetry,
}: RecaudoReincidenciaViewProps) {
  const [subTab, setSubTab] = useState<SubTab>("recaudo");
  const [compromisosLocal, setCompromisosLocal] = useState<CompromisoItem[] | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [causal, setCausal] = useState("");
  const [centroCosto, setCentroCosto] = useState("");
  const [responsable, setResponsable] = useState("");
  const [fechaLimite, setFechaLimite] = useState("");
  const [observacion, setObservacion] = useState("");

  const compromisos = compromisosLocal ?? data?.compromisos ?? [];
  const recRes = data?.recaudo?.resumen;

  // Server data changed: drop any locally cached list
  useEffect(() => {
    setCompromisosLocal(null);
    setActionError(null);
  }, [data?.compromisos]);

  const refreshCompromisos = async () => {
    const resp = await fetch("/api/v1/glosas/compromisos", { cache: "no-store" });
    if (!resp.ok) {
      throw new Error(`No se pudo recargar la lista de compromisos (HTTP ${resp.status})`);
    }
    const json = (await resp.json()) as { items: CompromisoItem[] };
    setCompromisosLocal(json.items);
  };

  const handleCreateCompromiso = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSaving(true);
    try {
      const resp = await fetch("/api/v1/glosas/compromisos", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          causal,
          centro_costo: centroCosto,
          responsable,
          fecha_limite: fechaLimite,
          estado: "PENDIENTE",
          observacion,
        }),
      });
      if (!resp.ok) {
        const errJson = (await resp.json().catch(() => ({}))) as { detail?: string };
        throw new Error(errJson.detail || `Error HTTP ${resp.status}`);
      }
      setCausal("");
      setCentroCosto("");
      setResponsable("");
      setFechaLimite("");
      setObservacion("");
      await refreshCompromisos();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Error creando compromiso");
    } finally {
      setSaving(false);
    }
  };

  const readErrorDetail = async (resp: Response, fallback: string): Promise<string> => {
    try {
      const body = (await resp.json()) as { detail?: string | { message?: string } };
      if (typeof body.detail === "string" && body.detail) return body.detail;
      if (body.detail && typeof body.detail === "object" && body.detail.message) {
        return body.detail.message;
      }
    } catch {
      // body is not JSON
    }
    return `${fallback} (HTTP ${resp.status})`;
  };

  const handleEstadoChange = async (id: number, nextEstado: string) => {
    setActionError(null);
    try {
      const resp = await fetch(`/api/v1/glosas/compromisos/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ estado: nextEstado }),
      });
      if (!resp.ok) {
        throw new Error(await readErrorDetail(resp, "No se pudo actualizar el estado"));
      }
      await refreshCompromisos();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "No se pudo actualizar el estado del compromiso"
      );
    }
  };

  const handleDelete = async (id: number) => {
    setActionError(null);
    try {
      const resp = await fetch(`/api/v1/glosas/compromisos/${id}`, {
        method: "DELETE",
      });
      if (!resp.ok) {
        throw new Error(await readErrorDetail(resp, "No se pudo eliminar el compromiso"));
      }
      await refreshCompromisos();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "No se pudo eliminar el compromiso"
      );
    }
  };

  const handlePrefillFromReincidencia = (ccNombre: string, codMotivo: string, nomMotivo: string) => {
    setCentroCosto(ccNombre);
    setCausal(`${codMotivo} - ${nomMotivo}`.slice(0, 140));
    setSubTab("compromisos");
  };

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
            <span>Error consultando Recaudo y Reincidencia: {error}</span>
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

  const pendientesComp = compromisos.filter((c) => c.estado !== "CUMPLIDO").length;

  return (
    <div className="space-y-4">
      {/* KPI Strip Puntos 9 y 10 */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Recaudo Efectivo (Abonos + Traslados)"
          value={recRes?.recaudo_efectivo ?? 0}
          formatter={formatCopCompact}
          subtitle={`Tasa recaudo: ${formatPct(recRes?.tasa_recaudo_pct ?? 0)} sobre ${formatCopCompact(recRes?.valor_facturado ?? 0)}`}
          icon={<Coins className="h-4 w-4 text-emerald-500" />}
          accentTone="emerald"
          exactTooltip={`Suma de abonos a cuotas y traslados o pagos por certificación sobre las facturas objetadas del periodo. Valor exacto: ${formatCop(recRes?.recaudo_efectivo ?? 0)}`}
          critical
        />
        <KpiCard
          label="Recaudo en Caja del Periodo"
          value={recRes?.recaudo_caja_periodo ?? 0}
          formatter={formatCopCompact}
          subtitle={`Abonos acum.: ${formatCopCompact(recRes?.abonos_totales ?? 0)} · Traslados: ${formatCopCompact(recRes?.traslados_pagos ?? 0)}`}
          icon={<Banknote className="h-4 w-4 text-[#188DCC]" />}
          accentTone="blue"
          exactTooltip={`Pagos por recibo de caja ingresados dentro del rango de fechas sobre facturas con glosas del periodo. Valor exacto: ${formatCop(recRes?.recaudo_caja_periodo ?? 0)}`}
        />
        <KpiCard
          label="Saldo Cartera Objetada"
          value={recRes?.saldo_actual ?? 0}
          formatter={formatCopCompact}
          subtitle={`Notas crédito: ${formatCopCompact(recRes?.notas_credito ?? 0)} · ${formatInt(recRes?.total_facturas ?? 0)} fact.`}
          icon={<CalendarClock className="h-4 w-4 text-amber-500" />}
          accentTone="amber"
          exactTooltip={`Saldo pendiente actual de cobro de las facturas que recibieron glosas o devoluciones en el periodo. Valor exacto: ${formatCop(recRes?.saldo_actual ?? 0)}`}
        />
        <KpiCard
          label="Reincidencia y Compromisos"
          value={data?.reincidencia?.length ?? 0}
          formatter={(n: number) => formatInt(Math.round(n))}
          subtitle={`Causales repetidas · ${formatInt(pendientesComp)} compromisos activos`}
          icon={<Repeat className="h-4 w-4 text-rose-500" />}
          accentTone="rose"
          exactTooltip="Combinaciones de Centro de Costo y Causal que se repiten 2 o más veces en el periodo, junto con los planes de acción registrados."
        />
      </div>

      {/* Sub-tabs */}
      <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] p-2">
        <button
          type="button"
          onClick={() => setSubTab("recaudo")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
            subTab === "recaudo"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
          }`}
        >
          <Coins className="h-3.5 w-3.5" />
          Recaudo Efectivo ({formatInt(data?.recaudo?.por_entidad?.length ?? 0)} EPS)
        </button>
        <button
          type="button"
          onClick={() => setSubTab("reincidencia")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
            subTab === "reincidencia"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
          }`}
        >
          <Repeat className="h-3.5 w-3.5" />
          Reincidencia DGH ({formatInt(data?.reincidencia?.length ?? 0)})
        </button>
        <button
          type="button"
          onClick={() => setSubTab("compromisos")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
            subTab === "compromisos"
              ? "bg-[var(--accent-primary)] text-white"
              : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-1)]"
          }`}
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          Planes de Accion y Compromisos ({formatInt(compromisos.length)})
        </button>
      </div>

      {/* SubTab 1: Recaudo Efectivo */}
      {subTab === "recaudo" && (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
            <div className="border-b border-[var(--border-subtle)] px-3.5 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
              Recaudo Efectivo por Entidad Pagadora (CRNCXC / CRNCXCC / CRNCXCCA / CRNMTRASL)
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                  <tr>
                    <th className="px-3 py-2.5">Entidad EPS</th>
                    <th className="px-3 py-2.5 text-right">Facturas</th>
                    <th className="px-3 py-2.5 text-right">Facturado</th>
                    <th className="px-3 py-2.5 text-right">Glosado</th>
                    <th className="px-3 py-2.5 text-right">Caja Periodo</th>
                    <th className="px-3 py-2.5 text-right">Recaudo Efectivo</th>
                    <th className="px-3 py-2.5 text-right">Saldo</th>
                    <th className="px-3 py-2.5">% Recaudo</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {(data?.recaudo?.por_entidad ?? []).length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-[var(--text-muted)]">
                        No hay movimientos de recaudo para facturas objetadas en el periodo.
                      </td>
                    </tr>
                  ) : (
                    data?.recaudo?.por_entidad.map((e) => (
                      <tr key={`${e.nit_entidad}-${e.entidad_eps}`} className="hover:bg-[var(--bg-surface-1)]/60">
                        <td className="px-3 py-2">
                          <div className="font-medium text-[var(--text-primary)]">{e.entidad_eps}</div>
                          <div className="font-mono text-[10px] text-[var(--text-muted)]">{e.nit_entidad}</div>
                        </td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">{formatInt(e.facturas)}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(e.valor_facturado)}>
                          {formatCopCompact(e.valor_facturado)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(e.valor_glosado)}>
                          {formatCopCompact(e.valor_glosado)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums text-[#188DCC]" title={formatCop(e.recaudo_caja_periodo)}>
                          {formatCopCompact(e.recaudo_caja_periodo)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-emerald-600 dark:text-emerald-400" title={formatCop(e.recaudo_efectivo)}>
                          {formatCopCompact(e.recaudo_efectivo)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums" title={formatCop(e.saldo_actual)}>
                          {formatCopCompact(e.saldo_actual)}
                        </td>
                        <td className="px-3 py-2">
                          <DataBarCell percentage={e.tasa_recaudo_pct} />
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {(data?.recaudo?.facturas?.length ?? 0) > 0 && (
            <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
              <div className="border-b border-[var(--border-subtle)] px-3.5 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
                Top Facturas Objetadas con Recaudo Reciente
              </div>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                    <tr>
                      <th className="px-3 py-2.5">Factura</th>
                      <th className="px-3 py-2.5">Entidad EPS</th>
                      <th className="px-3 py-2.5 text-right">Valor Inicial</th>
                      <th className="px-3 py-2.5 text-right">Caja Periodo</th>
                      <th className="px-3 py-2.5 text-right">Abonos Totales</th>
                      <th className="px-3 py-2.5 text-right">Traslados</th>
                      <th className="px-3 py-2.5 text-right">Notas Credito</th>
                      <th className="px-3 py-2.5 text-right">Saldo Actual</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {data?.recaudo?.facturas.map((f) => (
                      <tr key={f.numero_factura} className="hover:bg-[var(--bg-surface-1)]/60">
                        <td className="px-3 py-2 font-mono font-semibold">{f.numero_factura}</td>
                        <td className="px-3 py-2">{f.entidad_eps}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">{formatCopCompact(f.valor_inicial)}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums text-[#188DCC]">{formatCopCompact(f.recaudo_caja_periodo)}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums text-emerald-600 dark:text-emerald-400">{formatCopCompact(f.abonos_totales)}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">{formatCopCompact(f.traslados_pagos)}</td>
                        <td className="px-3 py-2 text-right font-mono tabular-nums">{formatCopCompact(f.notas_credito)}</td>
                        <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums">{formatCopCompact(f.saldo_actual)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* SubTab 2: Reincidencia DGH */}
      {subTab === "reincidencia" && (
        <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
          <div className="border-b border-[var(--border-subtle)] px-3.5 py-2.5 text-xs font-semibold text-[var(--text-primary)]">
            Causales y Centros de Costo Reincidentes (DGH)
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                <tr>
                  <th className="px-3 py-2.5">Centro de Costo</th>
                  <th className="px-3 py-2.5">Causal / Motivo</th>
                  <th className="px-3 py-2.5 text-right">Ocurrencias</th>
                  <th className="px-3 py-2.5 text-right">Facturas</th>
                  <th className="px-3 py-2.5 text-right">Meses</th>
                  <th className="px-3 py-2.5 text-right">Valor Glosado</th>
                  <th className="px-3 py-2.5 text-right">Accion</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {(data?.reincidencia ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-[var(--text-muted)]">
                      No se detectaron causales reincidentes en el periodo seleccionado.
                    </td>
                  </tr>
                ) : (
                  data?.reincidencia.map((r, idx) => (
                    <tr key={`${r.codigo_centro_costo}-${r.codigo_motivo}-${idx}`} className="hover:bg-[var(--bg-surface-1)]/60">
                      <td className="px-3 py-2">
                        <div className="font-medium text-[var(--text-primary)]">{r.nombre_centro_costo}</div>
                        <div className="font-mono text-[10px] text-[var(--text-muted)]">{r.codigo_centro_costo}</div>
                      </td>
                      <td className="px-3 py-2">
                        <span className="mr-1.5 rounded bg-[var(--bg-surface-1)] px-1.5 py-0.5 font-mono text-[10px] font-semibold">
                          {r.codigo_motivo}
                        </span>
                        <span className="text-[var(--text-secondary)]">{r.nombre_motivo}</span>
                      </td>
                      <td className="px-3 py-2 text-right font-mono font-bold tabular-nums text-rose-600 dark:text-rose-400">
                        {formatInt(r.ocurrencias)}
                      </td>
                      <td className="px-3 py-2 text-right font-mono tabular-nums">{formatInt(r.facturas_afectadas)}</td>
                      <td className="px-3 py-2 text-right font-mono tabular-nums">{formatInt(r.meses_con_incidencia)}</td>
                      <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums" title={formatCop(r.valor_glosado)}>
                        {formatCopCompact(r.valor_glosado)}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => handlePrefillFromReincidencia(r.nombre_centro_costo, r.codigo_motivo, r.nombre_motivo)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-default)] px-2.5 py-1 text-[11px] font-semibold text-[var(--accent-primary)] hover:bg-[var(--bg-surface-1)]"
                        >
                          <Plus className="h-3 w-3" />
                          Crear Compromiso
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* SubTab 3: Compromisos y Planes de Accion */}
      {subTab === "compromisos" && (
        <div className="space-y-4">
          <form
            onSubmit={handleCreateCompromiso}
            className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] p-4"
          >
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Nuevo Compromiso / Plan de Accion Preventiva
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <input
                type="text"
                required
                value={causal}
                onChange={(e) => setCausal(e.target.value)}
                placeholder="Causal (ej. FA0602 - Materiales)"
                className="h-9 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
              />
              <input
                type="text"
                required
                value={centroCosto}
                onChange={(e) => setCentroCosto(e.target.value)}
                placeholder="Centro de Costo (ej. CIRUGIA)"
                className="h-9 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
              />
              <input
                type="text"
                required
                value={responsable}
                onChange={(e) => setResponsable(e.target.value)}
                placeholder="Responsable"
                className="h-9 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
              />
              <input
                type="date"
                required
                value={fechaLimite}
                onChange={(e) => setFechaLimite(e.target.value)}
                className="h-9 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
              />
              <button
                type="submit"
                disabled={saving}
                className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-white transition hover:bg-[var(--accent-hover)] disabled:opacity-50"
              >
                <Plus className="h-3.5 w-3.5" />
                {saving ? "Guardando..." : "Registrar Compromiso"}
              </button>
            </div>
            <input
              type="text"
              value={observacion}
              onChange={(e) => setObservacion(e.target.value)}
              placeholder="Accion correctiva / observacion (opcional)"
              className="mt-2.5 h-8 w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-primary)]"
            />
            {formError && (
              <p className="mt-2 text-xs text-rose-500">{formError}</p>
            )}
          </form>

          <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)]">
            {actionError && (
              <p role="alert" className="border-b border-[var(--border-subtle)] px-3.5 py-2 text-xs text-rose-500">
                {actionError}
              </p>
            )}
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface-1)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                  <tr>
                    <th className="px-3 py-2.5">Causal</th>
                    <th className="px-3 py-2.5">Centro de Costo</th>
                    <th className="px-3 py-2.5">Responsable</th>
                    <th className="px-3 py-2.5">Fecha Limite</th>
                    <th className="px-3 py-2.5">Estado</th>
                    <th className="px-3 py-2.5 text-right">Eliminar</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {compromisos.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-[var(--text-muted)]">
                        No hay compromisos registrados aun. Crea uno desde el formulario o desde Reincidencia DGH.
                      </td>
                    </tr>
                  ) : (
                    compromisos.map((c) => (
                      <tr key={c.id} className="hover:bg-[var(--bg-surface-1)]/60">
                        <td className="px-3 py-2">
                          <div className="font-medium text-[var(--text-primary)]">{c.causal}</div>
                          {c.observacion && (
                            <div className="text-[11px] text-[var(--text-muted)]">{c.observacion}</div>
                          )}
                        </td>
                        <td className="px-3 py-2 font-medium">{c.centro_costo}</td>
                        <td className="px-3 py-2">{c.responsable}</td>
                        <td className="px-3 py-2 font-mono tabular-nums">{c.fecha_limite}</td>
                        <td className="px-3 py-2">
                          <select
                            aria-label={`Cambiar estado del compromiso para ${c.causal}`}
                            value={c.estado}
                            onChange={(e) => void handleEstadoChange(c.id, e.target.value)}
                            className={`h-7 rounded-full border px-2.5 text-[11px] font-semibold outline-none ${
                              ESTADO_STYLE[c.estado] || ESTADO_STYLE.PENDIENTE
                            }`}
                          >
                            {COMPROMISO_ESTADOS.map((est) => (
                              <option key={est} value={est}>
                                {est}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="px-3 py-2 text-right">
                          <button
                            type="button"
                            onClick={() => void handleDelete(c.id)}
                            title="Eliminar compromiso"
                            aria-label={`Eliminar compromiso ${c.causal}`}
                            className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-rose-500/15 hover:text-rose-500"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
