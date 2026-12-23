"""Componentes comunes de la UI de Glosaap (Flet).

Todas las pantallas nuevas se arman con estas piezas para que se vean
iguales: encabezado, tarjetas, secciones, botones, campos, badges,
banners, stepper y panel de progreso.
"""
from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any

import flet as ft

from app.ui.design import tokens as t

# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------


def title(text: str, size: int = t.TEXT_XL, **kw: Any) -> ft.Text:
    return ft.Text(text, size=size, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE, **kw)


def muted(text: str, size: int = t.TEXT_MD, **kw: Any) -> ft.Text:
    return ft.Text(text, size=size, color=ft.Colors.ON_SURFACE_VARIANT, **kw)


# ---------------------------------------------------------------------------
# Contenedores
# ---------------------------------------------------------------------------


def card(
    content: ft.Control,
    padding: int = t.SPACE_XL,
    expand: bool | int = False,
    width: int | None = None,
    on_click: Callable | None = None,
    **kw: Any,
) -> ft.Container:
    """Tarjeta blanca (o superficie en oscuro) con borde suave."""
    return ft.Container(
        content=content,
        padding=padding,
        bgcolor=ft.Colors.SURFACE,
        border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
        border_radius=t.RADIUS_LG,
        shadow=t.shadow_sm(),
        expand=expand,
        width=width,
        on_click=on_click,
        **kw,
    )


def section(
    heading: str,
    controls: Sequence[ft.Control],
    icon: str | None = None,
    description: str | None = None,
    spacing: int = t.SPACE_MD,
) -> ft.Column:
    """Bloque con título pequeño + controles (dentro de una tarjeta)."""
    cabecera: list[ft.Control] = []
    if icon:
        cabecera.append(ft.Icon(icon, size=18, color=ft.Colors.PRIMARY))
    cabecera.append(
        ft.Text(heading, size=t.TEXT_BASE, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)
    )
    filas: list[ft.Control] = [ft.Row(cabecera, spacing=t.SPACE_SM)]
    if description:
        filas.append(muted(description, size=t.TEXT_SM))
    filas.extend(controls)
    return ft.Column(filas, spacing=spacing)


def divider() -> ft.Divider:
    return ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT)


def page_header(
    heading: str,
    subtitle: str | None = None,
    on_back: Callable | None = None,
    actions: Sequence[ft.Control] = (),
    back_tooltip: str = "Volver",
) -> ft.Container:
    """Barra superior de una pantalla: volver + título + subtítulo + acciones."""
    izquierda: list[ft.Control] = []
    if on_back:
        izquierda.append(
            ft.IconButton(
                icon=ft.Icons.ARROW_BACK_ROUNDED,
                icon_size=20,
                tooltip=back_tooltip,
                on_click=lambda e: on_back(),
            )
        )
    textos: list[ft.Control] = [title(heading, size=t.TEXT_XL)]
    if subtitle:
        textos.append(muted(subtitle, size=t.TEXT_MD))
    izquierda.append(ft.Column(textos, spacing=2, tight=True))
    return ft.Container(
        content=ft.Row(
            [ft.Row(izquierda, spacing=t.SPACE_SM), ft.Row(list(actions), spacing=t.SPACE_SM)],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.padding.symmetric(horizontal=t.SPACE_XL, vertical=t.SPACE_LG),
        bgcolor=ft.Colors.SURFACE,
        border=ft.border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )


# ---------------------------------------------------------------------------
# Botones y campos
# ---------------------------------------------------------------------------


def _button_style() -> ft.ButtonStyle:
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=t.RADIUS_MD),
        padding=ft.padding.symmetric(horizontal=t.SPACE_LG + 4, vertical=t.SPACE_MD),
        text_style=ft.TextStyle(size=t.TEXT_BASE, weight=ft.FontWeight.W_600),
    )


def primary_button(
    text: str, on_click: Callable | None = None, icon: str | None = None, **kw: Any
) -> ft.FilledButton:
    kw.setdefault("height", t.CONTROL_HEIGHT)
    return ft.FilledButton(text, icon=icon, on_click=on_click, style=_button_style(), **kw)


def secondary_button(
    text: str, on_click: Callable | None = None, icon: str | None = None, **kw: Any
) -> ft.OutlinedButton:
    kw.setdefault("height", t.CONTROL_HEIGHT)
    return ft.OutlinedButton(text, icon=icon, on_click=on_click, style=_button_style(), **kw)


def ghost_button(
    text: str, on_click: Callable | None = None, icon: str | None = None, **kw: Any
) -> ft.TextButton:
    style = ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=t.RADIUS_MD),
        color=ft.Colors.ON_SURFACE_VARIANT,
        text_style=ft.TextStyle(size=t.TEXT_MD),
    )
    return ft.TextButton(text, icon=icon, on_click=on_click, style=style, **kw)


def text_input(
    label: str,
    hint: str | None = None,
    password: bool = False,
    helper: str | None = None,
    expand: bool | int = False,
    width: int | None = None,
    prefix_icon: str | None = None,
    **kw: Any,
) -> ft.TextField:
    return ft.TextField(
        label=label,
        hint_text=hint,
        helper_text=helper,
        password=password,
        can_reveal_password=password,
        prefix_icon=prefix_icon,
        border_radius=t.RADIUS_MD,
        border_color=ft.Colors.OUTLINE_VARIANT,
        focused_border_color=ft.Colors.PRIMARY,
        text_size=t.TEXT_BASE,
        label_style=ft.TextStyle(size=t.TEXT_MD, color=ft.Colors.ON_SURFACE_VARIANT),
        content_padding=ft.padding.symmetric(horizontal=t.SPACE_MD, vertical=t.SPACE_MD),
        dense=True,
        expand=expand,
        width=width,
        **kw,
    )


def dropdown(label: str, options: Sequence[tuple[str, str]], value: str | None = None, **kw: Any):
    return ft.Dropdown(
        label=label,
        value=value,
        options=[ft.dropdown.Option(k, txt) for k, txt in options],
        border_radius=t.RADIUS_MD,
        border_color=ft.Colors.OUTLINE_VARIANT,
        focused_border_color=ft.Colors.PRIMARY,
        text_size=t.TEXT_BASE,
        label_style=ft.TextStyle(size=t.TEXT_MD, color=ft.Colors.ON_SURFACE_VARIANT),
        dense=True,
        **kw,
    )


def checkbox(label: str, value: bool = False, **kw: Any) -> ft.Checkbox:
    return ft.Checkbox(
        label=label,
        value=value,
        label_style=ft.TextStyle(size=t.TEXT_MD, color=ft.Colors.ON_SURFACE),
        **kw,
    )


# ---------------------------------------------------------------------------
# Estados
# ---------------------------------------------------------------------------


def badge(text: str, kind: str = "neutral", icon: str | None = None) -> ft.Container:
    color = t.status_color(kind)
    fila: list[ft.Control] = []
    if icon:
        fila.append(ft.Icon(icon, size=12, color=color))
    fila.append(ft.Text(text, size=t.TEXT_XS, weight=ft.FontWeight.W_600, color=color))
    return ft.Container(
        content=ft.Row(fila, spacing=4, tight=True),
        padding=ft.padding.symmetric(horizontal=t.SPACE_SM, vertical=3),
        bgcolor=t.tint(color, 0.12),
        border_radius=999,
    )


def banner(
    heading: str,
    message: str | None = None,
    kind: str = "info",
    actions: Sequence[ft.Control] = (),
    on_close: Callable | None = None,
    visible: bool = True,
) -> ft.Container:
    """Aviso en línea (no modal) con ícono, texto y acciones."""
    color = t.status_color(kind)
    textos: list[ft.Control] = [
        ft.Text(heading, size=t.TEXT_BASE, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)
    ]
    if message:
        textos.append(ft.Text(message, size=t.TEXT_MD, color=ft.Colors.ON_SURFACE_VARIANT))
    derecha: list[ft.Control] = list(actions)
    if on_close:
        derecha.append(
            ft.IconButton(
                icon=ft.Icons.CLOSE_ROUNDED, icon_size=18, tooltip="Cerrar", on_click=lambda e: on_close()
            )
        )
    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(t.status_icon(kind), color=color, size=22),
                ft.Column(textos, spacing=2, expand=True, tight=True),
                ft.Row(derecha, spacing=t.SPACE_XS, tight=True),
            ],
            spacing=t.SPACE_MD,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.padding.symmetric(horizontal=t.SPACE_LG, vertical=t.SPACE_MD),
        bgcolor=t.tint(color, 0.08),
        border=ft.border.all(1, t.tint(color, 0.35)),
        border_radius=t.RADIUS_MD,
        visible=visible,
    )


def toast(page: ft.Page, message: str, kind: str = "info") -> None:
    """Notificación breve abajo (SnackBar)."""
    color = t.status_color(kind)
    snack = ft.SnackBar(
        content=ft.Row(
            [
                ft.Icon(t.status_icon(kind), color=color, size=18),
                ft.Text(message, size=t.TEXT_MD, color=ft.Colors.ON_SURFACE),
            ],
            spacing=t.SPACE_SM,
        ),
        bgcolor=ft.Colors.SURFACE,
        behavior=ft.SnackBarBehavior.FLOATING,
        shape=ft.RoundedRectangleBorder(radius=t.RADIUS_MD),
        width=420,
        duration=3500,
    )
    try:
        page.open(snack)
    except Exception:
        page.overlay.append(snack)
        snack.open = True
        page.update()


# ---------------------------------------------------------------------------
# Stepper
# ---------------------------------------------------------------------------

STEP_PENDING = "pending"
STEP_ACTIVE = "active"
STEP_DONE = "done"
STEP_ERROR = "error"
STEP_WAITING = "waiting"

_STEP_LOOK = {
    STEP_PENDING: (ft.Icons.RADIO_BUTTON_UNCHECKED, "neutral"),
    STEP_ACTIVE: (ft.Icons.AUTORENEW_ROUNDED, "info"),
    STEP_DONE: (ft.Icons.CHECK_CIRCLE_ROUNDED, "success"),
    STEP_ERROR: (ft.Icons.CANCEL_ROUNDED, "error"),
    STEP_WAITING: (ft.Icons.PAUSE_CIRCLE_FILLED_ROUNDED, "warning"),
}


class Stepper:
    """Pasos con estado (pendiente/en curso/listo/error/esperando).

    ``horizontal=True`` los pone en fila (barra superior de un proceso).
    """

    def __init__(self, steps: Sequence[tuple[str, str]], horizontal: bool = False):
        self.horizontal = horizontal
        self.control = (
            ft.Row(spacing=0, vertical_alignment=ft.CrossAxisAlignment.START)
            if horizontal
            else ft.Column(spacing=0)
        )
        self.reset(steps)

    def reset(self, steps: Sequence[tuple[str, str]]) -> None:
        self.keys = [k for k, _ in steps]
        self.labels = dict(steps)
        self.states: dict[str, str] = dict.fromkeys(self.keys, STEP_PENDING)
        self.details: dict[str, str] = dict.fromkeys(self.keys, "")
        self._render()

    def set(self, key: str, state: str, detail: str | None = None) -> None:
        """Marca un paso; al activar uno, los anteriores quedan listos."""
        if key not in self.states:
            return
        if state in (STEP_ACTIVE, STEP_WAITING, STEP_DONE):
            for k in self.keys[: self.keys.index(key)]:
                if self.states[k] in (STEP_PENDING, STEP_ACTIVE):
                    self.states[k] = STEP_DONE
        self.states[key] = state
        if detail is not None:
            self.details[key] = detail
        self._render()

    def current(self) -> str | None:
        for k in self.keys:
            if self.states[k] in (STEP_ACTIVE, STEP_WAITING, STEP_ERROR):
                return k
        return None

    def _render(self) -> None:
        if self.horizontal:
            self._render_horizontal()
            return
        filas: list[ft.Control] = []
        for i, key in enumerate(self.keys):
            icono, kind = _STEP_LOOK[self.states[key]]
            color = t.status_color(kind)
            activo = self.states[key] != STEP_PENDING
            textos: list[ft.Control] = [
                ft.Text(
                    self.labels[key],
                    size=t.TEXT_BASE,
                    weight=ft.FontWeight.W_600 if activo else ft.FontWeight.W_400,
                    color=ft.Colors.ON_SURFACE if activo else ft.Colors.ON_SURFACE_VARIANT,
                )
            ]
            if self.details[key]:
                textos.append(ft.Text(self.details[key], size=t.TEXT_SM, color=color))
            linea = ft.Container(
                width=2,
                height=14,
                bgcolor=ft.Colors.OUTLINE_VARIANT,
                margin=ft.margin.only(left=10),
                visible=i < len(self.keys) - 1,
            )
            filas.append(
                ft.Row(
                    [ft.Icon(icono, size=22, color=color), ft.Column(textos, spacing=0, expand=True)],
                    spacing=t.SPACE_MD,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                )
            )
            filas.append(linea)
        self.control.controls = filas


    def _render_horizontal(self) -> None:
        items: list[ft.Control] = []
        for i, key in enumerate(self.keys):
            estado = self.states[key]
            icono, kind = _STEP_LOOK[estado]
            color = t.status_color(kind)
            activo = estado != STEP_PENDING
            textos: list[ft.Control] = [
                ft.Text(
                    self.labels[key],
                    size=t.TEXT_SM,
                    weight=ft.FontWeight.W_600 if activo else ft.FontWeight.W_400,
                    color=ft.Colors.ON_SURFACE if activo else ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                )
            ]
            if self.details[key]:
                textos.append(
                    ft.Text(self.details[key], size=t.TEXT_XS, color=color, text_align=ft.TextAlign.CENTER)
                )
            circulo = ft.Container(
                content=ft.Icon(icono, size=22, color=color),
                bgcolor=t.tint(color, 0.12) if activo else None,
                border_radius=999,
                padding=4,
            )
            items.append(
                ft.Column(
                    [circulo, *textos],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                )
            )
            if i < len(self.keys) - 1:
                siguiente_activo = self.states[self.keys[i + 1]] != STEP_PENDING
                items.append(
                    ft.Container(
                        height=2,
                        width=40,
                        bgcolor=t.status_color("success") if siguiente_activo else ft.Colors.OUTLINE_VARIANT,
                        margin=ft.margin.only(top=16),
                        border_radius=1,
                    )
                )
        self.control.controls = items


# ---------------------------------------------------------------------------
# Panel de progreso
# ---------------------------------------------------------------------------


def file_result_row(
    path: str,
    on_open: Callable[[str], None],
    on_open_folder: Callable[[str], None],
    note: str | None = None,
    kind: str = "success",
) -> ft.Container:
    """Fila de archivo generado con acciones Abrir / Abrir carpeta."""
    nombre = os.path.basename(path) or path
    es_carpeta = not os.path.splitext(nombre)[1]
    textos: list[ft.Control] = [
        ft.Text(
            nombre,
            size=t.TEXT_MD,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.ON_SURFACE,
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=1,
            tooltip=path,
        )
    ]
    if note:
        textos.append(ft.Text(note, size=t.TEXT_SM, color=ft.Colors.ON_SURFACE_VARIANT))
    acciones: list[ft.Control] = []
    if not es_carpeta:
        acciones.append(
            ft.IconButton(
                icon=ft.Icons.OPEN_IN_NEW_ROUNDED, icon_size=18, tooltip="Abrir", on_click=lambda e: on_open(path)
            )
        )
    acciones.append(
        ft.IconButton(
            icon=ft.Icons.FOLDER_OPEN_ROUNDED,
            icon_size=18,
            tooltip="Abrir carpeta",
            on_click=lambda e: on_open_folder(path if es_carpeta else os.path.dirname(path)),
        )
    )
    color = t.status_color(kind)
    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(
                    ft.Icons.FOLDER_ROUNDED if es_carpeta else ft.Icons.DESCRIPTION_OUTLINED,
                    color=color,
                    size=20,
                ),
                ft.Column(textos, spacing=0, expand=True),
                ft.Row(acciones, spacing=0, tight=True),
            ],
            spacing=t.SPACE_MD,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.padding.symmetric(horizontal=t.SPACE_MD, vertical=t.SPACE_SM),
        bgcolor=t.tint(color, 0.06),
        border=ft.border.all(1, t.tint(color, 0.25)),
        border_radius=t.RADIUS_MD,
    )


_LEVEL_ICON = {
    "info": ft.Icons.CHEVRON_RIGHT_ROUNDED,
    "success": ft.Icons.CHECK_ROUNDED,
    "warning": ft.Icons.WARNING_AMBER_ROUNDED,
    "error": ft.Icons.ERROR_OUTLINE_ROUNDED,
}


class ProgressPanel:
    """Panel de un proceso: estado, (stepper), avisos, archivos y registro."""

    MAX_LOG = 300

    def __init__(
        self,
        steps: Sequence[tuple[str, str]],
        on_open: Callable[[str], None],
        on_open_folder: Callable[[str], None],
        idle_text: str = "Completa el formulario y pulsa el botón para empezar.",
        include_stepper: bool = True,
        expand: bool = True,
        horizontal_stepper: bool = False,
        log_height: int = 260,
    ):
        self.on_open = on_open
        self.on_open_folder = on_open_folder
        self.idle_text = idle_text
        self.stepper = Stepper(steps, horizontal=horizontal_stepper)
        self.status_holder = ft.Container(content=badge("Sin iniciar", "neutral"))
        self.notice_holder = ft.Column(spacing=t.SPACE_SM)
        self.results = ft.Column(spacing=t.SPACE_SM)
        self.results_section = ft.Column(
            [ft.Text("Archivos", size=t.TEXT_MD, weight=ft.FontWeight.W_600), self.results],
            spacing=t.SPACE_SM,
            visible=False,
        )
        self.log_view = ft.ListView(spacing=4, auto_scroll=True, expand=True)
        self.empty = muted(idle_text, size=t.TEXT_MD, italic=True)
        self.log_view.controls.append(self.empty)
        self.control = card(
            ft.Column(
                [
                    ft.Row(
                        [title("Progreso", size=t.TEXT_LG), self.status_holder],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    *([self.stepper.control] if include_stepper else []),
                    self.notice_holder,
                    self.results_section,
                    divider(),
                    ft.Text("Registro", size=t.TEXT_MD, weight=ft.FontWeight.W_600),
                    ft.Container(
                        content=self.log_view,
                        height=log_height,
                        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                        border_radius=t.RADIUS_MD,
                        padding=t.SPACE_MD,
                    ),
                ],
                spacing=t.SPACE_LG,
                expand=expand,
                scroll=ft.ScrollMode.AUTO if expand else None,
            ),
            expand=expand,
        )

    # Estado general -------------------------------------------------------
    def set_status(self, text: str, kind: str = "info") -> None:
        icono = {
            "info": ft.Icons.AUTORENEW_ROUNDED,
            "success": ft.Icons.CHECK_ROUNDED,
            "warning": ft.Icons.PAUSE_ROUNDED,
            "error": ft.Icons.CLOSE_ROUNDED,
        }.get(kind)
        self.status_holder.content = badge(text, kind, icono)

    def start(self, steps: Sequence[tuple[str, str]] | None = None, status: str = "En curso") -> None:
        if steps is not None:
            self.stepper.reset(steps)
        else:
            self.stepper.reset(list(self.stepper.labels.items()))
        self.results.controls.clear()
        self.results_section.visible = False
        self.notice_holder.controls.clear()
        self.log_view.controls.clear()
        self.set_status(status, "info")

    # Registro -------------------------------------------------------------
    def log(self, message: str, level: str = "info") -> None:
        if self.empty in self.log_view.controls:
            self.log_view.controls.remove(self.empty)
        color = t.status_color(level) if level != "info" else ft.Colors.ON_SURFACE_VARIANT
        self.log_view.controls.append(
            ft.Row(
                [
                    ft.Text(datetime.now().strftime("%H:%M:%S"), size=t.TEXT_XS, color=ft.Colors.OUTLINE),
                    ft.Icon(_LEVEL_ICON.get(level, ft.Icons.CHEVRON_RIGHT_ROUNDED), size=14, color=color),
                    ft.Text(
                        message,
                        size=t.TEXT_SM,
                        color=ft.Colors.ON_SURFACE if level == "info" else color,
                        selectable=True,
                        expand=True,
                    ),
                ],
                spacing=t.SPACE_SM,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        )
        if len(self.log_view.controls) > self.MAX_LOG:
            del self.log_view.controls[: len(self.log_view.controls) - self.MAX_LOG]

    # Resultados y avisos --------------------------------------------------
    def add_result(self, path: str, note: str | None = None, kind: str = "success") -> None:
        if not path:
            return
        self.results.controls.append(
            file_result_row(path, self.on_open, self.on_open_folder, note=note, kind=kind)
        )
        self.results_section.visible = True

    def add_notice(self, control: ft.Control) -> None:
        self.notice_holder.controls.append(control)

    def clear_notices(self) -> None:
        self.notice_holder.controls.clear()
