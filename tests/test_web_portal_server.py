"""Pruebas del Portal Web embebido (boton 'Ver web' de la app de escritorio)."""
from __future__ import annotations

import socket
import urllib.request

import pytest

from app.service import web_portal_server as w


def _puertos_libres_consecutivos(n: int) -> int:
    """Busca un rango de n puertos consecutivos libres en loopback."""
    for _ in range(50):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            base = s.getsockname()[1]
        if base + n >= 65535:
            continue
        if all(w.sondear_puerto(p, timeout=0.3) == "libre" for p in range(base, base + n)):
            return base
    pytest.skip("No hay puertos consecutivos libres")


@pytest.fixture
def portal_limpio(monkeypatch):
    monkeypatch.setattr(w, "_server", None)
    monkeypatch.setattr(w, "_thread", None)
    monkeypatch.setattr(w, "_url", None)
    monkeypatch.delenv("GLOSA_WEB_API_HOST", raising=False)
    yield
    if w._server is not None:
        w._server.should_exit = True
        if w._thread is not None:
            w._thread.join(timeout=10)


def test_puerto_libre():
    base = _puertos_libres_consecutivos(1)
    assert w.sondear_puerto(base) == "libre"


@pytest.mark.usefixtures("portal_limpio")
def test_salta_puerto_ocupado_por_otro_programa_y_sirve_dashboard(monkeypatch):
    base = _puertos_libres_consecutivos(3)
    monkeypatch.setenv("GLOSA_WEB_API_PORT", str(base))
    from app.api import web_reports_api

    if web_reports_api._resolve_web_out_dir() is None:
        pytest.skip("web/out no esta construido")

    # Otro programa (no Glosaap) escucha en el primer puerto.
    ajeno = socket.socket()
    ajeno.bind(("127.0.0.1", base))
    ajeno.listen(1)
    try:
        assert w.sondear_puerto(base) == "ocupado"
        url = w.asegurar_portal(timeout=30)
        assert url == f"http://127.0.0.1:{base + 1}/"
        html = urllib.request.urlopen(url, timeout=5).read(2000).lower()
        assert b"<html" in html
        # Segunda llamada: reutiliza el mismo servidor.
        assert w.asegurar_portal() == url
        assert w.sondear_puerto(base + 1) == "portal"
    finally:
        ajeno.close()


@pytest.mark.usefixtures("portal_limpio")
def test_sin_build_web_da_error_claro(monkeypatch):
    base = _puertos_libres_consecutivos(1)
    monkeypatch.setenv("GLOSA_WEB_API_PORT", str(base))
    from app.api import web_reports_api

    monkeypatch.setattr(web_reports_api, "_resolve_web_out_dir", lambda: None)
    with pytest.raises(w.PortalWebError, match="web/out"):
        w.asegurar_portal(timeout=5)
