# Historia, Evolución y Contexto Técnico de Glosaap (Clínica La Concepción)

**Periodo cubierto:** `2025-11-19` – `2026-12-15`  
**Propósito del sistema:** Plataforma interna de la Clínica La Concepción para automatizar la descarga, lectura, homologación, radicación/objeción, analítica financiera y control gerencial de glosas y devoluciones frente a EPS/pagadores, el ERP **Dinámica Gerencial (DGH / SQL Server)** y la plataforma de telemetría **Mercurio**.

---

## 1. Evolución Cronológica por Etapas

### Etapa 1 — Origen, Arquitectura Modular e Ingesta de Correos (Nov – Dic 2025)
- **19/11/2025 (`8d44ecc`):** Primer commit del proyecto.
- **20/11/2025 – 28/11/2025:**
  - Estructuración modular de la aplicación de escritorio (Flet / Python): cliente IMAP (`imap_client.py`), servicio de correos (`email_service.py`), manejo de adjuntos Excel, Word y PDF (`attachment_service.py`), selector de rango de fechas (`DateRangePicker`) y pantallas de selección de EPS.
  - Primeros procesadores de glosas: **Mutualser** (eliminación de filas duplicadas AU/TA, formato de fecha, búsqueda de códigos de homologación) y primeros módulos de web scraping.
- **01/12/2025 – 02/12/2025:**
  - Gestor de sesión y credenciales (`session_manager`), vista de **Coosalud**, herramientas de **Homologación** (CRUD y homologador manual / por observación), **Mix Excel** (transferencia entre libros Excel) y configuración de empaquetado (`glosaap.spec`).

### Etapa 2 — Maduración Multi-EPS, Instalador y Endurecimiento (hasta Nov 2026)
- **Cobertura EPS y Homologación:**
  - **Mutualser:** Unificación por servicio cuando existe causal `SO4801` y corrección de miles enteros en `CROVALOBJ` (`v0.11.32`).
  - **Sanitas:** Homologación en dos vías (Insumos `CUM/IUM` + Normal `prestador->homologo`), homologador manual con modos `Auto/Normal/Insumos`, generación de archivo `Objeciones` para carga en Dinámica, procesamiento multi-archivo y corrección de `CROFECOBJ` desde fecha de correo (`v0.11.22` a `v0.11.28`, `v0.11.36`).
  - **Previsora Seguros SOAT:** Registro desde PDF, decodificación IMAP UTF-8, `FECHA_CORREO`, homologador real y generación de objeciones (`v0.11.29` – `v0.11.31`).
  - **FOMAG / Horus:** Integración de Informe Prestador (`v0.11.33`).
  - **Web Scraper multi-PC:** Detección de Chrome/Edge del sistema o auto-instalación de Chromium en equipos de usuario (`v0.11.34`).
- **Infraestructura, Calidad y Distribución (`v0.11.30` – `v0.11.37`):**
  - Limpieza P0/P1: eliminación de secretos legacy, rutas centralizadas en `settings`, redirección automática al `.venv` en `main.py`, matriz Python 3.11+ y CI estricto.
  - Instalador Windows con **Inno Setup**, auto-actualizador al inicio (`v0.11.37`), guías interactivas y tour de primera vez dentro de la app.

### Etapa 3 — Telemetría Mercurio, API REST y Rediseño Dashboard Desktop (17 – 27 Nov 2026)
- **17/11/2026 – 18/11/2026:**
  - Documentación y propuesta de base de datos en **Microsoft SQL Server** para trazabilidad de lotes, logs de auditoría y métricas de tiempo.
  - Implementación de `GlosappApiClient` y `AnalyticsDashboardView` conectados a la API REST de telemetría Mercurio (`v0.11.35`).
  - Rediseño del dashboard desktop con barra lateral persistente, skeleton loaders, layout `100vh` y cero emojis.

### Etapa 4 — Analítica SQL Server (DGH) y Reportes Ejecutivos (27 Nov – 01 Dic 2026)
- **`v0.12.0` (27/11/2026) y `v0.12.1` (30/11/2026):**
  - Conexión de solo lectura directa a **Dinámica Gerencial (SQL Server `DGEMPRES91`)** mediante `DghSqlGlosasProvider` (`app/service/dgh_sql_provider.py`).
  - Exportador oficial en `app/service/glosas_report_exporter.py`: libros Excel (`.xlsx`) multi-hoja y resumen ejecutivo PDF.
  - Compatibilidad con driver ODBC nativo de SQL Server.
- **`v0.13.0` (01/12/2026):**
  - Requerimiento 3 del Informe de Glosas: agrupación por **NIT/Entidad** y por **Plan**, desgloses por **Centro de Costo**, **Top Motivos Generales** (`AU, CL, CO, FA, SO, TA`), **Top Conceptos**, **Por Servicio** (clasificando Medicamento, Insumo, Estancia, Consulta, Procedimiento, Servicio con códigos `CUM`/`IUM`), **Por Facturador** y filtros combinados.

### Etapa 5 — Portal Web LAN Multi-PC y Rediseño UI/UX Minimalista (03 – 07 Dic 2026)
- **`v0.14.0` (04/12/2026) y `v0.14.1` (07/12/2026):**
  - Creación del backend **FastAPI** (`app/api/web_reports_api.py` + `run_web_api.py` en puerto `8085` accesible desde cualquier PC de la red LAN) sirviendo el frontend **Next.js (App Router) + React + TypeScript + Tailwind** (`web/`).
  - Rediseño completo orientado a analítica financiera clínica:
    - Design tokens en CSS variables (modo claro y oscuro), tipografía sans + monoespaciada tabular, color institucional `#188DCC` y colores semánticos por motivo y severidad.
    - Pantalla principal **Centros de Costo**: KPIs destacados, banner de insights automáticos, gráfico horizontal/Pareto con cross-filtering, barra de filtros con búsqueda global (`Ctrl+K`) y vistas guardadas ("Mis vistas"), tabla TanStack con data bars en `%`, filas expandibles con drill-down de conceptos y entidades NIT, y tabla de **Diferencias Mensuales** para búsquedas multimensuales (trimestral/semestral).

### Etapa 6 — Automatización Nueva EPS (SABI) y Cifras en Millones (11 – 14 Dic 2026)
- **`v0.15.0` (11/12/2026):**
  - Integración con portal **Nueva EPS / SABI** (`https://neps.auditoriavco.com/cuentas/`): inicio de sesión, acceso a SABI y descarga masiva de *Glosas por servicio (Ítem)* unificada en un solo `.xlsx`.
  - Ajuste de formato abreviado de cifras en el dashboard web (uso de `M` / `MM` en lugar de `B` para miles de millones en español).
- **`v0.16.0` (14/12/2026):**
  - Flujo completo de **homologación Nueva EPS SABI**:
    1. Descarga dual simultánea: *Glosas por servicio* + *Radicación - detalle de facturas*.
    2. Validación de suma de `valor_objecion` por factura entre ambos archivos y detección/unificación de ítems duplicados.
    3. Consulta SQL en cascada de 3 niveles contra `CRNCXC` / `SLNFACTUR` / `SLNSERPRO` / `INNPRODUC` / `GENSERIPS` / `CTNCENCOS`: Nivel 1 por código (`IPS`/`CUPS`/`CUM`), Nivel 2 por valor (`±$100`), Nivel 3 por similitud de nombre (`>= 75%`).
    4. Cruce con `nueva_eps_homologador.xlsx` y generación automática del archivo final de **Objeciones**.

### Etapa 7 — Matriz Integral de Control de Glosas y Devoluciones (10 Puntos Críticos) (15 Dic 2026)
Implementación completa en 3 fases sobre DGH SQL Server (`WITH (NOLOCK)` y fechas ISO `YYYYMMDD`), FastAPI y Next.js:
- **Fase 1 (Puntos 1, 3, 4, 5, 6):**
  - Inclusión de **Devoluciones** junto con Glosas (`CRNCONOBJ.CCOTIPCON IN (0, 1)` y `CRNRECOBJC.CROESTCXC`: `0=Factura Devuelta`, `1=Glosa Inicial`, `2=Glosa Ratificada`).
  - Cálculo de **vencimiento a 15 días hábiles en Colombia** (excluyendo fines de semana y festivos oficiales/Ley Emiliani) desde `CROFECOBJ`, con semáforo (`AL_DIA`, `PROXIMA_A_VENCER`, `VENCIDA`).
  - Clasificación de causal en `Asistencial` (`CL`), `Contractual` (`TA`, `CO`) y `Administrativa` (`FA`, `SO`, `AU`, `DE`) por prefijo de `CCOCODIGO`.
- **Fase 2 (Puntos 2, 7, 8 — Vista *Inventario y Gestión*):**
  - Endpoint `GET /api/v1/glosas/inventario-gestion` y componente `web/src/components/GestionResultadosView.tsx`.
  - **Inventario acumulado pendiente:** recepciones `CRNRECOBJC.CROESTADO = 1` sin trámite confirmado/radicado en `CRNTRAOBJC` (`CROESTADO IN (1, 3)`), más saldos de cartera en riesgo `CRNCXC.CXCESTCAR IN (3, 10, 11, 13)`.
  - **Glosas aceptadas y levantadas:** trámites `CRNTRAOBJC` (`CDTIPDOC = 2`), `CRNTRAOBJD` (`CTDVALOBJ`, `CTDVALAFENOT`) y `CRNRECOBJD.CROVALLEV`.
  - **Conciliaciones:** actas `CRNCONCILC` (`CDTIPDOC = 6`) con `CCOVALSOP`, `CCOVALACE`, `CCOVALCON` y `CCOVALPEN`.
- **Fase 3 (Puntos 9 y 10 — Vista *Recaudo y Reincidencia*):**
  - Endpoint `GET /api/v1/glosas/recaudo-reincidencia` y componente `web/src/components/RecaudoReincidenciaView.tsx`.
  - **Recaudo efectivo:** cruce de facturas objetadas contra `CRNCXC` (`CRNVALOR`, `CRNSALDO`), `CRNCXCC` (`CCVALABO`, `CCVALTRA`, `CCVALCRE`), `CRNCXCCA` (`CCAFECHA`, `CCAVALOR`) y `CRNMTRASL` (`CMTNVALOR`).
  - **Reincidencia y Planes de Acción:** detección en DGH de causales repetidas por centro de costo y repositorio SQLite local (`app/service/compromisos_store.py` + endpoints CRUD `/api/v1/glosas/compromisos`) para gestionar compromisos preventivos (`causal`, `centro_costo`, `responsable`, `fecha_limite`, `estado`).

---

## 2. Stack Tecnológico Actual
- **Desktop & Automatización:** Python 3.11+, Flet, Playwright, PyInstaller, Inno Setup, openpyxl, ReportLab/PDF, pyodbc.
- **Backend Web:** FastAPI + Uvicorn (puerto `8085` LAN), SQLite local para compromisos, SQL Server (DGH `DGEMPRES91`, solo lectura `WITH (NOLOCK)`), API Mercurio.
- **Frontend Web:** Next.js 15 (App Router, exportación estática a `web/out` y dev en puerto `3015`), React, TypeScript, Tailwind CSS, TanStack Table / Virtual, Framer Motion, GSAP.
- **Pruebas y Calidad:** `pytest` (23 pruebas API y exportador), `ruff`, `eslint`, `tsc --noEmit`.
