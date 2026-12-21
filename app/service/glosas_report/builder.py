"""Normalización de registros, indicadores y desgloses del informe."""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from app.core.date_utils import parse_email_date

from .classification import classify_categoria_causal, classify_motivo_general, classify_tipo_servicio_fallback
from .model import MOTIVO_GENERAL_MAP, ExternalGlosasReportData, ExternalTableSchema, PeriodRangeCalculator

# ==================== UTILIDADES DE CONVERSIÓN ====================


def _to_float(value: Any) -> float:
    """Convierte valores numéricos, Decimal SQL o strings monetarios COP/US a float seguro.

    Un separador seguido de exactamente 3 dígitos (ej. "$250.000", "1.000.000")
    se interpreta como separador de miles; 1-2 dígitos finales como decimales.
    """
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float, Decimal)):
        try:
            fval = float(value)
            return 0.0 if fval != fval else fval  # NaN guard
        except (TypeError, ValueError, OverflowError):
            return 0.0
    texto = str(value).strip()
    if not texto:
        return 0.0

    negativo = texto.startswith("(") and texto.endswith(")")
    limpio = re.sub(r"[^\d,.\-]", "", texto)
    if not limpio or limpio in {"-", ",", "."}:
        return 0.0

    negativo = negativo or limpio.startswith("-") or limpio.endswith("-")
    limpio = limpio.replace("-", "")
    if not limpio:
        return 0.0

    ultimo = max(limpio.rfind(","), limpio.rfind("."))
    if ultimo == -1:
        numero = limpio
    elif len(limpio) - ultimo - 1 in (1, 2):
        entero = re.sub(r"[,.]", "", limpio[:ultimo]) or "0"
        decimales = re.sub(r"[,.]", "", limpio[ultimo + 1:])
        numero = f"{entero}.{decimales}"
    else:
        numero = re.sub(r"[,.]", "", limpio)

    try:
        res = float(numero) if numero else 0.0
        return -res if negativo else res
    except ValueError:
        return 0.0


def _to_iso_date(value: Any) -> date | None:
    """Parsea fechas en ISO, YYYY-MM-DD HH:MM:SS, DD/MM/YYYY o RFC 2822."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    txt = str(value).strip()
    try:
        return date.fromisoformat(txt[:10])
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(txt[:10], fmt).date()
        except ValueError:
            continue
    parsed = parse_email_date(txt)
    return parsed.date() if parsed else None


class _ReportBuilder:
    """Construye un informe a partir de los registros y el esquema del servicio."""

    schema: ExternalTableSchema

    def build_report_from_records(
        self,
        records: list[dict[str, Any]],
        periodicity: str,
        fecha_desde: str,
        fecha_hasta: str,
        entidad_filter: str | None = None,
        is_preview_data: bool = False,
        source_note: str = "",
        breakdowns: dict[str, list[dict[str, Any]]] | None = None,
        group_by_entity: str = "entidad",
    ) -> ExternalGlosasReportData:
        """Normaliza registros crudos aplicando mapeo de columnas, filtros y agregaciones."""
        d_desde = _to_iso_date(fecha_desde)
        d_hasta = _to_iso_date(fecha_hasta)
        grouping = "plan" if str(group_by_entity or "").strip().lower() == "plan" else "entidad"
        entidad_raw = str(entidad_filter or "").strip()
        entidad_clean = entidad_raw.upper()
        filter_entidad = entidad_clean not in ("", "TODAS", "TODOS", "ALL", "NONE")

        normalized: list[dict[str, Any]] = []
        cantidad_devoluciones = 0
        valor_devoluciones = 0.0
        for idx, row in enumerate(records or [], start=1):
            raw_fecha = self.schema.resolve_value(row, "fecha_glosa", "")
            fecha_obj = _to_iso_date(raw_fecha)
            if d_desde and fecha_obj and fecha_obj < d_desde:
                continue
            if d_hasta and fecha_obj and fecha_obj > d_hasta:
                continue

            nit_val = str(self.schema.resolve_value(row, "nit_entidad", "")).strip()
            entidad_val = str(self.schema.resolve_value(row, "entidad_eps", "SIN ENTIDAD")).strip().upper() or "SIN ENTIDAD"
            plan_val = str(self.schema.resolve_value(row, "plan_beneficios", "")).strip().upper() or entidad_val

            if filter_entidad:
                if entidad_clean.startswith("NIT:"):
                    target_nit = entidad_clean[4:].strip()
                    if nit_val.upper() != target_nit:
                        continue
                elif grouping == "plan":
                    if entidad_clean not in plan_val:
                        continue
                else:
                    if (
                        entidad_clean not in entidad_val
                        and entidad_clean not in nit_val.upper()
                        and entidad_clean not in plan_val
                    ):
                        continue

            val_glosado = round(_to_float(self.schema.resolve_value(row, "valor_glosado", 0.0)), 2)
            codigo_glosa_val = str(self.schema.resolve_value(row, "codigo_glosa", "")).strip()
            motivo_gen_cod, _ = classify_motivo_general(row.get("MotivoGeneralCodigo") or codigo_glosa_val)
            # El tipo de DGH prevalece. Solo los proveedores sin tipo usan el motivo como respaldo.
            tipo_objecion = str(row.get("TipoObjecion") or row.get("tipo_objecion") or "").strip()
            if tipo_objecion.casefold() == "devolucion" or (not tipo_objecion and motivo_gen_cod == "DE"):
                cantidad_devoluciones += 1
                valor_devoluciones += val_glosado
                continue

            val_facturado = _to_float(self.schema.resolve_value(row, "valor_facturado", 0.0))
            estado_val = str(self.schema.resolve_value(row, "estado_glosa", "PENDIENTE")).strip().upper() or "PENDIENTE"
            srv_nombre = str(self.schema.resolve_value(row, "servicio_glosado", "")).strip()
            tipo_srv = classify_tipo_servicio_fallback(
                srv_nombre,
                str(self.schema.resolve_value(row, "tipo_servicio", "")).strip(),
            )
            cum_val = str(self.schema.resolve_value(row, "codigo_cum", "")).strip() if tipo_srv == "Medicamento" else ""
            ium_val = str(self.schema.resolve_value(row, "codigo_ium", "")).strip() if tipo_srv == "Medicamento" else ""
            raw_fecha_fac = self.schema.resolve_value(row, "fecha_factura", "")
            raw_fecha_srv = self.schema.resolve_value(row, "fecha_servicio", "")
            raw_fecha_reg = self.schema.resolve_value(row, "fecha_registro_glosa", "")
            fecha_fac_obj = _to_iso_date(raw_fecha_fac)
            fecha_srv_obj = _to_iso_date(raw_fecha_srv)
            fecha_reg_obj = _to_iso_date(raw_fecha_reg)
            raw_dias = self.schema.resolve_value(row, "dias_factura_glosa", None)
            if raw_dias is not None and raw_dias != "":
                try:
                    dias_fg: int | None = int(float(raw_dias))
                except (TypeError, ValueError):
                    dias_fg = (fecha_obj - fecha_fac_obj).days if (fecha_obj and fecha_fac_obj) else None
            else:
                dias_fg = (fecha_obj - fecha_fac_obj).days if (fecha_obj and fecha_fac_obj) else None
            normalized.append(
                {
                    "id_glosa": str(self.schema.resolve_value(row, "id_glosa", idx)),
                    "referencia_glosa_eps": str(self.schema.resolve_value(row, "referencia_glosa_eps", "")).strip(),
                    "fecha_glosa": fecha_obj.isoformat() if fecha_obj else str(raw_fecha or ""),
                    "fecha_factura": fecha_fac_obj.isoformat() if fecha_fac_obj else str(raw_fecha_fac or ""),
                    "fecha_servicio": fecha_srv_obj.isoformat() if fecha_srv_obj else str(raw_fecha_srv or ""),
                    "fecha_registro_glosa": fecha_reg_obj.isoformat() if fecha_reg_obj else str(raw_fecha_reg or ""),
                    "dias_factura_glosa": dias_fg,
                    "numero_factura": str(self.schema.resolve_value(row, "numero_factura", "")).strip(),
                    "nit_entidad": nit_val,
                    "entidad_eps": entidad_val,
                    "plan_beneficios": plan_val,
                    "codigo_glosa": codigo_glosa_val,
                    "motivo_general_codigo": motivo_gen_cod,
                    "concepto_glosa": str(self.schema.resolve_value(row, "concepto_glosa", "")).strip(),
                    "codigo_servicio": str(self.schema.resolve_value(row, "codigo_servicio", "")).strip(),
                    "tipo_servicio": tipo_srv,
                    "servicio_glosado": srv_nombre,
                    "codigo_cum": cum_val,
                    "codigo_ium": ium_val,
                    "codigo_centro_costo": str(self.schema.resolve_value(row, "codigo_centro_costo", "")).strip(),
                    "centro_costo": str(self.schema.resolve_value(row, "centro_costo", "")).strip(),
                    "observacion_general": str(self.schema.resolve_value(row, "observacion_general", "")).strip(),
                    "estado_glosa": estado_val,
                    "tipo_objecion": "Glosa",
                    "estado_cxc": str(row.get("EstadoObjecionCXC") or row.get("estado_cxc") or "Glosa Inicial").strip(),
                    "usuario_auditor": str(self.schema.resolve_value(row, "usuario_auditor", "")).strip(),
                    "valor_facturado": round(val_facturado, 2),
                    "valor_glosado": val_glosado,
                }
            )

        # Ordenar cronológicamente descendente
        normalized.sort(key=lambda r: (r["fecha_glosa"], r["id_glosa"]), reverse=True)

        total_glosas = len(normalized)
        facturas_unicas: set[str] = set()
        total_facturado_raw = 0.0
        for r in normalized:
            fac = r["numero_factura"]
            if fac:
                if fac not in facturas_unicas:
                    facturas_unicas.add(fac)
                    total_facturado_raw += r["valor_facturado"]
            else:
                total_facturado_raw += r["valor_facturado"]

        total_facturas = len(facturas_unicas)
        total_facturado = round(total_facturado_raw, 2)
        total_glosado = round(sum(r["valor_glosado"] for r in normalized), 2)
        pct_glosado = round((total_glosado / total_facturado * 100.0), 2) if total_facturado > 0 else 0.0
        promedio_glosa = round((total_glosado / total_glosas), 2) if total_glosas > 0 else 0.0

        # Agrupar por Entidad (NIT / Nombre) o por Plan de Beneficios, deduplicando factura única
        entidad_map: dict[str, dict[str, Any]] = {}
        estado_map: dict[str, dict[str, Any]] = {}
        for r in normalized:
            nit = r["nit_entidad"]
            ent_name = r["entidad_eps"] or "SIN ENTIDAD"
            plan_name = r["plan_beneficios"] or ent_name
            if grouping == "plan":
                group_key = f"PLAN:{plan_name}"
                display_name = plan_name
                filter_key = plan_name
            else:
                group_key = f"NIT:{nit}" if nit else f"NOM:{ent_name}"
                display_name = ent_name
                filter_key = f"NIT:{nit}" if nit else ent_name

            if group_key not in entidad_map:
                entidad_map[group_key] = {
                    "entidad": display_name,
                    "nit": nit,
                    "filter_key": filter_key,
                    "_planes": set(),
                    "cantidad_glosas": 0,
                    "_facturas": set(),
                    "valor_facturado": 0.0,
                    "valor_glosado": 0.0,
                }
            e_item = entidad_map[group_key]
            e_item["_planes"].add(plan_name)
            e_item["cantidad_glosas"] += 1
            fac = r["numero_factura"]
            if fac:
                if fac not in e_item["_facturas"]:
                    e_item["_facturas"].add(fac)
                    e_item["valor_facturado"] += r["valor_facturado"]
            else:
                e_item["valor_facturado"] += r["valor_facturado"]
            e_item["valor_glosado"] += r["valor_glosado"]

            est = r["estado_glosa"]
            if est not in estado_map:
                estado_map[est] = {
                    "estado": est,
                    "cantidad_glosas": 0,
                    "valor_glosado": 0.0,
                }
            estado_map[est]["cantidad_glosas"] += 1
            estado_map[est]["valor_glosado"] += r["valor_glosado"]

        resumen_por_entidad: list[dict[str, Any]] = []
        for e_item in entidad_map.values():
            cant = e_item["cantidad_glosas"]
            resumen_por_entidad.append(
                {
                    "entidad": e_item["entidad"],
                    "nit": e_item["nit"],
                    "filter_key": e_item["filter_key"],
                    "planes_beneficios": len(e_item["_planes"]),
                    "cantidad_glosas": cant,
                    "facturas_unicas": len(e_item["_facturas"]),
                    "valor_facturado": round(e_item["valor_facturado"], 2),
                    "valor_glosado": round(e_item["valor_glosado"], 2),
                    "participacion_pct": round((cant / total_glosas * 100.0), 1) if total_glosas > 0 else 0.0,
                }
            )
        resumen_por_entidad.sort(key=lambda x: x["cantidad_glosas"], reverse=True)

        # Catálogo siempre agrupado por NIT para el selector desplegable de entidades
        nit_catalog_map: dict[str, dict[str, Any]] = {}
        for r in normalized:
            nit = r["nit_entidad"]
            ent_name = r["entidad_eps"] or "SIN ENTIDAD"
            cat_key = f"NIT:{nit}" if nit else f"NOM:{ent_name}"
            if cat_key not in nit_catalog_map:
                nit_catalog_map[cat_key] = {
                    "nit": nit,
                    "entidad": ent_name,
                    "filter_key": f"NIT:{nit}" if nit else ent_name,
                    "cantidad_glosas": 0,
                }
            nit_catalog_map[cat_key]["cantidad_glosas"] += 1
        entidades_catalogo_nit = sorted(
            nit_catalog_map.values(),
            key=lambda x: x["cantidad_glosas"],
            reverse=True,
        )

        resumen_por_estado: list[dict[str, Any]] = []
        for st_item in estado_map.values():
            cant = st_item["cantidad_glosas"]
            resumen_por_estado.append(
                {
                    "estado": st_item["estado"],
                    "cantidad_glosas": cant,
                    "valor_glosado": round(st_item["valor_glosado"], 2),
                    "participacion_pct": round((cant / total_glosas * 100.0), 1) if total_glosas > 0 else 0.0,
                }
            )
        resumen_por_estado.sort(key=lambda x: x["cantidad_glosas"], reverse=True)

        (
            resumen_por_servicio,
            resumen_por_facturador,
            resumen_top_conceptos,
            resumen_por_centro_costo,
            resumen_top_motivos,
        ) = self._build_breakdowns(normalized, breakdowns)

        period_key = str(periodicity or "MENSUAL").strip().upper()
        return ExternalGlosasReportData(
            periodicity=period_key,
            period_label=PeriodRangeCalculator.get_period_label(period_key),
            fecha_desde=d_desde.isoformat() if d_desde else str(fecha_desde),
            fecha_hasta=d_hasta.isoformat() if d_hasta else str(fecha_hasta),
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            database_name=self.schema.database_name,
            table_name=self.schema.table_name,
            total_glosas=total_glosas,
            total_facturas=total_facturas,
            valor_total_facturado=total_facturado,
            valor_total_glosado=total_glosado,
            valor_devoluciones=round(valor_devoluciones, 2),
            cantidad_devoluciones=cantidad_devoluciones,
            porcentaje_glosado=pct_glosado,
            promedio_por_glosa=promedio_glosa,
            resumen_por_entidad=resumen_por_entidad,
            entidades_catalogo_nit=entidades_catalogo_nit,
            resumen_por_estado=resumen_por_estado,
            resumen_por_servicio=resumen_por_servicio,
            resumen_por_facturador=resumen_por_facturador,
            resumen_top_conceptos=resumen_top_conceptos,
            resumen_por_centro_costo=resumen_por_centro_costo,
            resumen_top_motivos=resumen_top_motivos,
            registros=normalized,
            entity_grouping_mode=grouping,
            is_preview_data=is_preview_data,
            source_note=source_note,
        )

    @staticmethod
    def _add_value_pct(rows: list[dict[str, Any]], value_key: str = "total_valor_glosado") -> list[dict[str, Any]]:
        """Calcula participación porcentual sobre el total glosado del agrupado."""
        total_val = sum(float(r.get(value_key) or 0.0) for r in rows)
        for r in rows:
            val = float(r.get(value_key) or 0.0)
            r[value_key] = round(val, 2)
            r["participacion_pct"] = round((val / total_val * 100.0), 1) if total_val > 0 else 0.0
        rows.sort(key=lambda x: x.get(value_key, 0.0), reverse=True)
        return rows

    def _build_breakdowns(
        self,
        normalized: list[dict[str, Any]],
        breakdowns: dict[str, list[dict[str, Any]]] | None,
    ) -> tuple[
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]:
        """Normaliza los 5 desgloses (SQL o agregados en memoria en modo preview/test)."""
        has_srv = breakdowns is not None and "por_servicio" in breakdowns
        has_fac = breakdowns is not None and "por_facturador" in breakdowns
        has_con = breakdowns is not None and "top_conceptos" in breakdowns
        has_cc = breakdowns is not None and "por_centro_costo" in breakdowns
        has_mot = breakdowns is not None and "top_motivos" in breakdowns

        # Agregaciones en memoria para las partes que no vengan de SQL
        srv_map: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
        fac_map: dict[str, dict[str, Any]] = {}
        con_map: dict[str, dict[str, Any]] = {}
        cc_map: dict[str, dict[str, Any]] = {}
        mot_map: dict[str, dict[str, Any]] = {}

        if not (has_srv and has_fac and has_con and has_cc and has_mot):
            for r in normalized:
                fac_num = r.get("numero_factura") or ""
                val_g = float(r.get("valor_glosado") or 0.0)

                if not has_srv:
                    srv_name = r.get("servicio_glosado") or "SIN SERVICIO ASOCIADO"
                    cod_srv = r.get("codigo_servicio") or ""
                    tipo_srv = classify_tipo_servicio_fallback(srv_name, r.get("tipo_servicio") or "")
                    cum_srv = (r.get("codigo_cum") or "") if tipo_srv == "Medicamento" else ""
                    ium_srv = (r.get("codigo_ium") or "") if tipo_srv == "Medicamento" else ""
                    s_key = (cod_srv, srv_name, tipo_srv, cum_srv, ium_srv)
                    if s_key not in srv_map:
                        srv_map[s_key] = {
                            "codigo_servicio": cod_srv,
                            "servicio_glosado": srv_name,
                            "tipo_servicio": tipo_srv,
                            "codigo_cum": cum_srv,
                            "codigo_ium": ium_srv,
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    srv_map[s_key]["cantidad_glosas"] += 1
                    if fac_num:
                        srv_map[s_key]["_facs"].add(fac_num)
                    srv_map[s_key]["total_valor_glosado"] += val_g

                if not has_fac:
                    usr = r.get("usuario_auditor") or "SISTEMA"
                    if usr not in fac_map:
                        fac_map[usr] = {
                            "usuario_facturador": usr,
                            "nombre_facturador": usr,
                            "cantidad_items_glosados": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    fac_map[usr]["cantidad_items_glosados"] += 1
                    if fac_num:
                        fac_map[usr]["_facs"].add(fac_num)
                    fac_map[usr]["total_valor_glosado"] += val_g

                if not has_con:
                    cod = r.get("codigo_glosa") or "N/A"
                    if cod not in con_map:
                        mot_pref, _ = classify_motivo_general(cod)
                        con_map[cod] = {
                            "codigo_concepto": cod,
                            "nombre_concepto": r.get("concepto_glosa") or "",
                            "clase_objecion": classify_categoria_causal(mot_pref),
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    con_map[cod]["cantidad_glosas"] += 1
                    if fac_num:
                        con_map[cod]["_facs"].add(fac_num)
                    con_map[cod]["total_valor_glosado"] += val_g

                if not has_cc:
                    cc_nom = r.get("centro_costo") or "SIN CENTRO DE COSTO"
                    if cc_nom not in cc_map:
                        cc_map[cc_nom] = {
                            "codigo_centro_costo": "S/C",
                            "nombre_centro_costo": cc_nom,
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    cc_map[cc_nom]["cantidad_glosas"] += 1
                    if fac_num:
                        cc_map[cc_nom]["_facs"].add(fac_num)
                    cc_map[cc_nom]["total_valor_glosado"] += val_g

                if not has_mot:
                    cod_mot, lbl_mot = classify_motivo_general(r["motivo_general_codigo"])
                    if cod_mot not in mot_map:
                        mot_map[cod_mot] = {
                            "codigo_motivo": cod_mot,
                            "motivo_general": lbl_mot,
                            "cantidad_glosas": 0,
                            "_facs": set(),
                            "total_valor_glosado": 0.0,
                        }
                    mot_map[cod_mot]["cantidad_glosas"] += 1
                    if fac_num:
                        mot_map[cod_mot]["_facs"].add(fac_num)
                    mot_map[cod_mot]["total_valor_glosado"] += val_g

        if has_srv and breakdowns is not None:
            por_servicio = []
            for r in breakdowns["por_servicio"]:
                srv_name = str(r.get("servicio_glosado") or "SIN SERVICIO ASOCIADO").strip()
                tipo_srv = classify_tipo_servicio_fallback(srv_name, str(r.get("tipo_servicio") or "").strip())
                por_servicio.append(
                    {
                        "codigo_servicio": str(r.get("codigo_servicio") or "").strip(),
                        "servicio_glosado": srv_name,
                        "tipo_servicio": tipo_srv,
                        "codigo_cum": str(r.get("codigo_cum") or "").strip() if tipo_srv == "Medicamento" else "",
                        "codigo_ium": str(r.get("codigo_ium") or "").strip() if tipo_srv == "Medicamento" else "",
                        "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                        "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                        "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                    }
                )
        else:
            por_servicio = [
                {
                    "codigo_servicio": v["codigo_servicio"],
                    "servicio_glosado": v["servicio_glosado"],
                    "tipo_servicio": v["tipo_servicio"],
                    "codigo_cum": v["codigo_cum"],
                    "codigo_ium": v["codigo_ium"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in srv_map.values()
            ]

        if has_fac and breakdowns is not None:
            por_facturador = [
                {
                    "usuario_facturador": str(r.get("usuario_facturador") or "SIN USUARIO").strip(),
                    "nombre_facturador": str(r.get("nombre_facturador") or "SIN NOMBRE").strip(),
                    "cantidad_items_glosados": int(r.get("cantidad_items_glosados") or 0),
                    "facturas_glosadas": int(r.get("facturas_glosadas") or 0),
                    "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                }
                for r in breakdowns["por_facturador"]
            ]
        else:
            por_facturador = [
                {
                    "usuario_facturador": v["usuario_facturador"],
                    "nombre_facturador": v["nombre_facturador"],
                    "cantidad_items_glosados": v["cantidad_items_glosados"],
                    "facturas_glosadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in fac_map.values()
            ]

        if has_con and breakdowns is not None:
            top_conceptos = []
            for r in breakdowns["top_conceptos"]:
                cod_c = str(r.get("codigo_concepto") or "").strip()
                raw_cl = str(r.get("clase_objecion") or "").strip()
                if not raw_cl or raw_cl.lower() == "ninguno":
                    mot_pref, _ = classify_motivo_general(cod_c)
                    raw_cl = classify_categoria_causal(mot_pref)
                top_conceptos.append(
                    {
                        "codigo_concepto": cod_c,
                        "nombre_concepto": str(r.get("nombre_concepto") or "").strip(),
                        "clase_objecion": raw_cl,
                        "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                        "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                        "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                    }
                )
        else:
            top_conceptos = [
                {
                    "codigo_concepto": v["codigo_concepto"],
                    "nombre_concepto": v["nombre_concepto"],
                    "clase_objecion": v["clase_objecion"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in con_map.values()
            ]

        if has_cc and breakdowns is not None:
            por_centro_costo = [
                {
                    "codigo_centro_costo": str(r.get("codigo_centro_costo") or "S/C").strip(),
                    "nombre_centro_costo": str(r.get("nombre_centro_costo") or "SIN CENTRO DE COSTO").strip(),
                    "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                    "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                    "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                }
                for r in breakdowns["por_centro_costo"]
            ]
        else:
            por_centro_costo = [
                {
                    "codigo_centro_costo": v["codigo_centro_costo"],
                    "nombre_centro_costo": v["nombre_centro_costo"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in cc_map.values()
            ]

        if has_mot and breakdowns is not None:
            top_motivos = []
            for r in breakdowns["top_motivos"]:
                cod_m = str(r.get("codigo_motivo") or "OT").strip().upper()
                lbl_m = str(r.get("motivo_general") or MOTIVO_GENERAL_MAP.get(cod_m, "OTROS")).strip()
                top_motivos.append(
                    {
                        "codigo_motivo": cod_m,
                        "motivo_general": lbl_m,
                        "cantidad_glosas": int(r.get("cantidad_glosas") or 0),
                        "facturas_afectadas": int(r.get("facturas_afectadas") or 0),
                        "total_valor_glosado": _to_float(r.get("total_valor_glosado")),
                    }
                )
        else:
            top_motivos = [
                {
                    "codigo_motivo": v["codigo_motivo"],
                    "motivo_general": v["motivo_general"],
                    "cantidad_glosas": v["cantidad_glosas"],
                    "facturas_afectadas": len(v["_facs"]),
                    "total_valor_glosado": v["total_valor_glosado"],
                }
                for v in mot_map.values()
            ]

        return (
            self._add_value_pct(por_servicio),
            self._add_value_pct(por_facturador),
            self._add_value_pct(top_conceptos),
            self._add_value_pct(por_centro_costo),
            self._add_value_pct(top_motivos),
        )
