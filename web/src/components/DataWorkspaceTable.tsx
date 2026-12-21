"use client";

import React from "react";
import type { GlosasReportResponse } from "@/lib/types";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import {
  DetalleSelectionBar,
  DetalleTable,
  useDetalleState,
} from "@/components/workspace/DetalleTable";
import { ServiciosTable, useServiciosState } from "@/components/workspace/ServiciosTable";
import { DiferenciasMensualesView } from "@/components/workspace/DiferenciasMensualesView";
import { MotivosView, useMotivosState } from "@/components/workspace/MotivosView";
import { ConceptosTable, useConceptosState } from "@/components/workspace/ConceptosTable";
import {
  FacturadoresTable,
  useFacturadoresState,
} from "@/components/workspace/FacturadoresTable";

export type ReportTableTab =
  | "detalle"
  | "servicios"
  | "centros"
  | "diferencias"
  | "motivos"
  | "conceptos"
  | "facturadores";

interface DataWorkspaceTableProps {
  report: GlosasReportResponse;
  activeTab: ReportTableTab;
  filters: LocalTableFilters;
  onQuickPeriodicity?: (periodicity: string) => void;
}

export function DataWorkspaceTable({
  report,
  activeTab,
  filters,
  onQuickPeriodicity,
}: DataWorkspaceTableProps) {
  // Per-tab state is kept here so filters/selection survive switching tabs
  const detalle = useDetalleState(report.registros_page.items, filters);
  const servicios = useServiciosState(report, filters);
  const motivos = useMotivosState(report, filters);
  const conceptos = useConceptosState(report, filters);
  const facturadores = useFacturadoresState(report, filters);

  return (
    <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface-elevated)]">
      <div className="flex-1 overflow-auto">
        {activeTab === "detalle" && <DetalleTable state={detalle} />}
        {activeTab === "servicios" && <ServiciosTable state={servicios} />}
        {activeTab === "diferencias" && (
          <DiferenciasMensualesView report={report} onQuickPeriodicity={onQuickPeriodicity} />
        )}
        {activeTab === "motivos" && <MotivosView state={motivos} />}
        {activeTab === "conceptos" && <ConceptosTable state={conceptos} />}
        {activeTab === "facturadores" && <FacturadoresTable state={facturadores} />}
      </div>

      {/* Floating Bottom Selection Bar */}
      <DetalleSelectionBar activeTab={activeTab} state={detalle} />
    </div>
  );
}
