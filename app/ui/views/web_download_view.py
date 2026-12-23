"""
Vista para descarga automatizada de portales web
Con soporte de temas claro/oscuro
"""
import os
import threading
from datetime import UTC, datetime

import flet as ft

from app.service.credential_manager import CredentialManager
from app.ui.components.alert_dialog import AlertDialog

# Carpeta de Nueva EPS en la red y respaldo local si no hay acceso a MINERVA.
NUEVA_EPS_DIR_RED = r"\\MINERVA\Cartera\GLOSAAP\RESULTADO DE GLOSA WEB\NUEVA_EPS"
NUEVA_EPS_DIR_LOCAL = os.path.join(os.path.expanduser("~"), "Desktop", "descargas_nueva_eps")


class WebDownloadView:
    """Vista de descarga automática desde portales EPS"""

    def __init__(self, page, assets_dir, on_back=None, on_guide=None):
        self.page = page
        self.assets_dir = assets_dir
        self.on_back = on_back  # Callback para volver al dashboard
        self.on_guide = on_guide
        self.familiar_scraper = None
        self.fomag_scraper = None
        self.selected_eps = None  # Para saber cuál EPS está activa
        self.credential_manager = CredentialManager()
        self.container = self.build()

    def _create_eps_selection_card(self, eps_name, color, description):
        """Crea una card de selección de EPS"""

        def on_hover(e):
            card_container.scale = 1.02 if e.data == "true" else 1.0
            card_container.shadow = ft.BoxShadow(
                spread_radius=0,
                blur_radius=25 if e.data == "true" else 15,
                color=ft.Colors.with_opacity(0.10 if e.data == "true" else 0.06, ft.Colors.ON_SURFACE),
                offset=ft.Offset(0, 6 if e.data == "true" else 2)
            )
            self.page.update()

        def on_click(e):
            self.show_eps_form(eps_name)

        card_content = ft.Column([
            ft.Text(
                eps_name,
                size=22,
                weight=ft.FontWeight.BOLD,
                color=ft.Colors.ON_SURFACE,
                text_align=ft.TextAlign.CENTER
            ),
            ft.Container(
                width=50,
                height=3,
                bgcolor=color,
                border_radius=2
            ),
            ft.Container(height=10),
            ft.Text(
                description,
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
                text_align=ft.TextAlign.CENTER,
                weight=ft.FontWeight.W_400
            ),
            ft.Container(height=20),
            ft.Text(
                "Seleccionar →",
                size=12,
                weight=ft.FontWeight.W_500,
                color=color
            )
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0)

        card_container = ft.Container(
            content=card_content,
            width=320,
            height=200,
            bgcolor=ft.Colors.SURFACE,
            border_radius=12,
            padding=30,
            shadow=ft.BoxShadow(
                spread_radius=0,
                blur_radius=15,
                color=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
                offset=ft.Offset(0, 2)
            ),
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            animate=ft.Animation(250, ft.AnimationCurve.EASE_OUT),
            animate_scale=ft.Animation(250, ft.AnimationCurve.EASE_OUT),
            scale=1.0,
            on_hover=on_hover,
            on_click=on_click,
            ink=True
        )

        return card_container

    def build(self):
        """Construye la vista"""

        # Header con botón de volver
        back_header = ft.Container(
            content=ft.Row([
                ft.IconButton(
                    icon=ft.Icons.ARROW_BACK,
                    icon_color=ft.Colors.PRIMARY,
                    icon_size=24,
                    tooltip="Volver al Dashboard",
                    on_click=lambda e: self.on_back() if self.on_back else None
                ),
                ft.Text(
                    "Descarga Web",
                    size=18,
                    weight=ft.FontWeight.W_600,
                ),
                ft.Container(expand=True),
                ft.IconButton(
                        icon=ft.Icons.HELP_OUTLINE,
                        tooltip="Ayuda de esta vista",
                        icon_size=20,
                        on_click=lambda e: self.on_guide() if self.on_guide else None
                    ),
            ], alignment=ft.MainAxisAlignment.START, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.symmetric(horizontal=20, vertical=10),
            bgcolor=ft.Colors.SURFACE,
            border=ft.border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE))
        )

        # Header minimalista
        self.header = ft.Container(
            content=ft.Column([
                ft.Text(
                    "Descarga desde Portales Web",
                    size=28,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.ON_SURFACE,
                    text_align=ft.TextAlign.CENTER
                ),
                ft.Container(height=5),
                ft.Text(
                    "Selecciona la EPS para automatizar la descarga",
                    size=14,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                    width=600
                )
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.only(top=20, bottom=35)
        )

        # Cards de selección
        familiar_card = self._create_eps_selection_card(
            eps_name="Familiar de Colombia",
            color="#2196F3",
            description="Automatiza la descarga de archivos de glosas desde el portal web de Familiar"
        )

        fomag_card = self._create_eps_selection_card(
            eps_name="Fomag (Horus)",
            color="#4CAF50",
            description="Descarga automática de facturas objetadas desde el sistema Horus de Fomag"
        )

        nueva_eps_card = self._create_eps_selection_card(
            eps_name="Nueva EPS (SABI)",
            color="#188DCC",
            description="Descarga Glosas por servicio (ítem) desde SABI y unifica en un solo .xlsx"
        )

        # Vista de selección (inicial)
        self.selection_view = ft.Column([
            self.header,
            ft.Row([
                familiar_card,
                fomag_card,
                nueva_eps_card,
            ], alignment=ft.MainAxisAlignment.CENTER, spacing=24, wrap=True),
            ft.Container(height=50)
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, visible=True)

        # Vista de formulario (oculta inicialmente)
        self.form_view = ft.Column([
            ft.Container(height=20),
            ft.Row([
                ft.TextButton(
                    "← Volver a selección",
                    on_click=lambda e: self.show_selection(),
                    style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE_VARIANT)
                )
            ], alignment=ft.MainAxisAlignment.START),
            ft.Container(height=10)
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, visible=False, scroll=ft.ScrollMode.AUTO)

        # ========== FAMILIAR DE COLOMBIA ==========
        self.familiar_nit = ft.TextField(
            label="NIT de la IPS",
            hint_text="Ej: 830510991",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#2196F3",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14
        )

        self.familiar_usuario = ft.TextField(
            label="Usuario",
            hint_text="Ingresa tu usuario",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#2196F3",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14
        )

        self.familiar_password = ft.TextField(
            label="Contraseña",
            password=True,
            can_reveal_password=True,
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#2196F3",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14
        )

        # Fechas
        self.familiar_fecha_inicio = ft.TextField(
            label="Fecha Inicio (opcional)",
            hint_text="2024/01/01",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#2196F3",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
            width=280
        )

        self.familiar_fecha_fin = ft.TextField(
            label="Fecha Fin (opcional)",
            hint_text="2025/12/15",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#2196F3",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
            width=280
        )

        # Checkbox para recordar credenciales de Familiar
        self.familiar_remember = ft.Checkbox(
            label="Recordar credenciales",
            value=False,
            label_style=ft.TextStyle(
                size=12,
                color=ft.Colors.ON_SURFACE
            )
        )

        self.familiar_forget_btn = ft.TextButton(
            "Olvidar credenciales guardadas",
            icon=ft.Icons.DELETE_OUTLINE,
            on_click=self._confirm_forget_familiar,
            style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE_VARIANT),
        )

        self.familiar_status = ft.Text(
            "",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
            text_align=ft.TextAlign.CENTER,
            weight=ft.FontWeight.W_500
        )

        self.familiar_btn = ft.ElevatedButton(
            "Iniciar Descarga",
            on_click=self.download_familiar,
            bgcolor="#2196F3",
            color=ft.Colors.SURFACE,
            height=45,
            width=200,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8)
            )
        )

        self.familiar_form = ft.Container(
            content=ft.Column([
                ft.Text(
                    "Familiar de Colombia",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.ON_SURFACE
                ),
                ft.Container(
                    width=60,
                    height=3,
                    bgcolor="#2196F3",
                    border_radius=2
                ),
                ft.Container(height=25),
                self.familiar_nit,
                self.familiar_usuario,
                self.familiar_password,
                ft.Container(height=5),
                ft.Text(
                    "Rango de fechas",
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT
                ),
                ft.Container(height=5),
                ft.Row([
                    self.familiar_fecha_inicio,
                    ft.Container(width=10),
                    self.familiar_fecha_fin
                ], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(height=5),
                self.familiar_remember,
                self.familiar_forget_btn,
                ft.Container(height=25),
                self.familiar_btn,
                ft.Container(height=10),
                self.familiar_status
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=15),
            width=650,
            padding=40,
            bgcolor=ft.Colors.SURFACE,
            border_radius=12,
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            shadow=ft.BoxShadow(
                spread_radius=0,
                blur_radius=15,
                color=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
                offset=ft.Offset(0, 2)
            )
        )

        # ========== FOMAG ==========
        self.fomag_usuario = ft.TextField(
            label="Usuario",
            hint_text="usuario@fomag.com",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#4CAF50",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14
        )

        self.fomag_password = ft.TextField(
            label="Contraseña",
            password=True,
            can_reveal_password=True,
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#4CAF50",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14
        )

        # Rango de fechas del Informe Prestador (el portal permite máx. 14 días
        # por consulta; rangos mayores se dividen automáticamente en tramos).
        self.fomag_fecha_inicio = ft.TextField(
            label="Desde",
            hint_text="AAAA-MM-DD",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#4CAF50",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
            width=280
        )

        self.fomag_fecha_fin = ft.TextField(
            label="Hasta",
            hint_text="AAAA-MM-DD",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#4CAF50",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
            width=280
        )

        # Checkbox para recordar credenciales
        self.fomag_remember = ft.Checkbox(
            label="Recordar credenciales",
            value=False,
            label_style=ft.TextStyle(
                size=12,
                color=ft.Colors.ON_SURFACE
            )
        )

        self.fomag_forget_btn = ft.TextButton(
            "Olvidar credenciales guardadas",
            icon=ft.Icons.DELETE_OUTLINE,
            on_click=self._confirm_forget_fomag,
            style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE_VARIANT),
        )

        # Nota sobre CAPTCHA y sesión
        captcha_note = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Icon(ft.Icons.INFO_OUTLINE, size=16, color="#2196F3"),
                    ft.Container(width=8),
                    ft.Text(
                        "Sesión Persistente Activada",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color="#2196F3"
                    )
                ], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(height=8),
                ft.Text(
                    "• Primera vez: Resuelve el CAPTCHA manualmente",
                    size=11,
                    color=ft.Colors.ON_SURFACE
                ),
                ft.Text(
                    "• Siguientes veces: Sesión guardada, sin CAPTCHA",
                    size=11,
                    color=ft.Colors.ON_SURFACE
                ),
                ft.Container(height=5),
                ft.Text(
                    "La sesión se mantiene abierta en el navegador",
                    size=10,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    italic=True,
                    text_align=ft.TextAlign.CENTER
                )
            ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.symmetric(horizontal=20, vertical=15),
            bgcolor="#E3F2FD",
            border_radius=8,
            border=ft.border.all(1, "#90CAF9")
        )

        self.fomag_status = ft.Text(
            "",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
            text_align=ft.TextAlign.CENTER,
            weight=ft.FontWeight.W_500
        )

        self.fomag_btn = ft.ElevatedButton(
            "Iniciar Descarga",
            on_click=self.download_fomag,
            bgcolor="#4CAF50",
            color=ft.Colors.SURFACE,
            height=45,
            width=200,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8)
            )
        )

        self.fomag_form = ft.Container(
            content=ft.Column([
                ft.Text(
                    "Fomag (Horus)",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.ON_SURFACE
                ),
                ft.Container(
                    width=60,
                    height=3,
                    bgcolor="#4CAF50",
                    border_radius=2
                ),
                ft.Container(height=25),
                captcha_note,
                ft.Container(height=10),
                self.fomag_usuario,
                self.fomag_password,
                ft.Container(height=5),
                ft.Text(
                    "Informe prestador · Trazabilidad · Excel",
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT
                ),
                ft.Text(
                    "Máx. 14 días por consulta: si el rango es mayor, se descarga "
                    "en varios tramos automáticamente. Vacío = últimos 14 días.",
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER
                ),
                ft.Row([
                    self.fomag_fecha_inicio,
                    ft.Container(width=10),
                    self.fomag_fecha_fin
                ], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(height=5),
                self.fomag_remember,
                self.fomag_forget_btn,
                ft.Container(height=25),
                self.fomag_btn,
                ft.Container(height=10),
                self.fomag_status
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=15),
            width=650,
            padding=40,
            bgcolor=ft.Colors.SURFACE,
            border_radius=12,
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            shadow=ft.BoxShadow(
                spread_radius=0,
                blur_radius=15,
                color=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
                offset=ft.Offset(0, 2)
            )
        )

        # ========== NUEVA EPS (SABI) ==========
        self.nueva_eps_usuario = ft.TextField(
            label="Usuario",
            hint_text="Ej: laconcepcion2",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#188DCC",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
        )

        self.nueva_eps_password = ft.TextField(
            label="Contraseña",
            password=True,
            can_reveal_password=True,
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#188DCC",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
        )

        self.nueva_eps_report_type = ft.Dropdown(
            label="Tipo de reporte (SABI)",
            value="ambos",
            options=[
                ft.dropdown.Option(
                    "ambos",
                    "Ambos: Glosas por servicio + Radicación (recomendado)",
                ),
                ft.dropdown.Option("glosas_servicio", "Glosas por servicio (ítem)"),
                ft.dropdown.Option("glosas_encabezado", "Glosas por factura (encabezado)"),
                ft.dropdown.Option("radicacion", "Radicación — detalle de facturas"),
                ft.dropdown.Option("devoluciones", "Devoluciones por prestador"),
            ],
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#188DCC",
            text_size=14,
        )

        self.nueva_eps_fecha_inicio = ft.TextField(
            label="Desde (Radicación)",
            hint_text="AAAA-MM-DD",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#188DCC",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
            width=280,
        )

        self.nueva_eps_fecha_fin = ft.TextField(
            label="Hasta (Radicación)",
            hint_text="AAAA-MM-DD",
            border_color=ft.Colors.OUTLINE,
            focused_border_color="#188DCC",
            color=ft.Colors.ON_SURFACE,
            label_style=ft.TextStyle(color=ft.Colors.ON_SURFACE),
            height=50,
            text_size=14,
            width=280,
        )

        self.nueva_eps_unificar = ft.Checkbox(
            label="Segunda Fase: unificar archivos descargados en un solo .xlsx",
            value=True,
            label_style=ft.TextStyle(size=12, color=ft.Colors.ON_SURFACE),
        )

        self.nueva_eps_remember = ft.Checkbox(
            label="Recordar credenciales",
            value=False,
            label_style=ft.TextStyle(size=12, color=ft.Colors.ON_SURFACE),
        )

        self.nueva_eps_forget_btn = ft.TextButton(
            "Olvidar credenciales guardadas",
            icon=ft.Icons.DELETE_OUTLINE,
            on_click=self._confirm_forget_nueva_eps,
            style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE_VARIANT),
        )

        self.nueva_eps_status = ft.Text(
            "",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
            text_align=ft.TextAlign.CENTER,
            weight=ft.FontWeight.W_500,
        )

        self.nueva_eps_btn = ft.ElevatedButton(
            "Iniciar Descarga",
            on_click=self.download_nueva_eps,
            bgcolor="#188DCC",
            color=ft.Colors.SURFACE,
            height=45,
            width=200,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
        )

        self.nueva_eps_continuar_btn = ft.OutlinedButton(
            "Continuar proceso (Objeciones)",
            icon=ft.Icons.PLAY_ARROW,
            on_click=self.continuar_nueva_eps,
            height=45,
            width=280,
            tooltip=(
                "Después de corregir y cerrar el archivo Intermedio_NUEVA_EPS, "
                "genera el archivo de Objeciones"
            ),
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
        )

        self.nueva_eps_form = ft.Container(
            content=ft.Column([
                ft.Text(
                    "Nueva EPS (SABI)",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.ON_SURFACE,
                ),
                ft.Container(width=60, height=3, bgcolor="#188DCC", border_radius=2),
                ft.Container(height=15),
                self.nueva_eps_usuario,
                self.nueva_eps_password,
                self.nueva_eps_report_type,
                ft.Text(
                    "SABI consulta mes a mes (máx. 31 días). Si indicas varios meses, "
                    "se descargan por tramos y se unifican en un solo .xlsx. Vacío = mes actual.",
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Row([
                    self.nueva_eps_fecha_inicio,
                    ft.Container(width=10),
                    self.nueva_eps_fecha_fin,
                ], alignment=ft.MainAxisAlignment.CENTER),
                self.nueva_eps_unificar,
                self.nueva_eps_remember,
                self.nueva_eps_forget_btn,
                ft.Container(height=15),
                self.nueva_eps_btn,
                self.nueva_eps_continuar_btn,
                ft.Container(height=10),
                self.nueva_eps_status,
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
            width=650,
            padding=40,
            bgcolor=ft.Colors.SURFACE,
            border_radius=12,
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            shadow=ft.BoxShadow(
                spread_radius=0,
                blur_radius=15,
                color=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
                offset=ft.Offset(0, 2),
            ),
        )

        # Contenedor principal con header de navegación
        content = ft.Column([
            back_header,
            ft.Container(
                content=ft.Stack([
                    self.selection_view,
                    self.form_view
                ], expand=True),
                expand=True,
                padding=20,
            )
        ], spacing=0, expand=True)

        self.container = ft.Container(
            content=content,
            expand=True,
            bgcolor=ft.Colors.SURFACE,
            visible=False
        )

        return self.container

    def show_selection(self):
        """Muestra la vista de selección de EPS"""
        self.selection_view.visible = True
        self.form_view.visible = False
        self.selected_eps = None
        self.page.update()

    def show_eps_form(self, eps_name):
        """Muestra el formulario de la EPS seleccionada"""
        self.selected_eps = eps_name
        self.selection_view.visible = False
        self.form_view.visible = True

        # Limpiar formulario anterior
        while len(self.form_view.controls) > 2:
            self.form_view.controls.pop()

        # Agregar formulario correspondiente
        if eps_name == "Familiar de Colombia":
            # Cargar credenciales guardadas
            self._load_familiar_credentials()
            self.form_view.controls.append(self.familiar_form)
        elif eps_name == "Nueva EPS (SABI)":
            self._load_nueva_eps_credentials()
            self.form_view.controls.append(self.nueva_eps_form)
        else:  # Fomag
            # Cargar credenciales guardadas
            self._load_fomag_credentials()
            self.form_view.controls.append(self.fomag_form)

        self.page.update()

    def _load_familiar_credentials(self):
        """Carga las credenciales guardadas de Familiar"""
        creds = self.credential_manager.load_credentials("familiar")
        if creds:
            self.familiar_nit.value = creds.get("nit", "")
            self.familiar_usuario.value = creds.get("username", "")
            self.familiar_password.value = creds.get("password", "")
            self.familiar_remember.value = True
            self.page.update()

    def _load_fomag_credentials(self):
        """Carga las credenciales guardadas de Fomag"""
        creds = self.credential_manager.load_credentials("fomag")
        if creds:
            self.fomag_usuario.value = creds.get("username", "")
            self.fomag_password.value = creds.get("password", "")
            self.fomag_remember.value = True
            self.page.update()

    def _load_nueva_eps_credentials(self):
        """Carga las credenciales guardadas de Nueva EPS (SABI)."""
        creds = self.credential_manager.load_credentials("nueva_eps")
        if creds:
            self.nueva_eps_usuario.value = creds.get("username", "")
            self.nueva_eps_password.value = creds.get("password", "")
            self.nueva_eps_remember.value = True
            self.page.update()

    def _confirm_forget_nueva_eps(self, e):
        """Antepone confirmación antes de eliminar credenciales de Nueva EPS."""
        username = (self.nueva_eps_usuario.value or "").strip()
        detail = f" (usuario '{username}')" if username else ""
        def do_delete(ev):
            self._forget_credentials("nueva_eps", self.update_nueva_eps_status)
        AlertDialog.show_confirm(
            self.page,
            title="Olvidar credenciales",
            message=(
                f"¿Eliminar las credenciales guardadas de Nueva EPS{detail}?\n\n"
                "Tendrás que escribirlas de nuevo la próxima vez."
            ),
            confirm_text="Eliminar",
            cancel_text="Cancelar",
            on_confirm=do_delete,
        )

    def _confirm_forget_familiar(self, e):
        """Antepone confirmación antes de eliminar credenciales de Familiar."""
        username = (self.familiar_usuario.value or "").strip()
        detail = f" (usuario '{username}')" if username else ""
        def do_delete(ev):
            self._forget_credentials("familiar", self.update_familiar_status)
        AlertDialog.show_confirm(
            self.page,
            title="Olvidar credenciales",
            message=(
                f"¿Eliminar las credenciales guardadas de Familiar{detail}?\n\n"
                "Tendrás que escribirlas de nuevo la próxima vez."
            ),
            confirm_text="Eliminar",
            cancel_text="Cancelar",
            on_confirm=do_delete,
        )

    def _confirm_forget_fomag(self, e):
        """Antepone confirmación antes de eliminar credenciales de Fomag."""
        username = (self.fomag_usuario.value or "").strip()
        detail = f" (usuario '{username}')" if username else ""
        def do_delete(ev):
            self._forget_credentials("fomag", self.update_fomag_status)
        AlertDialog.show_confirm(
            self.page,
            title="Olvidar credenciales",
            message=(
                f"¿Eliminar las credenciales guardadas de Fomag{detail}?\n\n"
                "Tendrás que escribirlas de nuevo la próxima vez."
            ),
            confirm_text="Eliminar",
            cancel_text="Cancelar",
            on_confirm=do_delete,
        )

    def _forget_credentials(self, service, status_fn):
        """Elimina credenciales guardadas (lógica de borrado sin cambios)."""
        if self.credential_manager.delete_credentials(service):
            status_fn("Credenciales eliminadas. Escribe las nuevas para guardar.")
        else:
            status_fn("No se pudieron eliminar las credenciales.")

    def show(self):
        """Muestra la vista"""
        self.container.visible = True
        self.show_selection()
        self.page.update()

    def hide(self):
        """Oculta la vista"""
        self.container.visible = False
        self.page.update()

    def update_familiar_status(self, message):
        """Actualiza el estado de Familiar"""
        self.familiar_status.value = message
        self.page.update()

    def update_fomag_status(self, message):
        """Actualiza el estado de Fomag"""
        self.fomag_status.value = message
        self.page.update()

    def update_nueva_eps_status(self, message):
        """Actualiza el estado de Nueva EPS (SABI)."""
        self.nueva_eps_status.value = message
        self.page.update()

    def download_familiar(self, e):
        """Descarga desde Familiar de Colombia"""
        if not all([
            self.familiar_nit.value,
            self.familiar_usuario.value,
            self.familiar_password.value
        ]):
            self.update_familiar_status("Completa todos los campos obligatorios")
            return

        # Guardar credenciales si está marcado
        if self.familiar_remember.value:
            self.credential_manager.save_credentials(
                "familiar",
                self.familiar_usuario.value,
                self.familiar_password.value,
                nit=self.familiar_nit.value
            )

        self.familiar_btn.disabled = True
        self.update_familiar_status("Iniciando descarga...")

        def worker():
            t_start = datetime.now(UTC)
            files_count = 0
            is_success = False
            err_msg = None
            try:
                from app.service.web_scraper import FamiliarScraper

                scraper = FamiliarScraper(
                    download_dir=os.path.join(os.path.expanduser("~"), "Desktop", "descargas_familiar"),
                    progress_callback=self.update_familiar_status
                )

                if not self.familiar_nit.value:
                    raise ValueError("El NIT es obligatorio")

                if not self.familiar_usuario.value:
                    raise ValueError("El usuario es obligatorio")

                if not self.familiar_password.value:
                    raise ValueError("La contraseña es obligatoria")

                result = scraper.login_and_download(
                    nit=self.familiar_nit.value,
                    usuario=self.familiar_usuario.value,
                    contraseña=self.familiar_password.value,
                    fecha_inicio=self.familiar_fecha_inicio.value or None,
                    fecha_fin=self.familiar_fecha_fin.value or None
                )

                is_success = bool(result.get("success", False))
                files_count = result.get("files", 0) if is_success else 0
                if result["success"]:
                    self.update_familiar_status(f"{result['message']}")
                else:
                    self.update_familiar_status(f"{result['message']}")

            except Exception as ex:
                err_msg = str(ex)
                self.update_familiar_status(f"Error: {str(ex)}")
            finally:
                t_end = datetime.now(UTC)
                try:
                    from app.service.glosapp_api_client import api_client
                    api_client.registrar_metricas({
                        "modulo": "DESCARGA_WEB",
                        "fase_operacion": "DESCARGA_FAMILIAR",
                        "fecha_inicio": t_start.isoformat(),
                        "fecha_fin": t_end.isoformat(),
                        "duracion_segundos": (t_end - t_start).total_seconds(),
                        "cantidad_items": files_count,
                        "fue_exitosa": is_success,
                        "mensaje_error": err_msg,
                    })
                except Exception:
                    pass
                self.familiar_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    def download_fomag(self, e):
        """Descarga desde Fomag"""
        if not all([
            self.fomag_usuario.value,
            self.fomag_password.value
        ]):
            self.update_fomag_status("Completa todos los campos")
            return

        # Validar fechas antes de abrir el navegador (ambas o ninguna)
        fecha_desde = (self.fomag_fecha_inicio.value or "").strip() or None
        fecha_hasta = (self.fomag_fecha_fin.value or "").strip() or None
        if bool(fecha_desde) != bool(fecha_hasta):
            self.update_fomag_status("Indica ambas fechas (Desde y Hasta) o ninguna")
            return
        if fecha_desde and fecha_hasta:
            try:
                from app.service.web_scraper.fomag_scraper import (
                    dividir_rango_fechas,
                    parse_fecha,
                )
                _d, _h = parse_fecha(fecha_desde), parse_fecha(fecha_hasta)
                dividir_rango_fechas(_d, _h)  # valida orden del rango
            except ValueError as ve:
                self.update_fomag_status(f"{ve}")
                return

        # Guardar credenciales si está marcado
        if self.fomag_remember.value:
            self.credential_manager.save_credentials(
                "fomag",
                self.fomag_usuario.value,
                self.fomag_password.value
            )

        self.fomag_btn.disabled = True
        self.update_fomag_status("Abriendo navegador con sesión persistente...")

        def worker():
            t_start = datetime.now(UTC)
            files_count = 0
            is_success = False
            err_msg = None
            try:
                from app.service.web_scraper import FomagScraper

                # Ruta de red organizada por EPS para resultados de glosa web
                download_dir = r"\\MINERVA\Cartera\GLOSAAP\RESULTADO DE GLOSA WEB\FOMAG"

                # Crear directorio si no existe
                try:
                    os.makedirs(download_dir, exist_ok=True)
                except:
                    # Fallback a escritorio si no hay acceso a red
                    download_dir = os.path.join(os.path.expanduser("~"), "Desktop", "descargas_fomag")
                    os.makedirs(download_dir, exist_ok=True)
                    self.update_fomag_status(f"Sin acceso a red, guardando en: {download_dir}")

                scraper = FomagScraper(
                    download_dir=download_dir,
                    progress_callback=self.update_fomag_status
                )

                result = scraper.login_and_download(
                    usuario=self.fomag_usuario.value,
                    contraseña=self.fomag_password.value,
                    fecha_desde=fecha_desde,
                    fecha_hasta=fecha_hasta,
                )

                is_success = bool(result.get("success", False))
                files_count = result.get("total_archivos", 0) or (1 if is_success else 0)
                if result["success"]:
                    self.update_fomag_status(f"{result['message']}")
                else:
                    self.update_fomag_status(f"{result['message']}")

            except Exception as ex:
                err_msg = str(ex)
                self.update_fomag_status(f"Error: {str(ex)}")
            finally:
                t_end = datetime.now(UTC)
                try:
                    from app.service.glosapp_api_client import api_client
                    api_client.registrar_metricas({
                        "modulo": "DESCARGA_WEB",
                        "fase_operacion": "DESCARGA_FOMAG",
                        "fecha_inicio": t_start.isoformat(),
                        "fecha_fin": t_end.isoformat(),
                        "duracion_segundos": (t_end - t_start).total_seconds(),
                        "cantidad_items": files_count,
                        "fue_exitosa": is_success,
                        "mensaje_error": err_msg,
                    })
                except Exception:
                    pass
                self.fomag_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _mostrar_nueva_eps(path: str | None, es_carpeta: bool = False) -> None:
        """Abre el archivo (Excel) o la carpeta para que el usuario lo vea."""
        if not path:
            return
        try:
            # Import diferido: app.ui.app importa esta vista.
            from app.ui.app import _open_file_default, _open_folder_in_explorer

            if es_carpeta:
                _open_folder_in_explorer(path)
            else:
                _open_file_default(path)
        except Exception:
            pass

    @staticmethod
    def _carpeta_objeciones_de(saved) -> str | None:
        obj = next((p for p in saved if "Objeciones_NUEVA_EPS_" in os.path.basename(p)), None)
        return os.path.dirname(obj or (saved[0] if saved else "")) or None

    @staticmethod
    def _mensaje_objeciones_nueva_eps(proc, saved) -> str:
        """'Generados: ... | Pendientes: ...' para el estado de Nueva EPS."""
        names = ", ".join(os.path.basename(s) for s in saved)
        pend = proc.resumen_pendientes()
        avisos = []
        if pend["sin_homologar"]:
            avisos.append(
                f"{pend['codigos_servicio_sin_homologar']} código(s) de servicio "
                f"sin homologar ({pend['sin_homologar']} filas, "
                f"{pend['sin_codigo_dgh']} sin SLNSERPRO)"
            )
        if pend["revisar"]:
            avisos.append(f"{pend['revisar']} fila(s) con CRNCONOBJ = REVISAR")
        pendientes_txt = (
            " | Pendientes: " + "; ".join(avisos) + " (ver Pendientes_NUEVA_EPS)" if avisos else ""
        )
        return f"Generados: {names}{pendientes_txt}"

    def continuar_nueva_eps(self, e):
        """Paso 2: toma el intermedio corregido y genera Objeciones."""
        self.nueva_eps_continuar_btn.disabled = True
        self.nueva_eps_btn.disabled = True
        self.update_nueva_eps_status("Buscando el archivo intermedio pendiente...")

        def worker():
            try:
                from app.service.processors import NuevaEpsProcessor
                from app.service.processors.nueva_eps_processor import (
                    IntermedioBloqueadoError,
                    IntermedioInvalidoError,
                    buscar_estado_pendiente,
                )

                estado_path = None
                for carpeta in (NUEVA_EPS_DIR_RED, NUEVA_EPS_DIR_LOCAL):
                    if os.path.isdir(carpeta):
                        estado_path = buscar_estado_pendiente(carpeta)
                        if estado_path:
                            break
                if not estado_path:
                    self.update_nueva_eps_status(
                        "No hay ningún archivo intermedio pendiente. Primero descarga con "
                        "'Iniciar Descarga'."
                    )
                    return
                self.update_nueva_eps_status(
                    "Leyendo el intermedio corregido, cruzando SQL y generando Objeciones..."
                )
                proc = NuevaEpsProcessor()
                try:
                    saved = proc.completar_objeciones(estado_path)
                except (IntermedioBloqueadoError, IntermedioInvalidoError) as err:
                    self.update_nueva_eps_status(str(err))
                    return
                self.update_nueva_eps_status(
                    f"PASO 2 LISTO | {self._mensaje_objeciones_nueva_eps(proc, saved)}"
                )
                self._mostrar_nueva_eps(self._carpeta_objeciones_de(saved), es_carpeta=True)
            except Exception as ex:
                self.update_nueva_eps_status(f"Error: {ex}")
            finally:
                self.nueva_eps_continuar_btn.disabled = False
                self.nueva_eps_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    def download_nueva_eps(self, e):
        """Descarga reportes de Nueva EPS (SABI) y unifica en un solo .xlsx."""
        if not all([
            self.nueva_eps_usuario.value,
            self.nueva_eps_password.value,
        ]):
            self.update_nueva_eps_status("Completa usuario y contraseña")
            return

        fecha_desde = (self.nueva_eps_fecha_inicio.value or "").strip() or None
        fecha_hasta = (self.nueva_eps_fecha_fin.value or "").strip() or None
        if bool(fecha_desde) != bool(fecha_hasta):
            self.update_nueva_eps_status("Indica ambas fechas (Desde y Hasta) o ninguna")
            return
        if fecha_desde and fecha_hasta:
            try:
                from app.service.web_scraper.fomag_scraper import parse_fecha
                from app.service.web_scraper.nueva_eps_scraper import dividir_rango_por_mes

                _d, _h = parse_fecha(fecha_desde), parse_fecha(fecha_hasta)
                dividir_rango_por_mes(_d, _h)
            except ValueError as ve:
                self.update_nueva_eps_status(f"{ve}")
                return

        if self.nueva_eps_remember.value:
            self.credential_manager.save_credentials(
                "nueva_eps",
                self.nueva_eps_usuario.value,
                self.nueva_eps_password.value,
            )

        self.nueva_eps_btn.disabled = True
        self.update_nueva_eps_status("Iniciando sesion en Nueva EPS (VCO)...")

        report_type = self.nueva_eps_report_type.value or "ambos"
        unificar = bool(self.nueva_eps_unificar.value)

        def worker():
            t_start = datetime.now(UTC)
            files_count = 0
            is_success = False
            err_msg = None
            try:
                from app.service.web_scraper import NuevaEpsScraper

                download_dir = NUEVA_EPS_DIR_RED
                try:
                    os.makedirs(download_dir, exist_ok=True)
                except Exception:
                    download_dir = NUEVA_EPS_DIR_LOCAL
                    os.makedirs(download_dir, exist_ok=True)
                    self.update_nueva_eps_status(
                        f"Sin acceso a red, guardando en: {download_dir}"
                    )

                scraper = NuevaEpsScraper(
                    download_dir=download_dir,
                    progress_callback=self.update_nueva_eps_status,
                )
                result = scraper.login_and_download(
                    usuario=self.nueva_eps_usuario.value,
                    contraseña=self.nueva_eps_password.value,
                    fecha_desde=fecha_desde,
                    fecha_hasta=fecha_hasta,
                    report_type=report_type,
                    unificar_excel=unificar,
                )
                is_success = bool(result.get("success", False))
                files_count = result.get("files", 0)
                unified_files = result.get("unified_files") or {}
                if is_success and unificar and unified_files.get("glosas_servicio"):
                    self.update_nueva_eps_status(
                        "Validando facturas, cruzando SQL y generando Objeciones..."
                    )
                    from app.service.processors import NuevaEpsProcessor

                    proc = NuevaEpsProcessor()
                    input_list = [
                        p
                        for k in ("glosas_servicio", "radicacion")
                        for p in [unified_files.get(k)]
                        if p
                    ]
                    # Paso 1: las facturas no conciliadas van al intermedio y se para.
                    res = proc.preparar_revision(input_list, download_dir)
                    if res["pausado"]:
                        self.update_nueva_eps_status(
                            f"{result['message']} | PASO 1 LISTO: {res['facturas_revisar']} "
                            f"factura(s) ({res['filas_revisar']} filas) para revisar en "
                            f"OBJECIONES\\{os.path.basename(res['intermedio_path'])}; "
                            f"{res['facturas_conciliadas']} conciliada(s) apartadas. "
                            "Corrige, guarda y CIERRA el archivo; luego pulsa 'Continuar proceso'."
                        )
                        # Se abre el intermedio en Excel para que Dayana lo revise.
                        self._mostrar_nueva_eps(res["intermedio_path"])
                    else:
                        saved = proc.completar_objeciones(res["estado_path"])
                        self.update_nueva_eps_status(
                            f"{result['message']} | {self._mensaje_objeciones_nueva_eps(proc, saved)}"
                        )
                        self._mostrar_nueva_eps(
                            self._carpeta_objeciones_de(saved), es_carpeta=True
                        )
                else:
                    self.update_nueva_eps_status(f"{result['message']}")
            except Exception as ex:
                err_msg = str(ex)
                self.update_nueva_eps_status(f"Error: {err_msg}")
            finally:
                t_end = datetime.now(UTC)
                try:
                    from app.service.glosapp_api_client import api_client

                    api_client.registrar_metricas({
                        "modulo": "DESCARGA_WEB",
                        "fase_operacion": "DESCARGA_NUEVA_EPS_SABI",
                        "fecha_inicio": t_start.isoformat(),
                        "fecha_fin": t_end.isoformat(),
                        "duracion_segundos": (t_end - t_start).total_seconds(),
                        "cantidad_items": files_count,
                        "fue_exitosa": is_success,
                        "mensaje_error": err_msg,
                    })
                except Exception:
                    pass
                self.nueva_eps_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()
