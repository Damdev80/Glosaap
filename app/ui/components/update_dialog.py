"""
Componente de diálogo de actualización para Glosaap

Este módulo proporciona un diálogo de actualización integrado
con el sistema de UI de Flet existente.
Con soporte de temas claro/oscuro
"""
import json
import os
import threading
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

import flet as ft

from app.config.settings import logger
from app.service.update_service import ReleaseInfo, UpdateCheckError, UpdateDownloadError, UpdateService
from app.ui.design import components as c
from app.ui.design import tokens as tk

# ==================== ESTADO PERSISTENTE (Fase 3) ====================

# Posponer aviso 24h ("Recordarme mañana")
REMIND_DELAY_SECONDS = 24 * 3600

UPDATE_STATE_DIRNAME = "Glosaap"
UPDATE_STATE_FILENAME = "update_state.json"


def get_update_state_path() -> Path:
    """Ruta de %APPDATA%/Glosaap/update_state.json (con fallback a ~)."""
    try:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return Path(base) / UPDATE_STATE_DIRNAME / UPDATE_STATE_FILENAME
    except Exception:
        return Path(os.path.expanduser("~")) / UPDATE_STATE_DIRNAME / UPDATE_STATE_FILENAME


def load_update_state() -> dict:
    """Lee el state file; retorna defaults si no existe o está corrupto.

    Formato: {"skip_versions": [...], "last_check": <epoch>, "remind_at": <epoch>}
    """
    try:
        path = get_update_state_path()
        if not path.exists():
            return {"skip_versions": [], "last_check": 0, "remind_at": 0}
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"skip_versions": [], "last_check": 0, "remind_at": 0}
        skip = data.get("skip_versions", [])
        if not isinstance(skip, list):
            skip = []
        clean_skip = []
        for v in skip:
            if isinstance(v, str) and v:
                clean_skip.append(v)
            elif isinstance(v, (int, float)):
                clean_skip.append(str(v))
        try:
            last_check = float(data.get("last_check", 0) or 0)
        except (TypeError, ValueError):
            last_check = 0
        try:
            remind_at = float(data.get("remind_at", 0) or 0)
        except (TypeError, ValueError):
            remind_at = 0
        return {"skip_versions": clean_skip, "last_check": last_check, "remind_at": remind_at}
    except Exception as ex:
        try:
            logger.warning("No se pudo leer update_state: %s", ex)
        except Exception:
            pass
        return {"skip_versions": [], "last_check": 0, "remind_at": 0}


def save_update_state(state: dict) -> None:
    """Guarda el state file con escritura atómica tmp+replace (no lanza)."""
    try:
        path = get_update_state_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        skip = state.get("skip_versions", []) if isinstance(state, dict) else []
        if not isinstance(skip, list):
            skip = []
        clean_skip = []
        for v in skip:
            if isinstance(v, str) and v and v not in clean_skip:
                clean_skip.append(v)
            elif isinstance(v, (int, float)):
                sv = str(v)
                if sv not in clean_skip:
                    clean_skip.append(sv)
        try:
            last_check = float(state.get("last_check", 0) or 0) if isinstance(state, dict) else 0
        except (TypeError, ValueError):
            last_check = 0
        try:
            remind_at = float(state.get("remind_at", 0) or 0) if isinstance(state, dict) else 0
        except (TypeError, ValueError):
            remind_at = 0
        payload = {"skip_versions": clean_skip, "last_check": last_check, "remind_at": remind_at}
        tmp_path = path.with_name(path.name + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(str(tmp_path), str(path))
    except Exception as ex:
        try:
            logger.warning("No se pudo guardar update_state: %s", ex)
        except Exception:
            pass


def is_version_skipped(version: str, state: dict | None = None) -> bool:
    """True si la versión está en skip_versions (solo silencia esa versión)."""
    try:
        st = state if isinstance(state, dict) else load_update_state()
        skip = st.get("skip_versions", [])
        return str(version) in [str(v) for v in skip] if isinstance(skip, list) else False
    except Exception:
        return False


def is_remind_active(state: dict | None = None, now: float | None = None) -> bool:
    """True si aún estamos dentro del periodo pospuesto (now < remind_at)."""
    try:
        st = state if isinstance(state, dict) else load_update_state()
        ts = now if now is not None else time.time()
        remind_at = float(st.get("remind_at", 0) or 0)
        return ts < remind_at
    except Exception:
        return False


def mark_check_now() -> dict:
    """Actualiza last_check=ahora preservando skip_versions/remind_at. Retorna state."""
    try:
        state = load_update_state()
    except Exception:
        state = {"skip_versions": [], "last_check": 0, "remind_at": 0}
    state["last_check"] = time.time()
    save_update_state(state)
    return state


class UpdateDialog:
    """
    Avisos de actualización de Glosaap.

    - Hay versión nueva (chequeo automático): banner discreto arriba del
      contenido (si la app registró ``banner_host``); si no, el diálogo.
    - "Ver novedades" / "Actualizar": diálogo con novedades legibles,
      barra de descarga (MB, % y velocidad) y estados claros.
    - Chequeo manual: notificación breve ("Estás al día" o el error).
    """

    # Contenedor del shell donde va el banner (lo asigna app.py vía UpdateChecker).
    banner_host: ft.Container | None = None

    def __init__(
        self,
        page: ft.Page,
        current_version: str,
        github_repo: str = "Damdev80/Glosaap",
        on_update_complete: Callable | None = None,
        auto_check: bool = True,
        banner_host: ft.Container | None = None,
    ):
        self.page = page
        self.current_version = current_version
        self.github_repo = github_repo
        self.on_update_complete = on_update_complete
        if banner_host is not None:
            self.banner_host = banner_host

        self.update_service = UpdateService(current_version, github_repo)
        self._dialog: ft.AlertDialog | None = None
        self._release_info: ReleaseInfo | None = None
        self._is_downloading = False
        self._download_started_at = 0.0

        # Componentes UI del diálogo
        self._progress_bar: ft.ProgressBar | None = None
        self._progress_text: ft.Text | None = None
        self._progress_box: ft.Container | None = None
        self._download_btn: ft.FilledButton | None = None
        self._cancel_btn: ft.TextButton | None = None
        self._skip_btn: ft.TextButton | None = None
        self._remind_btn: ft.TextButton | None = None

        if auto_check:
            self.check_for_updates_async()

    def _run_on_ui(self, fn: Callable, *args, **kwargs):
        """Programa fn en el hilo principal de Flet (no page.update desde threads).

        Usa page.loop.call_soon_threadsafe cuando hay un loop real; en tests
        (page mockeada) ejecuta directo como fallback.
        """
        try:
            loop = getattr(self.page, "loop", None)
            page_type = type(self.page).__name__
            loop_type = type(loop).__name__ if loop is not None else ""
            mock_names = ("MagicMock", "Mock", "NonCallableMock", "NonCallableMagicMock", "FakePage")
            is_mock = page_type in mock_names or loop_type in mock_names
            if loop is not None and not is_mock and hasattr(loop, "call_soon_threadsafe"):
                try:
                    cb = partial(fn, *args, **kwargs)
                    loop.call_soon_threadsafe(cb)
                    return
                except Exception:
                    pass
        except Exception:
            pass
        try:
            fn(*args, **kwargs)
        except Exception as ex:
            try:
                logger.warning("Error en callback UI de actualización: %s", ex)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Verificación
    # ------------------------------------------------------------------
    def check_for_updates_async(self, silent: bool = True):
        """
        Verifica actualizaciones en segundo plano.

        Args:
            silent: Si es True, no avisa si no hay actualización.
                En modo silent se respetan skip_versions y remind_at;
                en modo manual (silent=False) se muestra aunque esté omitida/pospuesta.
        """
        def worker():
            try:
                release = self.update_service.check_for_updates()
                try:
                    mark_check_now()
                except Exception:
                    pass
                if release:
                    if silent:
                        try:
                            state = load_update_state()
                            if is_version_skipped(release.version, state):
                                logger.info(f"Actualización {release.version} omitida por el usuario")
                                return
                            if is_remind_active(state):
                                logger.info("Aviso de actualización pospuesto (recordarme mañana)")
                                return
                        except Exception:
                            pass
                    logger.info(f"Actualización disponible: {release.version}")
                    self._release_info = release
                    if silent:
                        self._run_on_ui(self.present_release, release)
                    else:
                        self._run_on_ui(self._show_update_available, release)
                elif not silent:
                    self._run_on_ui(self._show_no_updates)
            except UpdateCheckError as e:
                logger.warning(f"Error verificando actualizaciones: {e}")
                try:
                    if silent:
                        mark_check_now()
                except Exception:
                    pass
                if not silent:
                    self._run_on_ui(self._show_error, str(e))
            except Exception as e:
                logger.error(f"Error inesperado verificando actualizaciones: {e}")
                if not silent:
                    self._run_on_ui(self._show_error, "Error inesperado al verificar actualizaciones")

        threading.Thread(target=worker, daemon=True).start()

    def check_and_show(self):
        """Verificación manual: avisa el resultado (al día, error o novedades)."""
        self.show_checking()
        self.check_for_updates_async(silent=False)

    def show_checking(self):
        """Notificación breve mientras se consulta GitHub."""
        self._close_dialog()
        c.toast(self.page, "Buscando actualizaciones...", "info")

    def present_release(self, release: ReleaseInfo):
        """Aviso de versión nueva: banner si hay dónde ponerlo, si no el diálogo."""
        if self.banner_host is not None:
            self._show_banner(release)
        else:
            self._show_update_available(release)

    # ------------------------------------------------------------------
    # Banner
    # ------------------------------------------------------------------
    def _hide_banner(self):
        if self.banner_host is not None:
            self.banner_host.visible = False
            self.banner_host.content = None
            try:
                self.page.update()
            except Exception:
                pass

    def _show_banner(self, release: ReleaseInfo):
        host = self.banner_host
        if host is None:
            return
        self._release_info = release

        def _ver(e):
            self._hide_banner()
            self._show_update_available(release)

        def _actualizar(e):
            self._hide_banner()
            self._show_update_available(release)
            self._start_download(release)

        def _manana(e):
            self._on_remind_tomorrow(e)
            self._hide_banner()

        host.content = ft.Container(
            c.banner(
                f"Nueva versión {release.version} disponible",
                f"Tienes la {self.current_version}. La actualización tarda un par de minutos "
                "y la app se reinicia sola.",
                "info",
                [
                    c.ghost_button("Recordarme mañana", _manana),
                    c.secondary_button("Ver novedades", _ver),
                    c.primary_button("Actualizar", _actualizar, icon=ft.Icons.DOWNLOAD_ROUNDED),
                ],
                on_close=self._hide_banner,
            ),
            padding=ft.padding.only(left=tk.SPACE_XL, right=tk.SPACE_XL, top=tk.SPACE_MD),
        )
        host.visible = True
        self.page.update()

    # ------------------------------------------------------------------
    # Diálogo
    # ------------------------------------------------------------------
    def _on_skip_version(self, e, release: ReleaseInfo):
        """Omite SOLO esta versión (persiste en skip_versions)."""
        try:
            state = load_update_state()
            skip = state.get("skip_versions", [])
            if not isinstance(skip, list):
                skip = []
            ver = str(release.version)
            if ver not in skip:
                skip.append(ver)
            state["skip_versions"] = skip
            save_update_state(state)
            logger.info(f"Versión {ver} omitida por el usuario")
        except Exception as ex:
            try:
                logger.warning("No se pudo guardar skip_version: %s", ex)
            except Exception:
                pass
        self._close_dialog()
        self._hide_banner()

    def _on_remind_tomorrow(self, e):
        """Pospone el aviso 24h (persiste remind_at)."""
        try:
            state = load_update_state()
            state["remind_at"] = time.time() + REMIND_DELAY_SECONDS
            save_update_state(state)
            logger.info("Aviso de actualización pospuesto 24h")
        except Exception as ex:
            try:
                logger.warning("No se pudo guardar remind_at: %s", ex)
            except Exception:
                pass
        self._close_dialog()

    @staticmethod
    def _limpiar_changelog(texto: str, limite: int = 6000) -> str:
        """Quita el encabezado repetido de la versión y recorta textos enormes."""
        lineas = [ln for ln in (texto or "").splitlines() if not ln.strip().startswith("## [")]
        limpio = "\n".join(lineas).strip() or "Sin descripción disponible."
        return limpio if len(limpio) <= limite else limpio[:limite].rstrip() + "\n\n…"

    @staticmethod
    def _fecha_release(release: ReleaseInfo) -> str:
        try:
            from datetime import datetime

            return datetime.fromisoformat(release.published_at.replace("Z", "+00:00")).strftime("%d/%m/%Y")
        except Exception:
            return ""

    def _show_update_available(self, release: ReleaseInfo):
        """Diálogo con versión, novedades y descarga."""
        self._close_dialog()
        self._release_info = release

        self._progress_bar = ft.ProgressBar(
            value=0, color=ft.Colors.PRIMARY, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            bar_height=6, border_radius=3,
        )
        self._progress_text = ft.Text("", size=tk.TEXT_SM, color=ft.Colors.ON_SURFACE_VARIANT)
        self._progress_box = ft.Container(
            ft.Column([self._progress_bar, self._progress_text], spacing=tk.SPACE_SM),
            visible=False,
        )

        self._skip_btn = c.ghost_button("Omitir esta versión", lambda e: self._on_skip_version(e, release))
        self._remind_btn = c.ghost_button("Recordarme mañana", self._on_remind_tomorrow)
        self._cancel_btn = c.ghost_button("Más tarde", lambda e: self._close_dialog())
        self._download_btn = c.primary_button(
            "Actualizar ahora", lambda e: self._start_download(release), icon=ft.Icons.DOWNLOAD_ROUNDED
        )

        fecha = self._fecha_release(release)
        datos = [f"{release.size_mb:.1f} MB"] + ([f"Publicada el {fecha}"] if fecha else [])
        cabecera = ft.Row(
            [
                c.badge(f"v{self.current_version}", "neutral"),
                ft.Icon(ft.Icons.ARROW_FORWARD_ROUNDED, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                c.badge(f"v{release.version}", "success", ft.Icons.NEW_RELEASES_OUTLINED),
                ft.Container(expand=True),
                c.muted(" · ".join(datos), size=tk.TEXT_SM),
            ],
            spacing=tk.SPACE_SM,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        novedades = ft.Container(
            content=ft.Column(
                [
                    ft.Markdown(
                        self._limpiar_changelog(release.changelog),
                        selectable=True,
                        extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
                        on_tap_link=lambda e: self.page.launch_url(e.data) if e.data else None,
                    )
                ],
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            height=280,
            padding=tk.SPACE_LG,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=tk.RADIUS_MD,
        )

        contenido = ft.Column(
            [
                cabecera,
                ft.Text("Novedades", size=tk.TEXT_BASE, weight=ft.FontWeight.W_600),
                novedades,
                self._progress_box,
            ],
            spacing=tk.SPACE_MD,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

        self._dialog = ft.AlertDialog(
            modal=True,
            title=ft.Row(
                [
                    ft.Container(
                        ft.Icon(ft.Icons.ROCKET_LAUNCH_OUTLINED, color=ft.Colors.PRIMARY, size=22),
                        bgcolor=tk.tint(tk.BRAND, 0.12),
                        border_radius=tk.RADIUS_MD,
                        padding=8,
                    ),
                    ft.Column(
                        [
                            ft.Text("Actualización disponible", size=tk.TEXT_LG, weight=ft.FontWeight.W_600),
                            c.muted("Glosaap se cierra, se actualiza y se vuelve a abrir.", size=tk.TEXT_SM),
                        ],
                        spacing=0,
                        tight=True,
                    ),
                ],
                spacing=tk.SPACE_MD,
            ),
            content=ft.Container(contenido, width=560),
            actions=[
                ft.Row(
                    [
                        ft.Row([self._skip_btn, self._remind_btn], spacing=0),
                        ft.Row([self._cancel_btn, self._download_btn], spacing=tk.SPACE_SM),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                )
            ],
            actions_padding=ft.padding.only(left=tk.SPACE_LG, right=tk.SPACE_XL, bottom=tk.SPACE_LG),
            shape=ft.RoundedRectangleBorder(radius=tk.RADIUS_LG),
            bgcolor=ft.Colors.SURFACE,
        )

        self.page.overlay.append(self._dialog)
        self._dialog.open = True
        self.page.update()

    def _show_no_updates(self):
        """Chequeo manual sin novedades: notificación breve."""
        self._close_dialog()
        c.toast(self.page, f"Estás al día · versión {self.current_version}", "success")

    def _show_error(self, message: str):
        """Chequeo manual con error: notificación breve."""
        self._close_dialog()
        c.toast(self.page, f"No se pudo buscar actualizaciones: {message}", "error")

    # ------------------------------------------------------------------
    # Descarga
    # ------------------------------------------------------------------
    @staticmethod
    def _texto_progreso(downloaded: int, total: int, segundos: float) -> str:
        mb = downloaded / (1024 * 1024)
        partes = []
        if total > 0:
            partes.append(f"{mb:.1f} de {total / (1024 * 1024):.1f} MB")
            partes.append(f"{downloaded / total * 100:.0f}%")
        else:
            partes.append(f"{mb:.1f} MB")
        if segundos > 0.5 and downloaded > 0:
            velocidad = downloaded / segundos
            partes.append(f"{velocidad / (1024 * 1024):.1f} MB/s")
            if total > downloaded:
                restante = (total - downloaded) / velocidad
                partes.append(f"faltan {int(restante // 60)}:{int(restante % 60):02d}")
        return " · ".join(partes)

    def _set_downloading_ui(self) -> None:
        for btn in (self._cancel_btn, self._skip_btn, self._remind_btn):
            if btn is not None:
                btn.disabled = True
        if self._download_btn is not None:
            self._download_btn.disabled = True
            self._download_btn.text = "Descargando..."
        if self._progress_box is not None:
            self._progress_box.visible = True
        if self._progress_bar is not None:
            self._progress_bar.value = None  # indeterminada hasta conocer el total
            self._progress_bar.color = ft.Colors.PRIMARY
        if self._progress_text is not None:
            self._progress_text.value = "Conectando con GitHub..."
            self._progress_text.color = ft.Colors.ON_SURFACE_VARIANT

    def _demo_progreso(self, downloaded: int, total: int, velocidad: float) -> None:
        """Solo para scripts/preview_ui.py."""
        self._set_downloading_ui()
        self._progress_bar.value = downloaded / total
        self._progress_text.value = self._texto_progreso(downloaded, total, downloaded / velocidad)

    def _start_download(self, release: ReleaseInfo):
        """Inicia la descarga de la actualización."""
        if self._is_downloading:
            return
        if not all([self._download_btn, self._progress_bar, self._progress_text]):
            logger.error("Componentes de UI no inicializados")
            return

        self._is_downloading = True
        self._download_started_at = time.time()
        self._set_downloading_ui()
        self.page.update()

        def _apply_progress(downloaded: int, total: int):
            try:
                if self._progress_bar and self._progress_text:
                    if total > 0:
                        self._progress_bar.value = downloaded / total
                    self._progress_text.value = self._texto_progreso(
                        downloaded, total, time.time() - self._download_started_at
                    )
                    self.page.update()
            except Exception:
                pass

        def _set_text(message: str):
            try:
                if self._progress_text:
                    self._progress_text.value = message
                    self.page.update()
            except Exception:
                pass

        def _on_complete_ui():
            try:
                if self._progress_bar and self._progress_text and self._download_btn:
                    self._progress_bar.value = None
                    self._progress_bar.color = tk.status_color("success")
                    self._progress_text.value = "Descarga verificada. Preparando la instalación..."
                    self._download_btn.text = "Instalando..."
                    self.page.update()
            except Exception:
                pass

        def _on_closing_ui():
            try:
                if self._progress_text:
                    self._progress_text.value = "Cerrando Glosaap para instalar. Se abrirá de nuevo sola."
                    self.page.update()
            except Exception:
                pass

        def on_progress(downloaded: int, total: int):
            self._run_on_ui(_apply_progress, downloaded, total)

        def worker():
            try:
                self._run_on_ui(_set_text, "Descargando actualización...")
                downloaded_file = self.update_service.download_update(release, on_progress)
                self._run_on_ui(_on_complete_ui)
                logger.info("Lanzando actualizador...")
                self.update_service.launch_updater(downloaded_file)
                self._run_on_ui(_on_closing_ui)
                if self.on_update_complete:
                    try:
                        self._run_on_ui(self.on_update_complete)
                    except Exception:
                        pass
                time.sleep(1)
                self._run_on_ui(self.page.window.close)
            except UpdateDownloadError as e:
                logger.error(f"Error descargando actualización: {e}")
                self._run_on_ui(self._show_download_error, str(e))
            except Exception as e:
                logger.error(f"Error en actualización: {e}")
                self._run_on_ui(self._show_download_error, f"Error inesperado: {str(e)}")
            finally:
                self._is_downloading = False

        threading.Thread(target=worker, daemon=True).start()

    def _show_download_error(self, message: str):
        """Error durante la descarga: mensaje claro y Reintentar."""
        if self._progress_bar:
            self._progress_bar.value = 0
            self._progress_bar.color = tk.status_color("error")
        if self._progress_text:
            self._progress_text.value = f"No se pudo actualizar: {message}"
            self._progress_text.color = tk.status_color("error")
        if self._download_btn:
            self._download_btn.disabled = False
            self._download_btn.text = "Reintentar"
            self._download_btn.icon = ft.Icons.REFRESH_ROUNDED
        for btn in (self._cancel_btn, self._skip_btn, self._remind_btn):
            if btn is not None:
                btn.disabled = False
        self.page.update()

    def _close_dialog(self):
        """Cierra el diálogo actual (solo el propio; no toca otros overlays)."""
        if self._dialog:
            try:
                self._dialog.open = False
                self.page.update()
                if self._dialog in self.page.overlay:
                    self.page.overlay.remove(self._dialog)
            except Exception:
                pass
            self._dialog = None


class UpdateChecker:
    """
    Verificador de actualizaciones que se integra en el menú de la aplicación.

    Proporciona un método simple para agregar la funcionalidad de
    actualización a cualquier vista. Respeta intervalo + skip/remind
    persistidos en %APPDATA%/Glosaap/update_state.json.
    """

    def __init__(
        self,
        page: ft.Page,
        current_version: str,
        github_repo: str = "tu-organizacion/glosaap",
        check_interval_hours: float = 24,
        banner_host: ft.Container | None = None,
    ):
        self.page = page
        self.banner_host = banner_host
        self.current_version = current_version
        self.github_repo = github_repo
        try:
            interval = float(check_interval_hours)
        except (TypeError, ValueError):
            interval = 24
        if interval <= 0:
            interval = 24
        self.check_interval_hours = interval
        self._update_dialog: UpdateDialog | None = None

    def create_menu_item(self) -> ft.PopupMenuItem:
        """Crea un item de menú para verificar actualizaciones"""
        return ft.PopupMenuItem(
            content=ft.Row([
                ft.Icon(ft.Icons.SYSTEM_UPDATE, size=18, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text("Buscar actualizaciones", size=13)
            ], spacing=8),
            on_click=lambda e: self.check_updates()
        )

    def create_button(self, compact: bool = False) -> ft.Control:
        """Crea un botón para verificar actualizaciones"""
        if compact:
            return ft.IconButton(
                icon=ft.Icons.SYSTEM_UPDATE,
                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                tooltip="Buscar actualizaciones",
                on_click=lambda e: self.check_updates()
            )
        else:
            return ft.TextButton(
                content=ft.Row([
                    ft.Icon(ft.Icons.SYSTEM_UPDATE, size=16),
                    ft.Text(f"v{self.current_version}", size=12)
                ], spacing=4),
                tooltip="Buscar actualizaciones",
                on_click=lambda e: self.check_updates()
            )

    def check_updates(self):
        """Abre el diálogo de verificación de actualizaciones (manual: ignora intervalo/skip/remind)."""
        self._update_dialog = UpdateDialog(
            page=self.page,
            current_version=self.current_version,
            github_repo=self.github_repo,
            banner_host=self.banner_host,
            auto_check=False
        )
        self._update_dialog.check_and_show()

    def check_updates_silent(self):
        """Verifica actualizaciones silenciosamente (muestra solo si hay actualización).

        Respeta skip_versions y remind_at (no muestra si aplica); el worker
        persiste last_check en el mismo state file.
        """
        self._update_dialog = UpdateDialog(
            page=self.page,
            current_version=self.current_version,
            github_repo=self.github_repo,
            banner_host=self.banner_host,
            auto_check=True
        )

    def is_due(self, now: float | None = None) -> bool:
        """True si toca verificar: pasó el intervalo y no hay remind activo."""
        try:
            ts = now if now is not None else time.time()
            state = load_update_state()
            try:
                last = float(state.get("last_check", 0) or 0)
            except (TypeError, ValueError):
                last = 0
            if is_remind_active(state, ts):
                return False
            return (ts - last) >= (self.check_interval_hours * 3600)
        except Exception:
            return False

    def check_on_startup(self) -> bool:
        """Verifica actualizaciones inmediatamente al iniciar la app.

        No espera el intervalo de 24 horas y no es bloqueado por remind_at
        o last_check previo. Si existe una versión más reciente en GitHub,
        muestra de inmediato el diálogo de actualización para que el usuario
        actualice antes de comenzar su jornada de trabajo.
        """
        try:
            self._update_dialog = UpdateDialog(
                page=self.page,
                current_version=self.current_version,
                github_repo=self.github_repo,
                banner_host=self.banner_host,
            auto_check=False,
            )

            def startup_worker():
                try:
                    logger.info("Verificando actualizaciones al inicio en GitHub (%s)...", self.github_repo)
                    release = self._update_dialog.update_service.check_for_updates()
                    try:
                        mark_check_now()
                    except Exception:
                        pass
                    if release:
                        logger.info("Actualización detectada al inicio: v%s", release.version)
                        self._update_dialog._release_info = release
                        self._update_dialog._run_on_ui(self._update_dialog.present_release, release)
                    else:
                        logger.debug("Al inicio: la app está al día en la versión %s", self.current_version)
                except Exception as ex:
                    logger.warning("No se pudo verificar actualización al inicio: %s", ex)

            import threading
            threading.Thread(target=startup_worker, daemon=True).start()
            return True
        except Exception as ex:
            logger.warning("Error iniciando check_on_startup: %s", ex)
            return False

    def maybe_check(self) -> bool:
        """Verifica si toca (intervalo + remind) y dispara check silencioso.

        Pensado para arranque y para llamadas periódicas en sesiones largas
        (p. ej. al volver al dashboard). No bloquea: el chequeo de red va en
        worker y la UI se programa en el hilo principal. Retorna True si
        disparó verificación, False si aún no toca.
        """
        try:
            if not self.is_due():
                return False
            # Toque optimista para no disparar N workers si se llama seguido
            # antes de que el worker persista su propio last_check.
            try:
                state = load_update_state()
                state["last_check"] = time.time()
                save_update_state(state)
            except Exception:
                pass
            self.check_updates_silent()
            return True
        except Exception as ex:
            try:
                logger.warning("maybe_check falló: %s", ex)
            except Exception:
                pass
            return False
