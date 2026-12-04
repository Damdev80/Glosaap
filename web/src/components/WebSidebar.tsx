"use client";

import React from "react";
import { motion } from "framer-motion";
import {
  Activity,
  Database,
  FileSpreadsheet,
  GitBranch,
  Gauge,
  Moon,
  Server,
  Sun,
  X,
} from "lucide-react";
import type { HealthStatus, NavSectionKey } from "@/lib/types";
import { useTheme } from "@/components/ThemeProvider";

interface WebSidebarProps {
  activeSection: NavSectionKey;
  onSelectSection: (section: NavSectionKey) => void;
  health: HealthStatus | null;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: Array<{
  key: NavSectionKey;
  label: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    key: "informe",
    label: "Informe de Glosas",
    subtitle: "DGH SQL Server en vivo",
    icon: FileSpreadsheet,
  },
  {
    key: "trazabilidad",
    label: "Trazabilidad",
    subtitle: "Lotes y facturas EPS",
    icon: GitBranch,
  },
  {
    key: "telemetria",
    label: "Telemetria",
    subtitle: "Rendimiento por modulo",
    icon: Gauge,
  },
];

export function WebSidebar({
  activeSection,
  onSelectSection,
  health,
  mobileOpen,
  onCloseMobile,
}: WebSidebarProps) {
  const { theme, toggleTheme } = useTheme();

  const sidebarContent = (
    <aside className="flex h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-slate-200/80 px-5 py-4 dark:border-slate-800">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-700 to-indigo-700 text-white shadow-sm">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <p className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
              Glosaap
            </p>
            <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
              Clinica La Concepcion
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Cerrar menu"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden dark:text-slate-400 dark:hover:bg-slate-800"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Navigation */}
      <div className="flex-1 overflow-y-auto px-3 py-4">
        <p className="mb-2 px-3 text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
          Analitica Web
        </p>
        <nav className="space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => {
                  onSelectSection(item.key);
                  onCloseMobile();
                }}
                className={`relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors ${
                  isActive
                    ? "text-blue-800 dark:text-sky-300"
                    : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/70 dark:hover:text-white"
                }`}
              >
                {isActive && (
                  <motion.span
                    layoutId="sidebarActivePill"
                    transition={{ type: "spring", stiffness: 380, damping: 32 }}
                    className="absolute inset-0 rounded-xl border border-blue-200/80 bg-blue-50/90 dark:border-blue-800/70 dark:bg-blue-950/50"
                  />
                )}
                <Icon className="relative z-10 h-4 w-4 shrink-0" />
                <div className="relative z-10 min-w-0">
                  <p className="truncate text-sm font-semibold leading-tight">
                    {item.label}
                  </p>
                  <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                    {item.subtitle}
                  </p>
                </div>
              </button>
            );
          })}
        </nav>

        {/* Connection status cards */}
        <div className="mt-6 space-y-2.5 rounded-2xl border border-slate-200/90 bg-slate-50/80 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
            Estado del Motor
          </p>

          <div className="flex items-start gap-2.5">
            <Database className="mt-0.5 h-4 w-4 shrink-0 text-slate-500 dark:text-slate-400" />
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  SQL Server DGH
                </span>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    health?.sql.ok
                      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                      : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      health?.sql.ok ? "bg-emerald-500" : "bg-amber-500"
                    }`}
                  />
                  {health?.sql.ok ? "En linea" : "Sin SQL"}
                </span>
              </div>
              <p className="mt-0.5 truncate text-[11px] text-slate-500 dark:text-slate-400">
                {health?.sql.database || "Modo previsualizacion"}
                {health?.sql.latest_date ? ` · Ult: ${health.sql.latest_date}` : ""}
              </p>
            </div>
          </div>

          <div className="h-px bg-slate-200/80 dark:bg-slate-800" />

          <div className="flex items-start gap-2.5">
            <Server className="mt-0.5 h-4 w-4 shrink-0 text-slate-500 dark:text-slate-400" />
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  API Mercurio
                </span>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    health?.mercurio.ok
                      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                      : "bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {health?.mercurio.ok ? "Activa" : "Offline"}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom theme toggle + version */}
      <div className="border-t border-slate-200/80 p-3 dark:border-slate-800">
        <button
          type="button"
          onClick={toggleTheme}
          className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <span className="flex items-center gap-2">
            {theme === "light" ? (
              <Sun className="h-4 w-4 text-amber-500" />
            ) : (
              <Moon className="h-4 w-4 text-sky-400" />
            )}
            {theme === "light" ? "Modo Claro" : "Modo Oscuro"}
          </span>
          <span className="rounded-md bg-white px-1.5 py-0.5 text-[10px] text-slate-500 shadow-sm dark:bg-slate-900 dark:text-slate-400">
            Cambiar
          </span>
        </button>
        <p className="mt-2 px-1 text-center text-[11px] text-slate-400 dark:text-slate-500">
          Glosaap Portal Local · v{health?.app_version || "0.13.0"}
        </p>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden lg:block">{sidebarContent}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/40 backdrop-blur-xs"
            onClick={onCloseMobile}
          />
          <div className="relative z-10">{sidebarContent}</div>
        </div>
      )}
    </>
  );
}
