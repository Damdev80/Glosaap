"""
Configuración centralizada de la aplicación Glosaap

Este archivo contiene todas las constantes, rutas y configuraciones
que se utilizan a lo largo de la aplicación.
"""
import logging
import os
from pathlib import Path

# ==================== INFORMACIÓN DE LA APLICACIÓN ====================

# Versión actual de la aplicación (seguir semver: MAJOR.MINOR.PATCH)
# Actualizar manualmente en cada release
APP_VERSION = "0.20.0"

# Nombre de la aplicación
APP_NAME = "Glosaap"

# Correo corporativo por defecto (se pre-rellena en el login)
DEFAULT_EMAIL = "Visado@laconcepcion.org"

# Repositorio de GitHub para actualizaciones (formato: owner/repo)
GITHUB_REPO = "Damdev80/Glosaap"

# Configuración de auto-actualización
AUTO_UPDATE_CONFIG = {
    "enabled": True,              # Habilitar verificación automática
    "check_on_startup": True,    # Verificar al iniciar la app (ACTIVADO para prueba)
    "check_interval_hours": 24,   # Intervalo entre verificaciones automáticas
    "show_changelog": True,       # Mostrar changelog en diálogo de actualización
    "create_backup": True,        # Crear backup antes de actualizar
}

# ==================== RUTAS BASE ====================

# Directorio raíz del proyecto
PROJECT_ROOT = Path(__file__).parent.parent.parent

# Directorio de assets
ASSETS_DIR = PROJECT_ROOT / "assets"

# Directorio temporal local
TEMP_DIR = Path(os.environ.get('TEMP', '/tmp')) / "glosaap"

# ==================== RUTAS DE RED ====================

# Servidor de archivos
NETWORK_BASE = r"\\MINERVA\Cartera\GLOSAAP"

# Subdirectorios en el servidor
NETWORK_PATHS = {
    "homologador": os.path.join(NETWORK_BASE, "HOMOLOGADOR"),
    "resultados": os.path.join(NETWORK_BASE, "REPOSITORIO DE RESULTADOS"),
    "mutualser_output": os.path.join(NETWORK_BASE, "REPOSITORIO DE RESULTADOS", "MUTUALSER"),
    "coosalud_output": os.path.join(NETWORK_BASE, "REPOSITORIO DE RESULTADOS", "COOSALUD"),
    "sanitas_output": os.path.join(NETWORK_BASE, "REPOSITORIO DE RESULTADOS", "SANITAS"),
    "previsora_output": os.path.join(NETWORK_BASE, "REPOSITORIO DE RESULTADOS", "PREVISORA"),
}

# Archivos de homologación por EPS
HOMOLOGADOR_FILES = {
    "mutualser": os.path.join(NETWORK_PATHS["homologador"], "mutualser_homologacion.xlsx"),
    "coosalud": os.path.join(NETWORK_PATHS["homologador"], "coosalud_homologacion.xlsx"),
    # Sanitas usa DOS homologadores: el normal (vía 2, layout ERP→DGH
    # estilo Mutualser) y el de insumos (CUM / IUM RDA / CODIGO PRODUCTO).
    "sanitas": os.path.join(NETWORK_PATHS["homologador"], "sanitas_homologador_2.xlsx"),
    "sanitas_insumos": os.path.join(NETWORK_PATHS["homologador"], "sanitas_homologador.xlsx"),
    # Previsora: homologador real Previsora_homologador.xlsx
    # (CODIGO PREVISORA -> codigo homologado).
    "previsora": os.path.join(NETWORK_PATHS["homologador"], "Previsora_homologador.xlsx"),
    # Nueva EPS (SABI): codigo_servicio -> Codigo homologado.
    "nueva_eps": os.path.join(NETWORK_PATHS["homologador"], "nueva_eps_homologador.xlsx"),
}

# ==================== CONFIGURACIÓN IMAP ====================

IMAP_CONFIG = {
    "default_port": 993,
    "use_ssl": True,
    "search_timeout": 30,  # segundos
    "search_limit": None,  # Sin límite - busca todos los correos
    "known_servers": {
        'gmail.com': 'imap.gmail.com',
        'googlemail.com': 'imap.gmail.com',
        'outlook.com': 'outlook.office365.com',
        'hotmail.com': 'outlook.office365.com',
        'live.com': 'outlook.office365.com',
        'yahoo.com': 'imap.mail.yahoo.com',
        'yahoo.es': 'imap.mail.yahoo.com',
    }
}

# ==================== EXTENSIONES DE ARCHIVO ====================

ALLOWED_EXTENSIONS = {
    "excel": ('.xlsx', '.xls', '.xlsm', '.xlsb'),
    "word": ('.doc', '.docx', '.docm'),
    "pdf": ('.pdf',),
    "csv": ('.csv',),
}

# Todas las extensiones permitidas para descarga
ALL_ALLOWED_EXTENSIONS = (
    ALLOWED_EXTENSIONS["excel"] +
    ALLOWED_EXTENSIONS["word"] +
    ALLOWED_EXTENSIONS["pdf"] +
    ALLOWED_EXTENSIONS["csv"]
)

# ==================== CONFIGURACIÓN DE LOGGING ====================

LOG_CONFIG = {
    "level": logging.INFO,
    "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
    "file": TEMP_DIR / "glosaap.log",
}

# ==================== CONFIGURACIÓN DE UI ====================

WINDOW_SIZES = {
    "login": {"width": 450, "height": 550},
    "dashboard": {"width": 1200, "height": 700},
    "messages": {"width": 1200, "height": 700},
    "tools": {"width": 900, "height": 600},
}

# ==================== CONFIGURACIÓN DE PLAYWRIGHT ====================

def setup_playwright_browsers():
    """
    Configura la ruta de navegadores de Playwright.
    Debe llamarse ANTES de importar playwright.
    """
    import sys
    if sys.platform == 'win32':
        appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
        browsers_path = os.path.join(appdata, 'Glosaap', 'browsers')
        os.environ['PLAYWRIGHT_BROWSERS_PATH'] = browsers_path
        try:
            os.makedirs(browsers_path, exist_ok=True)
        except OSError:
            pass
        return browsers_path
    return None

# Configurar Playwright automáticamente al importar settings
PLAYWRIGHT_BROWSERS_PATH = setup_playwright_browsers()

# ==================== FUNCIONES DE UTILIDAD ====================

def is_network_available() -> bool:
    """Verifica si el servidor de red está disponible"""
    return os.path.exists(NETWORK_BASE)

def get_output_dir(eps_name: str) -> str:
    """Obtiene el directorio de salida para una EPS.

    Busca la clave f"{eps_key}_output" en NETWORK_PATHS (p. ej.
    "mutualser_output", "coosalud_output"). Si la red no esta
    disponible, cae al directorio temporal local.
    """
    eps_key = eps_name.lower().strip()
    output_key = f"{eps_key}_output"
    if output_key in NETWORK_PATHS and is_network_available():
        return NETWORK_PATHS[output_key]
    return str(TEMP_DIR / eps_name)

def get_homologador_path(eps_name: str) -> str:
    """Obtiene la ruta del homologador para una EPS"""
    eps_key = eps_name.lower().strip()
    return HOMOLOGADOR_FILES.get(eps_key, HOMOLOGADOR_FILES["mutualser"])

def ensure_dir(path: str) -> bool:
    """Crea un directorio si no existe"""
    try:
        os.makedirs(path, exist_ok=True)
        return True
    except Exception:
        return False


# ==================== CONFIGURACIÓN DE LA API REST (GLOSAPP) ====================

# URL base por defecto del servidor API (red interna mercurio)
DEFAULT_GLOSAPP_API_URL = os.environ.get(
    "GLOSAPP_API_URL", "http://10.10.10.18:8081/glosapp/api/v1"
)

# API Key por defecto (red interna mercurio)
DEFAULT_GLOSAPP_API_KEY = os.environ.get(
    "GLOSAPP_API_KEY", "Tjdw3yHRZtQ60JfzwVmabvvY8w5_PHOH9E8mPjtv1iM"
)


# ==================== CONFIGURACIÓN SQL SERVER (DGH - INFORME GLOSAS) ====================

DEFAULT_DGH_SQL_SERVER = os.environ.get("GLOSA_SQL_SERVER", r"diana\sql1")
DEFAULT_DGH_SQL_DATABASE = os.environ.get("GLOSA_SQL_DATABASE", "DGEMPRES91")
DEFAULT_DGH_SQL_USER = os.environ.get("GLOSA_SQL_USER", "user_dev")


# ==================== INICIALIZACIÓN ====================

def setup_logging():
    """Configura el sistema de logging"""
    ensure_dir(str(TEMP_DIR))

    logging.basicConfig(
        level=LOG_CONFIG["level"],
        format=LOG_CONFIG["format"],
        datefmt=LOG_CONFIG["date_format"],
        handlers=[
            logging.StreamHandler(),  # Consola
            logging.FileHandler(LOG_CONFIG["file"], encoding='utf-8')  # Archivo
        ]
    )

    return logging.getLogger("glosaap")


# Logger global de la aplicación
logger = setup_logging()
