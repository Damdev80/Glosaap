"""Rutas y nombres de archivo compartidos por ambos formatos de exportación."""
from __future__ import annotations

import os
from datetime import datetime

from app.config.settings import TEMP_DIR, ensure_dir, get_output_dir

from . import excel, pdf
from .model import ExternalGlosasReportData


class GlosasReportExporter:
    """Exporta ExternalGlosasReportData hacia archivos Excel (.xlsx) y PDF (.pdf)."""

    def __init__(self, output_dir: str | None = None):
        if output_dir:
            self.output_dir = str(output_dir)
        else:
            default_dir = get_output_dir("reportes_glosas")
            if not ensure_dir(default_dir):
                default_dir = str(TEMP_DIR / "reportes_glosas")
                ensure_dir(default_dir)
            self.output_dir = default_dir
        ensure_dir(self.output_dir)

    def _build_default_filename(self, report: ExternalGlosasReportData, ext: str) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        period = str(report.periodicity or "INFORME").upper()
        name = f"Informe_Glosas_{period}_{report.fecha_desde}_a_{report.fecha_hasta}_{ts}.{ext}"
        return os.path.join(self.output_dir, name)

    # -------------------- EXPORTACIÓN EXCEL --------------------

    def export_to_excel(
        self,
        report: ExternalGlosasReportData,
        output_path: str | None = None,
    ) -> str:
        """Genera libro Excel con hojas 'Resumen del Informe' y 'Detalle de Glosas'."""
        target_path = output_path or self._build_default_filename(report, "xlsx")
        return excel.export_to_excel(report, target_path)

    # -------------------- EXPORTACIÓN PDF --------------------

    def export_to_pdf(
        self,
        report: ExternalGlosasReportData,
        output_path: str | None = None,
    ) -> str:
        """Genera resumen ejecutivo PDF con KPIs y 5 tablas ejecutivas."""
        target_path = output_path or self._build_default_filename(report, "pdf")
        return pdf.export_to_pdf(report, target_path)


default_report_exporter = GlosasReportExporter()
