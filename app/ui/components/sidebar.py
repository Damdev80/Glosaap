"""
Barra lateral de navegación persistente (Sidebar) de Glosaap.
Permanece visible en todo momento tras el inicio de sesión.
Diseño moderno tipo SaaS, cero emojis, soporte de temas claro/oscuro y Material 3.
"""
from __future__ import annotations

import threading
from collections.abc import Callable

import flet as ft

from app.config.settings import APP_VERSION
from app.ui.components.alert_dialog import AlertDialog
from app.ui.design import tokens as t

# Estilo de los ítems: activo = fondo tenue + texto azul + indicador lateral.
_ACTIVO_BG = ft.Colors.with_opacity(0.08, ft.Colors.PRIMARY)
_HOVER_BG = ft.Colors.with_opacity(0.05, ft.Colors.ON_SURFACE)


def _colores_item(activo: bool):
    """(texto/ícono, fondo, peso) de un ítem de navegación."""
    if activo:
        return ft.Colors.PRIMARY, _ACTIVO_BG, ft.FontWeight.W_600
    return ft.Colors.ON_SURFACE_VARIANT, None, ft.FontWeight.W_500


class AppSidebar:
    """Sidebar de navegación persistente en toda la aplicación."""

    def __init__(
        self,
        page: ft.Page,
        on_dashboard_click: Callable | None = None,
        on_telemetria_click: Callable | None = None,
        on_informe_glosas_click: Callable | None = None,
        on_portal_web_click: Callable | None = None,
        on_glosas_click: Callable | None = None,
        on_web_download_click: Callable | None = None,
        on_homologacion_click: Callable | None = None,
        on_mix_excel_click: Callable | None = None,
        on_homologador_manual_click: Callable | None = None,
        on_tools_click: Callable | None = None,
        on_settings_click: Callable | None = None,
        on_guide_click: Callable | None = None,
        on_logout_click: Callable | None = None,
        on_check_updates_click: Callable | None = None,
    ):
        self.page = page
        self.on_dashboard_click = on_dashboard_click
        self.on_telemetria_click = on_telemetria_click
        self.on_informe_glosas_click = on_informe_glosas_click
        self.on_portal_web_click = on_portal_web_click
        self.on_glosas_click = on_glosas_click
        self.on_web_download_click = on_web_download_click
        self.on_homologacion_click = on_homologacion_click
        self.on_mix_excel_click = on_mix_excel_click
        self.on_homologador_manual_click = on_homologador_manual_click
        self.on_tools_click = on_tools_click
        self.on_settings_click = on_settings_click
        self.on_guide_click = on_guide_click
        self.on_logout_click = on_logout_click
        self.on_check_updates_click = on_check_updates_click

        self.current_active_key = "dashboard"

        # Referencias de controles para actualización de estado activo
        self._nav_items: dict[str, ft.Container] = {}
        self._nav_icons: dict[str, ft.Icon] = {}
        self._nav_texts: dict[str, ft.Text] = {}
        self._nav_indicators: dict[str, ft.Container] = {}

        # Botón / Card de Glosas (para flash de guía)
        self._glosas_card: ft.Card | None = None
        self._glosas_btn: ft.Container | None = None

        self.container = self._build()

    def _create_nav_item(
        self,
        key: str,
        label: str,
        icon,
        on_click: Callable | None,
        is_active: bool = False,
    ) -> ft.Container:
        """Crea un elemento interactivo de navegación para el sidebar."""
        fg, bg, weight = _colores_item(is_active)

        icon_ctrl = ft.Icon(icon, size=18, color=fg)
        text_ctrl = ft.Text(label, size=t.TEXT_MD, weight=weight, color=fg, no_wrap=True)
        indicador = ft.Container(
            width=3, height=16, border_radius=2,
            bgcolor=ft.Colors.PRIMARY if is_active else None,
        )

        self._nav_icons[key] = icon_ctrl
        self._nav_texts[key] = text_ctrl
        self._nav_indicators[key] = indicador

        def _handle_click(e):
            if on_click:
                on_click()

        def _handle_hover(e):
            if self.current_active_key == key:
                return
            item.bgcolor = _HOVER_BG if e.data == "true" else None
            try:
                item.update()
            except Exception:
                pass

        item = ft.Container(
            content=ft.Row([
                indicador,
                icon_ctrl,
                text_ctrl,
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.only(left=0, right=10, top=7, bottom=7),
            border_radius=t.RADIUS_MD,
            bgcolor=bg,
            on_click=_handle_click,
            on_hover=_handle_hover,
        )

        self._nav_items[key] = item
        return item

    def _create_section_header(self, title: str) -> ft.Container:
        """Crea un encabezado sutil de categoria en el sidebar."""
        return ft.Container(
            content=ft.Text(
                title.capitalize(),
                size=t.TEXT_XS,
                weight=ft.FontWeight.W_600,
                color=ft.Colors.OUTLINE,
            ),
            padding=ft.padding.only(left=13, top=14, bottom=4),
        )

    def _build(self) -> ft.Container:
        """Construye la estructura completa del sidebar."""
        # 1. Cabecera institucional
        sidebar_brand = ft.Container(
            content=ft.Row([
                ft.Container(
                    ft.Icon(ft.Icons.LOCAL_HOSPITAL, size=18, color=ft.Colors.ON_PRIMARY),
                    bgcolor=ft.Colors.PRIMARY, border_radius=t.RADIUS_MD, width=30, height=30,
                    alignment=ft.alignment.center,
                ),
                ft.Column([
                    ft.Text("Glosaap", size=t.TEXT_BASE, weight=ft.FontWeight.W_700),
                    ft.Text("Clinica La Concepcion", size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                ], spacing=1),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.only(left=12, right=12, top=14, bottom=12),
        )

        # 2. Analitica
        btn_dashboard = self._create_nav_item(
            key="dashboard",
            label="Trazabilidad",
            icon=ft.Icons.DASHBOARD_ROUNDED,
            on_click=self.on_dashboard_click,
            is_active=True,
        )
        btn_telemetria = self._create_nav_item(
            key="telemetria",
            label="Telemetria",
            icon=ft.Icons.ANALYTICS_OUTLINED,
            on_click=self.on_telemetria_click,
        )
        btn_informe_glosas = self._create_nav_item(
            key="informe_glosas",
            label="Informe de Glosas",
            icon=ft.Icons.ASSESSMENT_OUTLINED,
            on_click=self.on_informe_glosas_click,
        )
        btn_portal_web = self._create_nav_item(
            key="portal_web",
            label="Portal Web",
            icon=ft.Icons.OPEN_IN_BROWSER,
            on_click=self.on_portal_web_click,
        )

        # 3. Operacion
        btn_glosas = self._create_nav_item(
            key="glosas",
            label="Gestion de Glosas",
            icon=ft.Icons.DESCRIPTION_OUTLINED,
            on_click=self.on_glosas_click,
        )
        self._glosas_btn = btn_glosas
        self._glosas_card = ft.Card(
            content=btn_glosas, elevation=0, color=ft.Colors.TRANSPARENT,
            shadow_color=ft.Colors.TRANSPARENT, surface_tint_color=ft.Colors.TRANSPARENT, margin=0,
        )

        btn_web = self._create_nav_item(
            key="web",
            label="Descarga Web",
            icon=ft.Icons.CLOUD_DOWNLOAD_OUTLINED,
            on_click=self.on_web_download_click,
        )

        # 4. Herramientas
        btn_homologacion = self._create_nav_item(
            key="homologacion",
            label="Homologacion",
            icon=ft.Icons.COMPARE_ARROWS,
            on_click=self.on_homologacion_click,
        )
        btn_mix_excel = self._create_nav_item(
            key="mix_excel",
            label="Mix Excel",
            icon=ft.Icons.TABLE_CHART_OUTLINED,
            on_click=self.on_mix_excel_click,
        )
        btn_homologador_manual = self._create_nav_item(
            key="homologador_manual",
            label="Homologador Manual",
            icon=ft.Icons.EDIT_NOTE_OUTLINED,
            on_click=self.on_homologador_manual_click,
        )
        btn_tools = self._create_nav_item(
            key="tools",
            label="Centro Herramientas",
            icon=ft.Icons.BUILD_OUTLINED,
            on_click=self.on_tools_click,
        )

        # 5. Acciones inferiores
        btn_settings = self._create_nav_item(
            key="settings",
            label="Configuracion",
            icon=ft.Icons.SETTINGS_OUTLINED,
            on_click=self.on_settings_click,
        )

        btn_guide = self._create_nav_item(
            key="guide",
            label="Guia de uso",
            icon=ft.Icons.HELP_OUTLINE,
            on_click=self.on_guide_click,
        )

        btn_logout = self._create_nav_item(
            key="logout",
            label="Cerrar sesion",
            icon=ft.Icons.LOGOUT_ROUNDED,
            on_click=lambda: self._confirm_logout(),
        )

        version_label = ft.Container(
            content=ft.TextButton(
                content=ft.Row([
                    ft.Icon(ft.Icons.INFO_OUTLINE, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Text(f"v{APP_VERSION}", size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                ], spacing=4),
                on_click=lambda e: self._check_updates(),
                tooltip="Buscar actualizaciones",
            ),
            padding=ft.padding.only(left=8, bottom=4),
        )

        nav_scroll_area = ft.Column([
            self._create_section_header("ANALITICA"),
            btn_dashboard,
            btn_telemetria,
            btn_informe_glosas,
            btn_portal_web,
            self._create_section_header("OPERACION"),
            self._glosas_card,
            btn_web,
            self._create_section_header("HERRAMIENTAS"),
            btn_homologacion,
            btn_mix_excel,
            btn_homologador_manual,
            btn_tools,
        ], spacing=2, scroll=ft.ScrollMode.AUTO, expand=True)

        sidebar_content = ft.Column([
            sidebar_brand,
            nav_scroll_area,
            ft.Divider(height=1, thickness=1, color=t.BORDER),
            self._create_section_header("SISTEMA"),
            btn_settings,
            btn_guide,
            btn_logout,
            version_label,
        ], spacing=3, expand=True)

        return ft.Container(
            content=sidebar_content,
            width=240,
            bgcolor=ft.Colors.SURFACE,
            border=ft.border.only(right=ft.BorderSide(t.BORDER_WIDTH, t.BORDER)),
            padding=ft.padding.symmetric(horizontal=8, vertical=6),
        )

    def set_active(self, view_name: str) -> None:
        """Actualiza visualmente el boton activo del sidebar."""
        mapping = {
            "dashboard": "dashboard",
            "analytics": "dashboard",
            "trazabilidad": "dashboard",
            "telemetria": "telemetria",
            "informe_glosas": "informe_glosas",
            "portal_web": "portal_web",
            "eps": "glosas",
            "messages": "glosas",
            "web_download": "web",
            "homologacion": "homologacion",
            "mix_excel": "mix_excel",
            "homologador_manual": "homologador_manual",
            "tools": "tools",
        }
        target_key = mapping.get(view_name, "dashboard")
        self.current_active_key = target_key

        for key, item in self._nav_items.items():
            is_active = (key == target_key)
            fg, bg, weight = _colores_item(is_active)

            item.bgcolor = bg
            if key in self._nav_indicators:
                self._nav_indicators[key].bgcolor = ft.Colors.PRIMARY if is_active else None
            if key in self._nav_icons:
                self._nav_icons[key].color = fg
            if key in self._nav_texts:
                self._nav_texts[key].color = fg
                self._nav_texts[key].weight = weight

        try:
            self.page.update()
        except Exception:
            pass

    def flash_glosas(self, duration: float = 1.4) -> None:
        """Efecto flash en 'Gestion de Glosas' para el tour interactivo."""
        card = self._glosas_card
        btn = self._glosas_btn
        prev_color = getattr(card, "color", None) if card else None  # TRANSPARENT
        prev_bg = getattr(btn, "bgcolor", None) if btn else None

        def apply():
            if card:
                card.color = ft.Colors.PRIMARY_CONTAINER
            if btn:
                btn.bgcolor = ft.Colors.PRIMARY_CONTAINER

        def revert():
            if card:
                card.color = prev_color
            if btn:
                btn.bgcolor = prev_bg

        try:
            apply()
            self.page.update()
        except Exception:
            return

        timer = threading.Timer(duration, self._end_flash, args=(revert,))
        timer.daemon = True
        timer.start()

    def _end_flash(self, revert) -> None:
        try:
            revert()
            self.page.update()
        except Exception:
            pass

    def _confirm_logout(self) -> None:
        """Confirmación de diálogo antes de cerrar sesión."""
        def do_logout(ev):
            if self.on_logout_click:
                self.on_logout_click()

        AlertDialog.show_confirm(
            self.page,
            title="Cerrar sesion",
            message="¿Deseas cerrar la sesion actual?",
            confirm_text="Cerrar sesion",
            cancel_text="Cancelar",
            on_confirm=do_logout,
        )

    def _check_updates(self) -> None:
        """Lanza la verificación de actualizaciones."""
        if self.on_check_updates_click:
            self.on_check_updates_click()
