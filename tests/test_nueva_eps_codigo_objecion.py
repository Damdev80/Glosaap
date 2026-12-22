"""Pruebas de la regla de codigo unico de objecion (CRNCONOBJ_DEFINITIVO) de Nueva EPS."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from app.service.processors.nueva_eps_codigo_objecion import (
    COLUMNA_DEFINITIVA,
    REVISAR,
    PrioridadInvalidaError,
    agregar_codigo_definitivo,
    cargar_prioridad,
    elegir_codigo,
    main,
    procesar_archivo,
)

PRIORIDAD = {
    "SO2104": 1, "SO2101": 2,
    "FA1606": 3,
    "FA2702": 4, "FA0703": 5, "FA5802": 6,
    "AU4303": 7, "AU5802": 8, "AU0302": 9, "AU0802": 10, "AU0702": 11,
    "CL5801": 12, "CL0801": 13, "CL0601": 14,
    "SO4101": 15, "SO5801": 16, "SO0801": 17, "SO0803": 18,
    "SO0301": 19, "SO0401": 20,
    "FA5801": 21, "FA0801": 22, "FA0601": 23,
    "TA0801": 24, "TA0701": 25, "TA0601": 26,
}


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("FA1606", "FA1606"),
        ("CO0701", "CO0701"),
        ("FA1606 // SO2104", "SO2104"),
        ("SO2104 // FA1606", "SO2104"),
        ("SO0803 // CL0801", "CL0801"),
        ("SO4101 // FA5801 // SO5801 // SO0301", "SO4101"),
        ("AU0302 // AU5802", "AU5802"),
        ("TA0701 // FA2702", "FA2702"),
        ("FA0601 // TA0601", "FA0601"),
        (" so0801//fa0801 ", "SO0801"),
        ("SO4101 // XX9999", "REVISAR"),
        ("", ""),
        ("  //  // ", ""),
        ("co0701 //", "CO0701"),
    ],
)
def test_elegir_codigo(entrada: str, esperado: str):
    assert elegir_codigo(entrada, PRIORIDAD) == esperado


def test_elegir_codigo_none_y_nan():
    assert elegir_codigo(None, PRIORIDAD) == ""  # type: ignore[arg-type]
    assert elegir_codigo(float("nan"), PRIORIDAD) == ""  # type: ignore[arg-type]


def test_tabla_por_defecto_coincide_con_la_especificada():
    assert cargar_prioridad() == PRIORIDAD


def test_tabla_rechaza_codigo_repetido_en_json(tmp_path: Path):
    ruta = tmp_path / "p.json"
    ruta.write_text('{"prioridad": {"SO2104": 1, "so2104": 2}}', encoding="utf-8")
    with pytest.raises(PrioridadInvalidaError, match="codigo repetido"):
        cargar_prioridad(ruta)


def test_tabla_rechaza_clave_json_duplicada_literal(tmp_path: Path):
    ruta = tmp_path / "p.json"
    ruta.write_text('{"prioridad": {"SO2104": 1, "SO2104": 2}}', encoding="utf-8")
    with pytest.raises(PrioridadInvalidaError, match="codigo repetido"):
        cargar_prioridad(ruta)


def test_tabla_rechaza_orden_repetido(tmp_path: Path):
    ruta = tmp_path / "p.json"
    ruta.write_text(json.dumps({"SO2104": 1, "FA1606": 1}), encoding="utf-8")
    with pytest.raises(PrioridadInvalidaError, match="orden repetido"):
        cargar_prioridad(ruta)


def test_tabla_desde_csv(tmp_path: Path):
    ruta = tmp_path / "p.csv"
    ruta.write_text("codigo,orden\nSO2104,1\nfa1606,2\n", encoding="utf-8")
    assert cargar_prioridad(ruta) == {"SO2104": 1, "FA1606": 2}
    ruta.write_text("codigo,orden\nSO2104,1\nFA1606,1\n", encoding="utf-8")
    with pytest.raises(PrioridadInvalidaError, match="orden repetido"):
        cargar_prioridad(ruta)


def _df_objeciones() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "CRNCXC": ["FC0000000001", "FC0000000001", "FC0000000002", "FC0000000003"],
            "CROREFERE": ["000050744", "000050745", "039001", "77"],
            "CRNCONOBJ": ["FA1606 // SO2104", "FA1606 // SO2104", "SO4101 // XX9999", "CO0701"],
            "SLNSERPRO": ["039001", "039001", "890201", "890201"],
            "IDRIPS": ["000123", "000123", "1", "2"],
            "CROVALOBJ": [1000.5, 1000.5, 20.0, 30.0],
            "CRDOBSERV": ["nota // otra", "", "x", "y"],
        }
    )


def test_agregar_columna_despues_de_crnconobj_sin_tocar_filas(caplog):
    df = _df_objeciones()
    with caplog.at_level(logging.WARNING, logger="glosaap"):
        out = agregar_codigo_definitivo(df, PRIORIDAD)

    cols = list(out.columns)
    assert cols[cols.index("CRNCONOBJ") + 1] == COLUMNA_DEFINITIVA
    assert out[COLUMNA_DEFINITIVA].tolist() == ["SO2104", "SO2104", REVISAR, "CO0701"]
    # Mismas filas (no une las repetidas) y demas columnas intactas.
    pd.testing.assert_frame_equal(out.drop(columns=[COLUMNA_DEFINITIVA]), df)
    # El log nombra la fila de Excel (encabezado = fila 1) y el codigo faltante.
    assert any("fila 4" in r.getMessage() and "XX9999" in r.getMessage() for r in caplog.records)


def test_agregar_recalcula_sin_duplicar():
    df = agregar_codigo_definitivo(_df_objeciones(), PRIORIDAD)
    df[COLUMNA_DEFINITIVA] = "VIEJO"
    out = agregar_codigo_definitivo(df, PRIORIDAD)
    assert list(out.columns).count(COLUMNA_DEFINITIVA) == 1
    assert out[COLUMNA_DEFINITIVA].tolist()[0] == "SO2104"


def _escribir_excel(ruta: Path, df: pd.DataFrame) -> None:
    """Escribe con openpyxl dejando codigos e identificadores como texto."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Objeciones"
    ws.append(list(df.columns))
    for fila in df.itertuples(index=False, name=None):
        ws.append(list(fila))
    otra = wb.create_sheet("Notas")
    otra.append(["sin cambios"])
    wb.save(ruta)


def test_procesar_archivo_no_sobrescribe_y_conserva_ceros(tmp_path: Path):
    entrada = tmp_path / "Objeciones_NUEVA_EPS_prueba.xlsx"
    _escribir_excel(entrada, _df_objeciones())
    original = entrada.read_bytes()

    destino, resumen = procesar_archivo(entrada, prioridad=PRIORIDAD)

    assert destino != entrada and destino.exists()
    assert entrada.read_bytes() == original
    assert resumen == {
        "total_filas": 4,
        "filas_varios_codigos": 3,
        "revisar": 1,
        "conteo_definitivo": {"SO2104": 2, "REVISAR": 1, "CO0701": 1},
        "conteo_definitivo_varios": {"SO2104": 2, "REVISAR": 1},
    }

    wb = openpyxl.load_workbook(destino)
    assert wb.sheetnames == ["Objeciones", "Notas"]
    ws = wb["Objeciones"]
    encabezado = [c.value for c in ws[1]]
    assert encabezado[encabezado.index("CRNCONOBJ") + 1] == COLUMNA_DEFINITIVA
    fila = {h: ws.cell(2, i + 1).value for i, h in enumerate(encabezado)}
    assert fila["CROREFERE"] == "000050744"
    assert fila["SLNSERPRO"] == "039001"
    assert fila["IDRIPS"] == "000123"
    assert fila["CRNCONOBJ"] == "FA1606 // SO2104"
    assert fila["CRDOBSERV"] == "nota // otra"
    assert fila["CROVALOBJ"] == 1000.5
    assert ws.max_row == 5

    # Reprocesar la salida recalcula la columna sin duplicarla.
    destino2, _ = procesar_archivo(destino, tmp_path / "otra.xlsx", PRIORIDAD)
    encabezado2 = [c.value for c in openpyxl.load_workbook(destino2)["Objeciones"][1]]
    assert encabezado2.count(COLUMNA_DEFINITIVA) == 1


def test_procesar_archivo_rechaza_salida_igual_a_entrada(tmp_path: Path):
    entrada = tmp_path / "o.xlsx"
    _escribir_excel(entrada, _df_objeciones())
    with pytest.raises(ValueError):
        procesar_archivo(entrada, entrada, PRIORIDAD)


def test_cli_imprime_resumen(tmp_path: Path, capsys):
    entrada = tmp_path / "o.xlsx"
    _escribir_excel(entrada, _df_objeciones())
    assert main([str(entrada)]) == 0
    salida = capsys.readouterr().out
    assert "Total de filas: 4" in salida
    assert "Filas con varios codigos: 3" in salida
    assert "REVISAR: 1" in salida
