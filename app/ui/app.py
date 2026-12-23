"""
Aplicación Glosaap - Cliente IMAP con Flet (REFACTORIZADO)
Con soporte completo de temas claro/oscuro.

Bootstrap + inyección: crea servicios, estado (AppState) y vistas, y
delega TODA la navegación al NavigationController (canal único).
"""
import os
import sys
import threading
from datetime import datetime as _dt

import flet as ft
import pandas as pd

# Configurar path para imports - agregar el directorio raíz del proyecto
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Importar settings (configura Playwright automáticamente)

from app.config.settings import (
    APP_VERSION,
    AUTO_UPDATE_CONFIG,
    GITHUB_REPO,
    ensure_dir,
    get_homologador_path,
    get_output_dir,
    logger,
)
from app.service.email_service import EmailService
from app.ui import guide_content
from app.ui.app_state import AppState
from app.ui.business_logic import MessageFilter
from app.ui.components.alert_dialog import AlertDialog
from app.ui.components.guide_overlay import GuideOverlay
from app.ui.components.settings_dialog import show_settings_dialog
from app.ui.components.sidebar import AppSidebar
from app.ui.components.update_dialog import UpdateChecker
from app.ui.navigation import NavigationController
from app.ui.screens.eps_screen import EpsScreen
from app.ui.styles import (
    ThemeManager,
    get_window_size_for_view,
    resolve_window_size,
    save_window_size,
    update_colors,
)
from app.ui.views import DashboardView, LoginView, MessagesView, ToolsView
from app.ui.views.analytics_dashboard_view import AnalyticsDashboardView
from app.ui.views.homologacion_view import HomologacionView
from app.ui.views.homologador_manual_view import HomologadorManualView
from app.ui.views.method_selection_view import MethodSelectionView
from app.ui.views.mix_excel_view import MixExcelView
from app.ui.views.web_download_view import WebDownloadView

# Ruta de assets (carpeta con imágenes)
ASSETS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets"))


from app.core.date_utils import parse_email_date

# Alias por compatibilidad interna y tests
_parse_email_date = parse_email_date


def _latest_email_date_str(messages):
    """Retorna la fecha del correo más reciente como 'YYYY-MM-DD HH:MM:SS'."""
    dates = []
    for msg in messages or []:
        parsed = _parse_email_date((msg or {}).get('date'))
        if parsed is not None:
            dates.append(parsed)
    if not dates:
        return None
    return max(dates).strftime('%Y-%m-%d %H:%M:%S')


def _report_processing_to_api(codigo_eps: str, origen: str, files_count: int, resultado: dict, duracion: float):
    """Envía telemetría y lote a la API de Glosapp en segundo plano sin bloquear la UI."""
    try:
        from app.service.glosapp_api_client import api_client
        resumen = resultado.get("resumen") or {}
        try:
            total_reg = int(resumen.get("total_registros", 0) or 0)
        except (TypeError, ValueError):
            total_reg = 0
        try:
            hom = int(resumen.get("codigos_homologados", 0) or 0)
        except (TypeError, ValueError):
            hom = 0
        tasa = (hom / total_reg * 100) if total_reg > 0 else 0.0

        # Totales financieros para KPIs analíticos
        val_facturado = float(resumen.get("valor_total_facturado") or 0.0)
        val_objetado = float(resumen.get("valor_total_glosado") or resumen.get("valor_total_objetado") or resumen.get("total_glosa") or 0.0)
        if val_facturado == 0.0 and val_objetado > 0.0:
            val_facturado = val_objetado
        facturas_count = int(resumen.get("facturas_unicas") or files_count or 0)

        api_client.registrar_metricas({
            "modulo": "PROCESADOR",
            "fase_operacion": "HOMOLOGACION",
            "duracion_segundos": duracion,
            "cantidad_items": total_reg,
            "fue_exitosa": bool(resultado.get("success", False)),
            "mensaje_error": resultado.get("message") if not resultado.get("success") else None,
        })
        if resultado.get("success"):
            obj_file = resultado.get("objeciones_file") or resultado.get("output_file") or ""
            api_client.registrar_lote_completo({
                "codigo_eps": codigo_eps.upper(),
                "origen": origen,
                "nombre_archivo_objeciones": os.path.basename(str(obj_file)) if obj_file else None,
                "total_facturas": facturas_count,
                "total_registros_glosa": total_reg,
                "valor_total_facturado": val_facturado,
                "valor_total_objetado": val_objetado,
                "tasa_homologacion_pct": round(tasa, 2),
                "facturas": [],
            })
    except Exception as ex:
        logger.debug("No se pudo reportar lote a la API: %s", ex)


def _report_imap_download_to_api(count: int, duracion: float, eps_code: str):
    """Envía telemetría de búsqueda/descarga IMAP a la API en segundo plano."""
    try:
        from app.service.glosapp_api_client import api_client
        api_client.registrar_metricas({
            "modulo": "IMAP_CORREO",
            "fase_operacion": f"DESCARGA_{eps_code.upper()}",
            "duracion_segundos": duracion,
            "cantidad_items": count,
            "fue_exitosa": True,
        })
    except Exception as ex:
        logger.debug("No se pudo reportar descarga a la API: %s", ex)


def _open_folder_in_explorer(folder_path):
    """Abre una carpeta en el explorador (único punto; las vistas no llaman subprocess).

    Delega al servicio de SO en la capa bootstrap, no desde vistas.
    """
    if not folder_path:
        return
    try:
        if sys.platform.startswith("win"):
            try:
                os.startfile(folder_path)  # type: ignore[attr-defined]
                return
            except Exception:
                pass
        import subprocess as _sp
        _sp.Popen(f'explorer "{folder_path}"')
    except Exception as ex:
        logger.warning("No se pudo abrir carpeta %s: %s", folder_path, ex)


def _open_file_default(file_path):
    """Abre un archivo con la app por defecto (único punto; las vistas no llaman subprocess).

    Usado por el botón "Ver no homologados" del resumen post-procesado.
    """
    if not file_path:
        return False
    try:
        if sys.platform.startswith("win"):
            try:
                os.startfile(file_path)  # type: ignore[attr-defined]
                return True
            except Exception:
                pass
        import subprocess as _sp
        if sys.platform.startswith("darwin"):
            _sp.Popen(["open", file_path])
        else:
            _sp.Popen(["xdg-open", file_path])
        return True
    except Exception as ex:
        logger.warning("No se pudo abrir archivo %s: %s", file_path, ex)
        return False


def main(page: ft.Page):
    """Función principal de la aplicación (bootstrap + inyección)"""

    # ==================== CONFIGURACIÓN INICIAL ====================
    page.title = "Glosaap"
    # Restaura el tamaño manual guardado (clave glosaap_window) si existe;
    # si no, usa el tamaño consistente de WINDOW_SIZES para login.
    try:
        _init_width, _init_height = resolve_window_size(page, "login")
    except Exception:
        _init_width, _init_height = get_window_size_for_view("login")
    page.window.width = _init_width
    page.window.height = _init_height
    # Nota: Flet no soporta window_min_width/height directamente
    # El tamaño mínimo lo gestiona NavigationController por vista.

    # Estado global único (fuente de verdad para NavigationController)
    ui_state = AppState()

    # Rastrea si un TextField tiene el foco (para no robar ESC mientras
    # el usuario escribe). Se actualiza encadenando on_focus/on_blur de
    # los campos conocidos tras crear las vistas (sin tocar las vistas).
    focus_state = {"textfield_focused": False}

    def _has_open_dialog():
        """True si hay algún diálogo/control modal abierto en overlay.

        Revisa page.overlay (en Flet 0.27.6 es el offstage donde
        page.open() coloca los AlertDialog/FilePicker/DatePicker).
        Cierra solo su diálogo el llamador; aquí solo se detecta.
        """
        try:
            overlay = getattr(page, "overlay", None) or []
            for control in list(overlay):
                try:
                    if getattr(control, "open", False):
                        return True
                except Exception:
                    continue
        except Exception:
            pass
        return False

    def _persist_window_size(view_name=None, width=None, height=None):
        """Guarda el tamaño actual en client_storage (nunca lanza)."""
        try:
            name = view_name or getattr(ui_state, "current_view", None) or "login"
            w = width
            h = height
            if w is None or h is None:
                try:
                    w = page.window.width
                    h = page.window.height
                except Exception:
                    return False
            return save_window_size(page, name, w, h)
        except Exception:
            return False

    def _on_window_resized(e):
        """Guarda el tamaño manual al redimensionar (hilo principal)."""
        try:
            width = getattr(e, "width", None)
            height = getattr(e, "height", None)
            if width is None or height is None:
                width = page.window.width
                height = page.window.height
            _persist_window_size(width=width, height=height)
        except Exception:
            pass

    def _on_page_close(e):
        """Guarda el tamaño final al cerrar (hilo principal)."""
        try:
            _persist_window_size()
        except Exception:
            pass

    try:
        page.on_resized = _on_window_resized
    except Exception:
        pass
    try:
        page.on_close = _on_page_close
    except Exception:
        pass
    try:
        _prev_window_handler = getattr(page.window, "on_event", None)

        def _window_event_handler(e):
            try:
                etype = str(getattr(e, "type", "") or "").upper()
                if "RESIZ" in etype or "MOVE" in etype:
                    _persist_window_size()
                elif "CLOSE" in etype:
                    _persist_window_size()
            except Exception:
                pass
            try:
                if callable(_prev_window_handler):
                    _prev_window_handler(e)
            except Exception:
                pass

        page.window.on_event = _window_event_handler
    except Exception:
        pass

    # Atajos de teclado: F5 refresca la vista actual, ESC vuelve atrás.
    def handle_keyboard(e):
        """Maneja los atajos de teclado (hilo principal: page.update OK)."""
        try:
            key = getattr(e, "key", "")
            if key == "F5":
                try:
                    refresh_current_view()
                except Exception:
                    pass
                return
            if key == "Escape":
                # No robar ESC a diálogos modales ni a campos de texto.
                try:
                    if _has_open_dialog():
                        return
                except Exception:
                    pass
                try:
                    if focus_state.get("textfield_focused"):
                        return
                except Exception:
                    pass
                try:
                    go_back()
                except Exception:
                    pass
        except Exception:
            pass

    page.on_keyboard_event = handle_keyboard

    # Inicializar el sistema de temas
    ThemeManager.init(page)
    update_colors()  # Actualizar diccionario COLORS global

    page.padding = 0
    # Icono de la ventana (ruta absoluta)
    icon_path = os.path.join(ASSETS_DIR, "icons", "app_logo.png")
    if os.path.exists(icon_path):
        page.window.icon = icon_path

    # ==================== SERVICIOS ====================
    email_service = EmailService()

    # Guía interactiva (tour primera vez + ayuda por vista + cinta de pasos).
    guide_overlay = GuideOverlay(page)

    def show_guide_for(view_key=None):
        """Muestra la ayuda de la vista actual (hilo principal)."""
        key = view_key or ui_state.current_view
        guide_overlay.show_help(key, on_flash=flash_guide_targets)

    def show_eps_guide_for(eps_key_or_info=None):
        """Muestra las reglas de procesamiento de una EPS (hilo principal)."""
        target = eps_key_or_info or ui_state.selected_eps
        guide_overlay.show_eps_help(target)

    def flash_guide_targets(names):
        """Parpadea los controles mencionados por la ayuda (focus guiado)."""
        try:
            for name in (names or []):
                if name == "checklist":
                    messages_view.flash_checklist()
                elif name == "process":
                    messages_view.flash_process_button()
        except Exception:
            pass

    def replay_tour():
        """Relanza el tour completo a pedido (ignora el "no volver a mostrar")."""
        guide_overlay.start(
            list(guide_content.TOUR_STEPS), storage_key=guide_content.STORAGE_KEY
        )

    # ==================== NAVEGACIÓN (canal único) ====================
    # El controlador se crea tras las vistas; los wrappers resuelven tarde
    # (late binding) para que los callbacks de las vistas siempre pasen por él.
    nav_holder = {"controller": None}
    # Holder del verificador de updates (se inyecta tras crearlo; permite
    # re-verificar en sesiones largas sin acoplar navegación <-> updates).
    update_holder = {"checker": None}

    def _nav():
        return nav_holder["controller"]

    def go_to_login(logout=False):
        """Navega a login vía NavigationController."""
        if logout:
            try:
                from app.service.glosapp_api_client import api_client
                threading.Thread(target=api_client.cerrar_sesion, daemon=True).start()
            except Exception:
                pass
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_login(logout=logout)

    def go_to_method_selection():
        """Navega a selección de método vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_method_selection()

    def go_to_dashboard():
        """Navega al dashboard vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_dashboard()
        # Sesiones largas: re-verifica actualización cuando toca (no bloquea).
        try:
            _chk = update_holder.get("checker")
            if _chk is not None and hasattr(_chk, "maybe_check"):
                _chk.maybe_check()
        except Exception:
            pass
        # Tour de primera vez (solo arranca una vez; el resto es no-op).
        try:
            guide_overlay.maybe_start_tour()
        except Exception:
            pass

    def go_to_tools():
        """Navega a herramientas vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_tools()

    def go_to_homologacion():
        """Navega a homologación vía NavigationController (back -> tools)."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_homologacion()

    def go_to_mix_excel():
        """Navega a Mix Excel vía NavigationController (back -> tools)."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_mix_excel()

    def go_to_homologador_manual():
        """Navega a homologador manual vía NavigationController (back -> tools)."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_homologador_manual()

    def go_to_web_download():
        """Navega a descarga web vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_web_download()

    def go_to_analytics():
        """Navega al dashboard analítico vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_analytics()

    def go_to_telemetria():
        """Navega a la seccion de rendimiento y telemetria."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_telemetria()

    def go_to_informe_glosas():
        """Navega a la seccion independiente de Informe de Glosas."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_informe_glosas()

    def open_portal_web():
        """Abre el Portal Web local de informes en el navegador."""
        import webbrowser

        from app.ui.components.loading_overlay import ToastNotification

        # GLOSA_WEB_PORTAL_URL fuerza una URL (p. ej. el dev server de Next en :3015).
        # Sin ella, la app levanta su propio portal (API + web/out) en este PC.
        portal_url = os.getenv("GLOSA_WEB_PORTAL_URL", "").strip()
        if portal_url:
            webbrowser.open(portal_url)
            ToastNotification(page).info(f"Abriendo Portal Web en {portal_url}")
            return

        def _abrir() -> None:
            from app.service.web_portal_server import PortalWebError, asegurar_portal

            try:
                url = asegurar_portal()
            except PortalWebError as err:
                logger.warning("Portal Web no disponible: %s", err)
                ToastNotification(page).error(str(err), duration=6000)
                return
            except Exception as err:
                logger.exception("Error iniciando el Portal Web")
                ToastNotification(page).error(f"No se pudo iniciar el Portal Web: {err}")
                return
            webbrowser.open(url)
            ToastNotification(page).success(f"Portal Web abierto en {url}")

        ToastNotification(page).info("Iniciando Portal Web...")
        threading.Thread(target=_abrir, name="abrir-portal-web", daemon=True).start()

    def go_to_eps_selection():
        """Navega a selección de EPS vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_eps_selection()

    def go_to_messages():
        """Navega a mensajes vía NavigationController."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_to_messages()

    def go_back():
        """Retrocede según mapa único (messages->eps->dashboard, etc.)."""
        ctl = _nav()
        if ctl is None:
            return
        ctl.go_back()

    # ==================== FUNCIONES DE NEGOCIO ====================

    def handle_login_success():
        """Callback cuando el login es exitoso - ir directo al Dashboard principal con sidebar"""
        try:
            page.window.maximized = True
            page.update()
        except Exception:
            pass
        try:
            from app.service.glosapp_api_client import api_client
            threading.Thread(target=api_client.abrir_sesion, daemon=True).start()
        except Exception:
            pass
        go_to_dashboard()

    def on_email_method():
        """Callback cuando se selecciona método de correo"""
        go_to_dashboard()

    def on_web_method():
        """Callback cuando se selecciona método web"""
        go_to_web_download()

    def on_dashboard_action(action_key):
        """Callback cuando se selecciona una acción del dashboard"""
        # Verificar si la funcionalidad está implementada
        funciones_en_desarrollo = {
            "evitar": "Evitar Glosa",
            "responder": "Responder Glosa"
        }

        if action_key in funciones_en_desarrollo:
            nombre_funcion = funciones_en_desarrollo[action_key]

            def _cerrar_dialogo(e):
                page.close(dialog)

            # Mostrar alerta usando overlay (Flet moderno)
            dialog = ft.AlertDialog(
                modal=True,
                title=ft.Text("En desarrollo"),
                content=ft.Text(f"'{nombre_funcion}' estará disponible próximamente."),
                actions=[ft.TextButton("OK", on_click=_cerrar_dialogo)]
            )

            page.open(dialog)
            return

        # Funcionalidad implementada - continuar normalmente
        ui_state.dashboard_action = action_key
        go_to_eps_selection()

    def on_eps_selected(eps_info, date_from, date_to):
        """Callback cuando se selecciona una EPS"""
        ui_state.set_eps(eps_info, date_from, date_to)

        logger.debug("EPS seleccionada: %s | filter=%s | pattern=%s",
                     eps_info.get('name'), eps_info.get('filter'),
                     eps_info.get('subject_pattern'))

        # LIMPIAR sesión anterior antes de nueva búsqueda
        # (no borra archivos físicos, solo la lista de archivos de esta búsqueda)
        logger.debug("Limpiando archivos de busquedas anteriores...")
        email_service.clear_session()

        search_info = ui_state.get_search_info()

        # Configurar botón de procesamiento según la EPS (ft.Colors.*, sin hex)
        eps_filter = ui_state.get_eps_filter()
        if eps_filter == "mutualser":
            messages_view.show_process_button(True)
            messages_view.process_eps_btn.text = " Procesar MUTUALSER"
            messages_view.process_eps_btn.style = ft.ButtonStyle(
                color=ft.Colors.WHITE,
                bgcolor=ft.Colors.BLUE,
            )
            messages_view.process_eps_btn.data = "mutualser"
        elif eps_filter == "coosalud":
            messages_view.show_process_button(True)
            messages_view.process_eps_btn.text = " Procesar COOSALUD"
            messages_view.process_eps_btn.style = ft.ButtonStyle(
                color=ft.Colors.WHITE,
                bgcolor=ft.Colors.BLUE,
            )
            messages_view.process_eps_btn.data = "coosalud"
        elif eps_filter == "sanitas":
            messages_view.show_process_button(True)
            messages_view.process_eps_btn.text = " Procesar SANITAS"
            messages_view.process_eps_btn.style = ft.ButtonStyle(
                color=ft.Colors.WHITE,
                bgcolor=ft.Colors.BLUE,
            )
            messages_view.process_eps_btn.data = "sanitas"
        elif eps_filter == "previsora":
            messages_view.show_process_button(True)
            messages_view.process_eps_btn.text = " Procesar PREVISORA"
            messages_view.process_eps_btn.style = ft.ButtonStyle(
                color=ft.Colors.WHITE,
                bgcolor=ft.Colors.BLUE,
            )
            messages_view.process_eps_btn.data = "previsora"
        else:
            messages_view.show_process_button(False)

        # Navegar y cargar mensajes
        go_to_messages()
        load_messages(search_info)

    def filter_messages_by_eps(messages):
        """Filtra mensajes según la EPS (delega a business_logic.MessageFilter)."""
        return MessageFilter.filter_by_eps(messages, ui_state.selected_eps)

    def load_messages(search_info=""):
        """Carga mensajes del servidor y descarga adjuntos automáticamente"""
        def worker():
            load_seq = messages_view.new_generation()
            t_start_load = _dt.now()
            try:
                # IMPORTANTE: Limpiar archivos antiguos para que los nuevos tengan metadatos frescos
                logger.debug("Limpiando archivos temporales antiguos...")
                try:
                    email_service.attachment_service.clear_all(delete_files=True)
                    logger.debug("Archivos antiguos limpiados. Listos para nueva descarga.")
                except Exception as e:
                    logger.warning("Error limpiando temporales: %s", e)

                messages_view.refresh_checklist(0, 0, False)
                messages_view.set_loading(True, "Buscando correos...")

                all_msgs = []
                # Dedupe por ID de mensaje dentro de esta búsqueda.
                seen_ids = set()

                def on_found(msg):
                    if messages_view.is_cancelled(load_seq):
                        return
                    all_msgs.append(msg)
                    # Filtrar en tiempo real (lógica centralizada en MessageFilter)
                    filtered = filter_messages_by_eps(all_msgs)
                    # Mostrar mensajes en tiempo real
                    messages_view.show_messages(filtered, search_info)
                    messages_view.set_loading(True, f"Encontrados {len(all_msgs)} correo(s), mostrando {len(filtered)} filtrados...")

                    # Descargar adjuntos solo si matchea la EPS y no es duplicado.
                    if msg in filtered and not messages_view.is_cancelled(load_seq):
                        if not MessageFilter.matches(msg, ui_state.selected_eps):
                            logger.debug(
                                "Se omite descarga (no matchea EPS): %s",
                                str(msg.get("subject") or "")[:60],
                            )
                            return
                        # Dedupe por ID (el asunto se repite entre correos,
                        # ej. Sanitas usa asunto idéntico siempre).
                        if MessageFilter.registrar_descarga(seen_ids, msg):
                            logger.debug(
                                "Correo ya procesado, se omite descarga: %s",
                                str(msg.get("subject") or "")[:60],
                            )
                            return
                        msg_id = msg.get("id")
                        if msg_id:
                            messages_view.update_message_status(msg_id, "Descargando...")
                            try:
                                email_date_str = None
                                parsed = _parse_email_date(msg.get('date'))
                                if parsed is not None:
                                    email_date_str = parsed.strftime('%Y-%m-%d %H:%M:%S')

                                # Descargar con la fecha del correo
                                files = email_service.download_message_attachments(msg_id, email_date=email_date_str)

                                if files:
                                    messages_view.update_message_status(msg_id, f"{len(files)} archivo(s)")
                                else:
                                    messages_view.update_message_status(msg_id, "Sin adjuntos")
                            except Exception as e:
                                error_msg = str(e)
                                # Mostrar mensaje corto en UI, detalle en logs
                                if "No se pudo descargar" in error_msg or "timeout" in error_msg.lower():
                                    messages_view.update_message_status(msg_id, "Error de descarga", is_error=True)
                                elif "No tiene adjuntos" in error_msg:
                                    messages_view.update_message_status(msg_id, "Sin adjuntos")
                                else:
                                    messages_view.update_message_status(msg_id, "Error", is_error=True)
                                logger.warning("Error procesando correo %s: %s", msg_id, error_msg)

                # Palabra clave de búsqueda según EPS (centralizada en MessageFilter)
                search_keyword = MessageFilter.get_search_keyword(ui_state.selected_eps)
                logger.debug("Palabra clave seleccionada: '%s'", search_keyword)
                # Remitente a nivel IMAP (opcional): si la EPS tiene sender_filter
                # se envía como FROM para no descargar de más. Mismo flujo para
                # todas las EPS (dedupe + matches() sin rama especial).
                _eps_sel = ui_state.selected_eps or {}
                if isinstance(_eps_sel, dict):
                    _from_addr = (_eps_sel.get("sender_filter") or None)
                else:
                    _from_addr = (getattr(_eps_sel, "sender_filter", None) or None)

                # Buscar con filtro de fechas (timeout aumentado para búsquedas grandes)
                email_service.search_messages(
                    search_keyword,
                    limit=None,  # Sin límite - busca todos
                    timeout=120,  # 2 minutos de timeout
                    on_found=on_found,
                    date_from=ui_state.date_from,
                    date_to=ui_state.date_to,
                    from_addr=_from_addr
                )

                # Cancelado entre pasos: abortar limpio sin aplicar resultados tardíos
                if messages_view.is_cancelled(load_seq):
                    messages_view.set_loading(False, "Procesado cancelado")
                    messages_view.show_toast("Procesado cancelado", is_success=False)
                    return

                # Filtrar por EPS (filtrado final)
                msgs = filter_messages_by_eps(all_msgs)
                ui_state.found_messages = msgs

                # Mostrar mensajes finales
                messages_view.show_messages(msgs, search_info)

                # Ocultar controles de descarga manual - no son necesarios
                messages_view.show_download_controls(False)

                excel_count = len(email_service.get_excel_files())
                messages_view.refresh_checklist(len(msgs), excel_count, False)
                try:
                    t_duracion = (_dt.now() - t_start_load).total_seconds()
                    eps_cod = (ui_state.selected_eps or {}).get("filter") or "GENERAL"
                    threading.Thread(
                        target=_report_imap_download_to_api,
                        args=(excel_count, t_duracion, eps_cod),
                        daemon=True,
                    ).start()
                except Exception:
                    pass
                if msgs:
                    messages_view.set_loading(False, f"{len(msgs)} correo(s) | {excel_count} Excel listos para procesar")

                    # Mostrar diálogo de búsqueda completada
                    eps_name = (ui_state.selected_eps or {}).get("name", "")
                    date_range = ""
                    if ui_state.date_from and ui_state.date_to:
                        date_range = f"{ui_state.date_from.strftime('%d/%m/%Y')} - {ui_state.date_to.strftime('%d/%m/%Y')}"

                    AlertDialog.show_search_complete(
                        page=page,
                        total_found=len(all_msgs),
                        filtered_count=len(msgs),
                        excel_count=excel_count,
                        eps_name=eps_name,
                        date_range=date_range
                    )
                else:
                    messages_view.set_loading(False, "No hay resultados")
                    messages_view.show_download_controls(False)
                    AlertDialog.show_info(
                        page=page,
                        title="Sin resultados",
                        message=f"No se encontraron correos de {(ui_state.selected_eps or {}).get('name', 'la EPS seleccionada')} en el rango de fechas especificado."
                    )

            except Exception as ex:
                if messages_view.is_cancelled(load_seq):
                    messages_view.set_loading(False, "Procesado cancelado")
                    return
                messages_view.set_loading(False, f"Error: {str(ex)}")
                AlertDialog.show_error(
                    page=page,
                    title="Error en la búsqueda",
                    message=f"Ocurrió un error al buscar correos:\n\n{str(ex)}"
                )

        threading.Thread(target=worker, daemon=True).start()

    def download_selected_messages():
        """Descarga adjuntos de los mensajes seleccionados"""
        def worker():
            dl_seq = messages_view.new_generation()
            try:
                selected_ids = messages_view.get_selected_messages()
                if not selected_ids:
                    return

                messages_view.download_selected_btn.disabled = True
                # El refresh lo hace set_loading/update_message_status (sin page.update directo)
                messages_view.set_loading(True, f"Descargando adjuntos de {len(selected_ids)} correo(s)...")

                downloaded = 0
                total_files = 0
                seen_ids = set()

                for msg in ui_state.found_messages:
                    if messages_view.is_cancelled(dl_seq):
                        break
                    if msg.get("id") in selected_ids:
                        if not MessageFilter.matches(msg, ui_state.selected_eps):
                            logger.debug(
                                "Se omite descarga manual (no matchea EPS): %s",
                                str(msg.get("subject") or "")[:60],
                            )
                            continue
                        if MessageFilter.registrar_descarga(seen_ids, msg):
                            logger.debug(
                                "Correo ya descargado en esta pasada, se omite: %s",
                                str(msg.get("subject") or "")[:60],
                            )
                            continue
                        messages_view.update_message_status(msg["id"], "Descargando...")

                        try:
                            parsed = _parse_email_date(msg.get('date'))
                            email_date_str = (
                                parsed.strftime('%Y-%m-%d %H:%M:%S')
                                if parsed is not None else None
                            )
                            files = email_service.download_message_attachments(
                                msg["id"], email_date=email_date_str
                            )
                            downloaded += 1

                            if files:
                                total_files += len(files)
                                messages_view.update_message_status(
                                    msg["id"],
                                    f"{len(files)} archivo(s)"
                                )
                            else:
                                messages_view.update_message_status(msg["id"], "Sin adjuntos")
                        except Exception:
                            messages_view.update_message_status(msg["id"], "Error", is_error=True)

                messages_view.download_selected_btn.disabled = False
                if messages_view.is_cancelled(dl_seq):
                    messages_view.set_loading(False, "Procesado cancelado")
                    messages_view.show_toast("Procesado cancelado", is_success=False)
                    return
                messages_view.set_loading(False, f"Descargados {total_files} archivo(s) de {downloaded} correo(s)")

            except Exception as ex:
                messages_view.download_selected_btn.disabled = False
                if messages_view.is_cancelled(dl_seq):
                    messages_view.set_loading(False, "Procesado cancelado")
                    return
                messages_view.set_loading(False, f"Error: {str(ex)}")

        threading.Thread(target=worker, daemon=True).start()

    def process_eps_files():
        """Procesa archivos de una EPS (hilo principal deshabilita botón; worker no usa page.update directo)"""
        # Deshabilitar botón INMEDIATAMENTE al entrar (hilo principal: page.update OK)
        messages_view.process_eps_btn.disabled = True
        page.update()

        def worker():
            proc_seq = messages_view.new_generation()
            try:
                eps_type = messages_view.process_eps_btn.data
                if not eps_type:
                    messages_view.process_eps_btn.disabled = False
                    # Refresca vía canal de la vista (su show_process_button hace page.update)
                    messages_view.show_process_button(True)
                    return

                messages_view.set_processing(True, f"Procesando {eps_type.upper()}...")

                if eps_type == "mutualser":
                    # Usar session_only=True para procesar solo archivos de esta búsqueda
                    excel_files = email_service.get_excel_files(session_only=True)

                    # Verificación simple - solo verificar si hay archivos
                    if not excel_files:
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "No hay archivos Excel para procesar")

                        # Mostrar diálogo informativo
                        AlertDialog.show_warning(
                            page=page,
                            title="Sin archivos para procesar",
                            message="No se descargaron archivos Excel en esta búsqueda.\n\nPrimero descarga los adjuntos de los correos."
                        )
                        return

                    # Procesar TODOS los archivos Excel encontrados sin confirmación
                    logger.info("Procesando %s archivos Excel automaticamente", len(excel_files))
                    messages_view.set_processing(True, f"Procesando {len(excel_files)} archivo(s) Excel...")

                    email_date = _latest_email_date_str(ui_state.found_messages)
                    t_proc_start = _dt.now()
                    resultado = email_service.procesar_mutualser(email_date=email_date)
                    t_proc_dur = (_dt.now() - t_proc_start).total_seconds()
                    threading.Thread(
                        target=_report_processing_to_api,
                        args=("MUTUALSER", "IMAP_CORREO", len(excel_files), resultado, t_proc_dur),
                        daemon=True,
                    ).start()

                    # Cancelado durante el procesado (no divisible): no aplicar tardíos
                    if messages_view.is_cancelled(proc_seq):
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "Procesado cancelado")
                        messages_view.show_toast("Procesado cancelado", is_success=False)
                        messages_view.show_process_button(True)
                        return

                    if resultado['success']:
                        resumen = resultado['resumen']
                        msg = "¡Archivos generados!\n"
                        msg += f"Archivo: {resultado['output_file']}\n"
                        if resultado.get('objeciones_file'):
                            msg += f"Objeciones: {resultado['objeciones_file']}\n"
                        msg += f"Resumen: {resumen['total_registros']} registros | {resumen['codigos_homologados']} homologados"
                        messages_view.set_processing(False, msg)
                        messages_view.processing_status.color = ft.Colors.GREEN

                        # Mostrar diálogo de procesamiento completado (resumen post-procesado)
                        output_files = [resultado['output_file']]
                        if resultado.get('objeciones_file'):
                            output_files.append(resultado['objeciones_file'])

                        _mutualser_output = str(resultado['output_file'])
                        messages_view.refresh_checklist(len(ui_state.found_messages), len(excel_files), True)
                        _objeciones_output = str(resultado.get('objeciones_file') or "")
                        try:
                            _total = int(resumen.get('total_registros', 0) or 0)
                        except (TypeError, ValueError):
                            _total = 0
                        try:
                            _hom = int(resumen.get('codigos_homologados', 0) or 0)
                        except (TypeError, ValueError):
                            _hom = 0
                        resumen_summary = dict(resumen)
                        resumen_summary['no_homologados'] = max(_total - _hom, 0) if _total else 0
                        resumen_summary['output_dir'] = os.path.dirname(_mutualser_output)

                        def open_output_folder():
                            _open_folder_in_explorer(os.path.dirname(_mutualser_output))

                        def open_non_homologated():
                            if _objeciones_output and os.path.exists(_objeciones_output):
                                if not _open_file_default(_objeciones_output):
                                    AlertDialog.show_info(
                                        page=page,
                                        title="No homologados",
                                        message=f"Hay {resumen_summary['no_homologados']} registro(s) no homologados.\n\nArchivo:\n{_objeciones_output}",
                                    )
                            else:
                                AlertDialog.show_info(
                                    page=page,
                                    title="No homologados",
                                    message=f"Hay {resumen_summary['no_homologados']} registro(s) no homologados.",
                                )

                        AlertDialog.show_processing_complete(
                            page=page,
                            eps_name="MUTUALSER",
                            stats=resumen_summary,
                            output_files=output_files,
                            on_open_folder=open_output_folder,
                            on_view_non_homologated=open_non_homologated if resumen_summary['no_homologados'] > 0 else None
                        )
                    else:
                        messages_view.set_processing(False, f"Error: {resultado['message']}")
                        messages_view.processing_status.color = ft.Colors.RED

                        AlertDialog.show_error(
                            page=page,
                            title="Error al procesar",
                            message=f"No se pudo procesar los archivos:\n\n{resultado['message']}"
                        )

                    messages_view.process_eps_btn.disabled = False
                    # Refresca vía canal de la vista (set_processing/show hacen page.update)
                    messages_view.show_process_button(True)

                elif eps_type == "coosalud":
                    from app.service.processors import CoosaludProcessor

                    # Obtener archivos Excel de ESTA SESIÓN (excluyendo devoluciones)
                    excel_files = email_service.get_excel_files(exclude_devoluciones=True, session_only=True)
                    if not excel_files:
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "No hay archivos Excel para procesar")

                        AlertDialog.show_warning(
                            page=page,
                            title="Sin archivos para procesar",
                            message="No se descargaron archivos Excel de GLOSAS en esta búsqueda.\n\nPrimero descarga los adjuntos de los correos."
                        )
                        return

                    logger.info("COOSALUD procesando %s archivos Excel (devoluciones excluidas)", len(excel_files))
                    messages_view.set_processing(True, f"Procesando {len(excel_files)} archivo(s) Excel...")

                    # Configurar procesador con homologador de Coosalud
                    homologador_path = get_homologador_path("coosalud")
                    output_dir = get_output_dir("Coosalud")

                    # Delegar creación del directorio al servicio de configuración
                    if not os.path.exists(output_dir):
                        if ensure_dir(output_dir):
                            logger.debug("COOSALUD directorio de salida creado: %s", output_dir)
                        else:
                            logger.warning("COOSALUD error al crear directorio: %s", output_dir)

                    # Fecha del correo más reciente (helper centralizado)
                    email_date = _latest_email_date_str(ui_state.found_messages)
                    if email_date:
                        logger.debug("COOSALUD fecha del correo extraida: %s", email_date)
                    else:
                        logger.warning("COOSALUD sin fecha extraible de %s mensajes", len(ui_state.found_messages))

                    t_proc_start = _dt.now()
                    processor = CoosaludProcessor(homologador_path=homologador_path)
                    result_data, message = processor.process_glosas(
                        excel_files,
                        output_dir=output_dir,
                        email_date=email_date,
                        attachment_service=email_service.attachment_service
                    )
                    t_proc_dur = (_dt.now() - t_proc_start).total_seconds()

                    # Cancelado durante el procesado (no divisible): no aplicar tardíos
                    if messages_view.is_cancelled(proc_seq):
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "Procesado cancelado")
                        messages_view.show_toast("Procesado cancelado", is_success=False)
                        messages_view.show_process_button(True)
                        return

                    # Rehabilitar botón después de procesar
                    messages_view.process_eps_btn.disabled = False

                    if result_data:
                        messages_view.set_processing(False, str(message))
                        messages_view.processing_status.color = ft.Colors.GREEN

                        # Preparar estadísticas desde los DataFrames (resumen post-procesado)
                        total_detalles = len(result_data.get('detalle', [])) if isinstance(result_data, dict) else 0
                        total_glosas = len(result_data.get('glosa', [])) if isinstance(result_data, dict) else 0

                        _coosalud_total = total_detalles + total_glosas
                        _coosalud_hom = 0
                        try:
                            _detalle_df = result_data.get('detalle') if isinstance(result_data, dict) else None
                            if _detalle_df is not None and hasattr(_detalle_df, 'columns') and "Codigo homologado DGH" in _detalle_df.columns:
                                _coosalud_hom = int((_detalle_df["Codigo homologado DGH"] != "").sum())
                        except Exception:
                            _coosalud_hom = 0

                        _coosalud_val_fact = 0.0
                        _coosalud_val_obj = 0.0
                        try:
                            if _detalle_df is not None and not _detalle_df.empty:
                                for c in _detalle_df.columns:
                                    c_str = str(c).lower()
                                    if "valor" in c_str and ("fact" in c_str or "total" in c_str) and "glos" not in c_str:
                                        _coosalud_val_fact = float(pd.to_numeric(_detalle_df[c], errors="coerce").fillna(0).sum())
                                        break
                                for c in _detalle_df.columns:
                                    c_str = str(c).lower()
                                    if "valor" in c_str and ("glos" in c_str or "obj" in c_str):
                                        _coosalud_val_obj = float(pd.to_numeric(_detalle_df[c], errors="coerce").fillna(0).sum())
                                        break
                        except Exception:
                            pass

                        stats = {
                            'archivos_procesados': len(excel_files),
                            'total_registros': _coosalud_total,
                            'codigos_homologados': _coosalud_hom,
                            'no_homologados': max(_coosalud_total - _coosalud_hom, 0) if _coosalud_total else 0,
                            'output_dir': str(output_dir),
                            'valor_total_facturado': round(_coosalud_val_fact, 2),
                            'valor_total_glosado': round(_coosalud_val_obj, 2),
                            'valor_total_objetado': round(_coosalud_val_obj, 2),
                        }

                        # Extraer nombre del archivo del mensaje
                        output_files = []
                        if "Guardado en:" in message:
                            for line in message.split('\n'):
                                if "Guardado en:" in line or "COOSALUD_GLOSAS_" in line:
                                    # Extraer ruta del archivo
                                    path = line.split(":")[-1].strip() if ":" in line else ""
                                    if path and os.path.exists(path):
                                        output_files.append(path)

                        _coosalud_dir = str(output_dir)
                        messages_view.refresh_checklist(len(ui_state.found_messages), len(excel_files), True)
                        _coosalud_no_hom = int(stats.get('no_homologados', 0) or 0)

                        def open_coosalud_folder():
                            _open_folder_in_explorer(_coosalud_dir)

                        def open_coosalud_non_homologated():
                            AlertDialog.show_info(
                                page=page,
                                title="No homologados",
                                message=f"Hay {_coosalud_no_hom} registro(s) no homologados.\n\nRevisa el Excel generado en:\n{_coosalud_dir}",
                            )

                        threading.Thread(
                            target=_report_processing_to_api,
                            args=("COOSALUD", "IMAP_CORREO", len(excel_files), {"success": True, "resumen": stats, "output_file": str(output_dir)}, t_proc_dur),
                            daemon=True,
                        ).start()

                        AlertDialog.show_processing_complete(
                            page=page,
                            eps_name="COOSALUD",
                            stats=stats,
                            output_files=output_files if output_files else [f"{output_dir}"],
                            on_open_folder=open_coosalud_folder,
                            on_view_non_homologated=open_coosalud_non_homologated if _coosalud_no_hom > 0 else None
                        )
                    else:
                        messages_view.set_processing(False, f"Error: {message}")
                        messages_view.processing_status.color = ft.Colors.RED

                        AlertDialog.show_error(
                            page=page,
                            title="Error al procesar",
                            message=message
                        )

                    # Refresca vía canal de la vista
                    messages_view.show_process_button(True)

                elif eps_type == "sanitas":
                    # Usar session_only=True para procesar solo archivos de esta búsqueda
                    excel_files = email_service.get_excel_files(exclude_devoluciones=True, session_only=True)

                    # Verificación simple - solo verificar si hay archivos
                    if not excel_files:
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "No hay archivos Excel para procesar")

                        # Mostrar diálogo informativo
                        AlertDialog.show_warning(
                            page=page,
                            title="Sin archivos para procesar",
                            message="No se descargaron archivos Excel de GLOSAS en esta búsqueda.\n\nPrimero descarga los adjuntos de los correos."
                        )
                        return

                    logger.info("SANITAS procesando %s archivos Excel (devoluciones excluidas)", len(excel_files))
                    messages_view.set_processing(True, f"Procesando {len(excel_files)} archivo(s) Excel...")

                    # Fecha del correo más reciente (helper centralizado)
                    email_date = _latest_email_date_str(ui_state.found_messages)
                    t_proc_start = _dt.now()
                    resultado = email_service.procesar_sanitas(email_date=email_date)
                    t_proc_dur = (_dt.now() - t_proc_start).total_seconds()
                    threading.Thread(
                        target=_report_processing_to_api,
                        args=("SANITAS", "IMAP_CORREO", len(excel_files), resultado, t_proc_dur),
                        daemon=True,
                    ).start()

                    # Cancelado durante el procesado (no divisible): no aplicar tardíos
                    if messages_view.is_cancelled(proc_seq):
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "Procesado cancelado")
                        messages_view.show_toast("Procesado cancelado", is_success=False)
                        messages_view.show_process_button(True)
                        return

                    # Rehabilitar botón después de procesar
                    messages_view.process_eps_btn.disabled = False

                    if resultado['success']:
                        resumen = resultado['resumen']
                        msg = "¡Archivos generados!\n"
                        msg += f"Archivo: {resultado['output_file']}\n"
                        if resultado.get('objeciones_file'):
                            msg += f"Objeciones: {resultado['objeciones_file']}\n"
                        msg += f"Resumen: {resumen['total_registros']} registros | {resumen['codigos_homologados']} homologados"
                        messages_view.set_processing(False, msg)
                        messages_view.processing_status.color = ft.Colors.GREEN

                        # Mostrar diálogo de procesamiento completado (resumen post-procesado)
                        output_files = [resultado['output_file']]
                        if resultado.get('objeciones_file'):
                            output_files.append(resultado['objeciones_file'])

                        _sanitas_output = str(resultado['output_file'])
                        messages_view.refresh_checklist(len(ui_state.found_messages), len(excel_files), True)
                        _objeciones_output = str(resultado.get('objeciones_file') or "")
                        try:
                            _total = int(resumen.get('total_registros', 0) or 0)
                        except (TypeError, ValueError):
                            _total = 0
                        try:
                            _hom = int(resumen.get('codigos_homologados', 0) or 0)
                        except (TypeError, ValueError):
                            _hom = 0
                        resumen_summary = dict(resumen)
                        resumen_summary['no_homologados'] = max(_total - _hom, 0) if _total else 0
                        resumen_summary['output_dir'] = os.path.dirname(_sanitas_output)

                        def open_sanitas_folder():
                            _open_folder_in_explorer(os.path.dirname(_sanitas_output))

                        def open_sanitas_non_homologated():
                            if _objeciones_output and os.path.exists(_objeciones_output):
                                if not _open_file_default(_objeciones_output):
                                    AlertDialog.show_info(
                                        page=page,
                                        title="No homologados",
                                        message=f"Hay {resumen_summary['no_homologados']} registro(s) no homologados.\n\nArchivo:\n{_objeciones_output}",
                                    )
                            else:
                                AlertDialog.show_info(
                                    page=page,
                                    title="No homologados",
                                    message=f"Hay {resumen_summary['no_homologados']} registro(s) no homologados.",
                                )

                        AlertDialog.show_processing_complete(
                            page=page,
                            eps_name="SANITAS",
                            stats=resumen_summary,
                            output_files=output_files,
                            on_open_folder=open_sanitas_folder,
                            on_view_non_homologated=open_sanitas_non_homologated if resumen_summary['no_homologados'] > 0 else None
                        )
                    else:
                        messages_view.set_processing(False, f"Error: {resultado['message']}")
                        messages_view.processing_status.color = ft.Colors.RED

                        AlertDialog.show_error(
                            page=page,
                            title="Error al procesar",
                            message=f"No se pudo procesar los archivos:\n\n{resultado['message']}"
                        )

                    messages_view.process_eps_btn.disabled = False
                    # Refresca vía canal de la vista (set_processing/show hacen page.update)
                    messages_view.show_process_button(True)

                elif eps_type == "previsora":
                    # Previsora envía PDFs (uno o varios por notificación agrupada).
                    try:
                        pdf_files = email_service.attachment_service.get_session_pdf_files()
                    except Exception:
                        pdf_files = [
                            f for f in email_service.attachment_service.get_session_files()
                            if str(f).lower().endswith('.pdf')
                        ]

                    if not pdf_files:
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "No hay archivos PDF para procesar")

                        AlertDialog.show_warning(
                            page=page,
                            title="Sin archivos para procesar",
                            message="No se descargaron archivos PDF de PREVISORA en esta búsqueda.\n\nPrimero descarga los adjuntos de los correos."
                        )
                        return

                    logger.info("PREVISORA procesando %s archivos PDF", len(pdf_files))
                    messages_view.set_processing(True, f"Procesando {len(pdf_files)} archivo(s) PDF...")

                    email_date = _latest_email_date_str(ui_state.found_messages)
                    t_proc_start = _dt.now()
                    resultado = email_service.procesar_previsora(email_date=email_date)
                    t_proc_dur = (_dt.now() - t_proc_start).total_seconds()
                    threading.Thread(
                        target=_report_processing_to_api,
                        args=("PREVISORA", "IMAP_CORREO", len(pdf_files), resultado, t_proc_dur),
                        daemon=True,
                    ).start()

                    if messages_view.is_cancelled(proc_seq):
                        messages_view.process_eps_btn.disabled = False
                        messages_view.set_processing(False, "Procesado cancelado")
                        messages_view.show_toast("Procesado cancelado", is_success=False)
                        messages_view.show_process_button(True)
                        return

                    messages_view.process_eps_btn.disabled = False

                    if resultado['success']:
                        resumen = resultado['resumen']
                        msg = "¡Archivos generados!\n"
                        msg += f"Archivo: {resultado['output_file']}\n"
                        if resultado.get('objeciones_file'):
                            msg += f"Objeciones: {resultado['objeciones_file']}\n"
                        msg += f"Resumen: {resumen['total_registros']} filas | {resumen['facturas_unicas']} facturas | {resumen['codigos_homologados']} homologados"
                        messages_view.set_processing(False, msg)
                        messages_view.processing_status.color = ft.Colors.GREEN

                        output_files = [resultado['output_file']] if resultado.get('output_file') else []
                        if resultado.get('objeciones_file'):
                            output_files.append(resultado['objeciones_file'])
                        _previsora_output = str(resultado.get('output_file') or "")
                        messages_view.refresh_checklist(len(ui_state.found_messages), len(pdf_files), True)
                        _previsora_obj = str(resultado.get('objeciones_file') or "")
                        try:
                            _total = int(resumen.get('total_registros', 0) or 0)
                        except (TypeError, ValueError):
                            _total = 0
                        try:
                            _hom = int(resumen.get('codigos_homologados', 0) or 0)
                        except (TypeError, ValueError):
                            _hom = 0
                        resumen_summary = dict(resumen)
                        resumen_summary['no_homologados'] = max(_total - _hom, 0) if _total else 0
                        resumen_summary['output_dir'] = os.path.dirname(_previsora_output) if _previsora_output else ""

                        def open_previsora_folder():
                            _open_folder_in_explorer(os.path.dirname(_previsora_output) if _previsora_output else "")

                        def open_previsora_non_homologated():
                            if _previsora_obj and os.path.exists(_previsora_obj):
                                if not _open_file_default(_previsora_obj):
                                    AlertDialog.show_info(
                                        page=page,
                                        title="No homologados",
                                        message=f"Hay {resumen_summary['no_homologados']} registro(s) no homologados.\n\nArchivo:\n{_previsora_obj}",
                                    )
                            else:
                                AlertDialog.show_info(
                                    page=page,
                                    title="No homologados",
                                    message=f"Hay {resumen_summary['no_homologados']} registro(s) no homologados.",
                                )

                        AlertDialog.show_processing_complete(
                            page=page,
                            eps_name="PREVISORA",
                            stats=resumen_summary,
                            output_files=output_files if output_files else [f"{resumen_summary.get('output_dir', '')}"],
                            on_open_folder=open_previsora_folder,
                            on_view_non_homologated=open_previsora_non_homologated if resumen_summary['no_homologados'] > 0 else None,
                        )
                    else:
                        messages_view.set_processing(False, f"Error: {resultado['message']}")
                        messages_view.processing_status.color = ft.Colors.RED

                        AlertDialog.show_error(
                            page=page,
                            title="Error al procesar",
                            message=f"No se pudo procesar los archivos:\n\n{resultado['message']}"
                        )

                    messages_view.process_eps_btn.disabled = False
                    messages_view.show_process_button(True)

            except Exception as ex:
                if messages_view.is_cancelled(proc_seq):
                    messages_view.process_eps_btn.disabled = False
                    messages_view.set_processing(False, "Procesado cancelado")
                    messages_view.show_process_button(True)
                    return
                messages_view.set_processing(False, f"Error: {str(ex)}")
                messages_view.processing_status.color = ft.Colors.RED
                messages_view.process_eps_btn.disabled = False
                # Refresca vía canal de la vista
                messages_view.show_process_button(True)

                AlertDialog.show_error(
                    page=page,
                    title="Error en el procesamiento",
                    message=f"Ocurrió un error inesperado:\n\n{str(ex)}"
                )

        threading.Thread(target=worker, daemon=True).start()

    # ==================== CREAR VISTAS (inyección) ====================

    login_view = LoginView(
        page=page,
        email_service=email_service,
        on_login_success=handle_login_success,
        assets_dir=ASSETS_DIR
    )

    def _trigger_update_check():
        chk = update_holder.get("checker")
        if chk is not None:
            try:
                chk.check_updates(manual=True)
            except Exception:
                pass

    sidebar = AppSidebar(
        page=page,
        on_dashboard_click=go_to_dashboard,
        on_telemetria_click=go_to_telemetria,
        on_informe_glosas_click=go_to_informe_glosas,
        on_portal_web_click=open_portal_web,
        on_glosas_click=lambda: on_dashboard_action("manejar"),
        on_web_download_click=go_to_web_download,
        on_homologacion_click=go_to_homologacion,
        on_mix_excel_click=go_to_mix_excel,
        on_homologador_manual_click=go_to_homologador_manual,
        on_tools_click=go_to_tools,
        on_settings_click=lambda: show_settings_dialog(page),
        on_guide_click=replay_tour,
        on_logout_click=lambda: go_to_login(logout=True),
        on_check_updates_click=_trigger_update_check,
    )

    dashboard_view = DashboardView(
        page=page,
        assets_dir=ASSETS_DIR,
        on_card_click=on_dashboard_action,
        on_tools_click=go_to_tools,
        on_logout=lambda: go_to_login(logout=True),
        on_web_download=go_to_web_download,
        on_guide=replay_tour,
        on_analytics_click=go_to_analytics,
        sidebar=sidebar,
    )

    tools_view = ToolsView(
        page=page,
        assets_dir=ASSETS_DIR,
        navigation_controller=None,  # se inyecta tras crear el controlador
        on_back=go_to_dashboard,
        on_homologacion=go_to_homologacion,
        on_mix_excel=go_to_mix_excel,
        on_homologador_manual=go_to_homologador_manual,
        on_guide=lambda: show_guide_for("tools")
    )

    method_selection_view = MethodSelectionView(
        page=page,
        assets_dir=ASSETS_DIR,
        on_email_method=on_email_method,
        on_web_method=on_web_method,
        on_logout=lambda: go_to_login(logout=True)
    )

    web_download_view = WebDownloadView(
        page=page,
        assets_dir=ASSETS_DIR,
        on_back=go_to_dashboard,  # Volver al dashboard analítico
        on_guide=lambda: show_guide_for("web_download")
    )

    homologacion_view = HomologacionView(
        page=page,
        navigation_controller=None,  # se inyecta tras crear el controlador
        on_back=go_to_tools,
        on_guide=lambda: show_guide_for("homologacion")
    )

    mix_excel_view = MixExcelView(
        page=page,
        navigation_controller=None,  # se inyecta tras crear el controlador
        on_back=go_to_tools,
        on_guide=lambda: show_guide_for("mix_excel")
    )

    homologador_manual_view = HomologadorManualView(
        page=page,
        on_back=go_to_tools,
        on_guide=lambda: show_guide_for("homologador_manual")
    )

    messages_view = MessagesView(
        page=page,
        on_back=go_to_eps_selection,
        on_refresh=lambda: load_messages(messages_view.search_info_text.value or ""),
        on_download_selected=download_selected_messages,
        on_process=process_eps_files,
        navigation_controller=None,  # se inyecta tras crear el controlador
        on_guide=lambda: show_guide_for("messages"),
        on_eps_guide=show_eps_guide_for,
    )

    eps_screen = EpsScreen(
        page=page,
        on_eps_selected=on_eps_selected,
        on_logout=go_to_dashboard,
        on_back=go_to_dashboard,
        navigation_controller=None,  # se inyecta tras crear el controlador
        on_guide=lambda: show_guide_for("eps"),
        on_eps_help=show_eps_guide_for,
    )

    analytics_view = AnalyticsDashboardView(
        page=page,
        on_back=go_to_dashboard,
    )

    # Contenedor Stack interno para las vistas de contenido
    _anchored_stack_views = [
        dashboard_view.container,
        tools_view.container,
        homologacion_view.container,
        mix_excel_view.container,
        homologador_manual_view.container,
        web_download_view.container,
        eps_screen.container,
        messages_view.container,
        analytics_view.container,
        method_selection_view.container,
    ]
    for _stack_child in _anchored_stack_views:
        _stack_child.left = 0
        _stack_child.right = 0
        _stack_child.top = 0
        _stack_child.bottom = 0

    login_view.container.left = 0
    login_view.container.right = 0
    login_view.container.top = 0
    login_view.container.bottom = 0

    main_content_stack = ft.Stack(_anchored_stack_views, expand=True)
    # Aviso discreto de nueva versión (lo llena UpdateDialog.present_release).
    update_banner_host = ft.Container(visible=False)

    # Shell persistente con Sidebar que nunca desaparece y 100vh reales
    main_shell = ft.Container(
        content=ft.Row([
            sidebar.container,
            ft.Container(
                content=ft.Column(
                    [update_banner_host, main_content_stack], spacing=0, expand=True
                ),
                expand=True,
                bgcolor=ft.Colors.SURFACE,
            ),
        ], expand=True, spacing=0, vertical_alignment=ft.CrossAxisAlignment.STRETCH),
        left=0,
        right=0,
        top=0,
        bottom=0,
        expand=True,
        visible=False,
    )

    class _DashboardSectionAdapter:
        """Adaptador para abrir secciones dedicadas del dashboard desde el sidebar."""

        def __init__(self, target_dashboard, section: str, hide_chrome: bool = False):
            self._dashboard = target_dashboard
            self._section = section
            self._hide_chrome = hide_chrome

        def show(self):
            self._dashboard.show_section(self._section, hide_chrome=self._hide_chrome)

        def hide(self):
            self._dashboard.hide()

    # Inicializar NavigationController con todas las vistas (canal único)
    views_dict = {
        "login": login_view,
        "method_selection": method_selection_view,
        "dashboard": dashboard_view,
        "telemetria": _DashboardSectionAdapter(dashboard_view, "telemetria", hide_chrome=False),
        "informe_glosas": _DashboardSectionAdapter(dashboard_view, "informe_glosas", hide_chrome=True),
        "tools": tools_view,
        "homologacion": homologacion_view,
        "mix_excel": mix_excel_view,
        "homologador_manual": homologador_manual_view,
        "web_download": web_download_view,
        "eps": eps_screen,
        "messages": messages_view,
        "analytics": analytics_view,
    }
    navigation_controller = NavigationController(
        page=page,
        views=views_dict,
        app_state=ui_state,
        sidebar=sidebar,
        main_shell=main_shell,
    )
    nav_holder["controller"] = navigation_controller

    # Inyectar controlador en las vistas que lo usan (sin tercer canal page.data)
    tools_view.navigation_controller = navigation_controller
    homologacion_view.navigation_controller = navigation_controller
    mix_excel_view.navigation_controller = navigation_controller
    messages_view.navigation_controller = navigation_controller
    eps_screen.navigation_controller = navigation_controller
    analytics_view.navigation_controller = navigation_controller
    # Sincronizar headers que capturaron None al construirse
    for _v in (tools_view, homologacion_view, mix_excel_view):
        try:
            if hasattr(_v, 'nav_header') and _v.nav_header is not None:
                _v.nav_header.nav_controller = navigation_controller
        except Exception:
            pass

    # ==================== REFRESH GLOBAL (F5) + FOCO ====================

    def refresh_current_view():
        """Re-ejecuta la acción de refresh de la vista actual (F5 global).

        Solo messages tiene refresh real (recarga del servidor). Si la
        vista actual no tiene refresh, no hace nada y nunca lanza.
        """
        try:
            current = getattr(ui_state, "current_view", None)
        except Exception:
            return
        try:
            if current == "messages":
                try:
                    search_text = ""
                    try:
                        search_text = messages_view.search_info_text.value or ""
                    except Exception:
                        pass
                    load_messages(search_text)
                    return
                except Exception:
                    return
            # Fallback genérico: si la vista expone on_refresh/refresh/reload,
            # se invoca; si no existe, no hace nada (sin errores).
            try:
                view = views_dict.get(current) if isinstance(views_dict, dict) else None
            except Exception:
                view = None
            if view is None:
                return
            for attr in ("on_refresh", "refresh", "reload", "refresh_view"):
                try:
                    fn = getattr(view, attr, None)
                except Exception:
                    continue
                if callable(fn):
                    try:
                        fn()
                    except TypeError:
                        try:
                            fn(None)
                        except Exception:
                            pass
                    except Exception:
                        pass
                    return
        except Exception:
            pass

    def _track_textfield_focus(field):
        """Encadena on_focus/on_blur para rastrear foco sin romper handlers."""
        if field is None:
            return
        try:
            prev_focus = getattr(field, "on_focus", None)
            prev_blur = getattr(field, "on_blur", None)

            def _on_focus(e):
                focus_state["textfield_focused"] = True
                try:
                    if callable(prev_focus):
                        prev_focus(e)
                except Exception:
                    pass

            def _on_blur(e):
                focus_state["textfield_focused"] = False
                try:
                    if callable(prev_blur):
                        prev_blur(e)
                except Exception:
                    pass

            field.on_focus = _on_focus
            field.on_blur = _on_blur
        except Exception:
            pass

    # Registrar foco en los TextField conocidos (login, filtro messages,
    # homologación, mix, web). Si una vista aún no construyó sus campos
    # (homologación los crea al seleccionar EPS), se ignora sin errores.
    try:
        _known_fields = []
        for _candidate in (
            getattr(login_view, "email_input", None),
            getattr(login_view, "password_input", None),
            getattr(login_view, "server_input", None),
            getattr(messages_view, "filter_field", None),
            getattr(homologacion_view, "codigo_erp_field", None),
            getattr(homologacion_view, "codigo_dgh_field", None),
            getattr(homologacion_view, "buscar_field", None),
            getattr(mix_excel_view, "tolerance_field", None),
            getattr(web_download_view, "familiar_nit", None),
            getattr(web_download_view, "familiar_usuario", None),
            getattr(web_download_view, "familiar_password", None),
            getattr(web_download_view, "familiar_fecha_inicio", None),
            getattr(web_download_view, "familiar_fecha_fin", None),
            getattr(web_download_view, "fomag_usuario", None),
            getattr(web_download_view, "fomag_password", None),
            getattr(web_download_view, "nueva_eps_usuario", None),
            getattr(web_download_view, "nueva_eps_password", None),
            getattr(web_download_view, "nueva_eps_fecha_inicio", None),
            getattr(web_download_view, "nueva_eps_fecha_fin", None),
        ):
            if _candidate is not None:
                _known_fields.append(_candidate)
        for _field in _known_fields:
            _track_textfield_focus(_field)
    except Exception:
        pass

    # ==================== CONSTRUIR PÁGINA ====================

    # Función para abrir configuración global (canónica reutilizada)
    def open_global_settings(e):
        """Abre el diálogo de configuración desde cualquier pantalla"""
        show_settings_dialog(page)

    # Botón de configuración global (visible en todas las pantallas)
    global_settings_btn = ft.Container(
        content=ft.IconButton(
            icon=ft.Icons.SETTINGS,
            icon_size=22,
            tooltip="Configuración",
            on_click=open_global_settings,
        ),
        right=15,
        bottom=10,
    )

    page.add(
        ft.Stack([
            login_view.container,
            main_shell,
            global_settings_btn,
        ], expand=True)
    )

    # ==================== VERIFICADOR DE ACTUALIZACIONES ====================

    # Crear verificador de actualizaciones (intervalo real desde config)
    check_interval_hours = AUTO_UPDATE_CONFIG.get("check_interval_hours", 24)
    update_checker = UpdateChecker(
        page=page,
        current_version=APP_VERSION,
        github_repo=GITHUB_REPO,
        check_interval_hours=check_interval_hours,
        banner_host=update_banner_host,
    )
    update_holder["checker"] = update_checker

    # Verificar actualizaciones silenciosamente al inicio (si está habilitado).
    # maybe_check() respeta intervalo + remind_at/skip_versions y persiste
    # last_check en el mismo state file; no bloquea el arranque.
    if AUTO_UPDATE_CONFIG.get("enabled") and AUTO_UPDATE_CONFIG.get("check_on_startup"):
        logger.info(f"Verificando actualizaciones al inicio (v{APP_VERSION})...")
        try:
            update_checker.check_on_startup()
        except Exception as ex:
            logger.warning("No se pudo verificar actualización inicial: %s", ex)

    # Exponer solo funciones no navegacionales en page.data (sin canal de navegación)
    if not hasattr(page, 'data') or not page.data:
        page.data = {}
    page.data['check_updates'] = update_checker.check_updates  # type: ignore
    page.data['maybe_check_updates'] = update_checker.maybe_check  # type: ignore
    page.data['app_version'] = APP_VERSION  # type: ignore

    # ==================== AUTO-LOGIN ====================

    login_view.try_auto_login()


if __name__ == "__main__":
    ft.app(target=main)
