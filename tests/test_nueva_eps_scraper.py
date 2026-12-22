"""Pruebas unitarias para NuevaEpsScraper y unificacion de descargas SABI en .xlsx."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import openpyxl
import pytest

from app.service.web_scraper.nueva_eps_scraper import (
    NuevaEpsScraper,
    dividir_rango_por_mes,
    unificar_archivos_descargados,
)


def test_dividir_rango_por_mes_unico_y_multimes():
    assert dividir_rango_por_mes(date(2026, 11, 5), date(2026, 11, 20)) == [
        (date(2026, 11, 5), date(2026, 11, 20))
    ]
    assert dividir_rango_por_mes(date(2026, 9, 15), date(2026, 11, 10)) == [
        (date(2026, 9, 15), date(2026, 9, 30)),
        (date(2026, 10, 1), date(2026, 10, 31)),
        (date(2026, 11, 1), date(2026, 11, 10)),
    ]


def test_dividir_rango_por_mes_invalido():
    with pytest.raises(ValueError):
        dividir_rango_por_mes(date(2026, 11, 10), date(2026, 11, 1))


def test_unificar_archivos_descargados_en_un_solo_xlsx(tmp_path: Path):
    csv1 = tmp_path / "mes1.csv"
    csv1.write_text(
        '"numero_factura","codigo_servicio","valor_glosado"\n'
        '"FC0001","008902","150000"\n',
        encoding="utf-8",
    )
    csv2 = tmp_path / "mes2.csv"
    csv2.write_text(
        '"numero_factura","codigo_servicio","valor_glosado"\n'
        '"FC0002","009100","250000"\n'
        '"FC0003","009200","95000"\n',
        encoding="latin-1",
    )

    out_xlsx = tmp_path / "unificado.xlsx"
    result_path, total_rows = unificar_archivos_descargados([csv1, csv2], out_xlsx)

    assert Path(result_path).is_file()
    assert total_rows == 3

    wb = openpyxl.load_workbook(result_path)
    ws = wb["Consolidado"]
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:C4"
    assert [ws.cell(1, c).value for c in range(1, 4)] == [
        "numero_factura",
        "codigo_servicio",
        "valor_glosado",
    ]
    assert ws.cell(2, 2).value == "008902"
    assert ws.cell(4, 1).value == "FC0003"


def test_nueva_eps_scraper_flujo_completo_mockeado(tmp_path: Path):
    scraper = NuevaEpsScraper(download_dir=str(tmp_path), progress_callback=lambda _m: None)

    mock_page = MagicMock()
    mock_page.url = "https://neps.auditoriavco.com/cuentas/Home/Index"
    mock_page.content.return_value = "<html>Dashboard</html>"

    # Checkbox lectura + Aceptar + SABI
    mock_cb = MagicMock()
    mock_cb.count.return_value = 1
    mock_cb.is_visible.return_value = True

    mock_btn = MagicMock()
    mock_btn.count.return_value = 1
    mock_btn.is_visible.return_value = True

    mock_descargar = MagicMock()
    mock_descargar.is_disabled.return_value = False

    def locator_router(selector: str):
        if selector == "#confirmLectura_0":
            return mock_cb
        if selector == "#r-descargar":
            return mock_descargar
        loc = MagicMock()
        loc.first = mock_btn
        loc.count.return_value = 1
        return loc

    mock_page.locator.side_effect = locator_router

    # Simular 2 descargas (octubre y noviembre)
    dl_counter = {"n": 0}

    def fake_save_as(dest: str):
        dl_counter["n"] += 1
        Path(dest).write_text(
            f'"numero_factura","item_id"\n"FC00{dl_counter["n"]}","{dl_counter["n"]}"\n',
            encoding="utf-8",
        )

    dl_obj = MagicMock()
    dl_obj.suggested_filename = "sabi_chunk.csv"
    dl_obj.save_as.side_effect = fake_save_as

    dl_ctx = MagicMock()
    dl_ctx.__enter__.return_value.value = dl_obj
    mock_page.expect_download.return_value = dl_ctx

    mock_context = MagicMock()
    mock_context.new_page.return_value = mock_page
    popup_ctx = MagicMock()
    popup_ctx.__enter__.return_value.value = mock_page
    mock_context.expect_page.return_value = popup_ctx

    mock_browser = MagicMock()
    mock_browser.new_context.return_value = mock_context

    mock_pw = MagicMock()
    mock_pw.__enter__.return_value.chromium.launch.return_value = mock_browser

    with patch(
        "app.service.web_scraper.nueva_eps_scraper.sync_playwright",
        return_value=mock_pw,
    ):
        res = scraper.login_and_download(
            usuario="laconcepcion2",
            contraseña="secret",
            fecha_desde="2026-10-15",
            fecha_hasta="2026-11-10",
            report_type="glosas_servicio",
            unificar_excel=True,
        )

    assert res["success"] is True
    assert res["files"] == 2
    assert res["total_rows"] == 2
    assert res["unified_xlsx"] is not None
    assert Path(res["unified_xlsx"]).is_file()
    mock_page.select_option.assert_called_with("#r-reporte", "glosas_servicio")


class _DescargaFalsa:
    """Simula playwright Download: falla con EBUSY en las rutas bloqueadas."""

    def __init__(self, bloqueadas: set[str], error: str = "EBUSY: resource busy or locked, copyfile"):
        self.bloqueadas = bloqueadas
        self.error = error
        self.guardados: list[str] = []

    def save_as(self, path: str) -> None:
        if any(path.startswith(b) for b in self.bloqueadas):
            raise RuntimeError(self.error)
        Path(path).write_text("a,b\n1,2\n", encoding="utf-8")
        self.guardados.append(path)


def _scraper(tmp_path: Path):
    from app.service.web_scraper.nueva_eps_scraper import NuevaEpsScraper

    logs: list[str] = []
    s = NuevaEpsScraper(download_dir=str(tmp_path), progress_callback=logs.append)
    return s, logs


def test_guardar_descarga_normal(tmp_path: Path):
    s, _ = _scraper(tmp_path)
    dest = str(tmp_path / "reporte_radicacion.csv")
    assert s._guardar_descarga(_DescargaFalsa(set()), dest) == dest
    assert Path(dest).exists()


def test_guardar_descarga_destino_bloqueado_usa_nombre_con_hora(tmp_path: Path):
    s, logs = _scraper(tmp_path)
    dest = str(tmp_path / "reporte_radicacion.csv")
    Path(dest).write_text("abierto en excel", encoding="utf-8")
    final = s._guardar_descarga(_DescargaFalsa({dest}), dest)
    assert final != dest and final.startswith(str(tmp_path / "reporte_radicacion_"))
    assert final.endswith(".csv") and Path(final).exists()
    assert Path(dest).read_text(encoding="utf-8") == "abierto en excel"
    assert any("bloqueado" in m for m in logs)


def test_guardar_descarga_carpeta_inaccesible_usa_temporal_local(tmp_path: Path):
    s, logs = _scraper(tmp_path)
    dest = str(tmp_path / "reporte_radicacion.csv")
    final = s._guardar_descarga(_DescargaFalsa({str(tmp_path)}), dest)
    assert "glosaap_sabi" in final and Path(final).exists()
    assert any("carpeta local" in m for m in logs)
    Path(final).unlink()


def test_guardar_descarga_otro_error_se_propaga(tmp_path: Path):
    s, _ = _scraper(tmp_path)
    dest = str(tmp_path / "r.csv")
    with pytest.raises(RuntimeError, match="Download canceled"):
        s._guardar_descarga(_DescargaFalsa({dest}, error="Download canceled"), dest)
