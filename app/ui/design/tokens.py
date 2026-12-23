"""Tokens de diseño de Glosaap (una sola fuente para tamaños, espacios y colores).

Los colores de superficie y texto se toman de los roles del tema de Flet
(``ft.Colors.PRIMARY``, ``ft.Colors.SURFACE``, ...), así el mismo componente
se ve bien en claro y en oscuro. Los colores de estado son tonos medios que
leen bien sobre ambos fondos y se usan con fondo tenue (``tint``).
"""
from __future__ import annotations

import flet as ft

# Marca
BRAND = "#2563EB"

# Fondo de página: gris muy tenue en claro, apenas más claro en oscuro.
PAGE_BG = ft.Colors.with_opacity(0.035, ft.Colors.ON_SURFACE)

# Espaciado (múltiplos de 4)
SPACE_XS = 4
SPACE_SM = 8
SPACE_MD = 12
SPACE_LG = 16
SPACE_XL = 24
SPACE_2XL = 32

# Radios
RADIUS_SM = 6
RADIUS_MD = 8
RADIUS_LG = 12

# Tipografía
TEXT_XS = 11
TEXT_SM = 12
TEXT_MD = 13
TEXT_BASE = 14
TEXT_LG = 16
TEXT_XL = 20
TEXT_2XL = 24

# Controles
CONTROL_HEIGHT = 44

# Estados: (color principal, ícono)
STATUS = {
    "info": ("#2563EB", ft.Icons.INFO_OUTLINE),
    "success": ("#16A34A", ft.Icons.CHECK_CIRCLE_OUTLINE),
    "warning": ("#D97706", ft.Icons.WARNING_AMBER_ROUNDED),
    "error": ("#DC2626", ft.Icons.ERROR_OUTLINE),
    "neutral": ("#64748B", ft.Icons.CIRCLE_OUTLINED),
}


def status_color(kind: str) -> str:
    return STATUS.get(kind, STATUS["neutral"])[0]


def status_icon(kind: str) -> str:
    return STATUS.get(kind, STATUS["neutral"])[1]


def tint(color: str, opacity: float = 0.10) -> str:
    """Fondo tenue de un color (sirve en claro y oscuro)."""
    return ft.Colors.with_opacity(opacity, color)


def shadow_sm() -> ft.BoxShadow:
    return ft.BoxShadow(
        spread_radius=0,
        blur_radius=12,
        color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
        offset=ft.Offset(0, 2),
    )
