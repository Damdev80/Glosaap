"""Descarga automatizada desde portales web (Familiar, Fomag, Nueva EPS).

Pantalla en dos zonas: a la izquierda el formulario por secciones y a la
derecha el panel de progreso (pasos, avisos, archivos generados y registro).
La lógica de descarga y procesamiento es la de los scrapers/procesadores;
esta vista solo la orquesta y la muestra.
"""
from __future__ import annotations

import os
import re
import threading
from datetime import UTC, datetime

import flet as ft

from app.service.credential_manager import CredentialManager
from app.ui.components.alert_dialog import AlertDialog
from app.ui.design import components as c
from app.ui.design import tokens as t

# Carpeta de Nueva EPS en la red y respaldo local si no hay acceso a MINERVA.
NUEVA_EPS_DIR_RED = r"\\MINERVA\Cartera\GLOSAAP\RESULTADO DE GLOSA WEB\NUEVA_EPS"
NUEVA_EPS_DIR_LOCAL = os.path.join(os.path.expanduser("~"), "Desktop", "descargas_nueva_eps")
FOMAG_DIR_RED = r"\\MINERVA\Cartera\GLOSAAP\RESULTADO DE GLOSA WEB\FOMAG"
FOMAG_DIR_LOCAL = os.path.join(os.path.expanduser("~"), "Desktop", "descargas_fomag")
FAMILIAR_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "descargas_familiar")

EPS_FAMILIAR = "Familiar de Colombia"
EPS_FOMAG = "Fomag (Horus)"
EPS_NUEVA = "Nueva EPS (SABI)"

# Definición de cada portal: servicio de credenciales, ícono, color y pasos.
PORTALES = {
    EPS_FAMILIAR: {
        "servicio": "familiar",
        "icono": ft.Icons.FAMILY_RESTROOM_ROUNDED,
        "color": "#2563EB",
        "descripcion": "Descarga los archivos de glosas del portal de Familiar de Colombia.",
        "pasos": [("login", "Iniciar sesión"), ("descarga", "Descargar"), ("fin", "Listo")],
    },
    EPS_FOMAG: {
        "servicio": "fomag",
        "icono": ft.Icons.LOCAL_HOSPITAL_OUTLINED,
        "color": "#16A34A",
        "descripcion": "Informe prestador de Horus en Excel, por tramos de hasta 14 días.",
        "pasos": [
            ("login", "Iniciar sesión"),
            ("descarga", "Descargar por tramos"),
            ("fin", "Listo"),
        ],
    },
    EPS_NUEVA: {
        "servicio": "nueva_eps",
        "icono": ft.Icons.MEDICAL_SERVICES_OUTLINED,
        "color": "#0E7490",
        "descripcion": "Glosas por servicio y radicación de SABI, con intermedio y Objeciones.",
        "pasos": [
            ("login", "Iniciar sesión"),
            ("descarga", "Descargar"),
            ("unificar", "Unificar"),
            ("validar", "Validar y cruzar SQL"),
            ("intermedio", "Revisión manual"),
            ("objeciones", "Objeciones"),
        ],
    },
}

_TAG = re.compile(r"^\s*\[([^\]]{1,20})\]\s*")
_TRAMO = re.compile(r"tramo\s*(\d+)\s*/\s*(\d+)", re.IGNORECASE)
_PALABRAS_LOGIN = ("sesion", "sesión", "login", "credencial", "captcha", "portal", "comunicado",
                   "navegador")
_PALABRAS_DESCARGA = ("tramo", "descarg", "sabi", "informe", "reporte", "export")


def clasificar_mensaje(mensaje: str) -> tuple[str, str, str | None]:
    """(texto limpio, nivel, paso sugerido) de un mensaje de progreso.

    Nivel: info | success | warning | error. Paso: login | descarga | None.
    """
    texto = str(mensaje or "").strip()
    tag = ""
    m = _TAG.match(texto)
    if m:
        tag = m.group(1).upper()
        texto = texto[m.end():]
    bajo = texto.lower()
    if tag == "ERROR" or bajo.startswith("error") or "falló" in bajo:
        nivel = "error"
    elif tag in ("ADVERTENCIA", "WARN", "WARNING", "IMPORTANTE") or bajo.startswith(
        ("aviso", "sin acceso", "sin datos", "advertencia")
    ):
        nivel = "warning"
    elif tag in ("OK", "COMPLETADO") or bajo.startswith(("descargado", "descargados")):
        nivel = "success"
    else:
        nivel = "info"
    paso = None
    if nivel == "error":
        pass  # un error marca el paso actual; no sugiere avanzar
    elif tag.startswith("TRAMO") or any(p in bajo for p in _PALABRAS_DESCARGA):
        paso = "descarga"
    elif tag in ("LOGIN", "SCRAPER") or any(p in bajo for p in _PALABRAS_LOGIN):
        paso = "login"
    return texto or str(mensaje or ""), nivel, paso


class WebDownloadView:
    """Vista de descarga automática desde portales EPS."""

    def __init__(self, page, assets_dir, on_back=None, on_guide=None):
        self.page = page
        self.assets_dir = assets_dir
        self.on_back = on_back  # Volver al dashboard
        self.on_guide = on_guide
        self.familiar_scraper = None
        self.fomag_scraper = None
        self.selected_eps = None
        self.credential_manager = CredentialManager()
        self.paneles: dict[str, c.ProgressPanel] = {}
        self.container = self.build()

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def _abrir_archivo(self, path: str) -> None:
        self._mostrar_nueva_eps(path)

    def _abrir_carpeta(self, path: str) -> None:
        self._mostrar_nueva_eps(path, es_carpeta=True)

    def _crear_panel(self, eps: str) -> c.ProgressPanel:
        panel = c.ProgressPanel(
            PORTALES[eps]["pasos"],
            on_open=self._abrir_archivo,
            on_open_folder=self._abrir_carpeta,
            include_stepper=False,  # el stepper va arriba, en su propia barra
            expand=False,
            horizontal_stepper=True,
            log_height=300,
        )
        self.paneles[eps] = panel
        return panel

    def _create_eps_selection_card(self, eps_name, color=None, description=None):
        """Tarjeta de un portal en la pantalla de selección."""
        info = PORTALES[eps_name]
        color = color or info["color"]
        badge_holder = ft.Container()
        self._badges_credenciales[eps_name] = badge_holder

        contenido = ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            content=ft.Icon(info["icono"], color=color, size=26),
                            bgcolor=t.tint(color, 0.12),
                            border_radius=t.RADIUS_LG,
                            padding=12,
                        ),
                        badge_holder,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Container(height=t.SPACE_SM),
                c.title(eps_name, size=t.TEXT_LG),
                c.muted(description or info["descripcion"], size=t.TEXT_MD),
                ft.Container(expand=True),
                ft.Row(
                    [
                        ft.Text("Abrir", size=t.TEXT_MD, weight=ft.FontWeight.W_600, color=color),
                        ft.Icon(ft.Icons.ARROW_FORWARD_ROUNDED, size=16, color=color),
                    ],
                    spacing=4,
                ),
            ],
            spacing=t.SPACE_SM,
            expand=True,
        )
        tarjeta = c.card(contenido, width=300, height=230, on_click=lambda e: self.show_eps_form(eps_name))
        tarjeta.ink = True

        def on_hover(e):
            tarjeta.border = ft.border.all(1, color if e.data == "true" else ft.Colors.OUTLINE_VARIANT)
            tarjeta.update()

        tarjeta.on_hover = on_hover
        return tarjeta

    @staticmethod
    def _col(control: ft.Control, md: int = 6) -> ft.Control:
        """Ancho dentro del formulario: media fila (md=6) o fila completa (md=12)."""
        control.col = {"xs": 12, "md": md}
        return control

    def _layout_portal(
        self,
        eps: str,
        secciones: list[ft.Control],
        acciones: list[ft.Control],
        superior: list[ft.Control] | None = None,
    ):
        """Una columna: pasos arriba, configuración (plegable) y progreso a todo el ancho."""
        panel = self._crear_panel(eps)
        campos = ft.ResponsiveRow(secciones, spacing=t.SPACE_2XL, run_spacing=t.SPACE_XL)
        resumen = c.muted("", size=t.TEXT_MD, visible=False)
        toggle = c.ghost_button(
            "Editar", lambda e: self._plegar_formulario(eps, None), icon=ft.Icons.EDIT_OUTLINED, visible=False
        )
        formulario = c.card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.TUNE_ROUNDED, size=20, color=ft.Colors.PRIMARY),
                                    c.title("Configuración", size=t.TEXT_LG),
                                ],
                                spacing=t.SPACE_SM,
                            ),
                            ft.Row([resumen, toggle], spacing=t.SPACE_SM),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    campos,
                    ft.Row(acciones, spacing=t.SPACE_MD, wrap=True),
                ],
                spacing=t.SPACE_XL,
            )
        )
        barra_pasos = c.card(panel.stepper.control, padding=ft.padding.symmetric(horizontal=t.SPACE_XL, vertical=t.SPACE_LG))
        progreso = ft.Container(panel.control, visible=False)
        self._partes[eps] = {"campos": campos, "resumen": resumen, "toggle": toggle, "progreso": progreso}
        return ft.Column(
            [*(superior or []), barra_pasos, formulario, progreso],
            spacing=t.SPACE_LG,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def _resumen_formulario(self, eps: str) -> str:
        if eps == EPS_FAMILIAR:
            usuario, desde, hasta = self.familiar_usuario, self.familiar_fecha_inicio, self.familiar_fecha_fin
        elif eps == EPS_FOMAG:
            usuario, desde, hasta = self.fomag_usuario, self.fomag_fecha_inicio, self.fomag_fecha_fin
        else:
            usuario, desde, hasta = self.nueva_eps_usuario, self.nueva_eps_fecha_inicio, self.nueva_eps_fecha_fin
        d, h = (desde.value or "").strip(), (hasta.value or "").strip()
        periodo = f"{d} a {h}" if d and h else "periodo por defecto"
        return f"{(usuario.value or '').strip() or 'sin usuario'} · {periodo}"

    def _plegar_formulario(self, eps: str, plegar: bool | None) -> None:
        """Pliega (True), despliega (False) o alterna (None) la configuración."""
        partes = self._partes[eps]
        if plegar is None:
            plegar = partes["campos"].visible
        partes["campos"].visible = not plegar
        partes["resumen"].value = self._resumen_formulario(eps)
        partes["resumen"].visible = plegar
        partes["toggle"].visible = True
        partes["toggle"].text = "Editar" if plegar else "Ocultar"
        partes["toggle"].icon = ft.Icons.EDIT_OUTLINED if plegar else ft.Icons.EXPAND_LESS_ROUNDED
        partes["progreso"].visible = True
        try:
            self.page.update()
        except Exception:
            pass

    def _seccion_credenciales(self, campos, remember, forget_btn):
        return c.section(
            "Credenciales",
            [*campos, ft.Row([remember, forget_btn], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)],
            icon=ft.Icons.LOCK_OUTLINE_ROUNDED,
        )

    def build(self):
        """Construye la vista."""
        self._badges_credenciales: dict[str, ft.Container] = {}
        self._partes: dict[str, dict[str, ft.Control]] = {}

        # ---------- Selección ----------
        self.selection_view = ft.Container(
            content=ft.Column(
                [
                    c.title("Elige el portal", size=t.TEXT_XL),
                    c.muted(
                        "Glosaap inicia sesión, descarga los reportes y los deja listos en la carpeta "
                        "de cada EPS.",
                        size=t.TEXT_BASE,
                    ),
                    ft.Container(height=t.SPACE_LG),
                    ft.Row(
                        [
                            self._create_eps_selection_card(EPS_NUEVA),
                            self._create_eps_selection_card(EPS_FOMAG),
                            self._create_eps_selection_card(EPS_FAMILIAR),
                        ],
                        spacing=t.SPACE_XL,
                        wrap=True,
                        run_spacing=t.SPACE_XL,
                    ),
                ],
                spacing=t.SPACE_XS,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=t.SPACE_2XL,
            expand=True,
            visible=True,
        )

        # ---------- Familiar ----------
        self.familiar_nit = c.text_input("NIT de la IPS", "Ej: 830510991")
        self.familiar_usuario = c.text_input("Usuario")
        self.familiar_password = c.text_input("Contraseña", password=True)
        self.familiar_fecha_inicio = c.text_input("Desde", "AAAA/MM/DD", expand=True)
        self.familiar_fecha_fin = c.text_input("Hasta", "AAAA/MM/DD", expand=True)
        self.familiar_remember = c.checkbox("Recordar credenciales")
        self.familiar_forget_btn = c.ghost_button(
            "Olvidar guardadas", self._confirm_forget_familiar, icon=ft.Icons.DELETE_OUTLINE
        )
        self.familiar_btn = c.primary_button(
            "Iniciar descarga", self.download_familiar, icon=ft.Icons.DOWNLOAD_ROUNDED
        )
        self.familiar_form = self._layout_portal(
            EPS_FAMILIAR,
            [
                self._col(self._seccion_credenciales(
                    [self.familiar_nit, self.familiar_usuario, self.familiar_password],
                    self.familiar_remember,
                    self.familiar_forget_btn,
                )),
                self._col(c.section(
                    "Periodo",
                    [ft.Row([self.familiar_fecha_inicio, self.familiar_fecha_fin], spacing=t.SPACE_MD)],
                    icon=ft.Icons.DATE_RANGE_ROUNDED,
                    description="Opcional. Vacío = lo que muestre el portal por defecto.",
                )),
            ],
            [self.familiar_btn],
        )

        # ---------- Fomag ----------
        self.fomag_usuario = c.text_input("Usuario", "usuario@fomag.com")
        self.fomag_password = c.text_input("Contraseña", password=True)
        self.fomag_fecha_inicio = c.text_input("Desde", "AAAA-MM-DD", expand=True)
        self.fomag_fecha_fin = c.text_input("Hasta", "AAAA-MM-DD", expand=True)
        self.fomag_remember = c.checkbox("Recordar credenciales")
        self.fomag_forget_btn = c.ghost_button(
            "Olvidar guardadas", self._confirm_forget_fomag, icon=ft.Icons.DELETE_OUTLINE
        )
        self.fomag_btn = c.primary_button(
            "Iniciar descarga", self.download_fomag, icon=ft.Icons.DOWNLOAD_ROUNDED
        )
        self.fomag_form = self._layout_portal(
            EPS_FOMAG,
            [
                self._col(c.banner(
                    "Sesión persistente",
                    "La primera vez resuelve el CAPTCHA en el navegador; después la sesión queda "
                    "guardada.",
                    "info",
                ), 12),
                self._col(self._seccion_credenciales(
                    [self.fomag_usuario, self.fomag_password], self.fomag_remember, self.fomag_forget_btn
                )),
                self._col(c.section(
                    "Periodo del informe",
                    [ft.Row([self.fomag_fecha_inicio, self.fomag_fecha_fin], spacing=t.SPACE_MD)],
                    icon=ft.Icons.DATE_RANGE_ROUNDED,
                    description="Máx. 14 días por consulta: un rango mayor se descarga en tramos. "
                    "Vacío = últimos 14 días.",
                )),
            ],
            [self.fomag_btn],
        )

        # ---------- Nueva EPS ----------
        self.nueva_eps_usuario = c.text_input("Usuario", "Ej: laconcepcion2")
        self.nueva_eps_password = c.text_input("Contraseña", password=True)
        self.nueva_eps_report_type = c.dropdown(
            "Tipo de reporte",
            [
                ("ambos", "Glosas por servicio + Radicación (recomendado)"),
                ("glosas_servicio", "Glosas por servicio (ítem)"),
                ("glosas_encabezado", "Glosas por factura (encabezado)"),
                ("radicacion", "Radicación — detalle de facturas"),
                ("devoluciones", "Devoluciones por prestador"),
            ],
            value="ambos",
            expand=True,
        )
        self.nueva_eps_fecha_inicio = c.text_input("Desde (radicación)", "AAAA-MM-DD", expand=True)
        self.nueva_eps_fecha_fin = c.text_input("Hasta (radicación)", "AAAA-MM-DD", expand=True)
        self.nueva_eps_unificar = c.checkbox(
            "Unificar y generar Objeciones (intermedio para revisión)", value=True
        )
        self.nueva_eps_remember = c.checkbox("Recordar credenciales")
        self.nueva_eps_forget_btn = c.ghost_button(
            "Olvidar guardadas", self._confirm_forget_nueva_eps, icon=ft.Icons.DELETE_OUTLINE
        )
        self.nueva_eps_btn = c.primary_button(
            "Iniciar descarga", self.download_nueva_eps, icon=ft.Icons.DOWNLOAD_ROUNDED
        )
        self.nueva_eps_continuar_btn = c.secondary_button(
            "Continuar proceso (Objeciones)",
            self.continuar_nueva_eps,
            icon=ft.Icons.PLAY_ARROW_ROUNDED,
            tooltip="Después de corregir y cerrar el Intermedio_NUEVA_EPS, genera las Objeciones",
        )
        self.nueva_eps_pendiente = ft.Container(visible=False)
        self.nueva_eps_form = self._layout_portal(
            EPS_NUEVA,
            [
                self._col(self._seccion_credenciales(
                    [self.nueva_eps_usuario, self.nueva_eps_password],
                    self.nueva_eps_remember,
                    self.nueva_eps_forget_btn,
                )),
                self._col(c.section(
                    "Reporte y periodo",
                    [
                        ft.Row([self.nueva_eps_report_type]),
                        ft.Row(
                            [self.nueva_eps_fecha_inicio, self.nueva_eps_fecha_fin], spacing=t.SPACE_MD
                        ),
                    ],
                    icon=ft.Icons.DATE_RANGE_ROUNDED,
                    description="SABI consulta mes a mes (máx. 31 días); varios meses se descargan "
                    "por tramos. Vacío = mes actual.",
                )),
                self._col(self.nueva_eps_unificar, 12),
            ],
            [self.nueva_eps_btn, self.nueva_eps_continuar_btn],
            superior=[self.nueva_eps_pendiente],
        )

        # ---------- Formulario (portal elegido) ----------
        self.form_title = c.title("", size=t.TEXT_XL)
        self.form_body = ft.Container(expand=True)
        self.form_view = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            c.ghost_button(
                                "Portales", lambda e: self.show_selection(), icon=ft.Icons.ARROW_BACK_ROUNDED
                            ),
                            ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, size=16, color=ft.Colors.OUTLINE),
                            self.form_title,
                        ],
                        spacing=t.SPACE_XS,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self.form_body,
                ],
                spacing=t.SPACE_LG,
                expand=True,
            ),
            padding=ft.padding.only(left=t.SPACE_XL, right=t.SPACE_XL, top=t.SPACE_MD, bottom=t.SPACE_XL),
            expand=True,
            visible=False,
        )

        header = c.page_header(
            "Descarga Web",
            "Automatiza la descarga de glosas desde los portales de las EPS",
            on_back=self.on_back,
            back_tooltip="Volver al Dashboard",
            actions=[
                ft.IconButton(
                    icon=ft.Icons.HELP_OUTLINE_ROUNDED,
                    tooltip="Ayuda de esta vista",
                    icon_size=20,
                    on_click=lambda e: self.on_guide() if self.on_guide else None,
                )
            ],
        )

        self.container = ft.Container(
            content=ft.Column(
                [header, ft.Stack([self.selection_view, self.form_view], expand=True)],
                spacing=0,
                expand=True,
            ),
            expand=True,
            bgcolor=t.PAGE_BG,
            visible=False,
        )
        return self.container

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def _refrescar_badges_credenciales(self) -> None:
        for eps, holder in self._badges_credenciales.items():
            try:
                guardadas = bool(self.credential_manager.load_credentials(PORTALES[eps]["servicio"]))
            except Exception:
                guardadas = False
            holder.content = (
                c.badge("Credenciales guardadas", "success", ft.Icons.KEY_ROUNDED) if guardadas else None
            )

    def show_selection(self):
        """Muestra la pantalla de selección de portal."""
        self._refrescar_badges_credenciales()
        self.selection_view.visible = True
        self.form_view.visible = False
        self.selected_eps = None
        self.page.update()

    def show_eps_form(self, eps_name):
        """Muestra el formulario del portal elegido."""
        self.selected_eps = eps_name
        self.selection_view.visible = False
        self.form_view.visible = True
        self.form_title.value = eps_name
        if eps_name == EPS_FAMILIAR:
            self._load_familiar_credentials()
            self.form_body.content = self.familiar_form
        elif eps_name == EPS_NUEVA:
            self._load_nueva_eps_credentials()
            self.form_body.content = self.nueva_eps_form
            self._buscar_pendiente_nueva_eps()
        else:
            self._load_fomag_credentials()
            self.form_body.content = self.fomag_form
        self.page.update()

    def _load_familiar_credentials(self):
        creds = self.credential_manager.load_credentials("familiar")
        if creds:
            self.familiar_nit.value = creds.get("nit", "")
            self.familiar_usuario.value = creds.get("username", "")
            self.familiar_password.value = creds.get("password", "")
            self.familiar_remember.value = True

    def _load_fomag_credentials(self):
        creds = self.credential_manager.load_credentials("fomag")
        if creds:
            self.fomag_usuario.value = creds.get("username", "")
            self.fomag_password.value = creds.get("password", "")
            self.fomag_remember.value = True

    def _load_nueva_eps_credentials(self):
        creds = self.credential_manager.load_credentials("nueva_eps")
        if creds:
            self.nueva_eps_usuario.value = creds.get("username", "")
            self.nueva_eps_password.value = creds.get("password", "")
            self.nueva_eps_remember.value = True

    def _confirm_forget(self, eps: str, usuario_field, status_fn):
        username = (usuario_field.value or "").strip()
        detail = f" (usuario '{username}')" if username else ""
        servicio = PORTALES[eps]["servicio"]

        def do_delete(ev):
            self._forget_credentials(servicio, status_fn)
            self._refrescar_badges_credenciales()

        AlertDialog.show_confirm(
            self.page,
            title="Olvidar credenciales",
            message=(
                f"¿Eliminar las credenciales guardadas de {eps}{detail}?\n\n"
                "Tendrás que escribirlas de nuevo la próxima vez."
            ),
            confirm_text="Eliminar",
            cancel_text="Cancelar",
            on_confirm=do_delete,
        )

    def _confirm_forget_nueva_eps(self, e):
        self._confirm_forget(EPS_NUEVA, self.nueva_eps_usuario, self.update_nueva_eps_status)

    def _confirm_forget_familiar(self, e):
        self._confirm_forget(EPS_FAMILIAR, self.familiar_usuario, self.update_familiar_status)

    def _confirm_forget_fomag(self, e):
        self._confirm_forget(EPS_FOMAG, self.fomag_usuario, self.update_fomag_status)

    def _forget_credentials(self, service, status_fn):
        """Elimina credenciales guardadas (lógica de borrado sin cambios)."""
        if self.credential_manager.delete_credentials(service):
            status_fn("Credenciales eliminadas. Escribe las nuevas para guardar.")
            c.toast(self.page, "Credenciales eliminadas", "success")
        else:
            status_fn("No se pudieron eliminar las credenciales.")

    def show(self):
        self.container.visible = True
        self.show_selection()
        self.page.update()

    def hide(self):
        self.container.visible = False
        self.page.update()

    # ------------------------------------------------------------------
    # Progreso
    # ------------------------------------------------------------------
    def _log(self, eps: str, message: str) -> None:
        """Agrega un mensaje al registro del portal y avanza el paso si aplica."""
        panel = self.paneles[eps]
        texto, nivel, paso = clasificar_mensaje(message)
        actual = panel.stepper.current()
        if paso and paso in panel.stepper.keys:
            orden = panel.stepper.keys
            if actual is None or orden.index(paso) > orden.index(actual):
                panel.stepper.set(paso, c.STEP_ACTIVE)
            m = _TRAMO.search(str(message or ""))
            if paso == "descarga" and m:
                panel.stepper.set("descarga", c.STEP_ACTIVE, f"Tramo {m.group(1)} de {m.group(2)}")
        panel.log(texto, nivel)
        self.page.update()

    def _paso(self, eps: str, key: str, state: str, detail: str | None = None) -> None:
        self.paneles[eps].stepper.set(key, state, detail)

    def _iniciar(self, eps: str, primer_mensaje: str) -> None:
        panel = self.paneles[eps]
        self._plegar_formulario(eps, True)
        panel.start()
        panel.stepper.set("login", c.STEP_ACTIVE)
        panel.log(primer_mensaje)
        self.page.update()

    def _terminar(self, eps: str, ok: bool, mensaje: str, estado_ok: str = "Completado") -> None:
        panel = self.paneles[eps]
        actual = panel.stepper.current()
        if ok:
            ultimo = panel.stepper.keys[-1]
            panel.stepper.set(ultimo, c.STEP_DONE)
            panel.set_status(estado_ok, "success")
            panel.log(mensaje, "success")
        else:
            if actual:
                panel.stepper.set(actual, c.STEP_ERROR)
            panel.set_status("Con error", "error")
            panel.log(mensaje, "error")
        self.page.update()

    def update_familiar_status(self, message):
        self._log(EPS_FAMILIAR, message)

    def update_fomag_status(self, message):
        self._log(EPS_FOMAG, message)

    def update_nueva_eps_status(self, message):
        self._log(EPS_NUEVA, message)

    # ------------------------------------------------------------------
    # Familiar
    # ------------------------------------------------------------------
    def download_familiar(self, e):
        """Descarga desde Familiar de Colombia."""
        if not all([self.familiar_nit.value, self.familiar_usuario.value, self.familiar_password.value]):
            c.toast(self.page, "Completa NIT, usuario y contraseña", "warning")
            return

        if self.familiar_remember.value:
            self.credential_manager.save_credentials(
                "familiar",
                self.familiar_usuario.value,
                self.familiar_password.value,
                nit=self.familiar_nit.value,
            )

        self.familiar_btn.disabled = True
        self._iniciar(EPS_FAMILIAR, "Iniciando descarga...")

        def worker():
            t_start = datetime.now(UTC)
            files_count = 0
            is_success = False
            err_msg = None
            try:
                from app.service.web_scraper import FamiliarScraper

                scraper = FamiliarScraper(download_dir=FAMILIAR_DIR, progress_callback=self.update_familiar_status)
                result = scraper.login_and_download(
                    nit=self.familiar_nit.value,
                    usuario=self.familiar_usuario.value,
                    contraseña=self.familiar_password.value,
                    fecha_inicio=self.familiar_fecha_inicio.value or None,
                    fecha_fin=self.familiar_fecha_fin.value or None,
                )
                is_success = bool(result.get("success", False))
                files_count = result.get("files", 0) if is_success else 0
                if is_success:
                    self.paneles[EPS_FAMILIAR].add_result(FAMILIAR_DIR, f"{files_count} archivo(s)")
                self._terminar(EPS_FAMILIAR, is_success, str(result.get("message", "")))
            except Exception as ex:
                err_msg = str(ex)
                self._terminar(EPS_FAMILIAR, False, f"Error: {ex}")
            finally:
                self._registrar_metricas("DESCARGA_FAMILIAR", t_start, files_count, is_success, err_msg)
                self.familiar_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Fomag
    # ------------------------------------------------------------------
    def download_fomag(self, e):
        """Descarga desde Fomag (Horus)."""
        if not all([self.fomag_usuario.value, self.fomag_password.value]):
            c.toast(self.page, "Completa usuario y contraseña", "warning")
            return

        fecha_desde = (self.fomag_fecha_inicio.value or "").strip() or None
        fecha_hasta = (self.fomag_fecha_fin.value or "").strip() or None
        if bool(fecha_desde) != bool(fecha_hasta):
            c.toast(self.page, "Indica ambas fechas (Desde y Hasta) o ninguna", "warning")
            return
        if fecha_desde and fecha_hasta:
            try:
                from app.service.web_scraper.fomag_scraper import dividir_rango_fechas, parse_fecha

                dividir_rango_fechas(parse_fecha(fecha_desde), parse_fecha(fecha_hasta))
            except ValueError as ve:
                c.toast(self.page, str(ve), "warning")
                return

        if self.fomag_remember.value:
            self.credential_manager.save_credentials(
                "fomag", self.fomag_usuario.value, self.fomag_password.value
            )

        self.fomag_btn.disabled = True
        self._iniciar(EPS_FOMAG, "Abriendo navegador con sesión persistente...")

        def worker():
            t_start = datetime.now(UTC)
            files_count = 0
            is_success = False
            err_msg = None
            try:
                from app.service.web_scraper import FomagScraper

                download_dir = FOMAG_DIR_RED
                try:
                    os.makedirs(download_dir, exist_ok=True)
                except Exception:
                    download_dir = FOMAG_DIR_LOCAL
                    os.makedirs(download_dir, exist_ok=True)
                    self.update_fomag_status(f"Sin acceso a red, guardando en: {download_dir}")

                scraper = FomagScraper(download_dir=download_dir, progress_callback=self.update_fomag_status)
                result = scraper.login_and_download(
                    usuario=self.fomag_usuario.value,
                    contraseña=self.fomag_password.value,
                    fecha_desde=fecha_desde,
                    fecha_hasta=fecha_hasta,
                )
                is_success = bool(result.get("success", False))
                files_count = result.get("total_archivos", 0) or result.get("files", 0) or (
                    1 if is_success else 0
                )
                if is_success:
                    self.paneles[EPS_FOMAG].add_result(download_dir, f"{files_count} archivo(s)")
                    if result.get("fallidos"):
                        self.paneles[EPS_FOMAG].add_notice(
                            c.banner(
                                "Tramos sin descarga",
                                ", ".join(map(str, result["fallidos"])),
                                "warning",
                            )
                        )
                self._terminar(EPS_FOMAG, is_success, str(result.get("message", "")))
            except Exception as ex:
                err_msg = str(ex)
                self._terminar(EPS_FOMAG, False, f"Error: {ex}")
            finally:
                self._registrar_metricas("DESCARGA_FOMAG", t_start, files_count, is_success, err_msg)
                self.fomag_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Nueva EPS
    # ------------------------------------------------------------------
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
        avisos = WebDownloadView._avisos_pendientes(proc)
        pendientes_txt = (
            " | Pendientes: " + "; ".join(avisos) + " (ver Pendientes_NUEVA_EPS)" if avisos else ""
        )
        return f"Generados: {names}{pendientes_txt}"

    @staticmethod
    def _avisos_pendientes(proc) -> list[str]:
        pend = proc.resumen_pendientes()
        avisos = []
        if pend["sin_homologar"]:
            avisos.append(
                f"{pend['codigos_servicio_sin_homologar']} código(s) de servicio sin homologar "
                f"({pend['sin_homologar']} filas, {pend['sin_codigo_dgh']} sin SLNSERPRO)"
            )
        if pend["revisar"]:
            avisos.append(f"{pend['revisar']} fila(s) con CRNCONOBJ = REVISAR")
        return avisos

    def _mostrar_objeciones(self, proc, saved) -> None:
        """Paso final: archivos generados + aviso de pendientes + abrir carpeta."""
        panel = self.paneles[EPS_NUEVA]
        notas = {"Objeciones_NUEVA_EPS_": "Para cargar en DGH", "Pendientes_NUEVA_EPS_": "Revisar a mano",
                 "NUEVA_EPS_consolidado_": "Consolidado y validación"}
        for path in saved:
            nombre = os.path.basename(path)
            nota = next((v for k, v in notas.items() if nombre.startswith(k)), None)
            panel.add_result(path, nota, "warning" if nombre.startswith("Pendientes_") else "success")
        avisos = self._avisos_pendientes(proc)
        if avisos:
            panel.add_notice(c.banner("Pendientes para revisar", "; ".join(avisos), "warning"))
        self._paso(EPS_NUEVA, "objeciones", c.STEP_DONE, f"{len(saved)} archivo(s)")
        self._terminar(EPS_NUEVA, True, "Objeciones generadas", "Objeciones listas")
        self.nueva_eps_pendiente.visible = False
        self._mostrar_nueva_eps(self._carpeta_objeciones_de(saved), es_carpeta=True)

    def _mostrar_pausa(self, res: dict) -> None:
        """Paso 1 listo: intermedio esperando revisión."""
        panel = self.paneles[EPS_NUEVA]
        detalle = f"{res['facturas_revisar']} factura(s) · {res['filas_revisar']} filas"
        self._paso(EPS_NUEVA, "validar", c.STEP_DONE, f"{res['facturas_conciliadas']} conciliada(s)")
        self._paso(EPS_NUEVA, "intermedio", c.STEP_WAITING, detalle)
        panel.add_result(res["intermedio_path"], "Corrige, guarda y ciérralo", "warning")
        panel.add_notice(
            c.banner(
                "Esperando tu revisión",
                f"{detalle} para revisar. Corrige el intermedio, guárdalo, ciérralo y pulsa "
                "'Continuar proceso'.",
                "warning",
                [c.primary_button("Continuar proceso", self.continuar_nueva_eps, icon=ft.Icons.PLAY_ARROW_ROUNDED)],
            )
        )
        panel.set_status("Esperando revisión", "warning")
        panel.log(f"Paso 1 listo: {detalle}; {res['facturas_conciliadas']} conciliada(s) apartadas", "warning")
        self.page.update()

    def _buscar_pendiente_nueva_eps(self) -> None:
        """Si hay un intermedio sin completar, lo avisa arriba del formulario."""

        def worker():
            try:
                from app.service.processors.nueva_eps_processor import (
                    _leer_estado,
                    buscar_estado_pendiente,
                )

                for carpeta in (NUEVA_EPS_DIR_RED, NUEVA_EPS_DIR_LOCAL):
                    if not os.path.isdir(carpeta):
                        continue
                    estado_path = buscar_estado_pendiente(carpeta)
                    if not estado_path:
                        continue
                    estado = _leer_estado(estado_path)
                    intermedio = estado.get("intermedio")
                    intermedio_path = (
                        os.path.join(os.path.dirname(estado_path), os.path.basename(intermedio))
                        if intermedio
                        else None
                    )
                    creado = str(estado.get("creado", ""))[:16].replace("T", " ")
                    acciones = [c.primary_button("Continuar", self.continuar_nueva_eps)]
                    if intermedio_path:
                        acciones.insert(
                            0, c.secondary_button("Abrir", lambda e, p=intermedio_path: self._abrir_archivo(p))
                        )
                    self.nueva_eps_pendiente.content = c.banner(
                        "Tienes un intermedio pendiente",
                        f"Creado el {creado}. Cuando termines de revisarlo, continúa el proceso.",
                        "warning",
                        acciones,
                    )
                    self.nueva_eps_pendiente.visible = True
                    self.page.update()
                    return
                self.nueva_eps_pendiente.visible = False
                self.page.update()
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def continuar_nueva_eps(self, e):
        """Paso 2: toma el intermedio corregido y genera Objeciones."""
        self.nueva_eps_continuar_btn.disabled = True
        self.nueva_eps_btn.disabled = True
        panel = self.paneles[EPS_NUEVA]
        self._plegar_formulario(EPS_NUEVA, True)
        panel.clear_notices()
        panel.set_status("En curso", "info")
        self._paso(EPS_NUEVA, "intermedio", c.STEP_ACTIVE, "Leyendo el intermedio corregido")
        panel.log("Buscando el archivo intermedio pendiente...")
        self.page.update()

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
                    self._paso(EPS_NUEVA, "intermedio", c.STEP_PENDING, "")
                    panel.set_status("Sin pendientes", "neutral")
                    panel.log("No hay ningún intermedio pendiente. Primero usa 'Iniciar descarga'.", "warning")
                    c.toast(self.page, "No hay ningún intermedio pendiente", "warning")
                    return
                self._paso(EPS_NUEVA, "intermedio", c.STEP_DONE, "Revisado")
                self._paso(EPS_NUEVA, "objeciones", c.STEP_ACTIVE, "Homologando y cruzando SQL")
                panel.log("Leyendo el intermedio corregido, cruzando SQL y generando Objeciones...")
                self.page.update()
                proc = NuevaEpsProcessor()
                try:
                    saved = proc.completar_objeciones(estado_path)
                except IntermedioBloqueadoError as err:
                    self._paso(EPS_NUEVA, "objeciones", c.STEP_PENDING, "")
                    self._paso(EPS_NUEVA, "intermedio", c.STEP_WAITING, "El archivo sigue abierto")
                    panel.set_status("Cierra el intermedio", "warning")
                    panel.log(str(err), "warning")
                    c.toast(self.page, "Cierra el archivo intermedio y vuelve a intentar", "warning")
                    return
                except IntermedioInvalidoError as err:
                    self._terminar(EPS_NUEVA, False, str(err))
                    return
                self._mostrar_objeciones(proc, saved)
            except Exception as ex:
                self._terminar(EPS_NUEVA, False, f"Error: {ex}")
            finally:
                self.nueva_eps_continuar_btn.disabled = False
                self.nueva_eps_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    def download_nueva_eps(self, e):
        """Descarga reportes de Nueva EPS (SABI) y arma el intermedio / Objeciones."""
        if not all([self.nueva_eps_usuario.value, self.nueva_eps_password.value]):
            c.toast(self.page, "Completa usuario y contraseña", "warning")
            return

        fecha_desde = (self.nueva_eps_fecha_inicio.value or "").strip() or None
        fecha_hasta = (self.nueva_eps_fecha_fin.value or "").strip() or None
        if bool(fecha_desde) != bool(fecha_hasta):
            c.toast(self.page, "Indica ambas fechas (Desde y Hasta) o ninguna", "warning")
            return
        if fecha_desde and fecha_hasta:
            try:
                from app.service.web_scraper.fomag_scraper import parse_fecha
                from app.service.web_scraper.nueva_eps_scraper import dividir_rango_por_mes

                dividir_rango_por_mes(parse_fecha(fecha_desde), parse_fecha(fecha_hasta))
            except ValueError as ve:
                c.toast(self.page, str(ve), "warning")
                return

        if self.nueva_eps_remember.value:
            self.credential_manager.save_credentials(
                "nueva_eps", self.nueva_eps_usuario.value, self.nueva_eps_password.value
            )

        self.nueva_eps_btn.disabled = True
        self._iniciar(EPS_NUEVA, "Iniciando sesión en Nueva EPS (VCO)...")

        report_type = self.nueva_eps_report_type.value or "ambos"
        unificar = bool(self.nueva_eps_unificar.value)

        def worker():
            t_start = datetime.now(UTC)
            files_count = 0
            is_success = False
            err_msg = None
            panel = self.paneles[EPS_NUEVA]
            try:
                from app.service.web_scraper import NuevaEpsScraper

                download_dir = NUEVA_EPS_DIR_RED
                try:
                    os.makedirs(download_dir, exist_ok=True)
                except Exception:
                    download_dir = NUEVA_EPS_DIR_LOCAL
                    os.makedirs(download_dir, exist_ok=True)
                    self.update_nueva_eps_status(f"Sin acceso a red, guardando en: {download_dir}")

                scraper = NuevaEpsScraper(download_dir=download_dir, progress_callback=self.update_nueva_eps_status)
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
                if not is_success:
                    self._terminar(EPS_NUEVA, False, str(result.get("message", "")))
                    return
                self._paso(EPS_NUEVA, "descarga", c.STEP_DONE, f"{files_count} archivo(s)")
                panel.log(str(result.get("message", "")), "success")
                if unificar and unified_files:
                    self._paso(EPS_NUEVA, "unificar", c.STEP_DONE, f"{len(unified_files)} archivo(s)")
                if not (unificar and unified_files.get("glosas_servicio")):
                    panel.add_result(download_dir, f"{files_count} archivo(s) descargado(s)")
                    self._terminar(EPS_NUEVA, True, "Descarga completada", "Descarga lista")
                    return

                self._paso(EPS_NUEVA, "validar", c.STEP_ACTIVE, "Conciliando contra la radicación")
                panel.log("Validando facturas y cruzando SQL...")
                self.page.update()
                from app.service.processors import NuevaEpsProcessor

                proc = NuevaEpsProcessor()
                input_list = [
                    p for k in ("glosas_servicio", "radicacion") for p in [unified_files.get(k)] if p
                ]
                # Paso 1: las facturas no conciliadas van al intermedio y se para.
                res = proc.preparar_revision(input_list, download_dir)
                if res["pausado"]:
                    self._mostrar_pausa(res)
                    # Se abre el intermedio en Excel para que Dayana lo revise.
                    self._mostrar_nueva_eps(res["intermedio_path"])
                else:
                    self._paso(EPS_NUEVA, "validar", c.STEP_DONE, "Todo conciliado")
                    self._paso(EPS_NUEVA, "intermedio", c.STEP_DONE, "Nada que revisar")
                    self._paso(EPS_NUEVA, "objeciones", c.STEP_ACTIVE, "Generando")
                    saved = proc.completar_objeciones(res["estado_path"])
                    self._mostrar_objeciones(proc, saved)
            except Exception as ex:
                err_msg = str(ex)
                self._terminar(EPS_NUEVA, False, f"Error: {err_msg}")
            finally:
                self._registrar_metricas("DESCARGA_NUEVA_EPS_SABI", t_start, files_count, is_success, err_msg)
                self.nueva_eps_btn.disabled = False
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    @staticmethod
    def _registrar_metricas(fase, t_start, files_count, is_success, err_msg) -> None:
        t_end = datetime.now(UTC)
        try:
            from app.service.glosapp_api_client import api_client

            api_client.registrar_metricas({
                "modulo": "DESCARGA_WEB",
                "fase_operacion": fase,
                "fecha_inicio": t_start.isoformat(),
                "fecha_fin": t_end.isoformat(),
                "duracion_segundos": (t_end - t_start).total_seconds(),
                "cantidad_items": files_count,
                "fue_exitosa": is_success,
                "mensaje_error": err_msg,
            })
        except Exception:
            pass

    # Solo para scripts/preview_ui.py (revisión visual con datos de ejemplo).
    def _demo_progreso(self, clave: str) -> None:
        eps = {"fomag": EPS_FOMAG, "familiar": EPS_FAMILIAR}.get(clave, EPS_NUEVA)
        self._iniciar(eps, "Abriendo navegador con sesión persistente...")
        for msg in ("[OK] Sesion activa - No se requiere CAPTCHA",
                    "[INFO] Rango 01/12/2026 - 23/12/2026: 2 tramo(s)",
                    "[TRAMO 1/2] Descargando 01/12-14/12...",
                    "[OK] TRAMO 1/2: informe_prestador_1.xlsx",
                    "[TRAMO 2/2] Descargando 15/12-23/12..."):
            self._log(eps, msg)

    def _demo_nueva_eps_pausa(self) -> None:
        self._iniciar(EPS_NUEVA, "Iniciando sesión en Nueva EPS (VCO)...")
        for msg in ("Abriendo portal Nueva EPS (VCO)...", "Ingresando a Recursos Externos -> SABI...",
                    "Descargado (GS): glosas_servicio_2026-12.csv",
                    "Descargado (RAD): reporte_radicacion_2026-12.csv"):
            self._log(EPS_NUEVA, msg)
        self._paso(EPS_NUEVA, "descarga", c.STEP_DONE, "2 archivo(s)")
        self._paso(EPS_NUEVA, "unificar", c.STEP_DONE, "2 archivo(s)")
        self._mostrar_pausa({
            "intermedio_path": os.path.join(NUEVA_EPS_DIR_RED, "OBJECIONES",
                                            "Intermedio_NUEVA_EPS_20261223_101500.xlsx"),
            "facturas_revisar": 12, "filas_revisar": 31, "facturas_conciliadas": 140,
        })
