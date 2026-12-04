"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertCircle,
  CheckCircle2,
  ChevronRight,
  Download,
  FileSpreadsheet,
  Keyboard,
  Menu,
  RefreshCw,
  RotateCcw,
  X,
} from "lucide-react";
import type {
  AnalyticsOverviewResponse,
  GlosasReportResponse,
  HealthStatus,
  NavSectionKey,
} from "@/lib/types";
import {
  WorkspaceSidebar,
  type SidebarActiveKey,
} from "@/components/WorkspaceSidebar";
import {
  DataWorkspaceTable,
  type ReportTableTab,
} from "@/components/DataWorkspaceTable";
import { CentrosCostoScreen } from "@/components/CentrosCostoScreen";
import { PaginationFooter } from "@/components/PaginationFooter";
import { AnalyticsSection } from "@/components/AnalyticsSection";
import { FilterBar, type SavedFilterView } from "@/components/ui/FilterBar";
import {
  InsightBannerSkeleton,
  KpiStripSkeleton,
  ParetoChartSkeleton,
  TableRowsSkeleton,
} from "@/components/ui/SkeletonLoaders";
import { TRANSITION_FAST, usePrefersReducedMotion } from "@/lib/motion";
import type { ReportQueryState } from "@/components/ReportFiltersBar";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";

const DEFAULT_QUERY: ReportQueryState = {
  periodicity: "MENSUAL",
  mode: "rolling",
  fecha_desde: "",
  fecha_hasta: "",
  entidad_filter: "TODAS",
  group_by_entity: "entidad",
};

const DEFAULT_LOCAL_FILTERS: LocalTableFilters = {
  search: "",
  estado: "TODOS",
  tipo_servicio: "TODOS",
  motivo_general: "TODOS",
};

const VIEW_TITLES: Record<SidebarActiveKey, string> = {
  centros: "Centros de Costo",
  detalle: "Informe de Glosas",
  servicios: "Por Servicio",
  diferencias: "Diferencias Mensuales",
  motivos: "Top Motivos Generales",
  conceptos: "Top Conceptos de Objecion",
  facturadores: "Por Facturador",
  trazabilidad: "Trazabilidad de Lotes",
  telemetria: "Telemetria del Sistema",
};

const VALID_TABS: SidebarActiveKey[] = [
  "centros",
  "detalle",
  "servicios",
  "diferencias",
  "motivos",
  "conceptos",
  "facturadores",
  "trazabilidad",
  "telemetria",
];

function readInitialStateFromUrl(): {
  section: NavSectionKey;
  tab: ReportTableTab;
  query: ReportQueryState;
  local: LocalTableFilters;
} {
  if (typeof window === "undefined") {
    return {
      section: "informe",
      tab: "centros",
      query: DEFAULT_QUERY,
      local: DEFAULT_LOCAL_FILTERS,
    };
  }
  const sp = new URLSearchParams(window.location.search);
  const rawTab = sp.get("tab") as SidebarActiveKey | null;
  const tabValid = rawTab && VALID_TABS.includes(rawTab) ? rawTab : "centros";

  const section: NavSectionKey =
    tabValid === "trazabilidad" || tabValid === "telemetria" ? tabValid : "informe";
  const tableTab: ReportTableTab =
    section === "informe" ? (tabValid as ReportTableTab) : "centros";

  const query: ReportQueryState = {
    periodicity: (sp.get("periodicity") || DEFAULT_QUERY.periodicity).toUpperCase(),
    mode: sp.get("mode") === "calendar" ? "calendar" : "rolling",
    fecha_desde: sp.get("desde") || "",
    fecha_hasta: sp.get("hasta") || "",
    entidad_filter: sp.get("entidad") || "TODAS",
    group_by_entity: sp.get("agrupacion") === "plan" ? "plan" : "entidad",
  };

  const local: LocalTableFilters = {
    search: sp.get("q") || "",
    estado: sp.get("estado") || "TODOS",
    tipo_servicio: sp.get("tipo") || "TODOS",
    motivo_general: sp.get("motivo") || "TODOS",
  };

  return { section, tab: tableTab, query, local };
}

export default function HomePage() {
  const reducedMotion = usePrefersReducedMotion();

  const [activeSection, setActiveSection] = useState<NavSectionKey>("informe");
  const [tableTab, setTableTab] = useState<ReportTableTab>("centros");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [report, setReport] = useState<GlosasReportResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(true);
  const [reportError, setReportError] = useState<string | null>(null);

  const [query, setQuery] = useState<ReportQueryState>(DEFAULT_QUERY);
  const [localFilters, setLocalFilters] = useState<LocalTableFilters>(
    DEFAULT_LOCAL_FILTERS
  );
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);

  const [analytics, setAnalytics] = useState<AnalyticsOverviewResponse | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [analyticsDays, setAnalyticsDays] = useState("30");

  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [exportToast, setExportToast] = useState<string | null>(null);
  const [hydratedUrl, setHydratedUrl] = useState(false);

  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const sidebarSearchRef = useRef<HTMLInputElement | null>(null);

  const fetchHealth = useCallback(async () => {
    try {
      const resp = await fetch("/api/v1/health", { cache: "no-store" });
      if (resp.ok) {
        const json = (await resp.json()) as HealthStatus;
        setHealth(json);
      }
    } catch {
      // ignore background health failure
    }
  }, []);

  const fetchReport = useCallback(
    async (
      targetQuery: ReportQueryState,
      targetLocal: LocalTableFilters,
      targetPage: number,
      targetPageSize: number
    ) => {
      setReportLoading(true);
      setReportError(null);
      try {
        const params = new URLSearchParams();
        params.set("periodicity", targetQuery.periodicity);
        params.set("mode", targetQuery.mode);
        params.set("group_by_entity", targetQuery.group_by_entity);
        params.set("entidad_filter", targetQuery.entidad_filter || "TODAS");
        params.set("page", String(targetPage));
        params.set("page_size", String(targetPageSize));

        if (targetQuery.fecha_desde && targetQuery.periodicity === "PERSONALIZADO") {
          params.set("fecha_desde", targetQuery.fecha_desde);
        }
        if (targetQuery.fecha_hasta && targetQuery.periodicity === "PERSONALIZADO") {
          params.set("fecha_hasta", targetQuery.fecha_hasta);
        }
        if (targetLocal.search.trim()) {
          params.set("search", targetLocal.search.trim());
        }
        if (targetLocal.estado !== "TODOS") {
          params.set("estado", targetLocal.estado);
        }
        if (targetLocal.tipo_servicio !== "TODOS") {
          params.set("tipo_servicio", targetLocal.tipo_servicio);
        }
        if (targetLocal.motivo_general !== "TODOS") {
          params.set("motivo_general", targetLocal.motivo_general);
        }

        const resp = await fetch(`/api/v1/glosas/report?${params.toString()}`, {
          cache: "no-store",
        });
        const data = await resp.json();
        if (!resp.ok) {
          throw new Error(data?.detail || data?.error || `HTTP ${resp.status}`);
        }
        const reportPayload = data as GlosasReportResponse;
        setReport(reportPayload);

        if (targetQuery.periodicity !== "PERSONALIZADO") {
          setQuery((prev) => ({
            ...prev,
            fecha_desde: reportPayload.meta.fecha_desde,
            fecha_hasta: reportPayload.meta.fecha_hasta,
          }));
        }
      } catch (err) {
        setReportError(
          err instanceof Error ? err.message : "Error cargando informe de glosas"
        );
      } finally {
        setReportLoading(false);
      }
    },
    []
  );

  const fetchAnalytics = useCallback(async (days: string) => {
    setAnalyticsLoading(true);
    try {
      const resp = await fetch(`/api/v1/analytics/overview?days=${days}`, {
        cache: "no-store",
      });
      if (resp.ok) {
        const json = (await resp.json()) as AnalyticsOverviewResponse;
        setAnalytics(json);
      }
    } catch {
      // handled gracefully by AnalyticsSection
    } finally {
      setAnalyticsLoading(false);
    }
  }, []);

  // Hydrate URL searchParams once on mount
  useEffect(() => {
    const initial = readInitialStateFromUrl();
    setActiveSection(initial.section);
    setTableTab(initial.tab);
    setQuery(initial.query);
    setLocalFilters(initial.local);
    setHydratedUrl(true);

    void fetchHealth();
    void fetchReport(initial.query, initial.local, 1, 50);
  }, [fetchHealth, fetchReport]);

  // Persist filters and active view to URL searchParams
  useEffect(() => {
    if (!hydratedUrl || typeof window === "undefined") return;
    const sp = new URLSearchParams();
    const activeTabKey =
      activeSection === "informe" ? tableTab : activeSection;
    sp.set("tab", activeTabKey);
    if (query.periodicity !== "MENSUAL") sp.set("periodicity", query.periodicity);
    if (query.mode !== "rolling") sp.set("mode", query.mode);
    if (query.periodicity === "PERSONALIZADO" && query.fecha_desde) {
      sp.set("desde", query.fecha_desde);
    }
    if (query.periodicity === "PERSONALIZADO" && query.fecha_hasta) {
      sp.set("hasta", query.fecha_hasta);
    }
    if (query.entidad_filter !== "TODAS") sp.set("entidad", query.entidad_filter);
    if (query.group_by_entity !== "entidad") {
      sp.set("agrupacion", query.group_by_entity);
    }
    if (localFilters.search.trim()) sp.set("q", localFilters.search.trim());
    if (localFilters.estado !== "TODOS") sp.set("estado", localFilters.estado);
    if (localFilters.tipo_servicio !== "TODOS") sp.set("tipo", localFilters.tipo_servicio);
    if (localFilters.motivo_general !== "TODOS") sp.set("motivo", localFilters.motivo_general);

    const qs = sp.toString();
    const nextUrl = `${window.location.pathname}${qs ? `?${qs}` : ""}`;
    window.history.replaceState(null, "", nextUrl);
  }, [activeSection, hydratedUrl, localFilters, query, tableTab]);

  useEffect(() => {
    if (activeSection === "trazabilidad" || activeSection === "telemetria") {
      void fetchAnalytics(analyticsDays);
    }
  }, [activeSection, analyticsDays, fetchAnalytics]);

  // Global keyboard shortcuts (Ctrl+K, Alt+1..7, Alt+R, ?)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT");

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
        return;
      }

      if (e.altKey && e.key >= "1" && e.key <= "7") {
        e.preventDefault();
        const tabOrder: ReportTableTab[] = [
          "centros",
          "detalle",
          "servicios",
          "diferencias",
          "motivos",
          "conceptos",
          "facturadores",
        ];
        const nextTab = tabOrder[Number(e.key) - 1];
        if (nextTab) {
          setActiveSection("informe");
          setTableTab(nextTab);
        }
        return;
      }

      if (e.altKey && e.key.toLowerCase() === "r") {
        e.preventDefault();
        void fetchReport(query, localFilters, page, pageSize);
        return;
      }

      if (!inInput && e.key === "?") {
        e.preventDefault();
        setShortcutsOpen((prev) => !prev);
      } else if (e.key === "Escape") {
        setShortcutsOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [fetchReport, localFilters, page, pageSize, query]);

  const handleQueryChange = (patch: Partial<ReportQueryState>) => {
    const next = { ...query, ...patch };
    setQuery(next);
    setPage(1);
    if (patch.periodicity !== "PERSONALIZADO" || (next.fecha_desde && next.fecha_hasta)) {
      void fetchReport(next, localFilters, 1, pageSize);
    }
  };

  const handleLocalFiltersChange = (patch: Partial<LocalTableFilters>) => {
    const next = { ...localFilters, ...patch };
    setLocalFilters(next);
    setPage(1);
    void fetchReport(query, next, 1, pageSize);
  };

  const handleResetAll = () => {
    const nextQuery = { ...query, entidad_filter: "TODAS" };
    setQuery(nextQuery);
    setLocalFilters(DEFAULT_LOCAL_FILTERS);
    setPage(1);
    void fetchReport(nextQuery, DEFAULT_LOCAL_FILTERS, 1, pageSize);
  };

  const handleApplyPreset = (preset: SavedFilterView) => {
    const nextQuery = { ...query, ...preset.query };
    const nextLocal = { ...localFilters, ...preset.localFilters };
    setQuery(nextQuery);
    setLocalFilters(nextLocal);
    setPage(1);
    void fetchReport(nextQuery, nextLocal, 1, pageSize);
  };

  const handleExport = (kind: "excel" | "pdf") => {
    const params = new URLSearchParams();
    params.set("periodicity", query.periodicity);
    params.set("mode", query.mode);
    params.set("group_by_entity", query.group_by_entity);
    params.set("entidad_filter", query.entidad_filter || "TODAS");
    if (query.fecha_desde && query.periodicity === "PERSONALIZADO") {
      params.set("fecha_desde", query.fecha_desde);
    }
    if (query.fecha_hasta && query.periodicity === "PERSONALIZADO") {
      params.set("fecha_hasta", query.fecha_hasta);
    }
    const label = kind === "excel" ? "Excel (.xlsx)" : "PDF ejecutivo";
    setExportToast(`Descargando ${label}...`);
    setTimeout(() => setExportToast(null), 3200);
    window.location.href = `/api/v1/glosas/export/${kind}?${params.toString()}`;
  };

  const activeKey: SidebarActiveKey =
    activeSection === "trazabilidad" || activeSection === "telemetria"
      ? activeSection
      : tableTab;

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Persistent Collapsible Sidebar with NIT Volume Bars */}
      <WorkspaceSidebar
        activeKey={activeKey}
        health={health}
        entidades={report?.entidades_catalogo_nit || []}
        selectedEntidad={query.entidad_filter}
        searchValue={localFilters.search}
        searchInputRef={sidebarSearchRef}
        collapsed={sidebarCollapsed}
        mobileOpen={mobileOpen}
        monthsCount={report?.diferencias_mensuales.length || 0}
        onToggleCollapse={() => setSidebarCollapsed((p) => !p)}
        onCloseMobile={() => setMobileOpen(false)}
        onSelectItem={(key) => {
          if (key === "trazabilidad" || key === "telemetria") {
            setActiveSection(key);
          } else {
            setActiveSection("informe");
            setTableTab(key);
          }
        }}
        onSelectEntidad={(filterKey) => {
          setActiveSection("informe");
          handleQueryChange({ entidad_filter: filterKey });
        }}
        onSearchChange={(val) => {
          setActiveSection("informe");
          handleLocalFiltersChange({ search: val });
        }}
        onRefresh={() => {
          if (activeSection === "informe") {
            void fetchReport(query, localFilters, page, pageSize);
          } else {
            void fetchAnalytics(analyticsDays);
          }
        }}
      />

      {/* Workspace Main Area */}
      <div className="flex h-screen min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg-canvas)]">
        {/* Single-line Context Header */}
        <header className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] px-5 py-2.5 lg:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Abrir navegacion"
              className="focus-ring-clinical flex h-8 w-8 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] text-[var(--text-primary)] lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>

            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
                <span>Glosaap</span>
                <ChevronRight className="h-3 w-3" aria-hidden="true" />
                <span>Clinica La Concepcion</span>
                <ChevronRight className="h-3 w-3" aria-hidden="true" />
                <span className="font-bold text-[var(--text-primary)]">
                  {VIEW_TITLES[activeKey]}
                </span>
              </div>

              <div className="mt-0.5 flex flex-wrap items-center gap-2.5">
                <h1 className="text-[18px] font-bold tracking-tight text-[var(--text-primary)]">
                  {VIEW_TITLES[activeKey]}
                </h1>

                {report && activeSection === "informe" && (
                  <span className="font-mono text-[11px] tabular-nums text-[var(--text-secondary)]">
                    {report.meta.fecha_desde} .. {report.meta.fecha_hasta} ·{" "}
                    {report.meta.database_name}
                  </span>
                )}

                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                    health?.sql.ok && !report?.meta.is_preview_data
                      ? "border-[var(--sev-low-border)] bg-[var(--sev-low-bg)] text-[var(--sev-low-fg)]"
                      : "border-[var(--sev-high-border)] bg-[var(--sev-high-bg)] text-[var(--sev-high-fg)]"
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      health?.sql.ok && !report?.meta.is_preview_data
                        ? "bg-[var(--sev-low-bar)]"
                        : "bg-[var(--sev-high-bar)]"
                    }`}
                  />
                  {health?.sql.ok && !report?.meta.is_preview_data
                    ? "Sincronizado"
                    : "Previsualizacion"}
                </span>
              </div>
            </div>
          </div>

          {/* Grouped Actions */}
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShortcutsOpen((p) => !p)}
              title="Atajos de teclado (?)"
              aria-label="Mostrar atajos de teclado"
              className="focus-ring-clinical inline-flex h-8 items-center gap-1 rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] px-2.5 text-xs font-semibold text-[var(--text-secondary)] hover:border-indigo-400 hover:text-indigo-600 dark:hover:text-indigo-300"
            >
              <Keyboard className="h-3.5 w-3.5 text-indigo-500" aria-hidden="true" />
              <span className="hidden sm:inline">Atajos</span>
            </button>

            <button
              type="button"
              onClick={() => {
                if (activeSection === "informe") {
                  void fetchReport(query, localFilters, page, pageSize);
                } else {
                  void fetchAnalytics(analyticsDays);
                }
              }}
              title="Actualizar (Alt+R)"
              className="focus-ring-clinical inline-flex h-8 items-center gap-1.5 rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] px-3 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-primary)] hover:text-[var(--accent-primary)]"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 text-[var(--accent-primary)] ${
                  (activeSection === "informe" ? reportLoading : analyticsLoading)
                    ? "animate-spin"
                    : ""
                }`}
                aria-hidden="true"
              />
              <span>Actualizar</span>
            </button>

            {activeSection === "informe" && (
              <>
                <button
                  type="button"
                  onClick={() => handleExport("pdf")}
                  className="focus-ring-clinical inline-flex h-8 items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50/70 px-3 text-xs font-semibold text-rose-700 transition-colors hover:bg-rose-100 dark:border-rose-500/40 dark:bg-rose-950/50 dark:text-rose-300 dark:hover:bg-rose-950/80"
                >
                  <Download className="h-3.5 w-3.5 text-rose-600 dark:text-rose-400" aria-hidden="true" />
                  <span>PDF</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleExport("excel")}
                  className="focus-ring-clinical inline-flex h-8 items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-emerald-700"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Exportar Excel</span>
                </button>
              </>
            )}
          </div>
        </header>

        {/* Scrollable Content Workspace */}
        {activeSection === "informe" ? (
          <>
            <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 lg:px-6">
              {/* Compact FilterBar with Mis Vistas + Slide-Over Drawer */}
              <FilterBar
                query={query}
                localFilters={localFilters}
                entidades={report?.entidades_catalogo_nit || []}
                availableFilters={
                  report?.available_filters || {
                    estados: [],
                    tipos_servicio: [],
                    motivos_general: [],
                  }
                }
                searchInputRef={searchInputRef}
                onQueryChange={handleQueryChange}
                onLocalFiltersChange={handleLocalFiltersChange}
                onApplyPreset={handleApplyPreset}
                onResetAll={handleResetAll}
              />

              {/* Error State with Retry */}
              {reportError && (
                <div
                  role="alert"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-4 py-3 text-xs text-[var(--sev-critical-fg)]"
                >
                  <div className="flex items-center gap-2">
                    <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>
                      <strong>No se pudo consultar el reporte:</strong> {reportError}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => void fetchReport(query, localFilters, page, pageSize)}
                    className="focus-ring-clinical inline-flex items-center gap-1 rounded-xl border border-[var(--sev-critical-border)] bg-[var(--bg-canvas)] px-3 py-1 font-bold text-[var(--sev-critical-fg)] hover:opacity-90"
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    Reintentar
                  </button>
                </div>
              )}

              {/* Content or Shape-Accurate Skeletons */}
              {reportLoading && !report ? (
                <div className="space-y-4">
                  <KpiStripSkeleton />
                  <InsightBannerSkeleton />
                  <ParetoChartSkeleton />
                  <TableRowsSkeleton rows={7} />
                </div>
              ) : report ? (
                tableTab === "centros" ? (
                  <CentrosCostoScreen
                    report={report}
                    filters={localFilters}
                    onFilterMotivo={(motCodigo) =>
                      handleLocalFiltersChange({ motivo_general: motCodigo })
                    }
                    onFilterToCentroDetail={(centroNombre) => {
                      setTableTab("detalle");
                      handleLocalFiltersChange({ search: centroNombre });
                    }}
                    onResetFilters={handleResetAll}
                  />
                ) : (
                  <div className="flex min-h-[420px] flex-col">
                    <DataWorkspaceTable
                      report={report}
                      activeTab={tableTab}
                      filters={localFilters}
                      onQuickPeriodicity={(period) =>
                        handleQueryChange({ periodicity: period })
                      }
                    />
                  </div>
                )
              ) : null}
            </div>

            {/* Bottom Pagination Footer for Detalle */}
            {report && tableTab === "detalle" && (
              <PaginationFooter
                page={report.registros_page.page}
                pageSize={pageSize}
                totalPages={report.registros_page.total_pages}
                totalFiltered={report.registros_page.total_filtered}
                onPageChange={(nextPage) => {
                  setPage(nextPage);
                  void fetchReport(query, localFilters, nextPage, pageSize);
                }}
                onPageSizeChange={(nextSize) => {
                  setPageSize(nextSize);
                  setPage(1);
                  void fetchReport(query, localFilters, 1, nextSize);
                }}
              />
            )}
          </>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col p-5 lg:p-6">
            <AnalyticsSection
              mode={activeSection}
              data={analytics}
              loading={analyticsLoading}
              days={analyticsDays}
              onDaysChange={(nextDays) => setAnalyticsDays(nextDays)}
              onRefresh={() => void fetchAnalytics(analyticsDays)}
            />
          </div>
        )}
      </div>

      {/* Keyboard Shortcuts Help Popover */}
      <AnimatePresence>
        {shortcutsOpen && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 p-4"
            role="dialog"
            aria-modal="true"
            aria-label="Atajos de teclado"
          >
            <motion.div
              initial={reducedMotion ? false : { opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0 }}
              transition={TRANSITION_FAST}
              style={{ boxShadow: "var(--shadow-popover)" }}
              className="w-full max-w-md rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-5 text-xs"
            >
              <div className="mb-3 flex items-center justify-between border-b border-[var(--border-subtle)] pb-2">
                <span className="font-bold text-[var(--text-primary)]">
                  Atajos de Teclado
                </span>
                <button
                  type="button"
                  onClick={() => setShortcutsOpen(false)}
                  aria-label="Cerrar ayuda"
                  className="focus-ring-clinical rounded-lg p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="space-y-2">
                {[
                  ["Ctrl + K", "Enfocar busqueda global"],
                  ["Alt + 1", "Ir a Centros de Costo"],
                  ["Alt + 2 .. 7", "Cambiar entre vistas de informe"],
                  ["Alt + R", "Actualizar datos del corte"],
                  ["?", "Abrir o cerrar esta guia"],
                  ["Esc", "Cerrar paneles o ayuda"],
                ].map(([keyCombo, desc]) => (
                  <div key={keyCombo} className="flex items-center justify-between">
                    <span className="text-[var(--text-secondary)]">{desc}</span>
                    <kbd className="rounded-md border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2 py-0.5 font-mono text-[11px] font-bold text-[var(--text-primary)]">
                      {keyCombo}
                    </kbd>
                  </div>
                ))}
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Export Confirmation Toast */}
      <AnimatePresence>
        {exportToast && (
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            transition={TRANSITION_FAST}
            style={{ boxShadow: "var(--shadow-popover)" }}
            className="fixed bottom-4 right-4 z-50 flex items-center gap-2 rounded-2xl border border-emerald-500 bg-[var(--bg-surface-elevated)] px-4 py-2.5 text-xs font-semibold text-[var(--text-primary)]"
          >
            <CheckCircle2 className="h-4 w-4 text-[var(--sev-low-bar)]" aria-hidden="true" />
            <span>{exportToast}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
