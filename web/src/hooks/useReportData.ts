"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type React from "react";
import type { GlosasReportResponse } from "@/lib/types";
import { fetchJson, isAbortError } from "@/lib/api";
import type { ReportQueryState } from "@/components/ReportFiltersBar";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import { beginRequest, describeError } from "@/hooks/requestUtils";

const SEARCH_DEBOUNCE_MS = 300;

export function useReportData(
  setQuery: React.Dispatch<React.SetStateAction<ReportQueryState>>
) {
  const [report, setReport] = useState<GlosasReportResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(true);
  const [reportError, setReportError] = useState<string | null>(null);
  const [reportSqlDown, setReportSqlDown] = useState(false);

  const reportAbortRef = useRef<AbortController | null>(null);
  const searchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const cancelSearchDebounce = useCallback(() => {
    if (searchTimerRef.current !== null) {
      clearTimeout(searchTimerRef.current);
      searchTimerRef.current = null;
    }
  }, []);

  // Input updates instantly; only the request waits for the debounce
  const debounceSearch = useCallback(
    (run: () => void) => {
      cancelSearchDebounce();
      searchTimerRef.current = setTimeout(() => {
        searchTimerRef.current = null;
        run();
      }, SEARCH_DEBOUNCE_MS);
    },
    [cancelSearchDebounce]
  );

  // Abort everything on unmount
  useEffect(() => {
    return () => {
      cancelSearchDebounce();
      reportAbortRef.current?.abort();
      reportAbortRef.current = null;
    };
  }, [cancelSearchDebounce]);

  const fetchReport = useCallback(
    async (
      targetQuery: ReportQueryState,
      targetLocal: LocalTableFilters,
      targetPage: number,
      targetPageSize: number,
      refresh = false
    ) => {
      cancelSearchDebounce();
      const controller = beginRequest(reportAbortRef);
      setReportLoading(true);
      setReportError(null);
      setReportSqlDown(false);
      try {
        const params = new URLSearchParams();
        params.set("periodicity", targetQuery.periodicity);
        params.set("mode", targetQuery.mode);
        params.set("group_by_entity", targetQuery.group_by_entity);
        params.set("entidad_filter", targetQuery.entidad_filter || "TODAS");
        params.set("page", String(targetPage));
        params.set("page_size", String(targetPageSize));

        if (targetQuery.fecha_desde && targetQuery.periodicity === "PERSONALIZADO") {
          params.set("fecha_desde", targetQuery.fecha_desde);
        }
        if (targetQuery.fecha_hasta && targetQuery.periodicity === "PERSONALIZADO") {
          params.set("fecha_hasta", targetQuery.fecha_hasta);
        }
        if (targetLocal.search.trim()) {
          params.set("search", targetLocal.search.trim());
        }
        if (targetLocal.estado !== "TODOS") {
          params.set("estado", targetLocal.estado);
        }
        if (targetLocal.tipo_servicio !== "TODOS") {
          params.set("tipo_servicio", targetLocal.tipo_servicio);
        }
        if (targetLocal.motivo_general !== "TODOS") {
          params.set("motivo_general", targetLocal.motivo_general);
        }

        if (refresh) params.set("refresh", "1");

        const reportPayload = await fetchJson<GlosasReportResponse>(
          `/api/v1/glosas/report?${params.toString()}`,
          { signal: controller.signal }
        );
        // A newer request owns the state now
        if (reportAbortRef.current !== controller) return;
        setReport(reportPayload);

        if (targetQuery.periodicity !== "PERSONALIZADO") {
          setQuery((prev) => ({
            ...prev,
            fecha_desde: reportPayload.meta.fecha_desde,
            fecha_hasta: reportPayload.meta.fecha_hasta,
          }));
        }
      } catch (err) {
        if (isAbortError(err) || reportAbortRef.current !== controller) return;
        const d = describeError(err, "Error cargando informe de glosas");
        setReportError(d.message);
        setReportSqlDown(d.sqlDown);
        // Never keep stale/zeroed KPIs when the database is unreachable
        if (d.sqlDown) setReport(null);
      } finally {
        if (reportAbortRef.current === controller) setReportLoading(false);
      }
    },
    [cancelSearchDebounce, setQuery]
  );

  return {
    report,
    reportLoading,
    reportError,
    reportSqlDown,
    fetchReport,
    debounceSearch,
    cancelSearchDebounce,
  };
}
