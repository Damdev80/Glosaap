"""Respuestas (última confirmada, aceptado acotado) y pendientes por renglón del periodo.

Mismo criterio que el tablero Glosapp. Ejecuta el SQL real del proveedor sobre SQLite
(quitando los hints de SQL Server).
"""
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest

from app.service import dgh_sql_provider as dgh
from app.service.dgh_sql import queries
from app.service.dgh_sql.expressions import _SQL_GLOSAS_PERIODO_CTE

PERIODO = ["2026-10-01", "2026-11-01"]

ESQUEMA = """
CREATE TABLE CRNCXC (OID INT, CXCDOCUME TEXT, GENTERCER INT, GENDETCON INT);
CREATE TABLE GENDETCON (OID INT, GENCONTRA1 INT, GDENOMBRE TEXT);
CREATE TABLE GENCONTRA (OID INT, GENTERCER1 INT, GECNOMENT TEXT);
CREATE TABLE GENTERCER (OID INT, TERNUMDOC TEXT, TERNOMCOM TEXT, TERPRINOM TEXT);
CREATE TABLE CRNRECOBJC (OID INT, CRNCXC INT, CROESTADO INT, CROESTCXC INT, CROFECOBJ TEXT);
CREATE TABLE CRNDOCUME (OID INT, CDTIPDOC INT, CDFECDOC TEXT, CDCONSEC INT);
CREATE TABLE CRNCONOBJ (OID INT, CCOCODIGO TEXT, CCOTIPCON INT);
CREATE TABLE CRNRECOBJD (OID INT, CRNRECOBJC INT, SLNSERPRO INT, CRNCONOBJ INT,
                         CROVALOBJ REAL, CROVALLEV REAL, CTNCENCOS INT);
CREATE TABLE CRNTRAOBJC (OID INT, CROESTADO INT);
CREATE TABLE CRNTRAOBJD (OID INT, CRNTRAOBJC INT, CRNRECOBJD INT, CTDVALOBJ REAL, CTDVALAFENOT REAL);

INSERT INTO GENTERCER VALUES (1, '900', 'EPS UNO', NULL);
INSERT INTO CRNCXC VALUES (1, 'FE1', 1, NULL);
INSERT INTO CRNCONOBJ VALUES (1, '1101', 0), (2, '1203', 0), (3, 'DE01', 1);

-- Documento 10 (5-oct): servicio 5 y 6 con 1101, y un renglón sin servicio.
INSERT INTO CRNRECOBJC VALUES (10, 1, 1, 1, '2026-10-05');
INSERT INTO CRNDOCUME VALUES (10, 1, '2026-10-05', 1);
INSERT INTO CRNRECOBJD VALUES (100, 10, 5, 1, 80000, 0, NULL),
                              (101, 10, 6, 1, 50000, 0, NULL),
                              (102, 10, NULL, 2, 10000, 0, NULL);
-- Documento 11 (20-oct): copia de la glosa del servicio 5 (la que se conserva).
INSERT INTO CRNRECOBJC VALUES (11, 1, 1, 1, '2026-10-20');
INSERT INTO CRNDOCUME VALUES (11, 1, '2026-10-20', 2);
INSERT INTO CRNRECOBJD VALUES (110, 11, 5, 1, 80000, 0, NULL);
-- Documento 12 (15-nov, fuera del periodo): copia del servicio 6; no la elimina.
INSERT INTO CRNRECOBJC VALUES (12, 1, 1, 1, '2026-11-15');
INSERT INTO CRNDOCUME VALUES (12, 1, '2026-11-15', 3);
INSERT INTO CRNRECOBJD VALUES (120, 12, 6, 1, 50000, 0, NULL);
-- Documento 13 (8-oct): devolución, nunca se toca.
INSERT INTO CRNRECOBJC VALUES (13, 1, 1, 0, '2026-10-08');
INSERT INTO CRNDOCUME VALUES (13, 1, '2026-10-08', 4);
INSERT INTO CRNRECOBJD VALUES (130, 13, 5, 3, 7000, 0, NULL), (131, 13, 5, 3, 7000, 0, NULL);

-- Respuestas: servicio 5 respondido en la copia vieja (30.000) y luego en la nueva (20.000).
INSERT INTO CRNTRAOBJC VALUES (900, 1), (901, 1), (902, 1), (903, 3);
INSERT INTO CRNDOCUME VALUES (900, 2, '2026-10-25', 9), (901, 2, '2026-11-02', 9),
                             (902, 2, '2026-10-26', 9), (903, 2, '2026-12-01', 9);
INSERT INTO CRNTRAOBJD VALUES (1, 900, 100, 30000, 0), (2, 901, 110, 20000, 500),
-- Servicio 6: acepta más de lo glosado (se acota) y una respuesta no confirmada (se ignora).
                              (3, 902, 101, 70000, 0), (4, 903, 101, 1, 0);
"""


def _sqlite(sql: str) -> str:
    return sql.replace(" WITH (NOLOCK)", "").replace("ISNULL(", "IFNULL(")


@pytest.fixture
def db():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(ESQUEMA)
        yield conn


def test_respuestas_toman_la_ultima_confirmada_y_acotan_el_aceptado(db):
    sql = _sqlite(queries._build_tramites_entidad_sql(""))
    tramites, items, objetado, aceptado, nota, _lev = db.execute(sql, PERIODO).fetchone()[2:]
    # Renglones 100, 101 y 110 respondidos. 101: 70.000 aceptado se acota a 50.000 y la
    # respuesta no confirmada (903) se ignora. La devolución no entra.
    assert (tramites, items, objetado) == (3, 3, 210000)
    assert aceptado == 30000 + 20000 + 50000
    assert nota == 500


def test_respuestas_varias_por_renglon_cuentan_una_vez(db):
    db.execute("INSERT INTO CRNTRAOBJC VALUES (904, 1)")
    db.execute("INSERT INTO CRNDOCUME VALUES (904, 2, '2026-11-20', 9)")
    db.execute("INSERT INTO CRNTRAOBJD VALUES (5, 904, 100, 5000, 0)")  # corrige la del 100
    tramites, items, objetado, aceptado = db.execute(
        _sqlite(queries._build_tramites_entidad_sql("")), PERIODO).fetchone()[2:6]
    assert (items, objetado) == (3, 210000)
    assert aceptado == 5000 + 20000 + 50000


def test_pendientes_por_renglon_del_periodo(db):
    total = db.execute(_sqlite(queries._build_pendientes_total_sql("")), PERIODO).fetchone()
    # Solo el renglón 102 no tiene respuesta; el 120 es de noviembre y la devolución no entra.
    assert total == (1, 1, 1, 10000)


def test_pendiente_parcial_dentro_de_un_documento(db):
    db.execute("DELETE FROM CRNTRAOBJD WHERE OID = 3")  # el 101 se queda sin respuesta confirmada
    total = db.execute(_sqlite(queries._build_pendientes_total_sql("")), PERIODO).fetchone()
    # El documento 10 tiene un renglón respondido (100) y dos sin respuesta (101 y 102).
    assert total == (1, 1, 2, 60000)


class _Cursor:
    def __init__(self):
        self.queries = []
        self.description = []

    def execute(self, sql, params):
        assert sql.count("?") == len(params)
        self.queries.append((sql, list(params)))

    def fetchone(self):
        return (0, 0, 0, 0, 0)

    def fetchall(self):
        return []


@pytest.fixture
def provider(monkeypatch):
    cursor = _Cursor()
    driver = Mock()
    driver.connect.return_value.cursor.return_value = cursor
    monkeypatch.setattr("app.service.dgh_sql.provider.pyodbc", driver)
    prov = dgh.DghSqlGlosasProvider()
    monkeypatch.setattr(prov, "build_connection_string", lambda: "fake")
    return prov, cursor


def test_respuestas_y_pendientes_usan_el_periodo_de_la_glosa(provider):
    prov, cursor = provider
    prov.fetch_inventario_y_gestion("2026-10-01", "2026-10-31", entidad_filter="NIT:900")
    con_cte = [(q, p) for q, p in cursor.queries if _SQL_GLOSAS_PERIODO_CTE in q]
    assert len(con_cte) == 4  # pendientes (total y listado) + respuestas (centro de costo y entidad)
    for query, params in con_cte:
        assert query.lstrip().startswith("WITH glosas_periodo")
        assert str(params[0]).startswith("2026-10-01") and str(params[1]).startswith("2026-11-01")
        assert params[-1] == "900"
        assert "CDFECCRE" not in query
        assert "CROESTADO IN (1, 3)" not in query
