"""Vista previa de pantallas de Glosaap con datos de ejemplo (para revisión visual).

Uso:
    python scripts/preview_ui.py <pantalla> [light|dark]

Pantallas: componentes, web_seleccion, web_nueva_eps, web_nueva_eps_pausa,
web_fomag, update_banner, update_dialog, update_descargando.
No descarga nada ni se conecta a portales: solo arma la UI.
"""
from __future__ import annotations

import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import flet as ft  # noqa: E402

from app.ui.design import components as c  # noqa: E402

PANTALLA = sys.argv[1] if len(sys.argv) > 1 else "componentes"
TEMA = sys.argv[2] if len(sys.argv) > 2 else "light"


def _tema(page: ft.Page) -> None:
    from app.ui.styles import ThemeManager

    ThemeManager._page = page
    ThemeManager._is_dark = TEMA == "dark"
    ThemeManager._apply_flet_theme()


def _componentes(page: ft.Page) -> ft.Control:
    panel = c.ProgressPanel(
        [("login", "Iniciar sesión"), ("descarga", "Descargar reportes"), ("fin", "Objeciones")],
        on_open=print,
        on_open_folder=print,
    )
    panel.start()
    panel.stepper.set("descarga", c.STEP_ACTIVE, "Tramo 2 de 3")
    panel.log("Sesión iniciada")
    panel.log("Descargando enero 2026", "info")
    panel.log("Archivo bloqueado, se guardó con otro nombre", "warning")
    panel.add_result(r"C:\tmp\Objeciones_NUEVA_EPS_20261223.xlsx", "15 columnas")
    form = c.card(
        ft.Column(
            [
                c.section(
                    "Credenciales",
                    [c.text_input("Usuario", "usuario"), c.text_input("Contraseña", password=True)],
                    icon=ft.Icons.LOCK_OUTLINE,
                ),
                c.divider(),
                ft.Row([c.primary_button("Iniciar descarga", icon=ft.Icons.DOWNLOAD),
                        c.secondary_button("Continuar"), c.ghost_button("Olvidar")]),
                ft.Row([c.badge("Listo", "success"), c.badge("Pendiente", "warning"),
                        c.badge("Error", "error"), c.badge("Info", "info")]),
            ],
            spacing=16,
        ),
        width=460,
    )
    return ft.Column(
        [
            c.page_header("Componentes", "Galería del sistema de diseño", on_back=lambda: None),
            ft.Container(c.banner("Nueva versión 0.19.0 disponible", "Trae mejoras de interfaz.",
                                  "info", [c.secondary_button("Ver novedades")], on_close=lambda: None),
                         padding=16),
            ft.Container(ft.Row([form, ft.Container(panel.control, expand=True, height=560)],
                                vertical_alignment=ft.CrossAxisAlignment.START, spacing=24),
                         padding=16, expand=True),
        ],
        expand=True,
        spacing=0,
    )


def _web(page: ft.Page, modo: str) -> ft.Control:
    from app.ui.views.web_download_view import WebDownloadView

    view = WebDownloadView(page, assets_dir="assets", on_back=lambda: None)
    view.container.visible = True
    if modo == "seleccion":
        return view.container
    eps = {"nueva_eps": "Nueva EPS (SABI)", "nueva_eps_pausa": "Nueva EPS (SABI)",
           "fomag": "Fomag (Horus)"}[modo]
    view.credential_manager.load_credentials = lambda *_a, **_k: None  # sin credenciales reales
    view.selection_view.visible = False
    view.form_view.visible = True
    view.show_eps_form(eps)
    if modo == "nueva_eps_pausa":
        view._demo_nueva_eps_pausa()
    elif modo == "fomag":
        view._demo_progreso("fomag")
    return view.container


def _update(page: ft.Page, modo: str) -> ft.Control:
    from app.service.update_service import ReleaseInfo
    from app.ui.components.update_dialog import UpdateDialog

    rel = ReleaseInfo(
        version="0.19.0", tag_name="v0.19.0", name="v0.19.0",
        body=("## [0.19.0]\n\n### ✨ Nuevas Características\n- **Nueva interfaz** en Descarga Web.\n"
              "- Actualizaciones con aviso discreto.\n\n### 🐛 Correcciones\n- Varios ajustes."),
        published_at="2026-12-23T10:00:00Z", download_url="", asset_name="Glosaap.zip",
        asset_size=88 * 1024 * 1024,
    )
    host = ft.Container()
    dlg = UpdateDialog(page, current_version="0.18.1", auto_check=False)
    dlg.banner_host = host

    def _mostrar():
        time.sleep(0.6)
        if modo == "banner":
            dlg._show_banner(rel)
        else:
            dlg._show_update_available(rel)
            if modo == "descargando":
                dlg._demo_progreso(31 * 1024 * 1024, rel.asset_size, 2.4 * 1024 * 1024)
        page.update()

    threading.Thread(target=_mostrar, daemon=True).start()
    return ft.Column([host, ft.Container(c.muted("Contenido de la app"), padding=24, expand=True)],
                     expand=True, spacing=0)


def main(page: ft.Page) -> None:
    page.title = "GlosaapPreview"
    page.window.width = 1280
    page.window.height = 820
    page.padding = 0
    _tema(page)
    if PANTALLA == "componentes":
        root = _componentes(page)
    elif PANTALLA.startswith("web_"):
        # Simula el sidebar real (240 px) para ver el ancho que queda.
        sidebar = ft.Container(width=240, bgcolor=ft.Colors.SURFACE,
                               border=ft.border.only(right=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)))
        root = ft.Row([sidebar, _web(page, PANTALLA[4:])], expand=True, spacing=0,
                      vertical_alignment=ft.CrossAxisAlignment.STRETCH)
        page.bgcolor = ft.Colors.SURFACE
    elif PANTALLA.startswith("update_"):
        root = _update(page, PANTALLA[7:])
    else:
        raise SystemExit(f"Pantalla desconocida: {PANTALLA}")
    page.add(root)


if __name__ == "__main__":
    ft.app(target=main)
