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
    <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-white px-6 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-950">
      {/* Left: Showing per page */}
      <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400">
        <span>Mostrando por pagina</span>
        <select
          aria-label="Registros por pagina"
          value={pageSize}
          onChange={(e) => onPageSizeChange(Number(e.target.value))}
          className="h-7 rounded-lg border border-slate-200 bg-white px-2 text-xs font-semibold text-slate-900 outline-none focus:border-[#188DCC] dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
        >
          <option value={25}>25</option>
          <option value={50}>50</option>
          <option value={100}>100</option>
        </select>
        <span className="hidden text-slate-400 sm:inline">
          ({totalFiltered.toLocaleString("es-CO")} registros)
        </span>
      </div>

      {/* Center: Page numbers */}
      <div className="flex items-center gap-1">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(1)}
          aria-label="Primera pagina"
          className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35 dark:border-slate-800 dark:text-slate-400"
        >
          <ChevronsLeft className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Pagina anterior"
          className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35 dark:border-slate-800 dark:text-slate-400"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
        </button>

        {pageNumbers.map((item, idx) =>
          item === "..." ? (
            <span key={`dots-${idx}`} className="px-1.5 text-slate-400">
              ...
            </span>
          ) : (
            <button
              key={`p-${item}`}
              type="button"
              onClick={() => onPageChange(item)}
              className={`flex h-7 min-w-[28px] items-center justify-center rounded-lg px-2 text-xs font-semibold transition ${
                page === item
                  ? "bg-[#188DCC] text-white"
                  : "border border-transparent text-slate-600 hover:border-slate-200 hover:bg-slate-50 dark:text-slate-300 dark:hover:bg-slate-800"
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
          className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35 dark:border-slate-800 dark:text-slate-400"
        >
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(totalPages)}
          aria-label="Ultima pagina"
          className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:border-[#188DCC] hover:text-[#188DCC] disabled:opacity-35 dark:border-slate-800 dark:text-slate-400"
        >
          <ChevronsRight className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Right: Go to page */}
      <form onSubmit={handleJump} className="hidden items-center gap-1.5 md:flex">
        <span className="text-slate-500 dark:text-slate-400">Ir a pagina</span>
        <input
          type="number"
          min={1}
          max={totalPages}
          value={jumpInput}
          onChange={(e) => setJumpInput(e.target.value)}
          placeholder={String(page)}
          className="h-7 w-12 rounded-lg border border-slate-200 bg-white px-2 text-center text-xs text-slate-900 outline-none focus:border-[#188DCC] dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
        />
        <button
          type="submit"
          className="inline-flex h-7 items-center gap-0.5 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold text-[#188DCC] hover:bg-[#EAF5FC] dark:border-slate-700 dark:hover:bg-slate-800"
        >
          Ir
          <ChevronRight className="h-3 w-3" />
        </button>
      </form>
    </footer>
  );
}
