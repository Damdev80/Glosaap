"""Mapeo de filas DGH a los registros y resúmenes del proveedor."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .expressions import MOTIVO_GENERAL_LABELS, _clean_med_code, _clean_text


def records(rows: list[Any], col_idx: dict[str, int]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in rows:
        motivo = _clean_text(row[col_idx["MotivoGlosa"]])
        obs_det = _clean_text(row[col_idx["ObservacionDetalle"]])
        obs_gen = _clean_text(row[col_idx["ObservacionGeneral"]])
        if obs_det and motivo and obs_det.lower() != motivo.lower():
            concepto = f"{motivo} - {obs_det}"
        else:
            concepto = obs_det or motivo or obs_gen

        tipo_srv = _clean_text(row[col_idx["TipoServicio"]]) if "TipoServicio" in col_idx else "Servicio"
        cum_val = _clean_med_code(row[col_idx["CodigoCUM"]]) if "CodigoCUM" in col_idx else ""
        ium_val = _clean_med_code(row[col_idx["CodigoIUM"]]) if "CodigoIUM" in col_idx else ""
        if tipo_srv != "Medicamento":
            cum_val = ""
            ium_val = ""

        dias_val = row[col_idx["DiasEntreFacturaYGlosa"]] if "DiasEntreFacturaYGlosa" in col_idx else None
        records.append(
            {
                "NumeroGlosaInterno": row[col_idx["NumeroGlosaInterno"]],
                "ReferenciaGlosaEPS": _clean_text(row[col_idx["ReferenciaGlosaEPS"]]) if "ReferenciaGlosaEPS" in col_idx else "",
                "FechaFactura": row[col_idx["FechaFactura"]] if "FechaFactura" in col_idx else None,
                "FechaServicio": row[col_idx["FechaServicio"]] if "FechaServicio" in col_idx else None,
                "FechaGlosa": row[col_idx["FechaGlosa"]],
                "FechaRegistroGlosa": row[col_idx["FechaRegistroGlosa"]] if "FechaRegistroGlosa" in col_idx else None,
                "DiasEntreFacturaYGlosa": int(dias_val) if dias_val is not None else None,
                "NumeroFactura": row[col_idx["NumeroFactura"]],
                "NitEntidad": _clean_text(row[col_idx["NitEntidad"]]) if "NitEntidad" in col_idx else "",
                "Entidad": _clean_text(row[col_idx["Entidad"]]) or "SIN ENTIDAD",
                "PlanBeneficios": _clean_text(row[col_idx["PlanBeneficios"]]) if "PlanBeneficios" in col_idx else "",
                "CodigoMotivoGlosa": _clean_text(row[col_idx["CodigoMotivoGlosa"]]),
                "MotivoGeneralCodigo": _clean_text(row[col_idx["MotivoGeneralCodigo"]]) if "MotivoGeneralCodigo" in col_idx else "",
                "ConceptoGlosa": concepto,
                "ObservacionGeneral": obs_gen,
                "ValorFacturado": row[col_idx["ValorFacturado"]],
                "ValorGlosado": row[col_idx["ValorGlosado"]],
                "CodigoServicio": _clean_text(row[col_idx["CodigoServicio"]]) if "CodigoServicio" in col_idx else "",
                "TipoServicio": tipo_srv or "Servicio",
                "ServicioGlosado": _clean_text(row[col_idx["ServicioGlosado"]]),
                "CodigoCUM": cum_val,
                "CodigoIUM": ium_val,
                "CodigoCentroCosto": _clean_text(row[col_idx["CodigoCentroCosto"]]) if "CodigoCentroCosto" in col_idx else "",
                "NombreCentroCosto": _clean_text(row[col_idx["NombreCentroCosto"]]),
                "EstadoGlosa": _clean_text(row[col_idx["EstadoGlosa"]]) or "CONFIRMADA",
                "TipoObjecion": _clean_text(row[col_idx["TipoObjecion"]]) if "TipoObjecion" in col_idx else "",
                "EstadoObjecionCXC": _clean_text(row[col_idx["EstadoObjecionCXC"]]) if "EstadoObjecionCXC" in col_idx else "Glosa Inicial",
            }
        )
    return records


def servicios(rows: list[Any]) -> list[dict[str, Any]]:
    por_servicio = []
    for r in rows:
        tipo_srv = _clean_text(r[2]) or "Servicio"
        cum_val = _clean_med_code(r[3]) if tipo_srv == "Medicamento" else ""
        ium_val = _clean_med_code(r[4]) if tipo_srv == "Medicamento" else ""
        por_servicio.append(
            {
                "codigo_servicio": _clean_text(r[0]),
                "servicio_glosado": _clean_text(r[1]) or "SIN SERVICIO ASOCIADO",
                "tipo_servicio": tipo_srv,
                "codigo_cum": cum_val,
                "codigo_ium": ium_val,
                "cantidad_glosas": int(r[5] or 0),
                "facturas_afectadas": int(r[6] or 0),
                "total_valor_glosado": r[7] or 0,
            }
        )
    return por_servicio


def facturadores(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "usuario_facturador": _clean_text(r[0]) or "SIN USUARIO",
            "nombre_facturador": _clean_text(r[1]) or "SIN NOMBRE",
            "cantidad_items_glosados": int(r[2] or 0),
            "facturas_glosadas": int(r[3] or 0),
            "total_valor_glosado": r[4] or 0,
        }
        for r in rows
    ]


def conceptos(rows: list[Any]) -> list[dict[str, Any]]:
    top_conceptos = []
    for r in rows:
        cod_c = _clean_text(r[0])
        raw_clase = _clean_text(r[2])
        if not raw_clase or raw_clase.lower() == "ninguno":
            pref = cod_c[:2].upper()
            if pref == "CL":
                raw_clase = "Asistencial"
            elif pref in ("TA", "CO"):
                raw_clase = "Contractual"
            else:
                raw_clase = "Administrativa"
        top_conceptos.append(
            {
                "codigo_concepto": cod_c,
                "nombre_concepto": _clean_text(r[1]),
                "clase_objecion": raw_clase,
                "cantidad_glosas": int(r[3] or 0),
                "facturas_afectadas": int(r[4] or 0),
                "total_valor_glosado": r[5] or 0,
            }
        )
    return top_conceptos


def centros_costo(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "codigo_centro_costo": _clean_text(r[0]) or "S/C",
            "nombre_centro_costo": _clean_text(r[1]) or "SIN CENTRO DE COSTO",
            "cantidad_glosas": int(r[2] or 0),
            "facturas_afectadas": int(r[3] or 0),
            "total_valor_glosado": r[4] or 0,
        }
        for r in rows
    ]


def motivos(rows: list[Any]) -> list[dict[str, Any]]:
    top_motivos = []
    for r in rows:
        cod_m = (_clean_text(r[0]) or "OT").upper()
        top_motivos.append(
            {
                "codigo_motivo": cod_m,
                "motivo_general": MOTIVO_GENERAL_LABELS.get(cod_m, "OTROS"),
                "cantidad_glosas": int(r[1] or 0),
                "facturas_afectadas": int(r[2] or 0),
                "total_valor_glosado": r[3] or 0,
            }
        )
    return top_motivos


def factura_items(rows: list[Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for r in rows:
        items.append(
            {
                "OidCXC": r[0],
                "NumeroFactura": _clean_text(r[1]),
                "OidIngreso": r[2],
                "OidSerPro": r[3],
                "TipoItem": _clean_text(r[4]),
                "CodigoIPS_Producto": _clean_text(r[5]),
                "CodigoCUPS": _clean_text(r[6]),
                "NombreServicioProducto": _clean_text(r[7]),
                "Cantidad": float(r[8] or 0),
                "ValorUnitarioEntidad": float(r[9] or 0),
                "ValorTotalEntidad": float(r[10] or 0),
                "ValorServicio": float(r[11] or 0),
                "CodigoCentroCosto": _clean_text(r[12]),
                "NombreCentroCosto": _clean_text(r[13]),
            }
        )
    return items


def pendientes(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "id_glosa": _clean_text(r[0]),
            "numero_factura": _clean_text(r[1]),
            "fecha_glosa": r[2].date().isoformat() if isinstance(r[2], datetime) else (r[2].isoformat() if isinstance(r[2], date) else _clean_text(r[2])[:10]),
            "nit_entidad": _clean_text(r[3]),
            "entidad_eps": _clean_text(r[4]) or "SIN ENTIDAD",
            "tipo_objecion": _clean_text(r[5]) or "Glosa",
            "estado_cxc": _clean_text(r[6]) or "Otro",
            "items_pendientes": int(r[7] or 0),
            "valor_pendiente": float(r[8] or 0),
        }
        for r in rows
    ]


def estado_cxc(rows: list[Any]) -> list[dict[str, Any]]:
    est_names = {
        3: "Objetada",
        10: "Factura Devuelta",
        11: "Glosa Ratificada",
        13: "Devolucion",
    }
    por_estado_cxc = [
        {
            "estado_codigo": int(r[0] or 0),
            "estado_nombre": est_names.get(int(r[0] or 0), f"Estado {r[0]}"),
            "facturas": int(r[1] or 0),
            "saldo_pendiente": float(r[2] or 0),
        }
        for r in rows
    ]
    return por_estado_cxc


def tramites_centro_costo(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "codigo_centro_costo": _clean_text(r[0]) or "S/C",
            "nombre_centro_costo": _clean_text(r[1]) or "SIN CENTRO DE COSTO",
            "tramites": int(r[2] or 0),
            "items": int(r[3] or 0),
            "valor_objetado": float(r[4] or 0),
            "valor_aceptado": float(r[5] or 0),
            "valor_nota_credito": float(r[6] or 0),
            "valor_levantado": float(r[7] or 0),
        }
        for r in rows
    ]


def tramites_entidad(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "nit_entidad": _clean_text(r[0]),
            "entidad_eps": _clean_text(r[1]) or "SIN ENTIDAD",
            "tramites": int(r[2] or 0),
            "items": int(r[3] or 0),
            "valor_objetado": float(r[4] or 0),
            "valor_aceptado": float(r[5] or 0),
            "valor_nota_credito": float(r[6] or 0),
            "valor_levantado": float(r[7] or 0),
        }
        for r in rows
    ]


def conciliaciones(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "numero_conciliacion": _clean_text(r[0]),
            "fecha_conciliacion": r[1].date().isoformat() if isinstance(r[1], datetime) else (r[1].isoformat() if isinstance(r[1], date) else _clean_text(r[1])[:10]),
            "numero_factura": _clean_text(r[2]),
            "nit_entidad": _clean_text(r[3]),
            "entidad_eps": _clean_text(r[4]) or "SIN ENTIDAD",
            "valor_soportado": float(r[5] or 0),
            "valor_aceptado": float(r[6] or 0),
            "valor_conciliado": float(r[7] or 0),
            "valor_pendiente": float(r[8] or 0),
        }
        for r in rows
    ]


def recaudo_entidad(rows: list[Any]) -> list[dict[str, Any]]:
    por_entidad = []
    for r in rows:
        v_fac = float(r[3] or 0)
        v_abono = float(r[6] or 0)
        v_tras = float(r[8] or 0)
        recaudo_eff = v_abono + v_tras
        por_entidad.append(
            {
                "nit_entidad": _clean_text(r[0]),
                "entidad_eps": _clean_text(r[1]) or "SIN ENTIDAD",
                "facturas": int(r[2] or 0),
                "valor_facturado": v_fac,
                "valor_glosado": float(r[4] or 0),
                "valor_devuelto": float(r[10] or 0),
                "saldo_actual": float(r[5] or 0),
                "abonos_totales": v_abono,
                "recaudo_caja_periodo": float(r[7] or 0),
                "traslados_pagos": v_tras,
                "notas_credito": float(r[9] or 0),
                "recaudo_efectivo": recaudo_eff,
                "tasa_recaudo_pct": round((recaudo_eff / v_fac) * 100.0, 2) if v_fac > 0 else 0.0,
            }
        )
    return por_entidad


def recaudo_facturas(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "numero_factura": _clean_text(r[0]),
            "nit_entidad": _clean_text(r[1]),
            "entidad_eps": _clean_text(r[2]) or "SIN ENTIDAD",
            "valor_inicial": float(r[3] or 0),
            "saldo_actual": float(r[4] or 0),
            "abonos_totales": float(r[5] or 0),
            "recaudo_caja_periodo": float(r[6] or 0),
            "traslados_pagos": float(r[7] or 0),
            "notas_credito": float(r[8] or 0),
        }
        for r in rows
    ]


def reincidencias(rows: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "codigo_centro_costo": _clean_text(r[0]) or "S/C",
            "nombre_centro_costo": _clean_text(r[1]) or "SIN CENTRO DE COSTO",
            "codigo_motivo": _clean_text(r[2]),
            "nombre_motivo": _clean_text(r[3]),
            "ocurrencias": int(r[4] or 0),
            "facturas_afectadas": int(r[5] or 0),
            "meses_con_incidencia": int(r[6] or 0),
            "valor_glosado": float(r[7] or 0),
        }
        for r in rows
    ]


def devoluciones(rows: list[Any], d_desde: date, d_hasta: date) -> dict[str, Any]:
    detalle = []
    for r in rows:
        f_fac = r[3].date().isoformat() if isinstance(r[3], datetime) else (r[3].isoformat() if isinstance(r[3], date) else _clean_text(r[3])[:10])
        f_dev = r[4].date().isoformat() if isinstance(r[4], datetime) else (r[4].isoformat() if isinstance(r[4], date) else _clean_text(r[4])[:10])
        detalle.append(
            {
                "id_glosa": _clean_text(r[0]),
                "referencia_glosa_eps": _clean_text(r[1]),
                "numero_factura": _clean_text(r[2]),
                "fecha_factura": f_fac,
                "fecha_glosa": f_dev,
                "nit_entidad": _clean_text(r[5]),
                "entidad_eps": _clean_text(r[6]) or "SIN ENTIDAD",
                "codigo_glosa": _clean_text(r[7]),
                "concepto_glosa": _clean_text(r[8]),
                "estado_cxc": _clean_text(r[9]) or "Factura Devuelta",
                "valor_facturado": float(r[10] or 0),
                "valor_devuelto": float(r[11] or 0),
                "observacion_general": _clean_text(r[12]),
            }
        )

    tot_val = sum(d["valor_devuelto"] for d in detalle)
    tot_fac = len({d["numero_factura"] for d in detalle if d["numero_factura"]})

    # Agrupacion por causal de devolucion
    mot_map: dict[str, dict[str, Any]] = {}
    for d in detalle:
        cod = d["codigo_glosa"] or "DE"
        if cod not in mot_map:
            mot_map[cod] = {
                "codigo_concepto": cod,
                "nombre_concepto": d["concepto_glosa"],
                "cantidad": 0,
                "_facs": set(),
                "valor_devuelto": 0.0,
            }
        mot_map[cod]["cantidad"] += 1
        if d["numero_factura"]:
            mot_map[cod]["_facs"].add(d["numero_factura"])
        mot_map[cod]["valor_devuelto"] += d["valor_devuelto"]

    por_motivo = [
        {
            "codigo_concepto": v["codigo_concepto"],
            "nombre_concepto": v["nombre_concepto"],
            "cantidad": v["cantidad"],
            "facturas": len(v["_facs"]),
            "valor_devuelto": v["valor_devuelto"],
            "participacion_pct": round((v["valor_devuelto"] / tot_val) * 100.0, 2) if tot_val > 0 else 0.0,
        }
        for v in sorted(mot_map.values(), key=lambda x: x["valor_devuelto"], reverse=True)
    ]

    # Agrupacion por entidad EPS / NIT
    ent_map: dict[str, dict[str, Any]] = {}
    for d in detalle:
        ekey = f"{d['nit_entidad']}::{d['entidad_eps']}"
        if ekey not in ent_map:
            ent_map[ekey] = {
                "nit_entidad": d["nit_entidad"],
                "entidad_eps": d["entidad_eps"],
                "cantidad": 0,
                "_facs": set(),
                "valor_devuelto": 0.0,
            }
        ent_map[ekey]["cantidad"] += 1
        if d["numero_factura"]:
            ent_map[ekey]["_facs"].add(d["numero_factura"])
        ent_map[ekey]["valor_devuelto"] += d["valor_devuelto"]

    por_entidad = [
        {
            "nit_entidad": v["nit_entidad"],
            "entidad_eps": v["entidad_eps"],
            "cantidad": v["cantidad"],
            "facturas": len(v["_facs"]),
            "valor_devuelto": v["valor_devuelto"],
            "participacion_pct": round((v["valor_devuelto"] / tot_val) * 100.0, 2) if tot_val > 0 else 0.0,
        }
        for v in sorted(ent_map.values(), key=lambda x: x["valor_devuelto"], reverse=True)
    ]

    return {
        "fecha_desde": d_desde.isoformat(),
        "fecha_hasta": d_hasta.isoformat(),
        "resumen": {
            "total_devoluciones": len(detalle),
            "total_facturas": tot_fac,
            "valor_total_devuelto": tot_val,
            "promedio_por_devolucion": (tot_val / len(detalle)) if detalle else 0.0,
        },
        "por_motivo": por_motivo,
        "por_entidad": por_entidad,
        "detalle": detalle,
    }
