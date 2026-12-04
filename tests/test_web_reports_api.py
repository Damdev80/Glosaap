"""Pruebas unitarias e integracion para el backend FastAPI del Portal Web."""
from __future__ import annotations

import io

import openpyxl
from fastapi.testclient import TestClient

from app.api.web_reports_api import create_app
from app.service.glosas_report_exporter import (
    ExternalGlosasReportService,
    ExternalTableSchema,
    GlosasReportExporter,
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

    def get_eps(self):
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
    resp = client.get("/api/v1/glosas/report", params={"periodicity": "TRIMESTRAL", "page": 1, "page_size": 50})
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
        params={"periodicity": "TRIMESTRAL", "tipo_servicio": "Medicamento"},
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
    assert off_resp.status_code == 200
    off_data = off_resp.json()
    assert off_data["connected"] is False
    assert off_data["lotes"] == []
