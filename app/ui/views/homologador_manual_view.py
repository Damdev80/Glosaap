"""
Vista de Homologador Manual
Permite homologar archivos Excel seleccionando EPS y columna
Con soporte de temas claro/oscuro
"""
import os
import threading
from datetime import datetime

import flet as ft
import pandas as pd

from app.config.settings import HOMOLOGADOR_FILES, get_homologador_path
from app.service.processors.sanitas_processor import SanitasProcessor


class HomologadorManualView:
    """Vista para homologar archivos Excel manualmente"""

    # Rutas de archivos de homologación por EPS (fuente única: settings.py)
    HOMOLOGACION_PATHS = {
        "MUTUALSER": get_homologador_path("mutualser"),
        "COOSALUD": get_homologador_path("coosalud"),
        "PREVISORA": get_homologador_path("previsora"),
    }

    # Ruta de salida
    OUTPUT_PATH = r"\\MINERVA\Cartera\GLOSAAP\RESULTADO DE HOMOLAGADOR MANUAL"

    # Assets directory
    ASSETS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "assets"))

    def __init__(self, page: ft.Page, on_back=None, on_guide=None):
        self.page = page
        self.on_back = on_back
        self.on_guide = on_guide

        # Estado
        self.selected_eps = None
        self.archivo_path = None
        self.df_archivo = None
        self.columnas_disponibles = []
        self.columna_seleccionada = None
        self.df_homologacion = None
        self._todos_cod_serv_fact = None

        # Estado específico de SANITAS (normal + insumos agrupados bajo SANITAS)
        self._sanitas_processor = None
        self.sanitas_tipo = None  # "normal" | "insumos" | None

        # Componentes UI
        self.eps_dropdown = None
        self.sanitas_tipo_dropdown = None
        self.archivo_text = None
        self.columna_dropdown = None
        self.btn_homologar = None
        self.status_text = None
        self.progress_bar = None
        self.preview_table = None

        self.container = self._build()

    def _build(self):
        """Construye la interfaz"""

        # Dropdown de EPS
        self.eps_dropdown = ft.Dropdown(
            label="Seleccionar EPS",
            width=300,
            options=[
                ft.dropdown.Option("MUTUALSER", "MUTUALSER"),
                ft.dropdown.Option("COOSALUD", "COOSALUD"),
                ft.dropdown.Option("SANITAS", "SANITAS"),
                ft.dropdown.Option("PREVISORA", "PREVISORA"),
            ],
            on_change=self._on_eps_change,
            border_color=ft.Colors.PRIMARY,
            focused_border_color=ft.Colors.PRIMARY
        )

        # Sub-selector SANITAS: aparece solo cuando EPS == SANITAS.
        # Agrupa las 2 tablas (Normal + Insumos) bajo una sola tarjeta/dropdown.
        self.sanitas_tipo_dropdown = ft.Dropdown(
            label="Tabla Sanitas",
            width=300,
            options=[
                ft.dropdown.Option("normal", "SANITAS NORMAL"),
                ft.dropdown.Option("insumos", "SANITAS INSUMOS"),
            ],
            on_change=self._on_sanitas_tipo_change,
            border_color=ft.Colors.PRIMARY,
            focused_border_color=ft.Colors.PRIMARY,
            visible=False,
        )

        # Selector de archivo
        self.archivo_text = ft.Text(
            "Ningún archivo seleccionado",
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
            width=250,
            overflow=ft.TextOverflow.ELLIPSIS
        )

        self.file_picker = ft.FilePicker(on_result=self._on_file_selected)
        self.page.overlay.append(self.file_picker)

        btn_seleccionar = ft.ElevatedButton(
            "Seleccionar Archivo",
            icon=ft.Icons.FOLDER_OPEN,
            on_click=lambda e: self.file_picker.pick_files(
                allowed_extensions=["xlsx", "xls"],
                dialog_title="Seleccionar archivo Excel"
            ),
            bgcolor=ft.Colors.PRIMARY,
            color=ft.Colors.SURFACE,
            height=40
        )

        # Dropdown de columnas
        self.columna_dropdown = ft.Dropdown(
            label="Columna a homologar",
            width=300,
            options=[],
            on_change=self._on_columna_change,
            disabled=True,
            border_color=ft.Colors.PRIMARY,
            focused_border_color=ft.Colors.PRIMARY
        )

        # Botón homologar
        self.btn_homologar = ft.ElevatedButton(
            "Homologar",
            icon=ft.Icons.PLAY_ARROW,
            on_click=self._on_homologar,
            bgcolor=ft.Colors.GREEN,
            color=ft.Colors.SURFACE,
            disabled=True,
            height=45,
            width=200
        )

        # Status
        self.status_text = ft.Text(
            "",
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
            text_align=ft.TextAlign.CENTER
        )

        self.progress_bar = ft.ProgressBar(
            width=400,
            visible=False,
            color=ft.Colors.PRIMARY
        )

        # Preview table
        self.preview_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Original", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("Homologado", weight=ft.FontWeight.BOLD)),
            ],
            rows=[],
            border=ft.border.all(1, ft.Colors.OUTLINE),
            border_radius=8,
            visible=False,
            column_spacing=50
        )

        # Logo EPS (se actualiza al seleccionar)
        self.eps_logo = ft.Image(
            src=os.path.join(self.ASSETS_DIR, "img", "eps", "mutualser.png"),
            width=120,
            height=60,
            fit=ft.ImageFit.CONTAIN,
            visible=False
        )

        return ft.Container(
            content=ft.Column([
                # Header
                ft.Container(
                    content=ft.Row([
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK,
                            icon_color=ft.Colors.ON_SURFACE_VARIANT,
                            on_click=lambda e: self.on_back() if self.on_back else None
                        ),
                        ft.Image(
                            src=os.path.join(self.ASSETS_DIR, "img", "homologador_manual.png"),
                            width=30,
                            height=30,
                            fit=ft.ImageFit.CONTAIN
                        ),
                        ft.Text(
                            "Homologador Manual",
                            size=22,
                            weight=ft.FontWeight.W_600,
                            color=ft.Colors.ON_SURFACE
                        ),
                        ft.Container(expand=True),
                        self.eps_logo,
                        ft.IconButton(
                        icon=ft.Icons.HELP_OUTLINE,
                        tooltip="Ayuda de esta vista",
                        icon_size=20,
                        on_click=lambda e: self.on_guide() if self.on_guide else None
                    ),
                    ], alignment=ft.MainAxisAlignment.START),
                    padding=ft.padding.symmetric(horizontal=20, vertical=15),
                    bgcolor=ft.Colors.SURFACE,
                    border=ft.border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE))
                ),

                # Contenido principal
                ft.Container(
                    content=ft.Column([
                        # Paso 1: Seleccionar EPS
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Container(
                                        content=ft.Text("1", color=ft.Colors.SURFACE, size=14, weight=ft.FontWeight.BOLD),
                                        width=28, height=28,
                                        border_radius=14,
                                        bgcolor=ft.Colors.PRIMARY,
                                        alignment=ft.alignment.center
                                    ),
                                    ft.Text("Seleccionar EPS", size=15, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)
                                ], spacing=10),
                                ft.Container(height=10),
                                self.eps_dropdown,
                                self.sanitas_tipo_dropdown
                            ]),
                            padding=20,
                            bgcolor=ft.Colors.SURFACE,
                            border_radius=10,
                            border=ft.border.all(1, ft.Colors.OUTLINE)
                        ),

                        # Paso 2: Seleccionar archivo
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Container(
                                        content=ft.Text("2", color=ft.Colors.SURFACE, size=14, weight=ft.FontWeight.BOLD),
                                        width=28, height=28,
                                        border_radius=14,
                                        bgcolor=ft.Colors.PRIMARY,
                                        alignment=ft.alignment.center
                                    ),
                                    ft.Text("Cargar archivo Excel", size=15, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)
                                ], spacing=10),
                                ft.Container(height=10),
                                ft.Row([
                                    btn_seleccionar,
                                    ft.Container(width=15),
                                    self.archivo_text
                                ], alignment=ft.MainAxisAlignment.START)
                            ]),
                            padding=20,
                            bgcolor=ft.Colors.SURFACE,
                            border_radius=10,
                            border=ft.border.all(1, ft.Colors.OUTLINE)
                        ),

                        # Paso 3: Seleccionar columna
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Container(
                                        content=ft.Text("3", color=ft.Colors.SURFACE, size=14, weight=ft.FontWeight.BOLD),
                                        width=28, height=28,
                                        border_radius=14,
                                        bgcolor=ft.Colors.PRIMARY,
                                        alignment=ft.alignment.center
                                    ),
                                    ft.Text("Seleccionar columna a homologar", size=15, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)
                                ], spacing=10),
                                ft.Container(height=10),
                                self.columna_dropdown
                            ]),
                            padding=20,
                            bgcolor=ft.Colors.SURFACE,
                            border_radius=10,
                            border=ft.border.all(1, ft.Colors.OUTLINE)
                        ),

                        # Botón y status
                        ft.Container(height=10),
                        ft.Row([self.btn_homologar], alignment=ft.MainAxisAlignment.CENTER),
                        ft.Container(height=10),
                        self.progress_bar,
                        self.status_text,

                        # Preview
                        ft.Container(height=10),
                        ft.Container(
                            content=self.preview_table,
                            alignment=ft.alignment.center
                        )

                    ], spacing=15, horizontal_alignment=ft.CrossAxisAlignment.CENTER, scroll=ft.ScrollMode.AUTO),
                    padding=25,
                    expand=True,
                    alignment=ft.alignment.top_center
                )
            ], expand=True, spacing=0),
            bgcolor=ft.Colors.SURFACE,
            expand=True,
            visible=False
        )

    def _on_eps_change(self, e):
        """Cuando se selecciona una EPS"""
        self.selected_eps = e.control.value

        # Mostrar logo
        if self.selected_eps == "MUTUALSER":
            self.eps_logo.src = os.path.join(self.ASSETS_DIR, "img", "eps", "mutualser.png")
            self.eps_logo.visible = True
        elif self.selected_eps == "COOSALUD":
            self.eps_logo.src = os.path.join(self.ASSETS_DIR, "img", "eps", "coosalud.png")
            self.eps_logo.visible = True
        elif self.selected_eps == "SANITAS":
            self.eps_logo.src = os.path.join(self.ASSETS_DIR, "img", "eps", "sanitas.png")
            self.eps_logo.visible = True
        elif self.selected_eps == "PREVISORA":
            logo = os.path.join(self.ASSETS_DIR, "img", "eps", "previsora.png")
            if os.path.exists(logo):
                self.eps_logo.src = logo
                self.eps_logo.visible = True
            else:
                self.eps_logo.visible = False

        # SANITAS agrupa 2 tablas: mostrar sub-selector y esperar elección.
        if self.selected_eps == "SANITAS":
            if self.sanitas_tipo_dropdown is not None:
                self.sanitas_tipo_dropdown.visible = True
                # Conservar selección previa si existe; si no, pedirla.
                if self.sanitas_tipo not in ("normal", "insumos"):
                    self.sanitas_tipo = None
                    self.sanitas_tipo_dropdown.value = None
                    self._sanitas_processor = None
                    self.df_homologacion = None
                    self.status_text.value = "Elige tabla Sanitas: NORMAL o INSUMOS"  # type: ignore
                    self.status_text.color = ft.Colors.ON_SURFACE_VARIANT  # type: ignore
                    self._update_button_state()
                    self.page.update()
                    return
            self._cargar_homologacion_sanitas(self.sanitas_tipo or "normal")
        else:
            if self.sanitas_tipo_dropdown is not None:
                self.sanitas_tipo_dropdown.visible = False
                self.sanitas_tipo_dropdown.value = None
            self.sanitas_tipo = None
            self._cargar_homologacion()
        self._update_button_state()
        self.page.update()

    def _on_sanitas_tipo_change(self, e):
        """Cuando se elige tabla Sanitas (NORMAL o INSUMOS)"""
        self.sanitas_tipo = e.control.value
        self._cargar_homologacion_sanitas(self.sanitas_tipo or "normal")
        self._update_button_state()
        self.page.update()

    def _cargar_homologacion_sanitas(self, tipo: str = "normal"):
        """Carga el homologador de Sanitas según tabla elegida.

        - normal: sanitas_homologador_2.xlsx (ERP -> DGH), aplicada a la
          columna seleccionada.
        - insumos: sanitas_homologador.xlsx (CUM / IUM RDA / CODIGO PRODUCTO),
          aplicada con cascada flexible a la columna seleccionada.
        """
        self.sanitas_tipo = tipo
        try:
            normal_path = get_homologador_path("sanitas")
            insumos_path = HOMOLOGADOR_FILES.get("sanitas_insumos", "")
        except Exception as ex:
            self.status_text.value = f"Error obteniendo ruta de homologación: {ex}"  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self._sanitas_processor = None
            self.df_homologacion = None
            self.page.update()
            return

        if tipo == "insumos":
            proc = SanitasProcessor(
                homologador_path=normal_path,
                homologador_insumos_path=insumos_path,
            )
            self._sanitas_processor = proc
            if not insumos_path or not os.path.exists(insumos_path):
                self.status_text.value = f"Homologador Sanitas Insumos no encontrado: {insumos_path}"  # type: ignore
                self.status_text.color = ft.Colors.RED  # type: ignore
                self.df_homologacion = None
                self.page.update()
                return
            if not proc.load_homologador_insumos():
                self.status_text.value = " | ".join(proc.errors)  # type: ignore
                self.status_text.color = ft.Colors.RED  # type: ignore
                self.df_homologacion = None
                self.page.update()
                return
            # Cargar también el normal si existe (para objeciones mixtas).
            try:
                if normal_path and os.path.exists(normal_path):
                    proc.load_homologador()
            except Exception:
                pass
            self.df_homologacion = proc.insumos_df
            self.status_text.value = f"Homologación SANITAS INSUMOS cargada: {len(self.df_homologacion)} registros"  # type: ignore
            self.status_text.color = ft.Colors.GREEN  # type: ignore
            return

        # tipo == "normal" (comportamiento previo)
        _normal_path = normal_path

        self._sanitas_processor = SanitasProcessor(homologador_path=normal_path)

        if not normal_path or not os.path.exists(normal_path):
            self.status_text.value = f"Homologador Sanitas no encontrado: {normal_path}"  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self.df_homologacion = None
            self.page.update()
            return

        if not self._sanitas_processor.load_homologador():
            self.status_text.value = " | ".join(self._sanitas_processor.errors)  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self.df_homologacion = None
            self.page.update()
            return

        self.df_homologacion = self._sanitas_processor.homologador_df
        self.status_text.value = f"Homologación SANITAS cargada: {len(self.df_homologacion)} registros"  # type: ignore
        self.status_text.color = ft.Colors.GREEN  # type: ignore

    def _cargar_homologacion(self):
        """Carga el archivo de homologación de la EPS seleccionada"""
        if not self.selected_eps:
            return

        path = self.HOMOLOGACION_PATHS.get(self.selected_eps)
        if not path:
            try:
                path = get_homologador_path(self.selected_eps.lower())
            except Exception:
                path = ""
        if not path or not os.path.exists(path):
            self.status_text.value = f"Archivo de homologación no encontrado: {path}"  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self.df_homologacion = None
            self.page.update()
            return

        try:
            self.df_homologacion = pd.read_excel(path)
            self.df_homologacion.columns = self.df_homologacion.columns.str.strip()

            # Pre-calcular COD_SERV_FACT solo para MUTUALSER
            if self.selected_eps == "MUTUALSER" and 'COD_SERV_FACT' in self.df_homologacion.columns:
                self._todos_cod_serv_fact = set(
                    self.df_homologacion['COD_SERV_FACT']
                    .dropna().astype(str).str.strip().tolist()
                )
                self._todos_cod_serv_fact.discard('0')
                self._todos_cod_serv_fact.discard('')
            else:
                # COOSALUD no usa COD_SERV_FACT (por ahora)
                self._todos_cod_serv_fact = None

            self.status_text.value = f"Homologación {self.selected_eps} cargada: {len(self.df_homologacion)} registros"  # type: ignore
            self.status_text.color = ft.Colors.GREEN  # type: ignore

        except Exception as ex:
            self.status_text.value = f"Error cargando homologación: {ex}"  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self.df_homologacion = None

    def _on_file_selected(self, e):
        """Cuando se selecciona un archivo"""
        if not e.files or len(e.files) == 0:
            return

        self.archivo_path = e.files[0].path
        self.archivo_text.value = os.path.basename(self.archivo_path)  # type: ignore
        self.archivo_text.color = ft.Colors.ON_SURFACE  # type: ignore

        # Cargar archivo y obtener columnas
        try:
            self.df_archivo = pd.read_excel(self.archivo_path)
            self.columnas_disponibles = list(self.df_archivo.columns)

            # Actualizar dropdown de columnas
            self.columna_dropdown.options = [  # type: ignore
                ft.dropdown.Option(col, col) for col in self.columnas_disponibles
            ]
            self.columna_dropdown.disabled = False  # type: ignore
            self.columna_dropdown.value = None  # type: ignore
            self.columna_seleccionada = None

            self.status_text.value = f"Archivo cargado: {len(self.df_archivo)} filas, {len(self.columnas_disponibles)} columnas"  # type: ignore
            self.status_text.color = ft.Colors.ON_SURFACE_VARIANT  # type: ignore

        except Exception as ex:
            self.status_text.value = f"Error leyendo archivo: {ex}"  # type: ignore
            self.status_text.color = ft.Colors.RED  # type: ignore
            self.columna_dropdown.disabled = True  # type: ignore

        self._update_button_state()
        self.page.update()

    def _on_columna_change(self, e):
        """Cuando se selecciona una columna"""
        self.columna_seleccionada = e.control.value
        self._update_button_state()
        self.page.update()

    def _update_button_state(self):
        """Actualiza el estado del botón de homologar"""
        sanitas_ok = True
        if self.selected_eps == "SANITAS":
            sanitas_ok = self.sanitas_tipo in ("normal", "insumos")
        self.btn_homologar.disabled = not (  # type: ignore
            self.selected_eps and
            sanitas_ok and
            self.archivo_path and
            self.df_archivo is not None and
            self.columna_seleccionada and
            self.df_homologacion is not None
        )

    def _buscar_codigo_homologado(self, codigo):
        """Busca código homologado usando las reglas de la EPS"""
        if self.df_homologacion is None or pd.isna(codigo):
            return ''

        # PREVISORA (tabla CODIGO PREVISORA -> codigo homologado,
        # insensible a mayúsculas: el archivo real trae minúsculas).
        if self.selected_eps == "PREVISORA":
            try:
                codigo_str = str(codigo).strip()
                if not codigo_str or codigo_str == 'nan':
                    return ''
                norm = {str(c).strip().upper(): c for c in self.df_homologacion.columns}
                col_prev = norm.get("CODIGO PREVISORA")
                col_homo = norm.get("CODIGO HOMOLOGO")
                if col_prev is None or col_homo is None:
                    for cand_prev, cand_homo in (
                        ("CODIGO PREVISORA", "codigo homologado"),
                        ("Código Servicio de la ERP", "Código producto en DGH"),
                    ):
                        if cand_prev in self.df_homologacion.columns and cand_homo in self.df_homologacion.columns:
                            col_prev, col_homo = cand_prev, cand_homo
                            break
                if col_prev is None or col_homo is None:
                    return ''
                mask = self.df_homologacion[col_prev].astype(str).str.strip() == codigo_str
                resultado = self.df_homologacion[mask]
                if resultado.empty:
                    codigo_num = ''.join(filter(str.isdigit, codigo_str))
                    if codigo_num:
                        mask = (
                            self.df_homologacion[col_prev].astype(str)
                            .str.replace(r'\D', '', regex=True) == codigo_num
                        )
                        resultado = self.df_homologacion[mask]
                if not resultado.empty:
                    val = resultado.iloc[0][col_homo]
                    if pd.notna(val):
                        cod = str(val).strip()
                        if cod and cod not in ('0', 'nan'):
                            return cod
                return ''
            except Exception as e:
                print(f"Error homologando {codigo}: {e}")
                return ''

        try:
            codigo_str = str(codigo).strip()
            if not codigo_str or codigo_str == 'nan':
                return ''

            col_erp = 'Código Servicio de la ERP'
            col_producto = 'Código producto en DGH'

            # Verificar columnas
            if col_erp not in self.df_homologacion.columns or col_producto not in self.df_homologacion.columns:
                return ''

            codigo_numerico = ''.join(filter(str.isdigit, codigo_str))

            # Buscar en Código Servicio de la ERP
            mask = self.df_homologacion[col_erp].astype(str).str.strip() == codigo_str
            resultado = self.df_homologacion[mask]

            if resultado.empty and codigo_numerico:
                mask = self.df_homologacion[col_erp].astype(str).str.replace(r'\D', '', regex=True) == codigo_numerico
                resultado = self.df_homologacion[mask]

            if not resultado.empty:
                codigo_producto = resultado.iloc[0][col_producto]

                if pd.notna(codigo_producto):
                    cod_str = str(codigo_producto).strip()

                    if cod_str and cod_str != '0' and cod_str != 'nan':
                        # COOSALUD: Homologación directa sin verificar COD_SERV_FACT
                        if self.selected_eps == "COOSALUD":
                            return cod_str

                        # MUTUALSER: Verificar si existe en COD_SERV_FACT
                        if self._todos_cod_serv_fact and cod_str in self._todos_cod_serv_fact:
                            return cod_str

                        # Búsqueda flexible para MUTUALSER
                        if self._todos_cod_serv_fact:
                            cod_numerico = ''.join(filter(str.isdigit, cod_str))
                            if cod_numerico:
                                for cod in self._todos_cod_serv_fact:
                                    if ''.join(filter(str.isdigit, cod)) == cod_numerico:
                                        return cod

            return ''

        except Exception as e:
            print(f"Error homologando {codigo}: {e}")
            return ''

    def _generar_objeciones_sanitas(self, df_archivo):
        """Genera el archivo de Objeciones de Sanitas (formato Dinámica).

        Reutiliza SanitasProcessor: cómputo total (CRNCXC, CRNCONOBJ de 6,
        SLNSERPRO por cascada/normal, CROVALOBJ, CRDOBSERV) + formato de
        objeciones. Retorna la ruta generada o None si el archivo no tiene
        estructura Sanitas (se conserva solo el homologado por columna).
        Carga ambos homologadores (normal + insumos) si faltan, sin importar
        la tabla elegida en el manual, para que las filas mixtas homologuen.
        """
        proc = self._sanitas_processor
        if proc is None or df_archivo is None or df_archivo.empty:
            return None
        # Asegurar ambos homologadores (el manual puede haber cargado solo uno).
        if proc.homologador_df is None:
            try:
                normal_path = get_homologador_path("sanitas")
                if normal_path and os.path.exists(normal_path):
                    proc.homologador_path = normal_path
                    proc.load_homologador()
            except Exception:
                pass
        # Insumos en manual: misma fuente que el automático, no fatal si falta.
        if proc.insumos_df is None:
            proc.homologador_insumos_path = HOMOLOGADOR_FILES.get("sanitas_insumos", "")
            if proc.homologador_insumos_path:
                try:
                    proc.load_homologador_insumos()
                except Exception:
                    pass
        detalle = proc.homologate({"sanitas": df_archivo.copy()})
        if detalle is None or detalle.empty:
            return None
        return proc._generar_archivo_objeciones(detalle, self.OUTPUT_PATH)

    def _on_homologar(self, e):
        """Ejecuta la homologación"""
        def worker():
            try:
                self.btn_homologar.disabled = True  # type: ignore
                self.progress_bar.visible = True  # type: ignore
                self.status_text.value = "Homologando..."  # type: ignore
                self.status_text.color = ft.Colors.ON_SURFACE_VARIANT  # type: ignore
                self.page.update()

                # Hacer copia del dataframe
                df_resultado = self.df_archivo.copy()  # type: ignore

                # Homologar cada valor de la columna seleccionada
                total = len(df_resultado)
                homologados = 0
                no_homologados = 0
                preview_data = []

                for idx, valor in enumerate(df_resultado[self.columna_seleccionada]):
                    if self.selected_eps == "SANITAS":
                        es_insumo = (self.sanitas_tipo == "insumos")
                        codigo_homologado = self._sanitas_processor.homologar_codigo_servicio(valor, es_insumo=es_insumo)  # type: ignore
                    else:
                        codigo_homologado = self._buscar_codigo_homologado(valor)

                    if codigo_homologado:
                        df_resultado.at[idx, self.columna_seleccionada] = codigo_homologado  # type: ignore
                        homologados += 1
                        if len(preview_data) < 5:
                            preview_data.append((str(valor), codigo_homologado))
                    else:
                        no_homologados += 1
                        if len(preview_data) < 5 and str(valor).strip():
                            preview_data.append((str(valor), "No encontrado"))

                # Actualizar progreso cada 100 registros
                if idx % 100 == 0:
                    self.progress_bar.value = idx / total  # type: ignore
                    self.page.update()

                # Guardar archivo
                os.makedirs(self.OUTPUT_PATH, exist_ok=True)

                nombre_original = os.path.splitext(os.path.basename(self.archivo_path or "resultado"))[0]  # type: ignore
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                if self.selected_eps == "SANITAS":
                    sufijo_eps = f"SANITAS_{(self.sanitas_tipo or 'normal').upper()}"
                else:
                    sufijo_eps = str(self.selected_eps)
                nombre_salida = f"{nombre_original}_homologado_{sufijo_eps}_{timestamp}.xlsx"
                ruta_salida = os.path.join(self.OUTPUT_PATH, nombre_salida)

                df_resultado.to_excel(ruta_salida, index=False)

                # SANITAS manual también genera el Objeciones (el que se
                # carga a Dinámica) cuando el archivo tiene estructura Sanitas.
                objeciones_path = None
                if self.selected_eps == "SANITAS" and self.df_archivo is not None:
                    objeciones_path = self._generar_objeciones_sanitas(self.df_archivo)

                # Mostrar preview
                self.preview_table.rows = [  # type: ignore
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(orig, size=12)),
                        ft.DataCell(ft.Text(hom, size=12, color=ft.Colors.GREEN if hom != "No encontrado" else ft.Colors.RED))
                    ]) for orig, hom in preview_data
                ]
                self.preview_table.visible = True  # type: ignore

                # Status final
                self.progress_bar.visible = False  # type: ignore
                status = (
                    f"¡Homologación completada!\n"
                    f"Resumen: {homologados} homologados | {no_homologados} sin homologar\n"
                    f"Guardado en: {nombre_salida}"
                )
                if objeciones_path:
                    status += f"\nObjeciones: {os.path.basename(objeciones_path)}"
                self.status_text.value = status  # type: ignore
                self.status_text.color = ft.Colors.GREEN  # type: ignore
                self.btn_homologar.disabled = False  # type: ignore
                self.page.update()

                # Abrir carpeta de destino
                import subprocess
                subprocess.Popen(f'explorer "{self.OUTPUT_PATH}"')

            except Exception as ex:
                self.progress_bar.visible = False  # type: ignore
                self.status_text.value = f"Error: {ex}"  # type: ignore
                self.status_text.color = ft.Colors.RED  # type: ignore
                self.btn_homologar.disabled = False  # type: ignore
                self.page.update()

        threading.Thread(target=worker, daemon=True).start()

    def show(self):
        """Muestra la vista"""
        self.container.visible = True
        self.page.update()

    def hide(self):
        """Oculta la vista"""
        self.container.visible = False
        self.page.update()
