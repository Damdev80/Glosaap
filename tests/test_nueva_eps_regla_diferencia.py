"""Regla: CUPS repetido con otro concepto cuyo valor explica la diferencia con radicación."""
from __future__ import annotations

import pandas as pd

from app.service.processors.nueva_eps_processor import NuevaEpsProcessor

U = NuevaEpsProcessor._unificar_por_diferencia


def _fila(cups, glosa, valor, nota=""):
    return {"codigo_servicio": cups, "codigo_glosa": glosa, "_val_num": float(valor),
            "descripcion_nota_aclaratoria": nota}


def test_quita_el_repetido_que_vale_la_diferencia_y_une_conceptos():
    rows = [_fila("890201", "1101", 80000, "n1"), _fila("890201", "1203", 50000, "n2"),
            _fila("993501", "1101", 50000)]
    out = U(rows, 50000)
    assert len(out) == 2
    principal = next(r for r in out if r["codigo_servicio"] == "890201")
    assert principal["_val_num"] == 80000
    assert principal["codigo_glosa"] == "1101 // 1203"
    assert principal["descripcion_nota_aclaratoria"] == "n1 // n2"
    assert principal["estado_validacion_factura"] == "DUPLICADO_DIFERENCIA_UNIFICADO"
    # El 993501 vale lo mismo pero no está repetido: no se toca.
    assert any(r["codigo_servicio"] == "993501" for r in out)


def test_tolerancia_de_un_peso():
    rows = [_fila("A", "1", 100), _fila("A", "2", 40.5)]
    assert len(U(rows, 41)) == 1


def test_varios_cups_repetidos_suman_la_diferencia():
    rows = [_fila("A", "1", 100), _fila("A", "2", 30), _fila("B", "1", 200), _fila("B", "3", 20)]
    out = U(rows, 50)
    assert [r["_val_num"] for r in out] == [100, 200]
    assert [r["codigo_glosa"] for r in out] == ["1 // 2", "1 // 3"]


def test_sin_coincidencia_no_toca():
    rows = [_fila("A", "1", 100), _fila("A", "2", 30)]
    assert U(rows, 55) is rows


def test_ambiguo_no_toca():
    # Quitar 30 de A o 30 de B: dos resultados distintos -> revisión manual.
    rows = [_fila("A", "1", 100), _fila("A", "2", 30), _fila("B", "1", 100), _fila("B", "3", 30)]
    assert U(rows, 30) is rows


def test_conserva_al_menos_una_fila_por_cups():
    rows = [_fila("A", "1", 25), _fila("A", "2", 25)]
    assert U(rows, 50) is rows


def test_mismos_valores_en_el_mismo_cups_no_es_ambiguo():
    rows = [_fila("A", "1", 100), _fila("A", "2", 30), _fila("A", "3", 30)]
    out = U(rows, 30)
    assert len(out) == 2 and out[0]["codigo_glosa"] == "1 // 2"


def test_flujo_validacion_factura_queda_conciliada_tras_unificar():
    proc = NuevaEpsProcessor.__new__(NuevaEpsProcessor)
    glosas = pd.DataFrame([
        {"numero_factura": "FE123", "codigo_servicio": "890201", "codigo_glosa": "1101", "valor_glosa": "80000",
         "descripcion_nota_aclaratoria": "a"},
        {"numero_factura": "FE123", "codigo_servicio": "890201", "codigo_glosa": "1203", "valor_glosa": "50000",
         "descripcion_nota_aclaratoria": "b"},
        {"numero_factura": "FE123", "codigo_servicio": "993501", "codigo_glosa": "1101", "valor_glosa": "50000",
         "descripcion_nota_aclaratoria": "c"},
        {"numero_factura": "FE999", "codigo_servicio": "1", "codigo_glosa": "1101", "valor_glosa": "10",
         "descripcion_nota_aclaratoria": ""},
    ])
    rad = pd.DataFrame([{"numero_factura": "FE123", "valor_objecion": "130000"},
                        {"numero_factura": "FE999", "valor_objecion": "10"}])
    clean, val = proc._validar_y_unificar_duplicados(glosas, rad, {})
    estados = dict(zip(val["numero_factura"], val["estado"], strict=True))
    assert estados["FE123"] == "CONCILIADA_TRAS_UNIFICAR"
    assert estados["FE999"] == "CONCILIADA"
    fe = clean[clean["numero_factura"] == "FE123"]
    assert len(fe) == 2 and round(fe["_val_num"].sum()) == 130000
