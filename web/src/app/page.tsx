"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { StateMessage } from "@/components/ui/StateMessage";
import type {
  AnalyticsOverviewResponse,
  DevolucionesResponse,
  InventarioGestionResponse,
  LocalTableFilters,
  NavSectionKey,
  RecaudoReincidenciaResponse,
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
import { DevolucionesView } from "@/components/DevolucionesView";
import { GestionResultadosView } from "@/components/GestionResultadosView";
import { RecaudoReincidenciaView } from "@/components/RecaudoReincidenciaView";
import { FilterBar, type SavedFilterView } from "@/components/ui/FilterBar";
import {
  InsightBannerSkeleton,
  KpiStripSkeleton,
  ParetoChartSkeleton,
  TableRowsSkeleton,
} from "@/components/ui/SkeletonLoaders";
import { AppTopBar } from "@/components/shell/AppTopBar";
import { ExportToasts, ShortcutsDialog } from "@/components/shell/Overlays";
import { usePrefersReducedMotion } from "@/lib/motion";
import type { ReportQueryState } from "@/components/ReportFiltersBar";
import { buildQueryParams } from "@/hooks/requestUtils";
import { DEFAULT_LOCAL_FILTERS, DEFAULT_QUERY } from "@/hooks/reportConstants";
import { useReportData } from "@/hooks/useReportData";
import { useSectionData } from "@/hooks/useSectionData";
import { useUrlSync } from "@/hooks/useUrlSync";
import { useShortcuts } from "@/hooks/useShortcuts";
import { useExport } from "@/hooks/useExport";
import { useHealth } from "@/hooks/useHealth";

function buildAnalyticsParams(days: string): URLSearchParams {
  const params = new URLSearchParams();
  params.set("days", days);
  return params;
}

export default function HomePage() {
  const reducedMotion = usePrefersReducedMotion();

  const [activeSection, setActiveSection] = useState<NavSectionKey>("informe");
  const [tableTab, setTableTab] = useState<ReportTableTab>("centros");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const [query, setQuery] = useState<ReportQueryState>(DEFAULT_QUERY);
  const [localFilters, setLocalFilters] = useState<LocalTableFilters>(
    DEFAULT_LOCAL_FILTERS
  );
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [analyticsDays, setAnalyticsDays] = useState("30");
  const [shortcutsOpen, setShortcutsOpen] = useState(false);

  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const sidebarSearchRef = useRef<HTMLInputElement | null>(null);

  const { health, fetchHealth } = useHealth();
  const {
    report,
    reportLoading,
    reportError,
    reportSqlDown,
    fetchReport,
    debounceSearch,
    cancelSearchDebounce,
  } = useReportData(setQuery);

  useEffect(() => {
    return () => {
      cancelSearchDebounce();
    };
  }, [cancelSearchDebounce]);

  const {
    data: analytics,
    loading: analyticsLoading,
    error: analyticsError,
    sqlDown: analyticsSqlDown,
    fetchData: fetchAnalytics,
    abortIfPending: abortAnalytics,
  } = useSectionData<AnalyticsOverviewResponse, string>(
    "/api/v1/analytics/overview",
    "Error cargando telemetría",
    buildAnalyticsParams
  );
  const {
    data: inventarioData,
    loading: inventarioLoading,
    error: inventarioError,
    sqlDown: inventarioSqlDown,
    fetchData: fetchInventarioGestion,
    abortIfPending: abortInventario,
  } = useSectionData<InventarioGestionResponse, ReportQueryState>(
    "/api/v1/glosas/inventario-gestion",
    "Error cargando inventario",
    buildQueryParams
  );
  const {
    data: recaudoData,
    loading: recaudoLoading,
    error: recaudoError,
    sqlDown: recaudoSqlDown,
    fetchData: fetchRecaudoReincidencia,
    abortIfPending: abortRecaudo,
  } = useSectionData<RecaudoReincidenciaResponse, ReportQueryState>(
    "/api/v1/glosas/recaudo-reincidencia",
    "Error cargando recaudo",
    buildQueryParams
  );
  const {
    data: devolucionesData,
    loading: devolucionesLoading,
    error: devolucionesError,
    sqlDown: devolucionesSqlDown,
    fetchData: fetchDevoluciones,
    abortIfPending: abortDevoluciones,
  } = useSectionData<DevolucionesResponse, ReportQueryState>(
    "/api/v1/glosas/devoluciones",
    "Error cargando devoluciones",
    buildQueryParams
  );

  const {
    exportMenuOpen,
    setExportMenuOpen,
    exportMenuRef,
    exportToast,
    exportError,
    setExportError,
    handleExport,
  } = useExport(query);

  // Leaving a section aborts that section's in-flight request (report is shared, kept)
  useEffect(() => {
    if (activeSection !== "devoluciones") abortDevoluciones();
    if (activeSection !== "inventario") abortInventario();
    if (activeSection !== "recaudo") abortRecaudo();
    if (activeSection !== "trazabilidad" && activeSection !== "telemetria") abortAnalytics();
  }, [activeSection, abortAnalytics, abortDevoluciones, abortInventario, abortRecaudo]);

  const handleHydrated = useCallback(
    (initialQuery: ReportQueryState, initialLocal: LocalTableFilters) => {
      void fetchHealth();
      void fetchReport(initialQuery, initialLocal, 1, 50);
    },
    [fetchHealth, fetchReport]
  );

  const { hydratedUrl } = useUrlSync({
    activeSection,
    tableTab,
    query,
    localFilters,
    setActiveSection,
    setTableTab,
    setQuery,
    setLocalFilters,
    onHydrated: handleHydrated,
  });

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "trazabilidad" || activeSection === "telemetria") {
      void fetchAnalytics(analyticsDays);
    }
  }, [activeSection, analyticsDays, fetchAnalytics, hydratedUrl]);

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "inventario") {
      void fetchInventarioGestion(query);
    }
  }, [activeSection, fetchInventarioGestion, hydratedUrl, query]);

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "recaudo") {
      void fetchRecaudoReincidencia(query);
    }
  }, [activeSection, fetchRecaudoReincidencia, hydratedUrl, query]);

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "devoluciones") {
      void fetchDevoluciones(query);
    }
  }, [activeSection, fetchDevoluciones, hydratedUrl, query]);

  const refreshActiveSection = useCallback(() => {
    switch (activeSection) {
      case "informe":
        void fetchReport(query, localFilters, page, pageSize, true);
        break;
      case "devoluciones":
        void fetchDevoluciones(query, true);
        break;
      case "inventario":
        void fetchInventarioGestion(query, true);
        break;
      case "recaudo":
        void fetchRecaudoReincidencia(query, true);
        break;
      default:
        void fetchAnalytics(analyticsDays, true);
    }
  }, [
    activeSection,
    analyticsDays,
    fetchAnalytics,
    fetchDevoluciones,
    fetchInventarioGestion,
    fetchRecaudoReincidencia,
    fetchReport,
    localFilters,
    page,
    pageSize,
    query,
  ]);

  const activeLoading =
    activeSection === "informe"
      ? reportLoading
      : activeSection === "devoluciones"
      ? devolucionesLoading
      : activeSection === "inventario"
      ? inventarioLoading
      : activeSection === "recaudo"
      ? recaudoLoading
      : analyticsLoading;

  useShortcuts({
    onEscape: () => {
      setExportMenuOpen(false);
      setShortcutsOpen(false);
    },
    onFocusSearch: () => searchInputRef.current?.focus(),
    onSelectDevoluciones: () => setActiveSection("devoluciones"),
    onSelectReportTab: (nextTab) => {
      setActiveSection("informe");
      setTableTab(nextTab);
    },
    onRefresh: refreshActiveSection,
    onToggleHelp: () => setShortcutsOpen((prev) => !prev),
  });

  const handleQueryChange = (patch: Partial<ReportQueryState>) => {
    cancelSearchDebounce();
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
    const onlySearch = Object.keys(patch).every((k) => k === "search");
    if (onlySearch) {
      debounceSearch(() => {
        void fetchReport(query, next, 1, pageSize);
      });
    } else {
      cancelSearchDebounce();
      void fetchReport(query, next, 1, pageSize);
    }
  };

  const handleResetAll = () => {
    cancelSearchDebounce();
    const nextQuery = { ...query, entidad_filter: "TODAS" };
    setQuery(nextQuery);
    setLocalFilters(DEFAULT_LOCAL_FILTERS);
    setPage(1);
    void fetchReport(nextQuery, DEFAULT_LOCAL_FILTERS, 1, pageSize);
  };

  const hasTableFilters =
    localFilters.search.trim() !== "" ||
    localFilters.estado !== "TODOS" ||
    localFilters.tipo_servicio !== "TODOS" ||
    localFilters.motivo_general !== "TODOS";
  const clearTableFilters = hasTableFilters
    ? () => handleLocalFiltersChange(DEFAULT_LOCAL_FILTERS)
    : undefined;
  const clearEntity = query.entidad_filter !== "TODAS" ? handleResetAll : undefined;

  const handleApplyPreset = (preset: SavedFilterView) => {
    cancelSearchDebounce();
    const nextQuery = { ...query, ...preset.query };
    const nextLocal = { ...localFilters, ...preset.localFilters };
    setQuery(nextQuery);
    setLocalFilters(nextLocal);
    setPage(1);
    void fetchReport(nextQuery, nextLocal, 1, pageSize);
  };

  const activeKey: SidebarActiveKey =
    activeSection === "trazabilidad" ||
    activeSection === "telemetria" ||
    activeSection === "devoluciones" ||
    activeSection === "inventario" ||
    activeSection === "recaudo"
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
          if (
            key === "trazabilidad" ||
            key === "telemetria" ||
            key === "devoluciones" ||
            key === "inventario" ||
            key === "recaudo"
          ) {
            setActiveSection(key);
          } else {
            setActiveSection("informe");
            setTableTab(key);
          }
        }}
        onSelectEntidad={(filterKey) => {
          handleQueryChange({ entidad_filter: filterKey });
        }}
        onSearchChange={(val) => {
          setActiveSection("informe");
          handleLocalFiltersChange({ search: val });
        }}
        onRefresh={refreshActiveSection}
      />

      {/* Workspace Main Area */}
      <div className="flex h-screen min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg-canvas)]">
        {/* Minimalist Executive Topbar (~52px) */}
        <AppTopBar
          activeKey={activeKey}
          activeSection={activeSection}
          activeLoading={activeLoading}
          reducedMotion={reducedMotion}
          sidebarCollapsed={sidebarCollapsed}
          searchValue={localFilters.search}
          searchInputRef={searchInputRef}
          entidades={report?.entidades_catalogo_nit || []}
          selectedEntidad={query.entidad_filter}
          exportMenuOpen={exportMenuOpen}
          exportMenuRef={exportMenuRef}
          onOpenMobile={() => setMobileOpen(true)}
          onToggleSidebar={() => setSidebarCollapsed((p) => !p)}
          onGoHome={() => {
            setActiveSection("informe");
            setTableTab("centros");
          }}
          onSearchChange={(value) => {
            if (activeSection !== "informe") setActiveSection("informe");
            handleLocalFiltersChange({ search: value });
          }}
          onClearSearch={() => handleLocalFiltersChange({ search: "" })}
          onEntidadChange={(filterKey) => {
            handleQueryChange({ entidad_filter: filterKey });
          }}
          onToggleShortcuts={() => setShortcutsOpen((p) => !p)}
          onRefresh={refreshActiveSection}
          onToggleExportMenu={() => setExportMenuOpen((p) => !p)}
          onExport={(kind) => {
            setExportMenuOpen(false);
            void handleExport(kind);
          }}
        />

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

              {/* Content, Error, or Shape-Accurate Skeletons */}
              {/* Esqueleto solo en la primera carga; en recargas se atenúa el contenido actual. */}
              {!report && !reportError ? (
                <div className="space-y-4">
                  <KpiStripSkeleton />
                  <InsightBannerSkeleton />
                  <ParetoChartSkeleton />
                  <TableRowsSkeleton rows={7} />
                </div>
              ) : reportError ? (
                <StateMessage
                  variant="error"
                  sqlDown={reportSqlDown}
                  message={reportError}
                  onRetry={refreshActiveSection}
                />
              ) : report ? (
                <div
                  aria-busy={reportLoading}
                  className={reportLoading ? "pointer-events-none opacity-60 transition-opacity" : "transition-opacity"}
                >
                {tableTab === "centros" ? (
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
                    onResetFilters={clearEntity}
                    onClearTableFilters={clearTableFilters}
                    onDevoluciones={() => setActiveSection("devoluciones")}
                  />
                ) : (
                  <div className="flex min-h-[420px] flex-col">
                    <DataWorkspaceTable
                      report={report}
                      activeTab={tableTab}
                      filters={localFilters}
                      onResetFilters={clearEntity}
                      onClearTableFilters={clearTableFilters}
                      onQuickPeriodicity={(period) =>
                        handleQueryChange({ periodicity: period })
                      }
                    />
                  </div>
                )}
                </div>
              ) : null}
            </div>

            {/* Bottom Pagination Footer for Detalle */}
            {report && !reportError && tableTab === "detalle" && (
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
        ) : activeSection === "devoluciones" ? (
          <div className="flex-1 overflow-y-auto px-5 py-4 lg:px-6">
            <DevolucionesView
              data={devolucionesData}
              loading={devolucionesLoading}
              error={devolucionesError}
              sqlDown={devolucionesSqlDown}
              onRetry={refreshActiveSection}
              onResetFilters={clearEntity}
            />
          </div>
        ) : activeSection === "inventario" ? (
          <div className="flex-1 overflow-y-auto px-5 py-4 lg:px-6">
            <GestionResultadosView
              data={inventarioData}
              loading={inventarioLoading}
              error={inventarioError}
              sqlDown={inventarioSqlDown}
              onRetry={refreshActiveSection}
              onResetFilters={clearEntity}
            />
          </div>
        ) : activeSection === "recaudo" ? (
          <div className="flex-1 overflow-y-auto px-5 py-4 lg:px-6">
            <RecaudoReincidenciaView
              data={recaudoData}
              loading={recaudoLoading}
              error={recaudoError}
              sqlDown={recaudoSqlDown}
              onRetry={refreshActiveSection}
              onResetFilters={clearEntity}
            />
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col p-5 lg:p-6">
            {!analytics && !analyticsError ? (
              <div className="space-y-4">
                <KpiStripSkeleton />
                <TableRowsSkeleton rows={6} />
              </div>
            ) : analyticsError || analytics?.connected === false ? (
              <StateMessage
                variant="error"
                sqlDown={analyticsSqlDown || (!analyticsError && analytics?.connected === false)}
                message={
                  analyticsError ||
                  analytics?.status_message ||
                  "No se pudo completar la consulta."
                }
                onRetry={refreshActiveSection}
              />
            ) : (
              <AnalyticsSection
                mode={activeSection}
                data={analytics}
                loading={analyticsLoading}
                days={analyticsDays}
                onDaysChange={(nextDays) => setAnalyticsDays(nextDays)}
                onRefresh={() => void fetchAnalytics(analyticsDays, true)}
              />
            )}
          </div>
        )}
      </div>

      <ShortcutsDialog
        open={shortcutsOpen}
        reducedMotion={reducedMotion}
        onClose={() => setShortcutsOpen(false)}
      />

      <ExportToasts
        exportError={exportError}
        exportToast={exportToast}
        reducedMotion={reducedMotion}
        onDismissError={() => setExportError(null)}
      />
    </div>
  );
}
