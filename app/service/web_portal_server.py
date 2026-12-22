"""Servidor embebido del Portal Web para la app de escritorio.

El boton "Ver web" abria ``http://localhost:3015``, que es el servidor de
desarrollo de Next.js: solo existe si alguien corre ``npm run dev``. En
cualquier otro PC (o con la app instalada) el navegador mostraba el puerto
caido.

Este modulo levanta, dentro del mismo proceso de la app, la API FastAPI que ya
sirve el build estatico del portal (``web/out``, incluido en el instalador) y
devuelve la URL lista para abrir. Si ya hay un Portal Glosaap escuchando en el
puerto (otra ventana de la app o ``run_web_api.py``), lo reutiliza.

Por defecto escucha solo en ``127.0.0.1`` (cada PC abre su propio portal); el
acceso LAN sigue siendo ``run_web_api.py`` o ``GLOSA_WEB_API_HOST``.
"""
from __future__ import annotations

import json
import os
import socket
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Literal

API_TITLE = "Glosaap Web Reports API"
DEFAULT_PORT = 8085
PORT_ATTEMPTS = 10
PROBE_HOST = "127.0.0.1"

Estado = Literal["portal", "ocupado", "libre"]

_lock = threading.Lock()
_server: Any = None
_thread: threading.Thread | None = None
_url: str | None = None


class PortalWebError(RuntimeError):
    """No fue posible dejar el Portal Web disponible."""


def _get(url: str, timeout: float) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 (solo loopback)
        return int(resp.status), resp.read(65536)


def _host_escucha() -> str:
    return os.getenv("GLOSA_WEB_API_HOST", PROBE_HOST)


def _puerto_reservable(port: int) -> bool:
    """True si nadie usa el puerto: intenta reservarlo de forma exclusiva.

    Conectarse no basta: un programa que escucha sin contestar (backlog
    lleno) rechaza la conexion y pareceria libre; y en Windows uvicorn usa
    SO_REUSEADDR, que permitiria compartir el puerto con ese programa.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        exclusivo = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusivo is not None:
            sock.setsockopt(socket.SOL_SOCKET, exclusivo, 1)
        try:
            sock.bind((_host_escucha(), port))
        except OSError:
            return False
    return True


def sondear_puerto(port: int, timeout: float = 1.5) -> Estado:
    """Clasifica el puerto: 'portal' (Glosaap con frontend), 'ocupado' o 'libre'."""
    if _puerto_reservable(port):
        return "libre"
    base = f"http://{PROBE_HOST}:{port}"
    try:
        status, body = _get(f"{base}/openapi.json", timeout)
    except (urllib.error.URLError, OSError):
        return "ocupado"
    try:
        titulo = json.loads(body.decode("utf-8")).get("info", {}).get("title")
    except (ValueError, AttributeError):
        return "ocupado"
    if status != 200 or titulo != API_TITLE:
        return "ocupado"
    # Una API Glosaap sin el build web montado no sirve el dashboard.
    try:
        status_html, html = _get(f"{base}/", timeout)
    except (urllib.error.URLError, OSError):
        return "ocupado"
    return "portal" if status_html == 200 and b"<html" in html.lower() else "ocupado"


def _puerto_base() -> int:
    try:
        return int(os.getenv("GLOSA_WEB_API_PORT", str(DEFAULT_PORT)))
    except ValueError:
        return DEFAULT_PORT


def _iniciar_servidor(port: int) -> tuple[Any, threading.Thread]:
    import uvicorn

    from app.api import web_reports_api

    if web_reports_api._resolve_web_out_dir() is None:
        raise PortalWebError(
            "No se encontro el build del portal (web/out). "
            "Ejecuta 'npm run build:static' en web/ o reinstala la aplicacion."
        )

    config = uvicorn.Config(
        web_reports_api.app,
        host=_host_escucha(),
        port=port,
        # Sin consola en el .exe (stdout/stderr = None): no configurar logging de uvicorn.
        log_config=None,
        access_log=False,
        lifespan="off",
        loop="asyncio",
        http="h11",
        ws="none",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="glosaap-portal-web", daemon=True)
    thread.start()
    return server, thread


def _esperar_arranque(server: Any, thread: threading.Thread, port: int, timeout: float) -> bool:
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        if getattr(server, "started", False) and sondear_puerto(port) == "portal":
            return True
        if not thread.is_alive():
            return False
        time.sleep(0.2)
    return False


def asegurar_portal(timeout: float = 30.0) -> str:
    """Deja el Portal Web escuchando y devuelve su URL.

    Reutiliza un portal Glosaap ya activo; si el puerto lo usa otro programa,
    prueba los siguientes. Lanza PortalWebError si no lo logra.
    """
    global _server, _thread, _url
    with _lock:
        if _url and _thread is not None and _thread.is_alive():
            return _url

        base = _puerto_base()
        ultimo_error = "todos los puertos estan ocupados"
        for port in range(base, base + PORT_ATTEMPTS):
            estado = sondear_puerto(port)
            if estado == "portal":
                return f"http://{PROBE_HOST}:{port}/"
            if estado == "ocupado":
                continue
            server, thread = _iniciar_servidor(port)
            if _esperar_arranque(server, thread, port, timeout):
                _server, _thread = server, thread
                _url = f"http://{PROBE_HOST}:{port}/"
                return _url
            server.should_exit = True
            ultimo_error = f"el servidor no arranco en el puerto {port}"
        raise PortalWebError(
            f"No se pudo iniciar el Portal Web ({ultimo_error}; "
            f"puertos {base}-{base + PORT_ATTEMPTS - 1})."
        )
