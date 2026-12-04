"use client";

import React, { useState } from "react";
import {
  Activity,
  Building2,
  CalendarRange,
  ChevronDown,
  ChevronUp,
  ChevronsLeft,
  ChevronsRight,
  Database,
  FileSpreadsheet,
  Gauge,
  GitBranch,
  Layers,
  Moon,
  PieChart,
  Pill,
  RefreshCw,
  Search,
  Sun,
  Users,
  X,
} from "lucide-react";
import type { EntidadCatalogoNit, HealthStatus, NavSectionKey } from "@/lib/types";
import type { ReportTableTab } from "@/components/DataWorkspaceTable";
import { useTheme } from "@/components/ThemeProvider";

export type SidebarActiveKey =
  | ReportTableTab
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
  key: ReportTableTab;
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
];

const ANALYTICS_MENU: Array<{
  key: Exclude<NavSectionKey, "informe">;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { key: "trazabilidad", label: "Trazabilidad", icon: GitBranch },
  { key: "telemetria", label: "Telemetria", icon: Gauge },
];

const ENTITY_BAR_COLORS = [
  "#188DCC",
  "#0D9488",
  "#4F46E5",
  "#D97706",
  "#E11D48",
  "#7C3AED",
];

export function WorkspaceSidebar({
  activeKey,
  health,
  entidades,
  selectedEntidad,
  searchValue,
  searchInputRef,
  collapsed,
  mobileOpen,
  monthsCount = 0,
  onToggleCollapse,
  onCloseMobile,
  onSelectItem,
  onSelectEntidad,
  onSearchChange,
  onRefresh,
}: WorkspaceSidebarProps) {
  const { theme, toggleTheme } = useTheme();
  const [entitiesOpen, setEntitiesOpen] = useState(true);
  const topEntities = entidades.slice(0, 6);
  const maxEntityGlosas = Math.max(
    ...topEntities.map((e) => Number(e.cantidad_glosas || 0)),
    1
  );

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
          className={`flex items-center justify-between rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-2.5 py-2 shadow-[var(--shadow-card)] ${
            isCollapsed ? "justify-center px-1.5" : ""
          }`}
        >
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#188DCC] to-indigo-600 text-white shadow-sm">
              <Activity className="h-4 w-4" aria-hidden="true" />
            </div>
            {!isCollapsed && (
              <div className="min-w-0">
                <p className="truncate text-[13px] font-bold leading-tight text-[var(--text-primary)]">
                  Glosaap
                </p>
                <p className="truncate text-[11px] text-[var(--text-muted)]">
                  Clinica La Concepcion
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

        {/* Quick Search */}
        {!isCollapsed && (
          <div className="relative mt-2.5">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]"
              aria-hidden="true"
            />
            <input
              ref={searchInputRef}
              type="text"
              value={searchValue}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Filtrar..."
              aria-label="Filtro rapido en sidebar"
              className="focus-ring-clinical h-8 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] pl-8 pr-12 text-xs text-[var(--text-primary)] focus:border-[var(--accent-primary)]"
            />
            <span className="pointer-events-none absolute right-2 top-1.5 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-muted)]">
              Ctrl K
            </span>
          </div>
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
                        <span className="shrink-0 rounded-full bg-violet-600 px-1.5 py-0.5 font-mono text-[10px] font-bold text-white">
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

        {/* ANALITICA MERCURIO */}
        <div>
          {!isCollapsed && (
            <p className="mb-1.5 px-2 text-[10px] font-bold uppercase tracking-wider text-violet-600 dark:text-violet-400">
              Analitica Mercurio
            </p>
          )}
          <nav className="space-y-0.5" aria-label="Analitica Mercurio">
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
                      ? "border border-violet-200 bg-violet-50 font-bold text-violet-700 dark:border-violet-500/40 dark:bg-violet-950/50 dark:text-violet-300"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? "text-violet-600 dark:text-violet-400" : "text-[var(--text-muted)]"
                    }`}
                    aria-hidden="true"
                  />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </button>
              );
            })}
          </nav>
        </div>

        {/* ENTIDADES NIT CON BARRA PROPORCIONAL */}
        {!isCollapsed && topEntities.length > 0 && (
          <div>
            <button
              type="button"
              onClick={() => setEntitiesOpen((p) => !p)}
              aria-expanded={entitiesOpen}
              className="focus-ring-clinical mb-1.5 flex w-full items-center gap-1.5 px-2 text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)] hover:text-[var(--accent-primary)]"
            >
              {entitiesOpen ? (
                <ChevronUp className="h-3 w-3" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3 w-3" aria-hidden="true" />
              )}
              Entidades (NIT)
            </button>

            {entitiesOpen && (
              <div className="space-y-1">
                {topEntities.map((ent, idx) => {
                  const isSel = selectedEntidad === ent.filter_key;
                  const volPct = Math.max(
                    (Number(ent.cantidad_glosas || 0) / maxEntityGlosas) * 100,
                    5
                  );
                  return (
                    <button
                      key={`${ent.filter_key}-${idx}`}
                      type="button"
                      onClick={() =>
                        onSelectEntidad(isSel ? "TODAS" : ent.filter_key)
                      }
                      title={`${ent.entidad} · NIT ${ent.nit || "S/N"} · ${ent.cantidad_glosas} glosas`}
                      className={`focus-ring-clinical w-full rounded-xl px-2.5 py-1.5 text-left transition-colors duration-150 ${
                        isSel
                          ? "border border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                          : "hover:bg-[var(--bg-surface-elevated)]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span
                          className={`truncate ${
                            isSel
                              ? "font-bold text-[var(--accent-primary)]"
                              : "font-medium text-[var(--text-secondary)]"
                          }`}
                        >
                          {ent.entidad}
                        </span>
                        <span className="shrink-0 font-mono text-[10px] font-semibold tabular-nums text-[var(--text-muted)]">
                          {ent.cantidad_glosas}
                        </span>
                      </div>

                      {/* Proportional volume bar */}
                      <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-surface-2)]">
                        <div
                          className="h-full rounded-full transition-all duration-200"
                          style={{
                            width: `${volPct}%`,
                            backgroundColor: ENTITY_BAR_COLORS[idx % ENTITY_BAR_COLORS.length],
                            opacity: isSel ? 1 : 0.78,
                          }}
                        />
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Bottom Theme Toggle & SQL Status Card */}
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
            <Moon className="h-4 w-4 text-indigo-500" aria-hidden="true" />
          ) : (
            <Sun className="h-4 w-4 text-amber-400" aria-hidden="true" />
          )}
          {!isCollapsed && (
            <span>{theme === "light" ? "Modo Oscuro" : "Modo Claro"}</span>
          )}
        </button>

        <button
          type="button"
          onClick={onRefresh}
          title="Recargar datos (Alt+R)"
          className={`focus-ring-clinical flex w-full items-center gap-2.5 rounded-xl px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-elevated)] hover:text-[var(--text-primary)] ${
            isCollapsed ? "justify-center px-0" : ""
          }`}
        >
          <RefreshCw className="h-4 w-4 text-[var(--accent-primary)]" aria-hidden="true" />
          {!isCollapsed && <span>Recargar Datos</span>}
        </button>

        {!isCollapsed && (
          <div
            className={`mt-2 flex items-center gap-2.5 rounded-2xl border p-2.5 ${
              health?.sql.ok
                ? "border-emerald-200 bg-emerald-50/70 dark:border-emerald-500/30 dark:bg-emerald-950/40"
                : "border-amber-200 bg-amber-50/70 dark:border-amber-500/30 dark:bg-amber-950/40"
            }`}
          >
            <div
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl text-white ${
                health?.sql.ok ? "bg-emerald-600" : "bg-amber-500"
              }`}
            >
              <Database className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-bold text-[var(--text-primary)]">
                {health?.sql.ok
                  ? health.sql.database || "DGEMPRES91"
                  : "Previsualizacion"}
              </p>
              <p
                className={`truncate font-mono text-[10px] font-semibold ${
                  health?.sql.ok
                    ? "text-emerald-700 dark:text-emerald-300"
                    : "text-amber-700 dark:text-amber-300"
                }`}
              >
                {health?.sql.ok
                  ? `En linea · ${health.sql.latest_date || "activo"}`
                  : "Sin conexion SQL"}
              </p>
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
