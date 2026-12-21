"""Generación nativa del informe ejecutivo en PDF."""
from __future__ import annotations

import os
from datetime import datetime

from app.config.settings import ensure_dir, logger

from .model import ExternalGlosasReportData


def _format_money_cop(val: float | int | None) -> str:
    """Formatea valores monetarios en pesos colombianos sin decimales innecesarios."""
    try:
        return f"${float(val or 0.0):,.0f}".replace(",", ".")
    except (TypeError, ValueError, OverflowError):
        return "$0"


def _pdf_escape(text: str) -> bytes:
    """Escapa paréntesis/barras y codifica a WinAnsi (cp1252) para PDF Type1 estándar."""
    safe = str(text or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return safe.encode("cp1252", errors="replace")


class _NativePdfBuilder:
    """Generador ligero de documentos PDF 1.4 multipágina con tablas e identidad visual."""

    PAGE_W = 792.0  # Carta Horizontal (Landscape) para máxima legibilidad en tablas
    PAGE_H = 612.0
    MARGIN_X = 36.0
    MARGIN_BOTTOM = 36.0

    def __init__(self):
        self._pages: list[list[bytes]] = []
        self._current: list[bytes] = []
        self.y = self.PAGE_H - 36.0
        self.new_page()

    def new_page(self) -> None:
        self._current = []
        self._pages.append(self._current)
        self.y = self.PAGE_H - 36.0

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
        line_width: float = 0.6,
    ) -> None:
        cmds: list[bytes] = []
        if fill_rgb is not None:
            cmds.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg".encode("ascii"))
        if stroke_rgb is not None:
            cmds.append(f"{line_width:.2f} w {stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG".encode("ascii"))
        cmds.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re".encode("ascii"))
        if fill_rgb is not None and stroke_rgb is not None:
            cmds.append(b"B")
        elif fill_rgb is not None:
            cmds.append(b"f")
        else:
            cmds.append(b"S")
        self._current.append(b" ".join(cmds))

    def text(
        self,
        x: float,
        y: float,
        txt: str,
        size: float = 9.0,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.12, 0.16, 0.23),
        align: str = "left",
        max_chars: int | None = None,
    ) -> None:
        s = str(txt or "")
        if max_chars and len(s) > max_chars:
            s = s[: max(max_chars - 3, 1)] + "..."

        font_key = "F2" if bold else "F1"
        draw_x = x
        if align == "right":
            approx_w = len(s) * size * (0.52 if bold else 0.48)
            draw_x = x - approx_w
        elif align == "center":
            approx_w = len(s) * size * (0.52 if bold else 0.48)
            draw_x = x - approx_w / 2.0

        escaped = _pdf_escape(s)
        cmd = (
            b"BT "
            + f"/{font_key} {size:.1f} Tf {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg "
            f"1 0 0 1 {draw_x:.2f} {y:.2f} Tm (".encode("ascii")
            + escaped
            + b") Tj ET"
        )
        self._current.append(cmd)

    def build_bytes(self, title_meta: str = "Informe de Glosas - Glosaap") -> bytes:
        total_pages = len(self._pages)
        for idx, page_cmds in enumerate(self._pages, start=1):
            footer_left = f"Glosaap - Clinica La Concepcion | Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            footer_right = f"Pagina {idx} de {total_pages}"
            page_cmds.append(b"0.78 0.82 0.88 RG 0.5 w 36.00 28.00 m 756.00 28.00 l S")
            escaped_l = _pdf_escape(footer_left)
            escaped_r = _pdf_escape(footer_right)
            page_cmds.append(
                b"BT /F1 7.5 Tf 0.40 0.45 0.52 rg 1 0 0 1 36.00 17.00 Tm (" + escaped_l + b") Tj ET"
            )
            approx_r = len(footer_right) * 7.5 * 0.48
            page_cmds.append(
                b"BT /F1 7.5 Tf 0.40 0.45 0.52 rg 1 0 0 1 "
                + f"{756.0 - approx_r:.2f} 17.00 Tm (".encode("ascii")
                + escaped_r
                + b") Tj ET"
            )

        objects: list[bytes] = []
        # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold
        page_obj_nums: list[int] = []
        next_obj_num = 5
        page_pairs: list[tuple[int, int, bytes]] = []
        for page_cmds in self._pages:
            stream_data = b"\n".join(page_cmds)
            page_id = next_obj_num
            content_id = next_obj_num + 1
            next_obj_num += 2
            page_obj_nums.append(page_id)
            page_pairs.append((page_id, content_id, stream_data))

        kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_nums)
        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(f"<< /Type /Pages /Kids [ {kids_ref} ] /Count {len(page_obj_nums)} >>".encode("ascii"))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

        for _page_id, content_id, stream_data in page_pairs:
            page_dict = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.PAGE_W:.0f} {self.PAGE_H:.0f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>"
            ).encode("ascii")
            content_obj = (
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
                + stream_data
                + b"\nendstream"
            )
            objects.append(page_dict)
            objects.append(content_obj)

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for idx, obj_body in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj_body)
            out.extend(b"\nendobj\n")

        xref_offset = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_offset}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(out)


def export_to_pdf(report: ExternalGlosasReportData, target_path: str) -> str:
    """Genera resumen ejecutivo PDF con KPIs y 5 tablas ejecutivas."""
    ensure_dir(os.path.dirname(os.path.abspath(target_path)))

    pdf = _NativePdfBuilder()
    navy = (0.118, 0.227, 0.541)
    white = (1.0, 1.0, 1.0)
    slate_dark = (0.09, 0.14, 0.22)
    slate_muted = (0.39, 0.45, 0.55)
    card_bg = (0.95, 0.97, 0.99)
    zebra_bg = (0.97, 0.98, 0.99)
    total_bg = (0.89, 0.91, 0.94)
    border_col = (0.80, 0.84, 0.90)

    def draw_page_banner(title_suffix: str = ""):
        if report.is_preview_data:
            pdf.text(36, 586, "DATOS DE PREVISUALIZACIÓN — NO OFICIALES", size=11, bold=True, rgb=(0.75, 0, 0))
        pdf.rect(36, 536, 720, 44, fill_rgb=navy)
        pdf.text(48, 561, f"CLINICA LA CONCEPCION - INFORME EJECUTIVO DE GLOSAS{title_suffix}", size=13, bold=True, rgb=white)
        grouping_txt = "Plan de Beneficios" if report.entity_grouping_mode == "plan" else "NIT / Entidad"
        sub = (
            f"Corte: {report.period_label} ({report.fecha_desde} al {report.fecha_hasta})  |  "
            f"Agrupacion: {grouping_txt}  |  Origen: {report.database_name}.{report.table_name}"
        )
        pdf.text(48, 545, sub, size=8.5, bold=False, rgb=(0.86, 0.92, 1.0))

    def draw_table_header(y_pos: float, cols: list[tuple[str, float, float, str]]) -> float:
        pdf.rect(36, y_pos - 4, 720, 17, fill_rgb=navy)
        for col_title, cx, cw, align in cols:
            tx = cx + 6 if align == "left" else (cx + cw / 2 if align == "center" else cx + cw - 6)
            pdf.text(tx, y_pos + 2, col_title, size=8.0, bold=True, rgb=white, align=align)
        return y_pos - 17.0

    def draw_pdf_table(
        y_pos: float,
        title: str,
        page_suffix: str,
        cols: list[tuple[str, float, float, str]],
        rows: list[list[tuple[str, float, float, str, int]]],
        total_row: list[tuple[str, float, float, str, int]] | None = None,
    ) -> float:
        if y_pos < 115.0:
            pdf.new_page()
            draw_page_banner(page_suffix)
            y_pos = 510.0

        pdf.text(36, y_pos, title, size=10.5, bold=True, rgb=navy)
        y_pos -= 18.0
        y_pos = draw_table_header(y_pos, cols)

        for idx_r, row_cells in enumerate(rows):
            if y_pos < 52.0:
                pdf.new_page()
                draw_page_banner(page_suffix)
                y_pos = draw_table_header(510.0, cols)
            if idx_r % 2 == 1:
                pdf.rect(36, y_pos - 4, 720, 15, fill_rgb=zebra_bg)
            for val_txt, cx, cw, align, max_c in row_cells:
                tx = cx + 6 if align == "left" else (cx + cw / 2 if align == "center" else cx + cw - 6)
                pdf.text(tx, y_pos + 1, val_txt, size=7.8, rgb=slate_dark, align=align, max_chars=max_c)
            y_pos -= 15.0

        if total_row:
            if y_pos < 52.0:
                pdf.new_page()
                draw_page_banner(page_suffix)
                y_pos = 510.0
            pdf.rect(36, y_pos - 4, 720, 16, fill_rgb=total_bg)
            for val_txt, cx, cw, align, max_c in total_row:
                tx = cx + 6 if align == "left" else (cx + cw / 2 if align == "center" else cx + cw - 6)
                pdf.text(tx, y_pos + 1, val_txt, size=8.0, bold=True, rgb=slate_dark, align=align, max_chars=max_c)
            y_pos -= 16.0

        return y_pos - 18.0

    draw_page_banner()

    def count_label(count: int, singular: str, plural: str) -> str:
        return f"{count:,} {singular if count == 1 else plural}".replace(",", ".")

    # Tarjetas KPI (5 tarjetas horizontales)
    kpis = [
        ("Total objetado", _format_money_cop(report.valor_total_objetado), "Glosas y devoluciones"),
        ("Glosas", _format_money_cop(report.valor_total_glosado), f"{report.porcentaje_glosado:.1f}% del facturado"),
        ("Devoluciones", _format_money_cop(report.valor_devoluciones), count_label(report.cantidad_devoluciones, "ítem", "ítems")),
        ("Valor facturado", _format_money_cop(report.valor_total_facturado), count_label(report.total_facturas, "factura", "facturas") + " con glosa"),
        ("Promedio por glosa", _format_money_cop(report.promedio_por_glosa), count_label(report.total_glosas, "ítem", "ítems") + " de glosa"),
    ]
    card_w = 136.0
    gap = 10.0
    kpi_y = 468.0
    for idx, (lbl, val, sub_lbl) in enumerate(kpis):
        cx = 36.0 + idx * (card_w + gap)
        pdf.rect(cx, kpi_y, card_w, 54, fill_rgb=card_bg, stroke_rgb=border_col, line_width=0.7)
        pdf.text(cx + 8, kpi_y + 40, lbl, size=8.0, bold=True, rgb=slate_muted)
        pdf.text(cx + 8, kpi_y + 22, val, size=12.0, bold=True, rgb=slate_dark)
        pdf.text(cx + 8, kpi_y + 8, sub_lbl, size=7.5, bold=False, rgb=slate_muted)

    y_cursor = 446.0

    # TABLA 1: Resumen por Entidad (NIT / Nombre) o Plan de Beneficios
    t1_title = (
        "Tabla 1. Resumen por Plan de Beneficios (Top 10)"
        if report.entity_grouping_mode == "plan"
        else "Tabla 1. Resumen por Entidad / EPS - NIT (Top 10)"
    )
    t1_cols = [
        ("NIT", 36, 70, "center"),
        ("Plan de Beneficios" if report.entity_grouping_mode == "plan" else "Entidad / EPS", 110, 196, "left"),
        ("Glosas", 310, 62, "center"),
        ("Facturas", 376, 62, "center"),
        ("Valor Facturado", 442, 108, "right"),
        ("Valor Glosado", 554, 108, "right"),
        ("Particip.", 666, 80, "right"),
    ]
    t1_rows = [
        [
            (ent.get("nit") or "-", 36, 70, "center", 14),
            (ent["entidad"], 110, 196, "left", 34),
            (str(ent["cantidad_glosas"]), 310, 62, "center", 10),
            (str(ent["facturas_unicas"]), 376, 62, "center", 10),
            (_format_money_cop(ent["valor_facturado"]), 442, 108, "right", 17),
            (_format_money_cop(ent["valor_glosado"]), 554, 108, "right", 17),
            (f"{ent['participacion_pct']:.1f}%", 666, 80, "right", 10),
        ]
        for ent in report.resumen_por_entidad[:10]
    ]
    t1_total = [
        ("", 36, 70, "center", 10),
        ("TOTAL GENERAL", 110, 196, "left", 25),
        (str(report.total_glosas), 310, 62, "center", 10),
        (str(report.total_facturas), 376, 62, "center", 10),
        (_format_money_cop(report.valor_total_facturado), 442, 108, "right", 17),
        (_format_money_cop(report.valor_total_glosado), 554, 108, "right", 17),
        ("100.0%" if report.total_glosas > 0 else "0.0%", 666, 80, "right", 10),
    ]
    y_cursor = draw_pdf_table(y_cursor, t1_title, " (Entidades)", t1_cols, t1_rows, total_row=t1_total)

    # TABLA 2: Top Motivos Generales
    t2_cols = [
        ("Codigo", 36, 64, "center"),
        ("Motivo General", 104, 290, "left"),
        ("Cantidad Glosas", 398, 92, "center"),
        ("Facturas", 494, 72, "center"),
        ("Valor Glosado", 570, 110, "right"),
        ("% Valor", 684, 62, "right"),
    ]
    t2_rows = [
        [
            (m.get("codigo_motivo", ""), 36, 64, "center", 8),
            (m.get("motivo_general", ""), 104, 290, "left", 42),
            (str(m.get("cantidad_glosas", 0)), 398, 92, "center", 10),
            (str(m.get("facturas_afectadas", 0)), 494, 72, "center", 10),
            (_format_money_cop(m.get("total_valor_glosado", 0.0)), 570, 110, "right", 17),
            (f"{float(m.get('participacion_pct') or 0.0):.1f}%", 684, 62, "right", 8),
        ]
        for m in report.resumen_top_motivos[:10]
    ]
    y_cursor = draw_pdf_table(y_cursor, "Tabla 2. Top Motivos Generales de Glosa", " (Motivos)", t2_cols, t2_rows)

    # TABLA 3: Por Centro de Costos
    t3_cols = [
        ("Codigo", 36, 70, "center"),
        ("Centro de Costos", 110, 284, "left"),
        ("Cantidad Glosas", 398, 92, "center"),
        ("Facturas", 494, 72, "center"),
        ("Valor Glosado", 570, 110, "right"),
        ("% Valor", 684, 62, "right"),
    ]
    t3_rows = [
        [
            (cc.get("codigo_centro_costo", "S/C"), 36, 70, "center", 10),
            (cc.get("nombre_centro_costo", ""), 110, 284, "left", 46),
            (str(cc.get("cantidad_glosas", 0)), 398, 92, "center", 10),
            (str(cc.get("facturas_afectadas", 0)), 494, 72, "center", 10),
            (_format_money_cop(cc.get("total_valor_glosado", 0.0)), 570, 110, "right", 17),
            (f"{float(cc.get('participacion_pct') or 0.0):.1f}%", 684, 62, "right", 8),
        ]
        for cc in report.resumen_por_centro_costo[:10]
    ]
    y_cursor = draw_pdf_table(y_cursor, "Tabla 3. Glosas por Centro de Costos (Top 10)", " (Centros Costo)", t3_cols, t3_rows)

    # TABLA 4: Top Conceptos de Objecion
    t4_cols = [
        ("Codigo", 36, 56, "center"),
        ("Concepto de Objecion", 96, 300, "left"),
        ("Clase", 400, 80, "center"),
        ("Glosas", 484, 58, "center"),
        ("Facturas", 546, 58, "center"),
        ("Valor Glosado", 608, 92, "right"),
        ("% Valor", 704, 52, "right"),
    ]
    t4_rows = [
        [
            (con.get("codigo_concepto", ""), 36, 56, "center", 10),
            (con.get("nombre_concepto", ""), 96, 300, "left", 58),
            (con.get("clase_objecion", ""), 400, 80, "center", 14),
            (str(con.get("cantidad_glosas", 0)), 484, 58, "center", 10),
            (str(con.get("facturas_afectadas", 0)), 546, 58, "center", 10),
            (_format_money_cop(con.get("total_valor_glosado", 0.0)), 608, 92, "right", 16),
            (f"{float(con.get('participacion_pct') or 0.0):.1f}%", 704, 52, "right", 8),
        ]
        for con in report.resumen_top_conceptos[:10]
    ]
    y_cursor = draw_pdf_table(y_cursor, "Tabla 4. Top Conceptos de Objecion (Top 10)", " (Conceptos)", t4_cols, t4_rows)

    # TABLA 5: Glosas por Facturador
    t5_cols = [
        ("Usuario", 36, 90, "left"),
        ("Nombre Facturador", 130, 250, "left"),
        ("Items Glosados", 384, 82, "center"),
        ("Facturas", 470, 72, "center"),
        ("Valor Glosado", 546, 120, "right"),
        ("% Valor", 670, 86, "right"),
    ]
    t5_rows = [
        [
            (fac.get("usuario_facturador", ""), 36, 90, "left", 14),
            (fac.get("nombre_facturador", ""), 130, 250, "left", 44),
            (str(fac.get("cantidad_items_glosados", 0)), 384, 82, "center", 10),
            (str(fac.get("facturas_glosadas", 0)), 470, 72, "center", 10),
            (_format_money_cop(fac.get("total_valor_glosado", 0.0)), 546, 120, "right", 18),
            (f"{float(fac.get('participacion_pct') or 0.0):.1f}%", 670, 86, "right", 8),
        ]
        for fac in report.resumen_por_facturador[:10]
    ]
    y_cursor = draw_pdf_table(y_cursor, "Tabla 5. Glosas por Facturador (Top 10)", " (Facturadores)", t5_cols, t5_rows)

    # Nota al pie indicando Excel completo
    if y_cursor < 44.0:
        pdf.new_page()
        draw_page_banner(" (Nota)")
        y_cursor = 510.0
    pdf.text(
        36,
        y_cursor - 4,
        "Resumen ejecutivo (Entidades, Top Motivos, Centros de Costo, Conceptos y Facturadores). Para ver Glosas por Servicio (codigos/CUM/IUM) y el detalle completo, abra el archivo Excel.",
        size=7.8,
        bold=True,
        rgb=slate_muted,
    )

    pdf_bytes = pdf.build_bytes()
    with open(target_path, "wb") as f:
        f.write(pdf_bytes)

    logger.info("Informe PDF exportado en: %s", target_path)
    return target_path
