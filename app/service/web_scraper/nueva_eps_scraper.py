"""Scraper para portal de Nueva EPS (VCO -> SABI Reportes de radicacion) y unificador a Excel."""
from __future__ import annotations

import calendar
import os
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from playwright.sync_api import sync_playwright

from .base_scraper import BaseScraper, auto_install_chromium, find_system_browser
from .fomag_scraper import parse_fecha

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

LOGIN_URL = "https://neps.auditoriavco.com/cuentas/"
OTROS_RECURSOS_URL = "https://neps.auditoriavco.com/cuentas/OtrosRecursos/Index"
SABI_REPORTES_URL = "https://sabi.auditoriavco.com/reportes-radicacion"

REPORT_TYPES: dict[str, str] = {
    "ambos": "Ambos: Glosas por servicio + Radicación (detalle)",
    "glosas_servicio": "Glosas por servicio (ítem)",
    "glosas_encabezado": "Glosas por factura (encabezado)",
    "radicacion": "Radicación — detalle de facturas",
    "devoluciones": "Devoluciones por prestador",
}

DESCARGA_TIMEOUT_MS = 120_000


def dividir_rango_por_mes(desde: date, hasta: date) -> list[tuple[date, date]]:
    """Divide [desde, hasta] en tramos contenidos dentro de un mismo mes calendario."""
    if hasta < desde:
        raise ValueError("La fecha 'Desde' no puede ser mayor que 'Hasta'")

    tramos: list[tuple[date, date]] = []
    actual = desde
    while actual <= hasta:
        ultimo_dia_mes = calendar.monthrange(actual.year, actual.month)[1]
        fin_mes = date(actual.year, actual.month, ultimo_dia_mes)
        fin = min(fin_mes, hasta)
        tramos.append((actual, fin))
        actual = fin + timedelta(days=1)
    return tramos


def _read_tabular_file(path: Path) -> pd.DataFrame:
    """Lee un archivo CSV o Excel preservando codigos como texto cuando aplica."""
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xls", ".xlsm"):
        return pd.read_excel(path, dtype=str, keep_default_na=False)

    last_err: Exception | None = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(
                path,
                sep=None,
                engine="python",
                encoding=enc,
                dtype=str,
                keep_default_na=False,
            )
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"No se pudo leer '{path.name}': {last_err}")


def unificar_archivos_descargados(
    file_paths: list[str | Path],
    output_path: str | Path,
    *,
    include_source_col: bool = False,
) -> tuple[str, int]:
    """Unifica multiples archivos CSV/Excel descargados en un solo archivo .xlsx."""
    valid_paths = [Path(p) for p in file_paths if Path(p).is_file()]
    if not valid_paths:
        raise ValueError("No se encontraron archivos validos para unificar.")

    frames: list[pd.DataFrame] = []
    for path in valid_paths:
        df = _read_tabular_file(path)
        if df.empty and len(df.columns) == 0:
            continue
        if include_source_col:
            df = df.copy()
            df["archivo_origen"] = path.name
        frames.append(df)

    if not frames:
        raise ValueError("Los archivos descargados no contienen datos tabulares.")

    merged = pd.concat(frames, ignore_index=True, sort=False).fillna("")
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Consolidado"

    headers = [str(c) for c in merged.columns]
    header_fill = PatternFill(start_color="188DCC", end_color="188DCC", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=10)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in merged.itertuples(index=False, name=None):
        ws.append(list(row))

    ws.freeze_panes = "A2"
    last_col = get_column_letter(max(1, len(headers)))
    ws.auto_filter.ref = f"A1:{last_col}{len(merged) + 1}"

    for col_idx, col_name in enumerate(headers, start=1):
        sample_lens = [len(str(col_name))]
        for val in merged.iloc[:200, col_idx - 1]:
            sample_lens.append(len(str(val)))
        width = min(max(sample_lens) + 3, 45)
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    wb.save(str(out))
    return str(out), len(merged)


_MARCAS_BLOQUEO = (
    "ebusy",
    "eperm",
    "eacces",
    "resource busy",
    "locked",
    "being used by another process",
    "permission denied",
)


def _es_error_bloqueo(exc: BaseException) -> bool:
    """True si el error al guardar es por archivo abierto/bloqueado o sin permiso."""
    if isinstance(exc, PermissionError):
        return True
    texto = str(exc).lower()
    return any(marca in texto for marca in _MARCAS_BLOQUEO)


def _ruta_libre(path: str) -> str:
    """Devuelve path, o path con sufijo _2, _3... si ya existe."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base}_{n}{ext}"):
        n += 1
    return f"{base}_{n}{ext}"


class NuevaEpsScraper(BaseScraper):
    """Automatizacion para portal Nueva EPS (VCO) -> SABI Reportes de radicacion."""

    def __init__(
        self,
        download_dir: str | None = None,
        progress_callback=None,
    ):
        super().__init__(download_dir, progress_callback)
        self.url = LOGIN_URL
        self.executable_path: str | None = None
        self._ensure_playwright_browsers()

    def _ensure_playwright_browsers(self) -> None:
        """Verifica disponibilidad de navegador del sistema o Chromium de Playwright."""
        try:
            browsers_path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
            if not browsers_path:
                appdata = os.getenv("APPDATA", os.path.expanduser("~"))
                browsers_path = os.path.join(appdata, "Glosaap", "browsers")
                os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browsers_path

            system_browser = find_system_browser()
            if system_browser:
                self.executable_path = system_browser
                return

            has_chromium = os.path.exists(browsers_path) and any(
                "chromium" in d.lower() for d in os.listdir(browsers_path)
            )
            if not has_chromium:
                auto_install_chromium(self.log)
        except Exception as exc:
            self.log(f"Aviso verificando navegadores: {exc}")

    def _launch_browser(self, playwright, *, headless: bool = True):
        base_kwargs = {
            "headless": headless,
            "args": ["--disable-blink-features=AutomationControlled"],
        }
        if self.executable_path:
            try:
                return playwright.chromium.launch(
                    executable_path=self.executable_path,
                    **base_kwargs,
                )
            except Exception as exc:
                self.log(f"Aviso: navegador del sistema no inicio ({exc}); usando Chromium...")
        try:
            return playwright.chromium.launch(**base_kwargs)
        except Exception:
            auto_install_chromium(self.log)
            return playwright.chromium.launch(**base_kwargs)

    def _aceptar_modal_lectura(self, page) -> None:
        """Marca 'Confirmo lectura' y presiona 'Aceptar' si el aviso aparece."""
        try:
            cb = page.locator("#confirmLectura_0")
            if cb.count() > 0 and cb.is_visible():
                self.log("Confirmando lectura del comunicado...")
                cb.check()
                btn = page.locator("button:has-text('Aceptar')").first
                if btn.count() > 0 and btn.is_visible():
                    btn.click()
                    page.wait_for_timeout(800)
        except Exception:
            pass

    def _ingresar_a_sabi(self, context, page):
        """Navega a Recursos Externos -> Ingresar a SABI -> Continuar al sitio externo."""
        self.log("Ingresando a Recursos Externos -> SABI...")
        page.goto(OTROS_RECURSOS_URL, timeout=30_000)
        page.wait_for_load_state("networkidle", timeout=20_000)

        sabi_btn = page.locator(
            "button:has-text('Ingresar a SABI'), a:has-text('Ingresar a SABI')"
        ).first
        if sabi_btn.count() == 0:
            raise RuntimeError("No se encontro el boton 'Ingresar a SABI'.")
        sabi_btn.click()
        page.wait_for_timeout(800)

        cont_btn = page.locator(
            "button:has-text('Continuar al sitio externo'), a:has-text('Continuar al sitio externo')"
        ).first
        if cont_btn.count() == 0:
            raise RuntimeError("No se encontro la confirmacion 'Continuar al sitio externo'.")

        sabi_page = page
        try:
            with context.expect_page(timeout=10_000) as popup_info:
                cont_btn.click()
            sabi_page = popup_info.value
        except Exception:
            pass

        sabi_page.wait_for_load_state("networkidle", timeout=30_000)
        sabi_page.goto(SABI_REPORTES_URL, timeout=30_000)
        sabi_page.wait_for_load_state("networkidle", timeout=20_000)
        return sabi_page

    def _descargar_tramo_reporte(
        self,
        sabi_page,
        rep_code: str,
        ini_str: str,
        fin_str: str,
    ) -> str | None:
        """Consulta y descarga un tramo mensual para un tipo de reporte SABI."""
        sabi_page.select_option("#r-reporte", rep_code)
        sabi_page.fill("#r-desde", ini_str)
        sabi_page.fill("#r-hasta", fin_str)
        sabi_page.click("#r-consultar")
        sabi_page.wait_for_timeout(1500)

        descargar_btn = sabi_page.locator("#r-descargar")
        enabled = False
        for _ in range(45):
            if not descargar_btn.is_disabled():
                enabled = True
                break
            time.sleep(1)

        if not enabled:
            self.log(f"Sin datos descargables ({rep_code}) para {ini_str}..{fin_str}; continuando.")
            return None

        with sabi_page.expect_download(timeout=DESCARGA_TIMEOUT_MS) as dl_info:
            descargar_btn.click()
        download = dl_info.value
        filename = download.suggested_filename or f"sabi_{rep_code}_{ini_str}_a_{fin_str}.csv"
        dest = self._guardar_descarga(download, os.path.join(self.download_dir, filename))
        self.log(f"Descargado ({rep_code}): {os.path.basename(dest)}")
        return dest

    def _guardar_descarga(self, download, dest: str) -> str:
        """Guarda la descarga sin abortar si el destino esta abierto o bloqueado.

        En carpetas de red (SERVIDOR compartido) un CSV con el mismo nombre puede estar
        abierto en Excel por otro usuario: Playwright falla con EBUSY/EPERM. En
        ese caso se guarda con un nombre con fecha y hora; si tampoco se puede,
        en una carpeta temporal local. Devuelve la ruta final.
        """
        try:
            download.save_as(dest)
            return dest
        except Exception as exc:
            if not _es_error_bloqueo(exc):
                raise
            primer_error = exc

        base, ext = os.path.splitext(dest)
        alterno = _ruta_libre(f"{base}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{ext}")
        try:
            download.save_as(alterno)
            self.log(
                f"Aviso: {os.path.basename(dest)} esta abierto o bloqueado "
                f"(¿abierto en Excel?); se guardo como {os.path.basename(alterno)}."
            )
            return alterno
        except Exception as exc:
            if not _es_error_bloqueo(exc) and not isinstance(exc, OSError):
                raise

        local_dir = os.path.join(tempfile.gettempdir(), "glosaap_sabi")
        os.makedirs(local_dir, exist_ok=True)
        local = _ruta_libre(os.path.join(local_dir, os.path.basename(alterno)))
        download.save_as(local)
        self.log(
            f"Aviso: no se pudo escribir en {os.path.dirname(dest)} ({primer_error}); "
            f"se guardo en la carpeta local {local}."
        )
        return local

    def login_and_download(
        self,
        usuario: str,
        contraseña: str,
        fecha_desde: str | date | None = None,
        fecha_hasta: str | date | None = None,
        report_type: str = "ambos",
        unificar_excel: bool = True,
        headless: bool = True,
        **kwargs,
    ) -> dict:
        """Inicia sesion en Nueva EPS, consulta SABI por tramo mensual y unifica en .xlsx."""
        hoy = date.today()
        if fecha_desde and fecha_hasta:
            desde_dt = parse_fecha(fecha_desde)
            hasta_dt = parse_fecha(fecha_hasta)
        else:
            desde_dt = date(hoy.year, hoy.month, 1)
            hasta_dt = hoy

        tramos = dividir_rango_por_mes(desde_dt, hasta_dt)
        report_codes = (
            ["glosas_servicio", "radicacion"]
            if report_type == "ambos"
            else [report_type]
        )
        report_label = REPORT_TYPES.get(report_type, report_type)
        self.log(
            f"Consultando Nueva EPS SABI ({report_label}): "
            f"{desde_dt} a {hasta_dt} ({len(tramos)} tramo(s))..."
        )

        files_by_type: dict[str, list[str]] = {code: [] for code in report_codes}
        browser = None
        try:
            with sync_playwright() as p:
                browser = self._launch_browser(p, headless=headless)
                context = browser.new_context(
                    accept_downloads=True,
                    viewport={"width": 1366, "height": 820},
                )
                page = context.new_page()

                self.log("Abriendo portal Nueva EPS (VCO)...")
                page.goto(self.url, timeout=30_000)
                page.wait_for_load_state("networkidle", timeout=20_000)

                page.fill("#UserName", usuario.strip())
                page.fill("#Password", contraseña)
                page.click("button[type='submit']")
                page.wait_for_load_state("networkidle", timeout=25_000)

                if "/cuentas/Home" not in page.url and "UserName" in page.content():
                    raise RuntimeError(
                        "No se pudo iniciar sesion en Nueva EPS. Verifica usuario y contraseña."
                    )

                self._aceptar_modal_lectura(page)
                sabi_page = self._ingresar_a_sabi(context, page)

                for rep_code in report_codes:
                    for idx, (tramo_ini, tramo_fin) in enumerate(tramos, start=1):
                        ini_str = tramo_ini.strftime("%Y-%m-%d")
                        fin_str = tramo_fin.strftime("%Y-%m-%d")
                        self.log(
                            f"[{rep_code} {idx}/{len(tramos)}] Consultando {ini_str} a {fin_str}..."
                        )
                        dest = self._descargar_tramo_reporte(
                            sabi_page, rep_code, ini_str, fin_str
                        )
                        if dest:
                            files_by_type[rep_code].append(dest)

                browser.close()
                browser = None
        except Exception as exc:
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass
            all_dl = [p for paths in files_by_type.values() for p in paths]
            return {
                "success": False,
                "files": len(all_dl),
                "downloaded_paths": all_dl,
                "unified_xlsx": None,
                "unified_files": {},
                "message": f"Error en Nueva EPS (SABI): {exc}",
            }

        downloaded_files = [p for paths in files_by_type.values() for p in paths]
        if not downloaded_files:
            return {
                "success": False,
                "files": 0,
                "downloaded_paths": [],
                "unified_xlsx": None,
                "unified_files": {},
                "message": "La consulta finalizo sin archivos descargados para el rango indicado.",
            }

        unified_files: dict[str, str] = {}
        total_rows = 0
        if unificar_excel:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            for rep_code, paths in files_by_type.items():
                if not paths:
                    continue
                xlsx_name = (
                    f"NuevaEPS_SABI_{rep_code}_{desde_dt.strftime('%Y%m%d')}_"
                    f"a_{hasta_dt.strftime('%Y%m%d')}_{ts}.xlsx"
                )
                unified_target = os.path.join(self.download_dir, xlsx_name)
                out_path, rows_count = unificar_archivos_descargados(paths, unified_target)
                unified_files[rep_code] = out_path
                total_rows += rows_count
                self.log(
                    f"Segunda Fase ({rep_code}): {len(paths)} CSV(s) unificados en "
                    f"{xlsx_name} ({rows_count} filas)."
                )

        primary_xlsx = (
            unified_files.get("glosas_servicio")
            or next(iter(unified_files.values()), None)
        )
        names_txt = ", ".join(os.path.basename(p) for p in unified_files.values())
        return {
            "success": True,
            "files": len(downloaded_files),
            "downloaded_paths": downloaded_files,
            "unified_xlsx": primary_xlsx,
            "unified_files": unified_files,
            "total_rows": total_rows,
            "message": (
                f"Descarga completada: {len(downloaded_files)} CSV(s)"
                + (
                    f" unificados en {names_txt} ({total_rows} filas)."
                    if unified_files
                    else "."
                )
            ),
        }
