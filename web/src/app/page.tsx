"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  FileSpreadsheet,
  Keyboard,
  Menu,
  PanelLeft,
  RefreshCw,
  RotateCcw,
  Search,
  X,
} from "lucide-react";
import type {
  AnalyticsOverviewResponse,
  DevolucionesResponse,
  GlosasReportResponse,
  HealthStatus,
  InventarioGestionResponse,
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
import { EntityDropdown } from "@/components/ui/EntityDropdown";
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
  conceptos: "Top Conceptos de Objeción",
  facturadores: "Por Facturador",
  devoluciones: "Devoluciones de Facturas",
  inventario: "Inventario y Gestión (Aceptadas / Conciliación)",
  recaudo: "Recaudo Efectivo, Reincidencia y Compromisos",
  trazabilidad: "Trazabilidad de Lotes",
  telemetria: "Telemetría del Sistema",
};

const VALID_TABS: SidebarActiveKey[] = [
  "centros",
  "detalle",
  "servicios",
  "diferencias",
  "motivos",
  "conceptos",
  "facturadores",
  "devoluciones",
  "inventario",
  "recaudo",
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
    tabValid === "trazabilidad" ||
    tabValid === "telemetria" ||
    tabValid === "devoluciones" ||
    tabValid === "inventario" ||
    tabValid === "recaudo"
      ? tabValid
      : "informe";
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

  const [inventarioData, setInventarioData] =
    useState<InventarioGestionResponse | null>(null);
  const [inventarioLoading, setInventarioLoading] = useState(false);
  const [inventarioError, setInventarioError] = useState<string | null>(null);

  const [recaudoData, setRecaudoData] =
    useState<RecaudoReincidenciaResponse | null>(null);
  const [recaudoLoading, setRecaudoLoading] = useState(false);
  const [recaudoError, setRecaudoError] = useState<string | null>(null);

  const [devolucionesData, setDevolucionesData] =
    useState<DevolucionesResponse | null>(null);
  const [devolucionesLoading, setDevolucionesLoading] = useState(false);
  const [devolucionesError, setDevolucionesError] = useState<string | null>(null);

  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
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
    if (!hydratedUrl) return;
    if (activeSection === "trazabilidad" || activeSection === "telemetria") {
      void fetchAnalytics(analyticsDays);
    }
  }, [activeSection, analyticsDays, fetchAnalytics, hydratedUrl]);

  const fetchInventarioGestion = useCallback(async (targetQuery: ReportQueryState) => {
    setInventarioLoading(true);
    setInventarioError(null);
    try {
      const params = new URLSearchParams();
      params.set("periodicity", targetQuery.periodicity);
      params.set("mode", targetQuery.mode);
      params.set("group_by_entity", targetQuery.group_by_entity);
      params.set("entidad_filter", targetQuery.entidad_filter || "TODAS");
      if (targetQuery.fecha_desde && targetQuery.periodicity === "PERSONALIZADO") {
        params.set("fecha_desde", targetQuery.fecha_desde);
      }
      if (targetQuery.fecha_hasta && targetQuery.periodicity === "PERSONALIZADO") {
        params.set("fecha_hasta", targetQuery.fecha_hasta);
      }
      const resp = await fetch(`/api/v1/glosas/inventario-gestion?${params.toString()}`, {
        cache: "no-store",
      });
      if (!resp.ok) {
        throw new Error(`Error HTTP ${resp.status}`);
      }
      const json = (await resp.json()) as InventarioGestionResponse;
      if (json.connected === false && json.error) {
        throw new Error(json.error);
      }
      setInventarioData(json);
    } catch (err) {
      setInventarioError(err instanceof Error ? err.message : "Error cargando inventario");
    } finally {
      setInventarioLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "inventario") {
      void fetchInventarioGestion(query);
    }
  }, [activeSection, fetchInventarioGestion, hydratedUrl, query]);

  const fetchRecaudoReincidencia = useCallback(async (targetQuery: ReportQueryState) => {
    setRecaudoLoading(true);
    setRecaudoError(null);
    try {
      const params = new URLSearchParams();
      params.set("periodicity", targetQuery.periodicity);
      params.set("mode", targetQuery.mode);
      params.set("group_by_entity", targetQuery.group_by_entity);
      params.set("entidad_filter", targetQuery.entidad_filter || "TODAS");
      if (targetQuery.fecha_desde && targetQuery.periodicity === "PERSONALIZADO") {
        params.set("fecha_desde", targetQuery.fecha_desde);
      }
      if (targetQuery.fecha_hasta && targetQuery.periodicity === "PERSONALIZADO") {
        params.set("fecha_hasta", targetQuery.fecha_hasta);
      }
      const resp = await fetch(`/api/v1/glosas/recaudo-reincidencia?${params.toString()}`, {
        cache: "no-store",
      });
      if (!resp.ok) {
        throw new Error(`Error HTTP ${resp.status}`);
      }
      const json = (await resp.json()) as RecaudoReincidenciaResponse;
      if (json.connected === false && json.error) {
        throw new Error(json.error);
      }
      setRecaudoData(json);
    } catch (err) {
      setRecaudoError(err instanceof Error ? err.message : "Error cargando recaudo");
    } finally {
      setRecaudoLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "recaudo") {
      void fetchRecaudoReincidencia(query);
    }
  }, [activeSection, fetchRecaudoReincidencia, hydratedUrl, query]);

  const fetchDevoluciones = useCallback(async (targetQuery: ReportQueryState) => {
    setDevolucionesLoading(true);
    setDevolucionesError(null);
    try {
      const params = new URLSearchParams();
      params.set("periodicity", targetQuery.periodicity);
      params.set("mode", targetQuery.mode);
      params.set("group_by_entity", targetQuery.group_by_entity);
      params.set("entidad_filter", targetQuery.entidad_filter || "TODAS");
      if (targetQuery.fecha_desde && targetQuery.periodicity === "PERSONALIZADO") {
        params.set("fecha_desde", targetQuery.fecha_desde);
      }
      if (targetQuery.fecha_hasta && targetQuery.periodicity === "PERSONALIZADO") {
        params.set("fecha_hasta", targetQuery.fecha_hasta);
      }
      const resp = await fetch(`/api/v1/glosas/devoluciones?${params.toString()}`, {
        cache: "no-store",
      });
      if (!resp.ok) {
        throw new Error(`Error HTTP ${resp.status}`);
      }
      const json = (await resp.json()) as DevolucionesResponse;
      if (json.connected === false && json.error) {
        throw new Error(json.error);
      }
      setDevolucionesData(json);
    } catch (err) {
      setDevolucionesError(err instanceof Error ? err.message : "Error cargando devoluciones");
    } finally {
      setDevolucionesLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!hydratedUrl) return;
    if (activeSection === "devoluciones") {
      void fetchDevoluciones(query);
    }
  }, [activeSection, fetchDevoluciones, hydratedUrl, query]);

  // Global keyboard shortcuts (Ctrl+K, Alt+1..7, Alt+R, ?)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setExportMenuOpen(false);
        setShortcutsOpen(false);
      }
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT");

      if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (!inInput && e.key === "/")) {
        e.preventDefault();
        searchInputRef.current?.focus();
        return;
      }

      if (e.altKey && e.key >= "1" && e.key <= "8") {
        e.preventDefault();
        if (e.key === "8") {
          setActiveSection("devoluciones");
          return;
        }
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
        {/* Minimalist Executive Topbar (~52px) */}
        <header className="flex h-[52px] shrink-0 items-center justify-between gap-3 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 lg:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Abrir navegación"
              className="focus-ring-clinical flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-primary)] lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => setSidebarCollapsed((p) => !p)}
              title={sidebarCollapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
              aria-label="Alternar barra lateral"
              className="focus-ring-clinical hidden h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] lg:flex"
            >
              <PanelLeft className="h-4 w-4" />
            </button>

            <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-xs">
              <button
                type="button"
                onClick={() => {
                  setActiveSection("informe");
                  setTableTab("centros");
                }}
                className="font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                Inicio
              </button>
              <ChevronRight className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
              <span className="truncate font-semibold text-[var(--text-primary)]">
                {VIEW_TITLES[activeKey]}
              </span>
            </nav>
          </div>

          {/* Right Global Controls */}
          <div className="flex items-center gap-2">
            {/* Global Search */}
            <div className="relative hidden w-56 md:block xl:w-64">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[var(--text-muted)]"
                aria-hidden="true"
              />
              <input
                ref={searchInputRef}
                type="text"
                value={localFilters.search}
                onChange={(e) => {
                  if (activeSection !== "informe") setActiveSection("informe");
                  handleLocalFiltersChange({ search: e.target.value });
                }}
                placeholder="Buscar factura, centro, motivo..."
                aria-label="Búsqueda global"
                className="focus-ring-clinical h-8 w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] pl-8 pr-12 text-xs text-[var(--text-primary)] transition-colors focus:border-[var(--accent-primary)] focus:bg-[var(--bg-surface-elevated)]"
              />
              {localFilters.search ? (
                <button
                  type="button"
                  onClick={() => handleLocalFiltersChange({ search: "" })}
                  aria-label="Limpiar búsqueda"
                  className="focus-ring-clinical absolute right-2 top-2 rounded-full p-0.5 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              ) : (
                <span className="pointer-events-none absolute right-2 top-1.5 rounded border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-muted)]">
                  Ctrl K
                </span>
              )}
            </div>

            {/* Searchable EPS / NIT Dropdown */}
            {(report?.entidades_catalogo_nit?.length ?? 0) > 0 && (
              <EntityDropdown
                entidades={report?.entidades_catalogo_nit || []}
                value={query.entidad_filter || "TODAS"}
                onChange={(filterKey) => {
                  if (activeSection !== "informe") setActiveSection("informe");
                  handleQueryChange({ entidad_filter: filterKey });
                }}
              />
            )}

            <button
              type="button"
              onClick={() => setShortcutsOpen((p) => !p)}
              title="Atajos de teclado (?)"
              aria-label="Mostrar atajos de teclado"
              className="focus-ring-clinical inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
            >
              <Keyboard className="h-3.5 w-3.5" aria-hidden="true" />
            </button>

            <button
              type="button"
              onClick={() => {
                if (activeSection === "informe") {
                  void fetchReport(query, localFilters, page, pageSize);
                } else if (activeSection === "devoluciones") {
                  void fetchDevoluciones(query);
                } else if (activeSection === "inventario") {
                  void fetchInventarioGestion(query);
                } else if (activeSection === "recaudo") {
                  void fetchRecaudoReincidencia(query);
                } else {
                  void fetchAnalytics(analyticsDays);
                }
              }}
              title="Actualizar datos (Alt+R)"
              aria-label="Actualizar datos"
              className="focus-ring-clinical inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--accent-primary)]"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${
                  (activeSection === "informe" ? reportLoading : analyticsLoading)
                    ? "animate-spin text-[var(--accent-primary)]"
                    : ""
                }`}
                aria-hidden="true"
              />
            </button>

            {activeSection === "informe" && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setExportMenuOpen((p) => !p)}
                  aria-expanded={exportMenuOpen}
                  className="focus-ring-clinical inline-flex h-8 items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-3 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-hover)]"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Exportar</span>
                  <ChevronDown className="h-3.5 w-3.5 opacity-90" aria-hidden="true" />
                </button>

                <AnimatePresence>
                  {exportMenuOpen && (
                    <motion.div
                      initial={reducedMotion ? false : { opacity: 0, y: 4 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={reducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
                      transition={TRANSITION_FAST}
                      style={{ boxShadow: "var(--shadow-popover)" }}
                      className="absolute right-0 top-10 z-40 w-48 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-1.5 text-xs"
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setExportMenuOpen(false);
                          handleExport("excel");
                        }}
                        className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left font-medium text-[var(--text-primary)] hover:bg-[var(--accent-soft)] hover:text-[var(--accent-primary)]"
                      >
                        <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                        <span>Excel completo (.xlsx)</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setExportMenuOpen(false);
                          handleExport("pdf");
                        }}
                        className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left font-medium text-[var(--text-primary)] hover:bg-[var(--accent-soft)] hover:text-[var(--accent-primary)]"
                      >
                        <Download className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                        <span>Resumen ejecutivo (PDF)</span>
                      </button>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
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
        ) : activeSection === "devoluciones" ? (
          <div className="flex-1 overflow-y-auto px-5 py-4 lg:px-6">
            <DevolucionesView
              data={devolucionesData}
              loading={devolucionesLoading}
              error={devolucionesError}
              onRetry={() => void fetchDevoluciones(query)}
            />
          </div>
        ) : activeSection === "inventario" ? (
          <div className="flex-1 overflow-y-auto px-5 py-4 lg:px-6">
            <GestionResultadosView
              data={inventarioData}
              loading={inventarioLoading}
              error={inventarioError}
              onRetry={() => void fetchInventarioGestion(query)}
            />
          </div>
        ) : activeSection === "recaudo" ? (
          <div className="flex-1 overflow-y-auto px-5 py-4 lg:px-6">
            <RecaudoReincidenciaView
              data={recaudoData}
              loading={recaudoLoading}
              error={recaudoError}
              onRetry={() => void fetchRecaudoReincidencia(query)}
            />
          </div>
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
