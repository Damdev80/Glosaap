"use client";

import React, { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { CalendarRange, Check, Copy, PieChart as PieIcon, Table2, X } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart as RechartsPieChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { GlosasReportResponse, RegistroGlosa } from "@/lib/types";
import {
  formatCop,
  formatCopCompact,
  formatInt,
  formatPct,
  formatShortDate,
} from "@/lib/format";
import { MOTIVO_HEX } from "@/lib/badges";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { SeverityChip } from "@/components/ui/SeverityChip";
import { DataBarCell } from "@/components/ui/DataBarCell";

export type ReportTableTab =
  | "detalle"
  | "servicios"
  | "centros"
  | "diferencias"
  | "motivos"
  | "conceptos"
  | "facturadores";

interface DataWorkspaceTableProps {
  report: GlosasReportResponse;
  activeTab: ReportTableTab;
  filters: LocalTableFilters;
  onQuickPeriodicity?: (periodicity: string) => void;
}

function rowKey(rec: RegistroGlosa): string {
  return [
    rec.id_glosa,
    rec.numero_factura,
    rec.codigo_servicio,
    rec.codigo_glosa,
    rec.referencia_glosa_eps,
    rec.fecha_glosa,
    rec.valor_glosado,
  ].join("|");
}

export function DataWorkspaceTable({
  report,
  activeTab,
  filters,
  onQuickPeriodicity,
}: DataWorkspaceTableProps) {
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [copiedNotice, setCopiedNotice] = useState(false);
  const [motivosView, setMotivosView] = useState<"tabla" | "torta">("tabla");

  // Column filters per table
  const [detalleSemaforo, setDetalleSemaforo] = useState("TODOS");
  const [detalleCentro, setDetalleCentro] = useState("TODOS");
  const [detalleMotivo, setDetalleMotivo] = useState("TODOS");
  const [detalleTipoServ, setDetalleTipoServ] = useState("TODOS");

  const [servicioTipo, setServicioTipo] = useState("TODOS");
  const [servicioSoloCum, setServicioSoloCum] = useState(false);
  const [servicioSort, setServicioSort] = useState<"valor" | "glosas" | "facturas" | "nombre">("valor");

  const [motivoCatFilter, setMotivoCatFilter] = useState("TODOS");

  const [conceptoClase, setConceptoClase] = useState("TODOS");
  const [conceptoMotivo, setConceptoMotivo] = useState("TODOS");
  const [conceptoSort, setConceptoSort] = useState<"valor" | "glosas">("valor");

  const [facturadorSearch, setFacturadorSearch] = useState("");
  const [facturadorSort, setFacturadorSort] = useState<"valor" | "items" | "facturas">("valor");

  const searchLower = filters.search.trim().toLowerCase();
  const { items } = report.registros_page;

  const detalleCentrosOptions = useMemo(() => {
    const s = new Set<string>();
    for (const r of items) {
      if (r.centro_costo) s.add(r.centro_costo);
    }
    return Array.from(s).sort();
  }, [items]);

  const detalleFiltered = useMemo(() => {
    return items.filter((r) => {
      if (detalleSemaforo !== "TODOS" && (r.semaforo_termino || "AL_DIA") !== detalleSemaforo) {
        return false;
      }
      if (detalleCentro !== "TODOS" && (r.centro_costo || "") !== detalleCentro) {
        return false;
      }
      if (detalleMotivo !== "TODOS" && !(r.codigo_glosa || "").toUpperCase().startsWith(detalleMotivo)) {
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
    return detalleFiltered.filter((rec) => keySet.has(rowKey(rec)));
  }, [detalleFiltered, selectedKeys]);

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

  const serviciosFiltered = useMemo(() => {
    const base = report.resumen_por_servicio.filter((row) => {
      const effectiveTipo = servicioTipo !== "TODOS" ? servicioTipo : filters.tipo_servicio;
      if (
        effectiveTipo !== "TODOS" &&
        row.tipo_servicio.toLowerCase() !== effectiveTipo.toLowerCase()
      ) {
        return false;
      }
      if (servicioSoloCum && !row.codigo_cum && !row.codigo_ium) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_servicio} ${row.servicio_glosado} ${row.tipo_servicio} ${row.codigo_cum} ${row.codigo_ium}`
        .toLowerCase()
        .includes(searchLower);
    });
    return [...base].sort((a, b) => {
      if (servicioSort === "glosas") return b.cantidad_glosas - a.cantidad_glosas;
      if (servicioSort === "facturas") return b.facturas_afectadas - a.facturas_afectadas;
      if (servicioSort === "nombre") return a.servicio_glosado.localeCompare(b.servicio_glosado);
      return b.total_valor_glosado - a.total_valor_glosado;
    });
  }, [report.resumen_por_servicio, filters.tipo_servicio, servicioTipo, servicioSoloCum, servicioSort, searchLower]);

  const motivosFiltered = useMemo(() => {
    return report.resumen_top_motivos.filter((row) => {
      if (
        filters.motivo_general !== "TODOS" &&
        row.codigo_motivo.toUpperCase() !== filters.motivo_general.toUpperCase()
      ) {
        return false;
      }
      if (
        motivoCatFilter !== "TODOS" &&
        (row.categoria_causal || "Administrativa") !== motivoCatFilter
      ) {
        return false;
      }
      if (!searchLower) return true;
      return `${row.codigo_motivo} ${row.motivo_general}`
        .toLowerCase()
        .includes(searchLower);
    });
  }, [report.resumen_top_motivos, filters.motivo_general, motivoCatFilter, searchLower]);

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

  const serviciosFiltersActive =
    servicioTipo !== "TODOS" ||
    servicioSoloCum ||
    filters.tipo_servicio !== "TODOS" ||
    searchLower !== "";
  const motivosFiltersActive =
    motivoCatFilter !== "TODOS" ||
    filters.motivo_general !== "TODOS" ||
    searchLower !== "";
  const conceptosFiltersActive =
    conceptoClase !== "TODOS" || conceptoMotivo !== "TODOS" || searchLower !== "";
  const facturadoresFiltersActive = facturadorSearch.trim() !== "" || searchLower !== "";
  const NO_SUM = "—";

  return (
    <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]">
      <div className="flex-1 overflow-auto">
        {activeTab === "detalle" && (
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
                  <option value="CL">CL · Calidad</option>
                  <option value="SO">SO · Soportes</option>
                  <option value="TA">TA · Tarifas</option>
                  <option value="AU">AU · Autorizaciones</option>
                  <option value="FA">FA · Facturación</option>
                  <option value="CO">CO · Cobertura</option>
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
        )}

        {activeTab === "servicios" && (
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Filtrar por tipo de servicio"
                  value={servicioTipo}
                  onChange={(e) => setServicioTipo(e.target.value)}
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

                <button
                  type="button"
                  onClick={() => setServicioSoloCum((p) => !p)}
                  className={`focus-ring-clinical h-7 rounded-full border px-2.5 text-[11px] font-medium transition-colors ${
                    servicioSoloCum
                      ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                      : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  Solo con CUM / IUM
                </button>

                <select
                  aria-label="Ordenar servicios"
                  value={servicioSort}
                  onChange={(e) => setServicioSort(e.target.value as "valor" | "glosas" | "facturas" | "nombre")}
                  className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
                >
                  <option value="valor">Orden: Valor Glosado ↓</option>
                  <option value="glosas">Orden: Glosas ↓</option>
                  <option value="facturas">Orden: Facturas ↓</option>
                  <option value="nombre">Orden: Nombre A-Z</option>
                </select>
              </div>
              <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
                {formatInt(serviciosFiltered.length)} servicios
              </span>
            </div>

            <table className="w-full border-collapse text-left text-xs">
              <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
                <tr className="border-b border-[var(--border-subtle)]">
                  <th className="px-4 py-2.5">Código</th>
                  <th className="px-4 py-2.5">Servicio Glosado</th>
                  <th className="px-4 py-2.5">Tipo</th>
                  <th className="px-4 py-2.5">CUM / IUM</th>
                  <th className="px-4 py-2.5 text-right">Glosas</th>
                  <th className="px-4 py-2.5 text-right">Facturas</th>
                  <th className="px-4 py-2.5 text-right">Total Glosado</th>
                  <th className="px-4 py-2.5">Participación</th>
                </tr>
              </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {serviciosFiltered.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-12 text-center text-[var(--text-muted)]">
                    Sin servicios que coincidan con el filtro actual.
                  </td>
                </tr>
              ) : (
                serviciosFiltered.map((row, idx) => (
                  <tr
                    key={`${row.codigo_servicio}-${row.servicio_glosado}-${idx}`}
                    className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                  >
                    <td className="px-4 py-2.5 font-mono text-[var(--text-muted)]">
                      {row.codigo_servicio || "-"}
                    </td>
                    <td
                      title={row.servicio_glosado}
                      className="max-w-[260px] truncate px-4 py-2.5 font-medium text-[var(--text-primary)]"
                    >
                      {row.servicio_glosado}
                    </td>
                    <td className="px-4 py-2.5">
                      <SeverityChip variant="tipo" value={row.tipo_servicio} />
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-[var(--text-muted)]">
                      {row.codigo_cum || row.codigo_ium
                        ? [row.codigo_cum, row.codigo_ium].filter(Boolean).join(" / ")
                        : "-"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(row.cantidad_glosas)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {formatInt(row.facturas_afectadas)}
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
                ))
              )}
            </tbody>
            {serviciosFiltered.length > 0 && (
              <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
                <tr>
                  <td colSpan={4} className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                    Total ({serviciosFiltered.length} servicios)
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(serviciosFiltered.reduce((a, r) => a + r.cantidad_glosas, 0))}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    {NO_SUM}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                    {formatCopCompact(serviciosFiltered.reduce((a, r) => a + r.total_valor_glosado, 0))}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                    {serviciosFiltersActive
                      ? NO_SUM
                      : formatPct(serviciosFiltered.reduce((a, r) => a + r.participacion_pct, 0))}
                  </td>
                </tr>
              </tfoot>
            )}
          </table>
          </div>
        )}

        {activeTab === "diferencias" && (
          <div className="space-y-4 p-4">
            {/* Summary KPI Strip */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Meses Comparados
                </p>
                <p className="mt-1.5 font-mono text-2xl font-bold tabular-nums text-[var(--text-primary)]">
                  {report.diferencias_mensuales_resumen.total_meses}
                </p>
                <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                  {report.meta.fecha_desde} .. {report.meta.fecha_hasta}
                </p>
              </div>
              <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Mes Mayor Glosa
                </p>
                <p className="mt-1.5 text-sm font-semibold text-rose-600 dark:text-rose-400">
                  {report.diferencias_mensuales_resumen.mes_mayor_glosa || "-"}
                </p>
                <p className="font-mono text-xs font-semibold tabular-nums text-[var(--text-primary)]">
                  {formatCop(report.diferencias_mensuales_resumen.mes_mayor_valor)}
                </p>
              </div>
              <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Mes Menor Glosa
                </p>
                <p className="mt-1.5 text-sm font-semibold text-emerald-600 dark:text-emerald-400">
                  {report.diferencias_mensuales_resumen.mes_menor_glosa || "-"}
                </p>
                <p className="font-mono text-xs font-semibold tabular-nums text-[var(--text-primary)]">
                  {formatCop(report.diferencias_mensuales_resumen.mes_menor_valor)}
                </p>
              </div>
              <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-1)]/60 p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Variación 1er vs. Último Mes
                </p>
                <p
                  className={`mt-1.5 font-mono text-sm font-bold tabular-nums ${
                    report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0
                      ? "text-rose-600 dark:text-rose-400"
                      : report.diferencias_mensuales_resumen.dif_primero_ultimo_valor < 0
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-[var(--text-primary)]"
                  }`}
                >
                  {report.diferencias_mensuales_resumen.dif_primero_ultimo_valor > 0 ? "+" : ""}
                  {formatCop(report.diferencias_mensuales_resumen.dif_primero_ultimo_valor)}
                </p>
                <p className="mt-0.5 font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
                  {report.diferencias_mensuales_resumen.var_primero_ultimo_pct > 0 ? "+" : ""}
                  {formatPct(report.diferencias_mensuales_resumen.var_primero_ultimo_pct)} en el periodo
                </p>
              </div>
            </div>

            {/* Prompt to switch to Trimestral/Semestral when only 1 month is loaded */}
            {!report.diferencias_mensuales_resumen.es_multimes && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)]/60 px-4 py-3 text-xs">
                <div className="flex items-center gap-2 text-[var(--text-primary)]">
                  <CalendarRange className="h-4 w-4 text-[var(--accent-primary)]" />
                  <span>
                    El corte actual solo incluye{" "}
                    <strong>{report.diferencias_mensuales_resumen.total_meses}</strong> mes.
                    Cambia a <strong>Trimestral</strong> o <strong>Semestral</strong> para
                    comparar la evolución entre varios meses:
                  </span>
                </div>
                {onQuickPeriodicity && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onQuickPeriodicity("TRIMESTRAL")}
                      className="focus-ring-clinical rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--accent-primary)] hover:border-[var(--accent-primary)]"
                    >
                      Trimestral (90 días)
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickPeriodicity("SEMESTRAL")}
                      className="focus-ring-clinical rounded-lg bg-[var(--accent-primary)] px-3 py-1.5 text-xs font-medium text-white hover:bg-[var(--accent-hover)]"
                    >
                      Semestral (180 días)
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Monthly Bar Chart in COP */}
            {report.diferencias_mensuales.length > 0 && (
              <div className="rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-3.5">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                    Evolución Mensual
                  </span>
                </div>
                <div className="h-[200px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={report.diferencias_mensuales}
                      margin={{ top: 12, right: 16, left: 8, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border-subtle)" />
                      <XAxis
                        dataKey="mes_label"
                        tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        domain={[0, (dataMax: number) => Math.ceil(dataMax * 1.15)]}
                        tickFormatter={(v) => formatCopCompact(Number(v))}
                        tick={{ fill: "var(--text-muted)", fontSize: 10 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <RechartsTooltip
                        formatter={(val: unknown) => [formatCop(Number(val)), "Total Glosado"]}
                        labelFormatter={(label) => `${String(label)}`}
                      />
                      <Bar
                        dataKey="total_valor_glosado"
                        barSize={38}
                        radius={[6, 6, 0, 0]}
                        fill="var(--accent-primary)"
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {/* Month-over-Month Comparison Table */}
            <div className="overflow-x-auto rounded-[11px] border border-[var(--border-default)]">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
                  <tr className="border-b border-[var(--border-subtle)]">
                    <th className="px-4 py-2.5">Mes</th>
                    <th className="px-4 py-2.5 text-right">Glosas (Dif.)</th>
                    <th className="px-4 py-2.5 text-right">Facturas</th>
                    <th className="px-4 py-2.5 text-right">Total Glosado</th>
                    <th className="px-4 py-2.5 text-right">Diferencia vs. Mes Ant.</th>
                    <th className="px-4 py-2.5 text-right">Var. %</th>
                    <th className="px-4 py-2.5">Motivo Líder</th>
                    <th className="px-4 py-2.5">EPS Líder</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {report.diferencias_mensuales.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-10 text-center text-[var(--text-muted)]">
                        Sin registros en el periodo para calcular diferencias mensuales.
                      </td>
                    </tr>
                  ) : (
                    report.diferencias_mensuales.map((row) => {
                      const isFirst = row.dif_valor_glosado === null;
                      const valUp = (row.dif_valor_glosado || 0) > 0;
                      const valDown = (row.dif_valor_glosado || 0) < 0;
                      return (
                        <tr
                          key={row.mes}
                          className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                        >
                          <td className="px-4 py-2.5 font-semibold text-[var(--text-primary)]">
                            {row.mes_label}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            <span className="font-semibold text-[var(--text-primary)]">
                              {formatInt(row.cantidad_glosas)}
                            </span>
                            {row.dif_glosas !== null && (
                              <span
                                className={`ml-1.5 text-[10px] font-medium ${
                                  row.dif_glosas > 0
                                    ? "text-rose-600 dark:text-rose-400"
                                    : row.dif_glosas < 0
                                    ? "text-emerald-600 dark:text-emerald-400"
                                    : "text-[var(--text-muted)]"
                                }`}
                              >
                                ({row.dif_glosas > 0 ? `+${formatInt(row.dif_glosas)}` : formatInt(row.dif_glosas)})
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {formatInt(row.facturas_afectadas)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]">
                            {formatCop(row.total_valor_glosado)}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                            {isFirst ? (
                              <span className="rounded-full bg-[var(--accent-soft)] px-2 py-0.5 text-[10px] font-semibold text-[var(--accent-primary)]">
                                Mes base
                              </span>
                            ) : (
                              <span
                                className={`inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                                  valUp
                                    ? "border-rose-200 bg-[#FEF2F2] text-[#DC2626] dark:border-rose-500/40 dark:bg-rose-950/60 dark:text-rose-300"
                                    : valDown
                                    ? "border-emerald-200 bg-[#ECFDF5] text-[#059669] dark:border-emerald-500/40 dark:bg-emerald-950/60 dark:text-emerald-300"
                                    : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)]"
                                }`}
                              >
                                {valUp ? "+" : ""}
                                {formatCop(row.dif_valor_glosado || 0)}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-medium tabular-nums">
                            {row.variacion_valor_pct === null ? (
                              <span className="text-[var(--text-muted)]">—</span>
                            ) : (
                              <span
                                className={
                                  valUp
                                    ? "text-[#DC2626] dark:text-rose-400"
                                    : valDown
                                    ? "text-[#059669] dark:text-emerald-400"
                                    : "text-[var(--text-muted)]"
                                }
                              >
                                {row.variacion_valor_pct > 0 ? "+" : ""}
                                {formatPct(row.variacion_valor_pct)}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5">
                            <SeverityChip variant="motivo" value={row.top_motivo_codigo} />
                          </td>
                          <td
                            title={row.top_entidad}
                            className="max-w-[180px] truncate px-4 py-2.5 font-medium text-[var(--text-secondary)]"
                          >
                            {row.top_entidad}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
                {report.diferencias_mensuales.length > 0 && (
                  <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
                    <tr>
                      <td className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                        Total Periodo
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(report.kpis.total_glosas)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(report.kpis.total_facturas)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                        {formatCop(report.kpis.valor_total_glosado)}
                      </td>
                      <td colSpan={4} className="px-4 py-2.5 font-mono text-[11px] font-normal text-[var(--text-muted)]">
                        {report.meta.fecha_desde} .. {report.meta.fecha_hasta}
                      </td>
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
          </div>
        )}

        {activeTab === "motivos" && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] px-4 py-2.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="text-xs font-semibold text-[var(--text-primary)]">
                  Top Motivos Generales ({motivosFiltered.length})
                </span>
                <select
                  aria-label="Filtrar por categoría causal"
                  value={motivoCatFilter}
                  onChange={(e) => setMotivoCatFilter(e.target.value)}
                  className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
                >
                  <option value="TODOS">Categoría: Todas</option>
                  <option value="Asistencial">Asistencial</option>
                  <option value="Contractual">Contractual</option>
                  <option value="Administrativa">Administrativa</option>
                </select>
              </div>
              <div className="inline-flex rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] p-0.5">
                <button
                  type="button"
                  onClick={() => setMotivosView("tabla")}
                  className={`focus-ring-clinical inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    motivosView === "tabla"
                      ? "bg-[var(--accent-primary)] text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Tabla</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMotivosView("torta")}
                  className={`focus-ring-clinical inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    motivosView === "torta"
                      ? "bg-[var(--accent-primary)] text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <PieIcon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Gráfico de torta</span>
                </button>
              </div>
            </div>

            {motivosView === "torta" ? (
              <div className="grid grid-cols-1 items-center gap-6 p-4 lg:grid-cols-12">
                <div className="h-[300px] w-full lg:col-span-6">
                  {motivosFiltered.length === 0 ? (
                    <div className="flex h-full items-center justify-center text-xs text-[var(--text-muted)]">
                      Sin datos para graficar
                    </div>
                  ) : (
                    <ResponsiveContainer width="100%" height="100%">
                      <RechartsPieChart>
                        <Pie
                          data={motivosFiltered}
                          dataKey="total_valor_glosado"
                          nameKey="motivo_general"
                          cx="50%"
                          cy="50%"
                          innerRadius={68}
                          outerRadius={112}
                          paddingAngle={2}
                        >
                          {motivosFiltered.map((entry) => (
                            <Cell
                              key={entry.codigo_motivo}
                              fill={MOTIVO_HEX[entry.codigo_motivo] || MOTIVO_HEX.OT}
                            />
                          ))}
                        </Pie>
                        <RechartsTooltip
                          formatter={(val: unknown, _name: unknown, item: { payload?: { codigo_motivo?: string; participacion_pct?: number } }) => [
                            `${formatCop(Number(val))} (${formatPct(item?.payload?.participacion_pct ?? 0)})`,
                            item?.payload?.codigo_motivo || "Motivo",
                          ]}
                        />
                      </RechartsPieChart>
                    </ResponsiveContainer>
                  )}
                </div>

                <div className="space-y-2 lg:col-span-6">
                  {motivosFiltered.map((row) => {
                    const color = MOTIVO_HEX[row.codigo_motivo] || MOTIVO_HEX.OT;
                    return (
                      <div
                        key={row.codigo_motivo}
                        className="flex items-center justify-between gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface-1)]/60 px-3 py-2 text-xs"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <span
                            className="h-3 w-3 shrink-0 rounded-full"
                            style={{ backgroundColor: color }}
                            aria-hidden="true"
                          />
                          <span className="font-mono font-bold text-[var(--text-primary)]">
                            {row.codigo_motivo}
                          </span>
                          <span className="truncate font-medium text-[var(--text-secondary)]">
                            {row.motivo_general}
                          </span>
                          <span className="hidden rounded bg-[var(--bg-surface-elevated)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)] sm:inline">
                            {row.categoria_causal || "Administrativa"}
                          </span>
                        </div>
                        <div className="flex shrink-0 items-center gap-3 font-mono tabular-nums">
                          <span
                            title={formatCop(row.total_valor_glosado)}
                            className="font-semibold text-[var(--text-primary)]"
                          >
                            {formatCopCompact(row.total_valor_glosado)}
                          </span>
                          <span className="w-12 text-right font-semibold text-[var(--accent-primary)]">
                            {formatPct(row.participacion_pct)}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <table className="w-full border-collapse text-left text-xs">
                <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-medium text-[var(--text-muted)]">
                  <tr className="border-b border-[var(--border-subtle)]">
                    <th className="px-4 py-2.5">Código</th>
                    <th className="px-4 py-2.5">Motivo General</th>
                    <th className="px-4 py-2.5">Categoría Causal</th>
                    <th className="px-4 py-2.5 text-right">Glosas</th>
                    <th className="px-4 py-2.5 text-right">Facturas</th>
                    <th className="px-4 py-2.5 text-right">Total Glosado</th>
                    <th className="px-4 py-2.5">Participación</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {motivosFiltered.map((row) => (
                    <tr
                      key={row.codigo_motivo}
                      className="transition-colors hover:bg-[var(--bg-surface-1)]/60"
                    >
                      <td className="px-4 py-2.5">
                        <SeverityChip variant="motivo" value={row.codigo_motivo} />
                      </td>
                      <td className="px-4 py-2.5 font-medium text-[var(--text-primary)]">
                        {row.motivo_general}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-[var(--text-secondary)]">
                        {row.categoria_causal || "Administrativa"}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(row.cantidad_glosas)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(row.facturas_afectadas)}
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
                {motivosFiltered.length > 0 && (
                  <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
                    <tr>
                      <td colSpan={3} className="px-4 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                        Total ({motivosFiltered.length} motivos)
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {formatInt(motivosFiltered.reduce((a, r) => a + r.cantidad_glosas, 0))}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                        {NO_SUM}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]">
                        {formatCopCompact(motivosFiltered.reduce((a, r) => a + r.total_valor_glosado, 0))}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                        {motivosFiltersActive
                          ? NO_SUM
                          : formatPct(motivosFiltered.reduce((a, r) => a + r.participacion_pct, 0))}
                      </td>
                    </tr>
                  </tfoot>
                )}
              </table>
            )}
          </div>
        )}

        {activeTab === "conceptos" && (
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
                  onChange={(e) => setConceptoSort(e.target.value as "valor" | "glosas")}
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
        )}

        {activeTab === "facturadores" && (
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
                  onChange={(e) => setFacturadorSort(e.target.value as "valor" | "items" | "facturas")}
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
        )}
      </div>

      {/* Floating Bottom Selection Bar */}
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
    </div>
  );
}
