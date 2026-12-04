"use client";

import React, { useEffect, useRef } from "react";
import gsap from "gsap";
import { Building2 } from "lucide-react";
import type { ResumenEntidad } from "@/lib/types";
import { formatCopCompact, formatInt, formatPct } from "@/lib/format";

interface EntitiesStripProps {
  entities: ResumenEntidad[];
  selectedFilter: string;
  groupingMode: "entidad" | "plan";
  onSelectEntity: (filterKey: string) => void;
}

export function EntitiesStrip({
  entities,
  selectedFilter,
  groupingMode,
  onSelectEntity,
}: EntitiesStripProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const topEntities = entities.slice(0, 8);

  useEffect(() => {
    if (!wrapRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        "[data-gs-bar]",
        { scaleX: 0 },
        {
          scaleX: 1,
          duration: 0.65,
          stagger: 0.05,
          ease: "power2.out",
          transformOrigin: "left center",
        }
      );
    }, wrapRef);

    return () => ctx.revert();
  }, [entities]);

  return (
    <section
      ref={wrapRef}
      className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900/90"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Building2 className="h-4 w-4 text-blue-700 dark:text-sky-400" />
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Participacion por {groupingMode === "plan" ? "Plan de Beneficios" : "Entidad / NIT"}
          </h2>
        </div>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          Haz clic en una tarjeta para filtrar el informe
        </span>
      </div>

      {topEntities.length === 0 ? (
        <p className="py-4 text-center text-xs text-slate-500 dark:text-slate-400">
          Sin entidades registradas en el periodo seleccionado.
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {topEntities.map((item) => {
            const isSelected = selectedFilter === item.filter_key;
            return (
              <button
                key={`${item.filter_key}-${item.entidad}`}
                type="button"
                onClick={() =>
                  onSelectEntity(isSelected ? "TODAS" : item.filter_key)
                }
                className={`rounded-xl border p-3 text-left transition ${
                  isSelected
                    ? "border-blue-600 bg-blue-50/70 ring-1 ring-blue-500/40 dark:border-sky-500 dark:bg-blue-950/50"
                    : "border-slate-200/80 bg-slate-50/60 hover:border-blue-300 hover:bg-white dark:border-slate-800 dark:bg-slate-950/60 dark:hover:border-slate-700"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="line-clamp-1 text-xs font-bold text-slate-900 dark:text-white">
                    {item.entidad}
                  </p>
                  <span className="shrink-0 rounded-md bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold text-blue-800 dark:bg-blue-950 dark:text-sky-300">
                    {formatPct(item.participacion_pct)}
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                  {item.nit ? `NIT ${item.nit}` : "Sin NIT"} · {item.planes_beneficios} planes
                </p>

                <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    data-gs-bar
                    className="h-full rounded-full bg-gradient-to-r from-blue-600 to-teal-500"
                    style={{ width: `${Math.min(Math.max(item.participacion_pct, 4), 100)}%` }}
                  />
                </div>

                <div className="mt-2 flex items-center justify-between text-[11px]">
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    {formatCopCompact(item.valor_glosado)}
                  </span>
                  <span className="text-slate-500 dark:text-slate-400">
                    {formatInt(item.cantidad_glosas)} glosas
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
