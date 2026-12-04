"use client";

import React from "react";
import {
  Building2,
  FileSpreadsheet,
  FileText,
  Gauge,
  GitBranch,
  LayoutGrid,
  Moon,
  PieChart,
  Pill,
  SlidersHorizontal,
  Sun,
  X,
} from "lucide-react";
import { useTheme } from "@/components/ThemeProvider";
import type { TopNavTarget } from "@/components/TopNavBar";

interface IconRailProps {
  activeNav: TopNavTarget;
  showFilters: boolean;
  mobileOpen: boolean;
  onSelectNav: (target: TopNavTarget) => void;
  onToggleFilters: () => void;
  onExportExcel: () => void;
  onExportPdf: () => void;
  onCloseMobile: () => void;
}

const RAIL_ITEMS: Array<{
  key: TopNavTarget;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { key: "resumen", label: "Resumen Ejecutivo", icon: LayoutGrid },
  { key: "servicios", label: "Por Servicio y CUM", icon: Pill },
  { key: "centros", label: "Centros de Costo", icon: Building2 },
  { key: "motivos", label: "Top Motivos", icon: PieChart },
  { key: "trazabilidad", label: "Trazabilidad Lotes", icon: GitBranch },
  { key: "telemetria", label: "Telemetria Sistema", icon: Gauge },
];

export function IconRail({
  activeNav,
  showFilters,
  mobileOpen,
  onSelectNav,
  onToggleFilters,
  onExportExcel,
  onExportPdf,
  onCloseMobile,
}: IconRailProps) {
  const { theme, setTheme } = useTheme();

  return (
    <>
      {/* Desktop Slim Floating Rail (Finexy layout in clinical blue/white) */}
      <aside className="hidden w-[66px] shrink-0 flex-col items-center justify-between py-3 lg:flex">
        {/* Top capsule: Light / Dark vertical toggle */}
        <div className="flex flex-col items-center gap-1 rounded-full border border-slate-200/70 bg-white p-1.5 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.07)] dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setTheme("light")}
            title="Modo Claro"
            className={`flex h-8 w-8 items-center justify-center rounded-full transition ${
              theme === "light"
                ? "bg-[#EFF6FF] text-[#1D4ED8]"
                : "text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
            }`}
          >
            <Sun className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setTheme("dark")}
            title="Modo Oscuro"
            className={`flex h-8 w-8 items-center justify-center rounded-full transition ${
              theme === "dark"
                ? "bg-blue-600 text-white"
                : "text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
            }`}
          >
            <Moon className="h-4 w-4" />
          </button>
        </div>

        {/* Center capsule: Primary Module Icons */}
        <div className="flex flex-col items-center gap-1.5 rounded-full border border-slate-200/70 bg-white p-1.5 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.07)] dark:border-slate-800 dark:bg-slate-900">
          {RAIL_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeNav === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => onSelectNav(item.key)}
                title={item.label}
                className={`flex h-9 w-9 items-center justify-center rounded-full transition-all ${
                  isActive
                    ? "bg-[#0F294D] text-white shadow-sm dark:bg-blue-600"
                    : "text-slate-500 hover:bg-[#F4F6FA] hover:text-[#0F294D] dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4" />
              </button>
            );
          })}

          <div className="my-0.5 h-px w-6 bg-slate-200 dark:bg-slate-800" />

          <button
            type="button"
            onClick={onToggleFilters}
            title="Mostrar / ocultar filtros"
            className={`flex h-9 w-9 items-center justify-center rounded-full transition-all ${
              showFilters
                ? "bg-[#EFF6FF] text-[#1D4ED8] dark:bg-blue-950 dark:text-sky-300"
                : "text-slate-500 hover:bg-[#F4F6FA] hover:text-[#0F294D] dark:text-slate-400 dark:hover:bg-slate-800"
            }`}
          >
            <SlidersHorizontal className="h-4 w-4" />
          </button>
        </div>

        {/* Bottom capsule: Quick Exports */}
        <div className="flex flex-col items-center gap-1.5 rounded-full border border-slate-200/70 bg-white p-1.5 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.07)] dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={onExportExcel}
            title="Exportar Excel (.xlsx)"
            className="flex h-8 w-8 items-center justify-center rounded-full text-slate-500 transition hover:bg-emerald-50 hover:text-emerald-700 dark:text-slate-400 dark:hover:bg-emerald-950/60 dark:hover:text-emerald-300"
          >
            <FileSpreadsheet className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={onExportPdf}
            title="Exportar PDF Ejecutivo"
            className="flex h-8 w-8 items-center justify-center rounded-full text-slate-500 transition hover:bg-blue-50 hover:text-blue-700 dark:text-slate-400 dark:hover:bg-blue-950/60 dark:hover:text-sky-300"
          >
            <FileText className="h-4 w-4" />
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/35 backdrop-blur-xs"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 flex h-screen w-64 flex-col justify-between bg-white p-5 shadow-xl dark:bg-slate-900">
            <div>
              <div className="mb-5 flex items-center justify-between">
                <span className="text-base font-bold text-[#0F294D] dark:text-white">
                  Glosaap Web
                </span>
                <button
                  type="button"
                  onClick={onCloseMobile}
                  className="rounded-full p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="space-y-1.5">
                {RAIL_ITEMS.map((item) => {
                  const Icon = item.icon;
                  const isActive = activeNav === item.key;
                  return (
                    <button
                      key={item.key}
                      type="button"
                      onClick={() => {
                        onSelectNav(item.key);
                        onCloseMobile();
                      }}
                      className={`flex w-full items-center gap-3 rounded-2xl px-3.5 py-2.5 text-xs font-semibold ${
                        isActive
                          ? "bg-[#0F294D] text-white dark:bg-blue-600"
                          : "text-slate-600 hover:bg-[#F4F6FA] dark:text-slate-300 dark:hover:bg-slate-800"
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2 border-t border-slate-200 pt-4 dark:border-slate-800">
              <button
                type="button"
                onClick={() => setTheme(theme === "light" ? "dark" : "light")}
                className="flex w-full items-center justify-between rounded-2xl bg-[#F4F6FA] px-3.5 py-2.5 text-xs font-semibold text-[#0F294D] dark:bg-slate-800 dark:text-slate-200"
              >
                <span>{theme === "light" ? "Modo Claro" : "Modo Oscuro"}</span>
                {theme === "light" ? (
                  <Sun className="h-4 w-4 text-blue-600" />
                ) : (
                  <Moon className="h-4 w-4 text-sky-400" />
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
