"""Nueva EPS en 2 pasos: intermedio para revision manual -> Objeciones."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import openpyxl
import pandas as pd
import pytest

from app.service.dgh_sql_provider import DghSqlGlosasProvider
from app.service.processors.nueva_eps_processor import (
    ESTADO_CARTERA_SIN_SQL,
    IntermedioBloqueadoError,
    IntermedioInvalidoError,
    NuevaEpsProcessor,
    buscar_estado_pendiente,
)


class _Sql:
    def __init__(self, estados=None):
        self.estados = estados or {}

    def test_connection(self):
        return {"ok": True}

    def fetch_factura_items(self, num_factura):
        return []

    def fetch_estado_cartera(self, facturas):
        return {f: c for f, c in self.estados.items() if f in facturas}


def _fila(fac, item, cod, valor, glosa="SO2104", desc="SERVICIO", nota=""):
    return {
        "numero_factura": fac,
        "item_id": item,
        "codigo_servicio": cod,
        "descripcion": desc,
        "valor_glosa": valor,
        "codigo_glosa": glosa,
        "descripcion_nota_aclaratoria": nota,
    }


@pytest.fixture
def archivos(tmp_path: Path):
    homo = tmp_path / "homo.xlsx"
    pd.DataFrame([{"codigo_servicio": "A1", "Codigo homologado": "A1-DGH"}]).to_excel(
        homo, index=False
    )
    gs = tmp_path / "glosas_servicio.xlsx"
    pd.DataFrame(
        [
            _fila("FC1", "1", "A1", "1000.00"),  # concilia con radicacion
            _fila("FC2", "2", "A1", "500.00", nota="valor errado"),  # no concilia (rad 300)
            _fila("FC3", "3", "A1", "700.00"),  # sin radicacion
            _fila("FC4", "4", "A1", "100.00"),  # duplicado que concilia tras unificar
            _fila("FC4", "4", "A1", "100.00", glosa="FA1606"),
        ]
    ).to_excel(gs, index=False)
    rad = tmp_path / "radicacion.xlsx"
    pd.DataFrame(
        [
            {"numero_factura": "FC1", "valor_objecion": "1000", "fecha_notificacion": "2026-12-01"},
            {"numero_factura": "FC2", "valor_objecion": "300", "fecha_notificacion": "2026-12-02"},
            {"numero_factura": "FC4", "valor_objecion": "100", "fecha_notificacion": "2026-12-04"},
        ]
    ).to_excel(rad, index=False)
    return homo, [str(gs), str(rad)], tmp_path / "NUEVA_EPS"


def _leer_objeciones(saved):
    path = next(p for p in saved if "Objeciones_NUEVA_EPS_" in p)
    return pd.read_excel(path, sheet_name="Objeciones", dtype=str, keep_default_na=False)


def test_paso1_separa_conciliadas_y_deja_intermedio(archivos):
    homo, entradas, out = archivos
    proc = NuevaEpsProcessor(homologador_path=str(homo), sql_provider=_Sql())
    res = proc.preparar_revision(entradas, str(out))

    assert res["pausado"] is True
    assert res["facturas_conciliadas"] == 2  # FC1 (CONCILIADA) y FC4 (TRAS_UNIFICAR)
    assert res["facturas_revisar"] == 2 and res["filas_revisar"] == 2
    intermedio = Path(res["intermedio_path"])
    assert intermedio.parent == out / "OBJECIONES"
    assert intermedio.name.startswith("Intermedio_NUEVA_EPS_")
    # Se detiene: todavia no hay Objeciones.
    assert not list(out.rglob("Objeciones_NUEVA_EPS_*.xlsx"))

    df = pd.read_excel(intermedio, sheet_name="Revisar", dtype=str, keep_default_na=False)
    assert sorted(df["numero_factura"]) == ["FC2", "FC3"]
    assert list(df.columns[:6]) == [
        "numero_factura", "codigo_servicio", "descripcion", "codigo_glosa",
        "valor_glosa", "descripcion_nota_aclaratoria",
    ]
    fc2 = df.set_index("numero_factura").loc["FC2"]
    assert fc2["REF_estado_factura"] == "DIFERENCIA_SIN_DUPLICADOS"
    assert float(fc2["REF_diferencia"]) == 200.0
    assert df.set_index("numero_factura").loc["FC3", "REF_estado_factura"] == "SIN_RADICACION"
    assert buscar_estado_pendiente(str(out)) == res["estado_path"]


def test_paso2_suma_correcciones_borra_filas_y_reanuda_en_otro_proceso(archivos):
    homo, entradas, out = archivos
    res = NuevaEpsProcessor(homologador_path=str(homo), sql_provider=_Sql()).preparar_revision(
        entradas, str(out)
    )

    # Dayana corrige FC2 (valor 300 y otro codigo) y borra FC3.
    wb = openpyxl.load_workbook(res["intermedio_path"])
    ws = wb["Revisar"]
    cab = [c.value for c in ws[1]]
    for fila in range(ws.max_row, 1, -1):
        fac = ws.cell(fila, cab.index("numero_factura") + 1).value
        if fac == "FC3":
            ws.delete_rows(fila)
        elif fac == "FC2":
            ws.cell(fila, cab.index("valor_glosa") + 1).value = 300
            ws.cell(fila, cab.index("codigo_glosa") + 1).value = "FA1606"
    wb.save(res["intermedio_path"])

    # Proceso nuevo (como si se hubiera cerrado Glosaap): solo con el estado en disco.
    estado_path = buscar_estado_pendiente(str(out))
    sql = _Sql(estados={"FC00001": 3, "FC00002": 5})
    saved = NuevaEpsProcessor(homologador_path=str(homo), sql_provider=sql).completar_objeciones(
        estado_path
    )

    obj = _leer_objeciones(saved)
    assert sorted(obj["CRNCXC"].unique()) == ["FC00001", "FC00002", "FC00004"]
    fc2 = obj[obj["CRNCXC"] == "FC00002"].iloc[0]
    assert float(fc2["CROVALOBJ"]) == 300.0
    assert fc2["CRNCONOBJ"] == "FA1606"
    assert fc2["CROFECOBJ"] == "02/12/2026"
    assert fc2["ESTADO_CARTERA"] == "Aceptada"
    assert obj[obj["CRNCXC"] == "FC00001"].iloc[0]["ESTADO_CARTERA"] == "Objetada"
    assert obj[obj["CRNCXC"] == "FC00004"].iloc[0]["ESTADO_CARTERA"] == "No encontrada en DGH"
    assert set(obj["SLNSERPRO"]) == {"A1-DGH"}
    assert sorted(obj["CDCONSEC"].astype(int).unique()) == [1, 2, 3]
    # Consolidado en la carpeta de Nueva EPS con la hoja de validacion del paso 1.
    consolidado = next(p for p in saved if "NUEVA_EPS_consolidado_" in p)
    assert Path(consolidado).parent == out
    assert "Validacion_Facturas" in pd.ExcelFile(consolidado).sheet_names

    # Queda marcado como procesado: no se vuelve a ofrecer ni a generar.
    assert json.loads(Path(estado_path).read_text(encoding="utf-8"))["procesado"] is True
    assert buscar_estado_pendiente(str(out)) is None
    with pytest.raises(IntermedioInvalidoError, match="ya se completó"):
        NuevaEpsProcessor(homologador_path=str(homo), sql_provider=sql).completar_objeciones(
            estado_path
        )


def test_intermedio_abierto_en_excel_no_se_procesa(archivos):
    homo, entradas, out = archivos
    proc = NuevaEpsProcessor(homologador_path=str(homo), sql_provider=_Sql())
    res = proc.preparar_revision(entradas, str(out))
    intermedio = Path(res["intermedio_path"])
    lock = intermedio.with_name("~$" + intermedio.name)
    lock.write_text("x")

    with pytest.raises(IntermedioBloqueadoError, match="abierto"):
        proc.completar_objeciones(res["estado_path"])
    # El estado sigue pendiente y al cerrar Excel se completa.
    assert buscar_estado_pendiente(str(out)) == res["estado_path"]
    lock.unlink()
    assert _leer_objeciones(proc.completar_objeciones(res["estado_path"])).shape[0] == 4


def test_todo_conciliado_no_pausa(tmp_path: Path):
    gs = tmp_path / "glosas_servicio.xlsx"
    pd.DataFrame([_fila("FC1", "1", "A1", "1000")]).to_excel(gs, index=False)
    rad = tmp_path / "radicacion.xlsx"
    pd.DataFrame([{"numero_factura": "FC1", "valor_objecion": "1000"}]).to_excel(rad, index=False)
    proc = NuevaEpsProcessor(homologador_path=None, sql_provider=_Sql())
    res = proc.preparar_revision([str(gs), str(rad)], str(tmp_path / "out"))
    assert res["pausado"] is False and res["intermedio_path"] is None
    obj = _leer_objeciones(proc.completar_objeciones(res["estado_path"]))
    assert obj["CRNCXC"].tolist() == ["FC00001"]


def test_intermedio_sin_columnas_obligatorias(archivos):
    homo, entradas, out = archivos
    proc = NuevaEpsProcessor(homologador_path=str(homo), sql_provider=_Sql())
    res = proc.preparar_revision(entradas, str(out))
    pd.DataFrame({"numero_factura": ["FC2"]}).to_excel(
        res["intermedio_path"], sheet_name="Revisar", index=False
    )
    with pytest.raises(IntermedioInvalidoError, match="faltan columnas"):
        proc.completar_objeciones(res["estado_path"])


def test_intermedio_fila_sin_factura(archivos):
    homo, entradas, out = archivos
    proc = NuevaEpsProcessor(homologador_path=str(homo), sql_provider=_Sql())
    res = proc.preparar_revision(entradas, str(out))
    pd.DataFrame(
        [
            {"numero_factura": "FC2", "codigo_glosa": "SO2104", "valor_glosa": 300},
            {"numero_factura": "", "codigo_glosa": "SO2104", "valor_glosa": 10},
        ]
    ).to_excel(res["intermedio_path"], sheet_name="Revisar", index=False)
    with pytest.raises(IntermedioInvalidoError, match="filas Excel: 3"):
        proc.completar_objeciones(res["estado_path"])


def test_sin_sql_estado_cartera_lo_indica(tmp_path: Path, monkeypatch):
    gs = tmp_path / "glosas_servicio.xlsx"
    pd.DataFrame([_fila("FC1", "1", "A1", "10")]).to_excel(gs, index=False)
    proc = NuevaEpsProcessor(homologador_path=None)
    monkeypatch.setattr(proc, "_obtener_provider", lambda: None)
    proc.process([str(gs)])
    assert set(proc._last_objeciones_df["ESTADO_CARTERA"]) == {ESTADO_CARTERA_SIN_SQL}


def test_provider_estado_cartera_lotes_y_parametros(monkeypatch):
    ejecutadas = []

    class Cursor:
        def execute(self, sql, params):
            assert sql.count("?") == len(params) <= 500
            assert "CXCTIPO = 1" in sql and "CXCESTADO = 1" in sql
            ejecutadas.append(list(params))
            self.params = params

        def fetchall(self):
            filas = [(p, 1) for p in self.params if p != "FC0000000007"]
            # Documento repetido: gana la primera fila (OID mas alto).
            return [("FC0000000003", 7), *filas]

    driver = Mock()
    driver.connect.return_value.cursor.return_value = Cursor()
    monkeypatch.setattr("app.service.dgh_sql.provider.pyodbc", driver)
    provider = DghSqlGlosasProvider()
    monkeypatch.setattr(provider, "build_connection_string", lambda: "fake")

    facturas = [f"fc{n:010d}" for n in range(1, 1201)] + ["", "FC0000000001"]
    estados = provider.fetch_estado_cartera(facturas)

    assert [len(p) for p in ejecutadas] == [500, 500, 200]
    assert estados["FC0000000003"] == 7
    assert estados["FC0000000001"] == 1
    assert "FC0000000007" not in estados
    assert len(estados) == 1199
    driver.connect.return_value.close.assert_called_once()


def test_ui_abre_intermedio_y_carpeta_objeciones(monkeypatch, tmp_path: Path):
    import app.ui.app as ui_app
    from app.ui.views.web_download_view import WebDownloadView

    abiertos = []
    monkeypatch.setattr(ui_app, "_open_file_default", lambda p: abiertos.append(("archivo", p)))
    monkeypatch.setattr(ui_app, "_open_folder_in_explorer", lambda p: abiertos.append(("carpeta", p)))

    obj_dir = tmp_path / "NUEVA_EPS" / "OBJECIONES"
    saved = [str(tmp_path / "NUEVA_EPS" / "NUEVA_EPS_consolidado_1.xlsx"),
             str(obj_dir / "Objeciones_NUEVA_EPS_1.xlsx")]
    WebDownloadView._mostrar_nueva_eps(str(obj_dir / "Intermedio_NUEVA_EPS_1.xlsx"))
    WebDownloadView._mostrar_nueva_eps(WebDownloadView._carpeta_objeciones_de(saved), es_carpeta=True)
    WebDownloadView._mostrar_nueva_eps(None)

    assert abiertos == [
        ("archivo", str(obj_dir / "Intermedio_NUEVA_EPS_1.xlsx")),
        ("carpeta", str(obj_dir)),
    ]
