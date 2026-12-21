"use client";

import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ChevronDown,
  ChevronRight,
  Download,
  FileSpreadsheet,
  Keyboard,
  Menu,
  PanelLeft,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import type { GlosasReportResponse, NavSectionKey } from "@/lib/types";
import type { SidebarActiveKey } from "@/components/WorkspaceSidebar";
import { EntityDropdown } from "@/components/ui/EntityDropdown";
import { TRANSITION_FAST } from "@/lib/motion";
import { VIEW_TITLES } from "@/hooks/reportConstants";

interface AppTopBarProps {
  activeKey: SidebarActiveKey;
  activeSection: NavSectionKey;
  activeLoading: boolean;
  reducedMotion: boolean;
  sidebarCollapsed: boolean;
  searchValue: string;
  searchInputRef: React.MutableRefObject<HTMLInputElement | null>;
  entidades: GlosasReportResponse["entidades_catalogo_nit"];
  selectedEntidad: string;
  exportMenuOpen: boolean;
  exportMenuRef: React.MutableRefObject<HTMLDivElement | null>;
  onOpenMobile: () => void;
  onToggleSidebar: () => void;
  onGoHome: () => void;
  onSearchChange: (value: string) => void;
  onClearSearch: () => void;
  onEntidadChange: (filterKey: string) => void;
  onToggleShortcuts: () => void;
  onRefresh: () => void;
  onToggleExportMenu: () => void;
  onExport: (kind: "excel" | "pdf") => void;
}

export function AppTopBar({
  activeKey,
  activeSection,
  activeLoading,
  reducedMotion,
  sidebarCollapsed,
  searchValue,
  searchInputRef,
  entidades,
  selectedEntidad,
  exportMenuOpen,
  exportMenuRef,
  onOpenMobile,
  onToggleSidebar,
  onGoHome,
  onSearchChange,
  onClearSearch,
  onEntidadChange,
  onToggleShortcuts,
  onRefresh,
  onToggleExportMenu,
  onExport,
}: AppTopBarProps) {
  return (
    <header className="flex h-[52px] shrink-0 items-center justify-between gap-3 border-b border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-4 lg:px-6">
      <div className="flex min-w-0 items-center gap-2.5">
        <button
          type="button"
          onClick={onOpenMobile}
          aria-label="Abrir navegación"
          className="focus-ring-clinical flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] text-[var(--text-primary)] lg:hidden"
        >
          <Menu className="h-4 w-4" aria-hidden="true" />
        </button>

        <button
          type="button"
          onClick={onToggleSidebar}
          title={sidebarCollapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
          aria-label={sidebarCollapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
          className="focus-ring-clinical hidden h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] lg:flex"
        >
          <PanelLeft className="h-4 w-4" aria-hidden="true" />
        </button>

        <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-xs">
          <button
            type="button"
            onClick={onGoHome}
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
            value={searchValue}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Buscar factura, centro, motivo..."
            aria-label="Búsqueda global"
            className="focus-ring-clinical h-8 w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] pl-8 pr-12 text-xs text-[var(--text-primary)] transition-colors focus:border-[var(--accent-primary)] focus:bg-[var(--bg-surface-elevated)]"
          />
          {searchValue ? (
            <button
              type="button"
              onClick={onClearSearch}
              aria-label="Limpiar búsqueda"
              className="focus-ring-clinical absolute right-2 top-2 rounded-full p-0.5 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          ) : (
            <span className="pointer-events-none absolute right-2 top-1.5 rounded border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-muted)]">
              Ctrl K
            </span>
          )}
        </div>

        {/* Searchable EPS / NIT Dropdown */}
        {entidades.length > 0 && (
          <EntityDropdown
            entidades={entidades}
            value={selectedEntidad || "TODAS"}
            onChange={onEntidadChange}
          />
        )}

        <button
          type="button"
          onClick={onToggleShortcuts}
          title="Atajos de teclado (?)"
          aria-label="Mostrar atajos de teclado"
          className="focus-ring-clinical inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
        >
          <Keyboard className="h-3.5 w-3.5" aria-hidden="true" />
        </button>

        <button
          type="button"
          onClick={onRefresh}
          title="Actualizar datos (Alt+R)"
          aria-label="Actualizar datos"
          className="focus-ring-clinical inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--accent-primary)]"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${
              activeLoading
                ? "animate-spin text-[var(--accent-primary)]"
                : ""
            }`}
            aria-hidden="true"
          />
        </button>

        {activeSection === "informe" && (
          <div ref={exportMenuRef} className="relative">
            <button
              type="button"
              onClick={onToggleExportMenu}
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
                    onClick={() => onExport("excel")}
                    className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left font-medium text-[var(--text-primary)] hover:bg-[var(--accent-soft)] hover:text-[var(--accent-primary)]"
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    <span>Excel completo (.xlsx)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onExport("pdf")}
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
  );
}
