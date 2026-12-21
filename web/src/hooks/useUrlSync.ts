"use client";

import { useEffect, useState } from "react";
import type React from "react";
import type { NavSectionKey } from "@/lib/types";
import type { SidebarActiveKey } from "@/components/WorkspaceSidebar";
import type { ReportTableTab } from "@/components/DataWorkspaceTable";
import type { ReportQueryState } from "@/components/ReportFiltersBar";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import {
  DEFAULT_LOCAL_FILTERS,
  DEFAULT_QUERY,
  VALID_TABS,
} from "@/hooks/reportConstants";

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

interface UseUrlSyncArgs {
  activeSection: NavSectionKey;
  tableTab: ReportTableTab;
  query: ReportQueryState;
  localFilters: LocalTableFilters;
  setActiveSection: React.Dispatch<React.SetStateAction<NavSectionKey>>;
  setTableTab: React.Dispatch<React.SetStateAction<ReportTableTab>>;
  setQuery: React.Dispatch<React.SetStateAction<ReportQueryState>>;
  setLocalFilters: React.Dispatch<React.SetStateAction<LocalTableFilters>>;
  // Must be a stable reference; runs once right after hydration
  onHydrated: (query: ReportQueryState, local: LocalTableFilters) => void;
}

export function useUrlSync({
  activeSection,
  tableTab,
  query,
  localFilters,
  setActiveSection,
  setTableTab,
  setQuery,
  setLocalFilters,
  onHydrated,
}: UseUrlSyncArgs): { hydratedUrl: boolean } {
  const [hydratedUrl, setHydratedUrl] = useState(false);

  // Hydrate URL searchParams once on mount
  useEffect(() => {
    const initial = readInitialStateFromUrl();
    setActiveSection(initial.section);
    setTableTab(initial.tab);
    setQuery(initial.query);
    setLocalFilters(initial.local);
    setHydratedUrl(true);

    onHydrated(initial.query, initial.local);
  }, [onHydrated, setActiveSection, setLocalFilters, setQuery, setTableTab]);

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

  return { hydratedUrl };
}
