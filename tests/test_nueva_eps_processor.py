"""Pruebas unitarias para NuevaEpsProcessor: validacion cruzada, duplicados, cascada SQL y Objeciones."""
from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd

from app.service.processors.nueva_eps_processor import NuevaEpsProcessor
from app.service.processors.previsora_processor import OBJECIONES_COLUMNS


class _FakeSqlProvider:
    def __init__(self, items_by_doc: dict[str, list[dict]]):
        self.items_by_doc = items_by_doc

    def test_connection(self):
        return {"ok": True}

    def fetch_factura_items(self, num_factura: str) -> list[dict]:
        return self.items_by_doc.get(num_factura, [])


def test_nueva_eps_validacion_unifica_duplicados_y_cascada_sql(tmp_path: Path):
    # Homologador de prueba
    homo_path = tmp_path / "nueva_eps_homologador.xlsx"
    pd.DataFrame(
        [
            {"codigo_servicio": "735301", "Codigo homologado": "735301-DGH"},
            {"codigo_servicio": "898201", "Codigo homologado": "898201-DGH"},
        ]
    ).to_excel(homo_path, index=False)

    # Archivo glosas_servicio con FC798676 duplicada (2 conceptos, mismo valor 933040)
    # y FC803625 sin codigo directo para probar Nivel 2 (valor) + FC803626 para Nivel 3 (nombre)
    gs_path = tmp_path / "NuevaEPS_SABI_glosas_servicio_test.xlsx"
    pd.DataFrame(
        [
            {
                "numero_factura": "FC798676",
                "item_id": "314004811",
                "codigo_servicio": "735301",
                "descripcion": "CESAREA SEGMENTARIA",
                "valor_glosa": "933040.00",
                "codigo_glosa": "SO4101",
                "descripcion_nota_aclaratoria": "Falta descripcion quirurgica",
                "fecha_respuesta_glosa": "2026-09-10 10:00:00",
                "numero_glosa": "342285393",
            },
            {
                "numero_factura": "FC798676",
                "item_id": "314004811",
                "codigo_servicio": "735301",
                "descripcion": "CESAREA SEGMENTARIA",
                "valor_glosa": "933040.00",
                "codigo_glosa": "SO0301",
                "descripcion_nota_aclaratoria": "Falta soporte honorarios",
                "fecha_respuesta_glosa": "2026-09-10 10:00:00",
                "numero_glosa": "342285391",
            },
            {
                "numero_factura": "FC803625",
                "item_id": "99001",
                "codigo_servicio": "SIN_COD_1",
                "descripcion": "CONSULTA CONTROL",
                "valor_glosa": "43510.00",
                "codigo_glosa": "SO0801",
                "descripcion_nota_aclaratoria": "Sin soporte",
                "fecha_respuesta_glosa": "2026-09-15",
                "numero_glosa": "355557251",
            },
            {
                "numero_factura": "FC803626",
                "item_id": "99002",
                "codigo_servicio": "SIN_COD_2",
                "descripcion": "RESONANCIA MAGNETICA CEREBRAL SIMPLE",
                "valor_glosa": "120000.00",
                "codigo_glosa": "AU0101",
                "descripcion_nota_aclaratoria": "Sin autorizacion",
                "fecha_respuesta_glosa": "2026-09-16",
                "numero_glosa": "355557999",
            },
        ]
    ).to_excel(gs_path, index=False)

    # Archivo radicacion con valor_objecion = 933040 para FC798676 (vs suma 1866080)
    rad_path = tmp_path / "NuevaEPS_SABI_radicacion_test.xlsx"
    pd.DataFrame(
        [
            {"numero_factura": "FC798676", "valor_objecion": "933040.00", "fecha_notificacion": "2026-09-20 08:15:00"},
            {"numero_factura": "FC803625", "valor_objecion": "43510.00", "fecha_notificacion": "2026-09-21"},
            {"numero_factura": "FC803626", "valor_objecion": "120000.00", "fecha_notificacion": ""},
        ]
    ).to_excel(rad_path, index=False)

    fake_sql = _FakeSqlProvider(
        {
            "FC0000798676": [
                {
                    "OidSerPro": 1001,
                    "CodigoIPS_Producto": "735301",
                    "CodigoCUPS": "735301",
                    "NombreServicioProducto": "CESAREA SEGMENTARIA",
                    "ValorUnitarioEntidad": 933040.0,
                    "ValorTotalEntidad": 933040.0,
                    "CodigoCentroCosto": "1100",
                }
            ],
            "FC0000803625": [
                {
                    "OidSerPro": 2001,
                    "CodigoIPS_Producto": "890201",
                    "CodigoCUPS": "890201",
                    "NombreServicioProducto": "OTRO SERVICIO",
                    "ValorUnitarioEntidad": 43500.0,
                    "ValorTotalEntidad": 43500.0,
                    "CodigoCentroCosto": "0001",
                }
            ],
            "FC0000803626": [
                {
                    "OidSerPro": 3001,
                    "CodigoIPS_Producto": "883101",
                    "CodigoCUPS": "883101",
                    "NombreServicioProducto": "RESONANCIA MAGNETICA CEREBRO SIMPLE",
                    "ValorUnitarioEntidad": 450000.0,
                    "ValorTotalEntidad": 450000.0,
                    "CodigoCentroCosto": "0500",
                }
            ],
        }
    )

    proc = NuevaEpsProcessor(homologador_path=str(homo_path), sql_provider=fake_sql)
    df_out, ok_msgs, err_msgs = proc.process([str(gs_path), str(rad_path)])

    assert not err_msgs
    assert df_out is not None
    # FC798676 unificada de 2 filas a 1 => total 3 filas
    assert len(df_out) == 3

    row_798676 = df_out[df_out["numero_factura"] == "FC798676"].iloc[0]
    assert row_798676["codigo_glosa"] == "SO4101 // SO0301"
    assert "Falta descripcion quirurgica // Falta soporte honorarios" in row_798676["descripcion_nota_aclaratoria"]
    assert row_798676["Codigo homologado"] == "735301-DGH"
    assert row_798676["OidSerPro_SQL"] == "1001"
    assert row_798676["Nivel_Cruce_SQL"] == "Nivel 1 (Codigo)"

    row_803625 = df_out[df_out["numero_factura"] == "FC803625"].iloc[0]
    assert row_803625["OidSerPro_SQL"] == "2001"
    assert row_803625["Nivel_Cruce_SQL"] == "Nivel 2 (Valor)"

    row_803626 = df_out[df_out["numero_factura"] == "FC803626"].iloc[0]
    assert row_803626["OidSerPro_SQL"] == "3001"
    assert row_803626["Nivel_Cruce_SQL"].startswith("Nivel 3 (Nombre")

    # Validar hoja Validacion_Facturas y archivo Objeciones
    out_dir = tmp_path / "salida"
    saved = proc.save_results(df_out, str(out_dir))
    assert len(saved) == 2
    obj_files = [p for p in saved if "Objeciones_NUEVA_EPS_" in p]
    assert len(obj_files) == 1

    wb = openpyxl.load_workbook(obj_files[0])
    ws = wb["Objeciones"]
    esperadas = list(OBJECIONES_COLUMNS)
    esperadas.insert(esperadas.index("CRNCONOBJ") + 1, "CRNCONOBJ_DEFINITIVO")
    assert [ws.cell(1, c).value for c in range(1, ws.max_column + 1)] == esperadas
    assert ws.max_row == 4
    assert ws.cell(2, esperadas.index("CRNCXC") + 1).value == "FC0000798676"
    assert ws.cell(2, esperadas.index("SLNSERPRO") + 1).value == "1001"
    assert float(ws.cell(2, esperadas.index("CROVALOBJ") + 1).value) == 933040.0
    # Fila unificada "SO4101 // SO0301": CRNCONOBJ intacto y un solo codigo definitivo.
    assert ws.cell(2, esperadas.index("CRNCONOBJ") + 1).value == "SO4101 // SO0301"
    assert ws.cell(2, esperadas.index("CRNCONOBJ_DEFINITIVO") + 1).value == "SO4101"
    # Cabecera fija de Nueva EPS en todas las filas.
    for fila in range(2, ws.max_row + 1):
        valor = {h: ws.cell(fila, i + 1).value for i, h in enumerate(esperadas)}
        assert valor["CROREFERE"] in (None, "")
        assert valor["IDRIPS"] in (None, "")
        assert valor["CROCLAOBJ"] == 0
        assert valor["CROOBSERV"] == "REG, GLOSA REPORTADA EN PLATAFORMA FACTRAMED"
    # CROFECOBJ = fecha_notificacion del reporte de radicacion (no la fecha de respuesta).
    fechas = {
        ws.cell(f, esperadas.index("CRNCXC") + 1).value: ws.cell(f, esperadas.index("CROFECOBJ") + 1).value
        for f in range(2, ws.max_row + 1)
    }
    assert fechas["FC0000798676"] == "20/09/2026"
    assert fechas["FC0000803625"] == "21/09/2026"
    assert fechas["FC0000803626"] in (None, "")
