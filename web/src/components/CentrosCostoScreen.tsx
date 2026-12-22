"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import gsap from "gsap";
import { DataTable, type TableColumn, useTableRows } from "@/components/ui/DataTable";
import { StateMessage } from "@/components/ui/StateMessage";
import type { EmptyActions } from "@/components/workspace/shared";
import {
  AlertTriangle,
  RotateCcw,
  BarChart3,
  DollarSign,
  Layers,
  Search,
  Table2,
  TrendingDown,
} from "lucide-react";
import type {
  GlosasReportResponse,
  LocalTableFilters,
  ResumenCentroCosto,
} from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { getSeverityFromShare } from "@/lib/badges";
import { MOTION_TOKENS } from "@/lib/motion";
import { InsightBanner, type InsightItem } from "@/components/ui/InsightBanner";
import { DataBarCell } from "@/components/ui/DataBarCell";
import {
  CentroCostoPreviewPanel,
  ExpandToggleButton,
  ExpandableRow,
} from "@/components/ui/ExpandableRow";
import {
  ParetoCentrosChart,
  buildParetoSeries,
} from "@/components/ParetoCentrosChart";

interface CentrosCostoScreenProps extends EmptyActions {
  report: GlosasReportResponse;
  filters: LocalTableFilters;
  onFilterMotivo: (motivoCodigo: string) => void;
  onFilterToCentroDetail: (centroNombre: string) => void;
  onDevoluciones: () => void;
}

interface CentroEnrichedRow extends ResumenCentroCosto {
  cumulativePct: number;
  inPareto80: boolean;
  topMotivoCodigo: string;
  density: number;
  sparkline: number[];
}

const columns: TableColumn<CentroEnrichedRow>[] = [
  { label: "Código", value: r => r.codigo_centro_costo },
  { label: "Centro de costos", value: r => r.nombre_centro_costo },
  { label: "Glosas", value: r => r.cantidad_glosas, right: true },
  { label: "Facturas", value: r => r.facturas_afectadas, right: true },
  { label: "Total glosado", value: r => r.total_valor_glosado, right: true },
  { label: "Participación", value: r => r.participacion_pct },
];

function centroKey(row: CentroEnrichedRow) {
  return `${row.codigo_centro_costo}::${row.nombre_centro_costo}`;
}

export function CentrosCostoScreen({
  report,
  filters,
  onFilterMotivo,
  onFilterToCentroDetail,
  onResetFilters,
  onClearTableFilters,
  onDevoluciones,
}: CentrosCostoScreenProps) {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const kpiId = React.useId();

  const [selectedChartCentro, setSelectedChartCentro] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"resumen" | "tabla">("resumen");
  const [localSearch, setLocalSearch] = useState("");
  const [hideUnclassified, setHideUnclassified] = useState(false);
  const [onlyPareto80, setOnlyPareto80] = useState(false);
  const [localPage, setLocalPage] = useState(1);
  const [localPageSize, setLocalPageSize] = useState(30);
  const [expandedMap, setExpandedMap] = useState<Record<string, boolean>>({});

  // Single staggered GSAP entrance sequence (<= 550ms, respects prefers-reduced-motion)
  useEffect(() => {
    if (!stageRef.current) return;
    const mm = gsap.matchMedia();
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.fromTo(
        "[data-stage]",
        { opacity: 0, y: 8 },
        {
          opacity: 1,
          y: 0,
          duration: 0.26,
          stagger: MOTION_TOKENS.duration.entranceStep,
          ease: MOTION_TOKENS.ease.gsapStandard,
          clearProps: "transform",
        }
      );
    });
    return () => mm.revert();
  }, [report.meta.generated_at]);

  // Pareto cumulative % + monthly sparklines per centro de costo (backend serie_mensual)
  const enrichedRows = useMemo<CentroEnrichedRow[]>(() => {
    const pareto = buildParetoSeries(report.resumen_por_centro_costo);
    const paretoLookup = new Map(pareto.map((p) => [p.nombre, p]));

    const monthKeys = report.diferencias_mensuales.map((m) => m.mes);

    return report.resumen_por_centro_costo.map((row) => {
      const pInfo = paretoLookup.get(row.nombre_centro_costo);
      const topCon = row.conceptos?.[0];
      const serie = row.serie_mensual ?? [];
      const serieByMonth = new Map(serie.map((s) => [s.mes, Number(s.valor || 0)]));
      const sparkline =
        monthKeys.length >= 2 && serie.length > 0
          ? monthKeys.map((ym) => serieByMonth.get(ym) || 0)
          : [];
      const densityVal =
        row.facturas_afectadas > 0 ? row.cantidad_glosas / row.facturas_afectadas : 0;

      return {
        ...row,
        cumulativePct: pInfo ? pInfo.cumulativePct : row.participacion_pct,
        inPareto80: pInfo ? pInfo.inPareto80 : false,
        topMotivoCodigo: topCon?.motivo_general_codigo || "OT",
        density: densityVal,
        sparkline,
      };
    });
  }, [report]);

  // Apply search + cross-filter from Pareto chart + motivo filter + local pills
  const baseRows = useMemo(() => {
    const qGlobal = filters.search.trim().toLowerCase();
    const qLocal = localSearch.trim().toLowerCase();
    return enrichedRows.filter((row) => {
      if (selectedChartCentro && row.nombre_centro_costo !== selectedChartCentro) {
        return false;
      }
      if (
        hideUnclassified &&
        row.nombre_centro_costo.toUpperCase().includes("SIN CENTRO")
      ) {
        return false;
      }
      if (onlyPareto80 && !row.inPareto80) {
        return false;
      }
      if (
        filters.motivo_general !== "TODOS" &&
        row.conceptos &&
        row.conceptos.length > 0 &&
        !row.conceptos.some(
          (c) =>
            c.motivo_general_codigo.toUpperCase() ===
            filters.motivo_general.toUpperCase()
        )
      ) {
        return false;
      }
      const matchesText = (q: string) => {
        if (!q) return true;
        const conceptoMatch = (row.conceptos || []).some((c) =>
          `${c.codigo_concepto} ${c.nombre_concepto}`.toLowerCase().includes(q)
        );
        const entMatch = (row.entidades || []).some((e) =>
          `${e.nit} ${e.entidad}`.toLowerCase().includes(q)
        );
        return (
          `${row.codigo_centro_costo} ${row.nombre_centro_costo}`
            .toLowerCase()
            .includes(q) ||
          conceptoMatch ||
          entMatch
        );
      };
      return matchesText(qGlobal) && matchesText(qLocal);
    });
  }, [
    enrichedRows,
    filters.motivo_general,
    filters.search,
    hideUnclassified,
    localSearch,
    onlyPareto80,
    selectedChartCentro,
  ]);

  const diffs = report.diferencias_mensuales;
  const lastDiff = diffs.length >= 2 ? diffs[diffs.length - 1] : null;

  const sortedByVal = [...report.resumen_por_centro_costo].sort(
    (a, b) => b.total_valor_glosado - a.total_valor_glosado
  );
  const top1 = sortedByVal[0];
  const top2 = sortedByVal[1];
  const top2Pct =
    (top1 ? top1.participacion_pct : 0) + (top2 ? top2.participacion_pct : 0);
  const top2Val =
    (top1 ? top1.total_valor_glosado : 0) + (top2 ? top2.total_valor_glosado : 0);

  const globalDensity =
    report.kpis.total_facturas > 0
      ? report.kpis.total_glosas / report.kpis.total_facturas
      : 0;

  // Dynamic InsightBanner findings
  const insights = useMemo<InsightItem[]>(() => {
    const list: InsightItem[] = [];
    if (top1 && top2) {
      const sev = getSeverityFromShare(top2Pct);
      list.push({
        id: "pareto-top2",
        severity: sev,
        title: `Concentración ${formatPct(top2Pct)}`,
        description: `${top1.nombre_centro_costo} (${formatPct(
          top1.participacion_pct
        )}) y ${top2.nombre_centro_costo} (${formatPct(
          top2.participacion_pct
        )}) acumulan ${formatCopCompact(top2Val)} del total glosado.`,
        actionLabel: `Enfocar ${top1.nombre_centro_costo}`,
        onAction: () => {
          setSelectedChartCentro(top1.nombre_centro_costo);
          const ccKey = `${top1.codigo_centro_costo}::${top1.nombre_centro_costo}`;
          setExpandedMap({ [ccKey]: true });
          setViewMode("tabla");
        },
      });
    }

    const densest = [...enrichedRows]
      .filter((r) => r.facturas_afectadas > 0)
      .sort((a, b) => b.density - a.density)[0];
    if (densest && densest.density >= 3) {
      list.push({
        id: "density-anomaly",
        severity: densest.density >= 20 ? "critical" : "high",
        title: `Alta densidad (${densest.density.toFixed(1)} gl/fac)`,
        description: `${densest.nombre_centro_costo} registra ${formatInt(
          densest.cantidad_glosas
        )} glosas en solo ${formatInt(densest.facturas_afectadas)} facturas (${formatCopCompact(
          densest.total_valor_glosado
        )}).`,
        actionLabel: `Inspeccionar ${densest.nombre_centro_costo}`,
        onAction: () => {
          setSelectedChartCentro(densest.nombre_centro_costo);
          const ccKey = `${densest.codigo_centro_costo}::${densest.nombre_centro_costo}`;
          setExpandedMap({ [ccKey]: true });
          setViewMode("tabla");
        },
      });
    }

    const topMot = report.resumen_top_motivos[0];
    if (topMot) {
      list.push({
        id: "dominant-motivo",
        severity: getSeverityFromShare(topMot.participacion_pct),
        title: `Motivo líder: ${topMot.codigo_motivo}`,
        description: `${topMot.motivo_general} representa ${formatPct(
          topMot.participacion_pct
        )} (${formatCopCompact(topMot.total_valor_glosado)}) en ${formatInt(
          topMot.cantidad_glosas
        )} glosas.`,
        actionLabel: `Filtrar motivo ${topMot.codigo_motivo}`,
        onAction: () => onFilterMotivo(topMot.codigo_motivo),
      });
    }

    return list;
  }, [enrichedRows, onFilterMotivo, report.resumen_top_motivos, top1, top2, top2Pct, top2Val]);

  const table = useTableRows(baseRows, columns, "Total glosado");
  const filteredRows = table.filtered;
  const tableRows = table.rows;
  // Expanded previews have variable height. Each local page contains at most 100 centers.
  const totalLocalPages = Math.max(1, Math.ceil(tableRows.length / localPageSize));
  const safeLocalPage = Math.min(localPage, totalLocalPages);
  const visibleRows = useMemo(() => tableRows.slice(
    (safeLocalPage - 1) * localPageSize,
    safeLocalPage * localPageSize
  ), [tableRows, safeLocalPage, localPageSize]);

  function clearLocalFilters() {
    setSelectedChartCentro(null);
    setHideUnclassified(false);
    setOnlyPareto80(false);
    setLocalSearch("");
    table.clearFilters();
    setLocalPage(1);
  }

  const filteredTotals = useMemo(() => {
    return filteredRows.reduce(
      (acc, r) => {
        acc.glosas += r.cantidad_glosas;
        acc.valor += r.total_valor_glosado;
        acc.pct += r.participacion_pct;
        return acc;
      },
      { glosas: 0, valor: 0, pct: 0 }
    );
  }, [filteredRows]);

  const hasLocalFilters =
    table.hasFilters ||
    selectedChartCentro !== null ||
    hideUnclassified ||
    onlyPareto80 ||
    localSearch.trim() !== "" ||
    filters.search.trim() !== "" ||
    filters.motivo_general !== "TODOS";

  const deltaValorPct = lastDiff?.variacion_valor_pct ?? null;
  const { kpis } = report;
  const totalHint = `Suma de glosas y devoluciones del periodo. Valor exacto: ${formatCop(kpis.valor_total_objetado)}`;
  const glosasHint = `Solo ítems de glosa del periodo, sin devoluciones. Valor exacto: ${formatCop(kpis.valor_total_glosado)}`;
  const devolucionesHint = `Solo devoluciones del periodo. Valor exacto: ${formatCop(kpis.valor_devoluciones)}. Ver el detalle de devoluciones.`;

  return (
    <div ref={stageRef} className="space-y-3.5 pb-6">
      {/* 1. Compact Horizontal KPI Strip (~76px height) */}
      <div
        data-stage
        className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3"
      >
        <div
          role="group"
          aria-label="Total objetado"
          aria-describedby={`${kpiId}-total`}
          title={totalHint}
          style={{ boxShadow: "var(--shadow-card)" }}
          className="focus-ring-clinical flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">Total objetado</p>
            <p className="mt-1 font-mono text-xl font-bold leading-none tabular-nums text-[var(--accent-primary)]">
              {formatCopCompact(kpis.valor_total_objetado)}
            </p>
            <p className="mt-1 text-[11px] text-[var(--text-muted)]">Glosas + devoluciones</p>
            <span id={`${kpiId}-total`} className="sr-only">{totalHint}</span>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent-primary)]">
            <DollarSign className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>

        <div
          role="group"
          aria-label="Glosas"
          aria-describedby={`${kpiId}-glosas`}
          style={{ boxShadow: "var(--shadow-card)" }}
          title={glosasHint}
          className="focus-ring-clinical flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Glosas
            </p>
            <span id={`${kpiId}-glosas`} className="sr-only">{glosasHint}</span>
            <div className="mt-1 flex flex-wrap items-baseline gap-2">
              <span className="font-mono text-xl font-bold leading-none tabular-nums text-[var(--accent-primary)]">
                {formatCopCompact(report.kpis.valor_total_glosado)}
              </span>
              {deltaValorPct !== null && (
                <span
                  className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-semibold tabular-nums ${
                    deltaValorPct <= 0
                      ? "bg-[#ECFDF5] text-[#059669] dark:bg-emerald-950/50 dark:text-emerald-300"
                      : "bg-[#FEF2F2] text-[#DC2626] dark:bg-rose-950/50 dark:text-rose-300"
                  }`}
                >
                  {deltaValorPct > 0 ? "+" : ""}
                  {deltaValorPct.toFixed(1)}% vs. ant.
                </span>
              )}
            </div>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              {formatInt(kpis.total_glosas)} ítems · {formatPct(kpis.porcentaje_glosado)} sobre facturado ({formatCopCompact(kpis.valor_total_facturado)})
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent-primary)]">
            <DollarSign className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>

        <button
          type="button"
          onClick={onDevoluciones}
          aria-describedby={`${kpiId}-devoluciones`}
          title={devolucionesHint}
          style={{ boxShadow: "var(--shadow-card)" }}
          className="focus-ring-clinical flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3 text-left hover:border-[var(--accent-primary)]"
        >
          <span>
            <span className="block text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">Devoluciones</span>
            <span className="mt-1 block font-mono text-xl font-bold leading-none tabular-nums text-[var(--accent-primary)]">
              {formatCopCompact(kpis.valor_devoluciones)}
            </span>
            <span className="mt-1 block text-[11px] text-[var(--text-muted)]">
              {formatInt(kpis.cantidad_devoluciones)} devoluciones · Ver detalle
            </span>
          </span>
          <span id={`${kpiId}-devoluciones`} hidden>{devolucionesHint}</span>
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent-primary)]">
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
          </span>
        </button>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title="Conteo de ítems glosados, devoluciones recibidas, casos vencidos o próximos a vencer (plazo de 15 días hábiles) y facturas únicas afectadas en el periodo."
          className="flex min-h-[78px] flex-col justify-between rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-3.5 py-2.5"
        >
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Volumen Operativo
            </span>
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[var(--accent-soft)] text-[var(--accent-primary)]">
              <Layers className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
          </div>
          <div className="mt-1.5 grid grid-cols-5 gap-1.5 text-center">
            <div>
              <p className="font-mono text-sm font-bold tabular-nums text-[var(--text-primary)]">
                {formatInt(kpis.total_glosas)}
              </p>
              <p className="text-[9px] font-medium uppercase text-[var(--text-muted)]">Glosas</p>
            </div>
            <div>
              <p className="font-mono text-sm font-bold tabular-nums text-[var(--text-primary)]">
                {formatInt(kpis.cantidad_devoluciones)}
              </p>
              <p className="text-[9px] font-medium uppercase text-[var(--text-muted)]">Devol.</p>
            </div>
            <div>
              <p className="font-mono text-sm font-bold tabular-nums text-rose-600 dark:text-rose-400">
                {formatInt(report.kpis.cantidad_vencidas || 0)}
              </p>
              <p className="text-[9px] font-medium uppercase text-[var(--text-muted)]">Venc.</p>
            </div>
            <div>
              <p className="font-mono text-sm font-bold tabular-nums text-amber-600 dark:text-amber-400">
                {formatInt(report.kpis.cantidad_por_vencer || 0)}
              </p>
              <p className="text-[9px] font-medium uppercase text-[var(--text-muted)]">Próx.</p>
            </div>
            <div>
              <p className="font-mono text-sm font-bold tabular-nums text-[var(--accent-primary)]">
                {formatInt(report.kpis.total_facturas)}
              </p>
              <p className="text-[9px] font-medium uppercase text-[var(--text-muted)]">Fact.</p>
            </div>
          </div>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title={`Valor promedio por ítem de glosa del periodo, sin devoluciones. Valor exacto: ${formatCop(report.kpis.promedio_por_glosa)}`}
          className="flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Promedio por Glosa
            </p>
            <p className="mt-1 font-mono text-xl font-bold leading-none tabular-nums text-[var(--text-primary)]">
              {formatCopCompact(report.kpis.promedio_por_glosa)}
            </p>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              {formatInt(report.resumen_por_centro_costo.length)} centros · {globalDensity.toFixed(1)} gl/fac
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB] dark:bg-blue-950/50 dark:text-blue-300">
            <TrendingDown className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>

        <div
          style={{ boxShadow: "var(--shadow-card)" }}
          title={`Porcentaje del valor glosado que concentran los 2 centros de costo con mayor monto (${top1?.nombre_centro_costo || "-"} + ${top2?.nombre_centro_costo || "-"}: ${formatCop(top2Val)}).`}
          className="flex min-h-[78px] items-center justify-between gap-3 rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-3"
        >
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-muted)]">
              Concentración Top 2
            </p>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="font-mono text-xl font-bold leading-none tabular-nums text-[var(--text-primary)]">
                {top2Pct.toFixed(1)}%
              </span>
              <span className="rounded bg-[#FFFBEB] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#D97706] dark:bg-amber-950/50 dark:text-amber-300">
                Pareto 80/20
              </span>
            </div>
            <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
              {top1 && top2
                ? `${top1.codigo_centro_costo} + ${top2.codigo_centro_costo} · ${formatCopCompact(top2Val)}`
                : `${report.resumen_por_centro_costo.length} centros`}
            </p>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#FEF2F2] text-[#DC2626] dark:bg-rose-950/50 dark:text-rose-300">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
          </div>
        </div>
      </div>

      {/* View Mode Pills (Gráficas | Detalle completo) */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-0.5">
          <button
            type="button"
            aria-pressed={viewMode === "resumen"}
            onClick={() => setViewMode("resumen")}
            className={`focus-ring-clinical inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-colors ${
              viewMode === "resumen"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Gráficas</span>
          </button>
          <button
            type="button"
            aria-pressed={viewMode === "tabla"}
            onClick={() => setViewMode("tabla")}
            className={`focus-ring-clinical inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-colors ${
              viewMode === "tabla"
                ? "bg-[var(--accent-primary)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Detalle completo</span>
          </button>
        </div>

        <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
          Corte: {report.meta.fecha_desde} .. {report.meta.fecha_hasta}
        </span>
      </div>

      {/* 2. Insight Banner */}
      <div data-stage>
        <InsightBanner insights={insights} />
      </div>

      {/* 3. Charts-only view when Gráficas is active; Table-only when Detalle completo is active */}
      {viewMode === "resumen" && !enrichedRows.length ? (
        <StateMessage
          variant="empty"
          title="Sin glosas en el periodo"
          onClearTableFilters={
            onClearTableFilters
              ? () => {
                  clearLocalFilters();
                  onClearTableFilters();
                }
              : undefined
          }
          onResetFilters={onResetFilters}
        />
      ) : viewMode === "resumen" ? (
        <div data-stage>
          <ParetoCentrosChart
            centros={report.resumen_por_centro_costo}
            selectedCentro={selectedChartCentro}
            onSelectCentro={(centro) => {
              setSelectedChartCentro(centro);
              if (centro) {
                setViewMode("tabla");
              }
            }}
          />
        </div>
      ) : (
        <section
          data-stage
          style={{ boxShadow: "var(--shadow-card)" }}
          className="relative overflow-hidden rounded-[11px] border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
        >
        {/* Integrated Table Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-[var(--border-default)] px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-56">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[var(--text-muted)]"
                aria-hidden="true"
              />
              <input
                type="text"
                value={localSearch}
                onChange={(e) => {
                  setLocalSearch(e.target.value);
                  setLocalPage(1);
                }}
                placeholder="Buscar centro o código..."
                aria-label="Buscar centro o código"
                className="focus-ring-clinical h-8 w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] pl-8 pr-3 text-xs text-[var(--text-primary)] focus:border-[var(--accent-primary)] focus:bg-[var(--bg-surface-elevated)]"
              />
            </div>

            <button
              type="button"
              aria-pressed={hideUnclassified}
              onClick={() => {
                setHideUnclassified((p) => !p);
                setLocalPage(1);
              }}
              className={`focus-ring-clinical h-7 rounded-full border px-2.5 text-[11px] font-medium transition-colors ${
                hideUnclassified
                  ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                  : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              Ocultar sin centro
            </button>

            <button
              type="button"
              aria-pressed={onlyPareto80}
              onClick={() => {
                setOnlyPareto80((p) => !p);
                setLocalPage(1);
              }}
              className={`focus-ring-clinical h-7 rounded-full border px-2.5 text-[11px] font-medium transition-colors ${
                onlyPareto80
                  ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                  : "border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              Solo top 80%
            </button>
          </div>

          <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
            <span className="font-semibold text-[var(--text-primary)]">
              Detalle por Centro de Costos
            </span>
            <span className="font-mono text-[11px] tabular-nums">
              · {visibleRows.length} de {filteredRows.length}
            </span>
          </div>
        </div>

        <DataTable
          label="Centros de costo"
          table={{
            ...table,
            rows: visibleRows,
            toggleSort: label => { setLocalPage(1); table.toggleSort(label); },
            changeFilter: (label, value) => { setLocalPage(1); table.changeFilter(label, value); },
          }}
          leadingHeader={<th scope="col" className="w-10 px-2"><span className="sr-only">Detalle</span></th>}
          onClearTableFilters={
            selectedChartCentro ||
            localSearch.trim() ||
            hideUnclassified ||
            onlyPareto80 ||
            table.hasFilters ||
            onClearTableFilters
              ? () => {
                  clearLocalFilters();
                  onClearTableFilters?.();
                }
              : undefined
          }
          onResetFilters={onResetFilters}
          footer={
            <tfoot className="border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] font-bold text-[var(--text-primary)]">
              <tr className="border-l-[3px] border-l-transparent">
                <td colSpan={3} className="px-3 py-2.5 text-xs uppercase tracking-wide text-[var(--text-secondary)]">
                  Total ({filteredRows.length} centros)
                </td>
                <td className="px-3 py-2.5 text-right font-mono tabular-nums">
                  {formatInt(filteredTotals.glosas)}
                </td>
                <td className="px-3 py-2.5 text-right font-mono tabular-nums">
                  —
                </td>
                <td
                  title={formatCop(filteredTotals.valor)}
                  className="px-3 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]"
                >
                  {formatCopCompact(filteredTotals.valor)}
                </td>
                <td className="px-3 py-2.5 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                  {hasLocalFilters ? "—" : formatPct(filteredTotals.pct)}
                </td>
              </tr>
            </tfoot>
          }
        >
          {(row) => {
            const key = centroKey(row);
            const expanded = Boolean(expandedMap[key]);
            const toggle = () => setExpandedMap(prev => ({ ...prev, [key]: !prev[key] }));
            const border = row.nombre_centro_costo.toUpperCase().includes("SIN CENTRO")
              ? "border-l-[#D97706]"
              : row.participacion_pct >= 25 ? "border-l-[#DC2626]" : "border-l-[var(--accent-primary)]/40";
            return (
              <React.Fragment key={key}>
                <tr className={`h-[42px] border-l-[3px] transition-colors duration-150 ${border} ${expanded ? "bg-[var(--bg-surface-1)]/70" : "hover:bg-[var(--bg-surface-1)]/50"}`}>
                  <td className="px-2 py-2">
                    <ExpandToggleButton expanded={expanded} onToggle={toggle} label={`Ver detalle de ${row.nombre_centro_costo}`} />
                  </td>
                  <td className="px-3 py-2 font-mono tabular-nums text-[var(--text-muted)]">{row.codigo_centro_costo}</td>
                  <td className="px-3 py-2">
                    <button type="button" aria-expanded={expanded} onClick={toggle} className="focus-ring-clinical text-left font-medium text-[var(--text-primary)] hover:text-[#188DCC]">
                      {row.nombre_centro_costo}
                    </button>
                  </td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums text-[var(--text-secondary)]">{formatInt(row.cantidad_glosas)}</td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums text-[var(--text-secondary)]">{formatInt(row.facturas_afectadas)}</td>
                  <td title={formatCop(row.total_valor_glosado)} className="px-3 py-2 text-right font-mono font-semibold tabular-nums text-[var(--text-primary)]">
                    {formatCopCompact(row.total_valor_glosado)}
                  </td>
                  <td className="px-3 py-2"><DataBarCell percentage={row.participacion_pct} /></td>
                </tr>
                <ExpandableRow isOpen={expanded} colSpan={columns.length + 1}>
                  <CentroCostoPreviewPanel centro={row} onFilterToCentro={onFilterToCentroDetail} />
                </ExpandableRow>
              </React.Fragment>
            );
          }}
        </DataTable>

        {/* Clean Right-Aligned Pagination */}
        {tableRows.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 py-2 text-xs text-[var(--text-muted)]">
            <span className="font-mono text-[11px] tabular-nums">
              Total {formatInt(tableRows.length)} centros
            </span>
            <div className="flex items-center gap-2">
              <select
                aria-label="Filas por página"
                value={localPageSize}
                onChange={(e) => {
                  setLocalPageSize(Number(e.target.value));
                  setLocalPage(1);
                }}
                className="focus-ring-clinical h-7 rounded-md border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 text-[11px] font-medium text-[var(--text-primary)]"
              >
                <option value={10}>10 / página</option>
                <option value={30}>30 / página</option>
                <option value={50}>50 / página</option>
                <option value={100}>100 / página</option>
              </select>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={safeLocalPage <= 1}
                  onClick={() => setLocalPage((p) => Math.max(1, p - 1))}
                  className="focus-ring-clinical h-7 rounded-md border border-[var(--border-default)] px-2 text-[11px] font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-1)] disabled:opacity-40"
                >
                  Ant.
                </button>
                <span className="px-1.5 font-mono text-[11px] tabular-nums text-[var(--text-primary)]">
                  {safeLocalPage} / {totalLocalPages}
                </span>
                <button
                  type="button"
                  disabled={safeLocalPage >= totalLocalPages}
                  onClick={() => setLocalPage((p) => Math.min(totalLocalPages, p + 1))}
                  className="focus-ring-clinical h-7 rounded-md border border-[var(--border-default)] px-2 text-[11px] font-medium text-[var(--text-primary)] hover:bg-[var(--bg-surface-1)] disabled:opacity-40"
                >
                  Sig.
                </button>
              </div>
            </div>
          </div>
        )}
      </section>
      )}
    </div>
  );
}
