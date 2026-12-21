"""Consulta de glosas y generación opcional de datos de previsualización."""
from __future__ import annotations

import os
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from app.config.settings import logger

from .builder import _ReportBuilder, _to_iso_date
from .model import ExternalGlosasReportData, ExternalTableSchema, PeriodRangeCalculator, SqlUnavailableError


class ExternalGlosasReportService(_ReportBuilder):
    """Orquesta la consulta, normalización y agregación de glosas desde una tabla externa."""

    def __init__(
        self,
        schema: ExternalTableSchema | None = None,
        custom_query_fn: Callable[[str, str, str | None], list[dict[str, Any]]] | None = None,
    ):
        self.schema = schema or ExternalTableSchema()
        self.custom_query_fn = custom_query_fn
        self.source_version = object()

    def set_query_provider(
        self,
        query_fn: Callable[[str, str, str | None], list[dict[str, Any]]] | None,
    ) -> None:
        """Registra una función proveedora de registros SQL/API (desde, hasta, entidad)."""
        self.custom_query_fn = query_fn
        self.source_version = object()

    def fetch_report(
        self,
        periodicity: str = "MENSUAL",
        fecha_desde: str | None = None,
        fecha_hasta: str | None = None,
        entidad_filter: str | None = None,
        mode: str = "rolling",
        group_by_entity: str = "entidad",
    ) -> ExternalGlosasReportData:
        """Consulta el período. La previsualización requiere GLOSA_ALLOW_PREVIEW=1."""
        period_key = str(periodicity or "MENSUAL").strip().upper()
        grouping = "plan" if str(group_by_entity or "").strip().lower() == "plan" else "entidad"
        calc_desde, calc_hasta = PeriodRangeCalculator.calculate_range(period_key, mode=mode)

        f_desde = (_to_iso_date(fecha_desde) or calc_desde).isoformat()
        f_hasta = (_to_iso_date(fecha_hasta) or calc_hasta).isoformat()

        provider = self.custom_query_fn
        breakdowns = None
        preview = False
        try:
            if provider is None:
                raise SqlUnavailableError("No hay un proveedor SQL configurado.")
            options = {"group_by_entity": grouping} if getattr(provider, "supports_entity_grouping", False) else {}
            raw_records = provider(f_desde, f_hasta, entidad_filter, **options)
            fetch_bd = getattr(provider, "fetch_breakdowns", None)
            if callable(fetch_bd):
                breakdowns = fetch_bd(f_desde, f_hasta, entidad_filter, **options)
        except Exception as ex:
            if os.getenv("GLOSA_ALLOW_PREVIEW") != "1":
                raise SqlUnavailableError("SQL no disponible. Intente consultar el informe más tarde.") from ex
            logger.warning("Se usará la previsualización por fallo del proveedor SQL (%s)", type(ex).__name__)
            preview = True
            raw_records = self._generate_preview_records(f_desde, f_hasta)
            note = "Modo previsualizacion (SQL no disponible)."
        else:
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
            is_preview_data=preview,
            source_note=note,
            breakdowns=breakdowns,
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


def create_default_dgh_report_service() -> tuple[ExternalGlosasReportService, Any]:
    """Crea la instancia por defecto conectada al proveedor SQL Server de DGH."""
    from app.config.settings import DEFAULT_DGH_SQL_DATABASE
    from app.service.dgh_sql import (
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
