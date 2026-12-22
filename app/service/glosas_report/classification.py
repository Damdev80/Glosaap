"""Clasificación de motivos, causas y tipos de servicio."""
from __future__ import annotations

import unicodedata
from typing import Any

from .model import CATEGORIA_CAUSAL_MAP, MOTIVO_GENERAL_MAP, VALID_SERVICE_TYPES


def es_devolucion(record: dict[str, Any], motivo_general_codigo: str) -> bool:
    """El tipo explícito prevalece sobre el motivo general ya clasificado."""
    tipo = str(record.get("TipoObjecion") or "").strip() or str(record.get("tipo_objecion") or "").strip()
    if not tipo:
        return motivo_general_codigo == "DE"
    normalizado = unicodedata.normalize("NFD", tipo.casefold())
    return "".join(c for c in normalizado if not unicodedata.combining(c)) == "devolucion"


def classify_categoria_causal(codigo_motivo_general: str) -> str:
    """Clasifica el motivo general en Administrativa, Contractual o Asistencial."""
    cod = str(codigo_motivo_general or "").strip().upper()
    return CATEGORIA_CAUSAL_MAP.get(cod, "Administrativa")


def classify_motivo_general(codigo: str) -> tuple[str, str]:
    """Clasifica un código de glosa (Res. 3047 o numérico DGH) en su motivo general."""
    cod = str(codigo or "").strip().upper()
    pref = cod[:2]
    if pref in MOTIVO_GENERAL_MAP:
        return pref, MOTIVO_GENERAL_MAP[pref]
    legacy_digit = {
        "1": ("FA", MOTIVO_GENERAL_MAP["FA"]),
        "2": ("TA", MOTIVO_GENERAL_MAP["TA"]),
        "3": ("SO", MOTIVO_GENERAL_MAP["SO"]),
        "4": ("AU", MOTIVO_GENERAL_MAP["AU"]),
        "5": ("CO", MOTIVO_GENERAL_MAP["CO"]),
        "6": ("CL", MOTIVO_GENERAL_MAP["CL"]),
    }
    if cod[:1] in legacy_digit:
        return legacy_digit[cod[:1]]
    return "OT", "OTROS"


def classify_tipo_servicio_fallback(servicio_nombre: str, tipo_raw: str = "") -> str:
    """Clasifica el tipo de servicio en una de las 6 categorías oficiales cuando no viene de SQL."""
    raw = str(tipo_raw or "").strip()
    if raw in VALID_SERVICE_TYPES:
        return raw
    txt = str(servicio_nombre or "").upper()
    if any(k in txt for k in ("MG", "ML", "AMP", "TAB", "CAP", "SOLUCION INY", "MEDIC", "OXIGENO")):
        return "Medicamento"
    if any(k in txt for k in ("CATETER", "JERINGA", "GUANTE", "INSUMO", "MATERIAL", "SUTURA", "PROTESIS")):
        return "Insumo"
    if any(k in txt for k in ("ESTANCIA", "HABITACION", "CAMA", "UCI", "OBSERVACION")):
        return "Estancia"
    if "CONSULTA" in txt or "INTERCONSULTA" in txt or "VISITA" in txt:
        return "Consulta"
    if any(k in txt for k in ("CIRUGIA", "APENDICECTOMIA", "ECOCARDIO", "BIOPSIA", "PROCEDIMIENTO", "RADIOGRAFIA", "LABORATORIO")):
        return "Procedimiento"
    return "Servicio"
