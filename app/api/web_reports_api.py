"""
Backend FastAPI local/LAN para el Portal Web de Glosaap.
Reutiliza al 100% los proveedores SQL Server DGH, el calculador de informes,
los exportadores Excel/PDF y el cliente de telemetria Mercurio.
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from app.config.settings import APP_VERSION
from app.service.glosapp_api_client import api_client as default_mercurio_client
from app.service.glosas_report_exporter import (
    ExternalGlosasReportData,
    classify_motivo_general,
    default_report_exporter,
    default_report_service,
    default_sql_provider,
)


def _clean_optional(value: str | None, ignore_tokens: tuple[str, ...] = ("", "TODAS", "TODOS")) -> str | None:
    """Normaliza filtros opcionales desde querystring."""
    raw = str(value or "").strip()
    if not raw or raw.upper() in ignore_tokens:
        return None
    return raw


def _enrich_and_collect_filters(
    registros: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Enriquece los registros con motivo general y extrae las opciones de filtro."""
    enriched: list[dict[str, Any]] = []
    estados_set: set[str] = set()
    tipos_set: set[str] = set()
    motivos_map: dict[str, str] = {}

    for rec in registros:
        item = dict(rec)
        cod_mot, lbl_mot = classify_motivo_general(str(item.get("codigo_glosa") or ""))
        item["motivo_general_codigo"] = cod_mot
        item["motivo_general_label"] = lbl_mot
        enriched.append(item)

        estado = str(item.get("estado_glosa") or "").strip()
        if estado:
            estados_set.add(estado)

        tipo = str(item.get("tipo_servicio") or "").strip()
        if tipo:
            tipos_set.add(tipo)

        if cod_mot not in motivos_map:
            motivos_map[cod_mot] = lbl_mot

    available_filters = {
        "estados": sorted(estados_set),
        "tipos_servicio": sorted(tipos_set),
        "motivos_general": [
            {"codigo": code, "label": motivos_map[code]}
            for code in sorted(motivos_map.keys())
        ],
    }
    return enriched, available_filters


def _filter_records(
    registros: list[dict[str, Any]],
    search: str | None = None,
    estado: str | None = None,
    tipo_servicio: str | None = None,
    motivo_general: str | None = None,
) -> list[dict[str, Any]]:
    """Aplica filtros locales combinados sobre los registros del detalle."""
    q = str(search or "").strip().lower()
    est_filter = str(estado or "").strip().lower()
    tipo_filter = str(tipo_servicio or "").strip().lower()
    mot_filter = str(motivo_general or "").strip().upper()

    search_keys = (
        "id_glosa",
        "referencia_glosa_eps",
        "numero_factura",
        "nit_entidad",
        "entidad_eps",
        "codigo_glosa",
        "concepto_glosa",
        "codigo_servicio",
        "servicio_glosado",
        "codigo_cum",
        "codigo_ium",
        "centro_costo",
        "usuario_auditor",
        "estado_glosa",
        "tipo_servicio",
        "motivo_general_codigo",
        "motivo_general_label",
    )

    filtered: list[dict[str, Any]] = []
    for item in registros:
        if est_filter and est_filter != "todos":
            if str(item.get("estado_glosa") or "").strip().lower() != est_filter:
                continue

        if tipo_filter and tipo_filter != "todos":
            if str(item.get("tipo_servicio") or "").strip().lower() != tipo_filter:
                continue

        if mot_filter and mot_filter != "TODOS":
            if str(item.get("motivo_general_codigo") or "").strip().upper() != mot_filter:
                continue

        if q:
            haystack = " ".join(str(item.get(k) or "") for k in search_keys).lower()
            if q not in haystack:
                continue

        filtered.append(item)

    return filtered


_MONTH_ABBR = {
    "01": "Ene",
    "02": "Feb",
    "03": "Mar",
    "04": "Abr",
    "05": "May",
    "06": "Jun",
    "07": "Jul",
    "08": "Ago",
    "09": "Sep",
    "10": "Oct",
    "11": "Nov",
    "12": "Dic",
}


def _build_monthly_differences(
    enriched: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Agrupa registros por mes (YYYY-MM) y calcula variaciones mes contra mes."""
    buckets: dict[str, dict[str, Any]] = {}
    for rec in enriched:
        raw_date = str(rec.get("fecha_glosa") or "").strip()
        if len(raw_date) < 7 or raw_date[4] != "-":
            continue
        ym = raw_date[:7]
        year, month = ym[:4], ym[5:7]
        if not (year.isdigit() and month in _MONTH_ABBR):
            continue

        if ym not in buckets:
            buckets[ym] = {
                "mes": ym,
                "mes_label": f"{_MONTH_ABBR[month]} {year}",
                "cantidad_glosas": 0,
                "_facturas": set(),
                "total_valor_glosado": 0.0,
                "_ent_vals": {},
                "_mot_vals": {},
            }

        b = buckets[ym]
        val = float(rec.get("valor_glosado") or 0.0)
        fac = str(rec.get("numero_factura") or "").strip()
        ent = str(rec.get("entidad_eps") or "SIN ENTIDAD").strip()
        mot_cod = str(rec.get("motivo_general_codigo") or "OT").strip()
        mot_lbl = str(rec.get("motivo_general_label") or "OTROS").strip()

        b["cantidad_glosas"] += 1
        if fac:
            b["_facturas"].add(fac)
        b["total_valor_glosado"] += val
        b["_ent_vals"][ent] = b["_ent_vals"].get(ent, 0.0) + val
        b["_mot_vals"][(mot_cod, mot_lbl)] = b["_mot_vals"].get((mot_cod, mot_lbl), 0.0) + val

    rows: list[dict[str, Any]] = []
    prev_row: dict[str, Any] | None = None

    for ym in sorted(buckets.keys()):
        b = buckets[ym]
        cant = int(b["cantidad_glosas"])
        facs = len(b["_facturas"])
        val = round(float(b["total_valor_glosado"]), 2)

        top_ent = (
            max(b["_ent_vals"].items(), key=lambda item: item[1])[0]
            if b["_ent_vals"]
            else "-"
        )
        top_mot = (
            max(b["_mot_vals"].items(), key=lambda item: item[1])[0]
            if b["_mot_vals"]
            else ("OT", "OTROS")
        )

        if prev_row is None:
            dif_glosas = None
            dif_facturas = None
            dif_valor = None
            var_glosas_pct = None
            var_valor_pct = None
        else:
            dif_glosas = cant - prev_row["cantidad_glosas"]
            dif_facturas = facs - prev_row["facturas_afectadas"]
            dif_valor = round(val - prev_row["total_valor_glosado"], 2)
            var_glosas_pct = (
                round((dif_glosas / prev_row["cantidad_glosas"]) * 100.0, 1)
                if prev_row["cantidad_glosas"] > 0
                else None
            )
            var_valor_pct = (
                round((dif_valor / prev_row["total_valor_glosado"]) * 100.0, 1)
                if prev_row["total_valor_glosado"] > 0
                else None
            )

        row_out = {
            "mes": ym,
            "mes_label": b["mes_label"],
            "cantidad_glosas": cant,
            "facturas_afectadas": facs,
            "total_valor_glosado": val,
            "dif_glosas": dif_glosas,
            "dif_facturas": dif_facturas,
            "dif_valor_glosado": dif_valor,
            "variacion_glosas_pct": var_glosas_pct,
            "variacion_valor_pct": var_valor_pct,
            "top_entidad": top_ent,
            "top_motivo_codigo": top_mot[0],
            "top_motivo_label": top_mot[1],
        }
        rows.append(row_out)
        prev_row = row_out

    if not rows:
        resumen = {
            "total_meses": 0,
            "es_multimes": False,
            "mes_mayor_glosa": None,
            "mes_mayor_valor": 0.0,
            "mes_menor_glosa": None,
            "mes_menor_valor": 0.0,
            "dif_primero_ultimo_valor": 0.0,
            "var_primero_ultimo_pct": 0.0,
        }
    else:
        max_row = max(rows, key=lambda x: x["total_valor_glosado"])
        min_row = min(rows, key=lambda x: x["total_valor_glosado"])
        first_val = rows[0]["total_valor_glosado"]
        last_val = rows[-1]["total_valor_glosado"]
        dif_1_u = round(last_val - first_val, 2) if len(rows) > 1 else 0.0
        var_1_u = (
            round((dif_1_u / first_val) * 100.0, 1)
            if len(rows) > 1 and first_val > 0
            else 0.0
        )
        resumen = {
            "total_meses": len(rows),
            "es_multimes": len(rows) > 1,
            "mes_mayor_glosa": max_row["mes_label"],
            "mes_mayor_valor": max_row["total_valor_glosado"],
            "mes_menor_glosa": min_row["mes_label"],
            "mes_menor_valor": min_row["total_valor_glosado"],
            "dif_primero_ultimo_valor": dif_1_u,
            "var_primero_ultimo_pct": var_1_u,
        }

    return rows, resumen


def _attach_centro_costo_breakdowns(
    resumen_cc: list[dict[str, Any]],
    enriched: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Enriquece cada centro de costo con sus conceptos glosados y entidades."""
    by_pair: dict[tuple[str, str], list[dict[str, Any]]] = {}
    by_name: dict[str, list[dict[str, Any]]] = {}

    for rec in enriched:
        cod = (str(rec.get("codigo_centro_costo") or "").strip() or "S/C").upper()
        nom = (str(rec.get("centro_costo") or "").strip() or "SIN CENTRO DE COSTO").upper()
        by_pair.setdefault((cod, nom), []).append(rec)
        by_name.setdefault(nom, []).append(rec)

    out: list[dict[str, Any]] = []
    for row in resumen_cc:
        cod = (str(row.get("codigo_centro_costo") or "").strip() or "S/C").upper()
        nom = (str(row.get("nombre_centro_costo") or "").strip() or "SIN CENTRO DE COSTO").upper()
        recs = by_pair.get((cod, nom)) or by_name.get(nom) or []

        cc_total = sum(float(r.get("valor_glosado") or 0.0) for r in recs)
        denom = cc_total if cc_total > 0 else float(row.get("total_valor_glosado") or 0.0)

        concepto_map: dict[tuple[str, str], dict[str, Any]] = {}
        entidad_map: dict[tuple[str, str], dict[str, Any]] = {}

        for r in recs:
            val = float(r.get("valor_glosado") or 0.0)
            fac = str(r.get("numero_factura") or "").strip()

            c_cod = str(r.get("codigo_glosa") or "").strip() or "S/C"
            c_nom = str(r.get("concepto_glosa") or "").strip() or "SIN CONCEPTO"
            mot_cod = str(r.get("motivo_general_codigo") or "OT").strip()
            mot_lbl = str(r.get("motivo_general_label") or "OTROS").strip()

            nit = str(r.get("nit_entidad") or "").strip()
            ent = str(r.get("entidad_eps") or "").strip() or "SIN ENTIDAD"

            c_key = (c_cod, c_nom)
            if c_key not in concepto_map:
                concepto_map[c_key] = {
                    "codigo_concepto": c_cod,
                    "nombre_concepto": c_nom,
                    "motivo_general_codigo": mot_cod,
                    "motivo_general_label": mot_lbl,
                    "cantidad_glosas": 0,
                    "_facturas": set(),
                    "total_valor_glosado": 0.0,
                    "_entidades": {},
                }
            c_entry = concepto_map[c_key]
            c_entry["cantidad_glosas"] += 1
            if fac:
                c_entry["_facturas"].add(fac)
            c_entry["total_valor_glosado"] += val

            e_key = (nit, ent)
            if e_key not in c_entry["_entidades"]:
                c_entry["_entidades"][e_key] = {
                    "nit": nit,
                    "entidad": ent,
                    "cantidad_glosas": 0,
                    "_facturas": set(),
                    "total_valor_glosado": 0.0,
                }
            ce_entry = c_entry["_entidades"][e_key]
            ce_entry["cantidad_glosas"] += 1
            if fac:
                ce_entry["_facturas"].add(fac)
            ce_entry["total_valor_glosado"] += val

            if e_key not in entidad_map:
                entidad_map[e_key] = {
                    "nit": nit,
                    "entidad": ent,
                    "cantidad_glosas": 0,
                    "_facturas": set(),
                    "total_valor_glosado": 0.0,
                }
            e_entry = entidad_map[e_key]
            e_entry["cantidad_glosas"] += 1
            if fac:
                e_entry["_facturas"].add(fac)
            e_entry["total_valor_glosado"] += val

        conceptos_list: list[dict[str, Any]] = []
        for c_entry in concepto_map.values():
            c_val = round(float(c_entry["total_valor_glosado"]), 2)
            c_ents: list[dict[str, Any]] = []
            for ce in c_entry["_entidades"].values():
                ce_val = round(float(ce["total_valor_glosado"]), 2)
                c_ents.append(
                    {
                        "nit": ce["nit"],
                        "entidad": ce["entidad"],
                        "cantidad_glosas": ce["cantidad_glosas"],
                        "facturas_afectadas": len(ce["_facturas"]),
                        "total_valor_glosado": ce_val,
                        "participacion_pct": round((ce_val / c_val) * 100.0, 1) if c_val > 0 else 0.0,
                    }
                )
            c_ents.sort(key=lambda item: item["total_valor_glosado"], reverse=True)

            conceptos_list.append(
                {
                    "codigo_concepto": c_entry["codigo_concepto"],
                    "nombre_concepto": c_entry["nombre_concepto"],
                    "motivo_general_codigo": c_entry["motivo_general_codigo"],
                    "motivo_general_label": c_entry["motivo_general_label"],
                    "cantidad_glosas": c_entry["cantidad_glosas"],
                    "facturas_afectadas": len(c_entry["_facturas"]),
                    "total_valor_glosado": c_val,
                    "participacion_pct": round((c_val / denom) * 100.0, 1) if denom > 0 else 0.0,
                    "entidades": c_ents,
                }
            )
        conceptos_list.sort(key=lambda item: item["total_valor_glosado"], reverse=True)

        entidades_list: list[dict[str, Any]] = []
        for e_entry in entidad_map.values():
            e_val = round(float(e_entry["total_valor_glosado"]), 2)
            entidades_list.append(
                {
                    "nit": e_entry["nit"],
                    "entidad": e_entry["entidad"],
                    "cantidad_glosas": e_entry["cantidad_glosas"],
                    "facturas_afectadas": len(e_entry["_facturas"]),
                    "total_valor_glosado": e_val,
                    "participacion_pct": round((e_val / denom) * 100.0, 1) if denom > 0 else 0.0,
                }
            )
        entidades_list.sort(key=lambda item: item["total_valor_glosado"], reverse=True)

        row_copy = dict(row)
        row_copy["conceptos"] = conceptos_list
        row_copy["entidades"] = entidades_list
        out.append(row_copy)

    return out


def _serialize_report(
    report: ExternalGlosasReportData,
    search: str | None,
    estado: str | None,
    tipo_servicio: str | None,
    motivo_general: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    """Serializa el reporte completo + registros filtrados y paginados a JSON."""
    enriched, available_filters = _enrich_and_collect_filters(report.registros)
    diferencias_mensuales, diferencias_resumen = _build_monthly_differences(enriched)
    centros_enriquecidos = _attach_centro_costo_breakdowns(
        report.resumen_por_centro_costo, enriched
    )
    filtered = _filter_records(
        enriched,
        search=search,
        estado=estado,
        tipo_servicio=tipo_servicio,
        motivo_general=motivo_general,
    )

    safe_size = max(1, min(int(page_size or 50), 200))
    total_filtered = len(filtered)
    total_pages = max(1, math.ceil(total_filtered / safe_size))
    safe_page = max(1, min(int(page or 1), total_pages))
    start = (safe_page - 1) * safe_size
    end = start + safe_size

    return {
        "meta": {
            "periodicity": report.periodicity,
            "period_label": report.period_label,
            "fecha_desde": report.fecha_desde,
            "fecha_hasta": report.fecha_hasta,
            "generated_at": report.generated_at,
            "database_name": report.database_name,
            "table_name": report.table_name,
            "entity_grouping_mode": report.entity_grouping_mode,
            "is_preview_data": report.is_preview_data,
            "source_note": report.source_note,
        },
        "kpis": {
            "total_glosas": report.total_glosas,
            "total_facturas": report.total_facturas,
            "valor_total_facturado": report.valor_total_facturado,
            "valor_total_glosado": report.valor_total_glosado,
            "porcentaje_glosado": report.porcentaje_glosado,
            "promedio_por_glosa": report.promedio_por_glosa,
        },
        "entidades_catalogo_nit": report.entidades_catalogo_nit,
        "resumen_por_entidad": report.resumen_por_entidad,
        "resumen_por_estado": report.resumen_por_estado,
        "resumen_por_servicio": report.resumen_por_servicio,
        "resumen_por_facturador": report.resumen_por_facturador,
        "resumen_top_conceptos": report.resumen_top_conceptos,
        "resumen_por_centro_costo": centros_enriquecidos,
        "resumen_top_motivos": report.resumen_top_motivos,
        "diferencias_mensuales": diferencias_mensuales,
        "diferencias_mensuales_resumen": diferencias_resumen,
        "available_filters": available_filters,
        "registros_page": {
            "items": filtered[start:end],
            "total_filtered": total_filtered,
            "total_records": len(enriched),
            "page": safe_page,
            "page_size": safe_size,
            "total_pages": total_pages,
        },
    }


def _export_bytes(
    report: ExternalGlosasReportData,
    exporter_fn,
    suffix: str,
) -> bytes:
    """Genera el archivo en un temporal efimero, lee sus bytes y lo elimina."""
    fd, tmp_path = tempfile.mkstemp(prefix="glosaap_web_", suffix=suffix)
    os.close(fd)
    try:
        exporter_fn(report, output_path=tmp_path)
        with open(tmp_path, "rb") as fh:
            return fh.read()
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def create_app(
    report_service=None,
    sql_provider=None,
    exporter=None,
    mercurio_client=None,
) -> FastAPI:
    """Construye la aplicacion FastAPI reutilizando servicios existentes de Glosaap."""
    report_svc = report_service or default_report_service
    sql_prov = sql_provider or default_sql_provider
    report_exp = exporter or default_report_exporter
    mercurio = mercurio_client or default_mercurio_client

    web_app = FastAPI(
        title="Glosaap Web Reports API",
        version=APP_VERSION,
        description="API local/LAN de solo lectura para el Portal Web de Glosaap.",
    )

    raw_origins = os.getenv("GLOSA_WEB_CORS_ORIGINS", "*")
    origins = [item.strip() for item in raw_origins.split(",") if item.strip()] or ["*"]
    web_app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @web_app.get("/api/v1/health")
    def get_health() -> dict[str, Any]:
        """Verifica conectividad segura sin exponer credenciales."""
        sql_status: dict[str, Any] = {
            "ok": False,
            "message": "No verificado",
            "database": None,
            "latest_date": None,
        }
        try:
            raw_sql = sql_prov.test_connection()
            sql_status = {
                "ok": bool(raw_sql.get("ok")),
                "message": str(raw_sql.get("message") or ""),
                "database": raw_sql.get("database"),
                "latest_date": raw_sql.get("latest_date"),
            }
        except Exception as err:
            sql_status["message"] = str(err)

        mercurio_status: dict[str, Any] = {"ok": False, "error": None}
        try:
            raw_merc = mercurio.check_health()
            mercurio_status = {
                "ok": bool(raw_merc.get("ok")),
                "status_code": raw_merc.get("status_code"),
                "error": raw_merc.get("error"),
            }
        except Exception as err:
            mercurio_status["error"] = str(err)

        return {
            "status": "ok",
            "app_version": APP_VERSION,
            "sql": sql_status,
            "mercurio": mercurio_status,
        }

    @web_app.get("/api/v1/glosas/report")
    def get_glosas_report(
        periodicity: str = Query(default="MENSUAL"),
        fecha_desde: str | None = Query(default=None),
        fecha_hasta: str | None = Query(default=None),
        entidad_filter: str | None = Query(default=None),
        mode: str = Query(default="rolling"),
        group_by_entity: str = Query(default="entidad"),
        search: str | None = Query(default=None),
        estado: str | None = Query(default=None),
        tipo_servicio: str | None = Query(default=None),
        motivo_general: str | None = Query(default=None),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        """Consulta el informe de glosas con KPIs, 7 agrupaciones y detalle paginado."""
        norm_mode = "calendar" if str(mode).strip().lower() == "calendar" else "rolling"
        norm_group = "plan" if str(group_by_entity).strip().lower() == "plan" else "entidad"

        report = report_svc.fetch_report(
            periodicity=str(periodicity or "MENSUAL").strip().upper(),
            fecha_desde=_clean_optional(fecha_desde, ignore_tokens=("",)),
            fecha_hasta=_clean_optional(fecha_hasta, ignore_tokens=("",)),
            entidad_filter=_clean_optional(entidad_filter),
            mode=norm_mode,
            group_by_entity=norm_group,
        )
        return _serialize_report(
            report=report,
            search=_clean_optional(search, ignore_tokens=("",)),
            estado=_clean_optional(estado),
            tipo_servicio=_clean_optional(tipo_servicio),
            motivo_general=_clean_optional(motivo_general),
            page=page,
            page_size=page_size,
        )

    @web_app.get("/api/v1/glosas/export/excel")
    def export_glosas_excel(
        periodicity: str = Query(default="MENSUAL"),
        fecha_desde: str | None = Query(default=None),
        fecha_hasta: str | None = Query(default=None),
        entidad_filter: str | None = Query(default=None),
        mode: str = Query(default="rolling"),
        group_by_entity: str = Query(default="entidad"),
    ) -> Response:
        """Descarga el libro Excel (.xlsx) oficial de 7 hojas."""
        norm_mode = "calendar" if str(mode).strip().lower() == "calendar" else "rolling"
        norm_group = "plan" if str(group_by_entity).strip().lower() == "plan" else "entidad"

        report = report_svc.fetch_report(
            periodicity=str(periodicity or "MENSUAL").strip().upper(),
            fecha_desde=_clean_optional(fecha_desde, ignore_tokens=("",)),
            fecha_hasta=_clean_optional(fecha_hasta, ignore_tokens=("",)),
            entidad_filter=_clean_optional(entidad_filter),
            mode=norm_mode,
            group_by_entity=norm_group,
        )
        content = _export_bytes(report, report_exp.export_to_excel, ".xlsx")
        filename = f"Informe_Glosas_{report.periodicity}_{report.fecha_desde}_{report.fecha_hasta}.xlsx"
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @web_app.get("/api/v1/glosas/export/pdf")
    def export_glosas_pdf(
        periodicity: str = Query(default="MENSUAL"),
        fecha_desde: str | None = Query(default=None),
        fecha_hasta: str | None = Query(default=None),
        entidad_filter: str | None = Query(default=None),
        mode: str = Query(default="rolling"),
        group_by_entity: str = Query(default="entidad"),
    ) -> Response:
        """Descarga el resumen ejecutivo PDF oficial."""
        norm_mode = "calendar" if str(mode).strip().lower() == "calendar" else "rolling"
        norm_group = "plan" if str(group_by_entity).strip().lower() == "plan" else "entidad"

        report = report_svc.fetch_report(
            periodicity=str(periodicity or "MENSUAL").strip().upper(),
            fecha_desde=_clean_optional(fecha_desde, ignore_tokens=("",)),
            fecha_hasta=_clean_optional(fecha_hasta, ignore_tokens=("",)),
            entidad_filter=_clean_optional(entidad_filter),
            mode=norm_mode,
            group_by_entity=norm_group,
        )
        content = _export_bytes(report, report_exp.export_to_pdf, ".pdf")
        filename = f"Informe_Glosas_{report.periodicity}_{report.fecha_desde}_{report.fecha_hasta}.pdf"
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @web_app.get("/api/v1/analytics/overview")
    def get_analytics_overview(
        codigo_eps: str | None = Query(default=None),
        days: str = Query(default="30"),
    ) -> dict[str, Any]:
        """Obtiene resumen de Trazabilidad y Telemetria desde Mercurio (o modo offline)."""
        eps_clean = _clean_optional(codigo_eps)
        days_clean = str(days or "30").strip().upper()
        desde_str: str | None = None
        if days_clean != "ALL" and days_clean.isdigit():
            desde_str = (date.today() - timedelta(days=int(days_clean))).isoformat()

        try:
            health = mercurio.check_health()
        except Exception as err:
            health = {"ok": False, "error": str(err)}

        if not health.get("ok"):
            return {
                "connected": False,
                "status_message": str(health.get("error") or "Servidor Mercurio no disponible"),
                "kpis": {
                    "total_lotes": 0,
                    "total_facturas": 0,
                    "valor_total_objetado": 0.0,
                    "tasa_homologacion_promedio": 0.0,
                },
                "eps": [],
                "lotes": [],
                "por_eps": [],
                "metricas": [],
            }

        try:
            eps_list = mercurio.get_eps() or []
            lotes_resp = mercurio.get_lotes(
                limit=200,
                desde=desde_str,
                codigo_eps=eps_clean,
            ) or {}
            lotes = list(lotes_resp.get("items") or [])
            metricas = list(mercurio.get_metricas_resumen(desde=desde_str) or [])
        except Exception as err:
            return {
                "connected": False,
                "status_message": str(err),
                "kpis": {
                    "total_lotes": 0,
                    "total_facturas": 0,
                    "valor_total_objetado": 0.0,
                    "tasa_homologacion_promedio": 0.0,
                },
                "eps": [],
                "lotes": [],
                "por_eps": [],
                "metricas": [],
            }

        total_lotes = len(lotes)
        total_facturas = sum(int(x.get("total_facturas") or 0) for x in lotes)
        valor_total_objetado = sum(float(x.get("valor_total_objetado") or 0.0) for x in lotes)
        tasa_prom = (
            sum(float(x.get("tasa_homologacion_pct") or 0.0) for x in lotes) / total_lotes
            if total_lotes > 0
            else 0.0
        )

        eps_map: dict[str, dict[str, Any]] = {}
        for lote in lotes:
            cod = str(lote.get("codigo_eps") or "OTRA").upper()
            if cod not in eps_map:
                eps_map[cod] = {
                    "codigo_eps": cod,
                    "lotes": 0,
                    "facturas": 0,
                    "valor_objetado": 0.0,
                    "valor_facturado": 0.0,
                }
            eps_map[cod]["lotes"] += 1
            eps_map[cod]["facturas"] += int(lote.get("total_facturas") or 0)
            eps_map[cod]["valor_objetado"] += float(lote.get("valor_total_objetado") or 0.0)
            eps_map[cod]["valor_facturado"] += float(lote.get("valor_total_facturado") or 0.0)

        return {
            "connected": True,
            "status_message": "Conectado a Mercurio",
            "kpis": {
                "total_lotes": total_lotes,
                "total_facturas": total_facturas,
                "valor_total_objetado": round(valor_total_objetado, 2),
                "tasa_homologacion_promedio": round(tasa_prom, 1),
            },
            "eps": eps_list,
            "lotes": lotes,
            "por_eps": sorted(eps_map.values(), key=lambda x: x["valor_objetado"], reverse=True),
            "metricas": metricas,
        }

    web_out_dir = _resolve_web_out_dir()
    if web_out_dir is not None:
        web_app.mount(
            "/",
            StaticFiles(directory=str(web_out_dir), html=True),
            name="web_portal",
        )

    return web_app


def _resolve_web_out_dir() -> Path | None:
    """Localiza el build estatico del portal web (web/out) para servirlo en LAN."""
    candidates: list[Path] = [
        Path(__file__).resolve().parents[2] / "web" / "out",
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "web" / "out")

    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    return None


app = create_app()
