"use client";

import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, Building2, ChevronRight, FileText, Layers } from "lucide-react";
import type { RegistroGlosa, ResumenCentroCosto } from "@/lib/types";
import { formatCop, formatCopCompact, formatInt, formatPct } from "@/lib/format";
import {
  TRANSITION_BASE,
  TRANSITION_FAST,
  usePrefersReducedMotion,
} from "@/lib/motion";
import { SeverityChip } from "@/components/ui/SeverityChip";

interface ExpandToggleButtonProps {
  expanded: boolean;
  onToggle: () => void;
  label: string;
}

export function ExpandToggleButton({
  expanded,
  onToggle,
  label,
}: ExpandToggleButtonProps) {
  const reducedMotion = usePrefersReducedMotion();

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-expanded={expanded}
      aria-label={label}
      title={expanded ? "Ocultar detalle" : "Ver motivos, entidades y facturas"}
      className={`focus-ring-clinical inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border transition-colors duration-150 ${
        expanded
          ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
          : "border-[var(--border-default)] bg-[var(--bg-canvas)] text-[var(--accent-primary)] hover:border-[var(--accent-primary)] hover:bg-[var(--accent-soft)]"
      }`}
    >
      <motion.span
        animate={{ rotate: expanded ? 90 : 0 }}
        transition={reducedMotion ? { duration: 0 } : TRANSITION_FAST}
        className="inline-flex"
      >
        <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
      </motion.span>
    </button>
  );
}

interface ExpandableRowProps {
  isOpen: boolean;
  colSpan: number;
  children: React.ReactNode;
}

export function ExpandableRow({
  isOpen,
  colSpan,
  children,
}: ExpandableRowProps) {
  const reducedMotion = usePrefersReducedMotion();

  return (
    <AnimatePresence initial={false}>
      {isOpen && (
        <tr className="bg-[var(--bg-surface-1)]">
          <td
            colSpan={colSpan}
            className="border-b border-l-[3px] border-b-[var(--border-default)] border-l-[var(--accent-primary)] p-0"
          >
            <motion.div
              initial={reducedMotion ? false : { opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={reducedMotion ? { opacity: 0 } : { opacity: 0, height: 0 }}
              transition={reducedMotion ? { duration: 0 } : TRANSITION_BASE}
              className="overflow-hidden"
            >
              <div className="p-4">{children}</div>
            </motion.div>
          </td>
        </tr>
      )}
    </AnimatePresence>
  );
}

interface CentroCostoPreviewPanelProps {
  centro: ResumenCentroCosto;
  registros: RegistroGlosa[];
  onFilterToCentro?: (centroName: string) => void;
}

export function CentroCostoPreviewPanel({
  centro,
  registros,
  onFilterToCentro,
}: CentroCostoPreviewPanelProps) {
  const [openConceptoKey, setOpenConceptoKey] = useState<string | null>(null);
  const conceptos = centro.conceptos || [];
  const entidades = centro.entidades || [];

  // Facturas mas afectadas en este centro de costo (extraidas de los registros disponibles)
  const ccNameUpper = centro.nombre_centro_costo.trim().toUpperCase();
  const facturasMap = new Map<
    string,
    { numero: string; entidad: string; glosas: number; valor: number }
  >();
  for (const r of registros) {
    if (String(r.centro_costo || "").trim().toUpperCase() !== ccNameUpper) continue;
    const fac = String(r.numero_factura || "").trim();
    if (!fac) continue;
    const prev = facturasMap.get(fac) || {
      numero: fac,
      entidad: r.entidad_eps || "SIN ENTIDAD",
      glosas: 0,
      valor: 0,
    };
    prev.glosas += 1;
    prev.valor += Number(r.valor_glosado || 0);
    facturasMap.set(fac, prev);
  }
  const topFacturas = Array.from(facturasMap.values())
    .sort((a, b) => b.valor - a.valor)
    .slice(0, 5);

  const density =
    centro.facturas_afectadas > 0
      ? centro.cantidad_glosas / centro.facturas_afectadas
      : 0;

  return (
    <div className="space-y-4">
      {/* Header strip inside preview */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-2.5">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="font-bold text-[var(--text-primary)]">
            {centro.codigo_centro_costo} · {centro.nombre_centro_costo}
          </span>
          <span className="rounded-full border border-[var(--border-default)] bg-[var(--bg-canvas)] px-2.5 py-0.5 font-mono text-[11px] tabular-nums text-[var(--text-secondary)]">
            Densidad: {density.toFixed(1)} glosas/factura
          </span>
          <span className="rounded-full bg-[var(--accent-soft)] px-2.5 py-0.5 font-mono text-[11px] font-bold tabular-nums text-[var(--accent-primary)]">
            {formatCop(centro.total_valor_glosado)} ({formatPct(centro.participacion_pct)})
          </span>
        </div>

        {onFilterToCentro && (
          <button
            type="button"
            onClick={() => onFilterToCentro(centro.nombre_centro_costo)}
            className="focus-ring-clinical inline-flex items-center gap-1 rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)] px-3 py-1.5 text-[11px] font-bold text-[var(--accent-primary)] transition-colors hover:bg-[var(--accent-primary)] hover:text-white"
          >
            <span>Ver glosas de este centro</span>
            <ArrowRight className="h-3 w-3" />
          </button>
        )}
      </div>

      {/* 1. Conceptos / Motivos glosados */}
      <div>
        <p className="mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-primary)]">
          <Layers className="h-3.5 w-3.5" />
          1. Conceptos glosados ({conceptos.length})
        </p>

        {conceptos.length === 0 ? (
          <p className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-xs text-[var(--text-muted)]">
            Sin detalle de conceptos en el rango actual.
          </p>
        ) : (
          <div className="max-h-64 overflow-auto rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)]">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead className="sticky top-0 bg-[#E9F5FC]/80 text-[10px] font-bold uppercase text-[#0F5D88] dark:bg-[#10293E]/80 dark:text-[#67C8F5]">
                <tr className="border-b border-[var(--border-default)]">
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2">
                    Motivo
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2">
                    Codigo / Concepto
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2 text-right">
                    Glosas
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2 text-right">
                    Facturas
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2 text-right">
                    Valor Glosado
                  </th>
                  <th className="px-2.5 py-2 text-right">% Centro</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {conceptos.slice(0, 15).map((con) => {
                  const key = `${con.codigo_concepto}::${con.nombre_concepto}`;
                  const isOpen = openConceptoKey === key;
                  const conEnts = con.entidades || [];
                  return (
                    <React.Fragment key={key}>
                      <tr className="hover:bg-[var(--bg-surface-1)]">
                        <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5">
                          <SeverityChip
                            variant="motivo"
                            value={con.motivo_general_codigo}
                          />
                        </td>
                        <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5">
                          <div className="flex items-center gap-1.5">
                            {conEnts.length > 0 && (
                              <button
                                type="button"
                                onClick={() =>
                                  setOpenConceptoKey(isOpen ? null : key)
                                }
                                title="Ver entidades para este concepto"
                                className={`h-5 w-5 shrink-0 rounded-md border font-mono text-[10px] font-bold ${
                                  isOpen
                                    ? "border-[var(--accent-primary)] bg-[var(--accent-primary)] text-white"
                                    : "border-[var(--border-default)] text-[var(--accent-primary)]"
                                }`}
                              >
                                {isOpen ? "-" : "+"}
                              </button>
                            )}
                            <span className="font-mono font-semibold text-[var(--text-secondary)]">
                              {con.codigo_concepto}
                            </span>
                            <span className="truncate font-medium text-[var(--text-primary)]">
                              {con.nombre_concepto}
                            </span>
                          </div>
                        </td>
                        <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5 text-right font-mono tabular-nums">
                          {formatInt(con.cantidad_glosas)}
                        </td>
                        <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5 text-right font-mono tabular-nums">
                          {formatInt(con.facturas_afectadas)}
                        </td>
                        <td
                          title={formatCop(con.total_valor_glosado)}
                          className="border-r border-[var(--border-subtle)] px-2.5 py-1.5 text-right font-mono font-bold tabular-nums text-[var(--text-primary)]"
                        >
                          {formatCopCompact(con.total_valor_glosado)}
                        </td>
                        <td className="px-2.5 py-1.5 text-right font-mono font-bold tabular-nums text-[var(--accent-primary)]">
                          {formatPct(con.participacion_pct)}
                        </td>
                      </tr>

                      {isOpen && conEnts.length > 0 && (
                        <tr className="bg-[var(--bg-surface-1)]">
                          <td colSpan={6} className="px-4 py-2">
                            <div className="flex flex-wrap gap-1.5">
                              {conEnts.map((ce) => (
                                <span
                                  key={`${key}::${ce.nit}::${ce.entidad}`}
                                  className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-border)] bg-[var(--bg-canvas)] px-2.5 py-0.5 text-[10px] font-medium text-[var(--text-primary)]"
                                >
                                  <span>{ce.entidad}</span>
                                  <span className="font-mono font-bold tabular-nums text-[var(--accent-primary)]">
                                    {formatCopCompact(ce.total_valor_glosado)}
                                  </span>
                                </span>
                              ))}
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 2. Entidades (mas abajo de Conceptos) + Top Facturas */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-7">
          <p className="mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-teal-700 dark:text-teal-300">
            <Building2 className="h-3.5 w-3.5" />
            2. Entidades (EPS / NIT) ({entidades.length})
          </p>

          <div className="overflow-auto rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)]">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead className="bg-teal-50/70 text-[10px] font-bold uppercase text-teal-800 dark:bg-teal-950/40 dark:text-teal-300">
                <tr className="border-b border-[var(--border-default)]">
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2">
                    NIT / Entidad
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2 text-right">
                    Glosas
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2 text-right">
                    Facturas
                  </th>
                  <th className="border-r border-[var(--border-subtle)] px-2.5 py-2 text-right">
                    Valor
                  </th>
                  <th className="px-2.5 py-2 text-right">% Centro</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {entidades.map((ent) => (
                  <tr
                    key={`${ent.nit}::${ent.entidad}`}
                    className="hover:bg-[var(--bg-surface-1)]"
                  >
                    <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5">
                      <span className="font-semibold text-[var(--text-primary)]">
                        {ent.entidad}
                      </span>
                      <span className="ml-1.5 font-mono text-[10px] text-[var(--text-muted)]">
                        {ent.nit || "S/N"}
                      </span>
                    </td>
                    <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5 text-right font-mono tabular-nums">
                      {formatInt(ent.cantidad_glosas)}
                    </td>
                    <td className="border-r border-[var(--border-subtle)] px-2.5 py-1.5 text-right font-mono tabular-nums">
                      {formatInt(ent.facturas_afectadas)}
                    </td>
                    <td
                      title={formatCop(ent.total_valor_glosado)}
                      className="border-r border-[var(--border-subtle)] px-2.5 py-1.5 text-right font-mono font-bold tabular-nums text-[var(--text-primary)]"
                    >
                      {formatCopCompact(ent.total_valor_glosado)}
                    </td>
                    <td className="px-2.5 py-1.5 text-right font-mono font-bold tabular-nums text-[var(--sev-low-fg)]">
                      {formatPct(ent.participacion_pct)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="xl:col-span-5">
          <p className="mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
            <FileText className="h-3.5 w-3.5" />
            Facturas mas afectadas ({topFacturas.length})
          </p>

          <div className="overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-canvas)]">
            {topFacturas.length === 0 ? (
              <p className="px-3 py-3 text-[11px] text-[var(--text-muted)]">
                Sin muestra de facturas en la pagina cargada.
              </p>
            ) : (
              <div className="divide-y divide-[var(--border-subtle)]">
                {topFacturas.map((fac) => (
                  <div
                    key={fac.numero}
                    className="flex items-center justify-between gap-2 px-3 py-2 text-[11px]"
                  >
                    <div className="min-w-0">
                      <p className="inline-block rounded-md bg-indigo-50 px-1.5 py-0.5 font-mono font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                        {fac.numero}
                      </p>
                      <p className="truncate text-[10px] text-[var(--text-muted)]">
                        {fac.entidad} · {fac.glosas} glosas
                      </p>
                    </div>
                    <span
                      title={formatCop(fac.valor)}
                      className="shrink-0 font-mono font-bold tabular-nums text-[var(--text-primary)]"
                    >
                      {formatCopCompact(fac.valor)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
