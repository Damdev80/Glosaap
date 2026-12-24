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
    """Superficie plana con un borde fino (sin sombra)."""
    return ft.Container(
        content=content,
        padding=padding,
        bgcolor=ft.Colors.SURFACE,
        border=ft.border.all(t.BORDER_WIDTH, t.BORDER),
        border_radius=t.RADIUS_LG,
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
    return ft.Divider(height=1, thickness=1, color=t.BORDER)


def overline(text: str) -> ft.Text:
    """Rótulo pequeño de grupo (p. ej. secciones del sidebar)."""
    return ft.Text(text, size=t.TEXT_XS, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT)


def section_card(
    heading: str,
    controls: Sequence[ft.Control],
    description: str | None = None,
    trailing: ft.Control | None = None,
    spacing: int = t.SPACE_LG,
    **kw: Any,
) -> ft.Container:
    """Tarjeta de un grupo de campos: título, descripción opcional y contenido."""
    cabecera = ft.Row(
        [
            ft.Column(
                [
                    ft.Text(heading, size=t.TEXT_BASE, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE),
                    *([muted(description, size=t.TEXT_SM)] if description else []),
                ],
                spacing=2,
                expand=True,
                tight=True,
            ),
            *([trailing] if trailing else []),
        ],
        vertical_alignment=ft.CrossAxisAlignment.START,
    )
    return card(ft.Column([cabecera, *controls], spacing=spacing), **kw)


def empty_state(icon: str, heading: str, text: str | None = None, compact: bool = False) -> ft.Container:
    """Estado vacío: ícono tenue + título + explicación breve."""
    return ft.Container(
        content=ft.Column(
            [
                ft.Icon(icon, size=24 if compact else 32, color=ft.Colors.OUTLINE),
                ft.Text(heading, size=t.TEXT_MD, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE),
                *([muted(text, size=t.TEXT_SM, text_align=ft.TextAlign.CENTER)] if text else []),
            ],
            spacing=t.SPACE_XS,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
        ),
        alignment=ft.alignment.center,
        padding=ft.padding.symmetric(horizontal=t.SPACE_LG, vertical=t.SPACE_LG if compact else t.SPACE_2XL),
    )


def spinner(size: int = 14, color: str | None = None) -> ft.ProgressRing:
    """Indicador de carga pequeño (en línea)."""
    return ft.ProgressRing(width=size, height=size, stroke_width=2, color=color or ft.Colors.PRIMARY)


class Constrained:
    """Centra un contenido y lo limita a ``max_width`` (Flet 0.27 no tiene max-width).

    El ancho se recalcula con el tamaño de la ventana: ``reserve`` es lo que
    ocupan el sidebar y los márgenes alrededor.
    """

    _instancias: list[Constrained] = []
    _page_enganchada: Any = None

    def __init__(self, content: ft.Control, max_width: int = t.CONTENT_MAX_WIDTH, reserve: int = 0):
        self.max_width = max_width
        self.reserve = reserve
        self.inner = ft.Container(content=content, width=max_width)
        self.control = ft.Row([self.inner], alignment=ft.MainAxisAlignment.CENTER)
        Constrained._instancias.append(self)

    def fit(self, available: float | None) -> None:
        if not available:
            return
        self.inner.width = max(320, min(self.max_width, int(available) - self.reserve))

    @classmethod
    def bind(cls, page: ft.Page) -> None:
        """Ajusta todos los contenidos ahora y en cada cambio de tamaño de la ventana."""
        ancho = getattr(page, "width", None) or getattr(getattr(page, "window", None), "width", None)
        for inst in cls._instancias:
            inst.fit(ancho)
        if cls._page_enganchada is page:
            return
        cls._page_enganchada = page
        previo = page.on_resized

        def _on_resized(e):
            if previo:
                try:
                    previo(e)
                except Exception:
                    pass
            ancho_e = getattr(e, "width", None) or getattr(page, "width", None)
            for inst in cls._instancias:
                inst.fit(ancho_e)
            try:
                page.update()
            except Exception:
                pass

        page.on_resized = _on_resized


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


def _button_style(secundario: bool = False) -> ft.ButtonStyle:
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=t.RADIUS_MD),
        padding=ft.padding.symmetric(horizontal=t.SPACE_LG, vertical=t.SPACE_MD),
        text_style=ft.TextStyle(size=t.TEXT_MD, weight=ft.FontWeight.W_600),
        elevation=0,
        **(
            {
                "color": ft.Colors.ON_SURFACE,
                "side": ft.BorderSide(t.BORDER_WIDTH, ft.Colors.OUTLINE),
            }
            if secundario
            else {}
        ),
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
    return ft.OutlinedButton(text, icon=icon, on_click=on_click, style=_button_style(secundario=True), **kw)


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


def date_input(label: str, fmt: str = "%Y-%m-%d", expand: bool | int = False, **kw: Any) -> ft.TextField:
    """Campo de fecha: se elige en un calendario (no se escribe).

    ``value`` queda como texto con ``fmt`` (o vacío), igual que un campo normal,
    así la lógica que lo lee no cambia. Clic en el campo o en el ícono abre el
    calendario; la ✕ lo deja vacío.
    """
    hoy = datetime.now()
    picker = ft.DatePicker(
        first_date=datetime(2015, 1, 1),
        last_date=datetime(hoy.year + 1, 12, 31),
        help_text=label,
        cancel_text="Cancelar",
        confirm_text="Aceptar",
    )
    campo = text_input(label, "Seleccionar fecha", expand=expand, read_only=True, **kw)
    campo.mouse_cursor = ft.MouseCursor.CLICK
    limpiar = ft.IconButton(
        icon=ft.Icons.CLOSE_ROUNDED, icon_size=16, tooltip="Quitar fecha", visible=False,
        style=ft.ButtonStyle(padding=4), width=30, height=30,
    )

    def _refrescar():
        limpiar.visible = bool(campo.value)
        try:
            campo.update()
        except Exception:
            pass

    def abrir(e=None):
        try:
            picker.value = datetime.strptime(campo.value, fmt) if campo.value else None
        except ValueError:
            picker.value = None
        page = campo.page or getattr(e, "page", None)
        if page is not None:
            page.open(picker)

    def elegido(e):
        if picker.value:
            campo.value = picker.value.strftime(fmt)
            _refrescar()

    def quitar(e):
        campo.value = ""
        _refrescar()

    picker.on_change = elegido
    limpiar.on_click = quitar
    campo.on_click = abrir
    campo.suffix_icon = ft.Row(  # suffix_icon: visible siempre, no solo con foco
        [
            limpiar,
            ft.IconButton(
                icon=ft.Icons.CALENDAR_MONTH_OUTLINED, icon_size=18, tooltip="Elegir fecha",
                on_click=abrir, style=ft.ButtonStyle(padding=4), width=30, height=30,
            ),
        ],
        spacing=0,
        tight=True,
    )
    campo.date_picker = picker  # para pruebas y para fijar valores desde código
    campo.date_format = fmt
    campo.refresh_date = _refrescar
    return campo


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


def badge(text: str, kind: str = "neutral", icon: str | None = None, loading: bool = False) -> ft.Container:
    color = t.status_color(kind)
    fila: list[ft.Control] = []
    if loading:
        fila.append(spinner(10, color))
    elif icon:
        fila.append(ft.Icon(icon, size=12, color=color))
    fila.append(ft.Text(text, size=t.TEXT_XS, weight=ft.FontWeight.W_600, color=color))
    return ft.Container(
        content=ft.Row(fila, spacing=4, tight=True),
        padding=ft.padding.symmetric(horizontal=t.SPACE_SM, vertical=3),
        bgcolor=t.tint(color, 0.10),
        border_radius=t.RADIUS_SM,
    )


def banner(
    heading: str,
    message: str | None = None,
    kind: str = "info",
    actions: Sequence[ft.Control] = (),
    on_close: Callable | None = None,
    visible: bool = True,
    stacked: bool = False,
) -> ft.Container:
    """Aviso en línea (no modal) con ícono, texto y acciones.

    ``stacked=True`` pone las acciones debajo del texto (columnas estrechas).
    """
    color = t.status_color(kind)
    textos: list[ft.Control] = [
        ft.Text(heading, size=t.TEXT_BASE, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)
    ]
    if message:
        textos.append(ft.Text(message, size=t.TEXT_MD, color=ft.Colors.ON_SURFACE_VARIANT))
    derecha: list[ft.Control] = [] if stacked else list(actions)
    if stacked and actions:
        textos.append(ft.Container(ft.Row(list(actions), spacing=t.SPACE_SM, wrap=True), padding=ft.padding.only(top=t.SPACE_SM)))
    if on_close:
        derecha.append(
            ft.IconButton(
                icon=ft.Icons.CLOSE_ROUNDED, icon_size=18, tooltip="Cerrar", on_click=lambda e: on_close()
            )
        )
    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(t.status_icon(kind), color=color, size=20),
                ft.Column(textos, spacing=2, expand=True, tight=True),
                ft.Row(derecha, spacing=t.SPACE_XS, tight=True),
            ],
            spacing=t.SPACE_MD,
            vertical_alignment=ft.CrossAxisAlignment.START if stacked else ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.padding.symmetric(horizontal=t.SPACE_LG, vertical=t.SPACE_MD),
        bgcolor=t.tint(color, 0.06),
        border=ft.border.all(t.BORDER_WIDTH, t.tint(color, 0.30)),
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

_STEP_KIND = {
    STEP_PENDING: "neutral",
    STEP_ACTIVE: "info",
    STEP_DONE: "success",
    STEP_ERROR: "error",
    STEP_WAITING: "warning",
}
_STEP_ICON = {
    STEP_DONE: ft.Icons.CHECK_ROUNDED,
    STEP_ERROR: ft.Icons.CLOSE_ROUNDED,
    STEP_WAITING: ft.Icons.PAUSE_ROUNDED,
}
STEP_TEXT = {
    STEP_PENDING: "Pendiente",
    STEP_ACTIVE: "En ejecución",
    STEP_DONE: "Completado",
    STEP_ERROR: "Falló",
    STEP_WAITING: "Esperando revisión",
}


def _step_marker(numero: int, estado: str, size: int = 24) -> ft.Container:
    """Marcador del paso: número (pendiente), spinner (en ejecución), ✓, ✕ o pausa."""
    color = t.status_color(_STEP_KIND[estado])
    if estado == STEP_PENDING:
        contenido: ft.Control = ft.Text(
            str(numero), size=t.TEXT_XS, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT
        )
        return ft.Container(
            contenido, width=size, height=size, border_radius=size,
            border=ft.border.all(1.5, ft.Colors.OUTLINE), alignment=ft.alignment.center,
        )
    if estado == STEP_ACTIVE:
        return ft.Container(
            spinner(size - 8, color), width=size, height=size, border_radius=size,
            border=ft.border.all(1.5, color), alignment=ft.alignment.center,
        )
    return ft.Container(
        ft.Icon(_STEP_ICON[estado], size=size - 10, color=ft.Colors.WHITE),
        width=size, height=size, border_radius=size, bgcolor=color, alignment=ft.alignment.center,
    )


class Stepper:
    """Pasos con estado: pendiente, en ejecución, completado, fallido o esperando.

    ``horizontal=True`` los pone en fila (barra de un proceso).
    """

    def __init__(self, steps: Sequence[tuple[str, str]], horizontal: bool = False):
        self.horizontal = horizontal
        self.control = (
            ft.Row(spacing=t.SPACE_SM, vertical_alignment=ft.CrossAxisAlignment.START)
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

    def _textos(self, key: str, size: int) -> list[ft.Control]:
        estado = self.states[key]
        pendiente = estado == STEP_PENDING
        textos: list[ft.Control] = [
            ft.Text(
                self.labels[key],
                size=size,
                weight=ft.FontWeight.W_400 if pendiente else ft.FontWeight.W_600,
                color=ft.Colors.ON_SURFACE_VARIANT if pendiente else ft.Colors.ON_SURFACE,
                no_wrap=self.horizontal,
                overflow=ft.TextOverflow.ELLIPSIS if self.horizontal else None,
            )
        ]
        detalle = self.details[key] or ("" if pendiente or estado == STEP_DONE else STEP_TEXT[estado])
        if detalle:
            color = t.status_color(_STEP_KIND[estado]) if estado != STEP_DONE else ft.Colors.ON_SURFACE_VARIANT
            textos.append(
                ft.Text(detalle, size=t.TEXT_XS, color=color, no_wrap=self.horizontal,
                        overflow=ft.TextOverflow.ELLIPSIS if self.horizontal else None)
            )
        return textos

    def _render(self) -> None:
        if self.horizontal:
            self._render_horizontal()
            return
        filas: list[ft.Control] = []
        for i, key in enumerate(self.keys):
            ultimo = i == len(self.keys) - 1
            filas.append(
                ft.Row(
                    [_step_marker(i + 1, self.states[key]), ft.Column(self._textos(key, t.TEXT_MD), spacing=0, expand=True)],
                    spacing=t.SPACE_MD,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                )
            )
            filas.append(
                ft.Container(
                    width=1.5,
                    height=12,
                    bgcolor=t.status_color("success") if self.states[key] == STEP_DONE else t.BORDER,
                    margin=ft.margin.only(left=11.25, top=2, bottom=2),
                    visible=not ultimo,
                )
            )
        self.control.controls = filas

    def _render_horizontal(self) -> None:
        items: list[ft.Control] = []
        for i, key in enumerate(self.keys):
            items.append(
                ft.Row(
                    [_step_marker(i + 1, self.states[key]), ft.Column(self._textos(key, t.TEXT_SM), spacing=0, tight=True)],
                    spacing=t.SPACE_SM,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    tight=True,
                )
            )
            if i < len(self.keys) - 1:
                hecho = self.states[key] == STEP_DONE
                items.append(
                    ft.Container(
                        height=1.5,
                        expand=True,
                        bgcolor=t.status_color("success") if hecho else t.BORDER,
                        margin=ft.margin.only(top=11),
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
        padding=ft.padding.only(left=t.SPACE_MD, right=t.SPACE_XS, top=t.SPACE_XS, bottom=t.SPACE_XS),
        border=ft.border.all(t.BORDER_WIDTH, t.BORDER),
        border_radius=t.RADIUS_MD,
    )


_LEVEL_ICON = {
    "info": ft.Icons.CHEVRON_RIGHT_ROUNDED,
    "success": ft.Icons.CHECK_ROUNDED,
    "warning": ft.Icons.WARNING_AMBER_ROUNDED,
    "error": ft.Icons.ERROR_OUTLINE_ROUNDED,
}


class ProgressPanel:
    """Panel de actividad de un proceso: estado, (pasos), avisos, resultados y eventos.

    Solo muestra lo que el proceso reporta (mensajes, pasos y archivos reales).
    """

    MAX_LOG = 300

    def __init__(
        self,
        steps: Sequence[tuple[str, str]],
        on_open: Callable[[str], None],
        on_open_folder: Callable[[str], None],
        idle_text: str = "Cuando inicies el proceso verás aquí cada evento, los errores y los archivos generados.",
        include_stepper: bool = True,
        expand: bool = True,
        horizontal_stepper: bool = False,
        log_height: int = 260,
        heading: str = "Actividad",
    ):
        self.on_open = on_open
        self.on_open_folder = on_open_folder
        self.idle_text = idle_text
        self.stepper = Stepper(steps, horizontal=horizontal_stepper)
        self.status_holder = ft.Container(content=badge("Sin iniciar", "neutral"))
        self.notice_holder = ft.Column(spacing=t.SPACE_SM)
        self.results = ft.Column(spacing=t.SPACE_XS)
        self.results_section = ft.Column(
            [overline("RESULTADOS"), self.results], spacing=t.SPACE_SM, visible=False
        )
        self.log_view = ft.ListView(spacing=6, auto_scroll=True, expand=True)
        self.empty = empty_state(ft.Icons.TIMELINE_ROUNDED, "Sin actividad todavía", idle_text, compact=True)
        self.log_view.controls.append(self.empty)
        self.control = card(
            ft.Column(
                [
                    ft.Row(
                        [title(heading, size=t.TEXT_BASE), self.status_holder],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    *([self.stepper.control] if include_stepper else []),
                    self.notice_holder,
                    self.results_section,
                    ft.Column(
                        [
                            overline("EVENTOS"),
                            ft.Container(
                                content=self.log_view,
                                height=log_height,
                                border=ft.border.all(t.BORDER_WIDTH, t.BORDER),
                                border_radius=t.RADIUS_MD,
                                padding=t.SPACE_MD,
                            ),
                        ],
                        spacing=t.SPACE_SM,
                    ),
                ],
                spacing=t.SPACE_LG,
                expand=expand,
                scroll=ft.ScrollMode.AUTO if expand else None,
            ),
            padding=t.SPACE_LG,
            expand=expand,
        )

    # Estado general -------------------------------------------------------
    def set_status(self, text: str, kind: str = "info") -> None:
        icono = {
            "success": ft.Icons.CHECK_ROUNDED,
            "warning": ft.Icons.PAUSE_ROUNDED,
            "error": ft.Icons.CLOSE_ROUNDED,
        }.get(kind)
        self.status_holder.content = badge(text, kind, icono, loading=kind == "info")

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
                    ft.Text(
                        datetime.now().strftime("%H:%M:%S"),
                        size=t.TEXT_XS,
                        color=ft.Colors.OUTLINE,
                        font_family="Consolas",
                    ),
                    ft.Icon(_LEVEL_ICON.get(level, ft.Icons.CHEVRON_RIGHT_ROUNDED), size=14, color=color),
                    ft.Text(
                        message,
                        size=t.TEXT_SM,
                        color=ft.Colors.ON_SURFACE if level in ("info", "success") else color,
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
