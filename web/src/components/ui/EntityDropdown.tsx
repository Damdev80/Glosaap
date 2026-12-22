"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Building2, Check, ChevronDown, Search, X } from "lucide-react";
import type { EntidadCatalogoNit } from "@/lib/types";
import { formatInt } from "@/lib/format";

interface EntityDropdownProps {
  entidades: EntidadCatalogoNit[];
  value: string;
  onChange: (filterKey: string) => void;
}

export function EntityDropdown({
  entidades,
  value,
  onChange,
}: EntityDropdownProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    window.addEventListener("keydown", onKey);
    setTimeout(() => inputRef.current?.focus(), 20);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const selected = useMemo(
    () => entidades.find((e) => e.filter_key === value),
    [entidades, value]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entidades;
    return entidades.filter(
      (e) =>
        e.entidad.toLowerCase().includes(q) ||
        (e.nit || "").toLowerCase().includes(q)
    );
  }, [entidades, query]);

  const isFiltered = Boolean(value && value !== "TODAS");

  return (
    <div ref={containerRef} className="relative">
      <div
        className={`inline-flex h-8 max-w-[230px] items-center rounded-lg border text-xs font-medium transition-colors ${
          isFiltered
            ? "border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent-primary)]"
            : "border-[var(--border-default)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
        }`}
      >
        <button
          type="button"
          onClick={() => setOpen((p) => !p)}
          aria-expanded={open}
          title={selected ? `${selected.entidad} (NIT ${selected.nit || "S/N"})` : "Todas las EPS"}
          className={`focus-ring-clinical inline-flex h-full min-w-0 flex-1 items-center gap-1.5 rounded-lg pl-2.5 ${
            isFiltered ? "pr-1.5" : "pr-2.5"
          }`}
        >
          <Building2 className="h-3.5 w-3.5 shrink-0 opacity-75" aria-hidden="true" />
          <span className="truncate">
            {selected ? selected.entidad : `Todas las EPS (${entidades.length})`}
          </span>
          {!isFiltered && (
            <ChevronDown className="h-3.5 w-3.5 shrink-0 opacity-60" aria-hidden="true" />
          )}
        </button>
        {isFiltered && (
          <button
            type="button"
            aria-label="Quitar filtro de entidad"
            onClick={() => onChange("TODAS")}
            className="focus-ring-clinical mr-2.5 shrink-0 rounded p-0.5 hover:bg-black/10 dark:hover:bg-white/10"
          >
            <X className="h-3 w-3" aria-hidden="true" />
          </button>
        )}
      </div>

      {open && (
        <div
          style={{ boxShadow: "var(--shadow-popover)" }}
          className="absolute right-0 top-10 z-50 w-[340px] rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)] p-2 text-xs"
        >
          <div className="relative mb-2">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]"
              aria-hidden="true"
            />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Buscar EPS o NIT..."
              className="focus-ring-clinical h-8 w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface-1)] pl-8 pr-3 text-xs text-[var(--text-primary)]"
            />
          </div>

          <div className="max-h-64 space-y-0.5 overflow-y-auto">
            <button
              type="button"
              onClick={() => {
                onChange("TODAS");
                setOpen(false);
              }}
              className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left transition-colors ${
                !isFiltered
                  ? "bg-[var(--accent-soft)] font-semibold text-[var(--accent-primary)]"
                  : "text-[var(--text-primary)] hover:bg-[var(--bg-surface-1)]"
              }`}
            >
              <span>Todas las EPS / Pagadores</span>
              <span className="font-mono text-[11px] tabular-nums text-[var(--text-muted)]">
                {entidades.length}
              </span>
            </button>

            {filtered.map((ent, idx) => {
              const active = ent.filter_key === value;
              return (
                <button
                  key={`${ent.filter_key}-${idx}`}
                  type="button"
                  onClick={() => {
                    onChange(ent.filter_key);
                    setOpen(false);
                  }}
                  className={`flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left transition-colors ${
                    active
                      ? "bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                      : "text-[var(--text-primary)] hover:bg-[var(--bg-surface-1)]"
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <p className={`leading-snug ${active ? "font-semibold" : "font-medium"}`}>
                      {ent.entidad}
                    </p>
                    <p className="font-mono text-[10px] text-[var(--text-muted)]">
                      NIT {ent.nit || "S/N"}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5 pt-0.5">
                    <span className="rounded bg-[var(--bg-surface-1)] px-1.5 py-0.5 font-mono text-[10px] font-semibold tabular-nums text-[var(--text-secondary)]">
                      {formatInt(ent.cantidad_glosas)}
                    </span>
                    {active && <Check className="h-3.5 w-3.5 text-[var(--accent-primary)]" />}
                  </div>
                </button>
              );
            })}

            {filtered.length === 0 && (
              <p className="px-3 py-4 text-center text-[var(--text-muted)]">
                Sin coincidencias para &ldquo;{query}&rdquo;
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
