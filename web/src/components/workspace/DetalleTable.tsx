"use client";

import React, { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Copy, X } from "lucide-react";
import type { RegistroGlosa } from "@/lib/types";
import { formatCop, formatInt, formatShortDate } from "@/lib/format";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { SeverityChip } from "@/components/ui/SeverityChip";

const MOTIVO_LABELS: Record<string, string> = {
  AU: "Autorizaciones",
  CL: "Calidad",
  CO: "Cobertura",
  DE: "Devoluciones",
  FA: "Facturación",
  SO: "Soportes",
  TA: "Tarifas",
  OT: "Otros",
};

function motivoOf(rec: RegistroGlosa): string {
  return (rec.motivo_general_codigo || "OT").toUpperCase();
}

// State lives in the container (via this hook) so it survives tab switches.
export function useDetalleState(items: RegistroGlosa[], filters: LocalTableFilters) {
  // Unique key per row: its position in the page received from the server.
  // Field-based keys collide when two details share every visible field.
  const keyByRow = useMemo(
    () => new Map<RegistroGlosa, string>(items.map((rec, idx) => [rec, String(idx)])),
    [items]
  );
  const rowKey = (rec: RegistroGlosa): string => keyByRow.get(rec) ?? "";

  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [copiedNotice, setCopiedNotice] = useState(false);

  const [detalleSemaforo, setDetalleSemaforo] = useState("TODOS");
  const [detalleCentro, setDetalleCentro] = useState("TODOS");
  const [detalleMotivo, setDetalleMotivo] = useState("TODOS");
  const [detalleTipoServ, setDetalleTipoServ] = useState("TODOS");

  const detalleCentrosOptions = useMemo(() => {
    const s = new Set<string>();
    for (const r of items) {
      if (r.centro_costo) s.add(r.centro_costo);
    }
    return Array.from(s).sort();
  }, [items]);

  const detalleMotivoOptions = useMemo(() => {
    const s = new Set<string>();
    for (const r of items) s.add(motivoOf(r));
    return Array.from(s)
      .sort()
      .map((code) => ({ code, label: MOTIVO_LABELS[code] || code }));
  }, [items]);

  // A motivo that no longer exists in this page would silently hide every row
  useEffect(() => {
    if (detalleMotivo !== "TODOS" && !detalleMotivoOptions.some((m) => m.code === detalleMotivo)) {
      setDetalleMotivo("TODOS");
    }
  }, [detalleMotivo, detalleMotivoOptions]);

  const detalleFiltered = useMemo(() => {
    return items.filter((r) => {
      if (detalleSemaforo !== "TODOS" && (r.semaforo_termino || "AL_DIA") !== detalleSemaforo) {
        return false;
      }
      if (detalleCentro !== "TODOS" && (r.centro_costo || "") !== detalleCentro) {
        return false;
      }
      if (detalleMotivo !== "TODOS" && motivoOf(r) !== detalleMotivo) {
        return false;
      }
      if (detalleTipoServ !== "TODOS" && (r.tipo_servicio || "Servicio") !== detalleTipoServ) {
        return false;
      }
      return true;
    });
  }, [items, detalleSemaforo, detalleCentro, detalleMotivo, detalleTipoServ]);

  const selectedRecords = useMemo(() => {
    const keySet = new Set(selectedKeys);
    return detalleFiltered.filter((rec) => keySet.has(keyByRow.get(rec) ?? ""));
  }, [detalleFiltered, selectedKeys, keyByRow]);

  // Selection never outlives the data / filters it was made on
  useEffect(() => {
    setSelectedKeys([]);
  }, [
    items,
    detalleSemaforo,
    detalleCentro,
    detalleMotivo,
    detalleTipoServ,
    filters.search,
    filters.estado,
    filters.tipo_servicio,
    filters.motivo_general,
  ]);

  const selectedSum = useMemo(
    () =>
      selectedRecords.reduce(
        (acc, rec) => acc + Number(rec.valor_glosado || 0),
        0
      ),
    [selectedRecords]
  );

  const allVisibleSelected =
    detalleFiltered.length > 0 &&
    detalleFiltered.every((rec) => selectedKeys.includes(rowKey(rec)));

  const toggleAllVisible = () => {
    if (allVisibleSelected) {
      setSelectedKeys([]);
    } else {
      setSelectedKeys(detalleFiltered.map((rec) => rowKey(rec)));
    }
  };

  const toggleRow = (key: string) => {
    setSelectedKeys((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    );
  };

  const handleCopyFacturas = async () => {
    const facturas = Array.from(
      new Set(selectedRecords.map((r) => r.numero_factura).filter(Boolean))
    );
    if (facturas.length === 0) return;
    try {
      await navigator.clipboard.writeText(facturas.join(", "));
      setCopiedNotice(true);
      setTimeout(() => setCopiedNotice(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  return {
    items,
    selectedKeys,
    setSelectedKeys,
    copiedNotice,
    detalleSemaforo,
    setDetalleSemaforo,
    detalleCentro,
    setDetalleCentro,
    detalleMotivo,
    setDetalleMotivo,
    detalleTipoServ,
    setDetalleTipoServ,
    detalleCentrosOptions,
    detalleMotivoOptions,
    detalleFiltered,
    rowKey,
    selectedRecords,
    selectedSum,
    allVisibleSelected,
    toggleAllVisible,
    toggleRow,
    handleCopyFacturas,
  };
}

export type DetalleState = ReturnType<typeof useDetalleState>;

interface DetalleProps {
  state: DetalleState;
}

export function DetalleTable({ state }: DetalleProps) {
  const {
    items,
    selectedKeys,
    detalleSemaforo,
    setDetalleSemaforo,
    detalleCentro,
    setDetalleCentro,
    detalleMotivo,
    setDetalleMotivo,
    detalleTipoServ,
    setDetalleTipoServ,
    detalleCentrosOptions,
    detalleMotivoOptions,
    detalleFiltered,
    rowKey,
    allVisibleSelected,
    toggleAllVisible,
    toggleRow,
  } = state;

  return (
    <div>
      {/* Column Filters Toolbar for Informe de Glosas */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filtrar por término 15 días"
            value={detalleSemaforo}
            onChange={(e) => setDetalleSemaforo(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Término: Todos</option>
            <option value="VENCIDA">Vencidas</option>
            <option value="PROXIMA_A_VENCER">Por vencer</option>
            <option value="AL_DIA">Al día</option>
          </select>

          <select
            aria-label="Filtrar por Centro de Costo"
            value={detalleCentro}
            onChange={(e) => setDetalleCentro(e.target.value)}
            className="focus-ring-clinical h-7 max-w-[200px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Centro: Todos</option>
            {detalleCentrosOptions.map((cc) => (
              <option key={cc} value={cc}>
                {cc}
              </option>
            ))}
          </select>

          <select
            aria-label="Filtrar por Motivo"
            value={detalleMotivo}
            onChange={(e) => setDetalleMotivo(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Motivo: Todos</option>
            {detalleMotivoOptions.map((m) => (
              <option key={m.code} value={m.code}>
                {m.code} · {m.label}
              </option>
            ))}
          </select>

          <select
            aria-label="Filtrar por Tipo de Servicio"
            value={detalleTipoServ}
            onChange={(e) => setDetalleTipoServ(e.target.value)}
            className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
          >
            <option value="TODOS">Tipo: Todos</option>
            <option value="Medicamento">Medicamento</option>
            <option value="Insumo">Insumo</option>
            <option value="Procedimiento">Procedimiento</option>
            <option value="Estancia">Estancia</option>
            <option value="Consulta">Consulta</option>
            <option value="Servicio">Servicio</option>
          </select>

          {(detalleSemaforo !== "TODOS" ||
            detalleCentro !== "TODOS" ||
            detalleMotivo !== "TODOS" ||
            detalleTipoServ !== "TODOS") && (
            <button
              type="button"
              onClick={() => {
                setDetalleSemaforo("TODOS");
                setDetalleCentro("TODOS");
                setDetalleMotivo("TODOS");
                setDetalleTipoServ("TODOS");
              }}
              className="h-7 rounded-lg px-2 text-[11px] font-medium text-[var(--accent-primary)] hover:bg-[var(--accent-soft)]"
            >
              Limpiar columnas
            </button>
          )}
        </div>

        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          {formatInt(detalleFiltered.length)} de {formatInt(items.length)} en página
        </span>
      </div>

      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
          <tr className="border-b border-[var(--border-subtle)]">
            <th className="w-10 px-3 py-2.5 text-center">
              <button
                type="button"
                onClick={toggleAllVisible}
                aria-label="Seleccionar todos"
                className={`focus-ring-clinical inline-flex h-4 w-4 items-center justify-center rounded border transition ${
                  allVisibleSelected
                    ? "border-[#188DCC] bg-[#188DCC] text-white"
                    : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
                }`}
              >
                {allVisibleSelected && <Check className="h-3 w-3" />}
              </button>
            </th>
            <th className="px-3.5 py-2.5">N. Glosa / Ref</th>
            <th className="px-3.5 py-2.5">Factura</th>
            <th className="px-3.5 py-2.5">Entidad / NIT</th>
            <th className="px-3.5 py-2.5">Servicio / Cod</th>
            <th className="px-3.5 py-2.5">Centro Costo</th>
            <th className="px-3.5 py-2.5">Estado / Termino</th>
            <th className="px-3.5 py-2.5">F. Glosa</th>
            <th className="px-3.5 py-2.5 text-right">Valor Glosado</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--border-subtle)]">
          {detalleFiltered.length === 0 ? (
            <tr>
              <td colSpan={9} className="px-4 py-14 text-center text-[var(--text-muted)]">
                No se encontraron registros con los filtros actuales.
              </td>
            </tr>
          ) : (
            detalleFiltered.map((rec) => {
              const key = rowKey(rec);
              const isSelected = selectedKeys.includes(key);
              return (
                <tr
                  key={key}
                  className={`transition-colors ${
                    isSelected
                      ? "bg-[var(--accent-soft)]/70"
                      : "hover:bg-[var(--bg-surface-1)]/60"
                  }`}
                >
                  <td className="px-3 py-2.5 text-center">
                    <button
                      type="button"
                      onClick={() => toggleRow(key)}
                      aria-label={`Seleccionar glosa ${rec.id_glosa}`}
                      className={`focus-ring-clinical inline-flex h-4 w-4 items-center justify-center rounded border transition ${
                        isSelected
                          ? "border-[#188DCC] bg-[#188DCC] text-white"
                          : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
                      }`}
                    >
                      {isSelected && <Check className="h-3 w-3" />}
                    </button>
                  </td>
                  <td className="px-3.5 py-2.5">
                    <span className="font-mono font-semibold text-[var(--text-primary)]">
                      {rec.id_glosa || "-"}
                    </span>
                    {rec.referencia_glosa_eps && (
                      <p className="font-mono text-[10px] text-[var(--text-muted)]">
                        {rec.referencia_glosa_eps}
                      </p>
                    )}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <span className="font-mono font-semibold text-[#188DCC]">
                      {rec.numero_factura || "-"}
                    </span>
                    <p className="font-mono text-[10px] text-[var(--text-muted)]">
                      {rec.dias_factura_glosa !== ""
                        ? `${rec.dias_factura_glosa}d dif.`
                        : "-"}
                    </p>
                  </td>
                  <td className="px-3.5 py-2.5">
                    <p
                      title={rec.entidad_eps}
                      className="max-w-[180px] truncate font-medium text-[var(--text-primary)]"
                    >
                      {rec.entidad_eps}
                    </p>
                    <p className="font-mono text-[10px] text-[var(--text-muted)]">
                      {rec.nit_entidad || "S/N"} · {rec.codigo_glosa}
                    </p>
                  </td>
                  <td className="px-3.5 py-2.5">
                    <div className="flex items-center gap-1.5">
                      <SeverityChip
                        variant="tipo"
                        value={rec.tipo_servicio || "Servicio"}
                      />
                      <span
                        title={rec.servicio_glosado || "-"}
                        className="max-w-[200px] truncate font-medium text-[var(--text-secondary)]"
                      >
                        {rec.servicio_glosado || "-"}
                      </span>
                    </div>
                    <p className="mt-0.5 font-mono text-[10px] text-[var(--text-muted)]">
                      Cod: {rec.codigo_servicio || "-"}
                      {rec.tipo_servicio === "Medicamento" && rec.codigo_cum
                        ? ` · CUM ${rec.codigo_cum}`
                        : ""}
                      {rec.tipo_servicio === "Medicamento" && rec.codigo_ium
                        ? ` · IUM ${rec.codigo_ium}`
                        : ""}
                    </p>
                  </td>
                  <td className="px-3.5 py-2.5 text-[var(--text-secondary)]">
                    <p title={rec.centro_costo || "-"} className="max-w-[140px] truncate">
                      {rec.centro_costo || "-"}
                    </p>
                  </td>
                  <td className="px-3.5 py-2.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <SeverityChip
                        variant="estado"
                        value={rec.tipo_objecion || rec.estado_glosa || "-"}
                      />
                      {rec.semaforo_termino && (
                        <span
                          title={
                            rec.fecha_vencimiento
                              ? `Vence: ${rec.fecha_vencimiento} (15 dias habiles)`
                              : undefined
                          }
                          className={`inline-flex items-center rounded-[6px] px-2.5 py-0.5 text-[11px] font-semibold ${
                            rec.semaforo_termino === "VENCIDA"
                              ? "bg-[#FEE2E2]/80 text-[#DC2626] dark:bg-rose-950/60 dark:text-rose-300"
                              : rec.semaforo_termino === "PROXIMA_A_VENCER"
                              ? "bg-[#FEF3C7]/75 text-[#B45309] dark:bg-amber-950/60 dark:text-amber-300"
                              : "bg-[#ECFDF5] text-[#15803D] dark:bg-emerald-950/60 dark:text-emerald-300"
                          }`}
                        >
                          {rec.semaforo_termino === "VENCIDA"
                            ? `Vencida (${Math.abs(rec.dias_habiles_restantes ?? 0)}d)`
                            : rec.semaforo_termino === "PROXIMA_A_VENCER"
                            ? `Por vencer (${rec.dias_habiles_restantes ?? 0}d)`
                            : `Al dia (${rec.dias_habiles_restantes ?? 15}d)`}
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 font-mono tabular-nums text-[var(--text-muted)]">
                    {formatShortDate(rec.fecha_glosa)}
                  </td>
                  <td
                    title={formatCop(rec.valor_glosado)}
                    className="px-3.5 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]"
                  >
                    {formatCop(rec.valor_glosado)}
                  </td>
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}

interface SelectionBarProps {
  activeTab: string;
  state: DetalleState;
}

export function DetalleSelectionBar({ activeTab, state }: SelectionBarProps) {
  const { selectedRecords, selectedSum, copiedNotice, handleCopyFacturas, setSelectedKeys } =
    state;
  return (
    <AnimatePresence>
      {activeTab === "detalle" && selectedRecords.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 8 }}
          transition={{ duration: 0.16 }}
          style={{ boxShadow: "var(--shadow-popover)" }}
          className="pointer-events-auto absolute bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-3 rounded-xl border border-[#188DCC] bg-[var(--bg-surface-elevated)] px-4 py-2 text-xs"
        >
          <span className="font-semibold text-[var(--text-primary)]">
            {selectedRecords.length} seleccionadas
          </span>
          <span className="h-4 w-px bg-[var(--border-default)]" />
          <span className="font-mono font-semibold text-[#188DCC]">
            {formatCop(selectedSum)}
          </span>
          <button
            type="button"
            onClick={() => void handleCopyFacturas()}
            className="focus-ring-clinical inline-flex items-center gap-1 rounded-lg border border-[var(--border-default)] bg-[var(--accent-soft)] px-2.5 py-1 font-medium text-[#188DCC] hover:bg-[#188DCC] hover:text-white"
          >
            <Copy className="h-3 w-3" />
            {copiedNotice ? "Copiado" : "Copiar facturas"}
          </button>
          <button
            type="button"
            onClick={() => setSelectedKeys([])}
            aria-label="Limpiar seleccion"
            className="focus-ring-clinical rounded-lg p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
