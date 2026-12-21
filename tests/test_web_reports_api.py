"""Pruebas unitarias e integracion para el backend FastAPI del Portal Web."""
from __future__ import annotations

import io
from datetime import date
from unittest.mock import Mock

import openpyxl
import pytest
import requests
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.api.cache import TTLCache
from app.api.web_reports_api import create_app
from app.service.compromisos_store import CompromisosStore
from app.service.dgh_sql import DghSqlGlosasProvider
from app.service.glosapp_api_client import GlosappApiClient
from app.service.glosas_report_exporter import (
    ExternalGlosasReportService,
    ExternalTableSchema,
    GlosasReportExporter,
    calcular_vencimiento_glosa,
    classify_categoria_causal,
)


def _sample_records():
    return [
        {
            "id_glosa": "GL-1001",
            "referencia_glosa_eps": "REF-9001",
            "fecha_glosa": "2026-10-18",
            "fecha_factura": "2026-10-10",
            "fecha_servicio": "2026-10-28",
            "fecha_registro_glosa": "2026-11-19",
            "dias_factura_glosa": 19,
            "numero_factura": "FAC-5001",
            "nit_entidad": "890102030",
            "entidad_eps": "MUTUALSER EPS",
            "plan_beneficios": "SUBSIDIADO",
            "codigo_glosa": "TA0201",
            "concepto_glosa": "DIFERENCIA EN TARIFA",
            "valor_facturado": 500000.0,
            "valor_glosado": 120000.0,
            "estado_glosa": "Confirmado",
            "usuario_auditor": "AUDITOR1",
            "codigo_servicio": "MED001",
            "tipo_servicio": "Medicamento",
            "servicio_glosado": "ACETAMINOFEN 500MG",
            "codigo_cum": "1998877-1",
            "codigo_ium": "1A2B3C",
            "codigo_centro_costo": "CC01",
            "centro_costo": "URGENCIAS",
            "observacion_general": "Soporte tarifario",
        },
        {
            "id_glosa": "GL-1002",
            "referencia_glosa_eps": "REF-9002",
            "fecha_glosa": "2026-11-20",
            "fecha_factura": "2026-11-01",
            "fecha_servicio": "2026-10-29",
            "fecha_registro_glosa": "2026-11-21",
            "dias_factura_glosa": 19,
            "numero_factura": "FAC-5002",
            "nit_entidad": "900222333",
            "entidad_eps": "COOSALUD EPS",
            "plan_beneficios": "CONTRIBUTIVO",
            "codigo_glosa": "AU0101",
            "concepto_glosa": "FALTA AUTORIZACION",
            "valor_facturado": 800000.0,
            "valor_glosado": 300000.0,
            "estado_glosa": "En Respuesta",
            "usuario_auditor": "AUDITOR2",
            "codigo_servicio": "890201",
            "tipo_servicio": "Consulta",
            "servicio_glosado": "CONSULTA ESPECIALISTA",
            "codigo_cum": "",
            "codigo_ium": "",
            "codigo_centro_costo": "CC02",
            "centro_costo": "CONSULTA EXTERNA",
            "observacion_general": "Sin autorizacion vigente",
        },
    ]


class _FakeSqlProvider:
    def __init__(self):
        self.calls: list[tuple] = []

    def test_connection(self):
        return {
            "ok": True,
            "message": "Conexion exitosa a DGEMPRES91",
            "database": "DGEMPRES91",
            "latest_date": "2026-11-21",
            "secret_password": "NO_DEBE_EXPONERSE",
        }


class _FakeMercurioClient:
    def __init__(self, online: bool = True):
        self.online = online

    def check_health(self):
        if not self.online:
            return {"ok": False, "status_code": 0, "error": "Connection refused"}
        return {"ok": True, "status_code": 200, "data": {"status": "ok"}, "error": None}

    def get_eps(self, **_kwargs):
        return [{"codigo": "MUTUALSER", "nombre": "Mutualser EPS"}]

    def get_lotes(self, limit=200, desde=None, codigo_eps=None, **_kwargs):
        return {
            "total": 1,
            "items": [
                {
                    "id_lote": 42,
                    "fecha_ingesta": "2026-11-21T10:30:00",
                    "codigo_eps": codigo_eps or "MUTUALSER",
                    "origen": "CORREO",
                    "total_facturas": 12,
                    "valor_total_objetado": 420000.0,
                    "valor_total_facturado": 1300000.0,
                    "tasa_homologacion_pct": 95.5,
                    "nombre_archivo_objeciones": "glosas_42.xlsx",
                }
            ],
        }

    def get_metricas_resumen(self, desde=None, **_kwargs):
        return [
            {
                "modulo": "PROCESADOR",
                "fase_operacion": "HOMOLOGACION",
                "total_ejecuciones": 8,
                "duracion_promedio_seg": 1.45,
                "items_procesados": 320,
                "tasa_exito_pct": 100.0,
            }
        ]


def _build_test_client(mercurio_online: bool = True) -> TestClient:
    records = _sample_records()

    def _custom_query(f_desde, f_hasta, entidad_filter=None, group_by_entity="entidad"):
        if entidad_filter:
            return [r for r in records if entidad_filter in (r["entidad_eps"], f"NIT:{r['nit_entidad']}")]
        return list(records)

    _custom_query.supports_entity_grouping = True  # type: ignore[attr-defined]
    schema = ExternalTableSchema(database_name="DGEMPRES91", table_name="CRNRECOBJC")
    report_service = ExternalGlosasReportService(schema=schema, custom_query_fn=_custom_query)
    api_app = create_app(
        report_service=report_service,
        sql_provider=_FakeSqlProvider(),
        exporter=GlosasReportExporter(),
        mercurio_client=_FakeMercurioClient(online=mercurio_online),
    )
    return TestClient(api_app)


def test_health_endpoint_does_not_leak_secrets():
    client = _build_test_client(mercurio_online=True)
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert payload["sql"]["ok"] is True
    assert payload["sql"]["database"] == "DGEMPRES91"
    assert "secret_password" not in payload["sql"]
    assert payload["mercurio"]["ok"] is True


def test_report_endpoint_returns_req3_breakdowns_filters_and_pagination():
    client = _build_test_client()
    params = {"periodicity": "PERSONALIZADO", "fecha_desde": "2026-10-01", "fecha_hasta": "2026-11-30"}
    resp = client.get("/api/v1/glosas/report", params={**params, "page": 1, "page_size": 50})
    assert resp.status_code == 200
    data = resp.json()

    assert data["kpis"]["total_glosas"] == 2
    assert data["kpis"]["valor_total_glosado"] == 420000.0
    assert len(data["entidades_catalogo_nit"]) == 2
    assert len(data["resumen_por_centro_costo"]) == 2
    assert len(data["resumen_top_motivos"]) == 2
    assert any(s["codigo_cum"] == "1998877-1" for s in data["resumen_por_servicio"])
    assert data["registros_page"]["total_records"] == 2
    assert data["registros_page"]["items"][0]["motivo_general_codigo"] in {"TA", "AU"}

    # Validar tabla de diferencias mensuales (2026-10 vs 2026-11)
    assert data["diferencias_mensuales_resumen"]["total_meses"] == 2
    assert data["diferencias_mensuales_resumen"]["es_multimes"] is True
    oct_row, nov_row = data["diferencias_mensuales"]
    assert oct_row["mes"] == "2026-10"
    assert oct_row["dif_valor_glosado"] is None
    assert nov_row["mes"] == "2026-11"
    assert nov_row["dif_valor_glosado"] == 180000.0
    assert nov_row["variacion_valor_pct"] == 150.0

    # Validar drill-down de conceptos y entidades dentro de centros de costo
    cc_first = data["resumen_por_centro_costo"][0]
    assert len(cc_first["conceptos"]) >= 1
    assert len(cc_first["entidades"]) >= 1
    assert cc_first["conceptos"][0]["entidades"][0]["total_valor_glosado"] > 0

    # Filtro por tipo_servicio=Medicamento
    filtered = client.get(
        "/api/v1/glosas/report",
        params={**params, "tipo_servicio": "Medicamento"},
    )
    assert filtered.status_code == 200
    f_data = filtered.json()
    assert f_data["registros_page"]["total_filtered"] == 1
    assert f_data["registros_page"]["items"][0]["numero_factura"] == "FAC-5001"


def test_export_excel_and_pdf_endpoints():
    client = _build_test_client()

    xlsx_resp = client.get("/api/v1/glosas/export/excel", params={"periodicity": "SEMANAL"})
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml.sheet" in xlsx_resp.headers["content-type"]
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.content))
    assert "Resumen del Informe" in wb.sheetnames
    assert "Por Centro de Costos" in wb.sheetnames
    assert "Top Motivos" in wb.sheetnames
    assert "Glosas por Servicio" in wb.sheetnames

    pdf_resp = client.get("/api/v1/glosas/export/pdf", params={"periodicity": "SEMANAL"})
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")


def test_analytics_overview_online_and_offline():
    online_client = _build_test_client(mercurio_online=True)
    ok_resp = online_client.get("/api/v1/analytics/overview", params={"days": "30"})
    assert ok_resp.status_code == 200
    ok_data = ok_resp.json()
    assert ok_data["connected"] is True
    assert ok_data["kpis"]["total_lotes"] == 1
    assert len(ok_data["lotes"]) == 1
    assert len(ok_data["metricas"]) == 1

    offline_client = _build_test_client(mercurio_online=False)
    off_resp = offline_client.get("/api/v1/analytics/overview")
    assert off_resp.status_code == 503
    assert off_resp.json()["detail"]["code"] == "SQL_UNAVAILABLE"


def test_analytics_lotes_failure_is_not_cached_as_empty_success():
    mercurio = GlosappApiClient(base_url="https://example.invalid", api_key="test")
    mercurio.check_health = Mock(return_value={"ok": True})
    mercurio.get_eps = mercurio.get_metricas_resumen = Mock(return_value=[])
    empty = Mock(status_code=200)
    empty.json.return_value = {"items": [], "total": 0}
    mercurio._session.get = Mock(side_effect=[Mock(status_code=502), requests.Timeout(), empty])
    client = TestClient(create_app(mercurio_client=mercurio, cache=TTLCache(ttl=60)))
    url = "/api/v1/analytics/overview"
    for _ in range(2):
        response = client.get(url)
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "SQL_UNAVAILABLE"
        assert response.headers["X-Cache"] == "MISS"
    recovered = client.get(url)
    assert recovered.status_code == 200
    assert recovered.json()["kpis"]["total_lotes"] == 0
    assert recovered.headers["X-Cache"] == "MISS"
    assert client.get(url).headers["X-Cache"] == "HIT"


@pytest.mark.parametrize("failing", ["/eps", "/metricas/resumen"])
def test_analytics_eps_or_metricas_failure_is_503_and_not_cached(failing):
    mercurio = GlosappApiClient(base_url="https://example.invalid", api_key="test")
    mercurio.check_health = Mock(return_value={"ok": True})
    lotes_ok = Mock(status_code=200)
    lotes_ok.json.return_value = {"items": [], "total": 0}
    list_ok = Mock(status_code=200)
    list_ok.json.return_value = []

    def fake_get(url, **_kwargs):
        if url.endswith(failing):
            return Mock(status_code=502, text="bad gateway")
        return lotes_ok if url.endswith("/lotes") else list_ok

    mercurio._session.get = Mock(side_effect=fake_get)
    client = TestClient(create_app(mercurio_client=mercurio, cache=TTLCache(ttl=60)))
    url = "/api/v1/analytics/overview"
    for _ in range(2):
        response = client.get(url)
        assert response.status_code == 503
        assert response.headers["X-Cache"] == "MISS"


def test_analytics_cache_key_changes_with_mercurio_source():
    mercurio = _FakeMercurioClient(online=True)
    mercurio.source_version = object()
    client = TestClient(create_app(mercurio_client=mercurio, cache=TTLCache(ttl=60)))
    url = "/api/v1/analytics/overview"
    assert client.get(url).headers["X-Cache"] == "MISS"
    assert client.get(url).headers["X-Cache"] == "HIT"
    mercurio.source_version = object()  # p. ej. update_credentials con otra URL
    assert client.get(url).headers["X-Cache"] == "MISS"


def test_mercurio_client_update_credentials_changes_source_version():
    mercurio = GlosappApiClient(base_url="https://a.invalid", api_key="k")
    before = mercurio.source_version
    mercurio.update_credentials(base_url="https://b.invalid")
    assert mercurio.source_version is not before


def test_fase1_colombian_business_days_and_causal_category():
    assert classify_categoria_causal("CL") == "Asistencial"
    assert classify_categoria_causal("ta") == "Contractual"
    assert classify_categoria_causal("CO") == "Contractual"
    assert classify_categoria_causal("FA") == "Administrativa"
    assert classify_categoria_causal("DE") == "Administrativa"

    # 2026-12-07 (lunes) -> 2026-12-08 es festivo (Inmaculada Concepcion),
    # 2026-12-25 es festivo (Navidad). 15 dias habiles desde 2026-12-07
    # cae el 2026-12-30.
    v_al_dia = calcular_vencimiento_glosa("2026-12-07", hoy=date(2026, 12, 14))
    assert v_al_dia["fecha_vencimiento"] == "2026-12-30"
    assert v_al_dia["semaforo_termino"] == "AL_DIA"
    assert v_al_dia["dias_habiles_restantes"] > 3

    v_prox = calcular_vencimiento_glosa("2026-12-07", hoy=date(2026, 12, 28))
    assert v_prox["semaforo_termino"] == "PROXIMA_A_VENCER"
    assert 0 <= v_prox["dias_habiles_restantes"] <= 3

    v_vencida = calcular_vencimiento_glosa("2026-12-07", hoy=date(2027, 1, 5))
    assert v_vencida["semaforo_termino"] == "VENCIDA"
    assert v_vencida["dias_habiles_restantes"] < 0


def test_report_excludes_devoluciones_from_detail_filters_and_semaforo():
    records = _sample_records()
    records.append(
        {
            "id_glosa": "DEV-2001",
            "referencia_glosa_eps": "REF-DEV-1",
            "fecha_glosa": "2026-10-01",
            "fecha_factura": "2026-09-25",
            "fecha_servicio": "2026-10-01",
            "fecha_registro_glosa": "2026-10-02",
            "dias_factura_glosa": 6,
            "numero_factura": "FAC-9999",
            "nit_entidad": "890102030",
            "entidad_eps": "MUTUALSER EPS",
            "plan_beneficios": "SUBSIDIADO",
            "codigo_glosa": "DE0101",
            "concepto_glosa": "DEVOLUCION POR SOPORTES",
            "valor_facturado": 900000.0,
            "valor_glosado": 900000.0,
            "estado_glosa": "Confirmado",
            "tipo_objecion": "Devolucion",
            "estado_cxc": "Factura Devuelta",
            "usuario_auditor": "AUDITOR2",
            "codigo_servicio": "SER001",
            "tipo_servicio": "Procedimiento",
            "servicio_glosado": "CIRUGIA GENERAL",
            "codigo_cum": "",
            "codigo_ium": "",
            "codigo_centro_costo": "CC02",
            "centro_costo": "CIRUGIA",
            "observacion_general": "Factura devuelta",
        }
    )

    def _custom_query(f_desde, f_hasta, entidad_filter=None, group_by_entity="entidad"):
        return list(records)

    _custom_query.supports_entity_grouping = True  # type: ignore[attr-defined]
    service = ExternalGlosasReportService(
        schema=ExternalTableSchema(database_name="DGEMPRES91", table_name="CRNRECOBJC"),
        custom_query_fn=_custom_query,
    )
    app = create_app(
        report_service=service,
        sql_provider=_FakeSqlProvider(),
        exporter=GlosasReportExporter(),
        mercurio_client=_FakeMercurioClient(online=True),
    )
    client = TestClient(app)

    params = {"fecha_desde": "2026-10-01", "fecha_hasta": "2026-11-30"}
    resp = client.get("/api/v1/glosas/report", params=params)
    assert resp.status_code == 200
    data = resp.json()

    assert data["kpis"]["cantidad_devoluciones"] == 1
    assert data["kpis"]["valor_devoluciones"] == 900000.0
    assert data["kpis"]["cantidad_glosas_netas"] == 2
    assert data["available_filters"]["tipos_objecion"] == ["Glosa"]
    assert "VENCIDA" in data["available_filters"]["semaforos_termino"]
    assert data["registros_page"]["total_records"] == 2
    assert data["kpis"]["valor_total_objetado"] == 1320000
    assert data["kpis"]["valor_total_facturado"] == 1300000
    assert data["kpis"]["valor_en_riesgo_vencimiento"] <= 420000
    assert all(item["tipo_objecion"] == "Glosa" for item in data["registros_page"]["items"])

    # Filtrar solo Devolucion
    dev_resp = client.get(
        "/api/v1/glosas/report",
        params={**params, "tipo_objecion": "Devolucion"},
    )
    assert dev_resp.status_code == 200
    dev_data = dev_resp.json()
    assert dev_data["registros_page"]["total_filtered"] == 0
    assert dev_data["registros_page"]["items"] == []
    assert dev_data["kpis"] == data["kpis"]


def test_fase2_inventario_gestion_endpoint(tmp_path):
    records = _sample_records()

    class _FakeSqlFase2(_FakeSqlProvider):
        def fetch_inventario_y_gestion(self, fecha_desde, fecha_hasta, entidad_filter=None, group_by_entity="entidad"):
            return {
                "fecha_desde": str(fecha_desde),
                "fecha_hasta": str(fecha_hasta),
                "inventario_pendiente": {
                    "resumen": {
                        "total_recepciones_pendientes": 1,
                        "total_facturas_pendientes": 1,
                        "total_items_pendientes": 3,
                        "valor_total_pendiente": 450000.0,
                        "por_estado_cxc": [
                            {"estado_codigo": 3, "estado_nombre": "Objetada", "facturas": 4, "saldo_pendiente": 1200000.0}
                        ],
                    },
                    "pendientes": [
                        {
                            "id_glosa": "REC-77",
                            "numero_factura": "FAC-7701",
                            "fecha_glosa": "2026-10-01",
                            "nit_entidad": "890102030",
                            "entidad_eps": "MUTUALSER EPS",
                            "tipo_objecion": "Glosa",
                            "estado_cxc": "Glosa Inicial",
                            "items_pendientes": 3,
                            "valor_pendiente": 450000.0,
                        }
                    ],
                },
                "aceptacion_y_tramite": {
                    "resumen": {
                        "total_tramites": 2,
                        "valor_objetado_tramitado": 1000000.0,
                        "valor_aceptado": 250000.0,
                        "valor_nota_credito": 250000.0,
                        "valor_levantado": 750000.0,
                        "tasa_aceptacion_pct": 25.0,
                        "tasa_levantamiento_pct": 75.0,
                    },
                    "por_centro_costo": [],
                    "por_entidad": [],
                },
                "conciliaciones": {
                    "resumen": {
                        "total_conciliaciones": 1,
                        "valor_soportado": 500000.0,
                        "valor_aceptado": 100000.0,
                        "valor_conciliado": 400000.0,
                        "valor_pendiente": 0.0,
                        "efectividad_conciliacion_pct": 80.0,
                    },
                    "detalle": [],
                },
            }

    def _custom_query(f_desde, f_hasta, entidad_filter=None, group_by_entity="entidad"):
        return list(records)

    _custom_query.supports_entity_grouping = True  # type: ignore[attr-defined]
    app = create_app(
        report_service=ExternalGlosasReportService(
            schema=ExternalTableSchema(database_name="DGEMPRES91", table_name="CRNRECOBJC"),
            custom_query_fn=_custom_query,
        ),
        sql_provider=_FakeSqlFase2(),
        exporter=GlosasReportExporter(),
        mercurio_client=_FakeMercurioClient(online=True),
        compromisos_store=CompromisosStore(tmp_path / "comp_f2.db"),
    )
    client = TestClient(app)

    resp = client.get("/api/v1/glosas/inventario-gestion", params={"periodicity": "MENSUAL"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["connected"] is True
    assert body["inventario_pendiente"]["resumen"]["vencidas_pendientes"] == 1
    assert body["inventario_pendiente"]["pendientes"][0]["semaforo_termino"] == "VENCIDA"
    assert body["aceptacion_y_tramite"]["resumen"]["tasa_aceptacion_pct"] == 25.0


def test_fase3_recaudo_reincidencia_and_compromisos_crud(tmp_path):
    records = _sample_records()

    class _FakeSqlFase3(_FakeSqlProvider):
        def fetch_recaudo_y_reincidencia(self, fecha_desde, fecha_hasta, entidad_filter=None, group_by_entity="entidad"):
            return {
                "fecha_desde": str(fecha_desde),
                "fecha_hasta": str(fecha_hasta),
                "recaudo": {
                    "resumen": {
                        "total_facturas": 2,
                        "valor_facturado": 2000000.0,
                        "valor_glosado": 500000.0,
                        "saldo_actual": 300000.0,
                        "abonos_totales": 1500000.0,
                        "recaudo_caja_periodo": 600000.0,
                        "traslados_pagos": 200000.0,
                        "notas_credito": 100000.0,
                        "recaudo_efectivo": 1700000.0,
                        "tasa_recaudo_pct": 85.0,
                    },
                    "por_entidad": [],
                    "facturas": [],
                },
                "reincidencia": [
                    {
                        "codigo_centro_costo": "1100",
                        "nombre_centro_costo": "CIRUGIA",
                        "codigo_motivo": "FA0602",
                        "nombre_motivo": "Dispositivos incluidos",
                        "ocurrencias": 8,
                        "facturas_afectadas": 4,
                        "meses_con_incidencia": 2,
                        "valor_glosado": 3200000.0,
                    }
                ],
            }

    def _custom_query(f_desde, f_hasta, entidad_filter=None, group_by_entity="entidad"):
        return list(records)

    _custom_query.supports_entity_grouping = True  # type: ignore[attr-defined]
    app = create_app(
        report_service=ExternalGlosasReportService(
            schema=ExternalTableSchema(database_name="DGEMPRES91", table_name="CRNRECOBJC"),
            custom_query_fn=_custom_query,
        ),
        sql_provider=_FakeSqlFase3(),
        exporter=GlosasReportExporter(),
        mercurio_client=_FakeMercurioClient(online=True),
        compromisos_store=CompromisosStore(tmp_path / "comp_f3.db"),
    )
    client = TestClient(app)

    # Crear compromiso
    create_resp = client.post(
        "/api/v1/glosas/compromisos",
        json={
            "causal": "FA0602 - Materiales",
            "centro_costo": "CIRUGIA",
            "responsable": "Coordinacion Cirugia",
            "fecha_limite": "2026-12-30",
            "observacion": "Revisar paquetes Qx",
        },
    )
    assert create_resp.status_code == 200
    created_id = create_resp.json()["item"]["id"]

    # Consultar endpoint consolidado
    rec_resp = client.get("/api/v1/glosas/recaudo-reincidencia", params={"periodicity": "MENSUAL"})
    assert rec_resp.status_code == 200
    rec_data = rec_resp.json()
    assert rec_data["recaudo"]["resumen"]["recaudo_efectivo"] == 1700000.0
    assert rec_data["reincidencia"][0]["ocurrencias"] == 8
    assert len(rec_data["compromisos"]) == 1

    # Actualizar estado
    patch_resp = client.patch(
        f"/api/v1/glosas/compromisos/{created_id}",
        json={"estado": "CUMPLIDO"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["item"]["estado"] == "CUMPLIDO"

    cached = client.get("/api/v1/glosas/recaudo-reincidencia")
    assert cached.headers["X-Cache"] == "HIT"
    assert cached.json()["compromisos"][0]["estado"] == "CUMPLIDO"

    # Eliminar compromiso
    del_resp = client.delete(f"/api/v1/glosas/compromisos/{created_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


def test_devoluciones_endpoint(tmp_path):
    records = _sample_records()

    class _FakeSqlDevoluciones(_FakeSqlProvider):
        def fetch_devoluciones(self, fecha_desde, fecha_hasta, entidad_filter=None, group_by_entity="entidad"):
            return {
                "fecha_desde": str(fecha_desde),
                "fecha_hasta": str(fecha_hasta),
                "resumen": {
                    "total_devoluciones": 1,
                    "total_facturas": 1,
                    "valor_total_devuelto": 88289199.0,
                    "promedio_por_devolucion": 88289199.0,
                },
                "por_motivo": [
                    {
                        "codigo_concepto": "DE4401",
                        "nombre_concepto": "Profesional fuera de red",
                        "cantidad": 1,
                        "facturas": 1,
                        "valor_devuelto": 88289199.0,
                        "participacion_pct": 100.0,
                    }
                ],
                "por_entidad": [
                    {
                        "nit_entidad": "890102030",
                        "entidad_eps": "MUTUALSER EPS",
                        "cantidad": 1,
                        "facturas": 1,
                        "valor_devuelto": 88289199.0,
                        "participacion_pct": 100.0,
                    }
                ],
                "detalle": [
                    {
                        "id_glosa": "230115",
                        "referencia_glosa_eps": "REF-DEV-15",
                        "numero_factura": "FC0000835532",
                        "fecha_factura": "2026-10-01",
                        "fecha_glosa": "2026-10-05",
                        "nit_entidad": "890102030",
                        "entidad_eps": "MUTUALSER EPS",
                        "codigo_glosa": "DE4401",
                        "concepto_glosa": "Profesional fuera de red",
                        "estado_cxc": "Factura Devuelta",
                        "valor_facturado": 88289199.0,
                        "valor_devuelto": 88289199.0,
                        "observacion_general": "Devolucion completa",
                    }
                ],
            }

    def _custom_query(f_desde, f_hasta, entidad_filter=None, group_by_entity="entidad"):
        return list(records)

    _custom_query.supports_entity_grouping = True  # type: ignore[attr-defined]
    app = create_app(
        report_service=ExternalGlosasReportService(
            schema=ExternalTableSchema(database_name="DGEMPRES91", table_name="CRNRECOBJC"),
            custom_query_fn=_custom_query,
        ),
        sql_provider=_FakeSqlDevoluciones(),
        exporter=GlosasReportExporter(),
        mercurio_client=_FakeMercurioClient(online=True),
        compromisos_store=CompromisosStore(tmp_path / "comp_dev.db"),
    )
    client = TestClient(app)

    resp = client.get("/api/v1/glosas/devoluciones", params={"periodicity": "MENSUAL"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["connected"] is True
    assert body["resumen"]["total_devoluciones"] == 1
    assert body["resumen"]["vencidas"] == 1
    assert body["detalle"][0]["semaforo_termino"] == "VENCIDA"
    assert body["por_motivo"][0]["codigo_concepto"] == "DE4401"


def test_unavailable_data_returns_503_and_preview_requires_opt_in(monkeypatch):
    monkeypatch.delenv("GLOSA_ALLOW_PREVIEW", raising=False)
    failed = Mock(side_effect=RuntimeError("detalle interno"))
    sql = Mock()
    sql.fetch_devoluciones = sql.fetch_inventario_y_gestion = sql.fetch_recaudo_y_reincidencia = failed
    mercurio = _FakeMercurioClient()
    mercurio.get_lotes = failed
    service = ExternalGlosasReportService(custom_query_fn=failed)
    client = TestClient(create_app(report_service=service, sql_provider=sql, mercurio_client=mercurio))
    for endpoint in (
        "glosas/report", "glosas/export/excel", "glosas/export/pdf", "glosas/devoluciones",
        "glosas/inventario-gestion", "glosas/recaudo-reincidencia", "analytics/overview",
    ):
        response = client.get(f"/api/v1/{endpoint}")
        assert response.status_code == 503
        assert response.headers["X-Cache"] == "MISS"
        detail = response.json()["detail"]
        assert detail["code"] == "SQL_UNAVAILABLE"
        assert detail["message"]
        assert "detalle interno" not in response.text
    assert failed.call_count == 7

    monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
    preview = client.get("/api/v1/glosas/report")
    assert preview.status_code == 200
    assert preview.json()["meta"]["is_preview_data"] is True
    assert "detalle interno" not in preview.text
    monkeypatch.delenv("GLOSA_ALLOW_PREVIEW")
    assert client.get("/api/v1/glosas/report").status_code == 503


def test_preview_is_marked_in_exports_and_retries_sql_immediately(monkeypatch):
    monkeypatch.setenv("GLOSA_ALLOW_PREVIEW", "1")
    online = False

    def query(*_):
        if not online:
            raise RuntimeError("offline")
        return []

    service = ExternalGlosasReportService(custom_query_fn=query)
    client = TestClient(create_app(report_service=service, cache=TTLCache(ttl=60)))
    url = "/api/v1/glosas/"
    assert client.get(url + "report").json()["meta"]["is_preview_data"] is True
    pdf = client.get(url + "export/pdf")
    excel = client.get(url + "export/excel")
    assert pdf.headers["X-Cache"] == excel.headers["X-Cache"] == "MISS"
    warning = "DATOS DE PREVISUALIZACIÓN — NO OFICIALES"
    reader = PdfReader(io.BytesIO(pdf.content))
    assert all(warning in page.extract_text() for page in reader.pages)
    workbook = openpyxl.load_workbook(io.BytesIO(excel.content))
    assert warning in workbook["Resumen del Informe"]["A1"].value
    workbook.close()

    online = True
    recovered = client.get(url + "report")
    assert recovered.headers["X-Cache"] == "MISS"
    assert recovered.json()["meta"]["is_preview_data"] is False
    assert client.get(url + "report").headers["X-Cache"] == "HIT"


def test_cache_tracks_report_provider_and_successful_sql_reconfiguration():
    class SqlProvider(DghSqlGlosasProvider):
        fetch_breakdowns = None

        def __call__(self, *args, **kwargs):
            return []

    manager = Mock()
    manager.save_credentials.side_effect = [False, True]
    sql = SqlProvider(credential_manager=manager)
    sql.fetch_devoluciones = Mock(side_effect=[{"origen": "a"}, {"origen": "b"}])
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: _sample_records())
    client = TestClient(create_app(report_service=service, sql_provider=sql, cache=TTLCache(ttl=60)))
    report = "/api/v1/glosas/report?periodicity=PERSONALIZADO&fecha_desde=2026-10-01&fecha_hasta=2026-11-30"
    section = "/api/v1/glosas/devoluciones"
    assert client.get(report).json()["kpis"]["valor_total_glosado"] > 0
    assert client.get(report).headers["X-Cache"] == "HIT"
    service.set_query_provider(sql)
    assert client.get(report).json()["kpis"]["valor_total_glosado"] == 0
    assert client.get(report).headers["X-Cache"] == "HIT"
    assert client.get(section).json()["origen"] == "a"
    assert client.get(section).headers["X-Cache"] == "HIT"
    assert not sql.save_config("server", "db", "user", "test")
    assert client.get(section).headers["X-Cache"] == "HIT"
    assert sql.save_config("server", "db", "user", "test")
    assert client.get(section).json()["origen"] == "b"
    assert client.get(report).headers["X-Cache"] == "MISS"


def test_empty_report_is_success_and_not_preview():
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: [])
    response = TestClient(create_app(report_service=service)).get("/api/v1/glosas/report")
    assert response.status_code == 200
    data = response.json()
    assert data["meta"]["is_preview_data"] is False
    assert data["kpis"]["valor_total_glosado"] == 0
    assert data["registros_page"]["items"] == []


def test_report_cache_shared_with_exports_and_independent_of_page_and_search():
    clock = Mock(return_value=0)
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: _sample_records())
    service.fetch_report = Mock(wraps=service.fetch_report)
    client = TestClient(create_app(report_service=service, cache=TTLCache(ttl=30, clock=clock)))
    params = {"periodicity": "PERSONALIZADO", "fecha_desde": "2026-10-01", "fecha_hasta": "2026-11-30"}

    def get(endpoint="report", **kwargs):
        response = client.get(f"/api/v1/glosas/{endpoint}", params={**params, **kwargs})
        assert response.status_code == 200
        return response

    first = get(periodicity=" personalizado ", group_by_entity="ENTIDAD", entidad_filter=" TODAS ", page_size=1)
    assert first.headers["X-Cache"] == "MISS"
    second = get(page=2, page_size=1)
    assert second.headers["X-Cache"] == "HIT"
    assert second.json()["registros_page"]["items"] != first.json()["registros_page"]["items"]
    filtered = get(search="FAC-5002", tipo_servicio="Consulta")
    assert filtered.headers["X-Cache"] == "HIT"
    assert filtered.json()["registros_page"]["total_filtered"] == 1
    assert get("export/excel").headers["X-Cache"] == "HIT"
    assert get("export/pdf").headers["X-Cache"] == "HIT"
    assert service.fetch_report.call_count == 1
    assert get(refresh=1).headers["X-Cache"] == "MISS"
    assert service.fetch_report.call_count == 2
    clock.return_value = 30
    assert get().headers["X-Cache"] == "MISS"
    assert get(entidad_filter="MUTUAL").headers["X-Cache"] == "MISS"
    assert get(entidad_filter=" MUTUAL ").headers["X-Cache"] == "HIT"
    assert get(group_by_entity="plan").headers["X-Cache"] == "MISS"
    assert get(mode="calendar").headers["X-Cache"] == "MISS"
    assert get(fecha_hasta="2026-11-01").headers["X-Cache"] == "MISS"
    assert service.fetch_report.call_count == 7


def test_cache_sections_and_analytics_leave_provider_data_intact():
    sql = Mock()
    detail = {"fecha_glosa": "2026-10-01"}
    sql.fetch_inventario_y_gestion.return_value = {"inventario_pendiente": {"pendientes": [detail]}}
    sql.fetch_devoluciones.return_value = {"detalle": [detail]}
    sql.fetch_recaudo_y_reincidencia.return_value = {"reincidencia": []}
    mercurio = Mock(wraps=_FakeMercurioClient())
    store = Mock()
    store.list_compromisos.return_value = []
    client = TestClient(create_app(sql_provider=sql, mercurio_client=mercurio, compromisos_store=store,
                                   cache=TTLCache(ttl=60)))
    for endpoint, loader in (
        ("glosas/devoluciones", sql.fetch_devoluciones),
        ("glosas/inventario-gestion", sql.fetch_inventario_y_gestion),
        ("glosas/recaudo-reincidencia", sql.fetch_recaudo_y_reincidencia),
        ("analytics/overview", mercurio.get_lotes),
    ):
        url = f"/api/v1/{endpoint}"
        assert client.get(url).headers["X-Cache"] == "MISS"
        assert client.get(url).headers["X-Cache"] == "HIT"
        assert client.get(url, params={"refresh": 1}).headers["X-Cache"] == "MISS"
        assert loader.call_count == 2
    assert store.list_compromisos.call_count == 3
    assert "compromisos" not in sql.fetch_recaudo_y_reincidencia.return_value
    assert "semaforo_termino" not in detail
    assert "resumen" not in sql.fetch_devoluciones.return_value


def test_cost_center_series_and_top_five_use_all_records():
    base = _sample_records()[0]
    records = [
        {**base, "numero_factura": f"F{i}", "valor_glosado": i * 10}
        for i in range(1, 7)
    ]
    records.append({**base, "fecha_glosa": "2026-11-01", "numero_factura": "F1", "valor_glosado": 55})
    service = ExternalGlosasReportService(custom_query_fn=lambda *_: records)
    client = TestClient(create_app(report_service=service))
    response = client.get("/api/v1/glosas/report", params={
        "periodicity": "PERSONALIZADO", "fecha_desde": "2026-10-01", "fecha_hasta": "2026-11-30",
        "page_size": 1, "page": 1, "search": "F1",
    })
    data = response.json()
    assert len(data["registros_page"]["items"]) == 1
    assert data["registros_page"]["total_records"] == 7
    center = data["resumen_por_centro_costo"][0]
    assert center["serie_mensual"] == [{"mes": "2026-10", "valor": 210.0}, {"mes": "2026-11", "valor": 55.0}]
    assert center["top_facturas"] == [
        {"numero_factura": "F1", "valor": 65.0},
        {"numero_factura": "F6", "valor": 60.0},
        {"numero_factura": "F5", "valor": 50.0},
        {"numero_factura": "F4", "valor": 40.0},
        {"numero_factura": "F3", "valor": 30.0},
    ]


def test_invalid_page_does_not_query_sql():
    service = Mock()
    client = TestClient(create_app(report_service=service))
    assert client.get("/api/v1/glosas/report?page_size=201").status_code == 422
    service.fetch_report.assert_not_called()


def test_sql_motivo_overrides_legacy_numeric_code_and_center_codes_are_distinct():
    records = [
        {**_sample_records()[0], "codigo_glosa": "101", "MotivoGeneralCodigo": "TA",
         "TipoObjecion": "Glosa"},
        {**_sample_records()[1], "centro_costo": "URGENCIAS"},
    ]
    service = ExternalGlosasReportService()
    report = service.build_report_from_records(
        records, "PERSONALIZADO", "2026-10-01", "2026-11-30",
        breakdowns={"por_centro_costo": [
            {"codigo_centro_costo": row["codigo_centro_costo"], "nombre_centro_costo": "URGENCIAS",
             "total_valor_glosado": row["valor_glosado"]}
            for row in records
        ]},
    )
    client = TestClient(create_app(report_service=Mock(fetch_report=Mock(return_value=report))))
    data = client.get("/api/v1/glosas/report", params={"motivo_general": "TA"}).json()
    assert data["registros_page"]["total_filtered"] == 1
    assert data["registros_page"]["items"][0]["codigo_glosa"] == "101"
    centers = {row["codigo_centro_costo"]: row for row in data["resumen_por_centro_costo"]}
    assert centers["CC01"]["top_facturas"] == [{"numero_factura": "FAC-5001", "valor": 120000.0}]
    assert centers["CC02"]["serie_mensual"] == [{"mes": "2026-11", "valor": 300000.0}]


def test_monthly_differences_fill_gaps_and_tolerate_bad_cut():
    from datetime import date

    from app.api.web_reports_api import _build_monthly_differences, _parse_iso_date

    regs = [
        {"fecha_glosa": "2026-01-10", "valor_glosado": 100.0, "numero_factura": "F1"},
        {"fecha_glosa": "2026-03-05", "valor_glosado": 50.0, "numero_factura": "F2"},
    ]
    rows, _ = _build_monthly_differences(regs, date(2026, 1, 1), date(2026, 3, 31))
    assert [r["mes"] for r in rows] == ["2026-01", "2026-02", "2026-03"]
    assert rows[1]["total_valor_glosado"] == 0
    assert _parse_iso_date("21/12/2026") is None
    rows_bad, _ = _build_monthly_differences(regs, None, None)
    assert [r["mes"] for r in rows_bad] == ["2026-01", "2026-02", "2026-03"]
    assert _build_monthly_differences([], None, None)[0] == []
