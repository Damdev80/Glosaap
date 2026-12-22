"""Regla de codigo unico de objecion (CRNCONOBJ_DEFINITIVO) para Nueva EPS.

Cuando un servicio viene glosado por varios conceptos, CRNCONOBJ trae varios
codigos separados por "//" (ej. "SO4101 // FA5801"). DGH necesita uno solo:
se elige el de menor numero de orden en una tabla de prioridad configurable
(``app/config/nueva_eps_prioridad_objeciones.json``).

La Resolucion 2284 de 2023 (Anexo Tecnico 3) no define prevalencia entre
causales: el orden es un criterio interno de auditoria y por eso vive en un
archivo editable, no en esta logica.

Reglas:
1. Separar por "//", quitar espacios, mayusculas, descartar partes vacias.
2. Vacio -> "".
3. Un solo codigo -> ese codigo, aunque no este en la tabla.
4. Varios -> el de menor orden (el orden de escritura no influye).
5. Varios y alguno fuera de la tabla -> "REVISAR" (se registra en el log).
6. La tabla no admite codigos ni ordenes repetidos.

Uso por linea de comandos::

    python -m app.service.processors.nueva_eps_codigo_objecion Objeciones.xlsx
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import math
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger("glosaap")

REVISAR = "REVISAR"
COLUMNA_ORIGEN = "CRNCONOBJ"
COLUMNA_DEFINITIVA = "CRNCONOBJ_DEFINITIVO"
HOJA_OBJECIONES = "Objeciones"
SEPARADOR = "//"

DEFAULT_PRIORIDAD_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "nueva_eps_prioridad_objeciones.json"
)


class PrioridadInvalidaError(ValueError):
    """La tabla de prioridad tiene codigos u ordenes repetidos o mal formados."""


# ----------------------------------------------------------------- tabla


def _normalizar_codigo(valor: Any) -> str:
    return str(valor or "").strip().upper()


def validar_prioridad(pares: Iterable[tuple[Any, Any]]) -> dict[str, int]:
    """Valida pares (codigo, orden) y devuelve la tabla normalizada.

    Lanza PrioridadInvalidaError si hay codigos u ordenes repetidos (tras
    normalizar a mayusculas), codigos vacios u ordenes no enteros.
    """
    tabla: dict[str, int] = {}
    codigo_por_orden: dict[int, str] = {}
    errores: list[str] = []
    for raw_codigo, raw_orden in pares:
        codigo = _normalizar_codigo(raw_codigo)
        if not codigo:
            errores.append("codigo vacio")
            continue
        try:
            if isinstance(raw_orden, bool):
                raise TypeError
            orden_float = float(raw_orden)
            if not orden_float.is_integer():
                raise ValueError
            orden = int(orden_float)
        except (TypeError, ValueError):
            errores.append(f"orden no entero para {codigo}: {raw_orden!r}")
            continue
        if codigo in tabla:
            errores.append(f"codigo repetido: {codigo}")
            continue
        if orden in codigo_por_orden:
            errores.append(
                f"orden repetido {orden}: {codigo_por_orden[orden]} y {codigo}"
            )
            continue
        tabla[codigo] = orden
        codigo_por_orden[orden] = codigo
    if errores:
        raise PrioridadInvalidaError("Tabla de prioridad invalida: " + "; ".join(errores))
    if not tabla:
        raise PrioridadInvalidaError("Tabla de prioridad vacia")
    return tabla


def cargar_prioridad(path: str | Path | None = None) -> dict[str, int]:
    """Carga la tabla de prioridad desde JSON o CSV.

    JSON: ``{"prioridad": {"SO2104": 1, ...}}`` o directamente ``{"SO2104": 1}``
    (las claves que empiezan por "_" se ignoran como comentarios).
    CSV: columnas ``codigo,orden``.
    Los repetidos se detectan incluso en JSON (no se pisan en silencio).
    """
    ruta = Path(path) if path else DEFAULT_PRIORIDAD_PATH
    if ruta.suffix.lower() == ".csv":
        with ruta.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            campos = {(c or "").strip().lower(): c for c in reader.fieldnames or []}
            if "codigo" not in campos or "orden" not in campos:
                raise PrioridadInvalidaError("El CSV debe tener columnas 'codigo' y 'orden'")
            pares = [(row[campos["codigo"]], row[campos["orden"]]) for row in reader]
        return validar_prioridad(pares)

    def _pares_hook(pares: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
        return pares

    with ruta.open(encoding="utf-8") as fh:
        raw = json.load(fh, object_pairs_hook=_pares_hook)
    # raw es una lista de pares; si trae la clave "prioridad", usar su contenido.
    for clave, valor in raw:
        if clave == "prioridad":
            raw = valor
            break
    pares = [(c, o) for c, o in raw if not str(c).startswith("_")]
    return validar_prioridad(pares)


# ----------------------------------------------------------------- regla


def separar_codigos(crnconobj: Any) -> list[str]:
    """Separa CRNCONOBJ por "//" y normaliza; descarta partes vacias."""
    if crnconobj is None or (isinstance(crnconobj, float) and math.isnan(crnconobj)):
        return []
    return [p for p in (_normalizar_codigo(x) for x in str(crnconobj).split(SEPARADOR)) if p]


def codigos_fuera_de_tabla(crnconobj: Any, prioridad: Mapping[str, int]) -> list[str]:
    """Codigos de una fila con varios conceptos que no estan en la tabla."""
    codigos = separar_codigos(crnconobj)
    if len(codigos) < 2:
        return []
    return [c for c in dict.fromkeys(codigos) if c not in prioridad]


def elegir_codigo(crnconobj: str, prioridad: dict) -> str:
    """Devuelve el codigo definitivo de CRNCONOBJ segun la tabla de prioridad."""
    codigos = separar_codigos(crnconobj)
    if not codigos:
        return ""
    if len(codigos) == 1:
        return codigos[0]
    if any(c not in prioridad for c in codigos):
        return REVISAR
    return min(codigos, key=lambda c: prioridad[c])


# ----------------------------------------------------------------- DataFrame


def agregar_codigo_definitivo(
    df: pd.DataFrame,
    prioridad: Mapping[str, int] | None = None,
    *,
    fila_inicial: int = 2,
) -> pd.DataFrame:
    """Devuelve una copia de df con CRNCONOBJ_DEFINITIVO justo despues de CRNCONOBJ.

    No toca ninguna otra columna ni une o elimina filas. Si la columna ya
    existe, se recalcula sin duplicarla. ``fila_inicial`` es el numero de fila
    de Excel de la primera fila de datos (para el log de REVISAR).
    """
    if COLUMNA_ORIGEN not in df.columns:
        raise KeyError(f"Falta la columna {COLUMNA_ORIGEN}")
    tabla = dict(prioridad) if prioridad is not None else cargar_prioridad()

    out = df.drop(columns=[COLUMNA_DEFINITIVA], errors="ignore").copy()
    definitivos: list[str] = []
    for pos, valor in enumerate(out[COLUMNA_ORIGEN].tolist()):
        codigo = elegir_codigo(valor, tabla)
        if codigo == REVISAR:
            ref = out["CROREFERE"].iloc[pos] if "CROREFERE" in out.columns else ""
            logger.warning(
                "CRNCONOBJ_DEFINITIVO=REVISAR fila %s (CROREFERE=%s): codigos fuera de "
                "la tabla de prioridad %s en %r",
                pos + fila_inicial,
                ref,
                codigos_fuera_de_tabla(valor, tabla),
                valor,
            )
        definitivos.append(codigo)
    out.insert(out.columns.get_loc(COLUMNA_ORIGEN) + 1, COLUMNA_DEFINITIVA, definitivos)
    return out


def resumir(df: pd.DataFrame) -> dict[str, Any]:
    """Resumen: total de filas, filas con varios codigos, conteos y REVISAR."""
    varios = df[COLUMNA_ORIGEN].map(lambda v: len(separar_codigos(v)) > 1)
    definitivos = df[COLUMNA_DEFINITIVA].astype(str)
    conteo = Counter(c for c in definitivos if c)
    conteo_varios = Counter(definitivos[varios])
    return {
        "total_filas": int(len(df)),
        "filas_varios_codigos": int(varios.sum()),
        "revisar": int((definitivos == REVISAR).sum()),
        "conteo_definitivo": dict(conteo.most_common()),
        "conteo_definitivo_varios": dict(conteo_varios.most_common()),
    }


# ----------------------------------------------------------------- archivo


def _ruta_salida(entrada: Path) -> Path:
    return entrada.with_name(f"{entrada.stem}_definitivo{entrada.suffix or '.xlsx'}")


def procesar_archivo(
    entrada: str | Path,
    salida: str | Path | None = None,
    prioridad: Mapping[str, int] | None = None,
    hoja: str = HOJA_OBJECIONES,
) -> tuple[Path, dict[str, Any]]:
    """Agrega CRNCONOBJ_DEFINITIVO a la hoja de objeciones y guarda un archivo nuevo.

    Los valores se leen tal cual vienen en Excel (dtype=object, sin convertir
    textos a NaN): los codigos e identificadores guardados como texto conservan
    sus ceros a la izquierda. Las demas hojas se copian sin cambios. Nunca
    sobrescribe el archivo de entrada.
    """
    entrada = Path(entrada)
    destino = Path(salida) if salida else _ruta_salida(entrada)
    if destino.resolve() == entrada.resolve():
        raise ValueError("La salida no puede ser el mismo archivo de entrada")

    hojas = pd.read_excel(
        entrada, sheet_name=None, dtype=object, keep_default_na=False, na_values=[]
    )
    nombre_hoja = next((n for n in hojas if n.strip().lower() == hoja.lower()), None)
    if nombre_hoja is None:
        raise KeyError(f"No existe la hoja '{hoja}' en {entrada.name}")

    resultado = agregar_codigo_definitivo(hojas[nombre_hoja], prioridad)
    hojas[nombre_hoja] = resultado

    destino.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(destino, engine="openpyxl") as writer:
        for nombre, frame in hojas.items():
            frame.to_excel(writer, sheet_name=nombre, index=False)
    return destino, resumir(resultado)


def formatear_resumen(resumen: Mapping[str, Any]) -> str:
    lineas = [
        f"Total de filas: {resumen['total_filas']}",
        f"Filas con varios codigos: {resumen['filas_varios_codigos']}",
        f"REVISAR: {resumen['revisar']}",
        "Codigo definitivo en filas con varios codigos:",
    ]
    lineas += [f"  {c}: {n}" for c, n in resumen["conteo_definitivo_varios"].items()]
    lineas.append("Codigo definitivo (todas las filas):")
    lineas += [f"  {c}: {n}" for c, n in resumen["conteo_definitivo"].items()]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("entrada", help="Excel de objeciones (hoja 'Objeciones')")
    parser.add_argument("-o", "--salida", help="Archivo de salida (por defecto <entrada>_definitivo.xlsx)")
    parser.add_argument("-p", "--prioridad", help="Tabla de prioridad JSON o CSV")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    destino, resumen = procesar_archivo(
        args.entrada, args.salida, cargar_prioridad(args.prioridad)
    )
    print(formatear_resumen(resumen))
    print(f"Archivo generado: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
