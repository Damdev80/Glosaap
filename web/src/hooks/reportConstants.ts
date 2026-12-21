import type { ReportQueryState } from "@/components/ReportFiltersBar";
import type { LocalTableFilters } from "@/components/ReportTablesPanel";
import type { SidebarActiveKey } from "@/components/WorkspaceSidebar";

export const DEFAULT_QUERY: ReportQueryState = {
  periodicity: "MENSUAL",
  mode: "rolling",
  fecha_desde: "",
  fecha_hasta: "",
  entidad_filter: "TODAS",
  group_by_entity: "entidad",
};

export const DEFAULT_LOCAL_FILTERS: LocalTableFilters = {
  search: "",
  estado: "TODOS",
  tipo_servicio: "TODOS",
  motivo_general: "TODOS",
};

export const VIEW_TITLES: Record<SidebarActiveKey, string> = {
  centros: "Centros de Costo",
  detalle: "Informe de Glosas",
  servicios: "Por Servicio",
  diferencias: "Diferencias Mensuales",
  motivos: "Top Motivos Generales",
  conceptos: "Top Conceptos de Objeción",
  facturadores: "Por Facturador",
  devoluciones: "Devoluciones de Facturas",
  inventario: "Inventario y Gestión (Aceptadas / Conciliación)",
  recaudo: "Recaudo Efectivo, Reincidencia y Compromisos",
  trazabilidad: "Trazabilidad de Lotes",
  telemetria: "Telemetría del Sistema",
};

export const VALID_TABS: SidebarActiveKey[] = [
  "centros",
  "detalle",
  "servicios",
  "diferencias",
  "motivos",
  "conceptos",
  "facturadores",
  "devoluciones",
  "inventario",
  "recaudo",
  "trazabilidad",
  "telemetria",
];
