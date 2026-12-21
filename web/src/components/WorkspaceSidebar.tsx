"use client";

import React from "react";
import {
  Activity,
  Building2,
  CalendarRange,
  ChevronsLeft,
  ChevronsRight,
  ClipboardCheck,
  Coins,
  FileSpreadsheet,
  Gauge,
  GitBranch,
  Layers,
  Moon,
  PieChart,
  Pill,
  RotateCcw,
  Sun,
  Users,
  X,
} from "lucide-react";
import type { EntidadCatalogoNit, HealthStatus, NavSectionKey } from "@/lib/types";
import type { ReportTableTab } from "@/components/DataWorkspaceTable";
import { useTheme } from "@/components/ThemeProvider";

export type SidebarActiveKey =
  | ReportTableTab
  | "devoluciones"
  | "inventario"
  | "recaudo"
  | "trazabilidad"
  | "telemetria";

interface WorkspaceSidebarProps {
  activeKey: SidebarActiveKey;
  health: HealthStatus | null;
  entidades: EntidadCatalogoNit[];
  selectedEntidad: string;
  searchValue: string;
  searchInputRef: React.RefObject<HTMLInputElement | null>;
  collapsed: boolean;
  mobileOpen: boolean;
  monthsCount?: number;
  onToggleCollapse: () => void;
  onCloseMobile: () => void;
  onSelectItem: (key: SidebarActiveKey) => void;
  onSelectEntidad: (filterKey: string) => void;
  onSearchChange: (val: string) => void;
  onRefresh: () => void;
}

const MAIN_MENU: Array<{
  key: ReportTableTab | "devoluciones";
  label: string;
  shortcut: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { key: "centros", label: "Centros de Costo", shortcut: "Alt+1", icon: Building2 },
  { key: "detalle", label: "Informe de Glosas", shortcut: "Alt+2", icon: FileSpreadsheet },
  { key: "servicios", label: "Por Servicio", shortcut: "Alt+3", icon: Pill },
  { key: "diferencias", label: "Diferencias Mensuales", shortcut: "Alt+4", icon: CalendarRange },
  { key: "motivos", label: "Top Motivos", shortcut: "Alt+5", icon: PieChart },
  { key: "conceptos", label: "Top Conceptos", shortcut: "Alt+6", icon: Layers },
  { key: "facturadores", label: "Por Facturador", shortcut: "Alt+7", icon: Users },
  { key: "devoluciones", label: "Devoluciones", shortcut: "Alt+8", icon: RotateCcw },
];

const ANALYTICS_MENU: Array<{
  key: Exclude<NavSectionKey, "informe" | "devoluciones">;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { key: "inventario", label: "Inventario y Gestión", icon: ClipboardCheck },
  { key: "recaudo", label: "Recaudo y Reincidencia", icon: Coins },
  { key: "trazabilidad", label: "Trazabilidad", icon: GitBranch },
  { key: "telemetria", label: "Telemetría", icon: Gauge },
];

export function WorkspaceSidebar({
  activeKey,
  health,
  collapsed,
  mobileOpen,
  monthsCount = 0,
  onToggleCollapse,
  onCloseMobile,
  onSelectItem,
}: WorkspaceSidebarProps) {
  const { theme, toggleTheme } = useTheme();

  const renderSidebarBody = (isCollapsed: boolean) => (
    <aside
      aria-label="Menu lateral"
      className={`flex h-screen shrink-0 flex-col border-r border-[var(--border-default)] bg-[var(--bg-surface-1)] transition-all duration-150 ${
        isCollapsed ? "w-[68px]" : "w-[248px]"
      }`}
    >
      {/* Top Workspace Header */}
      <div className="p-3 pb-2">
        <div
          className={`flex items-center justify-between rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-2.5 py-2 ${
            isCollapsed ? "justify-center px-1.5" : ""
          }`}
        >
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-primary)] text-white">
              <Activity className="h-4 w-4" aria-hidden="true" />
            </div>
            {!isCollapsed && (
              <div className="min-w-0">
                <p className="truncate text-[13px] font-bold leading-tight text-[var(--text-primary)]">
                  Glosaap
                </p>
                <p className="truncate text-[11px] text-[var(--text-muted)]">
                  Clínica La Concepción
                </p>
              </div>
            )}
          </div>

          {!isCollapsed && (
            <button
              type="button"
              onClick={onToggleCollapse}
              title="Colapsar barra lateral"
              aria-label="Colapsar barra lateral"
              className="focus-ring-clinical hidden rounded-lg p-1 text-[var(--text-muted)] hover:bg-[var(--accent-soft)] hover:text-[var(--accent-primary)] lg:inline-flex"
            >
              <ChevronsLeft className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        {isCollapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            title="Expandir barra lateral"
            aria-label="Expandir barra lateral"
            className="focus-ring-clinical mt-2 hidden w-full items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] py-1.5 text-[var(--text-secondary)] hover:text-[var(--accent-primary)] lg:flex"
          >
            <ChevronsRight className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {/* Scrollable Menu Groups */}
      <div className="flex-1 space-y-5 overflow-y-auto px-3 py-2">
        {/* PRINCIPAL */}
        <div>
          {!isCollapsed && (
            <p className="mb-1.5 px-2 text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Principal
            </p>
          )}
          <nav className="space-y-0.5" aria-label="Pantallas principales">
            {MAIN_MENU.map((item) => {
              const Icon = item.icon;
              const isActive = activeKey === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => {
                    onSelectItem(item.key);
                    onCloseMobile();
                  }}
                  title={isCollapsed ? `${item.label} (${item.shortcut})` : item.shortcut}
                  className={`focus-ring-clinical flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium transition-colors duration-150 ${
                    isCollapsed ? "justify-center px-0" : ""
                  } ${
                    isActive
                      ? "border border-[var(--accent-border)] bg-[var(--accent-soft)] font-bold text-[var(--accent-primary)]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? "text-[var(--accent-primary)]" : "text-[var(--text-muted)]"
                    }`}
                    aria-hidden="true"
                  />
                  {!isCollapsed && (
                    <span className="flex flex-1 items-center justify-between gap-1.5 truncate">
                      <span className="truncate">{item.label}</span>
                      {item.key === "diferencias" && monthsCount > 1 && (
                        <span className="shrink-0 rounded-full bg-[var(--bg-surface-2)] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[var(--text-secondary)]">
                          {monthsCount}m
                        </span>
                      )}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* ANALÍTICA MERCURIO */}
        <div>
          {!isCollapsed && (
            <p className="mb-1.5 px-2 text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Analítica Mercurio
            </p>
          )}
          <nav className="space-y-0.5" aria-label="Analítica Mercurio">
            {ANALYTICS_MENU.map((item) => {
              const Icon = item.icon;
              const isActive = activeKey === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => {
                    onSelectItem(item.key);
                    onCloseMobile();
                  }}
                  title={isCollapsed ? item.label : undefined}
                  className={`focus-ring-clinical flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium transition-colors duration-150 ${
                    isCollapsed ? "justify-center px-0" : ""
                  } ${
                    isActive
                      ? "border border-[var(--accent-border)] bg-[var(--accent-soft)] font-bold text-[var(--accent-primary)]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? "text-[var(--accent-primary)]" : "text-[var(--text-muted)]"
                    }`}
                    aria-hidden="true"
                  />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </button>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Bottom Theme Toggle & Last Sync Timestamp */}
      <div className="space-y-1 border-t border-[var(--border-default)] p-3">
        <button
          type="button"
          onClick={toggleTheme}
          title={theme === "light" ? "Cambiar a modo oscuro" : "Cambiar a modo claro"}
          className={`focus-ring-clinical flex w-full items-center gap-2.5 rounded-xl px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] hover:text-[var(--text-primary)] ${
            isCollapsed ? "justify-center px-0" : ""
          }`}
        >
          {theme === "light" ? (
            <Moon className="h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
          ) : (
            <Sun className="h-4 w-4 text-[var(--text-muted)]" aria-hidden="true" />
          )}
          {!isCollapsed && (
            <span>{theme === "light" ? "Modo Oscuro" : "Modo Claro"}</span>
          )}
        </button>

        {!isCollapsed && (
          <div className="mt-1.5 flex items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-2.5 py-2 text-[11px]">
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                health?.sql.ok ? "bg-emerald-500" : "bg-amber-500"
              }`}
              aria-hidden="true"
            />
            <div className="min-w-0 leading-tight">
              <p className="truncate font-semibold text-[var(--text-primary)]">
                {health?.sql.ok ? `${health.sql.database || "DGEMPRES91"} · En línea` : "Previsualización"}
              </p>
              {health?.sql.latest_date && (
                <p className="truncate font-mono text-[10px] text-[var(--text-muted)]">
                  Últ. act: {health.sql.latest_date}
                </p>
              )}
            </div>
          </div>
        )}
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden lg:block">{renderSidebarBody(collapsed)}</div>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/35"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 flex">
            {renderSidebarBody(false)}
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Cerrar menu"
              className="m-3 flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </>
  );
}
