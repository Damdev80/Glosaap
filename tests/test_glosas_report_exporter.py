"""
Tests unitarios y de integración para el módulo de Informe de Glosas (BD Externa),
calculadora de periodicidades, exportación a Excel (.xlsx) y PDF (.pdf),
y montaje como Tab independiente dentro de AnalyticsDashboardView.
"""
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import openpyxl
import pytest
from pypdf import PdfReader

from app.service.dgh_sql_provider import DGH_GLOSAS_COLUMN_MAPPING, DghSqlGlosasProvider
from app.service.glosas_report_exporter import (
    ExternalGlosasReportService,
    ExternalTableSchema,
    GlosasReportExporter,
    PeriodRangeCalculator,
    SqlUnavailableError,
    _to_float,
    classify_motivo_general,
)
from app.ui.views.analytics_dashboard_view import AnalyticsDashboardView
from app.ui.views.glosas_report_tab_view import GlosasReportTabView


class TestPeriodRangeCalculator:
    """Verifica el cálculo de cortes semanal, quincenal, mensual, trimestral y semestral."""

    def test_rolling_ranges(self):
        ref = date(2026, 11, 23)
        assert PeriodRangeCalculator.calculate_range("SEMANAL", ref, mode="rolling") == (date(2026, 11, 16), ref)
        assert PeriodRangeCalculator.calculate_range("QUINCENAL", ref, mode="rolling") == (date(2026, 11, 8), ref)
        assert PeriodRangeCalculator.calculate_range("MENSUAL", ref, mode="rolling") == (date(2026, 10, 24), ref)
        assert PeriodRangeCalculator.calculate_range("TRIMESTRAL", ref, mode="rolling") == (date(2026, 8, 25), ref)
        assert PeriodRangeCalculator.calculate_range("SEMESTRAL", ref, mode="rolling") == (date(2026, 5, 27), ref)

    def test_calendar_ranges(self):
        # 2026-11-23 es lunes
        ref = date(2026, 11, 23)
        assert PeriodRangeCalculator.calculate_range("SEMANAL", ref, mode="calendar") == (
            date(2026, 11, 23),
            date(2026, 11, 29),
        )
        # Segunda quincena de noviembre
        assert PeriodRangeCalculator.calculate_range("QUINCENAL", ref, mode="calendar") == (
            date(2026, 11, 16),
            date(2026, 11, 30),
        )
        # Primera quincena
        assert PeriodRangeCalculator.calculate_range("QUINCENAL", date(2026, 11, 10), mode="calendar") == (
            date(2026, 11, 1),
            date(2026, 11, 15),
        )
        assert PeriodRangeCalculator.calculate_range("MENSUAL", ref, mode="calendar") == (
            date(2026, 11, 1),
            date(2026, 11, 30),
        )
        assert PeriodRangeCalculator.calculate_range("TRIMESTRAL", ref, mode="calendar") == (
            date(2026, 10, 1),
            date(2026, 12, 31),
        )
        assert PeriodRangeCalculator.calculate_range("SEMESTRAL", ref, mode="calendar") == (
            date(2026, 7, 1),
            date(2026, 12, 31),
        )
        assert PeriodRangeCalculator.calculate_range("SEMESTRAL", date(2026, 3, 15), mode="calendar") == (
            date(2026, 1, 1),
            date(2026, 6, 30),
        )

    def test_period_labels(self):
        assert PeriodRangeCalculator.get_period_label("SEMANAL") == "Semanal"
        assert PeriodRangeCalculator.get_period_label("QUINCENAL") == "Quincenal"
        assert PeriodRangeCalculator.get_period_label("MENSUAL") == "Mensual"
        assert PeriodRangeCalculator.get_period_label("TRIMESTRAL") == "Trimestral"
        assert PeriodRangeCalculator.get_period_label("SEMESTRAL") == "Semestral"


class TestExternalGlosasReportService:
    """Verifica el esquema configurable, filtros y agregaciones del servicio de informes."""

    def test_custom_schema_mapping_and_aggregation(self):
        schema = ExternalTableSchema()
        schema.configure(
            database_name="DGH_CLINICA",
            table_name="CRN_OBJECIONES_EXT",
            column_mapping={
                "id_glosa": "OID_GLOSA",
                "fecha_glosa": "FEC_RADICACION",
                "numero_factura": "NRO_CXC",
                "entidad_eps": "NOMBRE_TERCERO",
                "codigo_glosa": "COD_CONCEPTO",
                "concepto_glosa": "OBS_DETALLE",
                "valor_facturado": "VLR_FACTURA",
                "valor_glosado": "VLR_OBJETADO",
                "estado_glosa": "EST_ACTUAL",
            },
        )

        raw_rows = [
            {
                "OID_GLOSA": "101",
                "FEC_RADICACION": "2026-11-10",
                "NRO_CXC": "FC000010",
                "NOMBRE_TERCERO": "SANITAS",
                "COD_CONCEPTO": "TA0601",
                "OBS_DETALLE": "Diferencia de tarifa",
                "VLR_FACTURA": "1.000.000",
                "VLR_OBJETADO": "$250.000",
                "EST_ACTUAL": "PENDIENTE",
            },
            {
                "OID_GLOSA": "102",
                "FEC_RADICACION": "2026-11-15",
                "NRO_CXC": "FC000010",
                "NOMBRE_TERCERO": "SANITAS",
                "COD_CONCEPTO": "SO4801",
                "OBS_DETALLE": "Falta soporte",
                "VLR_FACTURA": "1.000.000",
                "VLR_OBJETADO": 100000,
                "EST_ACTUAL": "OBJETADA",
            },
            {
                "OID_GLOSA": "103",
                "FEC_RADICACION": "2026-08-01",  # Fuera de rango
                "NRO_CXC": "FC000099",
                "NOMBRE_TERCERO": "MUTUALSER",
                "COD_CONCEPTO": "FA0101",
                "OBS_DETALLE": "Antigua",
                "VLR_FACTURA": 300000,
                "VLR_OBJETADO": 50000,
                "EST_ACTUAL": "ACEPTADA",
            },
        ]

        service = ExternalGlosasReportService(
            schema=schema,
            custom_query_fn=lambda d, h, e: raw_rows,
        )
        report = service.fetch_report(
            periodicity="MENSUAL",
            fecha_desde="2026-11-01",
            fecha_hasta="2026-11-30",
        )

        assert report.database_name == "DGH_CLINICA"
        assert report.table_name == "CRN_OBJECIONES_EXT"
        assert report.is_preview_data is False
        assert report.total_glosas == 2
        assert report.total_facturas == 1
        # Deduplicación por factura: FC000010 vale 1.000.000 (no 2.000.000)
        assert report.valor_total_facturado == 1000000.0
        assert report.valor_total_glosado == 350000.0
        assert len(report.resumen_por_entidad) == 1
        assert report.resumen_por_entidad[0]["entidad"] == "SANITAS"
        assert report.resumen_por_entidad[0]["valor_facturado"] == 1000000.0

    def test_decimal_conversion_and_sql_fallback(self, monkeypatch):
        assert _to_float(Decimal("19233090.0000")) == 19233090.0
        assert _to_float(Decimal("NaN")) == 0.0

        def _failing_provider(d, h, e):
            raise RuntimeError("Sin red hacia SQL")

        service = ExternalGlosasReportService(custom_query_fn=_failing_provider)
        monkeypatch.delenv("GLOSA_ALLOW_PREVIEW", raising=False)
        with pytest.raises(SqlUnavailableError) as error:
            service.fetch_report()
        assert isinstance(error.value.__cause__, RuntimeError)
        with pytest.raises(SqlUnavailableError):
            ExternalGlosasReportService().fetch_report()

        monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
        report = service.fetch_report(
            periodicity="MENSUAL",
            fecha_desde="2026-11-01",
            fecha_hasta="2026-11-30",
        )
        assert report.is_preview_data is True
        assert "SQL no disponible" in report.source_note
        assert report.total_glosas > 0

    def test_breakdown_error_is_not_a_successful_report(self, monkeypatch):
        monkeypatch.delenv("GLOSA_ALLOW_PREVIEW", raising=False)
        provider = MagicMock(return_value=[{"valor_glosado": 100}])
        provider.fetch_breakdowns.side_effect = RuntimeError("SQL")
        with pytest.raises(SqlUnavailableError):
            ExternalGlosasReportService(custom_query_fn=provider).fetch_report()

    def test_dgh_schema_fallback_does_not_raise_keyerror_usuario_auditor(self, monkeypatch):
        monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
        schema = ExternalTableSchema(
            database_name="DGEMPRES91",
            table_name="CRNRECOBJC",
            column_mapping=dict(DGH_GLOSAS_COLUMN_MAPPING),
        )
        assert schema.column_mapping["usuario_auditor"] == "usuario_auditor"

        def _failing_provider(d, h, e):
            raise RuntimeError("HYC00 simulated SQL failure")

        service = ExternalGlosasReportService(schema=schema, custom_query_fn=_failing_provider)
        report = service.fetch_report(
            periodicity="MENSUAL",
            fecha_desde="2026-11-01",
            fecha_hasta="2026-11-30",
        )
        assert report.is_preview_data is True
        assert report.total_glosas > 0
        assert "HYC00 simulated SQL failure" not in report.source_note

    def test_entity_filter_escapes_like_and_matches_literal_builder(self):
        build_filter = DghSqlGlosasProvider._build_entity_filter_sql
        literal = r"EPS_A%\["
        for mode, count in (("entidad", 3), ("plan", 1)):
            sql, params = build_filter(literal, mode)
            assert sql.count(r"LIKE ? ESCAPE '\'") == count
            assert params == [r"%EPS\_A\%\\\[%"] * count
            records = [
                {"entidad_eps": name, "plan_beneficios": name}
                for name in (literal, literal.replace("_", "X"))
            ]
            report = ExternalGlosasReportService().build_report_from_records(
                records, "MENSUAL", "2026-10-01", "2026-10-31", entidad_filter=literal, group_by_entity=mode,
            )
            assert [row["entidad_eps"] for row in report.registros] == [literal]
        sql, params = build_filter("NIT:" + literal)
        assert " = ?" in sql and "LIKE" not in sql
        assert params == [literal]

    def test_dgh_sql_provider_query_and_mapping(self):
        fake_cursor = MagicMock()
        fake_cursor.description = [
            ("NumeroGlosaInterno",),
            ("ReferenciaGlosaEPS",),
            ("NumeroFactura",),
            ("FechaFactura",),
            ("FechaServicio",),
            ("FechaGlosa",),
            ("FechaRegistroGlosa",),
            ("DiasEntreFacturaYGlosa",),
            ("NitEntidad",),
            ("Entidad",),
            ("PlanBeneficios",),
            ("CodigoMotivoGlosa",),
            ("MotivoGlosa",),
            ("ObservacionDetalle",),
            ("ObservacionGeneral",),
            ("ValorFacturado",),
            ("ValorGlosado",),
            ("CodigoServicio",),
            ("TipoServicio",),
            ("ServicioGlosado",),
            ("CodigoCUM",),
            ("CodigoIUM",),
            ("CodigoCentroCosto",),
            ("NombreCentroCosto",),
            ("EstadoGlosa",),
        ]
        fake_cursor.fetchall.return_value = [
            (
                227964,
                "EPS-RAD-901",
                "FC0000815852",
                datetime(2026, 9, 25, 10, 0),
                datetime(2026, 9, 20, 8, 30),
                datetime(2026, 10, 13, 0, 0),
                datetime(2026, 10, 14, 9, 15),
                18,
                "800251440",
                "ENTIDAD PROMOTORA DE SALUD SANITAS S A S",
                "SANITAS CONTRIBUTIVO",
                "TA0201",
                "Diferencia de tarifa",
                "Se objeta diferencia\r\nde tarifa",
                "REG, GLOSA SEGUN RAD",
                Decimal("19233090.0000"),
                Decimal("15224.0000"),
                "020007947-01",
                "Medicamento",
                "OCTREOTIDA 0.1MG/1ML",
                "20007947-2",
                "1O104800",
                "0502",
                "HOSPITALIZACION PISO DOS",
                "CONFIRMADA",
            ),
            (
                227964,
                "",
                "FC0000815852",
                datetime(2026, 9, 25, 10, 0),
                datetime(2026, 9, 22, 14, 0),
                datetime(2026, 10, 13, 0, 0),
                datetime(2026, 10, 14, 9, 15),
                18,
                "800251440",
                "ENTIDAD PROMOTORA DE SALUD SANITAS S A S",
                "SANITAS SUBSIDIADO",
                "FA0101",
                "Cantidad facturada",
                "No facturable",
                "REG, GLOSA SEGUN RAD",
                Decimal("19233090.0000"),
                Decimal("69300.0000"),
                "912002",
                "Procedimiento",
                "TERAPIA TRANSFUSIONAL",
                "",
                "0",
                "0901",
                "SERVICIO TRANSFUSIONAL",
                "CONFIRMADA",
            ),
        ]
        fake_conn = MagicMock()
        fake_conn.cursor.return_value = fake_cursor

        with patch("app.service.dgh_sql.provider.pyodbc") as mock_pyodbc:
            mock_pyodbc.drivers.return_value = ["ODBC Driver 18 for SQL Server"]
            mock_pyodbc.connect.return_value = fake_conn

            provider = DghSqlGlosasProvider(
                server=r"diana\sql1",
                database="DGEMPRES91",
                username="user_dev",
                password="secret_for_unit_test",
            )
            records = provider.fetch_records(
                "2026-10-01",
                "2026-10-31",
                entidad_filter="NIT:800251440",
                group_by_entity="entidad",
            )

            executed_sql, executed_params = fake_cursor.execute.call_args[0]
            assert "TOP 10" not in executed_sql.upper()
            assert "WITH (NOLOCK)" in executed_sql
            assert "rec.CROFECOBJ >= ?" in executed_sql
            assert "rec.CROFECOBJ < ?" in executed_sql
            assert "TERNUMDOC" in executed_sql
            assert executed_params[0] == datetime(2026, 10, 1, 0, 0)
            assert executed_params[1] == datetime(2026, 11, 1, 0, 0)  # inclusive hasta + 1 dia
            assert executed_params[2] == "800251440"
            fake_conn.close.assert_called_once()

        schema = ExternalTableSchema(
            database_name="DGEMPRES91",
            table_name="CRNRECOBJC",
            column_mapping=dict(DGH_GLOSAS_COLUMN_MAPPING),
        )
        svc = ExternalGlosasReportService(schema=schema)
        rep = svc.build_report_from_records(records, "PERSONALIZADO", "2026-10-01", "2026-10-31")
        assert rep.total_glosas == 2
        assert rep.total_facturas == 1
        assert rep.valor_total_facturado == 19233090.0
        assert rep.valor_total_glosado == 84524.0
        assert rep.resumen_por_entidad[0]["nit"] == "800251440"
        assert rep.resumen_por_entidad[0]["planes_beneficios"] == 2
        assert rep.registros[0]["codigo_cum"] == "20007947-2"
        assert rep.registros[0]["codigo_ium"] == "1O104800"
        assert rep.registros[0]["referencia_glosa_eps"] == "EPS-RAD-901"
        assert rep.registros[0]["fecha_factura"] == "2026-09-25"
        assert rep.registros[0]["fecha_servicio"] == "2026-09-20"
        assert rep.registros[0]["fecha_registro_glosa"] == "2026-10-14"
        assert rep.registros[0]["dias_factura_glosa"] == 18
        assert rep.registros[0]["codigo_centro_costo"] == "0502"
        assert rep.registros[1]["codigo_ium"] == ""  # Procedimiento no debe tener IUM

    def test_dgh_sql_provider_fetch_breakdowns(self):
        fake_cursor = MagicMock()
        fake_cursor.fetchall.side_effect = [
            [("020007947-01", "OCTREOTIDA 0.1MG", "Medicamento", "20007947-2", "1O104800", 49, 40, Decimal("54775700.0000"))],
            [("1103114921", "CARLOS MAYORIANO", 3164, 60, Decimal("349474372.0000"))],
            [("TA0201", "Diferencia tarifa", "Administrativo", 4631, 399, Decimal("307047334.0000"))],
            [("0800", "UCI ADULTOS", 2072, 65, Decimal("227132350.0000"))],
            [("TA", 4631, 399, Decimal("307047334.0000"))],
        ]
        fake_conn = MagicMock()
        fake_conn.cursor.return_value = fake_cursor

        with patch("app.service.dgh_sql.provider.pyodbc") as mock_pyodbc:
            mock_pyodbc.drivers.return_value = ["ODBC Driver 18 for SQL Server"]
            mock_pyodbc.connect.return_value = fake_conn

            provider = DghSqlGlosasProvider(
                server=r"diana\sql1",
                database="DGEMPRES91",
                username="user_dev",
                password="secret_for_unit_test",
            )
            bd = provider.fetch_breakdowns("2026-10-01", "2026-10-31")

            assert fake_cursor.execute.call_count == 5
            for call in fake_cursor.execute.call_args_list:
                sql_txt, sql_params = call[0]
                assert "rec.CROFECOBJ >= ?" in sql_txt
                assert "rec.CROFECOBJ < ?" in sql_txt
                assert sql_params == [datetime(2026, 10, 1, 0, 0), datetime(2026, 11, 1, 0, 0)]
            fake_conn.close.assert_called_once()

        assert bd["por_servicio"][0]["codigo_servicio"] == "020007947-01"
        assert bd["por_servicio"][0]["tipo_servicio"] == "Medicamento"
        assert bd["por_servicio"][0]["codigo_cum"] == "20007947-2"
        assert bd["por_servicio"][0]["codigo_ium"] == "1O104800"
        assert bd["por_facturador"][0]["nombre_facturador"] == "CARLOS MAYORIANO"
        assert bd["top_conceptos"][0]["clase_objecion"] == "Administrativo"
        assert bd["por_centro_costo"][0]["nombre_centro_costo"] == "UCI ADULTOS"
        assert bd["top_motivos"][0]["codigo_motivo"] == "TA"
        assert bd["top_motivos"][0]["motivo_general"] == "TARIFAS"

    def test_entity_grouping_by_nit_vs_plan(self):
        records = [
            {
                "id_glosa": "1",
                "fecha_glosa": "2026-10-10",
                "numero_factura": "FC001",
                "nit_entidad": "806008394",
                "entidad_eps": "ASOCIACION MUTUAL SER EPS-S",
                "plan_beneficios": "MUTUAL SER SUBSIDIADO",
                "codigo_glosa": "TA0101",
                "concepto_glosa": "Tarifa",
                "valor_facturado": 1000000.0,
                "valor_glosado": 100000.0,
            },
            {
                "id_glosa": "2",
                "fecha_glosa": "2026-10-11",
                "numero_factura": "FC002",
                "nit_entidad": "806008394",
                "entidad_eps": "ASOCIACION MUTUAL SER EPS-S",
                "plan_beneficios": "MUTUAL SER CONTRIBUTIVO",
                "codigo_glosa": "AU0101",
                "concepto_glosa": "Autorizacion",
                "valor_facturado": 2000000.0,
                "valor_glosado": 250000.0,
            },
        ]
        svc = ExternalGlosasReportService()
        rep_nit = svc.build_report_from_records(
            records, "MENSUAL", "2026-10-01", "2026-10-31", group_by_entity="entidad"
        )
        assert len(rep_nit.resumen_por_entidad) == 1
        assert rep_nit.resumen_por_entidad[0]["nit"] == "806008394"
        assert rep_nit.resumen_por_entidad[0]["planes_beneficios"] == 2
        assert rep_nit.resumen_por_entidad[0]["valor_facturado"] == 3000000.0

        rep_plan = svc.build_report_from_records(
            records, "MENSUAL", "2026-10-01", "2026-10-31", group_by_entity="plan"
        )
        assert len(rep_plan.resumen_por_entidad) == 2
        # El catálogo para el select siempre agrupa por NIT aunque la vista esté por plan
        assert len(rep_plan.entidades_catalogo_nit) == 1
        assert rep_plan.entidades_catalogo_nit[0]["nit"] == "806008394"
        assert rep_plan.entidades_catalogo_nit[0]["filter_key"] == "NIT:806008394"

        rep_plan_by_nit = svc.build_report_from_records(
            records,
            "MENSUAL",
            "2026-10-01",
            "2026-10-31",
            entidad_filter="NIT:806008394",
            group_by_entity="plan",
        )
        assert rep_plan_by_nit.total_glosas == 2
        assert len(rep_plan_by_nit.resumen_por_entidad) == 2

        rep_plan_filtered = svc.build_report_from_records(
            records,
            "MENSUAL",
            "2026-10-01",
            "2026-10-31",
            entidad_filter="SUBSIDIADO",
            group_by_entity="plan",
        )
        assert rep_plan_filtered.total_glosas == 1
        assert rep_plan_filtered.registros[0]["plan_beneficios"] == "MUTUAL SER SUBSIDIADO"

    def test_top_motivos_general_classification(self):
        assert classify_motivo_general("de4401") == ("DE", "DEVOLUCIONES")
        assert classify_motivo_general("AU0101") == ("AU", "AUTORIZACIONES")
        assert classify_motivo_general("TA0201") == ("TA", "TARIFAS")
        assert classify_motivo_general("SO4801") == ("SO", "SOPORTES")
        assert classify_motivo_general("CO0101") == ("CO", "COBERTURA")
        assert classify_motivo_general("CL0101") == ("CL", "CALIDAD")
        assert classify_motivo_general("FA0105") == ("FA", "FACTURACIÓN")
        assert classify_motivo_general("101") == ("FA", "FACTURACIÓN")
        assert classify_motivo_general("201") == ("TA", "TARIFAS")
        assert classify_motivo_general("301") == ("SO", "SOPORTES")
        assert classify_motivo_general("401") == ("AU", "AUTORIZACIONES")
        assert classify_motivo_general("501") == ("CO", "COBERTURA")
        assert classify_motivo_general("601") == ("CL", "CALIDAD")


class TestGlosasReportExporter:
    """Verifica la exportación física completa en Excel (5 hojas) y resumen PDF (2 tablas)."""

    def test_export_excel_all_sheets_and_pdf_two_tables(self, tmp_path: Path):
        service = ExternalGlosasReportService()
        many_records = []
        for idx in range(1, 46):
            many_records.append(
                {
                    "id_glosa": f"G-{idx:03d}",
                    "fecha_glosa": f"2026-11-{(idx % 20) + 1:02d}",
                    "numero_factura": f"FC0000{1000 + idx}",
                    "entidad_eps": "SANITAS" if idx % 2 == 0 else "MUTUALSER",
                    "codigo_glosa": "TA0601" if idx % 2 == 0 else "SO4801",
                    "concepto_glosa": f"Observación con tilde y ñ registro número {idx}",
                    "servicio_glosado": "CONSULTA EXTERNA" if idx % 2 == 0 else "URGENCIAS",
                    "estado_glosa": "PENDIENTE",
                    "valor_facturado": 1000000.0,
                    "valor_glosado": 200000.0,
                }
            )

        breakdowns = {
            "por_servicio": [
                {
                    "codigo_servicio": "890201",
                    "servicio_glosado": "CONSULTA EXTERNA",
                    "tipo_servicio": "Consulta",
                    "codigo_cum": "",
                    "codigo_ium": "",
                    "cantidad_glosas": 22,
                    "facturas_afectadas": 22,
                    "total_valor_glosado": 4400000.0,
                },
                {
                    "codigo_servicio": "020007947-01",
                    "servicio_glosado": "OCTREOTIDA 0.1MG",
                    "tipo_servicio": "Medicamento",
                    "codigo_cum": "20007947-2",
                    "codigo_ium": "1O104800",
                    "cantidad_glosas": 23,
                    "facturas_afectadas": 23,
                    "total_valor_glosado": 4600000.0,
                },
            ],
            "por_centro_costo": [
                {"codigo_centro_costo": "0800", "nombre_centro_costo": "UCI ADULTOS", "cantidad_glosas": 45, "facturas_afectadas": 45, "total_valor_glosado": 9000000.0},
            ],
            "top_motivos": [
                {"codigo_motivo": "TA", "motivo_general": "TARIFAS", "cantidad_glosas": 22, "facturas_afectadas": 22, "total_valor_glosado": 4400000.0},
                {"codigo_motivo": "SO", "motivo_general": "SOPORTES", "cantidad_glosas": 23, "facturas_afectadas": 23, "total_valor_glosado": 4600000.0},
            ],
            "por_facturador": [
                {"usuario_facturador": "U101", "nombre_facturador": "ANA PEREZ", "cantidad_items_glosados": 45, "facturas_glosadas": 45, "total_valor_glosado": 9000000.0},
            ],
            "top_conceptos": [
                {"codigo_concepto": "TA0601", "nombre_concepto": "Tarifa superior", "clase_objecion": "Administrativo", "cantidad_glosas": 22, "facturas_afectadas": 22, "total_valor_glosado": 4400000.0},
                {"codigo_concepto": "SO4801", "nombre_concepto": "Falta soporte", "clase_objecion": "Asistencial", "cantidad_glosas": 23, "facturas_afectadas": 23, "total_valor_glosado": 4600000.0},
            ],
        }

        report = service.build_report_from_records(
            records=many_records,
            periodicity="TRIMESTRAL",
            fecha_desde="2026-09-01",
            fecha_hasta="2026-11-30",
            breakdowns=breakdowns,
        )

        exporter = GlosasReportExporter(output_dir=str(tmp_path))

        # 1. Excel completo (7 hojas)
        xlsx_path = exporter.export_to_excel(report)
        assert Path(xlsx_path).exists()
        wb = openpyxl.load_workbook(xlsx_path)
        assert wb.sheetnames == [
            "Resumen del Informe",
            "Glosas por Servicio",
            "Por Centro de Costos",
            "Top Motivos",
            "Glosas por Facturador",
            "Top Conceptos Objecion",
            "Detalle de Glosas",
        ]
        ws_res = wb["Resumen del Informe"]
        assert ws_res["B2"].value == "Trimestral"
        assert ws_res["A8"].value == 45
        ws_srv = wb["Glosas por Servicio"]
        srv_headers = [ws_srv.cell(1, c).value for c in range(1, 10)]
        assert srv_headers[:5] == ["Codigo Servicio", "Tipo", "Servicio Glosado", "Codigo CUM", "Codigo IUM"]
        assert ws_srv["B2"].value == "Medicamento"
        assert ws_srv["D2"].value == "20007947-2"
        assert ws_srv["E2"].value == "1O104800"
        assert wb["Por Centro de Costos"]["B2"].value == "UCI ADULTOS"
        assert wb["Top Motivos"]["A2"].value == "SO"
        assert wb["Top Motivos"]["B2"].value == "SOPORTES"
        assert wb["Glosas por Facturador"]["B2"].value == "ANA PEREZ"
        assert wb["Top Conceptos Objecion"]["C2"].value == "Asistencial"
        ws_det = wb["Detalle de Glosas"]
        assert ws_det.max_row == 46  # 1 cabecera + 45 registros
        headers = [ws_det.cell(1, c).value for c in range(1, 24)]
        assert "Ref. Glosa EPS" in headers
        assert "Fecha Factura" in headers
        assert "Fecha Servicio" in headers
        assert "Fecha Registro" in headers
        assert "Dias Fact-Glosa" in headers
        assert "Cod. CC" in headers
        assert "NIT Entidad" in headers
        assert "Plan de Beneficios" in headers
        assert "Tipo Servicio" in headers
        assert "Codigo CUM" in headers
        assert "Codigo IUM" in headers
        assert "Servicio Glosado" in headers
        assert "Centro de Costo" in headers

        # 2. PDF resumen ejecutivo (5 tablas; sin detalle individual)
        pdf_path = exporter.export_to_pdf(report)
        pdf_file = Path(pdf_path)
        assert pdf_file.exists()
        raw_bytes = pdf_file.read_bytes()
        assert raw_bytes.startswith(b"%PDF-1.4")

        reader = PdfReader(str(pdf_file))
        full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        assert "CLINICA LA CONCEPCION" in full_text
        assert "Tabla 1. Resumen por Entidad" in full_text
        assert "Tabla 2. Top Motivos Generales de Glosa" in full_text
        assert "Tabla 3. Glosas por Centro de Costos" in full_text
        assert "Tabla 4. Top Conceptos de Objecion" in full_text
        assert "Tabla 5. Glosas por Facturador" in full_text
        assert "UCI ADULTOS" in full_text
        assert "SOPORTES" in full_text
        assert "ANA PEREZ" in full_text
        assert "FC00001001" not in full_text  # El detalle no se vuelca en PDF

    def test_pdf_remains_compact_summary_with_many_records(self, tmp_path: Path):
        service = ExternalGlosasReportService()
        many_records = [
            {
                "id_glosa": f"G-{idx:04d}",
                "fecha_glosa": "2026-10-10",
                "numero_factura": f"FC{idx:05d}",
                "nit_entidad": f"900{idx % 18:06d}",
                "entidad_eps": f"ENTIDAD_{idx % 18}",
                "codigo_glosa": f"C{idx % 15:02d}",
                "concepto_glosa": f"Concepto {idx % 15}",
                "centro_costo": f"CC_{idx % 8}",
                "usuario_auditor": f"FACTURADOR_{idx % 12}",
                "estado_glosa": "CONFIRMADA",
                "valor_facturado": 100000.0,
                "valor_glosado": 10000.0,
            }
            for idx in range(520)
        ]
        report = service.build_report_from_records(
            many_records,
            periodicity="MENSUAL",
            fecha_desde="2026-10-01",
            fecha_hasta="2026-10-31",
        )
        exporter = GlosasReportExporter(output_dir=str(tmp_path))
        pdf_path = exporter.export_to_pdf(report)
        reader = PdfReader(pdf_path)
        assert len(reader.pages) <= 3
        full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        assert "Tabla 1. Resumen por Entidad" in full_text
        assert "Tabla 2. Top Motivos Generales de Glosa" in full_text
        assert "Tabla 3. Glosas por Centro de Costos" in full_text
        assert "Tabla 4. Top Conceptos de Objecion" in full_text
        assert "Tabla 5. Glosas por Facturador" in full_text
        assert "FC00500" not in full_text


class TestDashboardReportTabIntegration:
    """Verifica que el módulo exista como Tab independiente dentro del Dashboard."""

    def test_initial_sql_failure_notifies_and_allows_retry(self, monkeypatch):
        monkeypatch.delenv("GLOSA_ALLOW_PREVIEW", raising=False)
        tab = GlosasReportTabView(page=MagicMock(), report_service=ExternalGlosasReportService())
        with patch.object(tab, "_notify") as notify:
            tab.ensure_loaded(sync=True)
        assert tab._current_report is None
        assert not tab._loaded_once
        assert notify.call_args.kwargs["is_error"]
        assert "SQL no disponible" in notify.call_args.args[0]

    def test_async_initial_sql_failure_retries_on_next_activation(self, monkeypatch):
        monkeypatch.delenv("GLOSA_ALLOW_PREVIEW", raising=False)
        service = ExternalGlosasReportService(custom_query_fn=lambda *_: [])
        report = service.fetch_report()
        service.fetch_report = MagicMock(side_effect=[SqlUnavailableError("offline"), report])
        tab = GlosasReportTabView(page=MagicMock(), report_service=service)
        with (
            patch("app.ui.views.glosas_report_tab_view.threading.Thread") as thread,
            patch.object(tab, "_notify") as notify,
            patch.object(tab, "_render_report"),
        ):
            thread.return_value.start.side_effect = lambda: thread.call_args.kwargs["target"]()
            notify.side_effect = lambda *args, **kwargs: tab.ensure_loaded()
            tab.ensure_loaded()
            assert not tab._loaded_once
            tab.ensure_loaded()
            tab.ensure_loaded()
        assert tab._current_report is report
        assert service.fetch_report.call_count == 2

    def test_dashboard_has_report_tab_and_switches_cleanly(self, tmp_path: Path, monkeypatch):
        monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
        mock_page = MagicMock()
        mock_page.client_storage = MagicMock()
        mock_page.client_storage.get.return_value = None
        mock_page.overlay = []

        offline_service = ExternalGlosasReportService()
        with patch("app.ui.views.glosas_report_tab_view.default_report_service", offline_service):
            dashboard = AnalyticsDashboardView(page=mock_page)
        assert len(dashboard._tabs.tabs) == 3
        assert dashboard._tabs.tabs[2].text == "Informe de Glosas"

        # Cambiar al Tab del Informe (modo offline usa load_report_sync)
        dashboard._tabs.selected_index = 2
        dashboard._on_tab_change(None)

        assert dashboard._filters_bar.visible is False
        assert dashboard._kpi_row.visible is False
        assert dashboard._tab_content_area.content is dashboard._report_tab_view.container
        assert dashboard._report_tab_view._current_report is not None
        assert dashboard._report_tab_view._current_report.total_glosas > 0

        # Volver al Tab 0 restaura filtros generales y KPIs
        dashboard._tabs.selected_index = 0
        dashboard._on_tab_change(None)
        assert dashboard._filters_bar.visible is True
        assert dashboard._kpi_row.visible is True

    def test_report_tab_standalone_export_with_custom_exporter(self, tmp_path: Path, monkeypatch):
        monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
        mock_page = MagicMock()
        mock_page.overlay = []
        exporter = GlosasReportExporter(output_dir=str(tmp_path))
        offline_service = ExternalGlosasReportService()
        tab_view = GlosasReportTabView(page=mock_page, report_service=offline_service, exporter=exporter)

        tab_view.ensure_loaded(sync=True)
        assert tab_view._current_report is not None

        # Cambiar periodicidad a SEMESTRAL
        tab_view._period_dropdown.value = "SEMESTRAL"
        tab_view._on_periodicity_change(None)
        report = tab_view.load_report_sync()
        assert report.periodicity == "SEMESTRAL"

        xlsx_path = tab_view.exporter.export_to_excel(report)
        pdf_path = tab_view.exporter.export_to_pdf(report)
        assert Path(xlsx_path).exists()
        assert Path(pdf_path).exists()

    def test_search_filter_and_pagination(self, tmp_path: Path, monkeypatch):
        monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
        mock_page = MagicMock()
        mock_page.overlay = []
        exporter = GlosasReportExporter(output_dir=str(tmp_path))

        records = [
            {
                "id_glosa": f"G-{idx:03d}",
                "fecha_glosa": "2026-10-12",
                "numero_factura": f"FC{1000 + idx}",
                "entidad_eps": "SANITAS" if idx % 2 == 0 else "MUTUALSER",
                "codigo_glosa": "TA0201" if idx == 77 else "SO4801",
                "concepto_glosa": "Concepto especial unico" if idx == 77 else f"Detalle #{idx}",
                "estado_glosa": "CONFIRMADA",
                "valor_facturado": 500000.0,
                "valor_glosado": 80000.0,
            }
            for idx in range(120)
        ]

        service = ExternalGlosasReportService(custom_query_fn=lambda d, h, e: records)
        tab_view = GlosasReportTabView(page=mock_page, report_service=service, exporter=exporter)
        tab_view._desde_field.value = "2026-10-01"
        tab_view._hasta_field.value = "2026-10-31"
        report = tab_view.load_report_sync()

        # Cuando SQL está conectado (no preview), el banner amarillo no ocupa espacio
        assert report.is_preview_data is False
        assert tab_view._status_pill.visible is True
        assert tab_view._schema_banner.visible is False

        # Paginación (120 registros / 50 por página = 3 páginas)
        assert tab_view._page_index == 0
        tab_view._go_page(1)
        assert tab_view._page_index == 1
        tab_view._go_page(1)
        assert tab_view._page_index == 2
        tab_view._go_page(1)  # Tope en última página
        assert tab_view._page_index == 2

        # Buscador rápido local reinicia a página 0 y filtra en memoria
        tab_view._search_field.value = "FC1077"
        tab_view._on_search_change(None)
        assert tab_view._page_index == 0
        filtered = tab_view._get_filtered_registros()
        assert len(filtered) == 1
        assert filtered[0]["codigo_glosa"] == "TA0201"

        # Cambiar entre sub-vistas (servicios, centros_costo, motivos, facturadores, conceptos)
        tab_view._search_field.value = ""
        tab_view._search_query = ""
        tab_view._set_subview("servicios")
        assert tab_view._active_subview == "servicios"
        assert len(tab_view._get_filtered_subview_items()) >= 1

        tab_view._set_subview("centros_costo")
        assert tab_view._active_subview == "centros_costo"
        assert len(tab_view._get_filtered_subview_items()) >= 1

        tab_view._set_subview("motivos")
        assert tab_view._active_subview == "motivos"
        assert len(tab_view._get_filtered_subview_items()) >= 1

        tab_view._set_subview("facturadores")
        assert tab_view._active_subview == "facturadores"
        assert len(tab_view._get_filtered_subview_items()) >= 1

        tab_view._set_subview("conceptos")
        assert tab_view._active_subview == "conceptos"
        assert len(tab_view._get_filtered_subview_items()) == 2

        # Filtros locales de tabla (Clasificacion, Estado, Motivo, Clase)
        tab_view._set_subview("detalle")
        tab_view._estado_filter.value = "CONFIRMADA"
        assert len(tab_view._get_filtered_registros()) == 120
        tab_view._motivo_filter.value = "TA"
        assert len(tab_view._get_filtered_registros()) == 1  # Solo id 77 tiene TA0201

        tab_view._clear_table_filters()
        assert len(tab_view._get_filtered_registros()) == 120

        # Probar filtro por clasificacion (Medicamento) en modo offline con los 6 tipos
        tab_offline = GlosasReportTabView(page=mock_page, report_service=ExternalGlosasReportService(), exporter=exporter)
        tab_offline.ensure_loaded(sync=True)
        tab_offline._set_subview("servicios")
        tab_offline._tipo_servicio_filter.value = "Medicamento"
        med_servicios = tab_offline._get_filtered_subview_items()
        assert len(med_servicios) == 2
        assert all(s["tipo_servicio"] == "Medicamento" for s in med_servicios)

        tab_offline._set_subview("motivos")
        tab_offline._motivo_filter.value = "AU"
        assert len(tab_offline._get_filtered_subview_items()) == 1

        tab_offline._set_subview("conceptos")
        tab_offline._clase_concepto_filter.value = "Administrativa"
        assert len(tab_offline._get_filtered_subview_items()) >= 1
        tab_offline._clear_table_filters()
        assert tab_offline._tipo_servicio_filter.value == "TODOS"

        # Cambiar agrupación a plan de beneficios: el select sigue trayendo NITs y nunca planes
        tab_offline._grouping_dropdown.value = "plan"
        rep_plan_offline = tab_offline.load_report_sync()
        assert rep_plan_offline.entity_grouping_mode == "plan"
        nit_opt_keys = [opt.key for opt in tab_offline._entidad_dropdown.options]
        assert "NIT:800251440" in nit_opt_keys
        assert "NIT:806008394" in nit_opt_keys
        assert all("CONTRIBUTIVO" not in str(opt.text) for opt in tab_offline._entidad_dropdown.options)

        tab_view._grouping_dropdown.value = "plan"
        rep_plan = tab_view.load_report_sync()
        assert rep_plan.entity_grouping_mode == "plan"
