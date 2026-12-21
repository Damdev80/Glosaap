"""Modelo del informe de glosas, períodos y calendario de vencimientos."""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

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

MAX_PDF_DETAIL_ROWS = 500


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
    """El detalle y los resúmenes contienen solo glosas.

    total_facturas cuenta números de factura distintos con al menos una glosa.
    Las devoluciones se conservan únicamente como cantidad e importe del corte.
    """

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
    valor_devoluciones: float = 0.0
    cantidad_devoluciones: int = 0

    @property
    def valor_total_objetado(self) -> float:
        return round(self.valor_total_glosado + self.valor_devoluciones, 2)


class SqlUnavailableError(RuntimeError):
    """El proveedor de informes no está disponible."""
