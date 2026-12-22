"""Consistencia de población, parámetros y totales DGH sin conexión externa."""
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import openpyxl
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.api.web_reports_api import _enrich_and_collect_filters, create_app
from app.service import dgh_sql_provider as dgh
from app.service.dgh_sql.expressions import _SQL_ES_DEVOLUCION, _SQL_ES_GLOSA
from app.service.glosas_report_exporter import ExternalGlosasReportService, GlosasReportExporter

DATES = ("2026-10-01", "2026-10-31")


class Cursor:
    def __init__(self):
        self.queries = []
        self.conc = [(i, DATES[0], f"F{i}", "123", "EPS", 100, 30, 60, 10) for i in range(350)]

    def execute(self, sql, params):
        assert sql.count("?") == len(params)
        self.queries.append((sql, params))
        self.sql = sql

    def fetchone(self):
        if "FROM CRNCONCILC" in self.sql:
            assert "TOP" not in self.sql
            assert "COUNT(*)" in self.sql
            for column in ("CCOVALSOP", "CCOVALACE", "CCOVALCON", "CCOVALPEN"):
                assert f"SUM(ISNULL(conc.{column}, 0))" in self.sql
            return (len(self.conc), *(sum(r[i] for r in self.conc) for i in range(5, 9)))
        return (0, 0, 0, 0)

    def fetchall(self):
        if "FROM CRNCONCILC" in self.sql:
            assert "TOP 100" in self.sql
            return self.conc[:100]
        return []


@pytest.fixture
def sql(monkeypatch):
    cursor = Cursor()
    driver = Mock()
    driver.connect.return_value.cursor.return_value = cursor
    monkeypatch.setattr("app.service.dgh_sql.provider.pyodbc", driver)
    provider = dgh.DghSqlGlosasProvider()
    monkeypatch.setattr(provider, "build_connection_string", lambda: "fake")
    return provider, cursor


def test_population_and_recaudo_subqueries(sql):
    provider, cursor = sql
    provider.fetch_recaudo_y_reincidencia(*DATES)
    recaudo = [query.split(") obj")[0] for query, _ in cursor.queries if ") obj" in query]
    assert len(recaudo) == 2
    for query in [dgh.DGH_GLOSAS_BASE_SQL, *recaudo]:
        assert "JOIN CRNCONOBJ con" in query
        assert "con.CCOTIPCON IN (0, 1)" in query
        assert "con.CCOTIPCON = 0" not in query
        assert _SQL_ES_GLOSA not in query.split("WHERE", 1)[1]


def test_reincidencia_excludes_returns_before_counting(sql):
    provider, cursor = sql
    provider.fetch_recaudo_y_reincidencia(*DATES)
    query, params = cursor.queries[-1]
    where = query.split("WHERE", 1)[1].split("GROUP BY", 1)[0]
    assert f"AND {_SQL_ES_GLOSA}" in where
    # Una glosa más dos devoluciones de la misma causal no generan reincidencia.
    with closing(sqlite3.connect(":memory:")) as db:
        assert db.execute(f"""
            WITH rec(CROESTADO, CROFECOBJ, CROESTCXC, CCOTIPCON) AS (
                VALUES (1, ?, NULL, 0), (1, ?, 0, 0), (1, ?, 1, 1)
            )
            SELECT COUNT(*) FROM rec JOIN rec con ON rec.CROESTCXC IS con.CROESTCXC
            WHERE {where} HAVING COUNT(*) >= 2
        """, [params[0]] * 3 + params).fetchall() == []


def test_recaudo_separates_returns_without_losing_invoices(sql):
    provider, cursor = sql
    cursor.fetchall = Mock(side_effect=[
        [("1", "MIXTA", 1, 100, 20, 60, 30, 25, 10, 5, 15),
         ("2", "DEVUELTA", 1, 200, 0, 200, 0, 0, 0, 0, 80)],
        [], [],
    ])
    client = TestClient(create_app(sql_provider=provider, compromisos_store=Mock(list_compromisos=lambda: [])))
    response = client.get("/api/v1/glosas/recaudo-reincidencia", params={"fecha_desde": DATES[0], "fecha_hasta": DATES[1]})
    assert response.status_code == 200
    query = " ".join(cursor.queries[0][0].split())
    assert f"SUM(CASE WHEN {_SQL_ES_GLOSA} THEN det.CROVALOBJ ELSE 0 END) AS ValorGlosado" in query
    assert f"SUM(CASE WHEN {_SQL_ES_DEVOLUCION} THEN det.CROVALOBJ ELSE 0 END) AS ValorDevuelto" in query
    assert "SUM(ISNULL(obj.ValorDevuelto, 0)) AS ValorDevuelto" in query
    recaudo = response.json()["recaudo"]
    assert [(r["valor_glosado"], r["valor_devuelto"]) for r in recaudo["por_entidad"]] == [(20, 15), (0, 80)]
    assert recaudo["resumen"] == {
        "total_facturas": 2, "valor_facturado": 300, "valor_glosado": 20, "valor_devuelto": 95,
        "saldo_actual": 260, "abonos_totales": 30, "recaudo_caja_periodo": 25, "traslados_pagos": 10,
        "notas_credito": 5, "recaudo_efectivo": 40, "tasa_recaudo_pct": 13.33,
    }


def test_only_breakdowns_filter_out_returns(sql):
    provider, cursor = sql
    for query in [
        provider._build_servicios_sql(),
        provider._build_facturadores_sql(),
        provider._build_conceptos_sql(),
        provider._build_centros_costo_sql(),
        provider._build_top_motivos_sql(),
    ]:
        where = query.split("WHERE", 1)[1].split("GROUP BY", 1)[0]
        assert "con.CCOTIPCON IN (0, 1)" in where
        assert f"AND {_SQL_ES_GLOSA}" in where

    provider.fetch_devoluciones(*DATES)
    dev_sql = cursor.queries[-1][0]
    assert "AND con.CCOTIPCON IN (0, 1)" in dev_sql
    assert f"AND {_SQL_ES_DEVOLUCION}" in dev_sql
    assert f"CASE WHEN {_SQL_ES_DEVOLUCION}" in dgh.DGH_GLOSAS_BASE_SQL
    with closing(sqlite3.connect(":memory:")) as db:
        result = db.execute(f"""
            WITH con(CCOTIPCON) AS (VALUES (0), (1)),
                 rec(CROESTCXC) AS (VALUES (NULL), (0), (1))
            SELECT CCOTIPCON, CROESTCXC, {_SQL_ES_GLOSA}, {_SQL_ES_DEVOLUCION}
            FROM con CROSS JOIN rec
        """)
        assert set(result) == {
            (0, None, 1, 0), (0, 0, 0, 1), (0, 1, 1, 0),
            (1, None, 0, 1), (1, 0, 0, 1), (1, 1, 0, 1),
        }


@pytest.fixture
def mixed_records():
    # Ejecutar el CASE real del proveedor sobre filas locales, sin replicar la regla en Python.
    case = next(line.strip().rstrip(",") for line in dgh.DGH_GLOSAS_BASE_SQL.splitlines() if "AS TipoObjecion" in line)
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"""
            WITH con(id, CCOTIPCON, valor_glosado) AS (VALUES (1,0,20000), (2,1,50000), (3,0,9000)),
                 rec(id, CROESTCXC) AS (VALUES (1,0), (2,1), (3,1))
            SELECT con.id AS id_glosa, valor_glosado, {case}
            FROM con JOIN rec ON con.id = rec.id ORDER BY con.id
        """).fetchall()
    dev = {
        "fecha_glosa": "2026-10-02", "entidad_eps": "EPS DEVUELTA", "estado_glosa": "DEVUELTA",
        "servicio_glosado": "SIN SERVICIO ASOCIADO", "tipo_servicio": "Servicio",
        "valor_facturado": 80000, "usuario_auditor": "AUDITOR DEV", "centro_costo": "UCI",
    }
    return [
        {**dev, **rows[0], "numero_factura": "D1", "codigo_glosa": "AU01"},
        {**dev, **rows[1], "numero_factura": "D2", "codigo_glosa": "DE01"},
        {
            **rows[2], "numero_factura": "G1", "fecha_glosa": "2026-10-03",
            "codigo_glosa": "TA01", "valor_facturado": 45000, "entidad_eps": "EPS GLOSA",
            "servicio_glosado": "CONSULTA", "tipo_servicio": "Consulta", "centro_costo": "UCI",
        },
    ]


def test_mixed_population_uses_sql_case_once_per_item(mixed_records):
    def query(records):
        service = ExternalGlosasReportService(custom_query_fn=lambda *_: records)
        client = TestClient(create_app(report_service=service))
        return client.get("/api/v1/glosas/report", params={"fecha_desde": DATES[0], "fecha_hasta": DATES[1]}).json()

    result = query(mixed_records)
    kpis = result["kpis"]
    assert kpis["cantidad_glosas_netas"] == kpis["total_glosas"] == kpis["total_facturas"] == 1
    assert kpis["cantidad_devoluciones"] == 2
    assert kpis["valor_glosas"] == kpis["valor_total_glosado"] == kpis["promedio_por_glosa"] == 9000
    assert kpis["valor_total_facturado"] == 45000
    assert kpis["porcentaje_glosado"] == 20
    assert kpis["valor_devoluciones"] == 70000
    assert kpis["valor_total_objetado"] == 79000
    assert result["registros_page"]["total_records"] == 1
    assert result["available_filters"]["tipos_objecion"] == ["Glosa"]
    center, = result["resumen_por_centro_costo"]
    assert center["serie_mensual"] == [{"mes": "2026-10", "valor": 9000}]
    assert center["top_facturas"] == [{"numero_factura": "G1", "valor": 9000}]
    # El selector global incluye también las EPS con solo devoluciones.
    only_glosas = query(mixed_records[2:])
    for key in only_glosas.keys() - {"meta", "kpis", "entidades_catalogo_nit"}:
        assert result[key] == only_glosas[key], key
    for key in ("cantidad_vencidas", "cantidad_por_vencer", "valor_en_riesgo_vencimiento"):
        assert kpis[key] == only_glosas["kpis"][key]


def test_builder_and_api_share_return_classification():
    records = [
        {"TipoObjecion": " Devolución ", "valor_glosado": 10},
        {"tipo_objecion": "DEVOLUCION", "valor_glosado": 20},
        {"tipo_objecion": "  ", "motivo_general_codigo": "DE", "valor_glosado": 30},
        {"TipoObjecion": "Glosa", "motivo_general_codigo": "DE", "valor_glosado": 40},
    ]
    report = ExternalGlosasReportService().build_report_from_records(records, "MENSUAL", *DATES)
    assert (report.cantidad_devoluciones, report.valor_devoluciones, report.valor_total_glosado) == (3, 60, 40)
    enriched, filters = _enrich_and_collect_filters(records)
    assert [r["valor_glosado"] for r in enriched] == [40]
    assert [r["motivo_general_codigo"] for r in report.registros] == ["DE"]
    assert [m["codigo"] for m in filters["motivos_general"]] == ["DE"]


def test_global_catalog_includes_eps_with_only_returns(mixed_records):
    records = [{**r, "nit_entidad": "1" if r["TipoObjecion"] == "Glosa" else "2"} for r in mixed_records]
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: records)
    client = TestClient(create_app(report_service=service))
    params = {"fecha_desde": DATES[0], "fecha_hasta": DATES[1], "group_by_entity": "plan"}
    data = client.get("/api/v1/glosas/report", params=params).json()
    catalog = {e["filter_key"]: e["cantidad_glosas"] for e in data["entidades_catalogo_nit"]}
    assert catalog == {"NIT:1": 1, "NIT:2": 0}
    assert [e["nit"] for e in data["resumen_por_entidad"]] == ["1"]
    selected = client.get("/api/v1/glosas/report", params={**params, "entidad_filter": "NIT:2"}).json()
    assert selected["registros_page"]["items"] == []
    assert selected["kpis"]["valor_devoluciones"] == 70000


def test_monthly_differences_include_empty_months_and_returns_across_years():
    records = [
        {"fecha_glosa": "2026-11-02", "numero_factura": "G1", "valor_glosado": 50},
        {"fecha_glosa": "2026-12-05", "tipo_objecion": "Devolucion", "valor_glosado": 200},
        {"fecha_glosa": "2027-01-12", "numero_factura": "G2", "valor_glosado": 80},
    ]
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: records)
    client = TestClient(create_app(report_service=service))
    params = {"fecha_desde": "2026-10-15", "fecha_hasta": "2027-02-03"}
    data = client.get("/api/v1/glosas/report", params=params).json()
    rows = data["diferencias_mensuales"]
    assert [r["mes"] for r in rows] == ["2026-10", "2026-11", "2026-12", "2027-01", "2027-02"]
    assert [r["total_valor_glosado"] for r in rows] == [0, 50, 0, 80, 0]
    assert [r["dif_valor_glosado"] for r in rows] == [None, 50, -50, 80, -80]
    assert [r["variacion_valor_pct"] for r in rows] == [None, None, -100, None, -100]
    assert rows[2]["cantidad_glosas"] == rows[2]["facturas_afectadas"] == 0
    assert rows[3]["dif_glosas"] == rows[3]["dif_facturas"] == 1
    assert data["diferencias_mensuales_resumen"]["total_meses"] == 5


def test_only_returns_after_entity_and_date_filters(mixed_records):
    records = [*mixed_records, {**mixed_records[0], "fecha_glosa": "2026-09-30"}]
    report = ExternalGlosasReportService().build_report_from_records(
        records, "MENSUAL", *DATES, entidad_filter="EPS DEVUELTA",
    )
    assert report.cantidad_devoluciones == 2
    assert report.valor_total_objetado == report.valor_devoluciones == 70000
    assert report.total_glosas == report.total_facturas == report.valor_total_glosado == 0
    assert report.porcentaje_glosado == report.promedio_por_glosa == report.valor_total_facturado == 0
    assert report.registros == report.resumen_por_servicio == report.resumen_por_entidad == []


def test_shared_invoice_keeps_glosa_without_service_and_counts_billing_once():
    invoice = {"numero_factura": "F1", "valor_facturado": 1000, "fecha_glosa": DATES[0]}
    records = [
        {**invoice, "codigo_glosa": "TA01", "valor_glosado": 40},
        {**invoice, "codigo_glosa": "SO01", "valor_glosado": 60, "servicio_glosado": "CONSULTA"},
        {**invoice, "codigo_glosa": "DE01", "valor_glosado": 500},
    ]
    report = ExternalGlosasReportService().build_report_from_records(records, "MENSUAL", *DATES)
    assert report.total_facturas == 1
    assert report.valor_total_facturado == 1000
    assert report.total_glosas == 2
    assert report.porcentaje_glosado == 10
    assert report.promedio_por_glosa == 50
    assert report.valor_devoluciones == 500
    assert report.valor_total_objetado == 600
    assert {row["servicio_glosado"]: row["total_valor_glosado"] for row in report.resumen_por_servicio} == {
        "SIN SERVICIO ASOCIADO": 40, "CONSULTA": 60,
    }


def test_mixed_export_shows_three_amounts_and_only_glosa_rows(tmp_path, mixed_records):
    report = ExternalGlosasReportService().build_report_from_records(mixed_records, "MENSUAL", *DATES)
    exporter = GlosasReportExporter(output_dir=str(tmp_path))
    amounts = {"Total objetado": 79000, "Glosas": 9000, "Devoluciones": 70000}
    with closing(openpyxl.load_workbook(exporter.export_to_excel(report), data_only=True)) as wb:
        summary = wb["Resumen del Informe"]
        values = {header.value: value.value for header, value in zip(summary[7], summary[8], strict=True)}
        assert amounts.items() <= values.items()
        assert wb["Detalle de Glosas"].max_row == 2
        assert wb["Detalle de Glosas"]["E2"].value == "G1"
        for sheet in wb:
            for row in sheet.values:
                assert "SIN SERVICIO ASOCIADO" not in row
                assert "EPS DEVUELTA" not in row
    reader = PdfReader(exporter.export_to_pdf(report))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "SIN SERVICIO ASOCIADO" not in text
    assert "EPS DEVUELTA" not in text
    assert "EPS GLOSA" in text
    for label, amount in amounts.items():
        assert f"{label}\n${amount:,}".replace(",", ".") in text


def test_conciliaciones_summary_not_limited_to_detail(sql):
    provider, cursor = sql
    result = provider.fetch_inventario_y_gestion(*DATES, entidad_filter="EPS")["conciliaciones"]
    assert len(result["detalle"]) == 100
    assert result["resumen"] == {
        "total_conciliaciones": 350,
        "valor_soportado": 35000,
        "valor_aceptado": 10500,
        "valor_conciliado": 21000,
        "valor_pendiente": 3500,
        "efectividad_conciliacion_pct": 60.0,
    }
    queries = [(q.split("FROM CRNCONCILC")[1].split("ORDER BY")[0].strip(), args)
               for q, args in cursor.queries if "FROM CRNCONCILC" in q]
    assert len(queries) == 2
    assert queries[0] == queries[1]


@pytest.mark.parametrize(("entity", "mode", "params"), [
    ("EPS", "entidad", ["%EPS%"] * 3),
    ("NIT:123", "entidad", ["123"]),
    ("Plan A", "plan", ["%Plan A%"]),
])
def test_cartera_conciliaciones_recaudo_entity_filter(sql, entity, mode, params):
    provider, cursor = sql
    provider.fetch_inventario_y_gestion(*DATES, entity, mode)
    provider.fetch_recaudo_y_reincidencia(*DATES, entity, mode)
    queries = [(q, args) for q, args in cursor.queries
               if any(token in q for token in ("cxc.CXCESTCAR IN", "FROM CRNCONCILC", ") obj"))]
    assert len(queries) == 5
    for query, args in queries:
        assert dgh._SQL_ENTIDAD_TRAIL_JOINS in query
        assert args[-len(params):] == params
        if entity.startswith("NIT:"):
            assert f"{dgh._SQL_NIT_EXPR} = ?" in query
            assert "LIKE ?" not in query
        else:
            assert query.count("LIKE ?") == len(params)
            assert f"{dgh._SQL_PLAN_EXPR} LIKE ?" in query
        if "AS NitEntidad" in query:
            assert f"{dgh._SQL_NIT_EXPR} AS NitEntidad" in query
            assert f"{dgh._SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad" in query
        if "AS ValorGlosado" in query:
            group = query.rsplit("GROUP BY", 1)[1]
            assert dgh._SQL_NIT_EXPR in group
            assert dgh._SQL_ENTIDAD_NOMBRE_EXPR in group
