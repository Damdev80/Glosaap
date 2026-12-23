"""Pruebas unitarias para NuevaEpsProcessor: validacion cruzada, duplicados, cascada SQL y Objeciones."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd

from app.service.processors.nueva_eps_processor import (
    OBJECIONES_COLUMNS_NUEVA_EPS,
    NuevaEpsProcessor,
)


class _FakeSqlProvider:
    def __init__(self, items_by_doc: dict[str, list[dict]], estados: dict[str, int] | None = None):
        self.items_by_doc = items_by_doc
        self.estados = estados
        self.consultas_estado: list[list[str]] = []

    def __getattr__(self, name):
        # Sin `estados` el fake se comporta como un provider sin fetch_estado_cartera.
        if name == "fetch_estado_cartera" and self.__dict__.get("estados") is not None:
            def _fetch(facturas):
                self.consultas_estado.append(list(facturas))
                return dict(self.estados)
            return _fetch
        raise AttributeError(name)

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

    # Estado de cartera DGH: 3 = Objetada, 99 = codigo desconocido; FC803626 no esta.
    fake_sql.estados = {"FC0000798676": 3, "FC0000803625": 99}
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
    # Consolidado + Objeciones + Pendientes (SIN_COD_1/2 no estan en el homologador).
    assert len(saved) == 3
    assert sum("Pendientes_NUEVA_EPS_" in p for p in saved) == 1
    obj_files = [p for p in saved if "Objeciones_NUEVA_EPS_" in p]
    assert len(obj_files) == 1

    # El archivo de Objeciones va en la subcarpeta OBJECIONES.
    assert Path(obj_files[0]).parent == out_dir / "OBJECIONES"
    assert not any("Objeciones_NUEVA_EPS_" in p.name for p in out_dir.glob("*.xlsx"))

    wb = openpyxl.load_workbook(obj_files[0])
    ws = wb["Objeciones"]
    esperadas = list(OBJECIONES_COLUMNS_NUEVA_EPS)
    assert [ws.cell(1, c).value for c in range(1, ws.max_column + 1)] == esperadas
    assert ws.max_row == 4
    filas = {
        ws.cell(f, esperadas.index("CRNCXC") + 1).value: {
            h: ws.cell(f, i + 1).value for i, h in enumerate(esperadas)
        }
        for f in range(2, ws.max_row + 1)
    }
    r1 = filas["FC0000798676"]
    assert float(r1["CROVALOBJ"]) == 933040.0
    # CRNCONOBJ ya depurado: de "SO4101 // SO0301" queda un solo codigo.
    assert r1["CRNCONOBJ"] == "SO4101"
    # SLNSERPRO = codigo DGH: homologado; si no hay, el codigo del item cruzado en SQL.
    # Nunca el OID interno (1001, 2001, 3001).
    assert r1["SLNSERPRO"] == "735301-DGH"
    assert filas["FC0000803625"]["SLNSERPRO"] == "890201"
    assert filas["FC0000803626"]["SLNSERPRO"] == "883101"
    hoy = datetime.now()
    for valor in filas.values():
        assert valor["CROREFERE"] in (None, "")
        assert valor["IDRIPS"] in (None, "")
        assert valor["CTNCENCOS"] in (None, "")
        assert valor["CROCLAOBJ"] == 0
        assert valor["CROOBSERV"] == "REG, GLOSA REPORTADA EN PLATAFORMA FACTRAMED"
        assert valor["CDFECDOC"] == f"{hoy.day}/{hoy.month}/{hoy.year}"
    # CDCONSEC cuenta facturas: 3 facturas distintas -> 1, 2, 3.
    assert sorted(v["CDCONSEC"] for v in filas.values()) == [1, 2, 3]
    # CROFECOBJ = fecha_notificacion del reporte de radicacion (no la fecha de respuesta).
    assert r1["CROFECOBJ"] == "20/09/2026"
    # ESTADO_CARTERA va justo despues de CRNCXC y dice el nombre del estado.
    assert esperadas.index("ESTADO_CARTERA") == esperadas.index("CRNCXC") + 1
    assert r1["ESTADO_CARTERA"] == "Objetada"
    assert filas["FC0000803625"]["ESTADO_CARTERA"] == "Otro / Sin definir"
    assert filas["FC0000803626"]["ESTADO_CARTERA"] == "No encontrada en DGH"
    # Una sola consulta de estado con las facturas unicas.
    assert fake_sql.consultas_estado == [["FC0000798676", "FC0000803625", "FC0000803626"]]
    assert filas["FC0000803625"]["CROFECOBJ"] == "21/09/2026"
    assert filas["FC0000803626"]["CROFECOBJ"] in (None, "")


def test_cdconsec_cuenta_facturas_no_lineas(tmp_path: Path):
    """Varias lineas de una misma factura comparten CDCONSEC."""
    homo_path = tmp_path / "homo.xlsx"
    pd.DataFrame([{"codigo_servicio": "A1", "Codigo homologado": "A1-DGH"}]).to_excel(
        homo_path, index=False
    )
    gs_path = tmp_path / "glosas_servicio.xlsx"
    base = {"descripcion": "X", "codigo_glosa": "FA1606 // SO2104", "descripcion_nota_aclaratoria": ""}
    pd.DataFrame(
        [
            {**base, "numero_factura": "FC1", "item_id": "1", "codigo_servicio": "A1", "valor_glosa": "10"},
            {**base, "numero_factura": "FC1", "item_id": "2", "codigo_servicio": "A1", "valor_glosa": "20"},
            {**base, "numero_factura": "FC2", "item_id": "3", "codigo_servicio": "A1", "valor_glosa": "30"},
            {**base, "numero_factura": "FC1", "item_id": "4", "codigo_servicio": "A1", "valor_glosa": "40"},
        ]
    ).to_excel(gs_path, index=False)

    proc = NuevaEpsProcessor(homologador_path=str(homo_path), sql_provider=_FakeSqlProvider({}))
    df_out, _ok, err = proc.process([str(gs_path)])
    assert not err and df_out is not None
    obj = proc._last_objeciones_df
    consec = dict(zip(obj["CRNCXC"] + "|" + obj["CROVALOBJ"].astype(str), obj["CDCONSEC"], strict=True))
    assert {k.split("|")[0]: v for k, v in consec.items()} == {"FC00001": 1, "FC00002": 2}
    assert sorted(obj["CDCONSEC"].tolist()) == [1, 1, 1, 2]
    assert set(obj["CRNCONOBJ"]) == {"SO2104"}
    assert set(obj["SLNSERPRO"]) == {"A1-DGH"}


def test_pendientes_sin_homologar_y_revisar(tmp_path: Path):
    """Pendientes_NUEVA_EPS lista los codigos sin homologar y los CRNCONOBJ = REVISAR."""
    homo_path = tmp_path / "homo.xlsx"
    pd.DataFrame([{"codigo_servicio": "A1", "Codigo homologado": "A1-DGH"}]).to_excel(
        homo_path, index=False
    )
    gs_path = tmp_path / "glosas_servicio.xlsx"
    base = {"descripcion_nota_aclaratoria": ""}
    pd.DataFrame(
        [
            {**base, "numero_factura": "FC1", "item_id": "1", "codigo_servicio": "A1",
             "descripcion": "CONSULTA", "valor_glosa": "5000", "codigo_glosa": "SO2104"},
            {**base, "numero_factura": "FC1", "item_id": "2", "codigo_servicio": "B2",
             "descripcion": "SIN HOMOLOGAR CON SQL", "valor_glosa": "20", "codigo_glosa": "FA1606"},
            {**base, "numero_factura": "FC2", "item_id": "3", "codigo_servicio": "C3",
             "descripcion": "SIN NADA", "valor_glosa": "30", "codigo_glosa": "SO4101 // XX9999"},
        ]
    ).to_excel(gs_path, index=False)
    sql = _FakeSqlProvider(
        {
            "FC00001": [
                {"OidSerPro": 9, "CodigoIPS_Producto": "B2-SQL", "CodigoCUPS": "B2",
                 "NombreServicioProducto": "SIN HOMOLOGAR CON SQL",
                 "ValorUnitarioEntidad": 20.0, "ValorTotalEntidad": 20.0},
            ]
        }
    )
    proc = NuevaEpsProcessor(homologador_path=str(homo_path), sql_provider=sql)
    df_out, _ok, err = proc.process([str(gs_path)])
    assert not err and df_out is not None

    assert proc.resumen_pendientes() == {
        "sin_homologar": 2,
        "sin_codigo_dgh": 1,
        "codigos_servicio_sin_homologar": 2,
        "revisar": 1,
    }
    saved = proc.save_results(df_out, str(tmp_path / "out"))
    pend = [p for p in saved if "Pendientes_NUEVA_EPS_" in p]
    assert len(pend) == 1 and Path(pend[0]).parent.name == "OBJECIONES"

    hojas = pd.read_excel(pend[0], sheet_name=None, dtype=str, keep_default_na=False)
    assert set(hojas) == {"Codigos sin homologar", "SLNSERPRO sin homologar", "CRNCONOBJ a revisar"}
    det = hojas["SLNSERPRO sin homologar"].set_index("codigo_servicio")
    assert det.loc["B2", "SLNSERPRO"] == "B2-SQL"
    assert det.loc["B2", "Estado"].startswith("Tomado del cruce SQL")
    assert det.loc["C3", "SLNSERPRO"] == ""
    assert det.loc["C3", "Estado"].startswith("Sin codigo DGH")
    rev = hojas["CRNCONOBJ a revisar"].iloc[0]
    assert rev["CRNCONOBJ_original"] == "SO4101 // XX9999"
    assert rev["Codigos_fuera_de_tabla"] == "XX9999"
    # Fila_Objeciones apunta a la fila real del Excel de Objeciones.
    obj = openpyxl.load_workbook([p for p in saved if "Objeciones_NUEVA_EPS_" in p][0])["Objeciones"]
    col = OBJECIONES_COLUMNS_NUEVA_EPS.index("CRNCONOBJ") + 1
    assert obj.cell(int(rev["Fila_Objeciones"]), col).value == "REVISAR"


def test_sin_pendientes_no_genera_archivo(tmp_path: Path):
    homo_path = tmp_path / "homo.xlsx"
    pd.DataFrame([{"codigo_servicio": "A1", "Codigo homologado": "A1-DGH"}]).to_excel(
        homo_path, index=False
    )
    gs_path = tmp_path / "glosas_servicio.xlsx"
    pd.DataFrame(
        [{"numero_factura": "FC1", "item_id": "1", "codigo_servicio": "A1", "descripcion": "X",
          "valor_glosa": "10", "codigo_glosa": "SO2104", "descripcion_nota_aclaratoria": ""}]
    ).to_excel(gs_path, index=False)
    proc = NuevaEpsProcessor(homologador_path=str(homo_path), sql_provider=_FakeSqlProvider({}))
    df_out, _ok, _err = proc.process([str(gs_path)])
    saved = proc.save_results(df_out, str(tmp_path / "out"))
    assert not any("Pendientes_NUEVA_EPS_" in p for p in saved)
    assert proc.resumen_pendientes()["revisar"] == 0
