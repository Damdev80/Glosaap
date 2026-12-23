"""Sistema de diseño, Descarga Web y avisos de actualización (sin abrir ventanas)."""
from __future__ import annotations

from unittest.mock import MagicMock

import flet as ft
import pytest

from app.service.update_service import ReleaseInfo
from app.ui.components import update_dialog as ud
from app.ui.design import components as c
from app.ui.views.web_download_view import EPS_NUEVA, WebDownloadView, clasificar_mensaje


@pytest.mark.parametrize(
    ("mensaje", "texto", "nivel", "paso"),
    [
        ("[OK] Sesion iniciada", "Sesion iniciada", "success", "login"),
        ("[TRAMO 2/3] Descargando 15/12-23/12...", "Descargando 15/12-23/12...", "info", "descarga"),
        ("[ADVERTENCIA] TRAMO 1/2 sin descarga", "TRAMO 1/2 sin descarga", "warning", "descarga"),
        ("Error en Nueva EPS (SABI): timeout", "Error en Nueva EPS (SABI): timeout", "error", None),
        ("Aviso: navegador del sistema no inicio", "Aviso: navegador del sistema no inicio", "warning", "login"),
        ("Descargado (GS): glosas.csv", "Descargado (GS): glosas.csv", "success", "descarga"),
        ("Procesando...", "Procesando...", "info", None),
    ],
)
def test_clasificar_mensaje(mensaje, texto, nivel, paso):
    assert clasificar_mensaje(mensaje) == (texto, nivel, paso)


def test_stepper_marca_anteriores_y_estado_actual():
    s = c.Stepper([("a", "A"), ("b", "B"), ("c", "C")])
    assert s.current() is None
    s.set("b", c.STEP_ACTIVE, "en curso")
    assert s.states == {"a": c.STEP_DONE, "b": c.STEP_ACTIVE, "c": c.STEP_PENDING}
    assert s.current() == "b"
    s.set("c", c.STEP_WAITING)
    assert s.states["b"] == c.STEP_DONE and s.current() == "c"
    s.set("c", c.STEP_ERROR)
    assert s.current() == "c"
    s.set("zzz", c.STEP_DONE)  # clave desconocida: no rompe
    assert len(s.control.controls) == 6  # 3 filas + 3 separadores


def test_panel_log_resultados_y_limite():
    panel = c.ProgressPanel([("a", "A")], on_open=print, on_open_folder=print)
    panel.start()
    for i in range(c.ProgressPanel.MAX_LOG + 20):
        panel.log(f"m{i}")
    assert len(panel.log_view.controls) == c.ProgressPanel.MAX_LOG
    assert not panel.results_section.visible
    panel.add_result(r"C:\x\Objeciones.xlsx", "nota")
    panel.add_result("")  # se ignora
    assert panel.results_section.visible and len(panel.results.controls) == 1


@pytest.fixture
def vista(monkeypatch):
    page = MagicMock()
    vista = WebDownloadView(page, assets_dir="assets")
    monkeypatch.setattr(vista.credential_manager, "load_credentials", lambda *_a, **_k: None)
    return vista


def test_vista_log_avanza_pasos_y_tramo(vista):
    vista._iniciar(EPS_NUEVA, "Iniciando")
    vista.update_nueva_eps_status("[TRAMO 2/5] Descargando enero")
    panel = vista.paneles[EPS_NUEVA]
    assert panel.stepper.states["login"] == c.STEP_DONE
    assert panel.stepper.states["descarga"] == c.STEP_ACTIVE
    assert panel.stepper.details["descarga"] == "Tramo 2 de 5"
    # Un mensaje de login despues no hace retroceder el paso.
    vista.update_nueva_eps_status("Sesion renovada")
    assert panel.stepper.current() == "descarga"


def test_vista_pausa_y_objeciones(vista, monkeypatch):
    abiertos = []
    monkeypatch.setattr(WebDownloadView, "_mostrar_nueva_eps", staticmethod(lambda p, es_carpeta=False: abiertos.append(p)))
    vista._iniciar(EPS_NUEVA, "Iniciando")
    vista._mostrar_pausa({"intermedio_path": r"C:\o\Intermedio_NUEVA_EPS_1.xlsx", "facturas_revisar": 2,
                          "filas_revisar": 5, "facturas_conciliadas": 9})
    panel = vista.paneles[EPS_NUEVA]
    assert panel.stepper.states["intermedio"] == c.STEP_WAITING
    assert panel.stepper.states["validar"] == c.STEP_DONE
    assert len(panel.results.controls) == 1 and len(panel.notice_holder.controls) == 1

    proc = MagicMock()
    proc.resumen_pendientes.return_value = {"sin_homologar": 1, "codigos_servicio_sin_homologar": 1,
                                            "sin_codigo_dgh": 0, "revisar": 2}
    saved = [r"C:\o\NUEVA_EPS_consolidado_1.xlsx", r"C:\o\OBJECIONES\Objeciones_NUEVA_EPS_1.xlsx",
             r"C:\o\OBJECIONES\Pendientes_NUEVA_EPS_1.xlsx"]
    panel.clear_notices()
    vista._mostrar_objeciones(proc, saved)
    assert panel.stepper.states["objeciones"] == c.STEP_DONE
    assert len(panel.results.controls) == 4  # intermedio + 3 generados
    assert len(panel.notice_holder.controls) == 1  # aviso de pendientes
    assert abiertos == [r"C:\o\OBJECIONES"]


def _release(version="9.9.9"):
    return ReleaseInfo(version=version, tag_name=f"v{version}", name=version,
                       body="## [9.9.9]\n\n- Cambio", published_at="2026-12-23T10:00:00Z",
                       download_url="", asset_name="g.zip", asset_size=10 * 1024 * 1024)


def test_present_release_usa_banner_si_hay_host():
    page = MagicMock()
    page.overlay = []
    host = ft.Container(visible=False)
    dlg = ud.UpdateDialog(page, "0.1.0", auto_check=False, banner_host=host)
    dlg.present_release(_release())
    assert host.visible and host.content is not None and dlg._dialog is None

    sin_host = ud.UpdateDialog(page, "0.1.0", auto_check=False)
    sin_host.present_release(_release())
    assert sin_host._dialog is not None and sin_host._dialog in page.overlay


def test_texto_progreso_y_changelog():
    mb = 1024 * 1024
    assert ud.UpdateDialog._texto_progreso(31 * mb, 88 * mb, 31 / 2.0) == (
        "31.0 de 88.0 MB · 35% · 2.0 MB/s · faltan 0:28"
    )
    assert ud.UpdateDialog._texto_progreso(0, 0, 0) == "0.0 MB"
    assert ud.UpdateDialog._limpiar_changelog("## [1.0]\n\n- a") == "- a"
    assert ud.UpdateDialog._limpiar_changelog("") == "Sin descripción disponible."
    assert ud.UpdateDialog._limpiar_changelog("x" * 50, limite=10).endswith("…")


def test_omitir_version_cierra_banner(monkeypatch, tmp_path):
    monkeypatch.setattr(ud, "get_update_state_path", lambda: tmp_path / "update_state.json")
    page = MagicMock()
    page.overlay = []
    host = ft.Container(visible=False)
    dlg = ud.UpdateDialog(page, "0.1.0", auto_check=False, banner_host=host)
    rel = _release("2.0.0")
    dlg._show_banner(rel)
    dlg._show_update_available(rel)
    dlg._on_skip_version(None, rel)
    assert ud.is_version_skipped("2.0.0")
    assert not host.visible and dlg._dialog is None
