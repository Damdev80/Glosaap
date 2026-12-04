export type ThemeMode = "light" | "dark";

export type NavSectionKey = "informe" | "trazabilidad" | "telemetria";

export interface HealthStatus {
  status: string;
  app_version: string;
  sql: {
    ok: boolean;
    message: string;
    database: string | null;
    latest_date: string | null;
  };
  mercurio: {
    ok: boolean;
    status_code?: number;
    error?: string | null;
  };
}

export interface ReportMeta {
  periodicity: string;
  period_label: string;
  fecha_desde: string;
  fecha_hasta: string;
  generated_at: string;
  database_name: string;
  table_name: string;
  entity_grouping_mode: "entidad" | "plan";
  is_preview_data: boolean;
  source_note: string;
}

export interface ReportKpis {
  total_glosas: number;
  total_facturas: number;
  valor_total_facturado: number;
  valor_total_glosado: number;
  porcentaje_glosado: number;
  promedio_por_glosa: number;
}

export interface EntidadCatalogoNit {
  nit: string;
  entidad: string;
  filter_key: string;
  cantidad_glosas: number;
}

export interface ResumenEntidad {
  entidad: string;
  nit: string;
  filter_key: string;
  planes_beneficios: number;
  cantidad_glosas: number;
  facturas_unicas: number;
  valor_facturado: number;
  valor_glosado: number;
  participacion_pct: number;
}

export interface ResumenEstado {
  estado: string;
  cantidad_glosas: number;
  valor_glosado: number;
  participacion_pct: number;
}

export interface ResumenServicio {
  codigo_servicio: string;
  servicio_glosado: string;
  tipo_servicio: string;
  codigo_cum: string;
  codigo_ium: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
}

export interface ResumenFacturador {
  usuario_facturador: string;
  nombre_facturador: string;
  cantidad_items_glosados: number;
  facturas_glosadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
}

export interface ResumenConcepto {
  codigo_concepto: string;
  nombre_concepto: string;
  clase_objecion: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
}

export interface CentroCostoEntidadItem {
  nit: string;
  entidad: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
}

export interface CentroCostoConceptoItem {
  codigo_concepto: string;
  nombre_concepto: string;
  motivo_general_codigo: string;
  motivo_general_label: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
  entidades?: CentroCostoEntidadItem[];
}

export interface ResumenCentroCosto {
  codigo_centro_costo: string;
  nombre_centro_costo: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
  conceptos?: CentroCostoConceptoItem[];
  entidades?: CentroCostoEntidadItem[];
}

export interface DiferenciaMensualItem {
  mes: string;
  mes_label: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  dif_glosas: number | null;
  dif_facturas: number | null;
  dif_valor_glosado: number | null;
  variacion_glosas_pct: number | null;
  variacion_valor_pct: number | null;
  top_entidad: string;
  top_motivo_codigo: string;
  top_motivo_label: string;
}

export interface DiferenciasMensualesResumen {
  total_meses: number;
  es_multimes: boolean;
  mes_mayor_glosa: string | null;
  mes_mayor_valor: number;
  mes_menor_glosa: string | null;
  mes_menor_valor: number;
  dif_primero_ultimo_valor: number;
  var_primero_ultimo_pct: number;
}

export interface ResumenMotivoGeneral {
  codigo_motivo: string;
  motivo_general: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
}

export interface RegistroGlosa {
  id_glosa: string;
  referencia_glosa_eps: string;
  fecha_glosa: string;
  fecha_factura: string;
  fecha_servicio: string;
  fecha_registro_glosa: string;
  dias_factura_glosa: number | string;
  numero_factura: string;
  nit_entidad: string;
  entidad_eps: string;
  plan_beneficios: string;
  codigo_glosa: string;
  concepto_glosa: string;
  motivo_general_codigo?: string;
  motivo_general_label?: string;
  valor_facturado: number;
  valor_glosado: number;
  estado_glosa: string;
  usuario_auditor: string;
  codigo_servicio: string;
  tipo_servicio: string;
  servicio_glosado: string;
  codigo_cum: string;
  codigo_ium: string;
  codigo_centro_costo: string;
  centro_costo: string;
  observacion_general: string;
}

export interface AvailableFilters {
  estados: string[];
  tipos_servicio: string[];
  motivos_general: Array<{ codigo: string; label: string }>;
}

export interface RegistrosPage {
  items: RegistroGlosa[];
  total_filtered: number;
  total_records: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface GlosasReportResponse {
  meta: ReportMeta;
  kpis: ReportKpis;
  entidades_catalogo_nit: EntidadCatalogoNit[];
  resumen_por_entidad: ResumenEntidad[];
  resumen_por_estado: ResumenEstado[];
  resumen_por_servicio: ResumenServicio[];
  resumen_por_facturador: ResumenFacturador[];
  resumen_top_conceptos: ResumenConcepto[];
  resumen_por_centro_costo: ResumenCentroCosto[];
  resumen_top_motivos: ResumenMotivoGeneral[];
  diferencias_mensuales: DiferenciaMensualItem[];
  diferencias_mensuales_resumen: DiferenciasMensualesResumen;
  available_filters: AvailableFilters;
  registros_page: RegistrosPage;
}

export interface AnalyticsLote {
  id_lote: number;
  fecha_ingesta?: string;
  codigo_eps?: string;
  origen?: string;
  total_facturas?: number;
  valor_total_objetado?: number;
  valor_total_facturado?: number;
  tasa_homologacion_pct?: number;
  nombre_archivo_objeciones?: string;
}

export interface AnalyticsEpsStat {
  codigo_eps: string;
  lotes: number;
  facturas: number;
  valor_objetado: number;
  valor_facturado: number;
}

export interface AnalyticsMetrica {
  modulo?: string;
  fase_operacion?: string;
  total_ejecuciones?: number;
  duracion_promedio_seg?: number;
  items_procesados?: number;
  tasa_exito_pct?: number;
}

export interface AnalyticsOverviewResponse {
  connected: boolean;
  status_message: string;
  kpis: {
    total_lotes: number;
    total_facturas: number;
    valor_total_objetado: number;
    tasa_homologacion_promedio: number;
  };
  eps: Array<Record<string, unknown>>;
  lotes: AnalyticsLote[];
  por_eps: AnalyticsEpsStat[];
  metricas: AnalyticsMetrica[];
}
