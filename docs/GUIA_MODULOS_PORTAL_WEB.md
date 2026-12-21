# Guía Detallada de Módulos — Portal Web Glosaap (Clínica La Concepción)

Este documento describe en detalle qué hace cada módulo visible en la barra lateral del Portal Web de Glosaap (`http://<servidor>:8085` / `:3015`), qué datos consulta y qué decisiones operativas o gerenciales permite tomar.

---

## Grupo 1: PRINCIPAL (Analítica sobre Recepciones de Glosas y Devoluciones — DGH)

Todos los módulos del grupo **PRINCIPAL** responden al filtro global de **Periodicidad** (`Semanal`, `Quincenal`, `Mensual`, `Trimestral`, `Semestral`, `Personalizado`), **Modo** (`Últimos N días` vs `Calendario`), **Entidad / Plan** y barra de filtros (`Ctrl+K`, Estado, Tipo de Servicio, Motivo General, Tipo de Objeción y Semáforo 15 días), y permiten exportar el libro oficial **Excel (.xlsx)** de 7 hojas y el resumen ejecutivo **PDF**.

---

### 1. Centros de Costo (`Alt+1`)
**Propósito:** Pantalla ejecutiva principal para identificar en segundos **dónde se concentra el mayor valor glosado** por servicio/área generadora de la clínica y qué hacer primero.
- **Fuente de datos:** `CRNRECOBJC` (`CDTIPDOC = 1`, `CROESTADO = 1`), `CRNRECOBJD`, `CRNCONOBJ` (`CCOTIPCON IN (0, 1)`), `SLNSERPRO` y `CTNCENCOS` (`COALESCE(det.CTNCENCOS, ser.CTCENCOS1)`).
- **Qué muestra:**
  - **Franja de KPIs:**
    - *Valor Total Glosado* (KPI destacado con proporción "Sobre facturado").
    - *Total Glosas y Devoluciones* (discriminando cantidad de devoluciones).
    - *Facturas Afectadas* (mostrando conteo de casos *Vencidos* y *Por vencer* a 15 días hábiles).
    - *Entidades / EPS* activas en el periodo.
  - **Banner de Insights Automáticos:** Hallazgos calculados dinámicamente (por ejemplo, concentración Pareto de los principales centros de costo y volumen por factura), con botón para filtrar directamente ese hallazgo.
  - **Visualización Principal (Pareto / Barras Horizontales):** Muestra los centros de costo ordenados por valor glosado y la curva acumulada del **80%**. Permite hacer **cross-filtering** al hacer clic sobre una barra.
  - **Tabla de Trabajo (TanStack Table):**
    - Porcentaje con **barra de datos incrustada (`DataBarCell`)**.
    - **Fila expandible (`+`)** con vista previa del detalle: desglose de **Conceptos que glosan** dentro de ese centro de costo y **Entidades (EPS / NIT)** asociadas, sin salir de la pantalla.
    - Densidad seleccionable (cómoda/compacta), ordenamiento por columna, selección múltiple, cifras en fuente monoespaciada tabular (`$XX,XM` con valor exacto en tooltip) y totales al pie.

---

### 2. Informe de Glosas (`Alt+2`)
**Propósito:** Tabla operativa detallada ítem por ítem de todas las glosas y devoluciones registradas en el periodo, diseñada para auditoría y respuesta puntual.
- **Fuente de datos:** Consulta base `DGH_GLOSAS_BASE_SQL` en SQL Server DGH, paginada desde FastAPI (`registros_page`).
- **Qué muestra:**
  - **Selección múltiple** por fila para revisión operativa.
  - **Identificación:** Número interno de glosa (`CDCONSEC`), referencia EPS (`CROREFERE`), número de factura (`CXCDOCUME`) y días transcurridos entre factura y glosa.
  - **Tipo de Objeción y Vencimiento 15 días hábiles (Colombia):**
    - Chip de tipo (`Glosa` vs `Devolucion`) y estado CXC (`Factura Devuelta`, `Glosa Inicial`, `Glosa Ratificada`).
    - Semáforo legal de respuesta a **15 días hábiles Colombia** (excluyendo fines de semana y festivos oficiales/Ley Emiliani): `AL_DIA`, `PROXIMA_A_VENCER` (`<= 3` días) y `VENCIDA`, con fecha límite calculada.
  - **Servicio y Codificación:** Chip de tipo (`Medicamento`, `Insumo`, `Estancia`, `Consulta`, `Procedimiento`, `Servicio`), descripción, código CUPS/IPS y códigos **CUM / IUM** cuando aplica a medicamentos.
  - **Valores y Motivo:** Valor facturado, valor glosado, código de motivo (`FA`, `TA`, `SO`, `AU`, `CO`, `CL`, `DE`), categoría causal (`Administrativa`, `Contractual`, `Asistencial`) y centro de costo.

---

### 3. Por Servicio (`Alt+3`)
**Propósito:** Agrupar y rankear las glosas según el servicio, procedimiento, medicamento o insumo específico que está siendo objetado.
- **Fuente de datos:** Agregación SQL sobre `SLNSERPRO`, `GENSERIPS`, `INNPRODUC`, `INNCUMRDA`, `INNIUMRDA` y `GENCONFAC`.
- **Qué muestra:**
  - Código de servicio (`SIPCODCUP` / `SIPCODIGO` / `IPRCODIGO`), nombre del servicio o producto, categoría (`Medicamento`, `Insumo`, `Estancia`, `Consulta`, `Procedimiento`, `Servicio`).
  - Códigos regulatorios **CUM** y **IUM** para medicamentos.
  - Cantidad de glosas, facturas afectadas, total valor glosado y participación porcentual.

---

### 4. Diferencias Mensuales (`Alt+4`)
**Propósito:** Comparar la evolución mes a mes cuando el usuario consulta periodos multimensuales (como **Trimestral**, **Semestral** o **Personalizado** de varios meses).
- **Fuente de datos:** Agrupación mensual de `CRNRECOBJC.CROFECOBJ` en `web_reports_api.py`.
- **Qué muestra:**
  - Cantidad de glosas, facturas afectadas y valor glosado por cada mes (`YYYY-MM`).
  - **Diferencia absoluta (`dif_valor_glosado`)** y **variación porcentual (`variacion_valor_pct`)** contra el mes inmediatamente anterior.
  - Indicador en barra lateral con la cantidad de meses comparados (ej. `6m` en el badge lateral).

---

### 5. Top Motivos (`Alt+5`)
**Propósito:** Clasificar el volumen financiero según la causal general de glosa (Resolución 3047 / 2284) para distinguir fallas administrativas, contractuales y asistenciales.
- **Fuente de datos:** Prefijo de `CRNCONOBJ.CCOCODIGO` (`FA`, `TA`, `SO`, `AU`, `CO`, `CL`, `DE`) y función `classify_categoria_causal`.
- **Qué muestra:**
  - Código y nombre del motivo general (`FACTURACIÓN`, `TARIFAS`, `SOPORTES`, `AUTORIZACIONES`, `COBERTURA`, `PERTINENCIA / CALIDAD CLÍNICA`, `DEVOLUCIONES`).
  - Columna **Categoría Causal:** `Administrativa` (`FA`, `SO`, `AU`, `DE`), `Contractual` (`TA`, `CO`) o `Asistencial` (`CL`).
  - Cantidad de glosas, facturas afectadas, valor total glosado y porcentaje de concentración.

---

### 6. Top Conceptos (`Alt+6`)
**Propósito:** Bajar del motivo general al **concepto específico exacto** (ej. `FA0602`, `SO2103`, `CL5801`) que más dinero cuesta a la clínica.
- **Fuente de datos:** `CRNCONOBJ` (`CCOCODIGO`, `CCONOMBRE`) + `CRNRECOBJD`.
- **Qué muestra:**
  - Código específico del concepto, descripción oficial del concepto de objeción, clase de objeción, cantidad de ítems glosados, facturas afectadas y valor total glosado.

---

### 7. Por Facturador (`Alt+7`)
**Propósito:** Medir qué usuario facturador o área de facturación concentra mayor número de ítems y valor glosado, para focalizar capacitación y controles previos a la radicación.
- **Fuente de datos:** Relación de la factura/usuario facturador en DGH contra las objeciones recibidas en `CRNRECOBJD`.
- **Qué muestra:**
  - Usuario y nombre del facturador, cantidad de ítems glosados, facturas glosadas y total valor glosado.

---

## Grupo 2: ANALÍTICA MERCURIO, GESTIÓN Y CONTROL FINANCIERO

---

### 8. Inventario y Gestión (`?tab=inventario`)
**Propósito:** Responder tres preguntas críticas de gestión: **¿qué sigue pendiente sin responder?**, **¿cuánto se aceptó como pérdida?** y **¿cuánto se logró levantar o conciliar?** (Puntos 2, 7 y 8 de la matriz de control).
- **Fuente de datos:** Endpoint `GET /api/v1/glosas/inventario-gestion` consultando `CRNRECOBJC`, `CRNTRAOBJC` (`CDTIPDOC = 2`), `CRNTRAOBJD`, `CRNRECOBJD.CROVALLEV`, `CRNCONCILC` (`CDTIPDOC = 6`) y `CRNCXC`.
- **Qué muestra:**
  - **KPIs:** Valor de Inventario Pendiente (recepciones `CROESTADO = 1` sin trámite `CROESTADO IN (1, 3)`), Vencidas/Por vencer a 15 días sin trámite, Glosas Aceptadas (`CTDVALOBJ` + Nota Crédito `CTDVALAFENOT`) y Levantadas + Conciliadas.
  - **Cartera CXC en Riesgo:** Desglose acumulado de `CRNCXC.CXCESTCAR` por estado: `3=Objetada`, `10=Factura Devuelta`, `11=Glosa Ratificada`, `13=Devolución`.
  - **3 Sub-pestañas operativas:**
    1. *Inventario Pendiente:* Listado priorizado de lo más antiguo a lo más reciente, con buscador por factura/EPS y filtro por semáforo de 15 días hábiles.
    2. *Aceptadas y Levantadas:* Comparativo por Centro de Costo (objetado, aceptado/pérdida, nota crédito, levantado y `%` de aceptación).
    3. *Conciliaciones:* Actas registradas en `CRNCONCILC` (`CCOVALSOP`, `CCOVALACE`, `CCOVALCON`, `CCOVALPEN`).

---

### 9. Recaudo y Reincidencia (`?tab=recaudo`)
**Propósito:** Medir el **impacto real en flujo de caja** de las facturas que tuvieron glosas y gestionar **planes de acción preventivos** sobre causales reincidentes (Puntos 9 y 10 de la matriz de control).
- **Fuente de datos:** Endpoint `GET /api/v1/glosas/recaudo-reincidencia` (DGH: `CRNCXC`, `CRNCXCC`, `CRNCXCCA`, `CRNMTRASL`, `CRNRECOBJC`/`CRNRECOBJD`) + repositorio SQLite local (`app/service/compromisos_store.py`) con endpoints CRUD `/api/v1/glosas/compromisos`.
- **Qué muestra:**
  - **KPIs:** Recaudo Efectivo (`Abonos + Traslados` y tasa de recaudo `%`), Recaudo en Caja del Periodo (`CRNCXCCA.CCAVALOR` por `CCAFECHA`), Saldo Actual de Cartera Objetada (`CRNSALDO` y Notas Crédito), y Causales Reincidentes + Compromisos activos.
  - **3 Sub-pestañas operativas:**
    1. *Recaudo Efectivo:* Tabla por Entidad EPS (`valor_facturado`, `valor_glosado`, `recaudo_caja_periodo`, `recaudo_efectivo`, `saldo_actual`, `% recaudo`) y tabla de Top Facturas con recaudo reciente.
    2. *Reincidencia DGH:* Causales repetidas por Centro de Costo (`ocurrencias`, `facturas_afectadas`, `meses_con_incidencia`, `valor_glosado`), con botón **"Crear Compromiso"** que prellena automáticamente el plan de acción.
    3. *Planes de Acción y Compromisos:* Formulario para registrar compromisos (`causal`, `centro_costo`, `responsable`, `fecha_limite`, `observación`) y tabla interactiva para cambiar estado (`PENDIENTE`, `EN_PROGRESO`, `CUMPLIDO`, `VENCIDO`) o eliminar.

---

### 10. Trazabilidad (`?tab=trazabilidad`)
**Propósito:** Monitorear los lotes automáticos de glosas descargados, homologados y procesados por el robot/escritorio de Glosaap y reportados a **Mercurio**.
- **Fuente de datos:** Endpoint `GET /api/v1/analytics/overview` conectado a `GlosappApiClient` (API REST Mercurio).
- **Qué muestra:**
  - Selector de ventana temporal (`7`, `15`, `30`, `90` días o histórico completo).
  - KPIs globales de automatización: *Lotes Procesados*, *Facturas en Lotes*, *Valor Objetado* y *Tasa de Homologación promedio*.
  - Historial de lotes por EPS (`id_lote`, fecha de ingesta, origen `CORREO`/web, archivo de objeciones generado y tasa de homologación).

---

### 11. Telemetría (`?tab=telemetria`)
**Propósito:** Supervisar la salud técnica, tiempos de ejecución y tasa de éxito operativa de cada módulo y fase del pipeline de Glosaap.
- **Fuente de datos:** Endpoint `GET /api/v1/analytics/overview` (métricas de rendimiento de Mercurio).
- **Qué muestra:**
  - Resumen de ejecuciones por **módulo** y **fase operativa** (ej. descarga, homologación, exportación), total de ejecuciones, duración promedio en segundos, ítems procesados y tasa de éxito (`%`).

---

## Controles Transversales de la Barra Lateral y Cabecera
- **Entidades (NIT):** Lista las EPS con mayor volumen de glosas y una **barra proporcional** de participación; al hacer clic filtra todo el portal por esa EPS/NIT.
- **Tema Claro / Oscuro:** Botón en la barra lateral que alterna los design tokens manteniendo contraste AA.
- **Atajos de teclado (`?`):** `Ctrl+K` para búsqueda global, `Alt+1` a `Alt+7` para cambiar entre vistas principales y `Alt+R` para actualizar datos.
- **Estado de Conexión (`En línea` / `Previsualización`):** Indicador en la cabecera conectado a `/api/v1/health` que informa si SQL Server DGH y Mercurio están activos.
