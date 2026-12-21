"use client";

import React, { useState } from "react";
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from "lucide-react";

interface PaginationFooterProps {
  page: number;
  pageSize: number;
  totalPages: number;
  totalFiltered: number;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange: (nextSize: number) => void;
}

export function PaginationFooter({
  page,
  pageSize,
  totalPages,
  totalFiltered,
  onPageChange,
  onPageSizeChange,
}: PaginationFooterProps) {
  const [jumpInput, setJumpInput] = useState("");

  const handleJump = (e: React.FormEvent) => {
    e.preventDefault();
    const num = Number(jumpInput);
    if (Number.isFinite(num) && num >= 1 && num <= totalPages) {
      onPageChange(Math.floor(num));
      setJumpInput("");
    }
  };

  const pageNumbers: Array<number | "..."> = [];
  if (totalPages <= 5) {
    for (let i = 1; i <= totalPages; i += 1) pageNumbers.push(i);
  } else {
    pageNumbers.push(1);
    if (page > 3) pageNumbers.push("...");
    const start = Math.max(2, page - 1);
    const end = Math.min(totalPages - 1, page + 1);
    for (let i = start; i <= end; i += 1) pageNumbers.push(i);
    if (page < totalPages - 2) pageNumbers.push("...");
    pageNumbers.push(totalPages);
  }

  return (
    <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-[var(--border-default)] bg-[var(--bg-surface-elevated)] px-6 py-2.5 text-xs">
      {/* Left: Showing per page */}
      <div className="flex items-center gap-2 text-[var(--text-muted)]">
        <span>Mostrando por página</span>
        <select
          aria-label="Registros por página"
          value={pageSize}
          onChange={(e) => onPageSizeChange(Number(e.target.value))}
          className="focus-ring-clinical h-7 rounded-lg border border-[var(--border-default)] bg-[var(--bg-canvas)] px-2 font-mono text-xs font-semibold text-[var(--text-primary)]"
        >
          <option value={25}>25</option>
          <option value={50}>50</option>
          <option value={100}>100</option>
          <option value={250}>250</option>
        </select>
        <span className="hidden font-mono tabular-nums sm:inline">
          ({totalFiltered.toLocaleString("es-CO")} registros)
        </span>
      </div>

      {/* Center: Page numbers */}
      <div className="flex items-center gap-1">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(1)}
          aria-label="Primera página"
          className="focus-ring-clinical flex h-7 w-7 items-center justify-center rounded-lg border border-[var(--border-default)] text-[var(--text-secondary)] hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35"
        >
          <ChevronsLeft className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Pagina anterior"
          className="focus-ring-clinical flex h-7 w-7 items-center justify-center rounded-lg border border-[var(--border-default)] text-[var(--text-secondary)] hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
        </button>

        {pageNumbers.map((item, idx) =>
          item === "..." ? (
            <span key={`dots-${idx}`} className="px-1.5 text-[var(--text-muted)]">
              ...
            </span>
          ) : (
            <button
              key={`p-${item}`}
              type="button"
              onClick={() => onPageChange(item)}
              className={`focus-ring-clinical flex h-7 min-w-[28px] items-center justify-center rounded-lg px-2 font-mono text-xs font-semibold transition ${
                page === item
                  ? "bg-[#188DCC] text-white"
                  : "border border-transparent text-[var(--text-secondary)] hover:border-[var(--border-default)] hover:bg-[var(--bg-surface-1)]"
              }`}
            >
              {item}
            </button>
          )
        )}

        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Pagina siguiente"
          className="focus-ring-clinical flex h-7 w-7 items-center justify-center rounded-lg border border-[var(--border-default)] text-[var(--text-secondary)] hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35"
        >
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(totalPages)}
          aria-label="Ultima página"
          className="focus-ring-clinical flex h-7 w-7 items-center justify-center rounded-lg border border-[var(--border-default)] text-[var(--text-secondary)] hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35"
        >
          <ChevronsRight className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Right: Go to page */}
      <form onSubmit={handleJump} className="hidden items-center gap-1.5 md:flex">
        <span className="text-[var(--text-muted)]">Ir a página</span>
        <input
          type="number"
          min={1}
          max={totalPages}
          value={jumpInput}
          onChange={(e) => setJumpInput(e.target.value)}
          placeholder={String(page)}
          className="focus-ring-clinical h-7 w-12 rounded-lg border border-[var(--border-default)] bg-[var(--bg-canvas)] px-2 text-center font-mono text-xs text-[var(--text-primary)]"
        />
        <button
          type="submit"
          className="focus-ring-clinical inline-flex h-7 items-center gap-0.5 rounded-lg border border-[var(--border-default)] px-2.5 text-xs font-semibold text-[#188DCC] hover:border-[#188DCC] hover:bg-[var(--accent-soft)]"
        >
          Ir
          <ChevronRight className="h-3 w-3" />
        </button>
      </form>
    </footer>
  );
}
