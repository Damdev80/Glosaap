"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { fetchBlob, isAbortError } from "@/lib/api";
import type { ReportQueryState } from "@/components/ReportFiltersBar";
import { beginRequest, buildQueryParams, sectionErrorText } from "@/hooks/requestUtils";

export function useExport(query: ReportQueryState) {
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [exportToast, setExportToast] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const exportMenuRef = useRef<HTMLDivElement | null>(null);
  const exportAbortRef = useRef<AbortController | null>(null);

  // Abort on unmount
  useEffect(() => {
    return () => {
      exportAbortRef.current?.abort();
      exportAbortRef.current = null;
    };
  }, []);

  // Close export popover when clicking outside
  useEffect(() => {
    if (!exportMenuOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (exportMenuRef.current && !exportMenuRef.current.contains(e.target as Node)) {
        setExportMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [exportMenuOpen]);

  const handleExport = useCallback(
    async (kind: "excel" | "pdf") => {
      const params = buildQueryParams(query);
      const label = kind === "excel" ? "Excel (.xlsx)" : "PDF ejecutivo";
      const controller = beginRequest(exportAbortRef);
      setExportError(null);
      setExportToast(`Descargando ${label}...`);
      try {
        const { blob, filename } = await fetchBlob(
          `/api/v1/glosas/export/${kind}?${params.toString()}`,
          {
            signal: controller.signal,
            defaultFilename: kind === "excel" ? "glosas_reporte.xlsx" : "glosas_resumen.pdf",
          }
        );
        const objectUrl = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = objectUrl;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
        setExportToast(`${label} descargado`);
        setTimeout(() => setExportToast(null), 3200);
      } catch (err) {
        if (isAbortError(err)) return;
        setExportToast(null);
        const d = sectionErrorText(err, "No se pudo exportar");
        setExportError(`No se pudo exportar: ${d.text}`);
      }
    },
    [query]
  );

  return {
    exportMenuOpen,
    setExportMenuOpen,
    exportMenuRef,
    exportToast,
    exportError,
    setExportError,
    handleExport,
  };
}
