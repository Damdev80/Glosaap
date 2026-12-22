"""Exportación del informe de glosas a Excel."""
from __future__ import annotations

import os
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.config.settings import ensure_dir, logger

from .model import ExternalGlosasReportData


def export_to_excel(report: ExternalGlosasReportData, target_path: str) -> str:
    """Genera libro Excel con hojas 'Resumen del Informe' y 'Detalle de Glosas'."""
    ensure_dir(os.path.dirname(os.path.abspath(target_path)))

    wb = openpyxl.Workbook()
    ws_res = wb.active
    if ws_res is None:
        ws_res = wb.create_sheet("Resumen del Informe")
    else:
        ws_res.title = "Resumen del Informe"

    navy_fill = PatternFill("solid", fgColor="1E3A8A")
    sub_fill = PatternFill("solid", fgColor="DBEAFE")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    total_fill = PatternFill("solid", fgColor="E2E8F0")

    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    section_font = Font(name="Calibri", size=11, bold=True, color="1E3A8A")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    body_font = Font(name="Calibri", size=10, color="1E293B")

    thin_side = Side(style="thin", color="CBD5E1")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Encabezado institucional
    ws_res.merge_cells("A1:H1")
    ws_res["A1"] = (
        "DATOS DE PREVISUALIZACIÓN — NO OFICIALES"
        if report.is_preview_data else "CLINICA LA CONCEPCION - INFORME DE GLOSAS (BD EXTERNA)"
    )
    ws_res["A1"].font = title_font
    ws_res["A1"].fill = PatternFill("solid", fgColor="B91C1C") if report.is_preview_data else navy_fill
    ws_res["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_res.row_dimensions[1].height = 28

    grouping_label = (
        "Plan de Beneficios"
        if report.entity_grouping_mode == "plan"
        else "Entidad (NIT / Nombre)"
    )
    meta_rows = [
        ("Periodicidad del Corte:", report.period_label, "Fecha de Generacion:", report.generated_at),
        ("Rango Evaluado:", f"{report.fecha_desde} al {report.fecha_hasta}", "Origen de Datos:", f"{report.database_name}.{report.table_name}"),
        ("Modo de Datos:", "Previsualización" if report.is_preview_data else "Base de Datos Externa", "Agrupacion:", grouping_label),
    ]
    for r_idx, (l1, v1, l2, v2) in enumerate(meta_rows, start=2):
        ws_res.cell(r_idx, 1, l1).font = bold_font
        ws_res.cell(r_idx, 2, v1).font = body_font
        ws_res.cell(r_idx, 4, l2).font = bold_font
        ws_res.cell(r_idx, 5, v2).font = body_font

    # Bloque KPI
    ws_res["A6"] = "INDICADORES PRINCIPALES DEL PERIODO"
    ws_res["A6"].font = section_font
    kpi_headers = [
        "Cantidad de glosas", "Facturas con glosa", "Valor facturado", "Glosas",
        "% Glosado", "Promedio por glosa", "Devoluciones", "Total objetado",
    ]
    kpi_values = [
        report.total_glosas,
        report.total_facturas,
        report.valor_total_facturado,
        report.valor_total_glosado,
        report.porcentaje_glosado / 100.0,
        report.promedio_por_glosa,
        report.valor_devoluciones,
        report.valor_total_objetado,
    ]
    for c_idx, (h, val) in enumerate(zip(kpi_headers, kpi_values, strict=True), start=1):
        c_h = ws_res.cell(7, c_idx, h)
        c_h.font = bold_font
        c_h.fill = sub_fill
        c_h.alignment = Alignment(horizontal="center")
        c_h.border = border

        c_v = ws_res.cell(8, c_idx, val)
        c_v.font = bold_font
        c_v.alignment = Alignment(horizontal="center")
        c_v.border = border
        if c_idx in (3, 4, 6, 7, 8):
            c_v.number_format = "$#,##0"
        elif c_idx == 5:
            c_v.number_format = "0.0%"

    # Tabla 1: Resumen por Entidad (NIT / Nombre) o Plan de Beneficios
    row_cursor = 10
    ent_section_title = (
        "DISTRIBUCION POR PLAN DE BENEFICIOS"
        if report.entity_grouping_mode == "plan"
        else "DISTRIBUCION POR ENTIDAD (NIT / NOMBRE)"
    )
    ws_res.cell(row_cursor, 1, ent_section_title).font = section_font
    row_cursor += 1
    ent_col_title = "Plan de Beneficios" if report.entity_grouping_mode == "plan" else "Entidad / EPS"
    ent_cols = ["NIT", ent_col_title, "Planes", "Cantidad Glosas", "Facturas Unicas", "Valor Facturado", "Valor Glosado", "Participacion %"]
    for c_idx, col_name in enumerate(ent_cols, start=1):
        cell = ws_res.cell(row_cursor, c_idx, col_name)
        cell.font = header_font
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center")
        cell.border = border
    row_cursor += 1

    for idx_item, item in enumerate(report.resumen_por_entidad):
        fill = zebra_fill if idx_item % 2 else PatternFill(fill_type=None)
        vals = [
            item.get("nit") or "",
            item["entidad"],
            item.get("planes_beneficios", 1),
            item["cantidad_glosas"],
            item["facturas_unicas"],
            item["valor_facturado"],
            item["valor_glosado"],
            item["participacion_pct"] / 100.0,
        ]
        for c_idx, val in enumerate(vals, start=1):
            c = ws_res.cell(row_cursor, c_idx, val)
            c.font = body_font
            c.fill = fill
            c.border = border
            if c_idx in (6, 7):
                c.number_format = "$#,##0"
                c.alignment = Alignment(horizontal="right")
            elif c_idx == 8:
                c.number_format = "0.0%"
                c.alignment = Alignment(horizontal="right")
            elif c_idx in (1, 3, 4, 5):
                c.alignment = Alignment(horizontal="center")
        row_cursor += 1

    # Fila Total Entidades
    tot_vals = [
        "",
        "TOTAL GENERAL",
        sum(int(e.get("planes_beneficios", 1)) for e in report.resumen_por_entidad),
        report.total_glosas,
        report.total_facturas,
        report.valor_total_facturado,
        report.valor_total_glosado,
        1.0 if report.total_glosas > 0 else 0.0,
    ]
    for c_idx, val in enumerate(tot_vals, start=1):
        c = ws_res.cell(row_cursor, c_idx, val)
        c.font = bold_font
        c.fill = total_fill
        c.border = border
        if c_idx in (6, 7):
            c.number_format = "$#,##0"
            c.alignment = Alignment(horizontal="right")
        elif c_idx == 8:
            c.number_format = "0.0%"
            c.alignment = Alignment(horizontal="right")
        elif c_idx in (3, 4, 5):
            c.alignment = Alignment(horizontal="center")

    # Tabla 2: Resumen por Estado
    row_cursor += 2
    ws_res.cell(row_cursor, 1, "RESUMEN POR ESTADO DE GLOSA").font = section_font
    row_cursor += 1
    est_cols = ["Estado", "Cantidad Glosas", "Valor Glosado", "Participacion %"]
    for c_idx, col_name in enumerate(est_cols, start=1):
        cell = ws_res.cell(row_cursor, c_idx, col_name)
        cell.font = header_font
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center")
        cell.border = border
    row_cursor += 1

    for idx_st, st in enumerate(report.resumen_por_estado):
        fill = zebra_fill if idx_st % 2 else PatternFill(fill_type=None)
        vals = [st["estado"], st["cantidad_glosas"], st["valor_glosado"], st["participacion_pct"] / 100.0]
        for c_idx, val in enumerate(vals, start=1):
            c = ws_res.cell(row_cursor, c_idx, val)
            c.font = body_font
            c.fill = fill
            c.border = border
            if c_idx == 3:
                c.number_format = "$#,##0"
                c.alignment = Alignment(horizontal="right")
            elif c_idx == 4:
                c.number_format = "0.0%"
                c.alignment = Alignment(horizontal="right")
            elif c_idx == 2:
                c.alignment = Alignment(horizontal="center")
        row_cursor += 1

    res_widths = [22, 34, 20, 20, 18, 22, 20, 22]
    for c_idx, w in enumerate(res_widths, start=1):
        ws_res.column_dimensions[get_column_letter(c_idx)].width = w

    # Helper compartido para escribir hojas de agrupación
    def write_breakdown_sheet(
        sheet_name: str,
        headers: list[str],
        rows_data: list[list[Any]],
        widths: list[int],
        money_col: int,
        pct_col: int,
        center_cols: tuple[int, ...],
        total_row: list[Any] | None = None,
    ) -> None:
        ws = wb.create_sheet(sheet_name)
        for c_idx, h in enumerate(headers, start=1):
            cell = ws.cell(1, c_idx, h)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
        ws.row_dimensions[1].height = 24

        for r_idx, row_vals in enumerate(rows_data, start=2):
            fill = zebra_fill if r_idx % 2 else PatternFill(fill_type=None)
            for c_idx, val in enumerate(row_vals, start=1):
                c = ws.cell(r_idx, c_idx, val)
                c.font = body_font
                c.fill = fill
                c.border = border
                if c_idx == money_col:
                    c.number_format = "$#,##0"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx == pct_col:
                    c.number_format = "0.0%"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx in center_cols:
                    c.alignment = Alignment(horizontal="center")

        if total_row:
            tot_r = len(rows_data) + 2
            for c_idx, val in enumerate(total_row, start=1):
                c = ws.cell(tot_r, c_idx, val)
                c.font = bold_font
                c.fill = total_fill
                c.border = border
                if c_idx == money_col:
                    c.number_format = "$#,##0"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx == pct_col:
                    c.number_format = "0.0%"
                    c.alignment = Alignment(horizontal="right")
                elif c_idx in center_cols:
                    c.alignment = Alignment(horizontal="center")

        for c_idx, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(c_idx)].width = w
        ws.freeze_panes = "A2"
        if rows_data:
            last_col = get_column_letter(len(headers))
            ws.auto_filter.ref = f"A1:{last_col}{len(rows_data) + 1}"

    # Hoja 2: Glosas por Servicio (con código, categoría y CUM/IUM)
    srv_rows = [
        [
            s.get("codigo_servicio", ""),
            s.get("tipo_servicio", "Servicio"),
            s["servicio_glosado"],
            s.get("codigo_cum", ""),
            s.get("codigo_ium", ""),
            s["cantidad_glosas"],
            s["facturas_afectadas"],
            s["total_valor_glosado"],
            s["participacion_pct"] / 100.0,
        ]
        for s in report.resumen_por_servicio
    ]
    srv_tot_cant = sum(s["cantidad_glosas"] for s in report.resumen_por_servicio)
    srv_tot_val = round(sum(s["total_valor_glosado"] for s in report.resumen_por_servicio), 2)
    write_breakdown_sheet(
        sheet_name="Glosas por Servicio",
        headers=[
            "Codigo Servicio",
            "Tipo",
            "Servicio Glosado",
            "Codigo CUM",
            "Codigo IUM",
            "Cantidad Glosas",
            "Facturas Afectadas",
            "Total Valor Glosado",
            "Participacion %",
        ],
        rows_data=srv_rows,
        widths=[18, 16, 46, 18, 20, 16, 18, 22, 16],
        money_col=8,
        pct_col=9,
        center_cols=(1, 2, 4, 5, 6, 7),
        total_row=["TOTAL", "", "", "", "", srv_tot_cant, "", srv_tot_val, 1.0 if srv_tot_val > 0 else 0.0],
    )

    # Hoja 3: Por Centro de Costos
    cc_rows = [
        [
            c.get("codigo_centro_costo", "S/C"),
            c.get("nombre_centro_costo", "SIN CENTRO DE COSTO"),
            c["cantidad_glosas"],
            c["facturas_afectadas"],
            c["total_valor_glosado"],
            c["participacion_pct"] / 100.0,
        ]
        for c in report.resumen_por_centro_costo
    ]
    cc_tot_cant = sum(c["cantidad_glosas"] for c in report.resumen_por_centro_costo)
    cc_tot_val = round(sum(c["total_valor_glosado"] for c in report.resumen_por_centro_costo), 2)
    write_breakdown_sheet(
        sheet_name="Por Centro de Costos",
        headers=["Codigo CC", "Centro de Costos", "Cantidad Glosas", "Facturas Afectadas", "Total Valor Glosado", "Participacion %"],
        rows_data=cc_rows,
        widths=[14, 42, 18, 18, 22, 16],
        money_col=5,
        pct_col=6,
        center_cols=(1, 3, 4),
        total_row=["TOTAL", "", cc_tot_cant, "", cc_tot_val, 1.0 if cc_tot_val > 0 else 0.0],
    )

    # Hoja 4: Top Motivos Generales
    mot_rows = [
        [
            m.get("codigo_motivo", "OT"),
            m.get("motivo_general", "OTROS"),
            m["cantidad_glosas"],
            m["facturas_afectadas"],
            m["total_valor_glosado"],
            m["participacion_pct"] / 100.0,
        ]
        for m in report.resumen_top_motivos
    ]
    mot_tot_cant = sum(m["cantidad_glosas"] for m in report.resumen_top_motivos)
    mot_tot_val = round(sum(m["total_valor_glosado"] for m in report.resumen_top_motivos), 2)
    write_breakdown_sheet(
        sheet_name="Top Motivos",
        headers=["Codigo", "Motivo General", "Cantidad Glosas", "Facturas Afectadas", "Total Valor Glosado", "Participacion %"],
        rows_data=mot_rows,
        widths=[14, 30, 18, 18, 22, 16],
        money_col=5,
        pct_col=6,
        center_cols=(1, 3, 4),
        total_row=["TOTAL", "", mot_tot_cant, "", mot_tot_val, 1.0 if mot_tot_val > 0 else 0.0],
    )

    # Hoja 5: Glosas por Facturador
    fac_rows = [
        [
            f["usuario_facturador"],
            f["nombre_facturador"],
            f["cantidad_items_glosados"],
            f["facturas_glosadas"],
            f["total_valor_glosado"],
            f["participacion_pct"] / 100.0,
        ]
        for f in report.resumen_por_facturador
    ]
    fac_tot_items = sum(f["cantidad_items_glosados"] for f in report.resumen_por_facturador)
    fac_tot_val = round(sum(f["total_valor_glosado"] for f in report.resumen_por_facturador), 2)
    write_breakdown_sheet(
        sheet_name="Glosas por Facturador",
        headers=["Usuario Facturador", "Nombre Facturador", "Items Glosados", "Facturas Glosadas", "Total Valor Glosado", "Participacion %"],
        rows_data=fac_rows,
        widths=[20, 36, 18, 18, 22, 16],
        money_col=5,
        pct_col=6,
        center_cols=(1, 3, 4),
        total_row=["TOTAL", "", fac_tot_items, "", fac_tot_val, 1.0 if fac_tot_val > 0 else 0.0],
    )

    # Hoja 6: Top Conceptos de Objecion
    con_rows = [
        [
            c["codigo_concepto"],
            c["nombre_concepto"],
            c["clase_objecion"],
            c["cantidad_glosas"],
            c["facturas_afectadas"],
            c["total_valor_glosado"],
            c["participacion_pct"] / 100.0,
        ]
        for c in report.resumen_top_conceptos
    ]
    con_tot_cant = sum(c["cantidad_glosas"] for c in report.resumen_top_conceptos)
    con_tot_val = round(sum(c["total_valor_glosado"] for c in report.resumen_top_conceptos), 2)
    write_breakdown_sheet(
        sheet_name="Top Conceptos Objecion",
        headers=["Codigo Concepto", "Nombre Concepto", "Clase Objecion", "Cantidad Glosas", "Facturas Afectadas", "Total Valor Glosado", "Participacion %"],
        rows_data=con_rows,
        widths=[16, 54, 18, 18, 18, 22, 16],
        money_col=6,
        pct_col=7,
        center_cols=(1, 3, 4, 5),
        total_row=["TOTAL", "", "", con_tot_cant, "", con_tot_val, 1.0 if con_tot_val > 0 else 0.0],
    )

    # Hoja 7: Detalle de Glosas
    ws_det = wb.create_sheet("Detalle de Glosas")
    det_headers = [
        "ID Glosa",
        "Ref. Glosa EPS",
        "Fecha Glosa",
        "Fecha Registro",
        "Factura",
        "Fecha Factura",
        "Fecha Servicio",
        "Dias Fact-Glosa",
        "NIT Entidad",
        "Entidad / EPS",
        "Plan de Beneficios",
        "Codigo Glosa",
        "Concepto / Observacion",
        "Codigo Servicio",
        "Tipo Servicio",
        "Servicio Glosado",
        "Codigo CUM",
        "Codigo IUM",
        "Cod. CC",
        "Centro de Costo",
        "Estado",
        "Valor Facturado",
        "Valor Glosado",
    ]
    for c_idx, h in enumerate(det_headers, start=1):
        cell = ws_det.cell(1, c_idx, h)
        cell.font = header_font
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws_det.row_dimensions[1].height = 24

    fast_mode = len(report.registros) > 5000
    no_fill = PatternFill(fill_type=None)
    right_align = Alignment(horizontal="right")
    center_align = Alignment(horizontal="center")

    for r_idx, reg in enumerate(report.registros, start=2):
        fill = zebra_fill if (not fast_mode and r_idx % 2) else no_fill
        dias_fg = reg.get("dias_factura_glosa")
        row_vals = [
            reg["id_glosa"],
            reg.get("referencia_glosa_eps", ""),
            reg["fecha_glosa"],
            reg.get("fecha_registro_glosa", ""),
            reg["numero_factura"],
            reg.get("fecha_factura", ""),
            reg.get("fecha_servicio", ""),
            "" if dias_fg is None else dias_fg,
            reg.get("nit_entidad", ""),
            reg["entidad_eps"],
            reg.get("plan_beneficios", ""),
            reg["codigo_glosa"],
            reg["concepto_glosa"],
            reg.get("codigo_servicio", ""),
            reg.get("tipo_servicio", ""),
            reg.get("servicio_glosado", ""),
            reg.get("codigo_cum", ""),
            reg.get("codigo_ium", ""),
            reg.get("codigo_centro_costo", ""),
            reg.get("centro_costo", ""),
            reg["estado_glosa"],
            reg["valor_facturado"],
            reg["valor_glosado"],
        ]
        for c_idx, val in enumerate(row_vals, start=1):
            c = ws_det.cell(r_idx, c_idx, val)
            if not fast_mode:
                c.font = body_font
                c.fill = fill
                c.border = border
            if c_idx in (22, 23):
                c.number_format = "$#,##0"
                c.alignment = right_align
            elif c_idx in (1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 14, 15, 17, 18, 19, 21):
                c.alignment = center_align

    det_widths = [12, 15, 13, 14, 16, 13, 14, 15, 14, 28, 30, 13, 40, 16, 15, 30, 16, 18, 10, 24, 14, 18, 18]
    for c_idx, w in enumerate(det_widths, start=1):
        ws_det.column_dimensions[get_column_letter(c_idx)].width = w
    ws_det.freeze_panes = "A2"
    if report.registros:
        ws_det.auto_filter.ref = f"A1:W{len(report.registros) + 1}"

    wb.save(target_path)
    logger.info("Informe Excel exportado en: %s", target_path)
    return target_path
