"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bookmark,
  BookmarkPlus,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Trash2,
  X,
} from "lucide-react";
import type {
  AvailableFilters,
  EntidadCatalogoNit,
  LocalTableFilters,
} from "@/lib/types";
import type { ReportQueryState } from "@/components/ReportFiltersBar";
import { SeverityChip } from "@/components/ui/SeverityChip";
import {
  TRANSITION_FAST,
  TRANSITION_SLOW,
  usePrefersReducedMotion,
} from "@/lib/motion";

export interface SavedFilterView {
  id: string;
  name: string;
  builtin?: boolean;
  query: Partial<ReportQueryState>;
  localFilters: Partial<LocalTableFilters>;
}

const STORAGE_KEY = "glosaap_saved_views_v1";

const BUILTIN_VIEWS: SavedFilterView[] = [
  {
    id: "preset-trimestral",
    name: "Tendencia Trimestral (90d)",
    builtin: true,
    query: { periodicity: "TRIMESTRAL", entidad_filter: "TODAS" },
    localFilters: {
      estado: "TODOS",
      tipo_servicio: "TODOS",
      motivo_general: "TODOS",
      search: "",
    },
  },
  {
    id: "preset-tarifas-med",
    name: "Medicamentos · Tarifas (TA)",
    builtin: true,
    query: { periodicity: "MENSUAL" },
    localFilters: {
      tipo_servicio: "Medicamento",
      motivo_general: "TA",
    },
  },
];

const PERIODICITIES = [
  { value: "SEMANAL", label: "Semanal (7 días)" },
  { value: "QUINCENAL", label: "Quincenal (15 días)" },
  { value: "MENSUAL", label: "Mensual (30 días)" },
  { value: "TRIMESTRAL", label: "Trimestral (90 días)" },
  { value: "SEMESTRAL", label: "Semestral (180 días)" },
  { value: "PERSONALIZADO", label: "Personalizado" },
];

interface FilterBarProps {
  query: ReportQueryState;
  localFilters: LocalTableFilters;
  entidades: EntidadCatalogoNit[];
  availableFilters: AvailableFilters;
  searchInputRef?: React.RefObject<HTMLInputElement | null>;
  onQueryChange: (patch: Partial<ReportQueryState>) => void;
  onLocalFiltersChange: (patch: Partial<LocalTableFilters>) => void;
  onApplyPreset: (view: SavedFilterView) => void;
  onResetAll: () => void;
}

export function FilterBar({
  query,
  localFilters,
  entidades,
  availableFilters,
  searchInputRef,
  onQueryChange,
  onLocalFiltersChange,
  onApplyPreset,
  onResetAll,
}: FilterBarProps) {
  const reducedMotion = usePrefersReducedMotion();
  const drawerFieldId = useId();
  const viewsContainerRef = useRef<HTMLDivElement | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [viewsOpen, setViewsOpen] = useState(false);
  const [newViewName, setNewViewName] = useState("");
  const [customViews, setCustomViews] = useState<SavedFilterView[]>([]);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as SavedFilterView[];
        if (Array.isArray(parsed)) setCustomViews(parsed);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (!drawerOpen && !viewsOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setDrawerOpen(false);
        setViewsOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen, viewsOpen]);

  useEffect(() => {
    if (!viewsOpen) return;
    const onMouseDown = (e: MouseEvent) => {
      if (
        viewsContainerRef.current &&
        !viewsContainerRef.current.contains(e.target as Node)
      ) {
        setViewsOpen(false);
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    return () => document.removeEventListener("mousedown", onMouseDown);
  }, [viewsOpen]);

  const persistViews = (next: SavedFilterView[]) => {
    setCustomViews(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore storage failure
    }
  };

  const handleSaveCurrentView = (e: React.FormEvent) => {
    e.preventDefault();
    const clean = newViewName.trim();
    if (!clean) return;
    const item: SavedFilterView = {
      id: `custom-${Date.now()}`,
      name: clean,
      query: { ...query },
      localFilters: { ...localFilters },
    };
    persistViews([item, ...customViews]);
    setNewViewName("");
  };

  const handleDeleteView = (id: string) => {
    persistViews(customViews.filter((v) => v.id !== id));
  };

  const selectedEntityLabel =
    entidades.find((e) => e.filter_key === query.entidad_filter)?.entidad ||
    query.entidad_filter;

  const activeChips: Array<{
    key: string;
    variant: "estado" | "tipo" | "motivo" | "neutral";
    value: string;
    label: string;
    onRemove: () => void;
  }> = [];

  if (query.entidad_filter && query.entidad_filter !== "TODAS") {
    activeChips.push({
      key: "entidad",
      variant: "neutral",
      value: query.entidad_filter,
      label: `Entidad: ${selectedEntityLabel}`,
      onRemove: () => onQueryChange({ entidad_filter: "TODAS" }),
    });
  }
  if (localFilters.estado !== "TODOS") {
    activeChips.push({
      key: "estado",
      variant: "estado",
      value: localFilters.estado,
      label: `Estado: ${localFilters.estado}`,
      onRemove: () => onLocalFiltersChange({ estado: "TODOS" }),
    });
  }
  if (localFilters.tipo_servicio !== "TODOS") {
    activeChips.push({
      key: "tipo",
      variant: "tipo",
      value: localFilters.tipo_servicio,
      label: `Tipo: ${localFilters.tipo_servicio}`,
      onRemove: () => onLocalFiltersChange({ tipo_servicio: "TODOS" }),
    });
  }
  if (localFilters.motivo_general !== "TODOS") {
    activeChips.push({
      key: "motivo",
      variant: "motivo",
      value: localFilters.motivo_general,
      label: `Motivo: ${localFilters.motivo_general}`,
      onRemove: () => onLocalFiltersChange({ motivo_general: "TODOS" }),
    });
  }

  const hasAnyFilter = Boolean(localFilters.search.trim()) || activeChips.length > 0;
  const allViews = [...BUILTIN_VIEWS, ...customViews];

  return (
    <>
      <div className="space-y-2 rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-2.5">
        {/* Compact Main Bar */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Global Search */}
          <div className="relative min-w-[220px] flex-1">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--accent-primary)]"
              aria-hidden="true"
            />
            <input
              ref={searchInputRef}
              type="text"
              value={localFilters.search}
              onChange={(e) => onLocalFiltersChange({ search: e.target.value })}
              placeholder="Buscar centro, factura, estado, motivo, CUM/IUM..."
              aria-label="Búsqueda global"
              className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] pl-8 pr-16 text-xs text-[var(--text-primary)] transition-colors focus:border-[var(--accent-primary)] focus:bg-[var(--bg-canvas)]"
            />
            {localFilters.search ? (
              <button
                type="button"
                onClick={() => onLocalFiltersChange({ search: "" })}
                aria-label="Limpiar busqueda"
                className="focus-ring-clinical absolute right-2 top-2.5 rounded-full p-0.5 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            ) : (
              <span className="pointer-events-none absolute right-2 top-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-muted)]">
                Ctrl K
              </span>
            )}
          </div>

          {/* Periodicity compact select */}
          <select
            aria-label="Periodicidad del corte"
            value={query.periodicity}
            onChange={(e) => onQueryChange({ periodicity: e.target.value })}
            className="focus-ring-clinical h-9 rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] px-3 text-xs font-semibold text-[var(--text-primary)]"
          >
            {PERIODICITIES.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>

          {/* Mis vistas popover trigger */}
          <div ref={viewsContainerRef} className="relative">
            <button
              type="button"
              onClick={() => setViewsOpen((p) => !p)}
              aria-expanded={viewsOpen}
              className="focus-ring-clinical inline-flex h-9 items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-canvas)] px-3 text-xs font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent-primary)] hover:text-[var(--accent-primary)]"
            >
              <Bookmark className="h-3.5 w-3.5 text-[var(--text-muted)]" aria-hidden="true" />
              <span>Mis vistas</span>
            </button>

            <AnimatePresence>
              {viewsOpen && (
                <motion.div
                  initial={reducedMotion ? false : { opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={reducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
                  transition={TRANSITION_FAST}
                  style={{ boxShadow: "var(--shadow-popover)" }}
                  className="absolute right-0 top-11 z-40 w-72 rounded-2xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-3.5"
                >
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-300">
                    Vistas guardadas
                  </p>
                  <div className="max-h-48 space-y-1.5 overflow-y-auto">
                    {allViews.map((view) => (
                      <div
                        key={view.id}
                        className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] px-2.5 py-1.5 text-xs"
                      >
                        <button
                          type="button"
                          onClick={() => {
                            onApplyPreset(view);
                            setViewsOpen(false);
                          }}
                          className="focus-ring-clinical flex-1 truncate text-left font-medium text-[var(--text-primary)] hover:text-[var(--accent-primary)]"
                        >
                          {view.name}
                        </button>
                        {!view.builtin && (
                          <button
                            type="button"
                            onClick={() => handleDeleteView(view.id)}
                            aria-label={`Eliminar vista ${view.name}`}
                            className="text-[var(--text-muted)] hover:text-[var(--sev-critical-fg)]"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>

                  <form
                    onSubmit={handleSaveCurrentView}
                    className="mt-2.5 flex items-center gap-1.5 border-t border-[var(--border-subtle)] pt-2.5"
                  >
                    <input
                      type="text"
                      value={newViewName}
                      onChange={(e) => setNewViewName(e.target.value)}
                      placeholder="Nombre de nueva vista..."
                      className="focus-ring-clinical h-8 flex-1 rounded-lg border border-[var(--border-default)] bg-[var(--bg-canvas)] px-2.5 text-[11px] text-[var(--text-primary)]"
                    />
                    <button
                      type="submit"
                      title="Guardar vista actual"
                      aria-label="Guardar vista actual"
                      className="inline-flex h-8 items-center gap-1 rounded-lg bg-[var(--accent-primary)] px-2.5 text-[11px] font-semibold text-white hover:bg-[var(--accent-hover)]"
                    >
                      <BookmarkPlus className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </form>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Advanced Filters Drawer Button */}
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className={`focus-ring-clinical inline-flex h-9 items-center gap-1.5 rounded-xl border px-3 text-xs font-semibold transition-colors ${
              activeChips.length > 0
                ? "border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                : "border-[var(--border-default)] bg-[var(--bg-canvas)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] hover:text-[var(--accent-primary)]"
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Filtros avanzados</span>
            {activeChips.length > 0 && (
              <span className="rounded-full bg-[var(--accent-primary)] px-1.5 font-mono text-[10px] font-bold text-white">
                {activeChips.length}
              </span>
            )}
          </button>

          {hasAnyFilter && (
            <button
              type="button"
              onClick={onResetAll}
              className="focus-ring-clinical inline-flex h-9 items-center gap-1 rounded-xl border border-[var(--sev-critical-border)] bg-[var(--sev-critical-bg)] px-3 text-xs font-semibold text-[var(--sev-critical-fg)] hover:opacity-90"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Limpiar</span>
            </button>
          )}
        </div>

        {/* Active removable chips */}
        {activeChips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-[var(--border-subtle)] pt-2">
            <span className="mr-1 text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">
              Filtros activos:
            </span>
            {activeChips.map((chip) => (
              <SeverityChip
                key={chip.key}
                variant={chip.variant}
                value={chip.value}
                label={chip.label}
                onRemove={chip.onRemove}
              />
            ))}
          </div>
        )}
      </div>

      {/* Slide-over Drawer: Filtros avanzados */}
      <AnimatePresence>
        {drawerOpen && (
          <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Filtros avanzados">
            <motion.div
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={TRANSITION_FAST}
              onClick={() => setDrawerOpen(false)}
              className="fixed inset-0 bg-slate-950/35"
            />

            <motion.aside
              initial={reducedMotion ? false : { x: "100%" }}
              animate={{ x: 0 }}
              exit={reducedMotion ? { opacity: 0 } : { x: "100%" }}
              transition={TRANSITION_SLOW}
              style={{ boxShadow: "var(--shadow-popover)" }}
              className="relative z-10 flex h-full w-full max-w-sm flex-col overflow-hidden rounded-l-2xl border-l border-[var(--border-default)] bg-[var(--bg-surface-elevated)]"
            >
              <div className="flex items-center justify-between border-b border-[var(--border-default)] bg-[var(--bg-surface-1)] px-5 py-3.5">
                <div className="flex items-center gap-2">
                  <SlidersHorizontal className="h-4 w-4 text-[var(--accent-primary)]" />
                  <h2 className="text-sm font-bold text-[var(--text-primary)]">
                    Filtros Avanzados
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  aria-label="Cerrar panel de filtros"
                  className="focus-ring-clinical rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
                <div>
                  <label
                    htmlFor={`${drawerFieldId}-mode`}
                    className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Calculo de fechas
                  </label>
                  <select
                    id={`${drawerFieldId}-mode`}
                    value={query.mode}
                    onChange={(e) =>
                      onQueryChange({ mode: e.target.value as "rolling" | "calendar" })
                    }
                    className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <option value="rolling">Ultimos N dias</option>
                    <option value="calendar">Calendario natural</option>
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor={`${drawerFieldId}-desde`}
                      className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                    >
                      Desde
                    </label>
                    <input
                      id={`${drawerFieldId}-desde`}
                      type="date"
                      value={query.fecha_desde}
                      onChange={(e) =>
                        onQueryChange({
                          fecha_desde: e.target.value,
                          periodicity: "PERSONALIZADO",
                        })
                      }
                      className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2.5 text-xs text-[var(--text-primary)]"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor={`${drawerFieldId}-hasta`}
                      className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                    >
                      Hasta
                    </label>
                    <input
                      id={`${drawerFieldId}-hasta`}
                      type="date"
                      value={query.fecha_hasta}
                      onChange={(e) =>
                        onQueryChange({
                          fecha_hasta: e.target.value,
                          periodicity: "PERSONALIZADO",
                        })
                      }
                      className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-2.5 text-xs text-[var(--text-primary)]"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor={`${drawerFieldId}-entidad`}
                    className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Entidad / EPS (NIT)
                  </label>
                  <select
                    id={`${drawerFieldId}-entidad`}
                    value={query.entidad_filter}
                    onChange={(e) => onQueryChange({ entidad_filter: e.target.value })}
                    className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <option value="TODAS">Todas las entidades</option>
                    {entidades.map((ent) => (
                      <option key={ent.filter_key} value={ent.filter_key}>
                        {ent.entidad} ({ent.nit || "S/N"}) · {ent.cantidad_glosas}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor={`${drawerFieldId}-agrupacion`}
                    className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Agrupacion inicial
                  </label>
                  <select
                    id={`${drawerFieldId}-agrupacion`}
                    value={query.group_by_entity}
                    onChange={(e) =>
                      onQueryChange({
                        group_by_entity: e.target.value as "entidad" | "plan",
                      })
                    }
                    className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <option value="entidad">NIT / Entidad</option>
                    <option value="plan">Plan de Beneficios</option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor={`${drawerFieldId}-estado`}
                    className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Estado de Glosa
                  </label>
                  <select
                    id={`${drawerFieldId}-estado`}
                    value={localFilters.estado}
                    onChange={(e) => onLocalFiltersChange({ estado: e.target.value })}
                    className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <option value="TODOS">Todos los estados</option>
                    {availableFilters.estados.map((est) => (
                      <option key={est} value={est}>
                        {est}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor={`${drawerFieldId}-tipo-servicio`}
                    className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Tipo de Servicio
                  </label>
                  <select
                    id={`${drawerFieldId}-tipo-servicio`}
                    value={localFilters.tipo_servicio}
                    onChange={(e) =>
                      onLocalFiltersChange({ tipo_servicio: e.target.value })
                    }
                    className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <option value="TODOS">Todos los tipos</option>
                    {availableFilters.tipos_servicio.map((tipo) => (
                      <option key={tipo} value={tipo}>
                        {tipo}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor={`${drawerFieldId}-motivo-general`}
                    className="mb-1 block text-[11px] font-bold uppercase tracking-wide text-[var(--text-muted)]"
                  >
                    Motivo General
                  </label>
                  <select
                    id={`${drawerFieldId}-motivo-general`}
                    value={localFilters.motivo_general}
                    onChange={(e) =>
                      onLocalFiltersChange({ motivo_general: e.target.value })
                    }
                    className="focus-ring-clinical h-9 w-full rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-1)] px-3 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <option value="TODOS">Todos los motivos</option>
                    {availableFilters.motivos_general.map((mot) => (
                      <option key={mot.codigo} value={mot.codigo}>
                        {mot.codigo} - {mot.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 border-t border-[var(--border-default)] bg-[var(--bg-surface-1)] px-5 py-3">
                <button
                  type="button"
                  onClick={() => {
                    onResetAll();
                    setDrawerOpen(false);
                  }}
                  className="focus-ring-clinical rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)] px-3.5 py-2 text-xs font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  Restablecer
                </button>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="focus-ring-clinical rounded-xl bg-[var(--accent-primary)] px-4 py-2 text-xs font-semibold text-white hover:bg-[var(--accent-hover)]"
                >
                  Listo
                </button>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
