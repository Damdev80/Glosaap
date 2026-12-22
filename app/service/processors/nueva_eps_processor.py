"""Procesador de glosas para Nueva EPS (SABI): validacion cruzada, cascada SQL, homologador y Objeciones."""
from __future__ import annotations

import os
import re
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import TYPE_CHECKING, Any

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.config.settings import HOMOLOGADOR_FILES, logger
from app.service.processors.base_processor import BaseProcessor
from app.service.processors.nueva_eps_codigo_objecion import (
    COLUMNA_DEFINITIVA,
    REVISAR,
    agregar_codigo_definitivo,
    cargar_prioridad,
    codigos_fuera_de_tabla,
)
from app.service.processors.previsora_processor import (
    GENUSUARIO4_FIJO,
    OBJECIONES_COLUMNS,
)

if TYPE_CHECKING:
    from app.service.dgh_sql_provider import DghSqlGlosasProvider


def _norm_text(value: Any) -> str:
    """Normaliza texto a mayusculas sin tildes ni caracteres especiales."""
    txt = str(value or "").strip().upper()
    txt = "".join(
        c for c in unicodedata.normalize("NFKD", txt) if not unicodedata.combining(c)
    )
    txt = re.sub(r"[^A-Z0-9\s]", " ", txt)
    return " ".join(txt.split())


def _norm_code(value: Any) -> str:
    """Limpia espacios y guiones para comparacion de codigos Nivel 1."""
    txt = str(value or "").strip().upper()
    if txt.endswith(".0"):
        txt = txt[:-2]
    return re.sub(r"[\s\-_.]", "", txt)


def _read_sabi_table(path: str) -> pd.DataFrame:
    """Lee un archivo SABI (.xlsx o .csv) preservando texto."""
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm"):
        return pd.read_excel(p, dtype=str, keep_default_na=False)
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(
                p,
                sep=None,
                engine="python",
                encoding=enc,
                dtype=str,
                keep_default_na=False,
            )
        except Exception:
            continue
    return pd.read_csv(p, dtype=str, keep_default_na=False)


# Observacion fija de cabecera para las objeciones de Nueva EPS (FACTRAMED/SABI).
CROOBSERV_NUEVA_EPS = "REG, GLOSA REPORTADA EN PLATAFORMA FACTRAMED"
# Subcarpeta (dentro de la carpeta de Nueva EPS) donde va el archivo de Objeciones.
OBJECIONES_SUBDIR = "OBJECIONES"


class NuevaEpsProcessor(BaseProcessor):
    """Procesador para archivos SABI de Nueva EPS (Glosas por servicio + Radicacion)."""

    def __init__(
        self,
        homologador_path: str | None = None,
        sql_provider: DghSqlGlosasProvider | None = None,
    ):
        resolved_homo = homologador_path or HOMOLOGADOR_FILES.get("nueva_eps")
        super().__init__(resolved_homo)
        self.sql_provider = sql_provider
        self._last_validacion_df: pd.DataFrame | None = None
        self._last_objeciones_df: pd.DataFrame | None = None
        # Pendientes para revision manual (hojas del archivo Pendientes_NUEVA_EPS_*).
        self._last_sin_homologar_df: pd.DataFrame | None = None
        self._last_revisar_df: pd.DataFrame | None = None
        self._homologador_exact: dict[str, str] = {}
        self._homologador_norm: dict[str, str] = {}

    def load_homologador(self) -> bool:
        """Carga nueva_eps_homologador.xlsx (codigo_servicio -> Codigo homologado)."""
        if not self.homologador_path or not os.path.exists(self.homologador_path):
            logger.warning("Homologador Nueva EPS no encontrado: %s", self.homologador_path)
            return False

        try:
            df = pd.read_excel(self.homologador_path, dtype=str, keep_default_na=False)
            self.homologador_df = df
            col_src = None
            col_dst = None
            for col in df.columns:
                cl = str(col).strip().lower()
                if "codigo_servicio" in cl or "origen" in cl or cl == "codigo":
                    col_src = col
                elif "homologado" in cl or "dgh" in cl:
                    col_dst = col

            if col_src is None or col_dst is None:
                if len(df.columns) >= 2:
                    col_src, col_dst = df.columns[0], df.columns[1]
                else:
                    return False

            self._homologador_exact.clear()
            self._homologador_norm.clear()
            for _, row in df.iterrows():
                src = str(row[col_src] or "").strip().upper()
                dst = str(row[col_dst] or "").strip()
                if src and dst:
                    self._homologador_exact[src] = dst
                    self._homologador_norm[_norm_code(src)] = dst
            return True
        except Exception as exc:
            logger.error("Error cargando homologador Nueva EPS: %s", exc)
            return False

    def identify_files(self, file_paths: list[str]) -> dict[str, str | None]:
        """Identifica archivo de glosas_servicio y radicacion (detalle facturas)."""
        found: dict[str, str | None] = {"glosas_servicio": None, "radicacion": None}
        for fp in file_paths:
            name = os.path.basename(fp).lower()
            try:
                df_head = _read_sabi_table(fp).head(1)
                cols = {str(c).strip().lower() for c in df_head.columns}
            except Exception:
                cols = set()

            if (
                "glosas_servicio" in name
                or {"codigo_glosa", "codigo_servicio"}.issubset(cols)
                or ("item_id" in cols and "valor_glosa" in cols)
            ):
                found["glosas_servicio"] = fp
            elif "radicacion" in name or "valor_objecion" in cols:
                found["radicacion"] = fp
        return found

    def validate_files(self, identified_files: dict[str, str | None]) -> tuple[bool, list[str]]:
        if not identified_files.get("glosas_servicio"):
            return False, ["Falta el archivo de 'Glosas por servicio (item)' de SABI."]
        return True, []

    def extract_data(self, identified_files: dict[str, str | None]) -> dict[str, pd.DataFrame]:
        data: dict[str, pd.DataFrame] = {}
        gs_path = identified_files.get("glosas_servicio")
        if gs_path:
            data["glosas_servicio"] = _read_sabi_table(gs_path)
        rad_path = identified_files.get("radicacion")
        if rad_path:
            data["radicacion"] = _read_sabi_table(rad_path)
        return data

    def _fechas_notificacion_por_factura(self, df_rad: pd.DataFrame | None) -> dict[str, str]:
        """Mapa factura -> fecha_notificacion (D/M/A) del reporte de radicacion.

        Si una factura aparece varias veces, usa la primera fecha no vacia.
        """
        if df_rad is None or df_rad.empty:
            return {}
        cols = {str(c).strip().lower(): c for c in df_rad.columns}
        col_fac, col_fecha = cols.get("numero_factura"), cols.get("fecha_notificacion")
        if col_fac is None or col_fecha is None:
            logger.warning(
                "Reporte de radicacion Nueva EPS sin columna 'numero_factura' o "
                "'fecha_notificacion'; CROFECOBJ queda vacio"
            )
            return {}
        fechas: dict[str, str] = {}
        for fac, fecha in zip(df_rad[col_fac], df_rad[col_fecha], strict=True):
            clave = str(fac or "").strip().upper()
            if clave and clave not in fechas:
                valor = self._formatear_fecha_dmy(fecha)
                if valor:
                    fechas[clave] = valor
        return fechas

    def _lookup_homologador(self, codigo_servicio: str) -> str:
        raw = str(codigo_servicio or "").strip().upper()
        if raw in self._homologador_exact:
            return self._homologador_exact[raw]
        norm = _norm_code(raw)
        return self._homologador_norm.get(norm, "")

    def _fetch_sql_items_map(self, facturas: list[str]) -> dict[str, list[dict[str, Any]]]:
        """Consulta SQL Server por factura unica si hay conectividad disponible."""
        result: dict[str, list[dict[str, Any]]] = {}
        provider = self.sql_provider
        if provider is None:
            try:
                from app.service.dgh_sql_provider import DghSqlGlosasProvider

                provider = DghSqlGlosasProvider(timeout=8)
                test = provider.test_connection()
                if not test.get("ok"):
                    return result
            except Exception:
                return result

        for fac in facturas:
            crncxc = self._formatear_crncxc(fac)
            if not crncxc or crncxc in result:
                continue
            try:
                result[crncxc] = provider.fetch_factura_items(crncxc)
            except Exception as exc:
                logger.debug("No se pudo consultar SQL para %s: %s", crncxc, exc)
                result[crncxc] = []
        return result

    def _validar_y_unificar_duplicados(
        self,
        df_glosas: pd.DataFrame,
        df_rad: pd.DataFrame | None,
        sql_items_by_fac: dict[str, list[dict[str, Any]]],
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Valida suma de items vs valor_objecion de radicacion y unifica duplicados."""
        work = df_glosas.copy()
        val_col = "valor_glosa" if "valor_glosa" in work.columns else "valor_glosado"
        work["_val_num"] = work[val_col].apply(self._obtener_valor_numerico)

        rad_map: dict[str, float] = {}
        if df_rad is not None and not df_rad.empty and "numero_factura" in df_rad.columns:
            obj_col = "valor_objecion" if "valor_objecion" in df_rad.columns else "valor_factura"
            for _, r in df_rad.iterrows():
                fac = str(r.get("numero_factura") or "").strip().upper()
                if fac:
                    rad_map[fac] = rad_map.get(fac, 0.0) + self._obtener_valor_numerico(
                        r.get(obj_col)
                    )

        unified_rows: list[dict[str, Any]] = []
        validation_rows: list[dict[str, Any]] = []

        for fac, grp in work.groupby("numero_factura", sort=False):
            fac_key = str(fac or "").strip().upper()
            crncxc = self._formatear_crncxc(fac_key)
            sum_items = round(float(grp["_val_num"].sum()), 2)
            has_rad = fac_key in rad_map
            val_obj = round(float(rad_map.get(fac_key, sum_items)), 2)
            concilia = (not has_rad) or (abs(sum_items - val_obj) <= 1.0)

            rows_list = grp.to_dict("records")
            if concilia or len(rows_list) <= 1:
                for row in rows_list:
                    row["estado_validacion_factura"] = (
                        "OK" if has_rad and concilia else ("SIN_RADICACION" if not has_rad else "DIFERENCIA")
                    )
                    unified_rows.append(row)
                validation_rows.append(
                    {
                        "numero_factura": fac_key,
                        "crncxc": crncxc,
                        "items_originales": len(rows_list),
                        "items_unificados": len(rows_list),
                        "suma_items_original": sum_items,
                        "suma_items_final": sum_items,
                        "valor_objecion_radicacion": val_obj if has_rad else None,
                        "estado": "CONCILIADA" if (has_rad and concilia) else ("SIN_RADICACION" if not has_rad else "DIFERENCIA_SIN_DUPLICADOS"),
                    }
                )
                continue

            # No concilia: agrupar duplicados por (item_id or codigo_servicio, valor_redondeado)
            sql_items = sql_items_by_fac.get(crncxc, [])
            dedup_groups: dict[tuple[str, float], list[dict[str, Any]]] = {}
            for row in rows_list:
                item_key = str(row.get("item_id") or row.get("codigo_servicio") or "").strip()
                val_key = round(float(row["_val_num"]), 2)
                dedup_groups.setdefault((item_key, val_key), []).append(row)

            kept_rows: list[dict[str, Any]] = []
            for (_ikey, val_key), dup_list in dedup_groups.items():
                if len(dup_list) == 1:
                    r0 = dup_list[0]
                    r0["estado_validacion_factura"] = "OK_UNIFICADO"
                    kept_rows.append(r0)
                    continue

                # Unificar conceptos de filas duplicadas con mismo valor en la misma factura
                base = dict(dup_list[0])
                cods = []
                notas = []
                for d in dup_list:
                    c = str(d.get("codigo_glosa") or "").strip()
                    n = str(d.get("descripcion_nota_aclaratoria") or "").strip()
                    if c and c not in cods:
                        cods.append(c)
                    if n and n not in notas:
                        notas.append(n)
                base["codigo_glosa"] = " // ".join(cods)
                base["descripcion_nota_aclaratoria"] = " // ".join(notas)

                # Validar valor contra SQL Server si hay items facturados cargados
                if sql_items:
                    matched_sql = any(
                        abs(float(si.get("ValorTotalEntidad") or 0) - val_key) <= 100
                        or abs(float(si.get("ValorUnitarioEntidad") or 0) - val_key) <= 100
                        for si in sql_items
                    )
                    base["estado_validacion_factura"] = (
                        "DUPLICADO_UNIFICADO_SQL_OK" if matched_sql else "DUPLICADO_UNIFICADO"
                    )
                else:
                    base["estado_validacion_factura"] = "DUPLICADO_UNIFICADO"
                kept_rows.append(base)

            sum_final = round(sum(float(r["_val_num"]) for r in kept_rows), 2)
            unified_rows.extend(kept_rows)
            validation_rows.append(
                {
                    "numero_factura": fac_key,
                    "crncxc": crncxc,
                    "items_originales": len(rows_list),
                    "items_unificados": len(kept_rows),
                    "suma_items_original": sum_items,
                    "suma_items_final": sum_final,
                    "valor_objecion_radicacion": val_obj,
                    "estado": (
                        "CONCILIADA_TRAS_UNIFICAR"
                        if abs(sum_final - val_obj) <= 1.0
                        else "DIFERENCIA_REVISAR"
                    ),
                }
            )

        return pd.DataFrame(unified_rows), pd.DataFrame(validation_rows)

    def _match_sql_cascade(
        self,
        codigo_servicio: str,
        codigo_homologado: str,
        descripcion: str,
        valor_glosa: float,
        sql_items: list[dict[str, Any]],
        used_oids: set[Any],
    ) -> tuple[dict[str, Any] | None, str]:
        """Logica de homologacion en cascada de 3 niveles sobre SLNSERPRO."""
        disponibles = [it for it in sql_items if it.get("OidSerPro") not in used_oids]
        if not disponibles:
            return None, "Sin cruce SQL"

        # Nivel 1: Codigo de servicio/producto (IPS o CUPS, limpiando espacios/guiones)
        target_codes = {c for c in (_norm_code(codigo_servicio), _norm_code(codigo_homologado)) if c}
        if target_codes:
            cand_n1 = [
                it
                for it in disponibles
                if _norm_code(it.get("CodigoIPS_Producto")) in target_codes
                or _norm_code(it.get("CodigoCUPS")) in target_codes
            ]
            if cand_n1:
                best = min(
                    cand_n1,
                    key=lambda it: min(
                        abs(float(it.get("ValorTotalEntidad") or 0) - valor_glosa),
                        abs(float(it.get("ValorUnitarioEntidad") or 0) - valor_glosa),
                    ),
                )
                return best, "Nivel 1 (Codigo)"

        # Nivel 2: Valor de glosa (tolerancia +/- $100)
        cand_n2 = [
            it
            for it in disponibles
            if abs(float(it.get("ValorTotalEntidad") or 0) - valor_glosa) <= 100.0
            or abs(float(it.get("ValorUnitarioEntidad") or 0) - valor_glosa) <= 100.0
        ]
        if cand_n2:
            best = min(
                cand_n2,
                key=lambda it: min(
                    abs(float(it.get("ValorTotalEntidad") or 0) - valor_glosa),
                    abs(float(it.get("ValorUnitarioEntidad") or 0) - valor_glosa),
                ),
            )
            return best, "Nivel 2 (Valor)"

        # Nivel 3: Nombre normalizado (similitud >= 75%)
        desc_norm = _norm_text(descripcion)
        if desc_norm:
            best_item = None
            best_ratio = 0.0
            for it in disponibles:
                sql_name = _norm_text(it.get("NombreServicioProducto"))
                if not sql_name:
                    continue
                if desc_norm in sql_name or sql_name in desc_norm:
                    ratio = 0.90
                else:
                    ratio = SequenceMatcher(None, desc_norm, sql_name).ratio()
                if ratio >= 0.75 and ratio > best_ratio:
                    best_ratio = ratio
                    best_item = it
            if best_item is not None:
                return best_item, f"Nivel 3 (Nombre {int(best_ratio * 100)}%)"

        return None, "Sin cruce SQL"

    def homologate(self, data: dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Ejecuta validacion, cascada SQL de 3 niveles, homologacion Excel y Objeciones."""
        df_glosas = data["glosas_servicio"]
        df_rad = data.get("radicacion")

        facturas_unicas = sorted(
            {str(v or "").strip() for v in df_glosas["numero_factura"] if str(v or "").strip()}
        )
        sql_items_by_fac = self._fetch_sql_items_map(facturas_unicas)

        df_clean, df_validacion = self._validar_y_unificar_duplicados(
            df_glosas, df_rad, sql_items_by_fac
        )
        self._last_validacion_df = df_validacion

        used_by_fac: dict[str, set[Any]] = {}
        homologados: list[str] = []
        oid_serpros: list[str] = []
        codigos_sql: list[str] = []
        cencos_list: list[str] = []
        niveles: list[str] = []

        for _, row in df_clean.iterrows():
            fac = str(row.get("numero_factura") or "").strip()
            crncxc = self._formatear_crncxc(fac)
            cod_srv = str(row.get("codigo_servicio") or "").strip()
            desc = str(row.get("descripcion") or "").strip()
            val_glosa = float(row.get("_val_num") or 0.0)

            cod_homo = self._lookup_homologador(cod_srv)
            sql_items = sql_items_by_fac.get(crncxc, [])
            used_oids = used_by_fac.setdefault(crncxc, set())

            matched_item, nivel = self._match_sql_cascade(
                cod_srv,
                cod_homo,
                desc,
                val_glosa,
                sql_items,
                used_oids,
            )
            if matched_item is not None:
                oid = matched_item.get("OidSerPro")
                used_oids.add(oid)
                oid_serpros.append(str(oid or ""))
                codigos_sql.append(str(matched_item.get("CodigoIPS_Producto") or "").strip())
                cencos_list.append(str(matched_item.get("CodigoCentroCosto") or ""))
            else:
                oid_serpros.append("")
                codigos_sql.append("")
                cencos_list.append("")

            homologados.append(cod_homo)
            niveles.append(nivel)

        df_clean["Codigo homologado"] = homologados
        df_clean["OidSerPro_SQL"] = oid_serpros
        df_clean["CodigoDGH_SQL"] = codigos_sql
        df_clean["CodigoCentroCosto_SQL"] = cencos_list
        df_clean["Nivel_Cruce_SQL"] = niveles

        # Construir archivo estandar de Objeciones (15 columnas)
        df_obj = pd.DataFrame(index=df_clean.index)
        df_obj["CRNCXC"] = df_clean["numero_factura"].apply(self._formatear_crncxc)
        # CDCONSEC cuenta facturas, no lineas: todas las filas de una factura
        # comparten consecutivo (mismo estandar que Previsora/Sanitas/Coosalud).
        consecutivo = {f: i + 1 for i, f in enumerate(pd.unique(df_obj["CRNCXC"]))}
        df_obj["CDCONSEC"] = df_obj["CRNCXC"].map(consecutivo)
        # CDFECDOC = fecha en que se realiza el proceso (D/M/AAAA sin ceros).
        ahora = datetime.now()
        df_obj["CDFECDOC"] = f"{ahora.day}/{ahora.month}/{ahora.year}"
        # CROFECOBJ = fecha_notificacion del reporte de radicacion (por factura).
        fechas_notif = self._fechas_notificacion_por_factura(df_rad)
        df_obj["CROFECOBJ"] = df_clean["numero_factura"].map(
            lambda f: fechas_notif.get(str(f or "").strip().upper(), "")
        )
        sin_fecha = sorted(
            {
                str(f or "").strip()
                for f, fecha in zip(df_clean["numero_factura"], df_obj["CROFECOBJ"], strict=True)
                if not fecha
            }
        )
        if sin_fecha:
            logger.warning(
                "Nueva EPS: %d factura(s) sin fecha_notificacion en el reporte de "
                "radicacion; CROFECOBJ queda vacio: %s",
                len(sin_fecha),
                ", ".join(sin_fecha[:20]) + (" ..." if len(sin_fecha) > 20 else ""),
            )
        df_obj["CROREFERE"] = ""
        df_obj["CROOBSERV"] = CROOBSERV_NUEVA_EPS
        df_obj["CROCLAOBJ"] = 0
        df_obj["CRNCLAOBJ"] = ""
        df_obj["GENUSUARIO4"] = GENUSUARIO4_FIJO
        df_obj["CRNCONOBJ"] = df_clean["codigo_glosa"].astype(str)
        # SLNSERPRO = codigo de servicio DGH (homologado; si no hay, el codigo
        # DGH del item cruzado en SQL). Nunca el OID interno ni el codigo EPS crudo.
        df_obj["SLNSERPRO"] = [
            homo or sql_cod
            for homo, sql_cod in zip(
                df_clean["Codigo homologado"], df_clean["CodigoDGH_SQL"], strict=True
            )
        ]
        sin_codigo = int((df_obj["SLNSERPRO"] == "").sum())
        if sin_codigo:
            logger.warning(
                "Nueva EPS: %d fila(s) sin codigo DGH (ni homologador ni cruce SQL); "
                "SLNSERPRO queda vacio",
                sin_codigo,
            )
        df_obj["CTNCENCOS"] = ""
        df_obj["IDRIPS"] = ""
        df_obj["CROVALOBJ"] = df_clean["_val_num"]
        df_obj["CRDOBSERV"] = df_clean.get("descripcion_nota_aclaratoria", "")

        # CRNCONOBJ depurado: un solo codigo por fila segun la tabla de prioridad
        # configurable ("A // B" -> el de mayor prioridad, o REVISAR). No une filas.
        con_definitivo = agregar_codigo_definitivo(
            df_obj[OBJECIONES_COLUMNS], cargar_prioridad()
        )
        con_definitivo["CRNCONOBJ"] = con_definitivo[COLUMNA_DEFINITIVA]
        self._last_objeciones_df = con_definitivo[OBJECIONES_COLUMNS]
        self._construir_pendientes(df_clean, df_obj, con_definitivo)
        return self._drop_internal_columns(df_clean)

    def _construir_pendientes(
        self,
        df_clean: pd.DataFrame,
        df_obj: pd.DataFrame,
        con_definitivo: pd.DataFrame,
    ) -> None:
        """Arma las listas que Cartera revisa a mano.

        - Sin homologar: filas cuyo codigo_servicio no esta en el homologador
          (SLNSERPRO vino del cruce SQL o quedo vacio).
        - CRNCONOBJ a revisar: filas con varios codigos y alguno fuera de la
          tabla de prioridad (CRNCONOBJ = REVISAR).
        ``Fila_Objeciones`` es la fila del Excel de Objeciones (encabezado = 1).
        """
        prioridad = cargar_prioridad()
        filas_excel = list(range(2, len(df_obj) + 2))
        base = pd.DataFrame(
            {
                "Fila_Objeciones": filas_excel,
                "CRNCXC": df_obj["CRNCXC"].tolist(),
                "numero_factura": df_clean["numero_factura"].tolist(),
                "codigo_servicio": df_clean.get("codigo_servicio", pd.Series("", index=df_clean.index)).tolist(),
                "descripcion": df_clean.get("descripcion", pd.Series("", index=df_clean.index)).tolist(),
                "CROVALOBJ": df_obj["CROVALOBJ"].tolist(),
            }
        )

        homologados = df_clean["Codigo homologado"].astype(str).str.strip().tolist()
        slnserpro = df_obj["SLNSERPRO"].astype(str).tolist()
        mask_sin_homo = [not h for h in homologados]
        sin_homo = base[mask_sin_homo].copy()
        sin_homo["SLNSERPRO"] = [v for v, m in zip(slnserpro, mask_sin_homo, strict=True) if m]
        sin_homo["Estado"] = [
            "Sin codigo DGH (SLNSERPRO vacio)" if not v else "Tomado del cruce SQL (validar)"
            for v in sin_homo["SLNSERPRO"]
        ]
        sin_homo["Nivel_Cruce_SQL"] = [
            v for v, m in zip(df_clean["Nivel_Cruce_SQL"], mask_sin_homo, strict=True) if m
        ]
        self._last_sin_homologar_df = sin_homo.reset_index(drop=True)

        originales = df_clean["codigo_glosa"].astype(str).tolist()
        mask_revisar = [v == REVISAR for v in con_definitivo[COLUMNA_DEFINITIVA].tolist()]
        revisar = base[mask_revisar].copy()
        revisar["CRNCONOBJ_original"] = [o for o, m in zip(originales, mask_revisar, strict=True) if m]
        revisar["Codigos_fuera_de_tabla"] = [
            ", ".join(codigos_fuera_de_tabla(o, prioridad)) for o in revisar["CRNCONOBJ_original"]
        ]
        self._last_revisar_df = revisar.reset_index(drop=True)

    def resumen_pendientes(self) -> dict[str, int]:
        """Conteos de pendientes de la ultima homologacion (para el mensaje de estado)."""
        sin_homo = self._last_sin_homologar_df
        revisar = self._last_revisar_df
        return {
            "sin_homologar": 0 if sin_homo is None else len(sin_homo),
            "sin_codigo_dgh": 0
            if sin_homo is None
            else int((sin_homo["SLNSERPRO"] == "").sum()),
            "codigos_servicio_sin_homologar": 0
            if sin_homo is None
            else int(sin_homo["codigo_servicio"].astype(str).str.strip().nunique()),
            "revisar": 0 if revisar is None else len(revisar),
        }

    def save_results(
        self,
        df: pd.DataFrame,
        output_dir: str,
        fecha_inicio: str | None = None,
        fecha_fin: str | None = None,
    ) -> list[str]:
        """Guarda Consolidado + Validacion_Facturas y Objeciones_NUEVA_EPS_*.xlsx."""
        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        saved: list[str] = []

        consolidado_path = os.path.join(output_dir, f"NUEVA_EPS_consolidado_{ts}.xlsx")
        with pd.ExcelWriter(consolidado_path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Consolidado", index=False)
            if self._last_validacion_df is not None and not self._last_validacion_df.empty:
                self._last_validacion_df.to_excel(
                    writer, sheet_name="Validacion_Facturas", index=False
                )
        saved.append(consolidado_path)

        if self._last_objeciones_df is not None and not self._last_objeciones_df.empty:
            obj_dir = os.path.join(output_dir, OBJECIONES_SUBDIR)
            try:
                os.makedirs(obj_dir, exist_ok=True)
            except OSError as exc:
                logger.warning(
                    "No se pudo crear %s (%s); Objeciones se guarda en %s",
                    obj_dir,
                    exc,
                    output_dir,
                )
                obj_dir = output_dir
            obj_path = os.path.join(obj_dir, f"Objeciones_NUEVA_EPS_{ts}.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Objeciones"
            fill = PatternFill(start_color="188DCC", end_color="188DCC", fill_type="solid")
            font = Font(bold=True, color="FFFFFF", size=10)
            columnas = list(self._last_objeciones_df.columns)
            ws.append(columnas)
            for idx in range(1, len(columnas) + 1):
                c = ws.cell(row=1, column=idx)
                c.fill = fill
                c.font = font
                c.alignment = Alignment(horizontal="center", vertical="center")
            for row in self._last_objeciones_df.itertuples(index=False, name=None):
                ws.append(list(row))
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = (
                f"A1:{get_column_letter(len(columnas))}"
                f"{len(self._last_objeciones_df) + 1}"
            )
            wb.save(obj_path)
            saved.append(obj_path)

            pendientes_path = self._guardar_pendientes(obj_dir, ts)
            if pendientes_path:
                saved.append(pendientes_path)

        return saved

    def _guardar_pendientes(self, obj_dir: str, ts: str) -> str | None:
        """Guarda Pendientes_NUEVA_EPS_<ts>.xlsx si hay algo que revisar a mano."""
        sin_homo = self._last_sin_homologar_df
        revisar = self._last_revisar_df
        hay_sin_homo = sin_homo is not None and not sin_homo.empty
        hay_revisar = revisar is not None and not revisar.empty
        if not hay_sin_homo and not hay_revisar:
            return None

        path = os.path.join(obj_dir, f"Pendientes_NUEVA_EPS_{ts}.xlsx")
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            if hay_sin_homo:
                resumen = (
                    sin_homo.assign(
                        codigo_servicio=sin_homo["codigo_servicio"].astype(str).str.strip()
                    )
                    .groupby("codigo_servicio", sort=False)
                    .agg(
                        descripcion=("descripcion", "first"),
                        filas=("Fila_Objeciones", "count"),
                        facturas=("CRNCXC", "nunique"),
                        valor_total=("CROVALOBJ", "sum"),
                        SLNSERPRO_usado=("SLNSERPRO", lambda v: ", ".join(sorted({x for x in v if x}))),
                    )
                    .reset_index()
                    .sort_values("valor_total", ascending=False)
                )
                resumen.to_excel(writer, sheet_name="Codigos sin homologar", index=False)
                sin_homo.to_excel(writer, sheet_name="SLNSERPRO sin homologar", index=False)
            if hay_revisar:
                revisar.to_excel(writer, sheet_name="CRNCONOBJ a revisar", index=False)
            for ws in writer.book.worksheets:
                ws.freeze_panes = "A2"
                for col in ws.columns:
                    largo = max(len(str(c.value or "")) for c in col[:200])
                    ws.column_dimensions[col[0].column_letter].width = min(max(largo + 2, 10), 50)
        return path
