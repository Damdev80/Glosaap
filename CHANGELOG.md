# Changelog - Glosaap

Todos los cambios notables en este proyecto serán documentados en este archivo.

El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/).

---

## [0.22.0] - 2026-12-28

### 📊 Gestión de glosas: mismo criterio que el tablero Glosapp
- **Respuestas (aceptado):**
  - Por cada renglón glosado se toma solo la **última respuesta confirmada** (`CROESTADO = 1`), y el aceptado se acota a entre 0 y el valor glosado.
  - Antes se sumaban todas las respuestas (`CROESTADO` 1 y 3), así que un renglón respondido varias veces contaba doble.
  - El periodo ahora es la **fecha de la glosa**, ya no la fecha en que se creó la respuesta.
- **Pendientes:**
  - Se cuenta cada **renglón de glosa del periodo** que no tiene ninguna respuesta confirmada.
  - Antes eran documentos sin ningún trámite, sobre todo el histórico y con devoluciones: un documento respondido a medias aparecía como resuelto.
  - El listado sigue agrupado por documento.
- **Verificación:** en noviembre de 2026 contra DGH, el aceptado ($31.191.361) y el pendiente ($1.013.870.959, 12.049 renglones) quedan idénticos a los del tablero.
- **Sin cambios:** el valor glosado y los desgloses (las glosas repetidas se siguen contando).
- **Tablero Glosapp:** los cambios que le corresponden quedan en `docs/tablero_glosapp_cambios.sql`.
  - No quitar las glosas repetidas.
  - Tratar las "Factura devuelta" como devolución.
  - Si la factura no trae EPS, tomar la del contrato.
- **Portal web:** los textos de ayuda de Gestión explican el criterio nuevo.

---

## [0.21.0] - 2026-12-24

### 🧾 Nueva EPS — nueva regla antes del intermedio
- **CUPS repetido con otro concepto que explica la diferencia:** si una factura suma más que su valor de objeción en radicación y un `codigo_servicio` aparece varias veces con conceptos distintos, se eliminan las filas sobrantes cuya suma es justo la diferencia (±1 peso). Su `codigo_glosa` y su nota aclaratoria pasan a la fila que queda del mismo CUPS (`1101 // 1203`).
  - Ejemplo: 890201 · 1101 · 80.000 + 890201 · 1203 · 50.000 + 993501 · 1101 · 50.000 con radicación de 130.000 da 890201 · 1101 // 1203 · 80.000 y 993501 · 1101 · 50.000. La factura queda `CONCILIADA_TRAS_UNIFICAR` y no va al intermedio.
  - Admite varios CUPS repetidos a la vez y conserva siempre al menos una fila por CUPS.
  - Si no hay forma de cuadrar, o hay varias formas distintas, la factura no se toca y sigue yendo al intermedio para revisión.
  - El `codigo_servicio` no cambia, así que la homologación es la misma. Las filas unificadas quedan marcadas como `DUPLICADO_DIFERENCIA_UNIFICADO`.
  - La regla anterior (mismo CUPS y mismo valor) sigue igual.

---

## [0.20.1] - 2026-12-24

### 🎨 Interfaz
- **Fechas con calendario:** los campos Desde y Hasta de Nueva EPS, Fomag y Familiar ya no se escriben. Se elige la fecha en un calendario (clic en el campo o en el ícono) y la ✕ la quita; vacío sigue significando el periodo por defecto. Cada campo guarda el formato que espera su portal (`AAAA-MM-DD`, o `AAAA/MM/DD` en Familiar).
- Nuevo componente reutilizable `date_input` en `app/ui/design`.

---

## [0.20.0] - 2026-12-24

### 🎨 Interfaz (rediseño, empezando por Descarga Web de Nueva EPS)
- **Distribución 65/35 con ancho máximo:** arriba la barra de pasos; debajo, a la izquierda, la configuración en tarjetas separadas (Credenciales · Reporte y periodo · Procesamiento) con la barra de acciones; a la derecha, el panel de **Actividad**. En ventanas estrechas las columnas se apilan, y en pantallas anchas el contenido no pasa de 1180 px.
- **Stepper nuevo** con estados claros: pendiente (número), en ejecución (spinner), completado (✓), fallido (✕) y esperando revisión (pausa), cada uno con su texto.
- **Panel de Actividad:** estado en vivo, avisos, resultados (Abrir / Abrir carpeta) y eventos con hora. Incluye un estado vacío, uno de carga y uno de error ("El proceso se detuvo" con el motivo). Solo muestra lo que el proceso reporta.
- **Estilo más sobrio:** sin sombras, radios de 4–8 px y un solo tono de borde. Acción primaria sólida y secundaria con contorno neutro.
- **Sidebar:** la opción activa se marca de forma discreta (fondo tenue, texto azul e indicador lateral), las demás tienen hover y los rótulos de sección son más finos.
- Nuevas piezas reutilizables en `app/ui/design`: `section_card`, `empty_state`, `spinner`, `Constrained` (ancho máximo), `banner(stacked=True)` y `badge(loading=True)`.
- Sin cambios en procesadores, scrapers, SQL ni en la lógica de descarga.

---

## [0.19.1] - 2026-12-23

### 🎨 Interfaz
- **Descarga Web en una sola columna**: arriba, la barra de pasos en horizontal (Iniciar sesión → Descargar → … → Objeciones). Debajo, la Configuración en dos columnas (Credenciales | Reporte y periodo); al iniciar se pliega a un resumen con "Editar". Luego viene el Progreso a todo el ancho, con avisos, archivos y registro. Reemplaza el formulario a la izquierda con el panel a la derecha de la 0.19.0.

---

## [0.19.0] - 2026-12-23

### ✨ Nuevas Características
- **Nueva interfaz, fase 1 (app de escritorio)**
  - **Sistema de diseño** (`app/ui/design/`): tokens de color, tipografía y espaciado, y componentes comunes. Incluye encabezado de pantalla, tarjetas, secciones, botones, campos, badges, banners, notificaciones, stepper y panel de progreso. Se ve igual en modo claro y oscuro.
  - **Descarga Web rediseñada**:
    - La selección de portal usa tarjetas con un indicador de "Credenciales guardadas".
    - Cada portal se muestra en dos columnas: a la izquierda el formulario por secciones (Credenciales, Periodo, Opciones); a la derecha el **panel de progreso**.
    - El panel trae pasos marcados (en curso, listo, error, esperando revisión) y el tramo actual. También muestra avisos, los archivos generados con "Abrir" / "Abrir carpeta" y un registro legible con hora y color por tipo de mensaje.
    - En Nueva EPS, el paso "Revisión manual" queda en espera con un aviso y el botón "Continuar proceso". Si al entrar hay un intermedio pendiente, se avisa arriba con "Abrir" y "Continuar".
  - **Actualizaciones**:
    - La versión nueva se avisa con un **banner discreto** arriba del contenido ("Actualizar", "Ver novedades", "Recordarme mañana"), en vez de un diálogo que bloquea al iniciar.
    - El diálogo nuevo muestra la versión actual → nueva, el tamaño, la fecha y las novedades completas con scroll. La descarga indica MB, %, velocidad y tiempo restante, con un error claro y "Reintentar".
    - La búsqueda manual muestra una notificación ("Estás al día").
  - `scripts/preview_ui.py` y `scripts/capture_preview.ps1` abren cada pantalla con datos de ejemplo para revisarla.

---

## [0.18.1] - 2026-12-23

### 🐛 Correcciones
- **Nueva EPS muestra los archivos**: al terminar el paso 1 se abre el `Intermedio_NUEVA_EPS` en Excel para revisarlo; al terminar el paso 2 (o si no hubo nada que revisar) se abre la carpeta `OBJECIONES` con las Objeciones y los Pendientes. Antes solo se indicaba la ruta.

---

## [0.18.0] - 2026-12-23

### ✨ Nuevas Características
- **Nueva EPS en 2 pasos**: el proceso se detiene antes de armar las Objeciones.
  - **Paso 1 (Iniciar Descarga)**: las facturas `CONCILIADA` y `CONCILIADA_TRAS_UNIFICAR` quedan apartadas. Las demás van a `OBJECIONES\Intermedio_NUEVA_EPS_<ts>.xlsx` (hoja `Revisar`). Las columnas en verde se pueden editar; las grises `REF_*` muestran el estado, la suma de ítems, el valor de la radicación y la diferencia.
  - **Paso 2 (botón "Continuar proceso (Objeciones)")**: lee el intermedio corregido, le suma las conciliadas y hace la homologación y el cruce SQL sobre todo. Luego genera el Consolidado, las Objeciones y los Pendientes. Las filas borradas en el intermedio no pasan.
  - El avance se guarda en disco (`.estado_NUEVA_EPS_<ts>.json`), así que se puede continuar aunque se haya cerrado Glosaap o desde otro PC. Cada proceso se completa una sola vez.
  - Si el intermedio sigue abierto en Excel, avisa que hay que cerrarlo.
  - Si no hay nada que revisar, genera las Objeciones directamente.
- **ESTADO_CARTERA en Objeciones de Nueva EPS**: nueva columna al lado de `CRNCXC` con el estado de cartera de la factura en DGH (`CRNCXC.CXCESTCAR`: Radicada, Objetada, Aceptada, …). Es solo informativa. Si la factura no está en DGH dice "No encontrada en DGH"; si no hay conexión, "Sin conexión SQL".

---

## [0.17.7] - 2026-12-22

### ✨ Nuevas Características
- **Pendientes de Nueva EPS**: junto al archivo de Objeciones (carpeta `OBJECIONES`) se genera `Pendientes_NUEVA_EPS_<ts>.xlsx`, solo si hay algo que revisar. Tiene tres hojas:
  - **Codigos sin homologar**: cada `codigo_servicio` que no está en el homologador, con descripción, filas, facturas, valor total y el `SLNSERPRO` que se usó.
  - **SLNSERPRO sin homologar**: el detalle por fila (`Fila_Objeciones`, factura, servicio, valor). Indica si el código se tomó del cruce SQL (hay que validarlo) o si quedó vacío.
  - **CRNCONOBJ a revisar**: las filas en `REVISAR`, con el código original y los códigos que no están en la tabla de prioridad.
- El mensaje al terminar la descarga dice cuántos pendientes hay.

---

## [0.17.6] - 2026-12-22

### 🐛 Correcciones
- **Objeciones Nueva EPS**:
  - `CRNCONOBJ` ya viene depurado: un solo código por fila según la tabla de prioridad. La hoja vuelve a las 15 columnas estándar, sin `CRNCONOBJ_DEFINITIVO`.
  - `CDCONSEC` cuenta facturas, no líneas: todas las líneas de una factura comparten el consecutivo.
  - `CDFECDOC` lleva la fecha en que se hace el proceso (D/M/AAAA).
  - `SLNSERPRO` lleva el código de servicio DGH: el homologado o, si no hay, el código del ítem cruzado en SQL. Antes ponía el OID interno de la base de datos.
  - `CTNCENCOS` queda en blanco.
  - El archivo `Objeciones_NUEVA_EPS_*.xlsx` se guarda en la subcarpeta `OBJECIONES` (`...\NUEVA_EPS\OBJECIONES`).

---

## [0.17.5] - 2026-12-22

### 🐛 Correcciones
- **Descarga Nueva EPS (SABI) con archivo bloqueado**: si un CSV con el mismo nombre estaba abierto en la carpeta de red (por ejemplo en Excel), fallaba con `EBUSY: resource busy or locked` y se perdía toda la descarga. Ahora se guarda con un nombre que lleva fecha y hora y queda un aviso en el registro. Si la carpeta de red tampoco responde, se guarda en una carpeta temporal local (`%TEMP%\glosaap_sabi`).

---

## [0.17.4] - 2026-12-22

### 🐛 Correcciones
- **Objeciones Nueva EPS, `CROFECOBJ`**: ahora sale de `fecha_notificacion` del reporte de radicación de SABI, cruzada por número de factura. Antes usaba `fecha_respuesta_glosa` del reporte de glosas. Si falta el reporte de radicación o la factura no tiene fecha, queda vacía y se registra en el log.

---

## [0.17.3] - 2026-12-22

### 🐛 Correcciones
- **Objeciones Nueva EPS**: estas columnas quedan fijas en todas las filas:
  - `CROREFERE` vacía (antes llevaba el número de glosa de SABI).
  - `IDRIPS` vacía (antes llevaba el `item_id`).
  - `CROCLAOBJ` = `0`.
  - `CROOBSERV` = `REG, GLOSA REPORTADA EN PLATAFORMA FACTRAMED`.

---

## [0.17.2] - 2026-12-22

### 🐛 Correcciones
- **Tabla de prioridad de objeciones Nueva EPS**: `app/config/nueva_eps_prioridad_objeciones.json` quedaba excluida por la regla `*.json` del `.gitignore`. Por eso la v0.17.1 se publicó sin ella, y el procesamiento de Nueva EPS fallaba. Ahora está versionada y se incluye en el instalador.

---

## [0.17.1] - 2026-12-22

### ✨ Nuevas Características
- **Nueva EPS: código único de objeción**: la hoja Objeciones trae `CRNCONOBJ_DEFINITIVO` justo después de `CRNCONOBJ`. Cuando un servicio viene con varios conceptos (`"SO4101 // FA5801"`), se elige el de menor orden en la tabla configurable `app/config/nueva_eps_prioridad_objeciones.json`. Un solo código se deja igual; varios con alguno fuera de la tabla dan `REVISAR` (con registro en el log). No se modifican `CRNCONOBJ` ni las demás columnas, y no se unen filas. Para archivos ya generados: `python -m app.service.processors.nueva_eps_codigo_objecion <archivo.xlsx>`.

### 🐛 Correcciones
- **"Ver web" con el puerto caído**: el botón abría `localhost:3015` (el servidor de desarrollo de Next), que solo existe con `npm run dev`. Ahora la app levanta su propio portal (API + dashboard) en `127.0.0.1:8085`; si ese puerto lo ocupa otro programa, usa el siguiente libre, y si ya hay un portal Glosaap abierto, lo reutiliza. `GLOSA_WEB_PORTAL_URL` sigue forzando una URL.
- **El instalador no incluía el dashboard**: `build.py` no empaquetaba `web/out` ni uvicorn. Ahora los incluye.

---

## [0.17.0] - 2026-12-22

### ✨ Nuevas Características
- **Informe de glosas sin devoluciones**: las tablas (servicios, centros de costo, motivos, conceptos, facturadores, detalle, diferencias mensuales) muestran solo glosas; las devoluciones (`CCOTIPCON = 1` o `CROESTCXC = 0`, las filas "SIN SERVICIO ASOCIADO") quedan en su vista propia.
- **KPIs separados**: `Total objetado` = glosas + devoluciones, `Glosas` y `Devoluciones` por separado, en el portal, Excel y PDF. `valor_total_glosado` ahora es solo glosas y hay una clave nueva, `valor_total_objetado`.
- **Recaudo y reincidencia**: separan el glosado de lo devuelto (`valor_devuelto`); la reincidencia ya no cuenta devoluciones.
- **Caché de la API web**: TTL configurable (`GLOSA_WEB_CACHE_TTL`, 300 s por defecto), `refresh=1` y cabecera `X-Cache`; los errores no se guardan.
- **Portal web (UI/UX)**:
  - Tablas grandes con cabecera y primera columna fijas, orden con `aria-sort` y virtualización a partir de 200 filas.
  - Estados vacío y error iguales en todas las vistas, con "Reintentar" y "Quitar filtros".
  - Mejoras de accesibilidad: etiquetas asociadas, `aria-*` y popovers que se cierran con clic fuera o con Escape.
  - Fuentes IBM Plex locales: el build ya no necesita internet.

### 🐛 Correcciones
- **Totales**: poblaciones excluyentes de glosa y devolución, el mismo filtro de entidad en todos los informes y conciliaciones completas (sin `TOP 100`).
- **Sin conexión a DGH**: el portal responde `503 SQL_UNAVAILABLE` en vez de mostrar datos de ejemplo (la vista previa solo existe con `GLOSA_ALLOW_PREVIEW=1`).
- **Clasificación de devoluciones**: también reconoce tildes y mayúsculas y el motivo `DE`.
- **Selector de EPS**: incluye las que solo tienen devoluciones.
- **Diferencias mensuales**: los meses sin glosas aparecen en cero.
- **Portal web**: peticiones cancelables, búsqueda con debounce que se cancela al limpiar filtros, claves de fila estables, el cambio de EPS conserva la sección y no aparece "Sin datos" mientras carga.

### 🔧 Interno
- `dgh_sql_provider` y `glosas_report_exporter` divididos en paquetes (se mantienen los módulos de compatibilidad); `page.tsx` dividido en hooks y pestañas; eliminado el código muerto del frontend; ESLint en configuración plana.

## [0.16.0] - 2026-12-14

### ✨ Nuevas Características
- **Descarga Dual Simultánea en Nueva EPS (SABI)**: Opción por defecto `Ambos: Glosas por servicio + Radicación` en `NuevaEpsScraper` y `WebDownloadView` para descargar `glosas_servicio` y `radicacion` en una sola sesión y procesarlos automáticamente al finalizar.
- **Procesador `NuevaEpsProcessor` con Validación Cruzada y Cascada SQL**:
  - Validación por factura comparando `sum(valor_glosa)` de `glosas_servicio` vs `valor_objecion` de `radicacion`, unificando conceptos duplicados (`//`) y validando contra SQL Server.
  - Nuevo `DghSqlGlosasProvider.fetch_factura_items(num_factura)` con fallback `SLNFACTUR2` → `ADNINGRES1` y homologación en cascada de 3 niveles sobre `SLNSERPRO` (Código IPS/CUPS, Valor ±`$100`, Nombre `>= 75%`).
  - Cruce contra `nueva_eps_homologador.xlsx` y generación de `NUEVA_EPS_consolidado_<ts>.xlsx` (hojas `Consolidado` y `Validacion_Facturas`) + `Objeciones_NUEVA_EPS_<ts>.xlsx` (15 columnas estándar).


## [0.15.0] - 2026-12-11

### ✨ Nuevas Características
- **Descarga Web Automatizada Nueva EPS (SABI)**: Nuevo scraper `NuevaEpsScraper` integrado en **Descarga Web** (`neps.auditoriavco.com` → `Confirmo lectura` → `Recursos Externos` → `Ingresar a SABI` → `/reportes-radicacion`). Divide rangos multi-mes automáticamente por mes calendario (máx. 31 días) y soporta `Glosas por servicio (ítem)` y los demás reportes SABI.
- **Segunda Fase — Unificación Automática a `.xlsx`**: Consolidación de todos los archivos `.csv`/`.xlsx` descargados en un solo archivo Excel (`.xlsx`) con encabezado estilizado, inmovilización de fila y autofiltro.

### 🐛 Correcciones
- **Notación de Miles de Millones (`MM`) en Dashboard Web**: Ajuste de `formatCopCompact()` en `web/src/lib/format.ts` para mostrar `$10.95MM` en lugar de `$10.95B` en cifras iguales o superiores a mil millones de pesos.


## [0.14.1] - 2026-12-07

### ✨ Nuevas Características
- **Diseño Minimalista Unificado en Todas las Vistas Web (Fase 4)**: Se extendió el estilo minimalista clínico-financiero (tarjetas limpias sin ruido visual, cifras tabulares, `DataBarCell` en columnas `%`, `SeverityChip` consistentes y tablas sin rejilla vertical) a **Informe de Glosas**, **Por Servicio**, **Diferencias Mensuales**, **Top Motivos**, **Top Conceptos**, **Por Facturador**, **Trazabilidad**, **Telemetría** y paginación.
- **Tabla Compacta de Centros de Costo y Filas Expandibles**: Tabla principal reducida a 7 columnas esenciales (Top 8 por defecto con botón `Ver todos`) y conceptos truncados a 1 línea en la vista expandible para mostrar Conceptos, Entidades (NIT) y Facturas simultáneamente en pantalla.

### 🐛 Correcciones
- **Limpieza visual de `KpiCard`, `ParetoCentrosChart`, `WorkspaceSidebar` y `InsightBanner`**: Eliminación de degradados, bandas multicolores y bordes verticales en tablas para una lectura más clara.


## [0.14.0] - 2026-12-04

### ✨ Nuevas Características
- **Portal Web Analítico de Glosaap (`web/` + API FastAPI LAN)**: Nuevo portal web interactivo en Next.js (App Router) + React + TypeScript servido directamente por FastAPI en `0.0.0.0:8085` (accesible desde cualquier PC de la red local sin requerir Node.js en tiempo de ejecución, además de `Iniciar_Portal_Web.bat`).
- **Rediseño Analítico de Centros de Costo**:
  - Sistema de diseño con tokens CSS (modo claro/oscuro), bordes redondeados modernos y paleta semántica multicolor por severidad, motivo (`AU`, `CL`, `CO`, `FA`, `SO`, `TA`) y tipo de servicio.
  - 4 tarjetas KPI con conteo animado, sparklines, variación mensual y barra de progreso sobre facturado.
  - Banner de hallazgos automáticos (*Lectura Rápida*), gráfico **Pareto 80/20** interactivo con cross-filtering, barra de búsqueda (`Ctrl+K`), vistas guardadas (*Mis vistas*) y panel lateral de *Filtros Avanzados*.
  - Tabla con `@tanstack/react-table` + virtualización, barra de datos incrustada en `%`, tendencia mensual, selección múltiple y filas expandibles con desglose de **Conceptos**, **Entidades (NIT)** y **Facturas más afectadas**.
- **Diferencias Mensuales y Analítica Mercurio**: Comparativo mes a mes para cortes trimestrales/semestrales, más vistas de **Trazabilidad** y **Telemetría**.
- **Sidebar Colapsable 100vh en App de Escritorio (Flet)**: Barra lateral unificada con persistencia de navegación.

### 🐛 Correcciones
- **Acceso Multi-PC / LAN del Portal Web**: Exportación estática (`web/out/`) servida en un único puerto (`8085`) con CORS configurable y detección automática de IP local en `run_web_api.py`.


## [0.13.0] - 2026-12-01

### ✨ Nuevas Características
- **Select de Entidades / EPS por NIT y Agrupación Configurable (Requerimiento N.° 3)**: El selector inicial **Entidad / EPS (NIT)** lista y filtra siempre por NIT (`GENTERCER.TERNUMDOC` + `TERNOMCOM`), unificando múltiples planes de beneficios de una misma entidad sin eliminar el filtro de agrupación (**NIT / Entidad** vs. **Plan de Beneficios**).
- **Dos Nuevas Tablas Resumen (UI, Excel y PDF)**:
  - **Por Centro de Costos (`CTNCENCOS`)**: agrupa glosas, facturas afectadas y valor glosado por código y nombre de centro de costos.
  - **Top Motivos Generales**: consolida los motivos en las 6 categorías estándar (`AU` Autorizaciones, `TA` Tarifas, `SO` Soportes, `CO` Cobertura, `CL` Calidad y `FA` Facturación, incluyendo homologación de códigos numéricos DGH `1xx`–`6xx`).
- **Clasificación y Códigos CUM / IUM en "Por Servicio"**: Integración con `SLNPROHOJ`, `INNPRODUC`, `INNCUMRDA`, `INNIUMRDA`, `SLNSERHOJ`, `GENSERIPS` y `GENCONFAC` para clasificar cada servicio en **Medicamento**, **Insumo**, **Consulta**, **Estancia**, **Procedimiento** o **Servicio**, incorporar el código de servicio/CUPS e incluir los códigos **CUM** y/o **IUM** en medicamentos.
- **Campos Adicionales de Fechas, Referencia y Oportunidad**: Incorporación de `ReferenciaGlosaEPS` (`CROREFERE`), `FechaFactura` (`CXCDOCFECHA`), `FechaServicio` (`SERFECSER`), `FechaRegistroGlosa` (`CDFECCRE`), `DiasEntreFacturaYGlosa` y `CodigoCentroCosto` en la vista Detalle y en las 23 columnas de la hoja `Detalle de Glosas` del Excel (7 hojas en total; PDF ejecutivo compacto de 5 tablas).
- **Filtros Locales Interactivos en Tablas**: Filtros instantáneos en memoria sobre las tablas para **Clasificación** (`Medicamento`, `Insumo`, `Consulta`, `Estancia`, `Procedimiento`, `Servicio`), **Estado**, **Motivo** y **Clase de objeción**, más botón de limpieza rápida.

---

## [0.12.1] - 2026-11-30

### 🐛 Correcciones
- **Compatibilidad de Informe de Glosas con Driver ODBC Nativo de Windows (`SQL Server`)**: Conversión de parámetros de fecha en `DghSqlGlosasProvider` (`fetch_records` y `fetch_breakdowns`) a `datetime(YYYY, MM, DD, 0, 0, 0)` (`SQL_TYPE_TIMESTAMP`) y ajuste de `Connection Timeout` en `build_connection_string()` para que las consultas SQL funcionen sin errores (`HYC00`) en equipos sin *ODBC Driver 17/18* instalado, conservando la protección frente a `DATEFORMAT dmy`.
- **Corrección de `KeyError: 'usuario_auditor'` en Fallback de Previsualización**: Merge automático con `DEFAULT_COLUMN_MAPPING` en `ExternalTableSchema.__post_init__()` y acceso seguro `.get()` en `_generate_preview_records()`, evitando que un fallo de conexión SQL sea enmascarado por `'usuario_auditor'` y mostrando siempre el diagnóstico real en el banner.

---

## [0.12.0] - 2026-11-27

### ✨ Nuevas Características
- **Nuevo Módulo "Informe de Glosas" (SQL Server – Dinámica Gerencial)**: Pestaña independiente integrada en `AnalyticsDashboardView` para consultar glosas directamente en modo de solo lectura contra SQL Server (`DGEMPRES91` vía `pyodbc` con `DghSqlGlosasProvider`). Soporta cortes **Semanal**, **Quincenal**, **Mensual**, **Trimestral**, **Semestral** y **Personalizado** (modos *Últimos N días* y *Periodo calendario*), filtro por Entidad/EPS y deduplicación automática del valor facturado por factura única.
- **3 Consultas Analíticas Integradas (DGH)**: Incorporación de desgloses por rango de fechas para **Glosas por Servicio** (`SLNSERPRO`), **Glosas por Facturador** (`SLNFACTUR` / `GENUSUARIO`) y **Top Conceptos de Objeción** (`CRNCONOBJ` con clasificación Administrativa/Asistencial), navegables directamente mediante sub-vistas interactivas en la pantalla del informe.
- **Motor de Exportación Dual (Excel 5 Hojas + PDF Ejecutivo)**:
  - **Excel (`.xlsx`)**: Libro corporativo de 5 hojas (`Resumen del Informe`, `Glosas por Servicio`, `Glosas por Facturador`, `Top Conceptos Objecion` y `Detalle de Glosas`) con formato monetario, encabezados estilizados y autofiltro.
  - **PDF (`.pdf`)**: Resumen gerencial compacto en formato tabular nativo con tarjetas KPI y 3 tablas ejecutivas (**Resumen por Entidad / EPS**, **Top Conceptos de Objeción** y **Glosas por Facturador**), sin volcar el detalle fila por fila.
- **Rediseño UX/UI del Informe de Glosas**: Cabecera compacta con chip de estado SQL en línea, selector de fechas con calendario nativo (`DatePicker`), 5 tarjetas KPI de alto contraste, tira horizontal desplazable de entidades con filtro por clic y barra de participación, búsqueda local instantánea y tabla paginada de 50 registros por página.
- **Gestión Segura de Credenciales SQL**: Diálogo `Configurar SQL` que persiste la contraseña exclusivamente en el almacén seguro local de Windows (Keyring/DPAPI mediante `CredentialManager`), sin credenciales en texto plano en el código ni en el repositorio.

### 🐛 Correcciones
- **Compatibilidad SQL Server `DATEFORMAT dmy` y Valores `Decimal`**: Envío parametrizado de objetos `datetime.date` en consultas `pyodbc` para evitar el error 242 en perfiles SQL en español, y conversión precisa de tipos `Decimal` y moneda colombiana en el motor de reportes.
- **Estabilidad de Layout Flet 0.27.6 y Empaquetado**: Eliminación de colapso visual en pestañas Flet con `Row(wrap=True)` e inclusión explícita de `pyodbc` en `requirements.txt`, `build.py` y `glosaap.spec` para el ejecutable empaquetado.

---

## [0.11.37] - 2026-11-23

### 🐛 Correcciones
- **Verificación de Actualizaciones al Iniciar la App (`check_on_startup`)**: Corrección del mecanismo de auto-actualización para que verifique nuevas versiones en GitHub inmediatamente al abrir la aplicación, sin quedar suspendido por intervalos de 24 horas (`is_due()`) ni omitir notificaciones a usuarios de versiones desactualizadas.
- **Fecha de Objeción CROFECOBJ Centralizada y Robusta (Sanitas, Mutualser, Coosalud, Previsora)**: Extracción unificada y universal en `app.core.date_utils.parse_email_date`. Soporta correos con nombres de días y meses en español (ej. `jueves, 20 de noviembre`), conectores (`"de"`), comentarios de huso horario (`(COT)`, `(UTC)`), formatos RFC 2822 e ISO 8601. Adicionalmente se implementó persistencia en disco de los metadatos de adjuntos (`metadata.json`) y sincronización de timestamp de archivo (`os.utime`), garantizando que `CROFECOBJ` conserve la fecha real del correo incluso si la app se reinicia o se procesa por lotes.
- **Cálculo de Métricas Financieras en el Dashboard**: Corrección en todos los procesadores de EPS (`Sanitas`, `Mutualser`, `Coosalud`, `Previsora`) y en el servicio de correos para computar y propagar `valor_total_facturado` y `valor_total_glosado` (u `valor_total_objetado`) en el resumen de procesamiento. Ahora los KPIs de **Total Facturado** y **Total Objetado** en el Dashboard Analítico reflejan los montos reales de las facturas auditadas.

---

## [0.11.36] - 2026-11-20

### 🐛 Correcciones
- **Fecha de Objeción en Sanitas (`CROFECOBJ`)**: Corrección del error donde Sanitas asignaba la fecha del día de procesamiento en lugar de la fecha original de recepción del correo. Se implementó un parser RFC 2822 multietapa en `_parse_email_date` que limpia comentarios de zona horaria como `(COT)` y `(UTC)`, normaliza meses en español y extrae la fecha real del correo. Adicionalmente, se integró búsqueda por columnas de fecha internas en el Excel (`FECHA NOTIFICACION`, `FECHA RADICACION`) y resolución insensible a rutas/slashes en `AttachmentService` mediante coincidencia normalizada y por nombre de archivo (`basename`).

### ✨ Nuevas Características
- **Telemetría y Métricas Automáticas en Descargas y Procesamiento**: Instrumentación completa en segundo plano de todos los flujos de descarga web (`FamiliarScraper`, `FomagScraper`), descarga IMAP y procesadores de glosas (`Mutualser`, `Coosalud`, `Sanitas`, `Previsora`). Ahora cada descarga y lote procesado reporta automáticamente sus métricas operativas y transaccionales a la API Glosapp (`10.10.10.18:8081`), reflejándose en tiempo real en los KPIs y tablas del Dashboard.
- **Rastreo Automático de Sesión**: Apertura y cierre automático de sesión de usuario en la API (`/sesiones/abrir`, `/sesiones/{id}/cerrar`) durante el ciclo de vida de autenticación.

---

## [0.11.35] - 2026-11-20

### ✨ Nuevas Características
- **Dashboard Analítico y Trazabilidad 100% vh**: El Dashboard principal se adapta dinámicamente al 100% de la altura y ancho del viewport (`100% vh`). Las 5 tarjetas KPI se expanden equitativamente sin márgenes muertos, las tablas de lotes y telemetría cuentan con scroll interno independiente, y se incorporaron contenedores de estado vacío informativos y centrados.
- **Escritura y Trazabilidad en Base de Datos (API Mercurio v1)**: Conexión y persistencia verificada contra la API REST de Glosapp (`10.10.10.18:8081`). Soporte completo para registro de apertura/cierre de sesiones, eventos de auditoría técnica (`/logs`), telemetría de rendimiento operativo (`/metricas`) e ingesta transaccional de lotes con facturas y detalles (`/lotes/completo`).
- **Navegación Unificada con Sidebar Persistente**: Shell de aplicación con barra lateral fija que no desaparece al cambiar de módulo, botones de retorno contextuales hacia el Dashboard y maximización automática de ventana tras el inicio de sesión.

### 🐛 Correcciones
- **Notificaciones Flotantes Centradas**: Rediseño de las alertas SnackBar para evitar barras que cruzaban todo el monitor, fijando su ancho a una píldora flotante centrada de 380px.
- **Compatibilidad de Esquema en Métricas**: Normalización automática de parámetros en `GlosappApiClient.registrar_metricas` para cumplir estrictamente con el esquema `MetricaIn` de la API de producción.


## [0.11.34] - 2026-11-12

### 🐛 Correcciones
- **Descarga Web (Fomag y Familiar) en equipos sin Chromium de Playwright**: cuando un PC de usuario no tiene el navegador propio de Playwright descargado en `%APPDATA%\Glosaap\browsers`, los scrapers detectan y utilizan automáticamente el **Google Chrome** o **Microsoft Edge** ya instalado en Windows (`executable_path`), o en su defecto autoinstalan Chromium mediante el driver interno embebido, evitando el error `chrome-headless-shell.exe doesn't exist`.


## [0.11.33] - 2026-11-12

### ✨ Nuevas Características
- **Reglas de procesamiento por EPS (`?`)**: cada tarjeta de EPS en la pantalla de selección (`EpsCard`/`EpsScreen`) y el botón de procesamiento en la vista de correos (`MessagesView`) cuentan ahora con un botón `?` que muestra en la tarjeta flotante de ayuda las reglas específicas de **Mutualser**, **Coosalud**, **Sanitas** y **Previsora** (filtro de correo, archivos de entrada, homologación, reglas de objeciones y salidas).
- **Fomag (Horus) — Informe Prestador por tramos**: nuevo flujo de descarga en `FomagScraper` y `WebDownloadView` que navega por **Cuentas médicas → Informe prestador** (`/cuentasMedicas/informePrestador`), aplica filtros de fecha (`Desde` / `Hasta`), selecciona **Tipo = Trazabilidad** y descarga en formato **Excel** (con resolución manual del CAPTCHA). Si el rango supera el tope de 14 días del portal, lo divide automáticamente en tramos consecutivos de hasta 14 días y descarga un Excel por tramo (`fomag_trazabilidad_AAAAMMDD_AAAAMMDD.xlsx`).

### 🧪 Tests
- Nuevos casos en `tests/test_guide.py` validando la cobertura de reglas para todas las EPS habilitadas y el botón `?` en tarjetas y vista de mensajes.
- Nuevos casos en `tests/test_fomag_scraper.py` para parseo de fechas, partición en tramos de 14 días, descarga multi-tramo y manejo de errores.


## [0.11.32] - 2026-11-09

### ✨ Nuevas Características
- **Instalador Windows (Fase B)**: instalador Inno Setup por usuario
  (`installer/glosaap.iss`, `build.py --installer`) en
  `%LOCALAPPDATA%\Glosaap`, sin admin, AppMutex anti doble instancia y
  anti-instalación-encima. Se mantiene el ZIP portable. CI compila,
  verifica Setup + `.sha256` y hace smoke test de instalación,
  arranque y desinstalación real antes de publicar (fail-closed);
  `updater.py` suma preflight de disco (ZIP × 3 + 50 MB)
- **Guías interactivas (Fase C)**: tour de primera vez al llegar al
  dashboard (una sola vez, con "no volver a mostrar"), botón de guía en
  Dashboard y Mensajes, y botón `?` en Herramientas, Homologación,
  Homologador manual, Mix Excel, Descarga Web y EPS. Cinta de pasos
  Buscar → Descargar → Procesar → Revisar en la vista de correos,
  actualizada en cada etapa del flujo

### 🐛 Correcciones
- `CROVALOBJ` en Mutualser y resto de EPS: el parser monetario
  compartido ya no interpreta `"$ 3.404"` como el decimal `3.404`.
  Reconoce el grupo final de 3 dígitos como separador de miles y
  exporta `3404`. Cubre espacios duros (`\xa0`), símbolo de moneda,
  formatos `1.234,56` / `1,234.56` y negativos
- Guía interactiva: el tour creaba un `AlertDialog` nuevo por paso y se
  apilaban sin cerrarse; ahora es una sola tarjeta flotante no modal
  que siempre se retira al cerrar. La ayuda de Mensajes parpadea la
  cinta de pasos y el botón Procesar como focus guiado

### 📚 Documentación
- Nuevas `docs/GUIA_ADMIN.md` (red, homologadores, updates, diagnóstico)
  y `docs/GUIA_NUEVA_EPS.md` (integración de una EPS con ejemplo
  Previsora); `DEVELOPER_GUIDE.md` corregido a la API real (Template
  Method) y rutina de release obligatoria

### 🧪 Tests
- Nuevo `tests/test_release_consistency.py`: valida en CI la versión
  sincronizada, la entrada completa del CHANGELOG y que cada EPS
  resuelva su homologador desde `HOMOLOGADOR_FILES`
- Nuevo `tests/test_installer.py`: AppId estable, instalación por
  usuario, mutex compartido `main.py` ↔ `.iss`, archivos requeridos y
  preflight de disco
- Nuevo `tests/test_guide.py`: contenido del tour/ayudas, cinta de pasos
  y navegación del overlay no modal
- Nuevo `tests/test_valor_monetario.py`: 85 casos de valores monetarios
  (incluye exportación real de objeciones) en las 4 EPS


## [0.11.31] - 2026-11-04

### ✨ Nuevas Características
- Previsora fase 2: archivo de objeciones `Objeciones_Previsora_<ts>.xlsx`
  (set estándar 15 columnas, `CROFECOBJ` por fecha de correo,
  `SLNSERPRO` homologado) y columna `FECHA_CORREO` en el registro.
  `CRNCONOBJ` sale vacío (el PDF no trae concepto de glosa) y
  `GENUSUARIO4=1103858268`: confirmar ambos antes de montar.
- Homologador real `Previsora_homologador.xlsx` (91 filas,
  `CODIGO PREVISORA` -> `codigo homologado`) conectado en settings,
  servicio, homologador manual (insensible a mayúsculas) y gestión;
  la UI de PREVISORA muestra registro + objeciones con homologados.


## [0.11.30] - 2026-11-04

### 🐛 Correcciones
- `py main.py` con el Python del sistema ya no revienta con
  `ModuleNotFoundError: No module named 'flet'`: `main.py` detecta si no
  corre en el venv y se relanza solo con `.venv\Scripts\python.exe`
  (mismo patrón que `build.py`).


## [0.11.29] - 2026-10-30

### ✨ Nuevas Características
- Nueva EPS Previsora Seguros SOAT: procesador de PDFs de liquidación
  (`PrevisoraProcessor`) que genera `PREVISORA_REGISTRO_<ts>.xlsx` con
  NRO_FACTURA + columnas rojas (Cant/Código/Procedimiento/%/Cobrado/
  Objeción/Liquidado) + Observación. Objeciones aún NO (fase 2).
- Filtro IMAP por asunto "Registrado: Notificación agrupada" (contiene) +
  remitente `radicacionambulatorio@laconcepcion.org`, botón Procesar
  PREVISORA, tarjeta EPS con logo y homologador manual/gestión cableados
  (tabla `previsora_homologacion.xlsx` pendiente).

### 🐛 Correcciones
- Búsqueda IMAP con tildes (ej. "Notificación"): el criterio viaja como
  bytes UTF-8 con `CHARSET UTF-8` (este imaplib codifica en ASCII) y
  fallback sin tildes si el servidor lo rechaza.
- Parseo Previsora reescrito al formato real: ítems delimitados por su
  línea de encabezado con valores desnudos, variantes de rótulos,
  bloque huérfano a primera factura y volcado `PREVISORA_DEBUG_*.txt`
  para diagnóstico.


## [0.11.28] - 2026-10-29

### ✨ Nuevas Características
- Sanitas agrupado en UI: una tarjeta SANITAS abre las 2 tablas
  (Normal + Insumos) en Gestión Homologación y Homologador Manual.
- Homologador Manual Sanitas Insumos: cascada CUM/IUM/Producto con
  `es_insumo=True` y archivo `_SANITAS_INSUMOS_`.

### 🐛 Correcciones
- Descargas Sanitas ya no se sobrescriben: adjuntos con mismo nombre
  se guardan como `base_<msg_id>.xlsx` (antes quedaba 1 solo archivo).
- Sanitas lee todas las hojas del xlsx (`sheet_name=None` + concat)
  en `extract_data` y `process_glosas`, no solo la primera.


## [0.11.27] - 2026-10-29

### 🐛 Correcciones
- Búsqueda Sanitas: dedupe de descargas por ID de mensaje (antes por
  asunto; como Sanitas repite asunto, solo descargaba 1 archivo).

### ✨ Nuevas Características
- CRUD de homologación para las dos tablas Sanitas (normal e insumos)
  en Herramientas → Homologación.


## [0.11.26] - 2026-10-29

### ✨ Nuevas Características
- Mutualser: unificación por servicio cuando hay código SO4801 (conserva
  SO4801 y absorbe observaciones de otros conceptos con ` // `).

### 🐛 Correcciones
- CI: smoke build sin `--icon` inexistente (llevaba roto enmascarado por
  `continue-on-error`).


## [0.11.25] - 2026-10-26

### 🐛 Correcciones
- Homologador Manual: se elimina la tarjeta "Configuración Sanitas"
  (modos y columna de procedimiento). SANITAS vuelve al flujo estándar
  igual que las demás EPS (seleccionar EPS → cargar archivo → elegir
  columna → homologar) usando solo el homologador normal ERP → DGH.

### 🔧 Mejoras Técnicas
- Se elimina `settings.get_homologador_paths()` (código muerto tras
  simplificar el homologador manual de Sanitas).


## [0.11.24] - 2026-10-24

### ✨ Nuevas Características
- Homologador Manual con soporte para SANITAS: mismo flujo que las demás
  EPS (seleccionar EPS → cargar archivo → elegir columna → homologar),
  usando el homologador normal ERP → DGH (`sanitas_homologador_2.xlsx`).

### 🔧 Mejoras Técnicas
- `SanitasProcessor.homologar_codigo_servicio()` y `es_insumo()` extraídos
  como API reutilizable; `homologate()` ahora los consume (sin lógica
  duplicada).
- `homologador_manual_view.py` deja de hardcodear rutas UNC de homologación.


## [0.11.23] - 2026-10-23

### 🐛 Correcciones
- Sanitas: columna prestador se resuelve por contenido (PROCEDIMIENTO +
  PRESTADOR, tolerante a tildes/orden) en vez de literal exacto; ya no cae
  en `CODIGO PROCEDIMIENTO` solo.
- Sanitas: columnas numéricas con vacíos (floats 7.0/1.0 de Excel) paddeden
  a "07"/"01", no "70"/"10".


## [0.11.22] - 2026-10-23

### ✨ Nuevas Características
- Homologación Sanitas en dos vías: INSUMOS por cascada CUM/IUM RDA/
  CODIGO PRODUCTO (`sanitas_homologador.xlsx`); resto por homologador
  normal (`sanitas_homologador_2.xlsx`, prestador→homólogo).
- Código de objeción Sanitas de 6 caracteres (GENERAL 1-6 → FA/TA/SO/AU/
  CO/CL, ESPECIFICO/APLICACIÓN a 2 dígitos, APLICACIÓN vacía → "01").
- Observación Sanitas vacía → "MVC EN <procedimiento>".
- Homologación Sanitas por columna CODIGO PROCEDIMIENTO PRESTADOR.


## [0.11.21] - 2026-10-22

### 🐛 Correcciones
- Build reproducible: PyInstaller fijado a `6.22.3` en CI y releases (la
  versión sin fijar del runner no empaquetaba `flet_desktop` y el exe moría
  en el preflight con "No module named 'flet_desktop'").
- `build.py` falla rápido si `flet_desktop` falta o difiere de versión en
  el entorno de build, en vez de producir un exe cojo.


## [0.11.20] - 2026-10-22

### 🐛 Correcciones
- Exe portable: empaquetar `flet_desktop` (`--collect-all`); sin esto flet
  intentaba `sys.executable -m pip install` y el exe se re-ejecutaba en
  bucle infinito (decenas de procesos `Glosaap.exe`, uno por segundo).
- Preflight en `main.py`: si falta el visor Flet en el exe, salida limpia
  con mensaje en vez del bucle de re-ejecución.


## [0.11.19] - 2026-10-22

### ✨ Nuevas Características
- Sanitas end-to-end: reglas de negocio, homologación y cableado UI (`3d084b6`)

### 🐛 Correcciones
- Sanitas: nombre exacto de columna de valor (`f9dedc8`)
- Arranque en Windows: prints de diagnóstico con emojis movidos a logger (crash `UnicodeEncodeError` en consola cp1252)
- `imap_client`: import faltante de `email.message` (fallaba según orden de imports)
- `main.py`: stdout/stderr forzados a UTF-8 al arrancar


## [0.11.18] - 2026-10-21

### ✨ Nuevas Características
- Búsqueda Sanitas por remitente y asunto exacto a nivel IMAP
- Ventana con memoria, atajos ESC/F5, diálogo de settings único
- Release automático desde tag con ZIP + checksum en CI

### 🐛 Correcciones
- Build invoca PyInstaller vía python -m (sin depender del PATH)
- Tarjeta Sanitas sin badge de desarrollo


## [0.11.17] - 2026-10-20

### 🔄 Actualizaciones verificadas
- Verificación SHA256 del ZIP antes de instalar (fail-closed)
- Rollback automático si la instalación falla
- Updater auto-actualizable, botón omitir versión e intervalo real

### ✨ Nuevas Características
- EPS Sanitas visible con aviso de en desarrollo
- Resumen post-procesado con homologados y no homologados
- Búsqueda exacta por patrón de asunto de cada EPS
- Progreso con botón cancelar y confirmaciones antes de borrados

### 🔧 Mejoras Técnicas
- Secretos migrados a keyring/DPAPI, navegación por canal único
- Logs silenciosos en búsquedas masivas, botones minimalistas

## [Unreleased]

### ✨ Nuevas Características
- **Sistema de Temas Claro/Oscuro**: Toggle en el dashboard para cambiar entre temas
- **Descarga por Web**: Nueva opción para descargar glosas desde portales web (Familiar, Fomag)
- **Navegación mejorada**: Botones de navegación en todas las vistas

### 🐛 Correcciones
- Corregido bug donde el contenido del dashboard se veía detrás de otras vistas
- Solucionado problema de pantalla negra al cambiar tema antes de iniciar sesión
- Eliminada navegación por tecla ESC que causaba comportamientos inesperados

### 🔧 Mejoras Técnicas
- Migración completa a `ft.Colors.*` para soporte de temas
- Todos los contenedores ahora tienen `bgcolor=ft.Colors.SURFACE` para evitar transparencia
- Refactorizado `ThemeManager` para mejor gestión de colores
- Simplificado `toggle_theme()` para dejar que Flet maneje las actualizaciones automáticamente

### 📚 Documentación
- Creado `DEVELOPER_GUIDE.md` con guía completa para desarrolladores
- Actualizado `README.md` con información actualizada del proyecto
- Documentadas buenas prácticas para uso de colores y temas

---

## [0.11.16] - 2026-02-05

### 🐛 Correcciones
- **Fechas individuales por correo en COOSALUD**: cada glosa usa la fecha de su propio correo en vez de una fecha global (`3f336ff`, `920aef5`, tag `v0.11.16`)

### 📚 Documentación
- Comentario de carga de variables de entorno en `release.py` (`8b376ab`)

---

## [0.11.15] - 2026-02-02

### ✨ Nuevas Características
- Nuevo archivo de configuración de base de datos (`eb0b17a`)

### 🔧 Mejoras Técnicas
- Cambio de versión (`2d846bb`, tag `v0.11.15`)

---

## [0.11.14] - 2026-01-31

### 🔧 Mejoras Técnicas
- La ventana ya no cambia de tamaño si está maximizada o en pantalla completa; simplificado el breadcrumb en `ToolsView` (`c3e8892`)
- Eliminada la tarjeta de configuración de `ToolsView` (`53e995c`)
- Suprimido aviso de type checking (`4e78016`)

### 📚 Documentación
- Nueva guía para subir cambios a Git (`docs/GUIA_GIT_CAMBIOS.md`, `2c794ee`)

---

## [0.11.13] - 2026-01-30

### ✨ Nuevas Características
- **CoosaludProcessor con fecha de correo**: extrae la fecha del email con logging y `process_glosas` acepta `email_date` (`2711f18`, tag `v0.11.13`)

### 🔧 Mejoras Técnicas
- Merge de PR #1 y bumps de versión a 0.11.12 / 0.11.13 (`deea0b3`, `894231d`, `c8aa5ee`)

---

## [0.11.12] - 2026-01-29

### 🔧 Mejoras Técnicas
- Bump a 0.11.11; refactor del manejo de tema en vistas UI con métodos `rebuild` (`d7ecc6a`)
- Refactor de legibilidad: firmas de métodos simplificadas sin type hints (`c61fae7`, `33975f2`, tag `v0.11.12`)
- Componentes UI con colores adaptativos al tema (`e002a35`)

### 📚 Documentación
- Formato y enlaces del `README.md`, incluido el link a `DEVELOPER_GUIDE` (`3e172f2`, `86a74b3`)

---

## [0.11.11] - 2026-01-28

### ✨ Nuevas Características
- Refactor de `EmailService` y `CoosaludProcessor` con documentación ampliada; eliminadas pantallas obsoletas de login y mensajes (`47bfbd4`)

### 🐛 Correcciones
- Constructor de `BaseProcessor` acepta `homologador_path` como `Optional` (`6631539`)

### 🧪 Tests
- Tests de integración de `FomagScraper` y validación de carga de datos de servicios (`80b86a0`, `469d122`, tag `v0.11.11`)

---

## [0.11.8 - 0.11.10] - 2026-01-28

> Sin tags para este rango. Cambios verificables en commits intermedios entre `v0.11.7` y `v0.11.11`:

### ✨ Nuevas Características
- Bump a 0.11.7; mejora de type hints en encabezado de navegación y manejo de errores en `build.py` (`75c1fb4`, 2026-01-27)
- Bump a 0.11.9; mejor manejo de diálogos y notificaciones toast (`dc7cc60`, 2026-01-28)

### 🔧 Mejoras Técnicas
- Navegación y retroalimentación de carga entre vistas (`ac24fb5`)
- Limpieza de tests del scraper de Fomag (`ed47efa`)

### 🧪 Tests
- Nuevos tests unitarios para varios módulos (`0aecb16`)

---

## [0.11.6 - 0.11.7] - 2026-01-27

> Los tags `v0.11.6` y `v0.11.7` apuntan al mismo commit (`8e8ed8c`, cuyo mensaje indica bump a 0.11.5):

### 🐛 Correcciones
- El updater omite `updater.exe` en uso durante las actualizaciones (`8e8ed8c`)

---

## [0.11.5] - 2026-01-27

### 🔧 Mejoras Técnicas
- Mejora del proceso de build y script de release para integración con GitHub (`a424dfa`, tag `v0.11.5`; el mensaje del commit indica versión 0.11.4)

---

## [0.11.1 - 0.11.4] - 2026-01-27

> Los tags `v0.11.1`, `v0.11.2` y `v0.11.4` apuntan al mismo commit que `v0.11.0` (`901644d`); `v0.11.3` no tiene tag. Sin cambios propios en este rango:

### 🔧 Mejoras Técnicas
- Release script carga `GITHUB_TOKEN` desde `.env` (`901644d`)
- Refactor del script de build y del proceso de release (`3667409`)

---

## [0.11.0] - 2026-01-27

### ✨ Nuevas Características
- **Sistema de Actualizaciones Automáticas**: La app ahora verifica nuevas versiones automáticamente
- **Campo `fecha_correo`**: Se captura la fecha en que se recibe el correo con glosas
- **Merge inteligente por `id_detalle`**: Las observaciones se vinculan específicamente a cada servicio
- **Priorización de códigos**: Los códigos se ordenan por prioridad (FA > SO > AU > CO > CL > TA)

### 🐛 Correcciones
- Corregido problema de concatenación masiva de observaciones
- Mejorada la validación de tokens de GitHub
- Implementado uso de variables de entorno para credenciales

### 🔧 Mejoras Técnicas
- Refactorizado sistema de homologación
- Optimización de procesamiento de archivos masivos
- Mejor manejo de errores en build automático

### 📦 Actualizaciones de Dependencias
- Actualizado PyInstaller a última versión
- Agregado soporte para python-dotenv

---

## [0.10.0] - 2026-01-25

### ✨ Nuevas Características
- **Carga masiva de homologaciones**: Ahora puedes cargar múltiples códigos de una vez
- **Interfaz mejorada de gestión**: Dashboard actualizado

### 🐛 Correcciones
- Corregidos errores en procesamiento de Coosalud

---
