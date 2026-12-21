export type ThemeMode = "light" | "dark";

export type NavSectionKey =
  | "informe"
  | "devoluciones"
  | "inventario"
  | "recaudo"
  | "trazabilidad"
  | "telemetria";

export interface LocalTableFilters {
  search: string;
  estado: string;
  tipo_servicio: string;
  motivo_general: string;
}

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
  valor_total_objetado: number;
  valor_glosas: number;
  valor_devoluciones: number;
  cantidad_glosas_netas?: number;
  cantidad_devoluciones: number;
  cantidad_vencidas?: number;
  cantidad_por_vencer?: number;
  valor_en_riesgo_vencimiento?: number;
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

export interface ApiError {
  code: string;
  message: string;
}

export interface CentroCostoSerieMensualItem {
  mes: string;
  valor: number;
}

export interface CentroCostoTopFacturaItem {
  numero_factura: string;
  valor: number;
}

export interface ResumenCentroCosto {
  codigo_centro_costo: string;
  nombre_centro_costo: string;
  cantidad_glosas: number;
  facturas_afectadas: number;
  total_valor_glosado: number;
  participacion_pct: number;
  serie_mensual?: CentroCostoSerieMensualItem[];
  top_facturas?: CentroCostoTopFacturaItem[];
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
  categoria_causal?: string;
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
  categoria_causal?: string;
  tipo_objecion?: string;
  estado_cxc?: string;
  fecha_vencimiento?: string;
  dias_habiles_transcurridos?: number;
  dias_habiles_restantes?: number;
  semaforo_termino?: "VENCIDA" | "PROXIMA_A_VENCER" | "AL_DIA" | string;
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

export interface InventarioPendienteItem {
  id_glosa: string;
  numero_factura: string;
  fecha_glosa: string;
  nit_entidad: string;
  entidad_eps: string;
  tipo_objecion: string;
  estado_cxc: string;
  items_pendientes: number;
  valor_pendiente: number;
  fecha_vencimiento?: string;
  dias_habiles_transcurridos?: number;
  dias_habiles_restantes?: number;
  semaforo_termino?: "VENCIDA" | "PROXIMA_A_VENCER" | "AL_DIA" | string;
}

export interface CarteraEstadoCxcItem {
  estado_codigo: number;
  estado_nombre: string;
  facturas: number;
  saldo_pendiente: number;
}

export interface AceptacionCentroCostoItem {
  codigo_centro_costo: string;
  nombre_centro_costo: string;
  tramites: number;
  items: number;
  valor_objetado: number;
  valor_aceptado: number;
  valor_nota_credito: number;
  valor_levantado: number;
}

export interface AceptacionEntidadItem {
  nit_entidad: string;
  entidad_eps: string;
  tramites: number;
  items: number;
  valor_objetado: number;
  valor_aceptado: number;
  valor_nota_credito: number;
  valor_levantado: number;
}

export interface ConciliacionItem {
  numero_conciliacion: string;
  fecha_conciliacion: string;
  numero_factura: string;
  nit_entidad: string;
  entidad_eps: string;
  valor_soportado: number;
  valor_aceptado: number;
  valor_conciliado: number;
  valor_pendiente: number;
}

export interface InventarioGestionResponse {
  connected: boolean;
  error?: string;
  fecha_desde: string;
  fecha_hasta: string;
  inventario_pendiente: {
    resumen: {
      total_recepciones_pendientes: number;
      total_facturas_pendientes: number;
      total_items_pendientes: number;
      valor_total_pendiente: number;
      vencidas_pendientes?: number;
      por_vencer_pendientes?: number;
      por_estado_cxc: CarteraEstadoCxcItem[];
    };
    pendientes: InventarioPendienteItem[];
  };
  aceptacion_y_tramite: {
    resumen: {
      total_tramites: number;
      valor_objetado_tramitado: number;
      valor_aceptado: number;
      valor_nota_credito: number;
      valor_levantado: number;
      tasa_aceptacion_pct: number;
      tasa_levantamiento_pct: number;
    };
    por_centro_costo: AceptacionCentroCostoItem[];
    por_entidad: AceptacionEntidadItem[];
  };
  conciliaciones: {
    resumen: {
      total_conciliaciones: number;
      valor_soportado: number;
      valor_aceptado: number;
      valor_conciliado: number;
      valor_pendiente: number;
      efectividad_conciliacion_pct: number;
    };
    detalle: ConciliacionItem[];
  };
}

export interface RecaudoEntidadItem {
  nit_entidad: string;
  entidad_eps: string;
  facturas: number;
  valor_facturado: number;
  valor_glosado: number;
  valor_devuelto?: number;
  saldo_actual: number;
  abonos_totales: number;
  recaudo_caja_periodo: number;
  traslados_pagos: number;
  notas_credito: number;
  recaudo_efectivo: number;
  tasa_recaudo_pct: number;
}

export interface RecaudoFacturaItem {
  numero_factura: string;
  nit_entidad: string;
  entidad_eps: string;
  valor_inicial: number;
  saldo_actual: number;
  abonos_totales: number;
  recaudo_caja_periodo: number;
  traslados_pagos: number;
  notas_credito: number;
}

export interface ReincidenciaItem {
  codigo_centro_costo: string;
  nombre_centro_costo: string;
  codigo_motivo: string;
  nombre_motivo: string;
  ocurrencias: number;
  facturas_afectadas: number;
  meses_con_incidencia: number;
  valor_glosado: number;
}

export interface CompromisoItem {
  id: number;
  causal: string;
  centro_costo: string;
  responsable: string;
  fecha_limite: string;
  estado: "PENDIENTE" | "EN_PROGRESO" | "CUMPLIDO" | "VENCIDO" | string;
  observacion: string;
  created_at: string;
  updated_at: string;
}

export interface RecaudoReincidenciaResponse {
  connected: boolean;
  error?: string;
  fecha_desde: string;
  fecha_hasta: string;
  recaudo: {
    resumen: {
      total_facturas: number;
      valor_facturado: number;
      valor_glosado: number;
      valor_devuelto?: number;
      saldo_actual: number;
      abonos_totales: number;
      recaudo_caja_periodo: number;
      traslados_pagos: number;
      notas_credito: number;
      recaudo_efectivo: number;
      tasa_recaudo_pct: number;
    };
    por_entidad: RecaudoEntidadItem[];
    facturas: RecaudoFacturaItem[];
  };
  reincidencia: ReincidenciaItem[];
  compromisos: CompromisoItem[];
}

export interface DevolucionMotivoItem {
  codigo_concepto: string;
  nombre_concepto: string;
  cantidad: number;
  facturas: number;
  valor_devuelto: number;
  participacion_pct: number;
}

export interface DevolucionEntidadItem {
  nit_entidad: string;
  entidad_eps: string;
  cantidad: number;
  facturas: number;
  valor_devuelto: number;
  participacion_pct: number;
}

export interface DevolucionDetalleItem {
  id_glosa: string;
  referencia_glosa_eps: string;
  numero_factura: string;
  fecha_factura: string;
  fecha_glosa: string;
  nit_entidad: string;
  entidad_eps: string;
  codigo_glosa: string;
  concepto_glosa: string;
  estado_cxc: string;
  valor_facturado: number;
  valor_devuelto: number;
  observacion_general: string;
  fecha_vencimiento?: string;
  dias_habiles_transcurridos?: number;
  dias_habiles_restantes?: number;
  semaforo_termino?: "VENCIDA" | "PROXIMA_A_VENCER" | "AL_DIA" | string;
}

export interface DevolucionesResponse {
  connected: boolean;
  error?: string;
  fecha_desde: string;
  fecha_hasta: string;
  resumen: {
    total_devoluciones: number;
    total_facturas: number;
    valor_total_devuelto: number;
    promedio_por_devolucion: number;
    vencidas?: number;
    por_vencer?: number;
  };
  por_motivo: DevolucionMotivoItem[];
  por_entidad: DevolucionEntidadItem[];
  detalle: DevolucionDetalleItem[];
}
