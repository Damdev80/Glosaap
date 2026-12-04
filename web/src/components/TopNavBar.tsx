"use client";

import React from "react";
import { motion } from "framer-motion";
import { Activity, Menu, RefreshCw, Search } from "lucide-react";
import type { HealthStatus, NavSectionKey } from "@/lib/types";
import type { ReportTableTab } from "@/components/ReportTablesPanel";

export type TopNavTarget =
  | "resumen"
  | "servicios"
  | "centros"
  | "motivos"
  | "trazabilidad"
  | "telemetria";

interface TopNavBarProps {
  activeNav: TopNavTarget;
  health: HealthStatus | null;
  loading: boolean;
  onSelectNav: (target: TopNavTarget) => void;
  onRefresh: () => void;
  onFocusSearch: () => void;
  onOpenMobile: () => void;
}

const TOP_TABS: Array<{ key: TopNavTarget; label: string }> = [
  { key: "resumen", label: "Resumen" },
  { key: "servicios", label: "Servicios" },
  { key: "centros", label: "Centros" },
  { key: "motivos", label: "Motivos" },
  { key: "trazabilidad", label: "Trazabilidad" },
  { key: "telemetria", label: "Telemetria" },
];

export function resolveNavState(
  section: NavSectionKey,
  subTab: ReportTableTab
): TopNavTarget {
  if (section === "trazabilidad") return "trazabilidad";
  if (section === "telemetria") return "telemetria";
  if (subTab === "servicios") return "servicios";
  if (subTab === "centros") return "centros";
  if (subTab === "motivos") return "motivos";
  return "resumen";
}

export function TopNavBar({
  activeNav,
  health,
  loading,
  onSelectNav,
  onRefresh,
  onFocusSearch,
  onOpenMobile,
}: TopNavBarProps) {
  return (
    <header className="flex shrink-0 items-center justify-between gap-3 px-4 pt-3.5 pb-1 lg:px-7">
      {/* Left Brand */}
      <div className="flex items-center gap-2.5">
        <button
          type="button"
          onClick={onOpenMobile}
          aria-label="Abrir navegacion"
          className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-[#0F294D] shadow-[0_4px_16px_-4px_rgba(15,41,77,0.08)] lg:hidden dark:bg-slate-900 dark:text-slate-100"
        >
          <Menu className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-[#2563EB] to-[#0F294D] text-white shadow-sm">
            <Activity className="h-5 w-5" />
          </div>
          <span className="text-[17px] font-bold tracking-tight text-[#0F294D] dark:text-white">
            Glosaap
          </span>
        </div>
      </div>

      {/* Center Floating White Nav Pill */}
      <nav
        aria-label="Navegacion principal"
        className="hidden items-center gap-1 rounded-full border border-slate-200/70 bg-white p-1.5 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.07)] md:flex dark:border-slate-800 dark:bg-slate-900"
      >
        {TOP_TABS.map((tab) => {
          const isActive = activeNav === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => onSelectNav(tab.key)}
              className={`relative rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                isActive
                  ? "text-white"
                  : "text-slate-500 hover:text-[#0F294D] dark:text-slate-400 dark:hover:text-white"
              }`}
            >
              {isActive && (
                <motion.span
                  layoutId="topNavPill"
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  className="absolute inset-0 rounded-full bg-[#0F294D] dark:bg-blue-600"
                />
              )}
              <span className="relative z-10">{tab.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Right Floating Pills */}
      <div className="flex items-center gap-2.5">
        <div className="flex items-center gap-1 rounded-full border border-slate-200/70 bg-white p-1.5 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.07)] dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={onFocusSearch}
            title="Buscar en detalle"
            className="flex h-8 w-8 items-center justify-center rounded-full text-slate-600 transition hover:bg-[#F4F6FA] hover:text-[#0F294D] dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <Search className="h-4 w-4" />
          </button>

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            title="Actualizar informe"
            className="flex h-8 w-8 items-center justify-center rounded-full text-slate-600 transition hover:bg-[#F4F6FA] hover:text-[#0F294D] disabled:opacity-60 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin text-blue-600" : ""}`} />
          </button>

          <div
            title={health?.sql.message || "Estado SQL DGH"}
            className={`hidden items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold sm:inline-flex ${
              health?.sql.ok
                ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                : "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health?.sql.ok ? "bg-emerald-500" : "bg-amber-500"
              }`}
            />
            {health?.sql.ok ? "DGH En linea" : "Sin SQL"}
          </div>
        </div>

        {/* Clinic Badge Pill */}
        <div className="hidden items-center gap-2.5 rounded-full border border-slate-200/70 bg-white py-1.5 pl-2 pr-3.5 shadow-[0_4px_20px_-6px_rgba(15,41,77,0.07)] xl:flex dark:border-slate-800 dark:bg-slate-900">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#EFF6FF] text-xs font-bold text-[#1D4ED8] dark:bg-blue-950 dark:text-sky-300">
            CC
          </div>
          <div className="leading-tight">
            <p className="text-xs font-bold text-[#0F294D] dark:text-white">
              Clinica La Concepcion
            </p>
            <p className="text-[10px] text-slate-400 dark:text-slate-400">
              Auditoria · v{health?.app_version || "0.13.0"}
            </p>
          </div>
        </div>
      </div>
    </header>
  );
}
