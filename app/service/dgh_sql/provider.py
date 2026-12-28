"""
Proveedor de consulta de solo lectura contra SQL Server (Dinámica Gerencial - DGH)
para el módulo de Informe de Glosas.

Las credenciales se obtienen en orden de prioridad:
1. Parámetros explícitos de instancia/llamada.
2. Almacén seguro local (CredentialManager / Windows Keyring-DPAPI).
3. Variables de entorno (GLOSA_SQL_SERVER, GLOSA_SQL_DATABASE, GLOSA_SQL_USER, GLOSA_SQL_PASSWORD).
4. Valores no secretos por defecto en settings.py.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Any

from app.config.settings import (
    DEFAULT_DGH_SQL_DATABASE,
    DEFAULT_DGH_SQL_SERVER,
    DEFAULT_DGH_SQL_USER,
    logger,
)
from app.service.credential_manager import CredentialManager

from . import queries
from . import rows as mapping
from .expressions import DGH_GLOSAS_BASE_SQL, DGH_SQL_SERVICE_KEY, _clean_text, _parse_date_arg

try:
    import pyodbc
except ImportError:  # pragma: no cover
    pyodbc = None  # type: ignore[assignment]


class DghSqlGlosasProvider(queries._QueryBuilders):
    """Proveedor SQL Server de solo lectura para consultar glosas por rango de fechas."""

    supports_entity_grouping = True

    def __init__(
        self,
        credential_manager: CredentialManager | None = None,
        server: str | None = None,
        database: str | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: int = 12,
    ):
        self._cred_manager = credential_manager
        self._explicit_server = server
        self._explicit_database = database
        self._explicit_username = username
        self._explicit_password = password
        self.timeout = int(timeout)
        self.source_version = object()

    def _get_cred_manager(self) -> CredentialManager | None:
        """Obtiene el CredentialManager de forma perezosa (evita I/O al importar)."""
        if self._cred_manager is None:
            try:
                self._cred_manager = CredentialManager()
            except Exception as ex:
                logger.warning("No se pudo inicializar CredentialManager (%s)", type(ex).__name__)
                return None
        return self._cred_manager

    def get_config(self, include_password: bool = False) -> dict[str, Any]:
        """Retorna la configuración efectiva combinando parámetros, keyring y entorno."""
        stored: dict[str, Any] = {}
        cm = self._get_cred_manager()
        if cm is not None:
            try:
                stored = cm.load_credentials(DGH_SQL_SERVICE_KEY) or {}
            except Exception as ex:
                logger.warning("No se pudieron cargar credenciales SQL guardadas (%s)", type(ex).__name__)

        server = (
            self._explicit_server
            or stored.get("server")
            or os.environ.get("GLOSA_SQL_SERVER")
            or DEFAULT_DGH_SQL_SERVER
        )
        database = (
            self._explicit_database
            or stored.get("database")
            or os.environ.get("GLOSA_SQL_DATABASE")
            or DEFAULT_DGH_SQL_DATABASE
        )
        username = (
            self._explicit_username
            or stored.get("username")
            or os.environ.get("GLOSA_SQL_USER")
            or DEFAULT_DGH_SQL_USER
        )
        password = (
            self._explicit_password
            if self._explicit_password is not None
            else (stored.get("password") or os.environ.get("GLOSA_SQL_PASSWORD") or "")
        )

        cfg: dict[str, Any] = {
            "server": str(server or "").strip(),
            "database": str(database or "").strip(),
            "username": str(username or "").strip(),
            "has_password": bool(password),
        }
        if include_password:
            cfg["password"] = str(password)
        return cfg

    def save_config(self, server: str, database: str, username: str, password: str) -> bool:
        """Persiste credenciales en Windows Keyring/DPAPI y actualiza la configuración activa."""
        srv = str(server or "").strip() or DEFAULT_DGH_SQL_SERVER
        db = str(database or "").strip() or DEFAULT_DGH_SQL_DATABASE
        usr = str(username or "").strip() or DEFAULT_DGH_SQL_USER
        pwd = str(password or "")

        if not pwd:
            existing = self.get_config(include_password=True)
            pwd = str(existing.get("password") or "")
        if not pwd:
            raise ValueError("Debe ingresar la contraseña de SQL Server.")

        cm = self._get_cred_manager()
        if cm is None:
            return False

        ok = cm.save_credentials(
            DGH_SQL_SERVICE_KEY,
            usr,
            pwd,
            server=srv,
            database=db,
        )
        if ok:
            self._explicit_server = srv
            self._explicit_database = db
            self._explicit_username = usr
            self._explicit_password = pwd
            self.source_version = object()
        return ok

    @staticmethod
    def _pick_odbc_driver() -> str:
        """Selecciona el mejor driver ODBC de SQL Server disponible en el equipo."""
        if pyodbc is None:
            raise RuntimeError("El paquete pyodbc no esta instalado en este entorno.")
        installed = list(pyodbc.drivers())
        preferred = (
            "ODBC Driver 18 for SQL Server",
            "ODBC Driver 17 for SQL Server",
            "ODBC Driver 13 for SQL Server",
            "SQL Server",
        )
        for cand in preferred:
            if cand in installed:
                return cand
        for drv in installed:
            if "sql server" in drv.lower():
                return drv
        raise RuntimeError(
            "No se encontro un driver ODBC para SQL Server instalado en el equipo."
        )

    def build_connection_string(
        self,
        server: str | None = None,
        database: str | None = None,
        username: str | None = None,
        password: str | None = None,
    ) -> str:
        """Construye la cadena de conexión ODBC usando el driver disponible."""
        cfg = self.get_config(include_password=True)
        srv = (server or cfg["server"]).strip()
        db = (database or cfg["database"]).strip()
        usr = (username or cfg["username"]).strip()
        pwd = password if password not in (None, "") else str(cfg.get("password") or "")

        if not pwd:
            raise RuntimeError(
                "No hay contraseña configurada para SQL Server. Usa 'Configurar SQL' para guardarla."
            )

        driver = self._pick_odbc_driver()
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={srv};"
            f"DATABASE={db};"
            f"UID={usr};"
            f"PWD={pwd};"
        )
        if "17" in driver or "18" in driver:
            conn_str += "Encrypt=no;TrustServerCertificate=yes;"
        if any(ver in driver for ver in ("13", "17", "18")):
            conn_str += f"Connection Timeout={min(self.timeout, 10)};"
        return conn_str

    def test_connection(
        self,
        server: str | None = None,
        database: str | None = None,
        username: str | None = None,
        password: str | None = None,
    ) -> dict[str, Any]:
        """Verifica conectividad y fecha máxima registrada en CRNRECOBJC."""
        if pyodbc is None:
            return {
                "ok": False,
                "message": "pyodbc no esta disponible en este entorno.",
                "database": None,
                "latest_date": None,
            }
        try:
            conn_str = self.build_connection_string(
                server=server,
                database=database,
                username=username,
                password=password,
            )
            conn = pyodbc.connect(conn_str, timeout=min(self.timeout, 10))
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT DB_NAME() AS db, MAX(CROFECOBJ) AS max_fecha "
                    "FROM CRNRECOBJC WITH (NOLOCK) WHERE CROESTADO = 1"
                )
                row = cur.fetchone()
                db_name = str(row[0]) if row and row[0] else None
                max_fecha = (
                    row[1].strftime("%Y-%m-%d")
                    if row and isinstance(row[1], (date, datetime))
                    else (str(row[1]) if row and row[1] else None)
                )
                msg = f"Conexion exitosa a {db_name or 'SQL Server'}"
                if max_fecha:
                    msg += f" (ultimo registro: {max_fecha})"
                return {
                    "ok": True,
                    "message": msg,
                    "database": db_name,
                    "latest_date": max_fecha,
                }
            finally:
                conn.close()
        except Exception as ex:
            logger.warning("Falló la prueba de conexión DGH (%s)", type(ex).__name__)
            return {
                "ok": False,
                "message": f"Error de conexion SQL: {ex}",
                "database": None,
                "latest_date": None,
            }

    @staticmethod
    def _resolve_date_params(fecha_desde: str, fecha_hasta: str) -> tuple[date, date, date]:
        """Convierte fechas de entrada en (desde, hasta_inclusivo, hasta_exclusivo)."""
        d_desde = _parse_date_arg(fecha_desde)
        d_hasta = _parse_date_arg(fecha_hasta)
        if d_hasta < d_desde:
            d_desde, d_hasta = d_hasta, d_desde
        return d_desde, d_hasta, d_hasta + timedelta(days=1)

    @staticmethod
    def _to_sql_timestamp(d: date) -> datetime:
        """Convierte date a datetime(00:00:00) compatible también con el driver ODBC legacy de Windows."""
        return datetime(d.year, d.month, d.day, 0, 0, 0)

    @staticmethod
    def _normalize_entidad_filter(entidad_filter: str | None) -> str:
        """Retorna el texto de filtro de entidad o cadena vacía si aplica a todas."""
        entidad_clean = str(entidad_filter or "").strip()
        if entidad_clean.upper() in ("", "TODAS", "TODOS", "ALL", "NONE"):
            return ""
        return entidad_clean

    def fetch_records(
        self,
        fecha_desde: str,
        fecha_hasta: str,
        entidad_filter: str | None = None,
        group_by_entity: str = "entidad",
    ) -> list[dict[str, Any]]:
        """Consulta las glosas en SQL Server filtrando por rango inclusivo de fechas."""
        if pyodbc is None:
            raise RuntimeError("El paquete pyodbc no esta instalado.")

        d_desde, d_hasta, hasta_excl = self._resolve_date_params(fecha_desde, fecha_hasta)

        sql = DGH_GLOSAS_BASE_SQL
        params: list[Any] = [self._to_sql_timestamp(d_desde), self._to_sql_timestamp(hasta_excl)]

        entidad_clean = self._normalize_entidad_filter(entidad_filter)
        ent_where, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        if ent_where:
            sql += ent_where
            params.extend(ent_params)

        sql += "ORDER BY rec.CROFECOBJ DESC"

        conn_str = self.build_connection_string()
        conn = pyodbc.connect(conn_str, timeout=min(self.timeout, 10))
        try:
            cur = conn.cursor()
            cur.execute(sql, params)
            cols = [desc[0] for desc in cur.description]
            col_idx = {name: i for i, name in enumerate(cols)}

            records = mapping.records(cur.fetchall(), col_idx)
            logger.info(
                "DGH SQL consulta %s..%s -> %s registros",
                d_desde.isoformat(),
                d_hasta.isoformat(),
                len(records),
            )
            return records
        finally:
            conn.close()

    def fetch_breakdowns(
        self,
        fecha_desde: str,
        fecha_hasta: str,
        entidad_filter: str | None = None,
        group_by_entity: str = "entidad",
    ) -> dict[str, list[dict[str, Any]]]:
        """Ejecuta las 5 consultas independientes (servicios, facturadores, conceptos, centros de costo y motivos)."""
        if pyodbc is None:
            raise RuntimeError("El paquete pyodbc no esta instalado.")

        d_desde, d_hasta, hasta_excl = self._resolve_date_params(fecha_desde, fecha_hasta)
        entidad_clean = self._normalize_entidad_filter(entidad_filter)
        _, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        params: list[Any] = [self._to_sql_timestamp(d_desde), self._to_sql_timestamp(hasta_excl), *ent_params]

        conn_str = self.build_connection_string()
        conn = pyodbc.connect(conn_str, timeout=min(self.timeout, 10))
        try:
            cur = conn.cursor()

            # 1. Glosas por servicio (con código, clasificación y CUM/IUM)
            cur.execute(self._build_servicios_sql(entidad_clean, group_by_entity), params)
            por_servicio = mapping.servicios(cur.fetchall())

            # 2. Glosas por facturador
            cur.execute(self._build_facturadores_sql(entidad_clean, group_by_entity), params)
            por_facturador = mapping.facturadores(cur.fetchall())

            # 3. Top conceptos de objeción
            cur.execute(self._build_conceptos_sql(entidad_clean, group_by_entity), params)
            top_conceptos = mapping.conceptos(cur.fetchall())

            # 4. Glosas por centro de costos
            cur.execute(self._build_centros_costo_sql(entidad_clean, group_by_entity), params)
            por_centro_costo = mapping.centros_costo(cur.fetchall())

            # 5. Top motivos generales
            cur.execute(self._build_top_motivos_sql(entidad_clean, group_by_entity), params)
            top_motivos = mapping.motivos(cur.fetchall())

            logger.info(
                "DGH SQL desgloses %s..%s -> servicios=%s facturadores=%s conceptos=%s cc=%s motivos=%s",
                d_desde.isoformat(),
                d_hasta.isoformat(),
                len(por_servicio),
                len(por_facturador),
                len(top_conceptos),
                len(por_centro_costo),
                len(top_motivos),
            )
            return {
                "por_servicio": por_servicio,
                "por_facturador": por_facturador,
                "top_conceptos": top_conceptos,
                "por_centro_costo": por_centro_costo,
                "top_motivos": top_motivos,
            }
        finally:
            conn.close()

    def fetch_factura_items(self, num_factura: str) -> list[dict[str, Any]]:
        """Trae todos los items facturados (servicios y medicamentos) de una factura DGH."""
        doc = _clean_text(num_factura).upper()
        if not doc:
            return []

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()
            cur.execute(queries._build_factura_items_sql("ser.SLNFACTUR2 = fac.OID"), (doc,))
            rows = cur.fetchall()
            if not rows:
                cur.execute(queries._build_factura_items_sql("ser.ADNINGRES1 = fac.ADNINGRESO"), (doc,))
                rows = cur.fetchall()

            return mapping.factura_items(rows)
        finally:
            conn.close()

    def fetch_estado_cartera(self, facturas: list[str]) -> dict[str, int]:
        """Codigo CXCESTCAR por factura (solo lectura, lotes de 500 parametros).

        Facturas que no estan en CRNCXC (tipo 1, confirmadas) no aparecen en el
        resultado. Si un documento tiene varias filas, gana la de OID mas alto.
        """
        docs = sorted({_clean_text(f).upper() for f in facturas if _clean_text(f)})
        if not docs:
            return {}
        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        estados: dict[str, int] = {}
        try:
            cur = conn.cursor()
            for i in range(0, len(docs), 500):
                lote = docs[i : i + 500]
                cur.execute(queries._build_estado_cartera_sql(len(lote)), lote)
                for doc, codigo in cur.fetchall():
                    clave = _clean_text(doc).upper()
                    if clave and clave not in estados and codigo is not None:
                        estados[clave] = int(codigo)
        finally:
            conn.close()
        return estados

    def fetch_inventario_y_gestion(
        self,
        fecha_desde: date | str,
        fecha_hasta: date | str,
        entidad_filter: str | None = None,
        group_by_entity: str = "entidad",
    ) -> dict[str, Any]:
        """Consulta Inventario Pendiente (Punto 2), Aceptadas (Punto 7) y Levantadas/Conciliadas (Punto 8)."""
        d_desde = _parse_date_arg(fecha_desde)
        d_hasta = _parse_date_arg(fecha_hasta)
        entidad_clean = self._normalize_entidad_filter(entidad_filter)

        ent_clause, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        range_params: list[Any] = [
            self._to_sql_timestamp(d_desde),
            self._to_sql_timestamp(d_hasta + timedelta(days=1)),
        ]

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()

            # 1. Pendientes: renglones de glosa del periodo sin ninguna respuesta confirmada
            sql_pend_tot = queries._build_pendientes_total_sql(ent_clause)
            cur.execute(sql_pend_tot, range_params + ent_params)
            row_tot = cur.fetchone() or (0, 0, 0, 0)

            sql_pend_list = queries._build_pendientes_sql(ent_clause)
            cur.execute(sql_pend_list, range_params + ent_params)
            pendientes = mapping.pendientes(cur.fetchall())

            # Cartera CXC en estado objetada/devuelta/ratificada (CXCESTCAR IN (3, 10, 11, 13))
            sql_cxc_est = queries._build_estado_cxc_sql(ent_clause)
            cur.execute(sql_cxc_est, ent_params)
            por_estado_cxc = mapping.estado_cxc(cur.fetchall())

            # 2. Respuestas: glosas del periodo con su última respuesta confirmada (aceptado acotado)
            sql_tra_cc = queries._build_tramites_centro_costo_sql(ent_clause)
            cur.execute(sql_tra_cc, range_params + ent_params)
            por_centro_costo = mapping.tramites_centro_costo(cur.fetchall())

            sql_tra_ent = queries._build_tramites_entidad_sql(ent_clause)
            cur.execute(sql_tra_ent, range_params + ent_params)
            por_entidad = mapping.tramites_entidad(cur.fetchall())

            tot_tramites = sum(x["tramites"] for x in por_entidad)
            tot_obj = sum(x["valor_objetado"] for x in por_entidad)
            tot_acep = sum(x["valor_aceptado"] for x in por_entidad)
            tot_nc = sum(x["valor_nota_credito"] for x in por_entidad)
            tot_lev = sum(x["valor_levantado"] for x in por_entidad)

            # 3. Conciliaciones (CRNCONCILC CDTIPDOC = 6)
            sql_conc_tot, sql_conc = queries._build_conciliaciones_sql(ent_clause)
            cur.execute(sql_conc_tot, range_params + ent_params)
            conc_tot = cur.fetchone()
            c_sop, c_ace, c_con, c_pen = (float(conc_tot[i] or 0) for i in range(1, 5))

            cur.execute(sql_conc, range_params + ent_params)
            conc_rows = mapping.conciliaciones(cur.fetchall())
            return {
                "fecha_desde": d_desde.isoformat(),
                "fecha_hasta": d_hasta.isoformat(),
                "inventario_pendiente": {
                    "resumen": {
                        "total_recepciones_pendientes": int(row_tot[0] or 0),
                        "total_facturas_pendientes": int(row_tot[1] or 0),
                        "total_items_pendientes": int(row_tot[2] or 0),
                        "valor_total_pendiente": float(row_tot[3] or 0),
                        "por_estado_cxc": por_estado_cxc,
                    },
                    "pendientes": pendientes,
                },
                "aceptacion_y_tramite": {
                    "resumen": {
                        "total_tramites": tot_tramites,
                        "valor_objetado_tramitado": tot_obj,
                        "valor_aceptado": tot_acep,
                        "valor_nota_credito": tot_nc,
                        "valor_levantado": tot_lev,
                        "tasa_aceptacion_pct": round((tot_acep / tot_obj) * 100.0, 2) if tot_obj > 0 else 0.0,
                        "tasa_levantamiento_pct": round((tot_lev / tot_obj) * 100.0, 2) if tot_obj > 0 else 0.0,
                    },
                    "por_centro_costo": por_centro_costo,
                    "por_entidad": por_entidad,
                },
                "conciliaciones": {
                    "resumen": {
                        "total_conciliaciones": int(conc_tot[0]),
                        "valor_soportado": c_sop,
                        "valor_aceptado": c_ace,
                        "valor_conciliado": c_con,
                        "valor_pendiente": c_pen,
                        "efectividad_conciliacion_pct": round((c_con / c_sop) * 100.0, 2) if c_sop > 0 else 0.0,
                    },
                    "detalle": conc_rows,
                },
            }
        finally:
            conn.close()

    def fetch_recaudo_y_reincidencia(
        self,
        fecha_desde: date | str,
        fecha_hasta: date | str,
        entidad_filter: str | None = None,
        group_by_entity: str = "entidad",
    ) -> dict[str, Any]:
        """Consulta Recaudo Efectivo (Punto 9) y Reincidencia por Causal/CC (Punto 10)."""
        d_desde = _parse_date_arg(fecha_desde)
        d_hasta = _parse_date_arg(fecha_hasta)
        entidad_clean = self._normalize_entidad_filter(entidad_filter)

        ent_clause, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        t_start = self._to_sql_timestamp(d_desde)
        t_end = self._to_sql_timestamp(d_hasta + timedelta(days=1))

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()

            # 1. Recaudo efectivo sobre facturas con glosas/devoluciones del periodo
            sql_rec_ent = queries._build_recaudo_entidad_sql(ent_clause)
            cur.execute(sql_rec_ent, [t_start, t_end, t_start, t_end] + ent_params)
            por_entidad = mapping.recaudo_entidad(cur.fetchall())

            # Top facturas con mayor recaudo en caja del periodo
            sql_rec_fac = queries._build_recaudo_facturas_sql(ent_clause)
            cur.execute(sql_rec_fac, [t_start, t_end, t_start, t_end] + ent_params)
            facturas_recaudo = mapping.recaudo_facturas(cur.fetchall())

            tot_fac = sum(x["valor_facturado"] for x in por_entidad)
            tot_glos = sum(x["valor_glosado"] for x in por_entidad)
            tot_dev = sum(x["valor_devuelto"] for x in por_entidad)
            tot_saldo = sum(x["saldo_actual"] for x in por_entidad)
            tot_abono = sum(x["abonos_totales"] for x in por_entidad)
            tot_caja = sum(x["recaudo_caja_periodo"] for x in por_entidad)
            tot_tras = sum(x["traslados_pagos"] for x in por_entidad)
            tot_nc = sum(x["notas_credito"] for x in por_entidad)
            tot_rec_eff = tot_abono + tot_tras

            # 2. Reincidencia por Centro de Costo + Causal (Punto 10)
            sql_reinc = queries._build_reincidencia_sql(ent_clause)
            cur.execute(sql_reinc, [t_start, t_end] + ent_params)
            reincidencia = mapping.reincidencias(cur.fetchall())

            return {
                "fecha_desde": d_desde.isoformat(),
                "fecha_hasta": d_hasta.isoformat(),
                "recaudo": {
                    "resumen": {
                        "total_facturas": sum(x["facturas"] for x in por_entidad),
                        "valor_facturado": tot_fac,
                        "valor_glosado": tot_glos,
                        "valor_devuelto": tot_dev,
                        "saldo_actual": tot_saldo,
                        "abonos_totales": tot_abono,
                        "recaudo_caja_periodo": tot_caja,
                        "traslados_pagos": tot_tras,
                        "notas_credito": tot_nc,
                        "recaudo_efectivo": tot_rec_eff,
                        "tasa_recaudo_pct": round((tot_rec_eff / tot_fac) * 100.0, 2) if tot_fac > 0 else 0.0,
                    },
                    "por_entidad": por_entidad,
                    "facturas": facturas_recaudo,
                },
                "reincidencia": reincidencia,
            }
        finally:
            conn.close()

    def fetch_devoluciones(
        self,
        fecha_desde: date | str,
        fecha_hasta: date | str,
        entidad_filter: str | None = None,
        group_by_entity: str = "entidad",
    ) -> dict[str, Any]:
        """Consulta exclusiva de Devoluciones (CCOTIPCON = 1 o CROESTCXC = 0)."""
        d_desde = _parse_date_arg(fecha_desde)
        d_hasta = _parse_date_arg(fecha_hasta)
        entidad_clean = self._normalize_entidad_filter(entidad_filter)

        ent_clause, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        t_start = self._to_sql_timestamp(d_desde)
        t_end = self._to_sql_timestamp(d_hasta + timedelta(days=1))

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()

            sql_det = queries._build_devoluciones_sql(ent_clause)
            cur.execute(sql_det, [t_start, t_end] + ent_params)
            return mapping.devoluciones(cur.fetchall(), d_desde, d_hasta)
        finally:
            conn.close()

    def __call__(
        self,
        fecha_desde: str,
        fecha_hasta: str,
        entidad_filter: str | None = None,
        group_by_entity: str = "entidad",
    ) -> list[dict[str, Any]]:
        """Permite registrar la instancia directamente en ExternalGlosasReportService."""
        return self.fetch_records(
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            entidad_filter=entidad_filter,
            group_by_entity=group_by_entity,
        )
