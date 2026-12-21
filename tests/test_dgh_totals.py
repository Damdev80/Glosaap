"""Consistencia de población, parámetros y totales DGH sin conexión externa."""
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.api.web_reports_api import create_app
from app.service import dgh_sql_provider as dgh
from app.service.glosas_report_exporter import ExternalGlosasReportService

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
    for query in [
        dgh.DGH_GLOSAS_BASE_SQL,
        provider._build_servicios_sql(),
        provider._build_facturadores_sql(),
        provider._build_conceptos_sql(),
        provider._build_centros_costo_sql(),
        provider._build_top_motivos_sql(),
        *recaudo,
    ]:
        assert "JOIN CRNCONOBJ con" in query
        assert "con.CCOTIPCON IN (0, 1)" in query
        assert "con.CCOTIPCON = 0" not in query


def test_mixed_population_uses_sql_case_once_per_item(sql):
    provider, cursor = sql
    provider.fetch_devoluciones(*DATES)
    dev_sql = cursor.queries[-1][0]
    assert "AND con.CCOTIPCON IN (0, 1)" in dev_sql
    assert "AND (con.CCOTIPCON = 1 OR rec.CROESTCXC = 0)" in dev_sql

    # Ejecutar el CASE real del proveedor sobre filas locales, sin replicar la regla en Python.
    case = next(line.strip().rstrip(",") for line in dgh.DGH_GLOSAS_BASE_SQL.splitlines() if "AS TipoObjecion" in line)
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"""
            WITH con(id, CCOTIPCON, valor_glosado) AS (VALUES (1,0,20), (2,1,50), (3,0,90)),
                 rec(id, CROESTCXC) AS (VALUES (1,0), (2,1), (3,1))
            SELECT con.id AS id_glosa, valor_glosado, {case}
            FROM con JOIN rec ON con.id = rec.id
        """).fetchall()
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: [dict(row) for row in rows])
    client = TestClient(create_app(report_service=service))
    result = client.get("/api/v1/glosas/report").json()
    kpis = result["kpis"]
    assert kpis["cantidad_glosas_netas"] == 1
    assert kpis["cantidad_devoluciones"] == 2
    assert kpis["valor_glosas"] == 90
    assert kpis["valor_devoluciones"] == 70
    assert kpis["valor_glosas"] + kpis["valor_devoluciones"] == kpis["valor_total_glosado"] == 160
    for name in ("resumen_por_servicio", "resumen_por_facturador", "resumen_top_conceptos",
                 "resumen_por_centro_costo", "resumen_top_motivos"):
        assert sum(row["total_valor_glosado"] for row in result[name]) == 160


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
