"""
Servicio de cálculo de periodicidades, adaptador de esquema para tabla externa
de glosas y motor de exportación a Excel (.xlsx) y PDF (.pdf).

Diseñado de forma desacoplada para conectar cualquier tabla de base de datos
externa una vez definidos el nombre de tabla y el mapeo de columnas.
"""
from __future__ import annotations

import calendar
import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.config.settings import TEMP_DIR, ensure_dir, get_output_dir, logger
from app.core.date_utils import parse_email_date

# ==================== CONSTANTES DE PERIODICIDAD ====================

PERIOD_ROLLING_DAYS: dict[str, int] = {
    "SEMANAL": 7,
    "QUINCENAL": 15,
    "MENSUAL": 30,
    "TRIMESTRAL": 90,
    "SEMESTRAL": 180,
}

PERIOD_LABELS: dict[str, str] = {
    "SEMANAL": "Semanal",
    "QUINCENAL": "Quincenal",
    "MENSUAL": "Mensual",
    "TRIMESTRAL": "Trimestral",
    "SEMESTRAL": "Semestral",
    "PERSONALIZADO": "Personalizado",
}

VALID_PERIODICITIES = tuple(PERIOD_LABELS.keys())

DEFAULT_COLUMN_MAPPING: dict[str, str] = {
    "id_glosa": "id_glosa",
    "referencia_glosa_eps": "referencia_glosa_eps",
    "fecha_glosa": "fecha_glosa",
    "fecha_factura": "fecha_factura",
    "fecha_servicio": "fecha_servicio",
    "fecha_registro_glosa": "fecha_registro_glosa",
    "dias_factura_glosa": "dias_factura_glosa",
    "numero_factura": "numero_factura",
    "nit_entidad": "nit_entidad",
    "entidad_eps": "entidad_eps",
    "plan_beneficios": "plan_beneficios",
    "codigo_glosa": "codigo_glosa",
    "concepto_glosa": "concepto_glosa",
    "valor_facturado": "valor_facturado",
    "valor_glosado": "valor_glosado",
    "estado_glosa": "estado_glosa",
    "usuario_auditor": "usuario_auditor",
    "codigo_servicio": "codigo_servicio",
    "tipo_servicio": "tipo_servicio",
    "servicio_glosado": "servicio_glosado",
    "codigo_cum": "codigo_cum",
    "codigo_ium": "codigo_ium",
    "codigo_centro_costo": "codigo_centro_costo",
    "centro_costo": "centro_costo",
    "observacion_general": "observacion_general",
}

VALID_SERVICE_TYPES = (
    "Medicamento",
    "Insumo",
    "Consulta",
    "Estancia",
    "Procedimiento",
    "Servicio",
)

MOTIVO_GENERAL_MAP: dict[str, str] = {
    "AU": "AUTORIZACIONES",
    "TA": "TARIFAS",
    "SO": "SOPORTES",
    "CO": "COBERTURA",
    "CL": "CALIDAD",
    "FA": "FACTURACIÓN",
    "DE": "DEVOLUCIONES",
}

CATEGORIA_CAUSAL_MAP: dict[str, str] = {
    "CL": "Asistencial",
    "TA": "Contractual",
    "CO": "Contractual",
    "FA": "Administrativa",
    "SO": "Administrativa",
    "AU": "Administrativa",
    "DE": "Administrativa",
    "OT": "Administrativa",
}


def classify_categoria_causal(codigo_motivo_general: str) -> str:
    """Clasifica el motivo general en Administrativa, Contractual o Asistencial."""
    cod = str(codigo_motivo_general or "").strip().upper()
    return CATEGORIA_CAUSAL_MAP.get(cod, "Administrativa")


def _parse_date_only(value: Any) -> date | None:
    """Convierte datetime, date o string comun (ISO, YYYYMMDD, DD/MM/YYYY) a date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    if not raw:
        return None
    iso_part = raw[:10]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(iso_part, fmt).date()
        except ValueError:
            continue
    if len(raw) >= 8 and raw[:8].isdigit():
        try:
            return datetime.strptime(raw[:8], "%Y%m%d").date()
        except ValueError:
            pass
    parsed = parse_email_date(raw)
    return parsed.date() if parsed is not None else None


def _easter_sunday(year: int) -> date:
    """Calcula el domingo de Pascua (algoritmo gregoriano) para festivos moviles."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l_val = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_val) // 451
    month = (h + l_val - 7 * m + 114) // 31
    day = ((h + l_val - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _emiliani_monday(d: date) -> date:
    """Traslada un festivo al lunes siguiente segun Ley 51 de 1983 (Colombia)."""
    if d.weekday() == 0:
        return d
    return d + timedelta(days=(7 - d.weekday()))


def _colombia_holidays(year: int) -> set[date]:
    """Retorna el conjunto de festivos oficiales de Colombia para un anio dado."""
    easter = _easter_sunday(year)
    holidays = {
        date(year, 1, 1),   # Ano Nuevo
        date(year, 5, 1),   # Dia del Trabajo
        date(year, 7, 20),  # Independencia
        date(year, 8, 7),   # Batalla de Boyaca
        date(year, 12, 8),  # Inmaculada Concepcion
        date(year, 12, 25), # Navidad
        easter - timedelta(days=3),  # Jueves Santo
        easter - timedelta(days=2),  # Viernes Santo
    }
    # Ley Emiliani (lunes siguiente)
    for fixed_d in (
        date(year, 1, 6),
        date(year, 3, 19),
        date(year, 6, 29),
        date(year, 8, 15),
        date(year, 10, 12),
        date(year, 11, 1),
        date(year, 11, 11),
    ):
        holidays.add(_emiliani_monday(fixed_d))
    # Festivos moviles ligados a Pascua trasladados a lunes
    for offset in (43, 64, 71):
        holidays.add(easter + timedelta(days=offset))
    return holidays


def is_colombian_business_day(d: date, holiday_cache: dict[int, set[date]] | None = None) -> bool:
    """True si la fecha es dia habil en Colombia (lunes-viernes no festivo)."""
    if d.weekday() >= 5:
        return False
    if holiday_cache is not None:
        hols = holiday_cache.setdefault(d.year, _colombia_holidays(d.year))
    else:
        hols = _colombia_holidays(d.year)
    return d not in hols


def calcular_vencimiento_glosa(
    fecha_glosa: Any,
    hoy: date | None = None,
    dias_habiles_plazo: int = 15,
    holiday_cache: dict[int, set[date]] | None = None,
) -> dict[str, Any]:
    """Calcula vencimiento a 15 dias habiles (Colombia) y semaforo de riesgo."""
    start_d = _parse_date_only(fecha_glosa)
    if start_d is None:
        return {
            "fecha_vencimiento": "",
            "dias_habiles_transcurridos": 0,
            "dias_habiles_restantes": dias_habiles_plazo,
            "semaforo_termino": "AL_DIA",
        }

    ref_today = hoy or date.today()
    cache = holiday_cache if holiday_cache is not None else {}

    # Fecha de vencimiento = start_d + dias_habiles_plazo dias habiles
    cursor = start_d
    added = 0
    while added < dias_habiles_plazo:
        cursor += timedelta(days=1)
        if is_colombian_business_day(cursor, cache):
            added += 1
    due_date = cursor

    # Dias habiles transcurridos desde start_d hasta ref_today
    if ref_today <= start_d:
        elapsed = 0
    else:
        elapsed = 0
        c = start_d
        while c < ref_today:
            c += timedelta(days=1)
            if is_colombian_business_day(c, cache):
                elapsed += 1

    restantes = dias_habiles_plazo - elapsed
    if restantes < 0:
        semaforo = "VENCIDA"
    elif restantes <= 3:
        semaforo = "PROXIMA_A_VENCER"
    else:
        semaforo = "AL_DIA"

    return {
        "fecha_vencimiento": due_date.isoformat(),
        "dias_habiles_transcurridos": elapsed,
        "dias_habiles_restantes": restantes,
        "semaforo_termino": semaforo,
    }


def classify_motivo_general(codigo: str) -> tuple[str, str]:
    """Clasifica un código de glosa (Res. 3047 o numérico DGH) en su motivo general."""
    cod = str(codigo or "").strip().upper()
    pref = cod[:2]
    if pref in MOTIVO_GENERAL_MAP:
        return pref, MOTIVO_GENERAL_MAP[pref]
    legacy_digit = {
        "1": ("FA", MOTIVO_GENERAL_MAP["FA"]),
        "2": ("TA", MOTIVO_GENERAL_MAP["TA"]),
        "3": ("SO", MOTIVO_GENERAL_MAP["SO"]),
        "4": ("AU", MOTIVO_GENERAL_MAP["AU"]),
        "5": ("CO", MOTIVO_GENERAL_MAP["CO"]),
        "6": ("CL", MOTIVO_GENERAL_MAP["CL"]),
    }
    if cod[:1] in legacy_digit:
        return legacy_digit[cod[:1]]
    return "OT", "OTROS"


def classify_tipo_servicio_fallback(servicio_nombre: str, tipo_raw: str = "") -> str:
    """Clasifica el tipo de servicio en una de las 6 categorías oficiales cuando no viene de SQL."""
    raw = str(tipo_raw or "").strip()
    if raw in VALID_SERVICE_TYPES:
        return raw
    txt = str(servicio_nombre or "").upper()
    if any(k in txt for k in ("MG", "ML", "AMP", "TAB", "CAP", "SOLUCION INY", "MEDIC", "OXIGENO")):
        return "Medicamento"
    if any(k in txt for k in ("CATETER", "JERINGA", "GUANTE", "INSUMO", "MATERIAL", "SUTURA", "PROTESIS")):
        return "Insumo"
    if any(k in txt for k in ("ESTANCIA", "HABITACION", "CAMA", "UCI", "OBSERVACION")):
        return "Estancia"
    if "CONSULTA" in txt or "INTERCONSULTA" in txt or "VISITA" in txt:
        return "Consulta"
    if any(k in txt for k in ("CIRUGIA", "APENDICECTOMIA", "ECOCARDIO", "BIOPSIA", "PROCEDIMIENTO", "RADIOGRAFIA", "LABORATORIO")):
        return "Procedimiento"
    return "Servicio"

MAX_PDF_DETAIL_ROWS = 500


# ==================== CALCULADORA DE PERIODOS ====================


class PeriodRangeCalculator:
    """Calcula rangos de fechas para cortes semanales, quincenales, mensuales, trimestrales y semestrales."""

    @staticmethod
    def get_period_label(periodicity: str) -> str:
        """Retorna la etiqueta legible para una periodicidad dada."""
        key = str(periodicity or "MENSUAL").strip().upper()
        return PERIOD_LABELS.get(key, "Personalizado")

    @staticmethod
    def calculate_range(
        periodicity: str,
        ref_date: date | None = None,
        mode: str = "rolling",
    ) -> tuple[date, date]:
        """
        Calcula el par (fecha_desde, fecha_hasta) según periodicidad y modo.

        Args:
            periodicity: SEMANAL, QUINCENAL, MENSUAL, TRIMESTRAL, SEMESTRAL o PERSONALIZADO.
            ref_date: Fecha de referencia (default: hoy).
            mode: "rolling" (últimos N días desde ref_date) o "calendar" (periodo calendario).
        """
        ref = ref_date or date.today()
        period_key = str(periodicity or "MENSUAL").strip().upper()
        mode_key = str(mode or "rolling").strip().lower()

        if mode_key == "calendar":
            return PeriodRangeCalculator._calculate_calendar_range(period_key, ref)

        days = PERIOD_ROLLING_DAYS.get(period_key, 30)
        return (ref - timedelta(days=days), ref)

    @staticmethod
    def _calculate_calendar_range(period_key: str, ref: date) -> tuple[date, date]:
        """Calcula rangos alineados a calendario natural."""
        if period_key == "SEMANAL":
            start = ref - timedelta(days=ref.weekday())
            end = start + timedelta(days=6)
            return (start, end)

        if period_key == "QUINCENAL":
            last_day = calendar.monthrange(ref.year, ref.month)[1]
            if ref.day <= 15:
                return (date(ref.year, ref.month, 1), date(ref.year, ref.month, 15))
            return (date(ref.year, ref.month, 16), date(ref.year, ref.month, last_day))

        if period_key == "MENSUAL":
            last_day = calendar.monthrange(ref.year, ref.month)[1]
            return (date(ref.year, ref.month, 1), date(ref.year, ref.month, last_day))

        if period_key == "TRIMESTRAL":
            q_start_month = ((ref.month - 1) // 3) * 3 + 1
            q_end_month = q_start_month + 2
            last_day = calendar.monthrange(ref.year, q_end_month)[1]
            return (date(ref.year, q_start_month, 1), date(ref.year, q_end_month, last_day))

        if period_key == "SEMESTRAL":
            if ref.month <= 6:
                return (date(ref.year, 1, 1), date(ref.year, 6, 30))
            return (date(ref.year, 7, 1), date(ref.year, 12, 31))

        # PERSONALIZADO u otro fallback
        return (ref - timedelta(days=30), ref)


# ==================== ESQUEMA CONFIGURABLE Y MODELOS ====================


@dataclass
class ExternalTableSchema:
    """Esquema parametrizable de la tabla externa de glosas y mapeo de columnas."""

    database_name: str = "BD_EXTERNA"
    table_name: str = "TABLA_GLOSAS"
    column_mapping: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_COLUMN_MAPPING))

    def __post_init__(self) -> None:
        merged = dict(DEFAULT_COLUMN_MAPPING)
        for logical_key, physical_col in (self.column_mapping or {}).items():
            if physical_col:
                merged[logical_key] = str(physical_col).strip()
        self.column_mapping = merged

    def configure(
        self,
        database_name: str,
        table_name: str,
        column_mapping: dict[str, str] | None = None,
    ) -> None:
        """Actualiza en caliente la base de datos, tabla y mapeo de columnas."""
        if database_name:
            self.database_name = str(database_name).strip()
        if table_name:
            self.table_name = str(table_name).strip()
        if column_mapping:
            merged = dict(self.column_mapping)
            for logical_key, physical_col in column_mapping.items():
                if logical_key in DEFAULT_COLUMN_MAPPING and physical_col:
                    merged[logical_key] = str(physical_col).strip()
            self.column_mapping = merged

    def resolve_value(self, raw_row: dict[str, Any], logical_key: str, default: Any = "") -> Any:
        """Extrae un valor del registro tolerando alias mapeados y diferencias de mayúsculas."""
        if not isinstance(raw_row, dict):
            return default

        target_col = self.column_mapping.get(logical_key, logical_key)
        candidates = [target_col, logical_key]

        # 1. Búsqueda exacta
        for key in candidates:
            if key in raw_row and raw_row[key] is not None:
                return raw_row[key]

        # 2. Búsqueda case-insensitive
        lower_map = {str(k).strip().lower(): v for k, v in raw_row.items()}
        for key in candidates:
            val = lower_map.get(str(key).strip().lower())
            if val is not None:
                return val

        return default


@dataclass
class ExternalGlosasReportData:
    """Contenedor completo de métricas, agrupaciones y detalle del informe de glosas."""

    periodicity: str
    period_label: str
    fecha_desde: str
    fecha_hasta: str
    generated_at: str
    database_name: str
    table_name: str
    total_glosas: int
    total_facturas: int
    valor_total_facturado: float
    valor_total_glosado: float
    porcentaje_glosado: float
    promedio_por_glosa: float
    resumen_por_entidad: list[dict[str, Any]] = field(default_factory=list)
    entidades_catalogo_nit: list[dict[str, Any]] = field(default_factory=list)
    resumen_por_estado: list[dict[str, Any]] = field(default_factory=list)
    resumen_por_servicio: list[dict[str, Any]] = field(default_factory=list)
    resumen_por_facturador: list[dict[str, Any]] = field(default_factory=list)
    resumen_top_conceptos: list[dict[str, Any]] = field(default_factory=list)
    resumen_por_centro_costo: list[dict[str, Any]] = field(default_factory=list)
    resumen_top_motivos: list[dict[str, Any]] = field(default_factory=list)
    registros: list[dict[str, Any]] = field(default_factory=list)
    entity_grouping_mode: str = "entidad"
    is_preview_data: bool = False
    source_note: str = ""


# ==================== UTILIDADES DE CONVERSIÓN ====================


def _to_float(value: Any) -> float:
    """Convierte valores numéricos, Decimal SQL o strings monetarios COP/US a float seguro.

    Un separador seguido de exactamente 3 dígitos (ej. "$250.000", "1.000.000")
    se interpreta como separador de miles; 1-2 dígitos finales como decimales.
    """
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float, Decimal)):
        try:
            fval = float(value)
            return 0.0 if fval != fval else fval  # NaN guard
        except Exception:
            return 0.0
    texto = str(value).strip()
    if not texto:
        return 0.0

    negativo = texto.startswith("(") and texto.endswith(")")
    limpio = re.sub(r"[^\d,.\-]", "", texto)
    if not limpio or limpio in {"-", ",", "."}:
        return 0.0

    negativo = negativo or limpio.startswith("-") or limpio.endswith("-")
    limpio = limpio.replace("-", "")
    if not limpio:
        return 0.0

    ultimo = max(limpio.rfind(","), limpio.rfind("."))
    if ultimo == -1:
        numero = limpio
    elif len(limpio) - ultimo - 1 in (1, 2):
        entero = re.sub(r"[,.]", "", limpio[:ultimo]) or "0"
        decimales = re.sub(r"[,.]", "", limpio[ultimo + 1:])
        numero = f"{entero}.{decimales}"
    else:
        numero = re.sub(r"[,.]", "", limpio)

    try:
        res = float(numero) if numero else 0.0
        return -res if negativo else res
    except ValueError:
        return 0.0


def _to_iso_date(value: Any) -> date | None:
    """Parsea fechas en ISO, YYYY-MM-DD HH:MM:SS, DD/MM/YYYY o RFC 2822."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    txt = str(value).strip()
    try:
        return date.fromisoformat(txt[:10])
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(txt[:10], fmt).date()
        except ValueError:
            continue
    parsed = parse_email_date(txt)
    return parsed.date() if parsed else None


# ==================== SERVICIO DE INFORME ====================


class ExternalGlosasReportService:
    """Orquesta la consulta, normalización y agregación de glosas desde una tabla externa."""

    def __init__(
        self,
        schema: ExternalTableSchema | None = None,
        custom_query_fn: Callable[[str, str, str | None], list[dict[str, Any]]] | None = None,
    ):
        self.schema = schema or ExternalTableSchema()
        self.custom_query_fn = custom_query_fn

    def set_query_provider(
        self,
        query_fn: Callable[[str, str, str | None], list[dict[str, Any]]] | None,
    ) -> None:
        """Registra una función proveedora de registros SQL/API (desde, hasta, entidad)."""
        self.custom_query_fn = query_fn

    def build_report_from_records(
        self,
        records: list[dict[str, Any]],
        periodicity: str,
        fecha_desde: str,
        fecha_hasta: str,
        entidad_filter: str | None = None,
        is_preview_data: bool = False,
        source_note: str = "",
        breakdowns: dict[str, list[dict[str, Any]]] | None = None,
        group_by_entity: str = "entidad",
    ) -> ExternalGlosasReportData:
        """Normaliza registros crudos aplicando mapeo de columnas, filtros y agregaciones."""
        d_desde = _to_iso_date(fecha_desde)
        d_hasta = _to_iso_date(fecha_hasta)
        grouping = "plan" if str(group_by_entity or "").strip().lower() == "plan" else "entidad"
        entidad_raw = str(entidad_filter or "").strip()
        entidad_clean = entidad_raw.upper()
        filter_entidad = entidad_clean not in ("", "TODAS", "ALL", "NONE")

        normalized: list[dict[str, Any]] = []
        for idx, row in enumerate(records or [], start=1):
            raw_fecha = self.schema.resolve_value(row, "fecha_glosa", "")
            fecha_obj = _to_iso_date(raw_fecha)
            if d_desde and fecha_obj and fecha_obj < d_desde:
                continue
            if d_hasta and fecha_obj and fecha_obj > d_hasta:
                continue

            nit_val = str(self.schema.resolve_value(row, "nit_entidad", "")).strip()
            entidad_val = str(self.schema.resolve_value(row, "entidad_eps", "SIN ENTIDAD")).strip().upper() or "SIN ENTIDAD"
            plan_val = str(self.schema.resolve_value(row, "plan_beneficios", "")).strip().upper() or entidad_val

            if filter_entidad:
                if entidad_clean.startswith("NIT:"):
                    target_nit = entidad_clean[4:].strip()
                    if nit_val.upper() != target_nit:
                        continue
                elif grouping == "plan":
                    if entidad_clean not in plan_val:
                        continue
                else:
                    if (
                        entidad_clean not in entidad_val
                        and entidad_clean not in nit_val.upper()
                        and entidad_clean not in plan_val
                    ):
                        continue

            val_facturado = _to_float(self.schema.resolve_value(row, "valor_facturado", 0.0))
            val_glosado = _to_float(self.schema.resolve_value(row, "valor_glosado", 0.0))
            estado_val = str(self.schema.resolve_value(row, "estado_glosa", "PENDIENTE")).strip().upper() or "PENDIENTE"
            srv_nombre = str(self.schema.resolve_value(row, "servicio_glosado", "")).strip()
            tipo_srv = classify_tipo_servicio_fallback(
                srv_nombre,
                str(self.schema.resolve_value(row, "tipo_servicio", "")).strip(),
            )
            cum_val = str(self.schema.resolve_value(row, "codigo_cum", "")).strip() if tipo_srv == "Medicamento" else ""
            ium_val = str(self.schema.resolve_value(row, "codigo_ium", "")).strip() if tipo_srv == "Medicamento" else ""
            raw_fecha_fac = self.schema.resolve_value(row, "fecha_factura", "")
            raw_fecha_srv = self.schema.resolve_value(row, "fecha_servicio", "")
            raw_fecha_reg = self.schema.resolve_value(row, "fecha_registro_glosa", "")
            fecha_fac_obj = _to_iso_date(raw_fecha_fac)
            fecha_srv_obj = _to_iso_date(raw_fecha_srv)
            fecha_reg_obj = _to_iso_date(raw_fecha_reg)
            raw_dias = self.schema.resolve_value(row, "dias_factura_glosa", None)
            if raw_dias is not None and raw_dias != "":
                try:
                    dias_fg: int | None = int(float(raw_dias))
                except (TypeError, ValueError):
                    dias_fg = (fecha_obj - fecha_fac_obj).days if (fecha_obj and fecha_fac_obj) else None
            else:
                dias_fg = (fecha_obj - fecha_fac_obj).days if (fecha_obj and fecha_fac_obj) else None
            codigo_glosa_val = str(self.schema.resolve_value(row, "codigo_glosa", "")).strip()
            motivo_gen_cod, _ = classify_motivo_general(codigo_glosa_val)

            normalized.append(
                {
                    "id_glosa": str(self.schema.resolve_value(row, "id_glosa", idx)),
                    "referencia_glosa_eps": str(self.schema.resolve_value(row, "referencia_glosa_eps", "")).strip(),
                    "fecha_glosa": fecha_obj.isoformat() if fecha_obj else str(raw_fecha or ""),
                    "fecha_factura": fecha_fac_obj.isoformat() if fecha_fac_obj else str(raw_fecha_fac or ""),
                    "fecha_servicio": fecha_srv_obj.isoformat() if fecha_srv_obj else str(raw_fecha_srv or ""),
                    "fecha_registro_glosa": fecha_reg_obj.isoformat() if fecha_reg_obj else str(raw_fecha_reg or ""),
                    "dias_factura_glosa": dias_fg,
                    "numero_factura": str(self.schema.resolve_value(row, "numero_factura", "")).strip(),
                    "nit_entidad": nit_val,
                    "entidad_eps": entidad_val,
                    "plan_beneficios": plan_val,
                    "codigo_glosa": codigo_glosa_val,
                    "motivo_general_codigo": motivo_gen_cod,
                    "concepto_glosa": str(self.schema.resolve_value(row, "concepto_glosa", "")).strip(),
                    "codigo_servicio": str(self.schema.resolve_value(row, "codigo_servicio", "")).strip(),
                    "tipo_servicio": tipo_srv,
                    "servicio_glosado": srv_nombre,
                    "codigo_cum": cum_val,
                    "codigo_ium": ium_val,
                    "codigo_centro_costo": str(self.schema.resolve_value(row, "codigo_centro_costo", "")).strip(),
                    "centro_costo": str(self.schema.resolve_value(row, "centro_costo", "")).strip(),
                    "observacion_general": str(self.schema.resolve_value(row, "observacion_general", "")).strip(),
                    "estado_glosa": estado_val,
                    "tipo_objecion": str(row.get("TipoObjecion") or row.get("tipo_objecion") or ("Devolucion" if motivo_gen_cod == "DE" else "Glosa")).strip(),
                    "estado_cxc": str(row.get("EstadoObjecionCXC") or row.get("estado_cxc") or ("Factura Devuelta" if motivo_gen_cod == "DE" else "Glosa Inicial")).strip(),
                    "usuario_auditor": str(self.schema.resolve_value(row, "usuario_auditor", "")).strip(),
                    "valor_facturado": round(val_facturado, 2),
                    "valor_glosado": round(val_glosado, 2),
                }
            )

        # Ordenar cronológicamente descendente
        normalized.sort(key=lambda r: (r["fecha_glosa"], r["id_glosa"]), reverse=True)

        total_glosas = len(normalized)
        facturas_unicas: set[str] = set()
        total_facturado_raw = 0.0
        for r in normalized:
            fac = r["numero_factura"]
            if fac:
                if fac not in facturas_unicas:
                    facturas_unicas.add(fac)
                    total_facturado_raw += r["valor_facturado"]
            else:
                total_facturado_raw += r["valor_facturado"]

        total_facturas = len(facturas_unicas)
        total_facturado = round(total_facturado_raw, 2)
        total_glosado = round(sum(r["valor_glosado"] for r in normalized), 2)
        pct_glosado = round((total_glosado / total_facturado * 100.0), 2) if total_facturado > 0 else 0.0
        promedio_glosa = round((total_glosado / total_glosas), 2) if total_glosas > 0 else 0.0

        # Agrupar por Entidad (NIT / Nombre) o por Plan de Beneficios, deduplicando factura única
        entidad_map: dict[str, dict[str, Any]] = {}
        estado_map: dict[str, dict[str, Any]] = {}
        for r in normalized:
            nit = r["nit_entidad"]
            ent_name = r["entidad_eps"] or "SIN ENTIDAD"
            plan_name = r["plan_beneficios"] or ent_name
            if grouping == "plan":
                group_key = f"PLAN:{plan_name}"
                display_name = plan_name
                filter_key = plan_name
            else:
                group_key = f"NIT:{nit}" if nit else f"NOM:{ent_name}"
                display_name = ent_name
                filter_key = f"NIT:{nit}" if nit else ent_name

            if group_key not in entidad_map:
                entidad_map[group_key] = {
                    "entidad": display_name,
                    "nit": nit,
                    "filter_key": filter_key,
                    "_planes": set(),
                    "cantidad_glosas": 0,
                    "_facturas": set(),
                    "valor_facturado": 0.0,
                    "valor_glosado": 0.0,
                }
            e_item = entidad_map[group_key]
            e_item["_planes"].add(plan_name)
            e_item["cantidad_glosas"] += 1
            fac = r["numero_factura"]
            if fac:
                if fac not in e_item["_facturas"]:
                    e_item["_facturas"].add(fac)
                    e_item["valor_facturado"] += r["valor_facturado"]
            else:
                e_item["valor_facturado"] += r["valor_facturado"]
            e_item["valor_glosado"] += r["valor_glosado"]

            est = r["estado_glosa"]
            if est not in estado_map:
                estado_map[est] = {
                    "estado": est,
                    "cantidad_glosas": 0,
                    "valor_glosado": 0.0,
                }
            estado_map[est]["cantidad_glosas"] += 1
            estado_map[est]["valor_glosado"] += r["valor_glosado"]

        resumen_por_entidad: list[dict[str, Any]] = []
        for e_item in entidad_map.values():
            cant = e_item["cantidad_glosas"]
            resumen_por_entidad.append(
                {
                    "entidad": e_item["entidad"],
                    "nit": e_item["nit"],
                    "filter_key": e_item["filter_key"],
                    "planes_beneficios": len(e_item["_planes"]),
                    "cantidad_glosas": cant,
                    "facturas_unicas": len(e_item["_facturas"]),
                    "valor_facturado": round(e_item["valor_facturado"], 2),
                    "valor_glosado": round(e_item["valor_glosado"], 2),
                    "participacion_pct": round((cant / total_glosas * 100.0), 1) if total_glosas > 0 else 0.0,
                }
            )
        resumen_por_entidad.sort(key=lambda x: x["cantidad_glosas"], reverse=True)

        # Catálogo siempre agrupado por NIT para el selector desplegable de entidades
        nit_catalog_map: dict[str, dict[str, Any]] = {}
        for r in normalized:
            nit = r["nit_entidad"]
            ent_name = r["entidad_eps"] or "SIN ENTIDAD"
            cat_key = f"NIT:{nit}" if nit else f"NOM:{ent_name}"
            if cat_key not in nit_catalog_map:
                nit_catalog_map[cat_key] = {
                    "nit": nit,
                    "entidad": ent_name,
                    "filter_key": f"NIT:{nit}" if nit else ent_name,
                    "cantidad_glosas": 0,
                }
            nit_catalog_map[cat_key]["cantidad_glosas"] += 1
        entidades_catalogo_nit = sorted(
            nit_catalog_map.values(),
            key=lambda x: x["cantidad_glosas"],
            reverse=True,
        )

        resumen_por_estado: list[dict[str, Any]] = []
        for st_item in estado_map.values():
            cant = st_item["cantidad_glosas"]
            resumen_por_estado.append(
                {
                    "estado": st_item["estado"],
                    "cantidad_glosas": cant,
                    "valor_glosado": round(st_item["valor_glosado"], 2),
                    "participacion_pct": round((cant / total_glosas * 100.0), 1) if total_glosas > 0 else 0.0,
                }
            )
        resumen_por_estado.sort(key=lambda x: x["cantidad_glosas"], reverse=True)

        (
            resumen_por_servicio,
            resumen_por_facturador,
            resumen_top_conceptos,
            resumen_por_centro_costo,
            resumen_top_motivos,
        ) = self._build_breakdowns(normalized, breakdowns)

        period_key = str(periodicity or "MENSUAL").strip().upper()
        return ExternalGlosasReportData(
            periodicity=period_key,
            period_label=PeriodRangeCalculator.get_period_label(period_key),
            fecha_desde=d_desde.isoformat() if d_desde else str(fecha_desde),
            fecha_hasta=d_hasta.isoformat() if d_hasta else str(fecha_hasta),
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            database_name=self.schema.database_name,
            table_name=self.schema.table_name,
            total_glosas=total_glosas,
            total_facturas=total_facturas,
            valor_total_facturado=total_facturado,
            valor_total_glosado=total_glosado,
            porcentaje_glosado=pct_glosado,
            promedio_por_glosa=promedio_glosa,
            resumen_por_entidad=resumen_por_entidad,
            entidades_catalogo_nit=entidades_catalogo_nit,
            resumen_por_estado=resumen_por_estado,
            resumen_por_servicio=resumen_por_servicio,
            resumen_por_facturador=resumen_por_facturador,
            resumen_top_conceptos=resumen_top_conceptos,
            resumen_por_centro_costo=resumen_por_centro_costo,
            resumen_top_motivos=resumen_top_motivos,
            registros=normalized,
            entity_grouping_mode=grouping,
            is_preview_data=is_preview_data,
            source_note=source_note,
        )

    @staticmethod
    def _add_value_pct(rows: list[dict[str, Any]], value_key: str = "total_valor_glosado") -> list[dict[str, Any]]:
        """Calcula participación porcentual sobre el total glosado del agrupado."""
        total_val = sum(float(r.get(value_key) or 0.0) for r in rows)
        for r in rows:
            val = float(r.get(value_key) or 0.0)
            r[value_key] = round(val, 2)
            r["participacion_pct"] = round((val / total_val * 100.0), 1) if total_val > 0 else 0.0
        rows.sort(key=lambda x: x.get(value_key, 0.0), reverse=True)
        return rows

    def _build_breakdowns(
        self,
        normalized: list[dict[str, Any]],
        breakdowns: dict[str, list[dict[str, Any]]] | None,
    ) -> tuple[
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]:
        """Normaliza los 5 desgloses (SQL o agregados en memoria en modo preview/test)."""
        has_srv = breakdowns is not None and "por_servicio" in breakdowns
        has_fac = breakdowns is not None and "por_facturador" in breakdowns
        has_con = breakdowns is not None and "top_conceptos" in breakdowns
        has_cc = breakdowns is not None and "por_centro_costo" in breakdowns
        has_mot = breakdowns is not None and "top_motivos" in breakdowns

        # Agregaciones en memoria para las partes que no vengan de SQL
        srv_map: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
        fac_map: dict[str, dict[str, Any]] = {}
        con_map: dict[str, dict[str, Any]] = {}
        cc_map: dict[str, dict[str, Any]] = {}
        mot_map: dict[str, dict[str, Any]] = {}

        if not (has_srv and has_fac and has_con and has_cc and has_mot):
            for r in normalized:
                fac_num = r.get("numero_factura") or ""
                val_g = float(r.get("valor_glosado") or 0.0)

                if not has_srv:
                    srv_name = r.get("servicio_glosado") or "SIN SERVICIO ASOCIADO"
                    cod_srv = r.get("codigo_servicio") or ""
                    tipo_srv = classify_tipo_servicio_fallback(srv_name, r.get("tipo_servicio") or "")
                    cum_srv = (r.get("codigo_cum") or "") if tipo_srv == "Medicamento" else ""
                    ium_srv = (r.get("codigo_ium") or "") if tipo_srv == "Medicamento" else ""
                    s_key = (cod_srv, srv_name, tipo_srv, cum_srv, ium_srv)
                    if s_key not in srv_map:
                        srv_map[s_key] = {
                            "codigo_servicio": cod_srv,
                            "servicio_glosado": srv_name,
                            "tipo_servicio": tipo_srv,
                            "codigo_cum": cum_srv,
                            "codigo_ium": ium_srv,
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    srv_map[s_key]["cantidad_glosas"] += 1
                    if fac_num:
                        srv_map[s_key]["_facs"].add(fac_num)
                    srv_map[s_key]["total_valor_glosado"] += val_g

                if not has_fac:
                    usr = r.get("usuario_auditor") or "SISTEMA"
                    if usr not in fac_map:
                        fac_map[usr] = {
                            "usuario_facturador": usr,
                            "nombre_facturador": usr,
                            "cantidad_items_glosados": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    fac_map[usr]["cantidad_items_glosados"] += 1
                    if fac_num:
                        fac_map[usr]["_facs"].add(fac_num)
                    fac_map[usr]["total_valor_glosado"] += val_g

                if not has_con:
                    cod = r.get("codigo_glosa") or "N/A"
                    if cod not in con_map:
                        mot_pref, _ = classify_motivo_general(cod)
                        con_map[cod] = {
                            "codigo_concepto": cod,
                            "nombre_concepto": r.get("concepto_glosa") or "",
                            "clase_objecion": classify_categoria_causal(mot_pref),
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    con_map[cod]["cantidad_glosas"] += 1
                    if fac_num:
                        con_map[cod]["_facs"].add(fac_num)
                    con_map[cod]["total_valor_glosado"] += val_g

                if not has_cc:
                    cc_nom = r.get("centro_costo") or "SIN CENTRO DE COSTO"
                    if cc_nom not in cc_map:
                        cc_map[cc_nom] = {
                            "codigo_centro_costo": "S/C",
                            "nombre_centro_costo": cc_nom,
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    cc_map[cc_nom]["cantidad_glosas"] += 1
                    if fac_num:
                        cc_map[cc_nom]["_facs"].add(fac_num)
                    cc_map[cc_nom]["total_valor_glosado"] += val_g

                if not has_mot:
                    cod_mot, lbl_mot = classify_motivo_general(r.get("codigo_glosa") or "")
                    if cod_mot not in mot_map:
                        mot_map[cod_mot] = {
                            "codigo_motivo": cod_mot,
                            "motivo_general": lbl_mot,
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    mot_map[cod_mot]["cantidad_glosas"] += 1
                    if fac_num:
                        mot_map[cod_mot]["_facs"].add(fac_num)
                    mot_map[cod_mot]["total_valor_glosado"] += val_g

        if has_srv and breakdowns is not None:
            por_servicio = []
            for r in breakdowns["por_servicio"]:
                srv_name = str(r.get("servicio_glosado") or "SIN SERVICIO ASOCIADO").strip()
                tipo_srv = classify_tipo_servicio_fallback(srv_name, str(r.get("tipo_servicio") or "").strip())
                por_servicio.append(
                    {
                        "codigo_servicio": str(r.get("codigo_servicio") or "").strip(),
                        "servicio_glosado": srv_name,
                        "tipo_servicio": tipo_srv,
                        "codigo_cum": str(r.get("codigo_cum") or "").strip() if tipo_srv == "Medicamento" else "",
                        "codigo_ium": str(r.get("codigo_ium") or "").strip() if tipo_srv == "Medicamento" else "",
                        "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                        "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                        "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                    }
                )
        else:
            por_servicio = [
                {
                    "codigo_servicio": v["codigo_servicio"],
                    "servicio_glosado": v["servicio_glosado"],
                    "tipo_servicio": v["tipo_servicio"],
                    "codigo_cum": v["codigo_cum"],
                    "codigo_ium": v["codigo_ium"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in srv_map.values()
            ]

        if has_fac and breakdowns is not None:
            por_facturador = [
                {
                    "usuario_facturador": str(r.get("usuario_facturador") or "SIN USUARIO").strip(),
                    "nombre_facturador": str(r.get("nombre_facturador") or "SIN NOMBRE").strip(),
                    "cantidad_items_glosados": int(r.get("cantidad_items_glosados") or 0),
                    "facturas_glosadas": int(r.get("facturas_glosadas") or 0),
                    "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                }
                for r in breakdowns["por_facturador"]
            ]
        else:
            por_facturador = [
                {
                    "usuario_facturador": v["usuario_facturador"],
                    "nombre_facturador": v["nombre_facturador"],
                    "cantidad_items_glosados": v["cantidad_items_glosados"],
                    "facturas_glosadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in fac_map.values()
            ]

        if has_con and breakdowns is not None:
            top_conceptos = []
            for r in breakdowns["top_conceptos"]:
                cod_c = str(r.get("codigo_concepto") or "").strip()
                raw_cl = str(r.get("clase_objecion") or "").strip()
                if not raw_cl or raw_cl.lower() == "ninguno":
                    mot_pref, _ = classify_motivo_general(cod_c)
                    raw_cl = classify_categoria_causal(mot_pref)
                top_conceptos.append(
                    {
                        "codigo_concepto": cod_c,
                        "nombre_concepto": str(r.get("nombre_concepto") or "").strip(),
                        "clase_objecion": raw_cl,
                        "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                        "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                        "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                    }
                )
        else:
            top_conceptos = [
                {
                    "codigo_concepto": v["codigo_concepto"],
                    "nombre_concepto": v["nombre_concepto"],
                    "clase_objecion": v["clase_objecion"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in con_map.values()
            ]

        if has_cc and breakdowns is not None:
            por_centro_costo = [
                {
                    "codigo_centro_costo": str(r.get("codigo_centro_costo") or "S/C").strip(),
                    "nombre_centro_costo": str(r.get("nombre_centro_costo") or "SIN CENTRO DE COSTO").strip(),
                    "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                    "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                    "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                }
                for r in breakdowns["por_centro_costo"]
            ]
        else:
            por_centro_costo = [
                {
                    "codigo_centro_costo": v["codigo_centro_costo"],
                    "nombre_centro_costo": v["nombre_centro_costo"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in cc_map.values()
            ]

        if has_mot and breakdowns is not None:
            top_motivos = []
            for r in breakdowns["top_motivos"]:
                cod_m = str(r.get("codigo_motivo") or "OT").strip().upper()
                lbl_m = str(r.get("motivo_general") or MOTIVO_GENERAL_MAP.get(cod_m, "OTROS")).strip()
                top_motivos.append(
                    {
                        "codigo_motivo": cod_m,
                        "motivo_general": lbl_m,
                        "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                        "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                        "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                    }
                )
        else:
            top_motivos = [
                {
                    "codigo_motivo": v["codigo_motivo"],
                    "motivo_general": v["motivo_general"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in mot_map.values()
            ]

        return (
            self._add_value_pct(por_servicio),
            self._add_value_pct(por_facturador),
            self._add_value_pct(top_conceptos),
            self._add_value_pct(por_centro_costo),
            self._add_value_pct(top_motivos),
        )

    def fetch_report(
        self,
        periodicity: str = "MENSUAL",
        fecha_desde: str | None = None,
        fecha_hasta: str | None = None,
        entidad_filter: str | None = None,
        mode: str = "rolling",
        group_by_entity: str = "entidad",
    ) -> ExternalGlosasReportData:
        """
        Obtiene los datos del periodo indicado desde el proveedor externo (si está conectado)
        o genera datos de previsualización consistentes si el origen SQL no está disponible.
        """
        period_key = str(periodicity or "MENSUAL").strip().upper()
        grouping = "plan" if str(group_by_entity or "").strip().lower() == "plan" else "entidad"
        calc_desde, calc_hasta = PeriodRangeCalculator.calculate_range(period_key, mode=mode)

        f_desde = (_to_iso_date(fecha_desde) or calc_desde).isoformat()
        f_hasta = (_to_iso_date(fecha_hasta) or calc_hasta).isoformat()

        if self.custom_query_fn is not None:
            supports_grouping = bool(getattr(self.custom_query_fn, "supports_entity_grouping", False))
            try:
                if supports_grouping:
                    raw_records = self.custom_query_fn(  # type: ignore[call-arg]
                        f_desde, f_hasta, entidad_filter, group_by_entity=grouping
                    )
                else:
                    raw_records = self.custom_query_fn(f_desde, f_hasta, entidad_filter)

                breakdowns = None
                fetch_bd = getattr(self.custom_query_fn, "fetch_breakdowns", None)
                if callable(fetch_bd):
                    try:
                        if supports_grouping:
                            breakdowns = fetch_bd(
                                f_desde, f_hasta, entidad_filter, group_by_entity=grouping
                            )
                        else:
                            breakdowns = fetch_bd(f_desde, f_hasta, entidad_filter)
                    except Exception as bd_ex:
                        logger.warning("No se pudieron cargar desgloses SQL adicionales: %s", bd_ex)

                note = (
                    "Conectado a SQL Server"
                    if raw_records
                    else "Conectado a SQL Server (0 registros encontrados para este rango de fechas)"
                )
                return self.build_report_from_records(
                    records=raw_records,
                    periodicity=period_key,
                    fecha_desde=f_desde,
                    fecha_hasta=f_hasta,
                    entidad_filter=entidad_filter,
                    is_preview_data=False,
                    source_note=note,
                    breakdowns=breakdowns,
                    group_by_entity=grouping,
                )
            except Exception as ex:
                logger.warning("Fallo consulta SQL externa, usando fallback de previsualizacion: %s", ex)
                preview_records = self._generate_preview_records(f_desde, f_hasta)
                return self.build_report_from_records(
                    records=preview_records,
                    periodicity=period_key,
                    fecha_desde=f_desde,
                    fecha_hasta=f_hasta,
                    entidad_filter=entidad_filter,
                    is_preview_data=True,
                    source_note=f"Modo previsualizacion (SQL no disponible: {ex})",
                    group_by_entity=grouping,
                )

        # Datos de previsualización mientras se configura proveedor externo
        preview_records = self._generate_preview_records(f_desde, f_hasta)
        return self.build_report_from_records(
            records=preview_records,
            periodicity=period_key,
            fecha_desde=f_desde,
            fecha_hasta=f_hasta,
            entidad_filter=entidad_filter,
            is_preview_data=True,
            source_note="Modo previsualizacion (sin proveedor SQL conectado).",
            group_by_entity=grouping,
        )

    def _generate_preview_records(self, fecha_desde: str, fecha_hasta: str) -> list[dict[str, Any]]:
        """Genera un lote representativo dentro del rango consultado para previsualización y testing."""
        d_start = _to_iso_date(fecha_desde) or (date.today() - timedelta(days=30))
        d_end = _to_iso_date(fecha_hasta) or date.today()
        span = max((d_end - d_start).days, 1)

        samples = [
            ("800251440", "EPS SANITAS S.A.S", "SANITAS CONTRIBUTIVO", "GL-1001", "FC000048102", "TA0601", "Tarifa pactada superior a contrato", "OBJETADA", "890201", "Consulta", "CONSULTA DE PRIMERA VEZ POR MEDICINA ESPECIALIZADA", "", "", "CONSULTA EXTERNA", 2450000.0, 420000.0),
            ("800251440", "EPS SANITAS S.A.S", "SANITAS SUBSIDIADO", "GL-1002", "FC000048109", "SO4801", "Soporte de historia clinica incompleto", "EN REVISION", "020007947-01", "Medicamento", "OCTREOTIDA 0.1MG/1ML SOLUCION INYECTABLE", "20007947-2", "1O104800", "HOSPITALIZACION PISO DOS", 1890000.0, 315000.0),
            ("806008394", "MUTUAL SER EPS-S", "MUTUAL SER SUBSIDIADO", "GL-1003", "FC000048115", "FA0203", "Diferencia en cantidades facturadas", "PENDIENTE", "01-000605", "Insumo", "ADAPTADOR HEPARINIZADO", "", "", "UCI ADULTOS", 3200000.0, 680000.0),
            ("900226715", "COOSALUD EPS S.A", "COOSALUD CONTRIBUTIVO", "GL-1004", "FC000048122", "AU0101", "Autorizacion vencida al egreso", "CONTESTADA", "044304", "Procedimiento", "APENDICECTOMIA VIA ABIERTA", "", "", "CIRUGIA", 1420000.0, 290000.0),
            ("860002400", "LA PREVISORA S.A.", "PREVISORA SOAT", "GL-1005", "FC000048130", "CL0101", "Pertinencia clinica de estancia", "PENDIENTE", "106M01", "Estancia", "ESTANCIA EN UNIDAD DE CUIDADOS INTENSIVOS", "", "", "UCI ADULTOS", 980000.0, 175000.0),
            ("800251440", "EPS SANITAS S.A.S", "SANITAS CONTRIBUTIVO", "GL-1006", "FC000048144", "CO0101", "Servicio no incluido en cobertura", "ACEPTADA", "21602ST", "Servicio", "DERECHOS DE SALA DE PROCEDIMIENTOS", "", "", "URGENCIA GENERAL", 4150000.0, 510000.0),
            ("806008394", "MUTUAL SER EPS-S", "MUTUAL SER CONTRIBUTIVO", "GL-1007", "FC000048151", "FA0105", "Factura radicada fuera de termino", "OBJETADA", "000029522-03", "Medicamento", "ACEITE DE PESCADO (OMEGAVEN) 100 ML", "11701-1", "1A102048", "UCI NEONATAL", 2100000.0, 445000.0),
            ("900226715", "COOSALUD EPS S.A", "COOSALUD SUBSIDIADO", "GL-1008", "FC000048166", "SO0102", "Devolucion por inconsistencia en RIPS", "PENDIENTE", "890402", "Consulta", "INTERCONSULTA POR ESPECIALISTA", "", "", "URGENCIA GENERAL", 1650000.0, 380000.0),
        ]

        col = self.schema.column_mapping
        records: list[dict[str, Any]] = []
        total = len(samples)
        for idx, (nit, eps, plan, id_g, fact, cod, conc, est, cod_srv, tipo_srv, srv_nom, cum, ium, cc, v_fac, v_glo) in enumerate(samples):
            offset_days = int(round((idx / max(total - 1, 1)) * span))
            rec_date = min(d_start + timedelta(days=offset_days), d_end)
            fac_date = rec_date - timedelta(days=12 + idx)
            srv_date = fac_date - timedelta(days=3)
            reg_date = min(rec_date + timedelta(days=1), d_end)
            records.append(
                {
                    col.get("id_glosa", "id_glosa"): id_g,
                    col.get("referencia_glosa_eps", "referencia_glosa_eps"): f"REF-{1000 + idx}",
                    col.get("fecha_glosa", "fecha_glosa"): rec_date.isoformat(),
                    col.get("fecha_factura", "fecha_factura"): fac_date.isoformat(),
                    col.get("fecha_servicio", "fecha_servicio"): srv_date.isoformat(),
                    col.get("fecha_registro_glosa", "fecha_registro_glosa"): reg_date.isoformat(),
                    col.get("dias_factura_glosa", "dias_factura_glosa"): (rec_date - fac_date).days,
                    col.get("numero_factura", "numero_factura"): fact,
                    col.get("nit_entidad", "nit_entidad"): nit,
                    col.get("entidad_eps", "entidad_eps"): eps,
                    col.get("plan_beneficios", "plan_beneficios"): plan,
                    col.get("codigo_glosa", "codigo_glosa"): cod,
                    col.get("concepto_glosa", "concepto_glosa"): conc,
                    col.get("estado_glosa", "estado_glosa"): est,
                    col.get("usuario_auditor", "usuario_auditor"): "AUDITORIA_SISTEMA",
                    col.get("codigo_servicio", "codigo_servicio"): cod_srv,
                    col.get("tipo_servicio", "tipo_servicio"): tipo_srv,
                    col.get("servicio_glosado", "servicio_glosado"): srv_nom,
                    col.get("codigo_cum", "codigo_cum"): cum,
                    col.get("codigo_ium", "codigo_ium"): ium,
                    col.get("codigo_centro_costo", "codigo_centro_costo"): f"0{idx + 1}00",
                    col.get("centro_costo", "centro_costo"): cc,
                    col.get("valor_facturado", "valor_facturado"): v_fac,
                    col.get("valor_glosado", "valor_glosado"): v_glo,
                }
            )
        return records


# ==================== MOTOR DE EXPORTACIÓN (EXCEL Y PDF) ====================


def _format_money_cop(val: float | int | None) -> str:
    """Formatea valores monetarios en pesos colombianos sin decimales innecesarios."""
    try:
        return f"${float(val or 0.0):,.0f}".replace(",", ".")
    except Exception:
        return "$0"


def _pdf_escape(text: str) -> bytes:
    """Escapa paréntesis/barras y codifica a WinAnsi (cp1252) para PDF Type1 estándar."""
    safe = str(text or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return safe.encode("cp1252", errors="replace")


class _NativePdfBuilder:
    """Generador ligero de documentos PDF 1.4 multipágina con tablas e identidad visual."""

    PAGE_W = 792.0  # Carta Horizontal (Landscape) para máxima legibilidad en tablas
    PAGE_H = 612.0
    MARGIN_X = 36.0
    MARGIN_BOTTOM = 36.0

    def __init__(self):
        self._pages: list[list[bytes]] = []
        self._current: list[bytes] = []
        self.y = self.PAGE_H - 36.0
        self.new_page()

    def new_page(self) -> None:
        self._current = []
        self._pages.append(self._current)
        self.y = self.PAGE_H - 36.0

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
        line_width: float = 0.6,
    ) -> None:
        cmds: list[bytes] = []
        if fill_rgb is not None:
            cmds.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg".encode("ascii"))
        if stroke_rgb is not None:
            cmds.append(f"{line_width:.2f} w {stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG".encode("ascii"))
        cmds.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re".encode("ascii"))
        if fill_rgb is not None and stroke_rgb is not None:
            cmds.append(b"B")
        elif fill_rgb is not None:
            cmds.append(b"f")
        else:
            cmds.append(b"S")
        self._current.append(b" ".join(cmds))

    def text(
        self,
        x: float,
        y: float,
        txt: str,
        size: float = 9.0,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.12, 0.16, 0.23),
        align: str = "left",
        max_chars: int | None = None,
    ) -> None:
        s = str(txt or "")
        if max_chars and len(s) > max_chars:
            s = s[: max(max_chars - 3, 1)] + "..."

        font_key = "F2" if bold else "F1"
        draw_x = x
        if align == "right":
            approx_w = len(s) * size * (0.52 if bold else 0.48)
            draw_x = x - approx_w
        elif align == "center":
            approx_w = len(s) * size * (0.52 if bold else 0.48)
            draw_x = x - approx_w / 2.0

        escaped = _pdf_escape(s)
        cmd = (
            b"BT "
            + f"/{font_key} {size:.1f} Tf {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg "
            f"1 0 0 1 {draw_x:.2f} {y:.2f} Tm (".encode("ascii")
            + escaped
            + b") Tj ET"
        )
        self._current.append(cmd)

    def build_bytes(self, title_meta: str = "Informe de Glosas - Glosaap") -> bytes:
        total_pages = len(self._pages)
        for idx, page_cmds in enumerate(self._pages, start=1):
            footer_left = f"Glosaap - Clinica La Concepcion | Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            footer_right = f"Pagina {idx} de {total_pages}"
            page_cmds.append(b"0.78 0.82 0.88 RG 0.5 w 36.00 28.00 m 756.00 28.00 l S")
            escaped_l = _pdf_escape(footer_left)
            escaped_r = _pdf_escape(footer_right)
            page_cmds.append(
                b"BT /F1 7.5 Tf 0.40 0.45 0.52 rg 1 0 0 1 36.00 17.00 Tm (" + escaped_l + b") Tj ET"
            )
            approx_r = len(footer_right) * 7.5 * 0.48
            page_cmds.append(
                b"BT /F1 7.5 Tf 0.40 0.45 0.52 rg 1 0 0 1 "
                + f"{756.0 - approx_r:.2f} 17.00 Tm (".encode("ascii")
                + escaped_r
                + b") Tj ET"
            )

        objects: list[bytes] = []
        # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold
        page_obj_nums: list[int] = []
        next_obj_num = 5
        page_pairs: list[tuple[int, int, bytes]] = []
        for page_cmds in self._pages:
            stream_data = b"\n".join(page_cmds)
            page_id = next_obj_num
            content_id = next_obj_num + 1
            next_obj_num += 2
            page_obj_nums.append(page_id)
            page_pairs.append((page_id, content_id, stream_data))

        kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_nums)
        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(f"<< /Type /Pages /Kids [ {kids_ref} ] /Count {len(page_obj_nums)} >>".encode("ascii"))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

        for _page_id, content_id, stream_data in page_pairs:
            page_dict = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.PAGE_W:.0f} {self.PAGE_H:.0f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>"
            ).encode("ascii")
            content_obj = (
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
                + stream_data
                + b"\nendstream"
            )
            objects.append(page_dict)
            objects.append(content_obj)

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for idx, obj_body in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj_body)
            out.extend(b"\nendobj\n")

        xref_offset = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_offset}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(out)


class GlosasReportExporter:
    """Exporta ExternalGlosasReportData hacia archivos Excel (.xlsx) y PDF (.pdf)."""

    def __init__(self, output_dir: str | None = None):
        if output_dir:
            self.output_dir = str(output_dir)
        else:
            default_dir = get_output_dir("reportes_glosas")
            if not ensure_dir(default_dir):
                default_dir = str(TEMP_DIR / "reportes_glosas")
                ensure_dir(default_dir)
            self.output_dir = default_dir
        ensure_dir(self.output_dir)

    def _build_default_filename(self, report: ExternalGlosasReportData, ext: str) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        period = str(report.periodicity or "INFORME").upper()
        name = f"Informe_Glosas_{period}_{report.fecha_desde}_a_{report.fecha_hasta}_{ts}.{ext}"
        return os.path.join(self.output_dir, name)

    # -------------------- EXPORTACIÓN EXCEL --------------------

    def export_to_excel(
        self,
        report: ExternalGlosasReportData,
        output_path: str | None = None,
    ) -> str:
        """Genera libro Excel con hojas 'Resumen del Informe' y 'Detalle de Glosas'."""
        target_path = output_path or self._build_default_filename(report, "xlsx")
        ensure_dir(os.path.dirname(os.path.abspath(target_path)))

        wb = openpyxl.Workbook()
        ws_res = wb.active
        if ws_res is None:
            ws_res = wb.create_sheet("Resumen del Informe")
        else:
            ws_res.title = "Resumen del Informe"

        navy_fill = PatternFill("solid", fgColor="1E3A8A")
        sub_fill = PatternFill("solid", fgColor="DBEAFE")
        zebra_fill = PatternFill("solid", fgColor="F8FAFC")
        total_fill = PatternFill("solid", fgColor="E2E8F0")

        title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        section_font = Font(name="Calibri", size=11, bold=True, color="1E3A8A")
        bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
        body_font = Font(name="Calibri", size=10, color="1E293B")

        thin_side = Side(style="thin", color="CBD5E1")
        border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        # Encabezado institucional
        ws_res.merge_cells("A1:H1")
        ws_res["A1"] = "CLINICA LA CONCEPCION - INFORME DE GLOSAS (BD EXTERNA)"
        ws_res["A1"].font = title_font
        ws_res["A1"].fill = navy_fill
        ws_res["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws_res.row_dimensions[1].height = 28

        grouping_label = (
            "Plan de Beneficios"
            if report.entity_grouping_mode == "plan"
            else "Entidad (NIT / Nombre)"
        )
        meta_rows = [
            ("Periodicidad del Corte:", report.period_label, "Fecha de Generacion:", report.generated_at),
            ("Rango Evaluado:", f"{report.fecha_desde} al {report.fecha_hasta}", "Origen de Datos:", f"{report.database_name}.{report.table_name}"),
            ("Modo de Datos:", "Previsualizacion (pendiente tabla final)" if report.is_preview_data else "Base de Datos Externa", "Agrupacion:", grouping_label),
        ]
        for r_idx, (l1, v1, l2, v2) in enumerate(meta_rows, start=2):
            ws_res.cell(r_idx, 1, l1).font = bold_font
            ws_res.cell(r_idx, 2, v1).font = body_font
            ws_res.cell(r_idx, 4, l2).font = bold_font
            ws_res.cell(r_idx, 5, v2).font = body_font

        # Bloque KPI
        ws_res["A6"] = "INDICADORES PRINCIPALES DEL PERIODO"
        ws_res["A6"].font = section_font
        kpi_headers = ["Cantidad Total de Glosas", "Facturas Unicas", "Valor Total Facturado", "Valor Total Glosado", "% Glosado", "Promedio por Glosa"]
        kpi_values = [
            report.total_glosas,
            report.total_facturas,
            report.valor_total_facturado,
            report.valor_total_glosado,
            report.porcentaje_glosado / 100.0,
            report.promedio_por_glosa,
        ]
        for c_idx, (h, val) in enumerate(zip(kpi_headers, kpi_values, strict=True), start=1):
            c_h = ws_res.cell(7, c_idx, h)
            c_h.font = bold_font
            c_h.fill = sub_fill
            c_h.alignment = Alignment(horizontal="center")
            c_h.border = border

            c_v = ws_res.cell(8, c_idx, val)
            c_v.font = bold_font
            c_v.alignment = Alignment(horizontal="center")
            c_v.border = border
            if c_idx in (3, 4, 6):
                c_v.number_format = "$#,##0"
            elif c_idx == 5:
                c_v.number_format = "0.0%"

        # Tabla 1: Resumen por Entidad (NIT / Nombre) o Plan de Beneficios
        row_cursor = 10
        ent_section_title = (
            "DISTRIBUCION POR PLAN DE BENEFICIOS"
            if report.entity_grouping_mode == "plan"
            else "DISTRIBUCION POR ENTIDAD (NIT / NOMBRE)"
        )
        ws_res.cell(row_cursor, 1, ent_section_title).font = section_font
        row_cursor += 1
        ent_col_title = "Plan de Beneficios" if report.entity_grouping_mode == "plan" else "Entidad / EPS"
        ent_cols = ["NIT", ent_col_title, "Planes", "Cantidad Glosas", "Facturas Unicas", "Valor Facturado", "Valor Glosado", "Participacion %"]
        for c_idx, col_name in enumerate(ent_cols, start=1):
            cell = ws_res.cell(row_cursor, c_idx, col_name)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center")
            cell.border = border
        row_cursor += 1

        for idx_item, item in enumerate(report.resumen_por_entidad):
            fill = zebra_fill if idx_item % 2 else PatternFill(fill_type=None)
            vals = [
                item.get("nit") or "",
                item["entidad"],
                item.get("planes_beneficios", 1),
                item["cantidad_glosas"],
                item["facturas_unicas"],
                item["valor_facturado"],
                item["valor_glosado"],
                item["participacion_pct"] / 100.0,
            ]
            for c_idx, val in enumerate(vals, start=1):
                c = ws_res.cell(row_cursor, c_idx, val)
                c.font = body_font
                c.fill = fill
                c.border = border
                if c_idx in (6, 7):
                    c.number_format = "$#,##0"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx == 8:
                    c.number_format = "0.0%"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx in (1, 3, 4, 5):
                    c.alignment = Alignment(horizontal="center")
            row_cursor += 1

        # Fila Total Entidades
        tot_vals = [
            "",
            "TOTAL GENERAL",
            sum(int(e.get("planes_beneficios", 1)) for e in report.resumen_por_entidad),
            report.total_glosas,
            report.total_facturas,
            report.valor_total_facturado,
            report.valor_total_glosado,
            1.0 if report.total_glosas > 0 else 0.0,
        ]
        for c_idx, val in enumerate(tot_vals, start=1):
            c = ws_res.cell(row_cursor, c_idx, val)
            c.font = bold_font
            c.fill = total_fill
            c.border = border
            if c_idx in (6, 7):
                c.number_format = "$#,##0"
                c.alignment = Alignment(horizontal="right")
            elif c_idx == 8:
                c.number_format = "0.0%"
                c.alignment = Alignment(horizontal="right")
            elif c_idx in (3, 4, 5):
                c.alignment = Alignment(horizontal="center")

        # Tabla 2: Resumen por Estado
        row_cursor += 2
        ws_res.cell(row_cursor, 1, "RESUMEN POR ESTADO DE GLOSA").font = section_font
        row_cursor += 1
        est_cols = ["Estado", "Cantidad Glosas", "Valor Glosado", "Participacion %"]
        for c_idx, col_name in enumerate(est_cols, start=1):
            cell = ws_res.cell(row_cursor, c_idx, col_name)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center")
            cell.border = border
        row_cursor += 1

        for idx_st, st in enumerate(report.resumen_por_estado):
            fill = zebra_fill if idx_st % 2 else PatternFill(fill_type=None)
            vals = [st["estado"], st["cantidad_glosas"], st["valor_glosado"], st["participacion_pct"] / 100.0]
            for c_idx, val in enumerate(vals, start=1):
                c = ws_res.cell(row_cursor, c_idx, val)
                c.font = body_font
                c.fill = fill
                c.border = border
                if c_idx == 3:
                    c.number_format = "$#,##0"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx == 4:
                    c.number_format = "0.0%"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx == 2:
                    c.alignment = Alignment(horizontal="center")
            row_cursor += 1

        res_widths = [18, 34, 12, 18, 18, 20, 20, 16]
        for c_idx, w in enumerate(res_widths, start=1):
            ws_res.column_dimensions[get_column_letter(c_idx)].width = w

        # Helper compartido para escribir hojas de agrupación
        def write_breakdown_sheet(
            sheet_name: str,
            headers: list[str],
            rows_data: list[list[Any]],
            widths: list[int],
            money_col: int,
            pct_col: int,
            center_cols: tuple[int, ...],
            total_row: list[Any] | None = None,
        ) -> None:
            ws = wb.create_sheet(sheet_name)
            for c_idx, h in enumerate(headers, start=1):
                cell = ws.cell(1, c_idx, h)
                cell.font = header_font
                cell.fill = navy_fill
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = border
            ws.row_dimensions[1].height = 24

            for r_idx, row_vals in enumerate(rows_data, start=2):
                fill = zebra_fill if r_idx % 2 else PatternFill(fill_type=None)
                for c_idx, val in enumerate(row_vals, start=1):
                    c = ws.cell(r_idx, c_idx, val)
                    c.font = body_font
                    c.fill = fill
                    c.border = border
                    if c_idx == money_col:
                        c.number_format = "$#,##0"
                        c.alignment = Alignment(horizontal="right")
                    elif c_idx == pct_col:
                        c.number_format = "0.0%"
                        c.alignment = Alignment(horizontal="right")
                    elif c_idx in center_cols:
                        c.alignment = Alignment(horizontal="center")

            if total_row:
                tot_r = len(rows_data) + 2
                for c_idx, val in enumerate(total_row, start=1):
                    c = ws.cell(tot_r, c_idx, val)
                    c.font = bold_font
                    c.fill = total_fill
                    c.border = border
                    if c_idx == money_col:
                        c.number_format = "$#,##0"
                        c.alignment = Alignment(horizontal="right")
                    elif c_idx == pct_col:
                        c.number_format = "0.0%"
                        c.alignment = Alignment(horizontal="right")
                    elif c_idx in center_cols:
                        c.alignment = Alignment(horizontal="center")

            for c_idx, w in enumerate(widths, start=1):
                ws.column_dimensions[get_column_letter(c_idx)].width = w
            ws.freeze_panes = "A2"
            if rows_data:
                last_col = get_column_letter(len(headers))
                ws.auto_filter.ref = f"A1:{last_col}{len(rows_data) + 1}"

        # Hoja 2: Glosas por Servicio (con código, categoría y CUM/IUM)
        srv_rows = [
            [
                s.get("codigo_servicio", ""),
                s.get("tipo_servicio", "Servicio"),
                s["servicio_glosado"],
                s.get("codigo_cum", ""),
                s.get("codigo_ium", ""),
                s["cantidad_glosas"],
                s["facturas_afectadas"],
                s["total_valor_glosado"],
                s["participacion_pct"] / 100.0,
            ]
            for s in report.resumen_por_servicio
        ]
        srv_tot_cant = sum(s["cantidad_glosas"] for s in report.resumen_por_servicio)
        srv_tot_val = round(sum(s["total_valor_glosado"] for s in report.resumen_por_servicio), 2)
        write_breakdown_sheet(
            sheet_name="Glosas por Servicio",
            headers=[
                "Codigo Servicio",
                "Tipo",
                "Servicio Glosado",
                "Codigo CUM",
                "Codigo IUM",
                "Cantidad Glosas",
                "Facturas Afectadas",
                "Total Valor Glosado",
                "Participacion %",
            ],
            rows_data=srv_rows,
            widths=[18, 16, 46, 18, 20, 16, 18, 22, 16],
            money_col=8,
            pct_col=9,
            center_cols=(1, 2, 4, 5, 6, 7),
            total_row=["TOTAL", "", "", "", "", srv_tot_cant, "", srv_tot_val, 1.0 if srv_tot_val > 0 else 0.0],
        )

        # Hoja 3: Por Centro de Costos
        cc_rows = [
            [
                c.get("codigo_centro_costo", "S/C"),
                c.get("nombre_centro_costo", "SIN CENTRO DE COSTO"),
                c["cantidad_glosas"],
                c["facturas_afectadas"],
                c["total_valor_glosado"],
                c["participacion_pct"] / 100.0,
            ]
            for c in report.resumen_por_centro_costo
        ]
        cc_tot_cant = sum(c["cantidad_glosas"] for c in report.resumen_por_centro_costo)
        cc_tot_val = round(sum(c["total_valor_glosado"] for c in report.resumen_por_centro_costo), 2)
        write_breakdown_sheet(
            sheet_name="Por Centro de Costos",
            headers=["Codigo CC", "Centro de Costos", "Cantidad Glosas", "Facturas Afectadas", "Total Valor Glosado", "Participacion %"],
            rows_data=cc_rows,
            widths=[14, 42, 18, 18, 22, 16],
            money_col=5,
            pct_col=6,
            center_cols=(1, 3, 4),
            total_row=["TOTAL", "", cc_tot_cant, "", cc_tot_val, 1.0 if cc_tot_val > 0 else 0.0],
        )

        # Hoja 4: Top Motivos Generales
        mot_rows = [
            [
                m.get("codigo_motivo", "OT"),
                m.get("motivo_general", "OTROS"),
                m["cantidad_glosas"],
                m["facturas_afectadas"],
                m["total_valor_glosado"],
                m["participacion_pct"] / 100.0,
            ]
            for m in report.resumen_top_motivos
        ]
        mot_tot_cant = sum(m["cantidad_glosas"] for m in report.resumen_top_motivos)
        mot_tot_val = round(sum(m["total_valor_glosado"] for m in report.resumen_top_motivos), 2)
        write_breakdown_sheet(
            sheet_name="Top Motivos",
            headers=["Codigo", "Motivo General", "Cantidad Glosas", "Facturas Afectadas", "Total Valor Glosado", "Participacion %"],
            rows_data=mot_rows,
            widths=[14, 30, 18, 18, 22, 16],
            money_col=5,
            pct_col=6,
            center_cols=(1, 3, 4),
            total_row=["TOTAL", "", mot_tot_cant, "", mot_tot_val, 1.0 if mot_tot_val > 0 else 0.0],
        )

        # Hoja 5: Glosas por Facturador
        fac_rows = [
            [
                f["usuario_facturador"],
                f["nombre_facturador"],
                f["cantidad_items_glosados"],
                f["facturas_glosadas"],
                f["total_valor_glosado"],
                f["participacion_pct"] / 100.0,
            ]
            for f in report.resumen_por_facturador
        ]
        fac_tot_items = sum(f["cantidad_items_glosados"] for f in report.resumen_por_facturador)
        fac_tot_val = round(sum(f["total_valor_glosado"] for f in report.resumen_por_facturador), 2)
        write_breakdown_sheet(
            sheet_name="Glosas por Facturador",
            headers=["Usuario Facturador", "Nombre Facturador", "Items Glosados", "Facturas Glosadas", "Total Valor Glosado", "Participacion %"],
            rows_data=fac_rows,
            widths=[20, 36, 18, 18, 22, 16],
            money_col=5,
            pct_col=6,
            center_cols=(1, 3, 4),
            total_row=["TOTAL", "", fac_tot_items, "", fac_tot_val, 1.0 if fac_tot_val > 0 else 0.0],
        )

        # Hoja 6: Top Conceptos de Objecion
        con_rows = [
            [
                c["codigo_concepto"],
                c["nombre_concepto"],
                c["clase_objecion"],
                c["cantidad_glosas"],
                c["facturas_afectadas"],
                c["total_valor_glosado"],
                c["participacion_pct"] / 100.0,
            ]
            for c in report.resumen_top_conceptos
        ]
        con_tot_cant = sum(c["cantidad_glosas"] for c in report.resumen_top_conceptos)
        con_tot_val = round(sum(c["total_valor_glosado"] for c in report.resumen_top_conceptos), 2)
        write_breakdown_sheet(
            sheet_name="Top Conceptos Objecion",
            headers=["Codigo Concepto", "Nombre Concepto", "Clase Objecion", "Cantidad Glosas", "Facturas Afectadas", "Total Valor Glosado", "Participacion %"],
            rows_data=con_rows,
            widths=[16, 54, 18, 18, 18, 22, 16],
            money_col=6,
            pct_col=7,
            center_cols=(1, 3, 4, 5),
            total_row=["TOTAL", "", "", con_tot_cant, "", con_tot_val, 1.0 if con_tot_val > 0 else 0.0],
        )

        # Hoja 7: Detalle de Glosas
        ws_det = wb.create_sheet("Detalle de Glosas")
        det_headers = [
            "ID Glosa",
            "Ref. Glosa EPS",
            "Fecha Glosa",
            "Fecha Registro",
            "Factura",
            "Fecha Factura",
            "Fecha Servicio",
            "Dias Fact-Glosa",
            "NIT Entidad",
            "Entidad / EPS",
            "Plan de Beneficios",
            "Codigo Glosa",
            "Concepto / Observacion",
            "Codigo Servicio",
            "Tipo Servicio",
            "Servicio Glosado",
            "Codigo CUM",
            "Codigo IUM",
            "Cod. CC",
            "Centro de Costo",
            "Estado",
            "Valor Facturado",
            "Valor Glosado",
        ]
        for c_idx, h in enumerate(det_headers, start=1):
            cell = ws_det.cell(1, c_idx, h)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
        ws_det.row_dimensions[1].height = 24

        fast_mode = len(report.registros) > 5000
        no_fill = PatternFill(fill_type=None)
        right_align = Alignment(horizontal="right")
        center_align = Alignment(horizontal="center")

        for r_idx, reg in enumerate(report.registros, start=2):
            fill = zebra_fill if (not fast_mode and r_idx % 2) else no_fill
            dias_fg = reg.get("dias_factura_glosa")
            row_vals = [
                reg["id_glosa"],
                reg.get("referencia_glosa_eps", ""),
                reg["fecha_glosa"],
                reg.get("fecha_registro_glosa", ""),
                reg["numero_factura"],
                reg.get("fecha_factura", ""),
                reg.get("fecha_servicio", ""),
                "" if dias_fg is None else dias_fg,
                reg.get("nit_entidad", ""),
                reg["entidad_eps"],
                reg.get("plan_beneficios", ""),
                reg["codigo_glosa"],
                reg["concepto_glosa"],
                reg.get("codigo_servicio", ""),
                reg.get("tipo_servicio", ""),
                reg.get("servicio_glosado", ""),
                reg.get("codigo_cum", ""),
                reg.get("codigo_ium", ""),
                reg.get("codigo_centro_costo", ""),
                reg.get("centro_costo", ""),
                reg["estado_glosa"],
                reg["valor_facturado"],
                reg["valor_glosado"],
            ]
            for c_idx, val in enumerate(row_vals, start=1):
                c = ws_det.cell(r_idx, c_idx, val)
                if not fast_mode:
                    c.font = body_font
                    c.fill = fill
                    c.border = border
                if c_idx in (22, 23):
                    c.number_format = "$#,##0"
                    c.alignment = right_align
                elif c_idx in (1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 14, 15, 17, 18, 19, 21):
                    c.alignment = center_align

        det_widths = [12, 15, 13, 14, 16, 13, 14, 15, 14, 28, 30, 13, 40, 16, 15, 30, 16, 18, 10, 24, 14, 18, 18]
        for c_idx, w in enumerate(det_widths, start=1):
            ws_det.column_dimensions[get_column_letter(c_idx)].width = w
        ws_det.freeze_panes = "A2"
        if report.registros:
            ws_det.auto_filter.ref = f"A1:W{len(report.registros) + 1}"

        wb.save(target_path)
        logger.info("Informe Excel exportado en: %s", target_path)
        return target_path

    # -------------------- EXPORTACIÓN PDF --------------------

    def export_to_pdf(
        self,
        report: ExternalGlosasReportData,
        output_path: str | None = None,
    ) -> str:
        """Genera resumen ejecutivo PDF con KPIs y 5 tablas ejecutivas."""
        target_path = output_path or self._build_default_filename(report, "pdf")
        ensure_dir(os.path.dirname(os.path.abspath(target_path)))

        pdf = _NativePdfBuilder()
        navy = (0.118, 0.227, 0.541)
        white = (1.0, 1.0, 1.0)
        slate_dark = (0.09, 0.14, 0.22)
        slate_muted = (0.39, 0.45, 0.55)
        card_bg = (0.95, 0.97, 0.99)
        zebra_bg = (0.97, 0.98, 0.99)
        total_bg = (0.89, 0.91, 0.94)
        border_col = (0.80, 0.84, 0.90)

        def draw_page_banner(title_suffix: str = ""):
            pdf.rect(36, 536, 720, 44, fill_rgb=navy)
            pdf.text(48, 561, f"CLINICA LA CONCEPCION - INFORME EJECUTIVO DE GLOSAS{title_suffix}", size=13, bold=True, rgb=white)
            grouping_txt = "Plan de Beneficios" if report.entity_grouping_mode == "plan" else "NIT / Entidad"
            sub = (
                f"Corte: {report.period_label} ({report.fecha_desde} al {report.fecha_hasta})  |  "
                f"Agrupacion: {grouping_txt}  |  Origen: {report.database_name}.{report.table_name}"
            )
            pdf.text(48, 545, sub, size=8.5, bold=False, rgb=(0.86, 0.92, 1.0))

        def draw_table_header(y_pos: float, cols: list[tuple[str, float, float, str]]) -> float:
            pdf.rect(36, y_pos - 4, 720, 17, fill_rgb=navy)
            for col_title, cx, cw, align in cols:
                tx = cx + 6 if align == "left" else (cx + cw / 2 if align == "center" else cx + cw - 6)
                pdf.text(tx, y_pos + 2, col_title, size=8.0, bold=True, rgb=white, align=align)
            return y_pos - 17.0

        def draw_pdf_table(
            y_pos: float,
            title: str,
            page_suffix: str,
            cols: list[tuple[str, float, float, str]],
            rows: list[list[tuple[str, float, float, str, int]]],
            total_row: list[tuple[str, float, float, str, int]] | None = None,
        ) -> float:
            if y_pos < 115.0:
                pdf.new_page()
                draw_page_banner(page_suffix)
                y_pos = 510.0

            pdf.text(36, y_pos, title, size=10.5, bold=True, rgb=navy)
            y_pos -= 18.0
            y_pos = draw_table_header(y_pos, cols)

            for idx_r, row_cells in enumerate(rows):
                if y_pos < 52.0:
                    pdf.new_page()
                    draw_page_banner(page_suffix)
                    y_pos = draw_table_header(510.0, cols)
                if idx_r % 2 == 1:
                    pdf.rect(36, y_pos - 4, 720, 15, fill_rgb=zebra_bg)
                for val_txt, cx, cw, align, max_c in row_cells:
                    tx = cx + 6 if align == "left" else (cx + cw / 2 if align == "center" else cx + cw - 6)
                    pdf.text(tx, y_pos + 1, val_txt, size=7.8, rgb=slate_dark, align=align, max_chars=max_c)
                y_pos -= 15.0

            if total_row:
                if y_pos < 52.0:
                    pdf.new_page()
                    draw_page_banner(page_suffix)
                    y_pos = 510.0
                pdf.rect(36, y_pos - 4, 720, 16, fill_rgb=total_bg)
                for val_txt, cx, cw, align, max_c in total_row:
                    tx = cx + 6 if align == "left" else (cx + cw / 2 if align == "center" else cx + cw - 6)
                    pdf.text(tx, y_pos + 1, val_txt, size=8.0, bold=True, rgb=slate_dark, align=align, max_chars=max_c)
                y_pos -= 16.0

            return y_pos - 18.0

        draw_page_banner()

        # Tarjetas KPI (5 tarjetas horizontales)
        kpis = [
            ("Cantidad Glosas", f"{report.total_glosas:,}".replace(",", "."), "Registros en corte"),
            ("Facturas Unicas", f"{report.total_facturas:,}".replace(",", "."), "Cuentas afectadas"),
            ("Valor Facturado", _format_money_cop(report.valor_total_facturado), "Base auditada"),
            ("Valor Glosado", _format_money_cop(report.valor_total_glosado), f"{report.porcentaje_glosado:.1f}% del facturado"),
            ("Promedio Glosa", _format_money_cop(report.promedio_por_glosa), "Valor medio"),
        ]
        card_w = 136.0
        gap = 10.0
        kpi_y = 468.0
        for idx, (lbl, val, sub_lbl) in enumerate(kpis):
            cx = 36.0 + idx * (card_w + gap)
            pdf.rect(cx, kpi_y, card_w, 54, fill_rgb=card_bg, stroke_rgb=border_col, line_width=0.7)
            pdf.text(cx + 8, kpi_y + 40, lbl, size=8.0, bold=True, rgb=slate_muted)
            pdf.text(cx + 8, kpi_y + 22, val, size=12.0, bold=True, rgb=slate_dark)
            pdf.text(cx + 8, kpi_y + 8, sub_lbl, size=7.5, bold=False, rgb=slate_muted)

        y_cursor = 446.0

        # TABLA 1: Resumen por Entidad (NIT / Nombre) o Plan de Beneficios
        t1_title = (
            "Tabla 1. Resumen por Plan de Beneficios (Top 10)"
            if report.entity_grouping_mode == "plan"
            else "Tabla 1. Resumen por Entidad / EPS - NIT (Top 10)"
        )
        t1_cols = [
            ("NIT", 36, 70, "center"),
            ("Plan de Beneficios" if report.entity_grouping_mode == "plan" else "Entidad / EPS", 110, 196, "left"),
            ("Glosas", 310, 62, "center"),
            ("Facturas", 376, 62, "center"),
            ("Valor Facturado", 442, 108, "right"),
            ("Valor Glosado", 554, 108, "right"),
            ("Particip.", 666, 80, "right"),
        ]
        t1_rows = [
            [
                (ent.get("nit") or "-", 36, 70, "center", 14),
                (ent["entidad"], 110, 196, "left", 34),
                (str(ent["cantidad_glosas"]), 310, 62, "center", 10),
                (str(ent["facturas_unicas"]), 376, 62, "center", 10),
                (_format_money_cop(ent["valor_facturado"]), 442, 108, "right", 17),
                (_format_money_cop(ent["valor_glosado"]), 554, 108, "right", 17),
                (f"{ent['participacion_pct']:.1f}%", 666, 80, "right", 10),
            ]
            for ent in report.resumen_por_entidad[:10]
        ]
        t1_total = [
            ("", 36, 70, "center", 10),
            ("TOTAL GENERAL", 110, 196, "left", 25),
            (str(report.total_glosas), 310, 62, "center", 10),
            (str(report.total_facturas), 376, 62, "center", 10),
            (_format_money_cop(report.valor_total_facturado), 442, 108, "right", 17),
            (_format_money_cop(report.valor_total_glosado), 554, 108, "right", 17),
            ("100.0%" if report.total_glosas > 0 else "0.0%", 666, 80, "right", 10),
        ]
        y_cursor = draw_pdf_table(y_cursor, t1_title, " (Entidades)", t1_cols, t1_rows, total_row=t1_total)

        # TABLA 2: Top Motivos Generales
        t2_cols = [
            ("Codigo", 36, 64, "center"),
            ("Motivo General", 104, 290, "left"),
            ("Cantidad Glosas", 398, 92, "center"),
            ("Facturas", 494, 72, "center"),
            ("Valor Glosado", 570, 110, "right"),
            ("% Valor", 684, 62, "right"),
        ]
        t2_rows = [
            [
                (m.get("codigo_motivo", ""), 36, 64, "center", 8),
                (m.get("motivo_general", ""), 104, 290, "left", 42),
                (str(m.get("cantidad_glosas", 0)), 398, 92, "center", 10),
                (str(m.get("facturas_afectadas", 0)), 494, 72, "center", 10),
                (_format_money_cop(m.get("total_valor_glosado", 0.0)), 570, 110, "right", 17),
                (f"{float(m.get('participacion_pct') or 0.0):.1f}%", 684, 62, "right", 8),
            ]
            for m in report.resumen_top_motivos[:10]
        ]
        y_cursor = draw_pdf_table(y_cursor, "Tabla 2. Top Motivos Generales de Glosa", " (Motivos)", t2_cols, t2_rows)

        # TABLA 3: Por Centro de Costos
        t3_cols = [
            ("Codigo", 36, 70, "center"),
            ("Centro de Costos", 110, 284, "left"),
            ("Cantidad Glosas", 398, 92, "center"),
            ("Facturas", 494, 72, "center"),
            ("Valor Glosado", 570, 110, "right"),
            ("% Valor", 684, 62, "right"),
        ]
        t3_rows = [
            [
                (cc.get("codigo_centro_costo", "S/C"), 36, 70, "center", 10),
                (cc.get("nombre_centro_costo", ""), 110, 284, "left", 46),
                (str(cc.get("cantidad_glosas", 0)), 398, 92, "center", 10),
                (str(cc.get("facturas_afectadas", 0)), 494, 72, "center", 10),
                (_format_money_cop(cc.get("total_valor_glosado", 0.0)), 570, 110, "right", 17),
                (f"{float(cc.get('participacion_pct') or 0.0):.1f}%", 684, 62, "right", 8),
            ]
            for cc in report.resumen_por_centro_costo[:10]
        ]
        y_cursor = draw_pdf_table(y_cursor, "Tabla 3. Glosas por Centro de Costos (Top 10)", " (Centros Costo)", t3_cols, t3_rows)

        # TABLA 4: Top Conceptos de Objecion
        t4_cols = [
            ("Codigo", 36, 56, "center"),
            ("Concepto de Objecion", 96, 300, "left"),
            ("Clase", 400, 80, "center"),
            ("Glosas", 484, 58, "center"),
            ("Facturas", 546, 58, "center"),
            ("Valor Glosado", 608, 92, "right"),
            ("% Valor", 704, 52, "right"),
        ]
        t4_rows = [
            [
                (con.get("codigo_concepto", ""), 36, 56, "center", 10),
                (con.get("nombre_concepto", ""), 96, 300, "left", 58),
                (con.get("clase_objecion", ""), 400, 80, "center", 14),
                (str(con.get("cantidad_glosas", 0)), 484, 58, "center", 10),
                (str(con.get("facturas_afectadas", 0)), 546, 58, "center", 10),
                (_format_money_cop(con.get("total_valor_glosado", 0.0)), 608, 92, "right", 16),
                (f"{float(con.get('participacion_pct') or 0.0):.1f}%", 704, 52, "right", 8),
            ]
            for con in report.resumen_top_conceptos[:10]
        ]
        y_cursor = draw_pdf_table(y_cursor, "Tabla 4. Top Conceptos de Objecion (Top 10)", " (Conceptos)", t4_cols, t4_rows)

        # TABLA 5: Glosas por Facturador
        t5_cols = [
            ("Usuario", 36, 90, "left"),
            ("Nombre Facturador", 130, 250, "left"),
            ("Items Glosados", 384, 82, "center"),
            ("Facturas", 470, 72, "center"),
            ("Valor Glosado", 546, 120, "right"),
            ("% Valor", 670, 86, "right"),
        ]
        t5_rows = [
            [
                (fac.get("usuario_facturador", ""), 36, 90, "left", 14),
                (fac.get("nombre_facturador", ""), 130, 250, "left", 44),
                (str(fac.get("cantidad_items_glosados", 0)), 384, 82, "center", 10),
                (str(fac.get("facturas_glosadas", 0)), 470, 72, "center", 10),
                (_format_money_cop(fac.get("total_valor_glosado", 0.0)), 546, 120, "right", 18),
                (f"{float(fac.get('participacion_pct') or 0.0):.1f}%", 670, 86, "right", 8),
            ]
            for fac in report.resumen_por_facturador[:10]
        ]
        y_cursor = draw_pdf_table(y_cursor, "Tabla 5. Glosas por Facturador (Top 10)", " (Facturadores)", t5_cols, t5_rows)

        # Nota al pie indicando Excel completo
        if y_cursor < 44.0:
            pdf.new_page()
            draw_page_banner(" (Nota)")
            y_cursor = 510.0
        pdf.text(
            36,
            y_cursor - 4,
            "Resumen ejecutivo (Entidades, Top Motivos, Centros de Costo, Conceptos y Facturadores). Para ver Glosas por Servicio (codigos/CUM/IUM) y el detalle completo, abra el archivo Excel.",
            size=7.8,
            bold=True,
            rgb=slate_muted,
        )

        pdf_bytes = pdf.build_bytes()
        with open(target_path, "wb") as f:
            f.write(pdf_bytes)

        logger.info("Informe PDF exportado en: %s", target_path)
        return target_path


def create_default_dgh_report_service() -> tuple[ExternalGlosasReportService, Any]:
    """Crea la instancia por defecto conectada al proveedor SQL Server de DGH."""
    from app.config.settings import DEFAULT_DGH_SQL_DATABASE
    from app.service.dgh_sql_provider import (
        DGH_GLOSAS_COLUMN_MAPPING,
        DghSqlGlosasProvider,
    )

    provider = DghSqlGlosasProvider()
    schema = ExternalTableSchema(
        database_name=DEFAULT_DGH_SQL_DATABASE,
        table_name="CRNRECOBJC",
        column_mapping=dict(DGH_GLOSAS_COLUMN_MAPPING),
    )
    service = ExternalGlosasReportService(schema=schema, custom_query_fn=provider)
    return service, provider


# Instancias compartidas por defecto
default_report_service, default_sql_provider = create_default_dgh_report_service()
default_report_exporter = GlosasReportExporter()
