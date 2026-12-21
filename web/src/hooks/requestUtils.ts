import type React from "react";
import { ApiRequestError } from "@/lib/api";
import type { ReportQueryState } from "@/components/ReportFiltersBar";

export const SQL_DOWN_TITLE = "No hay conexión con la base de datos DGH";

export interface DescribedError {
  message: string;
  sqlDown: boolean;
}

export function describeError(err: unknown, fallback: string): DescribedError {
  if (err instanceof ApiRequestError) {
    return { message: err.message, sqlDown: err.status === 503 };
  }
  return { message: err instanceof Error ? err.message : fallback, sqlDown: false };
}

export function sectionErrorText(err: unknown, fallback: string): { text: string; sqlDown: boolean } {
  const d = describeError(err, fallback);
  return {
    text: d.sqlDown ? `${SQL_DOWN_TITLE}: ${d.message}` : d.message,
    sqlDown: d.sqlDown,
  };
}

// Aborts the previous request stored in the ref and returns a fresh controller.
export function beginRequest(ref: React.MutableRefObject<AbortController | null>): AbortController {
  ref.current?.abort();
  const controller = new AbortController();
  ref.current = controller;
  return controller;
}

// Query params shared by the section endpoints and the export endpoints.
export function buildQueryParams(targetQuery: ReportQueryState): URLSearchParams {
  const params = new URLSearchParams();
  params.set("periodicity", targetQuery.periodicity);
  params.set("mode", targetQuery.mode);
  params.set("group_by_entity", targetQuery.group_by_entity);
  params.set("entidad_filter", targetQuery.entidad_filter || "TODAS");
  if (targetQuery.fecha_desde && targetQuery.periodicity === "PERSONALIZADO") {
    params.set("fecha_desde", targetQuery.fecha_desde);
  }
  if (targetQuery.fecha_hasta && targetQuery.periodicity === "PERSONALIZADO") {
    params.set("fecha_hasta", targetQuery.fecha_hasta);
  }
  return params;
}
