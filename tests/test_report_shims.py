"""Contratos de importación de los módulos anteriores a la separación en paquetes."""

from app.service import dgh_sql, dgh_sql_provider, glosas_report, glosas_report_exporter


def test_report_shims_reexport_public_api():
    """Cada import histórico debe resolver al objeto original, incluidas las instancias compartidas."""
    assert dgh_sql_provider.__all__ == dgh_sql.__all__
    assert glosas_report_exporter.__all__ == glosas_report.__all__

    for name in (
        "DGH_GLOSAS_BASE_SQL",
        "DGH_GLOSAS_COLUMN_MAPPING",
        "DGH_SQL_SERVICE_KEY",
        "MOTIVO_GENERAL_LABELS",
        "DghSqlGlosasProvider",
        "pyodbc",
    ):
        assert getattr(dgh_sql_provider, name) is getattr(dgh_sql, name)
    for name in (
        "CATEGORIA_CAUSAL_MAP",
        "DEFAULT_COLUMN_MAPPING",
        "ExternalGlosasReportData",
        "ExternalGlosasReportService",
        "ExternalTableSchema",
        "GlosasReportExporter",
        "MAX_PDF_DETAIL_ROWS",
        "MOTIVO_GENERAL_MAP",
        "PERIOD_LABELS",
        "PERIOD_ROLLING_DAYS",
        "PeriodRangeCalculator",
        "SqlUnavailableError",
        "VALID_PERIODICITIES",
        "VALID_SERVICE_TYPES",
        "calcular_vencimiento_glosa",
        "classify_categoria_causal",
        "classify_motivo_general",
        "classify_tipo_servicio_fallback",
        "create_default_dgh_report_service",
        "default_report_exporter",
        "default_report_service",
        "default_sql_provider",
        "is_colombian_business_day",
    ):
        assert getattr(glosas_report_exporter, name) is getattr(glosas_report, name)
