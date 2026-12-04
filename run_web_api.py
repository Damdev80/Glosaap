"""Lanzador del servidor local/LAN FastAPI para el Portal Web de Glosaap."""
import os
import socket
import sys

import uvicorn

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def _get_lan_ips() -> list[str]:
    """Obtiene las direcciones IPv4 activas de la red local para acceso desde otros PCs."""
    ips: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            addr = str(info[4][0])
            if not addr.startswith("127.") and addr not in ips:
                ips.append(addr)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            primary = sock.getsockname()[0]
            if primary and not primary.startswith("127.") and primary not in ips:
                ips.insert(0, primary)
    except OSError:
        pass
    return ips


def main() -> None:
    """Inicia uvicorn apuntando a app.api.web_reports_api:app en modo local/LAN."""
    host = os.getenv("GLOSA_WEB_API_HOST", "0.0.0.0")
    port = int(os.getenv("GLOSA_WEB_API_PORT", "8085"))
    reload_enabled = os.getenv("GLOSA_WEB_API_RELOAD", "0") == "1"

    print("=" * 64)
    print("  Glosaap Portal Web - Servidor Local y Red (LAN)")
    print("=" * 64)
    print(f"  Este PC:        http://127.0.0.1:{port}")
    for ip in _get_lan_ips():
        print(f"  Cualquier PC:   http://{ip}:{port}")
    print("=" * 64)

    uvicorn.run(
        "app.api.web_reports_api:app",
        host=host,
        port=port,
        reload=reload_enabled,
    )


if __name__ == "__main__":
    main()
