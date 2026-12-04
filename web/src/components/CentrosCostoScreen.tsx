"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import gsap from "gsap";
import {
  flexRender,
  type RowSelectionState,
  type SortingState,
} from "@tanstack/react-table";
import {
  getCoreRowModel,
  getSortedRowModel,
  type LegacyColumnDef,
  useLegacyTable,
} from "@tanstack/react-table/legacy";
import { useVirtualizer } from "@tanstack/react-virtual";
import {
  AlertTriangle,
  ArrowUpDown,
  Check,
  Copy,
  DollarSign,
  FileCheck2,
  Layers,
  Rows3,
  X,
} from "lucide-react";
import type { GlosasReportResponse, ResumenCentroCosto } from "@/lib/types";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import { getSeverityFromShare } from "@/lib/badges";
import { MOTION_TOKENS } from "@/lib/motion";
import { KpiCard } from "@/components/ui/KpiCard";
import { InsightBanner, type InsightItem } from "@/components/ui/InsightBanner";
import { DataBarCell } from "@/components/ui/DataBarCell";
import { SeverityChip } from "@/components/ui/SeverityChip";
import {
  CentroCostoPreviewPanel,
  ExpandToggleButton,
  ExpandableRow,
} from "@/components/ui/ExpandableRow";
import {
  ParetoCentrosChart,
  buildParetoSeries,
} from "@/components/ParetoCentrosChart";

interface CentrosCostoScreenProps {
  report: GlosasReportResponse;
  filters: LocalTableFilters;
  onFilterMotivo: (motivoCodigo: string) => void;
  onFilterToCentroDetail: (centroNombre: string) => void;
  onResetFilters: () => void;
}

interface CentroEnrichedRow extends ResumenCentroCosto {
  cumulativePct: number;
  inPareto80: boolean;
  topMotivoCodigo: string;
  density: number;
  sparkline: number[];
}

function RowSparkline({ points }: { points: number[] }) {
  if (points.length < 2) {
    return (
      <span className="font-mono text-[11px] text-[var(--text-muted)]" title="Requiere corte multimes para tendencia">
        —
      </span>
    );
  }
  const w = 56;
  const h = 18;
  const min = Math.min(...points);
  const max = Math.max(...points);
  const span = max - min || 1;
  const pts = points
    .map((val, idx) => {
      const x = (idx / (points.length - 1)) * w;
      const y = h - 2 - ((val - min) / span) * (h - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const isRising = points[points.length - 1] > points[0];

  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden="true" className="inline-block">
      <polyline
        fill="none"
        stroke={isRising ? "var(--sev-critical-bar)" : "var(--sev-low-bar)"}
        strokeWidth="1.5"
        points={pts}
      />
    </svg>
  );
}

export function CentrosCostoScreen({
  report,
  filters,
  onFilterMotivo,
  onFilterToCentroDetail,
  onResetFilters,
}: CentrosCostoScreenProps) {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const tableContainerRef = useRef<HTMLDivElement | null>(null);

  const [selectedChartCentro, setSelectedChartCentro] = useState<string | null>(null);
  const [sorting, setSorting] = useState<SortingState>([
    { id: "total_valor_glosado", desc: true },
  ]);
  const [rowSelection, setRowSelection] = useState<RowSelectionState>({});
  const [expandedMap, setExpandedMap] = useState<Record<string, boolean>>({});
  const [density, setDensity] = useState<"comoda" | "compacta">("comoda");
  const [copiedNotice, setCopiedNotice] = useState(false);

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

  // Pareto cumulative % + monthly sparklines per centro de costo
  const enrichedRows = useMemo<CentroEnrichedRow[]>(() => {
    const pareto = buildParetoSeries(report.resumen_por_centro_costo);
    const paretoLookup = new Map(pareto.map((p) => [p.nombre, p]));

    const monthKeys = report.diferencias_mensuales.map((m) => m.mes);
    const monthlyByCentro = new Map<string, Map<string, number>>();
    if (monthKeys.length >= 2) {
      for (const rec of report.registros_page.items) {
        const ccName = String(rec.centro_costo || "").trim().toUpperCase();
        const ym = String(rec.fecha_glosa || "").slice(0, 7);
        if (!ccName || !ym) continue;
        if (!monthlyByCentro.has(ccName)) {
          monthlyByCentro.set(ccName, new Map());
        }
        const mMap = monthlyByCentro.get(ccName)!;
        mMap.set(ym, (mMap.get(ym) || 0) + Number(rec.valor_glosado || 0));
      }
    }

    return report.resumen_por_centro_costo.map((row) => {
      const pInfo = paretoLookup.get(row.nombre_centro_costo);
      const topCon = row.conceptos?.[0];
      const ccUpper = row.nombre_centro_costo.trim().toUpperCase();
      const mMap = monthlyByCentro.get(ccUpper);
      const sparkline =
        monthKeys.length >= 2 && mMap
          ? monthKeys.map((ym) => mMap.get(ym) || 0)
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

  // Apply search + cross-filter from Pareto chart + motivo filter
  const filteredRows = useMemo(() => {
    const q = filters.search.trim().toLowerCase();
    return enrichedRows.filter((row) => {
      if (selectedChartCentro && row.nombre_centro_costo !== selectedChartCentro) {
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
    });
  }, [enrichedRows, filters.search, filters.motivo_general, selectedChartCentro]);

  // KPI calculations
  const diffs = report.diferencias_mensuales;
  const lastDiff = diffs.length >= 2 ? diffs[diffs.length - 1] : null;
  const valorSparkline = diffs.map((d) => d.total_valor_glosado);
  const glosasSparkline = diffs.map((d) => d.cantidad_glosas);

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
        title: `Concentracion ${formatPct(top2Pct)}`,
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
        },
      });
    }

    const topMot = report.resumen_top_motivos[0];
    if (topMot) {
      list.push({
        id: "dominant-motivo",
        severity: getSeverityFromShare(topMot.participacion_pct),
        title: `Motivo lider: ${topMot.codigo_motivo}`,
        description: `${topMot.motivo_general} representa ${formatPct(
          topMot.participacion_pct
        )} (${formatCopCompact(topMot.total_valor_glosado)}) en ${formatInt(
          topMot.cantidad_glosas
        )} objeciones.`,
        actionLabel: `Filtrar motivo ${topMot.codigo_motivo}`,
        onAction: () => onFilterMotivo(topMot.codigo_motivo),
      });
    }

    return list;
  }, [enrichedRows, onFilterMotivo, report.resumen_top_motivos, top1, top2, top2Pct, top2Val]);

  const cellPadding = density === "compacta" ? "py-1.5" : "py-2.5";

  const columns = useMemo<LegacyColumnDef<CentroEnrichedRow, unknown>[]>(
    () => [
      {
        id: "select",
        enableSorting: false,
        header: ({ table }) => (
          <button
            type="button"
            onClick={table.getToggleAllRowsSelectedHandler()}
            aria-label="Seleccionar todos los centros"
            className={`focus-ring-clinical inline-flex h-4 w-4 items-center justify-center rounded border transition ${
              table.getIsAllRowsSelected()
                ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
            }`}
          >
            {table.getIsAllRowsSelected() && <Check className="h-3 w-3" />}
          </button>
        ),
        cell: ({ row }) => (
          <button
            type="button"
            onClick={row.getToggleSelectedHandler()}
            aria-label={`Seleccionar ${row.original.nombre_centro_costo}`}
            className={`focus-ring-clinical inline-flex h-4 w-4 items-center justify-center rounded border transition ${
              row.getIsSelected()
                ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
            }`}
          >
            {row.getIsSelected() && <Check className="h-3 w-3" />}
          </button>
        ),
      },
      {
        id: "expand",
        enableSorting: false,
        header: () => <span className="sr-only">Expandir</span>,
        cell: ({ row }) => {
          const ccKey = `${row.original.codigo_centro_costo}::${row.original.nombre_centro_costo}`;
          return (
            <ExpandToggleButton
              expanded={Boolean(expandedMap[ccKey])}
              onToggle={() =>
                setExpandedMap((prev) => ({ ...prev, [ccKey]: !prev[ccKey] }))
              }
              label={`Ver detalle de ${row.original.nombre_centro_costo}`}
            />
          );
        },
      },
      {
        id: "codigo_centro_costo",
        accessorKey: "codigo_centro_costo",
        header: "Codigo",
        cell: ({ row }) => (
          <span className="font-mono text-xs font-semibold tabular-nums text-[var(--text-secondary)]">
            {row.original.codigo_centro_costo}
          </span>
        ),
      },
      {
        id: "nombre_centro_costo",
        accessorKey: "nombre_centro_costo",
        header: "Centro de Costos",
        cell: ({ row }) => {
          const ccKey = `${row.original.codigo_centro_costo}::${row.original.nombre_centro_costo}`;
          return (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setExpandedMap((prev) => ({ ...prev, [ccKey]: !prev[ccKey] }))
                }
                className="focus-ring-clinical text-left text-xs font-bold text-[var(--text-primary)] hover:text-[var(--accent-primary)]"
              >
                {row.original.nombre_centro_costo}
              </button>
              <SeverityChip
                variant="motivo"
                value={row.original.topMotivoCodigo}
                title="Motivo predominante"
              />
            </div>
          );
        },
      },
      {
        id: "cantidad_glosas",
        accessorKey: "cantidad_glosas",
        header: "Glosas",
        cell: ({ row }) => (
          <span className="block text-right font-mono text-xs font-semibold tabular-nums text-[var(--text-primary)]">
            {formatInt(row.original.cantidad_glosas)}
          </span>
        ),
      },
      {
        id: "facturas_afectadas",
        accessorKey: "facturas_afectadas",
        header: "Facturas",
        cell: ({ row }) => (
          <div className="flex items-center justify-end gap-1.5">
            {row.original.density >= 20 && (
              <span
                title={`Alta densidad: ${row.original.density.toFixed(1)} glosas/factura`}
                className="inline-flex items-center border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-1 py-0.5 font-mono text-[10px] font-bold text-[var(--sev-critical-fg)]"
              >
                <AlertTriangle className="mr-0.5 h-2.5 w-2.5" aria-hidden="true" />
                {row.original.density.toFixed(0)}x
              </span>
            )}
            <span className="font-mono text-xs tabular-nums text-[var(--text-secondary)]">
              {formatInt(row.original.facturas_afectadas)}
            </span>
          </div>
        ),
      },
      {
        id: "tendencia",
        enableSorting: false,
        header: "Tendencia",
        cell: ({ row }) => (
          <div className="flex justify-center">
            <RowSparkline points={row.original.sparkline} />
          </div>
        ),
      },
      {
        id: "total_valor_glosado",
        accessorKey: "total_valor_glosado",
        header: "Total Glosado",
        cell: ({ row }) => (
          <span
            title={formatCop(row.original.total_valor_glosado)}
            className="block text-right font-mono text-xs font-bold tabular-nums text-[var(--text-primary)]"
          >
            {formatCopCompact(row.original.total_valor_glosado)}
          </span>
        ),
      },
      {
        id: "participacion_pct",
        accessorKey: "participacion_pct",
        header: "% / Pareto",
        cell: ({ row }) => (
          <DataBarCell
            percentage={row.original.participacion_pct}
            cumulativePct={row.original.cumulativePct}
            showParetoMark
          />
        ),
      },
    ],
    [expandedMap]
  );

  const table = useLegacyTable({
    data: filteredRows,
    columns,
    state: { sorting, rowSelection },
    onSortingChange: setSorting,
    onRowSelectionChange: setRowSelection,
    getRowId: (row) => `${row.codigo_centro_costo}::${row.nombre_centro_costo}`,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  const tableRows = table.getRowModel().rows;
  const useVirtual = tableRows.length > 200;

  const rowVirtualizer = useVirtualizer({
    count: tableRows.length,
    getScrollElement: () => tableContainerRef.current,
    estimateSize: () => (density === "compacta" ? 36 : 44),
    overscan: 12,
    enabled: useVirtual,
  });

  const selectedRows = table.getSelectedRowModel().rows;
  const selectedTotal = selectedRows.reduce(
    (sum, r) => sum + Number(r.original.total_valor_glosado || 0),
    0
  );

  const filteredTotals = useMemo(() => {
    return filteredRows.reduce(
      (acc, r) => {
        acc.glosas += r.cantidad_glosas;
        acc.facturas += r.facturas_afectadas;
        acc.valor += r.total_valor_glosado;
        acc.pct += r.participacion_pct;
        return acc;
      },
      { glosas: 0, facturas: 0, valor: 0, pct: 0 }
    );
  }, [filteredRows]);

  const handleCopyCodigos = async () => {
    const codes = selectedRows.map((r) => r.original.codigo_centro_costo);
    if (codes.length === 0) return;
    try {
      await navigator.clipboard.writeText(codes.join(", "));
      setCopiedNotice(true);
      setTimeout(() => setCopiedNotice(false), 1600);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div ref={stageRef} className="space-y-4 pb-6">
      {/* 1. KPI Strip */}
      <div
        data-stage
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        <KpiCard
          critical
          accentTone="blue"
          icon={<DollarSign className="h-4 w-4" aria-hidden="true" />}
          label="Valor Total Glosado"
          value={report.kpis.valor_total_glosado}
          formatter={(n) => formatCopCompact(n)}
          exactTooltip={`Valor exacto: ${formatCop(report.kpis.valor_total_glosado)}`}
          deltaPct={lastDiff?.variacion_valor_pct ?? null}
          deltaLabel={lastDiff ? "vs mes anterior" : "corte actual"}
          sparkline={valorSparkline}
          progressPct={report.kpis.porcentaje_glosado}
          progressLabel={`Sobre facturado (${formatCopCompact(report.kpis.valor_total_facturado)})`}
        />

        <KpiCard
          accentTone="indigo"
          icon={<Layers className="h-4 w-4" aria-hidden="true" />}
          label="Total Glosas"
          value={report.kpis.total_glosas}
          formatter={(n) => formatInt(n)}
          deltaPct={lastDiff?.variacion_glosas_pct ?? null}
          deltaLabel={lastDiff ? "vs mes anterior" : undefined}
          sparkline={glosasSparkline}
          subtitle={`Prom: ${formatCopCompact(report.kpis.promedio_por_glosa)}`}
        />

        <KpiCard
          accentTone="rose"
          icon={<AlertTriangle className="h-4 w-4" aria-hidden="true" />}
          label="Concentracion Top 2 Centros"
          value={top2Pct}
          formatter={(n) => `${n.toFixed(1)}%`}
          severity={getSeverityFromShare(top2Pct)}
          exactTooltip={`${top1?.nombre_centro_costo || "-"} + ${top2?.nombre_centro_costo || "-"}: ${formatCop(top2Val)}`}
          subtitle={
            top1 && top2
              ? `${top1.codigo_centro_costo} + ${top2.codigo_centro_costo} (${formatCopCompact(top2Val)})`
              : `${report.resumen_por_centro_costo.length} centros`
          }
          deltaLabel="Pareto 80/20"
        />

        <KpiCard
          accentTone="teal"
          icon={<FileCheck2 className="h-4 w-4" aria-hidden="true" />}
          label="Facturas Afectadas"
          value={report.kpis.total_facturas}
          formatter={(n) => formatInt(n)}
          exactTooltip={`Facturado total: ${formatCop(report.kpis.valor_total_facturado)}`}
          subtitle={`Densidad: ${globalDensity.toFixed(1)} gl/fac`}
          deltaLabel={`${report.resumen_por_centro_costo.length} centros activos`}
        />
      </div>

      {/* 2. Insight Banner */}
      <div data-stage>
        <InsightBanner insights={insights} />
      </div>

      {/* 3. Pareto 80% + Horizontal Bars with Cross-Filtering */}
      <div data-stage>
        <ParetoCentrosChart
          centros={report.resumen_por_centro_costo}
          selectedCentro={selectedChartCentro}
          onSelectCentro={setSelectedChartCentro}
        />
      </div>

      {/* 4. TanStack Table Workbench */}
      <section
        data-stage
        className="relative overflow-hidden rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] shadow-[var(--shadow-card)]"
      >
        {/* Table Utility Header */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] px-4 py-2.5">
          <div className="flex items-center gap-2 text-xs">
            <span className="font-bold text-[var(--text-primary)]">
              Detalle por Centro de Costos
            </span>
            <span className="rounded-full border border-[var(--border-default)] bg-[var(--bg-canvas)] px-2.5 py-0.5 font-mono text-[11px] tabular-nums text-[var(--text-secondary)]">
              {filteredRows.length} de {report.resumen_por_centro_costo.length} centros
            </span>
            <span className="hidden text-[11px] text-[var(--text-muted)] md:inline">
              · Haz clic en el chevron o nombre para previsualizar motivos, entidades y facturas
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Density toggle */}
            <div
              role="group"
              aria-label="Densidad de tabla"
              className="inline-flex rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] p-0.5 text-[11px]"
            >
              <button
                type="button"
                onClick={() => setDensity("comoda")}
                className={`focus-ring-clinical inline-flex items-center gap-1 rounded-lg px-2.5 py-0.5 font-semibold ${
                  density === "comoda"
                    ? "bg-[var(--accent-primary)] text-white"
                    : "text-[var(--text-secondary)]"
                }`}
              >
                <Rows3 className="h-3 w-3" aria-hidden="true" />
                Comoda
              </button>
              <button
                type="button"
                onClick={() => setDensity("compacta")}
                className={`focus-ring-clinical rounded-lg px-2.5 py-0.5 font-semibold ${
                  density === "compacta"
                    ? "bg-[var(--accent-primary)] text-white"
                    : "text-[var(--text-secondary)]"
                }`}
              >
                Compacta
              </button>
            </div>
          </div>
        </div>

        {/* Scrollable table body */}
        <div
          ref={tableContainerRef}
          className="max-h-[540px] overflow-auto"
        >
          {tableRows.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-2.5 px-4 py-14 text-center">
              <p className="text-sm font-semibold text-[var(--text-primary)]">
                No hay centros de costo que coincidan con los filtros activos
              </p>
              <p className="text-xs text-[var(--text-muted)]">
                Prueba limpiar la busqueda o quitar el filtro seleccionado en el grafico Pareto.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSelectedChartCentro(null);
                  onResetFilters();
                }}
                className="focus-ring-clinical rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)] px-3 py-1.5 text-xs font-bold text-[var(--accent-primary)] hover:bg-[var(--accent-primary)] hover:text-white"
              >
                Limpiar filtros
              </button>
            </div>
          ) : (
            <table className="w-full min-w-[920px] border-collapse text-left text-xs">
              <thead className="sticky top-0 z-10 bg-[var(--bg-surface-1)] text-[11px] font-bold uppercase tracking-wide text-[var(--text-secondary)]">
                {table.getHeaderGroups().map((hg) => (
                  <tr
                    key={hg.id}
                    className="border-b border-[var(--border-default)]"
                  >
                    {hg.headers.map((header) => {
                      const canSort = header.column.getCanSort();
                      const isNumericCol = [
                        "cantidad_glosas",
                        "facturas_afectadas",
                        "total_valor_glosado",
                      ].includes(header.column.id);
                      return (
                        <th
                          key={header.id}
                          className={`border-r border-[var(--border-subtle)] px-3 py-2.5 last:border-r-0 ${
                            isNumericCol ? "text-right" : ""
                          }`}
                        >
                          {header.isPlaceholder ? null : canSort ? (
                            <button
                              type="button"
                              onClick={header.column.getToggleSortingHandler()}
                              className={`focus-ring-clinical inline-flex items-center gap-1 hover:text-[var(--accent-primary)] ${
                                isNumericCol ? "flex-row-reverse" : ""
                              }`}
                            >
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                              <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                            </button>
                          ) : (
                            flexRender(
                              header.column.columnDef.header,
                              header.getContext()
                            )
                          )}
                        </th>
                      );
                    })}
                  </tr>
                ))}
              </thead>

              <tbody className="divide-y divide-[var(--border-subtle)]">
                {useVirtual ? (
                  <>
                    {rowVirtualizer.getVirtualItems().length > 0 && (
                      <tr style={{ height: `${rowVirtualizer.getVirtualItems()[0].start}px` }}>
                        <td colSpan={columns.length} />
                      </tr>
                    )}
                    {rowVirtualizer.getVirtualItems().map((vRow) => {
                      const row = tableRows[vRow.index];
                      const ccKey = `${row.original.codigo_centro_costo}::${row.original.nombre_centro_costo}`;
                      const isExpanded = Boolean(expandedMap[ccKey]);
                      return (
                        <React.Fragment key={row.id}>
                          <tr
                            className={`transition-colors duration-150 ${
                              row.getIsSelected()
                                ? "bg-[var(--accent-soft)]"
                                : isExpanded
                                ? "bg-[var(--bg-surface-1)]"
                                : "hover:bg-[var(--bg-surface-1)]"
                            }`}
                          >
                            {row.getVisibleCells().map((cell) => (
                              <td
                                key={cell.id}
                                className={`border-r border-[var(--border-subtle)] px-3 last:border-r-0 ${cellPadding}`}
                              >
                                {flexRender(
                                  cell.column.columnDef.cell,
                                  cell.getContext()
                                )}
                              </td>
                            ))}
                          </tr>
                          <ExpandableRow isOpen={isExpanded} colSpan={columns.length}>
                            <CentroCostoPreviewPanel
                              centro={row.original}
                              registros={report.registros_page.items}
                              onFilterToCentro={onFilterToCentroDetail}
                            />
                          </ExpandableRow>
                        </React.Fragment>
                      );
                    })}
                  </>
                ) : (
                  tableRows.map((row) => {
                    const ccKey = `${row.original.codigo_centro_costo}::${row.original.nombre_centro_costo}`;
                    const isExpanded = Boolean(expandedMap[ccKey]);
                    return (
                      <React.Fragment key={row.id}>
                        <tr
                          className={`transition-colors duration-150 ${
                            row.getIsSelected()
                              ? "bg-[var(--accent-soft)]"
                              : isExpanded
                              ? "bg-[var(--bg-surface-1)]"
                              : "hover:bg-[var(--bg-surface-1)]"
                          }`}
                        >
                          {row.getVisibleCells().map((cell) => (
                            <td
                              key={cell.id}
                              className={`border-r border-[var(--border-subtle)] px-3 last:border-r-0 ${cellPadding}`}
                            >
                              {flexRender(
                                cell.column.columnDef.cell,
                                cell.getContext()
                              )}
                            </td>
                          ))}
                        </tr>
                        <ExpandableRow isOpen={isExpanded} colSpan={columns.length}>
                          <CentroCostoPreviewPanel
                            centro={row.original}
                            registros={report.registros_page.items}
                            onFilterToCentro={onFilterToCentroDetail}
                          />
                        </ExpandableRow>
                      </React.Fragment>
                    );
                  })
                )}
              </tbody>

              {/* Totals Footer */}
              <tfoot className="sticky bottom-0 z-10 border-t-2 border-[var(--border-strong)] bg-[var(--bg-surface-2)] font-bold text-[var(--text-primary)]">
                <tr>
                  <td colSpan={4} className="border-r border-[var(--border-subtle)] px-3 py-2.5">
                    TOTAL ({filteredRows.length} centros mostrados)
                  </td>
                  <td className="border-r border-[var(--border-subtle)] px-3 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(filteredTotals.glosas)}
                  </td>
                  <td className="border-r border-[var(--border-subtle)] px-3 py-2.5 text-right font-mono tabular-nums">
                    {formatInt(filteredTotals.facturas)}
                  </td>
                  <td className="border-r border-[var(--border-subtle)] px-3 py-2.5" />
                  <td
                    title={formatCop(filteredTotals.valor)}
                    className="border-r border-[var(--border-subtle)] px-3 py-2.5 text-right font-mono tabular-nums text-[var(--accent-primary)]"
                  >
                    {formatCopCompact(filteredTotals.valor)}
                  </td>
                  <td className="px-3 py-2.5 font-mono tabular-nums">
                    {formatPct(filteredTotals.pct)}
                  </td>
                </tr>
              </tfoot>
            </table>
          )}
        </div>

        {/* Multi-selection floating bar */}
        {selectedRows.length > 0 && (
          <div
            style={{ boxShadow: "var(--shadow-popover)" }}
            className="absolute bottom-12 left-1/2 z-30 flex -translate-x-1/2 items-center gap-3 rounded-2xl border border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)] px-4 py-2 text-xs"
          >
            <span className="font-bold text-[var(--text-primary)]">
              {selectedRows.length} centros
            </span>
            <span className="h-4 w-px bg-[var(--border-default)]" />
            <span className="font-mono font-bold tabular-nums text-[var(--accent-primary)]">
              {formatCop(selectedTotal)}
            </span>
            <button
              type="button"
              onClick={() => void handleCopyCodigos()}
              className="focus-ring-clinical inline-flex items-center gap-1 rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)] px-2.5 py-1 font-semibold text-[var(--accent-primary)] hover:bg-[var(--accent-primary)] hover:text-white"
            >
              <Copy className="h-3 w-3" aria-hidden="true" />
              {copiedNotice ? "Copiado" : "Copiar codigos"}
            </button>
            <button
              type="button"
              onClick={() => setRowSelection({})}
              aria-label="Limpiar seleccion"
              className="focus-ring-clinical rounded-lg p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </section>
    </div>
  );
}
