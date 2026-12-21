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

try:
    import pyodbc
except ImportError:  # pragma: no cover
    pyodbc = None  # type: ignore[assignment]


DGH_SQL_SERVICE_KEY = "dgh_sql"

MOTIVO_GENERAL_LABELS: dict[str, str] = {
    "AU": "AUTORIZACIONES",
    "TA": "TARIFAS",
    "SO": "SOPORTES",
    "CO": "COBERTURA",
    "CL": "CALIDAD",
    "FA": "FACTURACIÓN",
    "DE": "DEVOLUCIONES",
}

DGH_GLOSAS_COLUMN_MAPPING: dict[str, str] = {
    "id_glosa": "NumeroGlosaInterno",
    "referencia_glosa_eps": "ReferenciaGlosaEPS",
    "fecha_glosa": "FechaGlosa",
    "fecha_factura": "FechaFactura",
    "fecha_servicio": "FechaServicio",
    "fecha_registro_glosa": "FechaRegistroGlosa",
    "dias_factura_glosa": "DiasEntreFacturaYGlosa",
    "numero_factura": "NumeroFactura",
    "nit_entidad": "NitEntidad",
    "entidad_eps": "Entidad",
    "plan_beneficios": "PlanBeneficios",
    "codigo_glosa": "CodigoMotivoGlosa",
    "concepto_glosa": "ConceptoGlosa",
    "valor_facturado": "ValorFacturado",
    "valor_glosado": "ValorGlosado",
    "estado_glosa": "EstadoGlosa",
    "codigo_servicio": "CodigoServicio",
    "tipo_servicio": "TipoServicio",
    "servicio_glosado": "ServicioGlosado",
    "codigo_cum": "CodigoCUM",
    "codigo_ium": "CodigoIUM",
    "codigo_centro_costo": "CodigoCentroCosto",
    "centro_costo": "NombreCentroCosto",
    "observacion_general": "ObservacionGeneral",
}

_SQL_ENTIDAD_TRAIL_JOINS = (
    "LEFT JOIN  GENDETCON gde WITH (NOLOCK)   ON gde.OID = cxc.GENDETCON\n"
    "LEFT JOIN  GENCONTRA gco WITH (NOLOCK)   ON gco.OID = gde.GENCONTRA1\n"
    "LEFT JOIN  GENTERCER ter WITH (NOLOCK)   ON ter.OID = COALESCE(cxc.GENTERCER, gco.GENTERCER1)\n"
)

_SQL_ENTIDAD_FULL_JOINS = (
    "INNER JOIN CRNCXC cxc WITH (NOLOCK)      ON cxc.OID = rec.CRNCXC\n"
    + _SQL_ENTIDAD_TRAIL_JOINS
)

_SQL_NIT_EXPR = "LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, '')))"

_SQL_ENTIDAD_NOMBRE_EXPR = (
    "LTRIM(RTRIM(COALESCE("
    "NULLIF(LTRIM(RTRIM(ter.TERNOMCOM)), ''), "
    "NULLIF(LTRIM(RTRIM(ter.TERPRINOM)), ''), "
    "gco.GECNOMENT, gde.GDENOMBRE, 'SIN ENTIDAD')))"
)

_SQL_PLAN_EXPR = (
    "LTRIM(RTRIM(COALESCE("
    "NULLIF(LTRIM(RTRIM(gde.GDENOMBRE)), ''), "
    "NULLIF(LTRIM(RTRIM(gco.GECNOMENT)), ''), 'SIN PLAN')))"
)

_SQL_SERVICIO_JOINS = (
    "LEFT JOIN  SLNSERPRO ser WITH (NOLOCK)   ON ser.OID = det.SLNSERPRO\n"
    "LEFT JOIN  SLNPROHOJ ph WITH (NOLOCK)    ON ph.OID = ser.OID\n"
    "LEFT JOIN  INNPRODUC pr WITH (NOLOCK)    ON pr.OID = ph.INNPRODUC1\n"
    "LEFT JOIN  INNCUMRDA cum WITH (NOLOCK)   ON cum.OID = pr.INPCUMRDA\n"
    "LEFT JOIN  INNIUMRDA ium WITH (NOLOCK)   ON ium.OID = pr.INPIUMRDA\n"
    "LEFT JOIN  SLNSERHOJ sh WITH (NOLOCK)    ON sh.OID = ser.OID\n"
    "LEFT JOIN  GENSERIPS g WITH (NOLOCK)     ON g.OID = COALESCE(sh.GENSERIPS1, ser.GENSERIPS2)\n"
    "LEFT JOIN  GENCONFAC cf WITH (NOLOCK)    ON cf.OID = COALESCE(ph.GENCONFAC, pr.GENCONFAC, g.GENCONFAC1)\n"
)

_SQL_IS_MEDICAMENTO_COND = (
    "(pr.OID IS NOT NULL AND ("
    "pr.IPRTIPPRO = 2 "
    "OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%MEDICAMENTO%' "
    "OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%OXIGENO%' "
    "OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%NUTRICION%'))"
)

_SQL_TIPO_SERVICIO_EXPR = (
    "CASE\n"
    f"        WHEN {_SQL_IS_MEDICAMENTO_COND} THEN 'Medicamento'\n"
    "        WHEN pr.OID IS NOT NULL\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%INSUMO%'\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%MATERIAL%'\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%PROTESIS%'\n"
    "          OR g.SIPCLASER = 6 THEN 'Insumo'\n"
    "        WHEN sh.HPNESTANC1 IS NOT NULL\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%ESTANCIA%' THEN 'Estancia'\n"
    "        WHEN UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%CONSULTA%'\n"
    "          OR ser.SERTIPRIP = 1 THEN 'Consulta'\n"
    "        WHEN UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%PROCEDIMIENTO%'\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%LABORATORIO%'\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%IMAGENOLOG%'\n"
    "          OR UPPER(ISNULL(cf.GCFNOMBRE, '')) LIKE '%CX NO INCLUIDA%'\n"
    "          OR g.SIPTIPSER IN (2, 3)\n"
    "          OR ser.SERTIPRIP = 2 THEN 'Procedimiento'\n"
    "        ELSE 'Servicio'\n"
    "    END"
)

_SQL_CODIGO_SERVICIO_EXPR = (
    "COALESCE("
    "NULLIF(LTRIM(RTRIM(g.SIPCODCUP)), ''), "
    "NULLIF(LTRIM(RTRIM(g.SIPCODIGO)), ''), "
    "NULLIF(LTRIM(RTRIM(pr.IPRCODIGO)), ''), "
    "NULLIF(LTRIM(RTRIM(pr.IPRCODALT)), ''), '')"
)

_SQL_CUM_EXPR = (
    f"CASE WHEN {_SQL_IS_MEDICAMENTO_COND} "
    "THEN COALESCE(NULLIF(LTRIM(RTRIM(cum.IRPCODIGO)), ''), NULLIF(LTRIM(RTRIM(pr.IPRCUM)), ''), '') "
    "ELSE '' END"
)

_SQL_IUM_EXPR = (
    f"CASE WHEN {_SQL_IS_MEDICAMENTO_COND} THEN COALESCE("
    "NULLIF(LTRIM(RTRIM(ium.IRPCODIGO)), ''), "
    "CASE WHEN NULLIF(LTRIM(RTRIM(ISNULL(pr.IPRIUMPRNIV, ''))), '') IS NOT NULL "
    "AND LTRIM(RTRIM(ISNULL(pr.IPRIUMPRNIV, ''))) <> '0' "
    "THEN LTRIM(RTRIM(pr.IPRIUMPRNIV)) + LTRIM(RTRIM(ISNULL(pr.IPRIUMSGNIV, ''))) "
    "+ LTRIM(RTRIM(ISNULL(pr.IPRIUMTRNIV, ''))) ELSE '' END) "
    "ELSE '' END"
)

_SQL_MOTIVO_CODE_EXPR = (
    "CASE\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'DE%' "
    "OR con.CCOTIPCON = 1 THEN 'DE'\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'AU%' "
    "OR LTRIM(RTRIM(ISNULL(con.CCOCODIGO, ''))) LIKE '4%' THEN 'AU'\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'TA%' "
    "OR LTRIM(RTRIM(ISNULL(con.CCOCODIGO, ''))) LIKE '2%' THEN 'TA'\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'SO%' "
    "OR LTRIM(RTRIM(ISNULL(con.CCOCODIGO, ''))) LIKE '3%' THEN 'SO'\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'CO%' "
    "OR LTRIM(RTRIM(ISNULL(con.CCOCODIGO, ''))) LIKE '5%' THEN 'CO'\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'CL%' "
    "OR LTRIM(RTRIM(ISNULL(con.CCOCODIGO, ''))) LIKE '6%' THEN 'CL'\n"
    "        WHEN UPPER(LTRIM(RTRIM(ISNULL(con.CCOCODIGO, '')))) LIKE 'FA%' "
    "OR LTRIM(RTRIM(ISNULL(con.CCOCODIGO, ''))) LIKE '1%' THEN 'FA'\n"
    "        ELSE 'OT'\n"
    "    END"
)

DGH_GLOSAS_BASE_SQL = f"""
SELECT
    doc.CDCONSEC            AS NumeroGlosaInterno,
    rec.CROREFERE           AS ReferenciaGlosaEPS,
    cxc.CXCDOCUME           AS NumeroFactura,
    cxc.CXCDOCFECHA         AS FechaFactura,
    ser.SERFECSER           AS FechaServicio,
    rec.CROFECOBJ           AS FechaGlosa,
    doc.CDFECCRE            AS FechaRegistroGlosa,
    DATEDIFF(DAY, cxc.CXCDOCFECHA, rec.CROFECOBJ) AS DiasEntreFacturaYGlosa,
    {_SQL_NIT_EXPR}         AS NitEntidad,
    {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
    {_SQL_PLAN_EXPR}        AS PlanBeneficios,
    con.CCOCODIGO           AS CodigoMotivoGlosa,
    con.CCONOMBRE           AS MotivoGlosa,
    det.CRDOBSERV           AS ObservacionDetalle,
    rec.CROOBSERV           AS ObservacionGeneral,
    cxc.CRNVALOR            AS ValorFacturado,
    det.CROVALOBJ           AS ValorGlosado,
    {_SQL_CODIGO_SERVICIO_EXPR} AS CodigoServicio,
    {_SQL_TIPO_SERVICIO_EXPR}   AS TipoServicio,
    ser.SERDESSER           AS ServicioGlosado,
    {_SQL_CUM_EXPR}         AS CodigoCUM,
    {_SQL_IUM_EXPR}         AS CodigoIUM,
    cc.CCCODIGO             AS CodigoCentroCosto,
    cc.CCNOMBRE             AS NombreCentroCosto,
    'CONFIRMADA'            AS EstadoGlosa,
    CASE WHEN con.CCOTIPCON = 1 OR rec.CROESTCXC = 0 THEN 'Devolucion' ELSE 'Glosa' END AS TipoObjecion,
    CASE rec.CROESTCXC
        WHEN 0 THEN 'Factura Devuelta'
        WHEN 1 THEN 'Glosa Inicial'
        WHEN 2 THEN 'Glosa Ratificada'
        ELSE 'Otro'
    END AS EstadoObjecionCXC
FROM CRNRECOBJC rec WITH (NOLOCK)
INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID
INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID
INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ
{_SQL_ENTIDAD_FULL_JOINS}{_SQL_SERVICIO_JOINS}LEFT JOIN  CTNCENCOS cc WITH (NOLOCK)    ON cc.OID = COALESCE(det.CTNCENCOS, ser.CTCENCOS1)
WHERE doc.CDTIPDOC = 1
  AND rec.CROESTADO = 1
  AND con.CCOTIPCON = 0
  AND rec.CROFECOBJ >= ?
  AND rec.CROFECOBJ < ?
"""


def _parse_date_arg(value: Any) -> date:
    """Convierte fecha string o date/datetime a datetime.date para evitar error 242 de DATEFORMAT."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    txt = str(value or "").strip()
    if txt:
        try:
            return date.fromisoformat(txt[:10])
        except ValueError:
            pass
        for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(txt[:10], fmt).date()
            except ValueError:
                continue
        from app.core.date_utils import parse_email_date

        parsed = parse_email_date(txt)
        if parsed is not None:
            return parsed.date()
    raise ValueError(f"Fecha invalida para consulta SQL: {value!r}")


def _clean_text(value: Any) -> str:
    """Normaliza espacios y saltos de línea en campos descriptivos SQL."""
    if value is None:
        return ""
    return " ".join(str(value).replace("\r", " ").replace("\n", " ").split())


def _clean_med_code(value: Any) -> str:
    """Limpia códigos CUM/IUM y descarta marcadores vacíos o de relleno ('0', '1', 'N/A')."""
    txt = _clean_text(value)
    if txt.upper() in ("", "0", "00", "000", "1", "N/A", "NA", "NINGUNO"):
        return ""
    return txt


class DghSqlGlosasProvider:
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

    def _get_cred_manager(self) -> CredentialManager | None:
        """Obtiene el CredentialManager de forma perezosa (evita I/O al importar)."""
        if self._cred_manager is None:
            try:
                self._cred_manager = CredentialManager()
            except Exception as ex:
                logger.debug("No se pudo inicializar CredentialManager: %s", ex)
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
                logger.debug("No se pudieron cargar credenciales SQL guardadas: %s", ex)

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
        if entidad_clean.upper() in ("", "TODAS", "ALL", "NONE"):
            return ""
        return entidad_clean

    @staticmethod
    def _build_entity_filter_sql(
        entidad_clean: str,
        group_by_entity: str = "entidad",
    ) -> tuple[str, list[Any]]:
        """Construye cláusula WHERE y parámetros para filtrar por NIT/Entidad o Plan de Beneficios."""
        if not entidad_clean:
            return "", []
        if entidad_clean.upper().startswith("NIT:"):
            nit_val = entidad_clean[4:].strip()
            return f"  AND {_SQL_NIT_EXPR} = ?\n", [nit_val]
        mode = "plan" if str(group_by_entity or "").strip().lower() == "plan" else "entidad"
        if mode == "plan":
            return f"  AND {_SQL_PLAN_EXPR} LIKE ?\n", [f"%{entidad_clean}%"]
        like_val = f"%{entidad_clean}%"
        return (
            f"  AND ({_SQL_NIT_EXPR} LIKE ? OR {_SQL_ENTIDAD_NOMBRE_EXPR} LIKE ? OR {_SQL_PLAN_EXPR} LIKE ?)\n",
            [like_val, like_val, like_val],
        )

    @classmethod
    def _build_servicios_sql(
        cls,
        entidad_clean: str = "",
        group_by_entity: str = "entidad",
    ) -> str:
        """Construye la consulta SQL de glosas por servicio con código, categoría y CUM/IUM."""
        entidad_where, _ = cls._build_entity_filter_sql(entidad_clean, group_by_entity)
        entidad_join = _SQL_ENTIDAD_FULL_JOINS if entidad_clean else ""
        return (
            "SELECT\n"
            f"    {_SQL_CODIGO_SERVICIO_EXPR}                        AS CodigoServicio,\n"
            "    ISNULL(ser.SERDESSER, 'SIN SERVICIO ASOCIADO')     AS ServicioGlosado,\n"
            f"    {_SQL_TIPO_SERVICIO_EXPR}                          AS TipoServicio,\n"
            f"    {_SQL_CUM_EXPR}                                    AS CodigoCUM,\n"
            f"    {_SQL_IUM_EXPR}                                    AS CodigoIUM,\n"
            "    COUNT(det.OID)                                     AS CantidadGlosas,\n"
            "    COUNT(DISTINCT rec.CRNCXC)                         AS FacturasAfectadas,\n"
            "    SUM(det.CROVALOBJ)                                 AS TotalValorGlosado\n"
            "FROM CRNRECOBJC rec WITH (NOLOCK)\n"
            "INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID\n"
            "INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID\n"
            "INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ\n"
            f"{_SQL_SERVICIO_JOINS}"
            f"{entidad_join}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON = 0\n"
            "  AND rec.CROFECOBJ >= ?\n"
            "  AND rec.CROFECOBJ < ?\n"
            f"{entidad_where}"
            "GROUP BY\n"
            f"    {_SQL_CODIGO_SERVICIO_EXPR},\n"
            "    ISNULL(ser.SERDESSER, 'SIN SERVICIO ASOCIADO'),\n"
            f"    {_SQL_TIPO_SERVICIO_EXPR},\n"
            f"    {_SQL_CUM_EXPR},\n"
            f"    {_SQL_IUM_EXPR}\n"
            "ORDER BY TotalValorGlosado DESC"
        )

    @classmethod
    def _build_facturadores_sql(
        cls,
        entidad_clean: str = "",
        group_by_entity: str = "entidad",
    ) -> str:
        """Construye la consulta SQL de glosas agrupadas por usuario facturador (SLNFACTUR)."""
        entidad_where, _ = cls._build_entity_filter_sql(entidad_clean, group_by_entity)
        entidad_join = _SQL_ENTIDAD_TRAIL_JOINS if entidad_clean else ""
        return (
            "SELECT\n"
            "    ISNULL(usu.USUNOMBRE, 'SIN USUARIO') AS UsuarioFacturador,\n"
            "    ISNULL(usu.USUDESCRI, 'SIN NOMBRE')  AS NombreFacturador,\n"
            "    COUNT(det.OID)                       AS CantidadItemsGlosados,\n"
            "    COUNT(DISTINCT fac.OID)              AS FacturasGlosadas,\n"
            "    SUM(det.CROVALOBJ)                   AS TotalValorGlosado\n"
            "FROM CRNRECOBJC rec WITH (NOLOCK)\n"
            "INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID\n"
            "INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID\n"
            "INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ\n"
            "INNER JOIN CRNCXC cxc WITH (NOLOCK)      ON cxc.OID = rec.CRNCXC\n"
            "INNER JOIN SLNFACTUR fac WITH (NOLOCK)   ON fac.OID = cxc.SLNFACTUR\n"
            "LEFT JOIN  GENUSUARIO usu WITH (NOLOCK)  ON usu.OID = fac.GENUSUARIO1\n"
            f"{entidad_join}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON = 0\n"
            "  AND rec.CROFECOBJ >= ?\n"
            "  AND rec.CROFECOBJ < ?\n"
            f"{entidad_where}"
            "GROUP BY ISNULL(usu.USUNOMBRE, 'SIN USUARIO'), ISNULL(usu.USUDESCRI, 'SIN NOMBRE')\n"
            "ORDER BY TotalValorGlosado DESC"
        )

    @classmethod
    def _build_conceptos_sql(
        cls,
        entidad_clean: str = "",
        group_by_entity: str = "entidad",
    ) -> str:
        """Construye la consulta SQL de conceptos de objeción con clase (CRNCONOBJ)."""
        entidad_where, _ = cls._build_entity_filter_sql(entidad_clean, group_by_entity)
        entidad_join = _SQL_ENTIDAD_FULL_JOINS if entidad_clean else ""
        return (
            "SELECT\n"
            "    con.CCOCODIGO AS CodigoConcepto,\n"
            "    con.CCONOMBRE AS NombreConcepto,\n"
            "    CASE con.CCOCLACON\n"
            "        WHEN 1 THEN 'Administrativo'\n"
            "        WHEN 2 THEN 'Asistencial'\n"
            "        ELSE 'Ninguno'\n"
            "    END AS ClaseObjecion,\n"
            "    COUNT(det.OID)             AS CantidadGlosas,\n"
            "    COUNT(DISTINCT rec.CRNCXC) AS FacturasAfectadas,\n"
            "    SUM(det.CROVALOBJ)         AS TotalValorGlosado\n"
            "FROM CRNRECOBJC rec WITH (NOLOCK)\n"
            "INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID\n"
            "INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID\n"
            "INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ\n"
            f"{entidad_join}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON = 0\n"
            "  AND rec.CROFECOBJ >= ?\n"
            "  AND rec.CROFECOBJ < ?\n"
            f"{entidad_where}"
            "GROUP BY con.CCOCODIGO, con.CCONOMBRE, con.CCOCLACON\n"
            "ORDER BY TotalValorGlosado DESC"
        )

    @classmethod
    def _build_centros_costo_sql(
        cls,
        entidad_clean: str = "",
        group_by_entity: str = "entidad",
    ) -> str:
        """Construye la consulta SQL de glosas agrupadas por centro de costos (CTNCENCOS)."""
        entidad_where, _ = cls._build_entity_filter_sql(entidad_clean, group_by_entity)
        entidad_join = _SQL_ENTIDAD_FULL_JOINS if entidad_clean else ""
        return (
            "SELECT\n"
            "    ISNULL(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C')                AS CodigoCentroCosto,\n"
            "    ISNULL(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO') AS NombreCentroCosto,\n"
            "    COUNT(det.OID)                                                       AS CantidadGlosas,\n"
            "    COUNT(DISTINCT rec.CRNCXC)                                           AS FacturasAfectadas,\n"
            "    SUM(det.CROVALOBJ)                                                   AS TotalValorGlosado\n"
            "FROM CRNRECOBJC rec WITH (NOLOCK)\n"
            "INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID\n"
            "INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID\n"
            "INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ\n"
            "LEFT JOIN  SLNSERPRO ser WITH (NOLOCK)   ON ser.OID = det.SLNSERPRO\n"
            "LEFT JOIN  CTNCENCOS cc WITH (NOLOCK)    ON cc.OID = COALESCE(det.CTNCENCOS, ser.CTCENCOS1)\n"
            f"{entidad_join}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON = 0\n"
            "  AND rec.CROFECOBJ >= ?\n"
            "  AND rec.CROFECOBJ < ?\n"
            f"{entidad_where}"
            "GROUP BY\n"
            "    ISNULL(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C'),\n"
            "    ISNULL(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO')\n"
            "ORDER BY TotalValorGlosado DESC"
        )

    @classmethod
    def _build_top_motivos_sql(
        cls,
        entidad_clean: str = "",
        group_by_entity: str = "entidad",
    ) -> str:
        """Construye la consulta SQL de motivos generales (AU, TA, SO, CO, CL, FA)."""
        entidad_where, _ = cls._build_entity_filter_sql(entidad_clean, group_by_entity)
        entidad_join = _SQL_ENTIDAD_FULL_JOINS if entidad_clean else ""
        return (
            "SELECT\n"
            f"    {_SQL_MOTIVO_CODE_EXPR} AS CodigoMotivo,\n"
            "    COUNT(det.OID)          AS CantidadGlosas,\n"
            "    COUNT(DISTINCT rec.CRNCXC) AS FacturasAfectadas,\n"
            "    SUM(det.CROVALOBJ)      AS TotalValorGlosado\n"
            "FROM CRNRECOBJC rec WITH (NOLOCK)\n"
            "INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID\n"
            "INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID\n"
            "INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ\n"
            f"{entidad_join}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON = 0\n"
            "  AND rec.CROFECOBJ >= ?\n"
            "  AND rec.CROFECOBJ < ?\n"
            f"{entidad_where}"
            f"GROUP BY {_SQL_MOTIVO_CODE_EXPR}\n"
            "ORDER BY TotalValorGlosado DESC"
        )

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

            records: list[dict[str, Any]] = []
            for row in cur.fetchall():
                motivo = _clean_text(row[col_idx["MotivoGlosa"]])
                obs_det = _clean_text(row[col_idx["ObservacionDetalle"]])
                obs_gen = _clean_text(row[col_idx["ObservacionGeneral"]])
                if obs_det and motivo and obs_det.lower() != motivo.lower():
                    concepto = f"{motivo} - {obs_det}"
                else:
                    concepto = obs_det or motivo or obs_gen

                tipo_srv = _clean_text(row[col_idx["TipoServicio"]]) if "TipoServicio" in col_idx else "Servicio"
                cum_val = _clean_med_code(row[col_idx["CodigoCUM"]]) if "CodigoCUM" in col_idx else ""
                ium_val = _clean_med_code(row[col_idx["CodigoIUM"]]) if "CodigoIUM" in col_idx else ""
                if tipo_srv != "Medicamento":
                    cum_val = ""
                    ium_val = ""

                dias_val = row[col_idx["DiasEntreFacturaYGlosa"]] if "DiasEntreFacturaYGlosa" in col_idx else None
                records.append(
                    {
                        "NumeroGlosaInterno": row[col_idx["NumeroGlosaInterno"]],
                        "ReferenciaGlosaEPS": _clean_text(row[col_idx["ReferenciaGlosaEPS"]]) if "ReferenciaGlosaEPS" in col_idx else "",
                        "FechaFactura": row[col_idx["FechaFactura"]] if "FechaFactura" in col_idx else None,
                        "FechaServicio": row[col_idx["FechaServicio"]] if "FechaServicio" in col_idx else None,
                        "FechaGlosa": row[col_idx["FechaGlosa"]],
                        "FechaRegistroGlosa": row[col_idx["FechaRegistroGlosa"]] if "FechaRegistroGlosa" in col_idx else None,
                        "DiasEntreFacturaYGlosa": int(dias_val) if dias_val is not None else None,
                        "NumeroFactura": row[col_idx["NumeroFactura"]],
                        "NitEntidad": _clean_text(row[col_idx["NitEntidad"]]) if "NitEntidad" in col_idx else "",
                        "Entidad": _clean_text(row[col_idx["Entidad"]]) or "SIN ENTIDAD",
                        "PlanBeneficios": _clean_text(row[col_idx["PlanBeneficios"]]) if "PlanBeneficios" in col_idx else "",
                        "CodigoMotivoGlosa": _clean_text(row[col_idx["CodigoMotivoGlosa"]]),
                        "ConceptoGlosa": concepto,
                        "ObservacionGeneral": obs_gen,
                        "ValorFacturado": row[col_idx["ValorFacturado"]],
                        "ValorGlosado": row[col_idx["ValorGlosado"]],
                        "CodigoServicio": _clean_text(row[col_idx["CodigoServicio"]]) if "CodigoServicio" in col_idx else "",
                        "TipoServicio": tipo_srv or "Servicio",
                        "ServicioGlosado": _clean_text(row[col_idx["ServicioGlosado"]]),
                        "CodigoCUM": cum_val,
                        "CodigoIUM": ium_val,
                        "CodigoCentroCosto": _clean_text(row[col_idx["CodigoCentroCosto"]]) if "CodigoCentroCosto" in col_idx else "",
                        "NombreCentroCosto": _clean_text(row[col_idx["NombreCentroCosto"]]),
                        "EstadoGlosa": _clean_text(row[col_idx["EstadoGlosa"]]) or "CONFIRMADA",
                        "TipoObjecion": _clean_text(row[col_idx["TipoObjecion"]]) if "TipoObjecion" in col_idx else "Glosa",
                        "EstadoObjecionCXC": _clean_text(row[col_idx["EstadoObjecionCXC"]]) if "EstadoObjecionCXC" in col_idx else "Glosa Inicial",
                    }
                )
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
            por_servicio = []
            for r in cur.fetchall():
                tipo_srv = _clean_text(r[2]) or "Servicio"
                cum_val = _clean_med_code(r[3]) if tipo_srv == "Medicamento" else ""
                ium_val = _clean_med_code(r[4]) if tipo_srv == "Medicamento" else ""
                por_servicio.append(
                    {
                        "codigo_servicio": _clean_text(r[0]),
                        "servicio_glosado": _clean_text(r[1]) or "SIN SERVICIO ASOCIADO",
                        "tipo_servicio": tipo_srv,
                        "codigo_cum": cum_val,
                        "codigo_ium": ium_val,
                        "cantidad_glosas": int(r[5] or 0),
                        "facturas_afectadas": int(r[6] or 0),
                        "total_valor_glosado": r[7] or 0,
                    }
                )

            # 2. Glosas por facturador
            cur.execute(self._build_facturadores_sql(entidad_clean, group_by_entity), params)
            por_facturador = [
                {
                    "usuario_facturador": _clean_text(r[0]) or "SIN USUARIO",
                    "nombre_facturador": _clean_text(r[1]) or "SIN NOMBRE",
                    "cantidad_items_glosados": int(r[2] or 0),
                    "facturas_glosadas": int(r[3] or 0),
                    "total_valor_glosado": r[4] or 0,
                }
                for r in cur.fetchall()
            ]

            # 3. Top conceptos de objeción
            cur.execute(self._build_conceptos_sql(entidad_clean, group_by_entity), params)
            top_conceptos = []
            for r in cur.fetchall():
                cod_c = _clean_text(r[0])
                raw_clase = _clean_text(r[2])
                if not raw_clase or raw_clase.lower() == "ninguno":
                    pref = cod_c[:2].upper()
                    if pref == "CL":
                        raw_clase = "Asistencial"
                    elif pref in ("TA", "CO"):
                        raw_clase = "Contractual"
                    else:
                        raw_clase = "Administrativa"
                top_conceptos.append(
                    {
                        "codigo_concepto": cod_c,
                        "nombre_concepto": _clean_text(r[1]),
                        "clase_objecion": raw_clase,
                        "cantidad_glosas": int(r[3] or 0),
                        "facturas_afectadas": int(r[4] or 0),
                        "total_valor_glosado": r[5] or 0,
                    }
                )

            # 4. Glosas por centro de costos
            cur.execute(self._build_centros_costo_sql(entidad_clean, group_by_entity), params)
            por_centro_costo = [
                {
                    "codigo_centro_costo": _clean_text(r[0]) or "S/C",
                    "nombre_centro_costo": _clean_text(r[1]) or "SIN CENTRO DE COSTO",
                    "cantidad_glosas": int(r[2] or 0),
                    "facturas_afectadas": int(r[3] or 0),
                    "total_valor_glosado": r[4] or 0,
                }
                for r in cur.fetchall()
            ]

            # 5. Top motivos generales
            cur.execute(self._build_top_motivos_sql(entidad_clean, group_by_entity), params)
            top_motivos = []
            for r in cur.fetchall():
                cod_m = (_clean_text(r[0]) or "OT").upper()
                top_motivos.append(
                    {
                        "codigo_motivo": cod_m,
                        "motivo_general": MOTIVO_GENERAL_LABELS.get(cod_m, "OTROS"),
                        "cantidad_glosas": int(r[1] or 0),
                        "facturas_afectadas": int(r[2] or 0),
                        "total_valor_glosado": r[3] or 0,
                    }
                )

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

        def _build_sql(join_clause: str) -> str:
            return (
                "SELECT "
                "cxc.OID AS OidCXC, "
                "cxc.CXCDOCUME AS NumeroFactura, "
                "fac.ADNINGRESO AS OidIngreso, "
                "ser.OID AS OidSerPro, "
                "CASE WHEN ser.SERMEDICA = 1 THEN 'Medicamento/Insumo' ELSE 'Servicio' END AS TipoItem, "
                "COALESCE(ips.SIPCODIGO, pro.IPRCODIGO) AS CodigoIPS_Producto, "
                "ips.SIPCODCUP AS CodigoCUPS, "
                "ser.SERDESSER AS NombreServicioProducto, "
                "ser.SERCANTID AS Cantidad, "
                "ser.SERVALENT AS ValorUnitarioEntidad, "
                "ser.SERTOTENT AS ValorTotalEntidad, "
                "ser.SERVALPRO AS ValorServicio, "
                "cc.CCCODIGO AS CodigoCentroCosto, "
                "cc.CCNOMBRE AS NombreCentroCosto "
                "FROM CRNCXC cxc WITH (NOLOCK) "
                "INNER JOIN SLNFACTUR fac WITH (NOLOCK) ON fac.OID = cxc.SLNFACTUR "
                f"INNER JOIN SLNSERPRO ser WITH (NOLOCK) ON {join_clause} "
                "LEFT JOIN SLNSERHOJ sh WITH (NOLOCK) ON sh.OID = ser.OID "
                "LEFT JOIN GENSERIPS ips WITH (NOLOCK) ON ips.OID = sh.GENSERIPS1 "
                "LEFT JOIN SLNPROHOJ ph WITH (NOLOCK) ON ph.OID = ser.OID "
                "LEFT JOIN INNPRODUC pro WITH (NOLOCK) ON pro.OID = ph.INNPRODUC1 "
                "LEFT JOIN CTNCENCOS cc WITH (NOLOCK) ON cc.OID = ser.CTCENCOS1 "
                "WHERE cxc.CXCDOCUME = ? "
                "ORDER BY ser.SERMEDICA, ser.SERDESSER"
            )

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()
            cur.execute(_build_sql("ser.SLNFACTUR2 = fac.OID"), (doc,))
            rows = cur.fetchall()
            if not rows:
                cur.execute(_build_sql("ser.ADNINGRES1 = fac.ADNINGRESO"), (doc,))
                rows = cur.fetchall()

            items: list[dict[str, Any]] = []
            for r in rows:
                items.append(
                    {
                        "OidCXC": r[0],
                        "NumeroFactura": _clean_text(r[1]),
                        "OidIngreso": r[2],
                        "OidSerPro": r[3],
                        "TipoItem": _clean_text(r[4]),
                        "CodigoIPS_Producto": _clean_text(r[5]),
                        "CodigoCUPS": _clean_text(r[6]),
                        "NombreServicioProducto": _clean_text(r[7]),
                        "Cantidad": float(r[8] or 0),
                        "ValorUnitarioEntidad": float(r[9] or 0),
                        "ValorTotalEntidad": float(r[10] or 0),
                        "ValorServicio": float(r[11] or 0),
                        "CodigoCentroCosto": _clean_text(r[12]),
                        "NombreCentroCosto": _clean_text(r[13]),
                    }
                )
            return items
        finally:
            conn.close()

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
        entidad_clean = _clean_text(entidad_filter)
        if entidad_clean.upper() in ("", "TODAS", "TODOS", "ALL"):
            entidad_clean = ""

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

            # 1. Inventario acumulado pendiente (recepciones confirmadas sin tramite confirmado/radicado)
            sql_pend_tot = f"""
            SELECT
                COUNT(DISTINCT rec.OID)  AS TotalRecepciones,
                COUNT(DISTINCT cxc.CXCDOCUME) AS TotalFacturas,
                COUNT(*)                 AS TotalItems,
                SUM(ISNULL(det.CROVALOBJ, 0)) AS ValorPendiente
            FROM CRNRECOBJC rec WITH (NOLOCK)
            INNER JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID AND doc.CDTIPDOC = 1
            INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
            INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
            {_SQL_ENTIDAD_FULL_JOINS}
            WHERE rec.CROESTADO = 1
              AND NOT EXISTS (
                  SELECT 1 FROM CRNTRAOBJC tra WITH (NOLOCK)
                  WHERE tra.CRNRECOBJC = rec.OID AND tra.CROESTADO IN (1, 3)
              )
              {ent_clause}
            """
            cur.execute(sql_pend_tot, ent_params)
            row_tot = cur.fetchone() or (0, 0, 0, 0)

            sql_pend_list = f"""
            SELECT TOP 150
                doc.CDCONSEC             AS NumeroGlosaInterno,
                cxc.CXCDOCUME            AS NumeroFactura,
                rec.CROFECOBJ            AS FechaGlosa,
                {_SQL_NIT_EXPR}          AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
                CASE WHEN MAX(CASE WHEN con.CCOTIPCON = 1 OR rec.CROESTCXC = 0 THEN 1 ELSE 0 END) = 1
                     THEN 'Devolucion' ELSE 'Glosa' END AS TipoObjecion,
                CASE rec.CROESTCXC
                    WHEN 0 THEN 'Factura Devuelta'
                    WHEN 1 THEN 'Glosa Inicial'
                    WHEN 2 THEN 'Glosa Ratificada'
                    ELSE 'Otro'
                END AS EstadoObjecionCXC,
                COUNT(*)                 AS ItemsPendientes,
                SUM(ISNULL(det.CROVALOBJ, 0)) AS ValorPendiente
            FROM CRNRECOBJC rec WITH (NOLOCK)
            INNER JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID AND doc.CDTIPDOC = 1
            INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
            INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
            {_SQL_ENTIDAD_FULL_JOINS}
            WHERE rec.CROESTADO = 1
              AND NOT EXISTS (
                  SELECT 1 FROM CRNTRAOBJC tra WITH (NOLOCK)
                  WHERE tra.CRNRECOBJC = rec.OID AND tra.CROESTADO IN (1, 3)
              )
              {ent_clause}
            GROUP BY
                doc.CDCONSEC, cxc.CXCDOCUME, rec.CROFECOBJ,
                {_SQL_NIT_EXPR}, {_SQL_ENTIDAD_NOMBRE_EXPR}, rec.CROESTCXC
            ORDER BY rec.CROFECOBJ ASC, ValorPendiente DESC
            """
            cur.execute(sql_pend_list, ent_params)
            pendientes = [
                {
                    "id_glosa": _clean_text(r[0]),
                    "numero_factura": _clean_text(r[1]),
                    "fecha_glosa": r[2].date().isoformat() if isinstance(r[2], datetime) else (r[2].isoformat() if isinstance(r[2], date) else _clean_text(r[2])[:10]),
                    "nit_entidad": _clean_text(r[3]),
                    "entidad_eps": _clean_text(r[4]) or "SIN ENTIDAD",
                    "tipo_objecion": _clean_text(r[5]) or "Glosa",
                    "estado_cxc": _clean_text(r[6]) or "Otro",
                    "items_pendientes": int(r[7] or 0),
                    "valor_pendiente": float(r[8] or 0),
                }
                for r in cur.fetchall()
            ]

            # Cartera CXC en estado objetada/devuelta/ratificada (CXCESTCAR IN (3, 10, 11, 13))
            cxc_ent_clause = ""
            cxc_ent_params: list[Any] = []
            if entidad_clean:
                if entidad_clean.upper().startswith("NIT:"):
                    cxc_ent_clause = " AND LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, ''))) = ?"
                    cxc_ent_params = [entidad_clean[4:].strip()]
                else:
                    cxc_ent_clause = " AND UPPER(LTRIM(RTRIM(ISNULL(ter.TERNOMCOM, '')))) = UPPER(?)"
                    cxc_ent_params = [entidad_clean]

            sql_cxc_est = f"""
            SELECT
                cxc.CXCESTCAR,
                COUNT(DISTINCT cxc.OID) AS Facturas,
                SUM(ISNULL(cxc.CRNSALDO, 0)) AS SaldoPendiente
            FROM CRNCXC cxc WITH (NOLOCK)
            LEFT JOIN GENTERCER ter WITH (NOLOCK) ON ter.OID = cxc.GENTERCER
            WHERE cxc.CXCESTCAR IN (3, 10, 11, 13)
              {cxc_ent_clause}
            GROUP BY cxc.CXCESTCAR
            ORDER BY SaldoPendiente DESC
            """
            cur.execute(sql_cxc_est, cxc_ent_params)
            est_names = {
                3: "Objetada",
                10: "Factura Devuelta",
                11: "Glosa Ratificada",
                13: "Devolucion",
            }
            por_estado_cxc = [
                {
                    "estado_codigo": int(r[0] or 0),
                    "estado_nombre": est_names.get(int(r[0] or 0), f"Estado {r[0]}"),
                    "facturas": int(r[1] or 0),
                    "saldo_pendiente": float(r[2] or 0),
                }
                for r in cur.fetchall()
            ]

            # 2. Tramites / Aceptadas / Levantadas en el periodo (CRNTRAOBJC CDTIPDOC=2 + CRNTRAOBJD + CROVALLEV)
            sql_tra_cc = f"""
            SELECT
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C') AS CodigoCentroCosto,
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO') AS NombreCentroCosto,
                COUNT(DISTINCT tra.OID)  AS Tramites,
                COUNT(*)                 AS Items,
                SUM(ISNULL(det.CROVALOBJ, 0)) AS ValorObjetado,
                SUM(ISNULL(tdet.CTDVALOBJ, 0)) AS ValorAceptado,
                SUM(ISNULL(tdet.CTDVALAFENOT, 0)) AS ValorNotaCredito,
                SUM(ISNULL(det.CROVALLEV, 0)) AS ValorLevantado
            FROM CRNTRAOBJC tra WITH (NOLOCK)
            INNER JOIN CRNDOCUME tdoc WITH (NOLOCK) ON tdoc.OID = tra.OID AND tdoc.CDTIPDOC = 2
            INNER JOIN CRNTRAOBJD tdet WITH (NOLOCK) ON tdet.CRNTRAOBJC = tra.OID
            INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.OID = tdet.CRNRECOBJD
            INNER JOIN CRNRECOBJC rec WITH (NOLOCK) ON rec.OID = det.CRNRECOBJC
            INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
            {_SQL_ENTIDAD_FULL_JOINS}
            LEFT JOIN SLNSERPRO ser WITH (NOLOCK) ON ser.OID = det.SLNSERPRO
            LEFT JOIN CTNCENCOS cc WITH (NOLOCK) ON cc.OID = COALESCE(det.CTNCENCOS, ser.CTCENCOS1)
            WHERE tra.CROESTADO IN (1, 3)
              AND tdoc.CDFECCRE >= ?
              AND tdoc.CDFECCRE < ?
              {ent_clause}
            GROUP BY
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C'),
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO')
            ORDER BY ValorAceptado DESC, ValorObjetado DESC
            """
            cur.execute(sql_tra_cc, range_params + ent_params)
            por_centro_costo = [
                {
                    "codigo_centro_costo": _clean_text(r[0]) or "S/C",
                    "nombre_centro_costo": _clean_text(r[1]) or "SIN CENTRO DE COSTO",
                    "tramites": int(r[2] or 0),
                    "items": int(r[3] or 0),
                    "valor_objetado": float(r[4] or 0),
                    "valor_aceptado": float(r[5] or 0),
                    "valor_nota_credito": float(r[6] or 0),
                    "valor_levantado": float(r[7] or 0),
                }
                for r in cur.fetchall()
            ]

            sql_tra_ent = f"""
            SELECT
                {_SQL_NIT_EXPR}          AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
                COUNT(DISTINCT tra.OID)  AS Tramites,
                COUNT(*)                 AS Items,
                SUM(ISNULL(det.CROVALOBJ, 0)) AS ValorObjetado,
                SUM(ISNULL(tdet.CTDVALOBJ, 0)) AS ValorAceptado,
                SUM(ISNULL(tdet.CTDVALAFENOT, 0)) AS ValorNotaCredito,
                SUM(ISNULL(det.CROVALLEV, 0)) AS ValorLevantado
            FROM CRNTRAOBJC tra WITH (NOLOCK)
            INNER JOIN CRNDOCUME tdoc WITH (NOLOCK) ON tdoc.OID = tra.OID AND tdoc.CDTIPDOC = 2
            INNER JOIN CRNTRAOBJD tdet WITH (NOLOCK) ON tdet.CRNTRAOBJC = tra.OID
            INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.OID = tdet.CRNRECOBJD
            INNER JOIN CRNRECOBJC rec WITH (NOLOCK) ON rec.OID = det.CRNRECOBJC
            INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
            {_SQL_ENTIDAD_FULL_JOINS}
            WHERE tra.CROESTADO IN (1, 3)
              AND tdoc.CDFECCRE >= ?
              AND tdoc.CDFECCRE < ?
              {ent_clause}
            GROUP BY {_SQL_NIT_EXPR}, {_SQL_ENTIDAD_NOMBRE_EXPR}
            ORDER BY ValorAceptado DESC, ValorObjetado DESC
            """
            cur.execute(sql_tra_ent, range_params + ent_params)
            por_entidad = [
                {
                    "nit_entidad": _clean_text(r[0]),
                    "entidad_eps": _clean_text(r[1]) or "SIN ENTIDAD",
                    "tramites": int(r[2] or 0),
                    "items": int(r[3] or 0),
                    "valor_objetado": float(r[4] or 0),
                    "valor_aceptado": float(r[5] or 0),
                    "valor_nota_credito": float(r[6] or 0),
                    "valor_levantado": float(r[7] or 0),
                }
                for r in cur.fetchall()
            ]

            tot_tramites = sum(x["tramites"] for x in por_entidad)
            tot_obj = sum(x["valor_objetado"] for x in por_entidad)
            tot_acep = sum(x["valor_aceptado"] for x in por_entidad)
            tot_nc = sum(x["valor_nota_credito"] for x in por_entidad)
            tot_lev = sum(x["valor_levantado"] for x in por_entidad)

            # 3. Conciliaciones (CRNCONCILC CDTIPDOC = 6)
            sql_conc = f"""
            SELECT TOP 100
                cdoc.CDCONSEC            AS NumeroConciliacion,
                cdoc.CDFECCRE            AS FechaConciliacion,
                cxc.CXCDOCUME            AS NumeroFactura,
                LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, ''))) AS NitEntidad,
                LTRIM(RTRIM(COALESCE(NULLIF(LTRIM(RTRIM(ter.TERNOMCOM)), ''), 'SIN ENTIDAD'))) AS Entidad,
                ISNULL(conc.CCOVALSOP, 0) AS ValorSoportado,
                ISNULL(conc.CCOVALACE, 0) AS ValorAceptado,
                ISNULL(conc.CCOVALCON, 0) AS ValorConciliado,
                ISNULL(conc.CCOVALPEN, 0) AS ValorPendiente
            FROM CRNCONCILC conc WITH (NOLOCK)
            INNER JOIN CRNDOCUME cdoc WITH (NOLOCK) ON cdoc.OID = conc.OID AND cdoc.CDTIPDOC = 6
            INNER JOIN CRNCXC cxc WITH (NOLOCK) ON cxc.OID = conc.CRNCXC
            LEFT JOIN GENTERCER ter WITH (NOLOCK) ON ter.OID = cxc.GENTERCER
            WHERE cdoc.CDFECCRE >= ?
              AND cdoc.CDFECCRE < ?
              {cxc_ent_clause}
            ORDER BY cdoc.CDFECCRE DESC, conc.CCOVALCON DESC
            """
            cur.execute(sql_conc, range_params + cxc_ent_params)
            conc_rows = [
                {
                    "numero_conciliacion": _clean_text(r[0]),
                    "fecha_conciliacion": r[1].date().isoformat() if isinstance(r[1], datetime) else (r[1].isoformat() if isinstance(r[1], date) else _clean_text(r[1])[:10]),
                    "numero_factura": _clean_text(r[2]),
                    "nit_entidad": _clean_text(r[3]),
                    "entidad_eps": _clean_text(r[4]) or "SIN ENTIDAD",
                    "valor_soportado": float(r[5] or 0),
                    "valor_aceptado": float(r[6] or 0),
                    "valor_conciliado": float(r[7] or 0),
                    "valor_pendiente": float(r[8] or 0),
                }
                for r in cur.fetchall()
            ]
            c_sop = sum(x["valor_soportado"] for x in conc_rows)
            c_ace = sum(x["valor_aceptado"] for x in conc_rows)
            c_con = sum(x["valor_conciliado"] for x in conc_rows)
            c_pen = sum(x["valor_pendiente"] for x in conc_rows)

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
                        "total_conciliaciones": len(conc_rows),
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
        entidad_clean = _clean_text(entidad_filter)
        if entidad_clean.upper() in ("", "TODAS", "TODOS", "ALL"):
            entidad_clean = ""

        ent_clause, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        t_start = self._to_sql_timestamp(d_desde)
        t_end = self._to_sql_timestamp(d_hasta + timedelta(days=1))

        cxc_ent_clause = ""
        cxc_ent_params: list[Any] = []
        if entidad_clean:
            if entidad_clean.upper().startswith("NIT:"):
                cxc_ent_clause = " AND LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, ''))) = ?"
                cxc_ent_params = [entidad_clean[4:].strip()]
            else:
                cxc_ent_clause = " AND UPPER(LTRIM(RTRIM(ISNULL(ter.TERNOMCOM, '')))) = UPPER(?)"
                cxc_ent_params = [entidad_clean]

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()

            # 1. Recaudo efectivo sobre facturas con glosas/devoluciones del periodo
            sql_rec_ent = f"""
            SELECT
                LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, ''))) AS NitEntidad,
                LTRIM(RTRIM(COALESCE(NULLIF(LTRIM(RTRIM(ter.TERNOMCOM)), ''), 'SIN ENTIDAD'))) AS Entidad,
                COUNT(DISTINCT cxc.OID)                AS Facturas,
                SUM(ISNULL(cxc.CRNVALOR, 0))           AS ValorFacturado,
                SUM(ISNULL(obj.ValorGlosado, 0))       AS ValorGlosado,
                SUM(ISNULL(cxc.CRNSALDO, 0))           AS SaldoActual,
                SUM(ISNULL(cuo.Abonos, 0))             AS AbonosTotales,
                SUM(ISNULL(recp.RecaudoPeriodo, 0))    AS RecaudoCajaPeriodo,
                SUM(ISNULL(tra.TrasladosCert, 0) + ISNULL(cuo.Traslados, 0)) AS TrasladosPagos,
                SUM(ISNULL(cuo.NotasCredito, 0))       AS NotasCredito
            FROM (
                SELECT
                    rec.CRNCXC,
                    SUM(ISNULL(det.CROVALOBJ, 0)) AS ValorGlosado
                FROM CRNRECOBJC rec WITH (NOLOCK)
                INNER JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID AND doc.CDTIPDOC = 1
                INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
                WHERE rec.CROESTADO = 1
                  AND rec.CROFECOBJ >= ?
                  AND rec.CROFECOBJ < ?
                GROUP BY rec.CRNCXC
            ) obj
            INNER JOIN CRNCXC cxc WITH (NOLOCK) ON cxc.OID = obj.CRNCXC
            LEFT JOIN GENTERCER ter WITH (NOLOCK) ON ter.OID = cxc.GENTERCER
            LEFT JOIN (
                SELECT
                    CRNCXC,
                    SUM(ISNULL(CCVALABO, 0)) AS Abonos,
                    SUM(ISNULL(CCVALTRA, 0)) AS Traslados,
                    SUM(ISNULL(CCVALCRE, 0)) AS NotasCredito
                FROM CRNCXCC WITH (NOLOCK)
                GROUP BY CRNCXC
            ) cuo ON cuo.CRNCXC = cxc.OID
            LEFT JOIN (
                SELECT
                    q.CRNCXC,
                    SUM(ISNULL(ca.CCAVALOR, 0)) AS RecaudoPeriodo
                FROM CRNCXCCA ca WITH (NOLOCK)
                INNER JOIN CRNCXCC q WITH (NOLOCK) ON q.OID = ca.CRNCXCC
                WHERE ca.CCAFECHA >= ?
                  AND ca.CCAFECHA < ?
                GROUP BY q.CRNCXC
            ) recp ON recp.CRNCXC = cxc.OID
            LEFT JOIN (
                SELECT
                    CRNCXC,
                    SUM(ISNULL(CMTNVALOR, 0)) AS TrasladosCert
                FROM CRNMTRASL WITH (NOLOCK)
                GROUP BY CRNCXC
            ) tra ON tra.CRNCXC = cxc.OID
            WHERE 1=1
              {cxc_ent_clause}
            GROUP BY
                LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, ''))),
                LTRIM(RTRIM(COALESCE(NULLIF(LTRIM(RTRIM(ter.TERNOMCOM)), ''), 'SIN ENTIDAD')))
            ORDER BY ValorGlosado DESC
            """
            cur.execute(sql_rec_ent, [t_start, t_end, t_start, t_end] + cxc_ent_params)
            por_entidad = []
            for r in cur.fetchall():
                v_fac = float(r[3] or 0)
                v_abono = float(r[6] or 0)
                v_tras = float(r[8] or 0)
                recaudo_eff = v_abono + v_tras
                por_entidad.append(
                    {
                        "nit_entidad": _clean_text(r[0]),
                        "entidad_eps": _clean_text(r[1]) or "SIN ENTIDAD",
                        "facturas": int(r[2] or 0),
                        "valor_facturado": v_fac,
                        "valor_glosado": float(r[4] or 0),
                        "saldo_actual": float(r[5] or 0),
                        "abonos_totales": v_abono,
                        "recaudo_caja_periodo": float(r[7] or 0),
                        "traslados_pagos": v_tras,
                        "notas_credito": float(r[9] or 0),
                        "recaudo_efectivo": recaudo_eff,
                        "tasa_recaudo_pct": round((recaudo_eff / v_fac) * 100.0, 2) if v_fac > 0 else 0.0,
                    }
                )

            # Top facturas con mayor recaudo en caja del periodo
            sql_rec_fac = f"""
            SELECT TOP 60
                cxc.CXCDOCUME                          AS NumeroFactura,
                LTRIM(RTRIM(ISNULL(ter.TERNUMDOC, ''))) AS NitEntidad,
                LTRIM(RTRIM(COALESCE(NULLIF(LTRIM(RTRIM(ter.TERNOMCOM)), ''), 'SIN ENTIDAD'))) AS Entidad,
                ISNULL(cxc.CRNVALOR, 0)                AS ValorInicial,
                ISNULL(cxc.CRNSALDO, 0)                AS SaldoActual,
                ISNULL(cuo.Abonos, 0)                  AS AbonosTotales,
                ISNULL(recp.RecaudoPeriodo, 0)         AS RecaudoCajaPeriodo,
                ISNULL(tra.TrasladosCert, 0) + ISNULL(cuo.Traslados, 0) AS TrasladosPagos,
                ISNULL(cuo.NotasCredito, 0)            AS NotasCredito
            FROM CRNCXC cxc WITH (NOLOCK)
            INNER JOIN (
                SELECT DISTINCT rec.CRNCXC
                FROM CRNRECOBJC rec WITH (NOLOCK)
                INNER JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID AND doc.CDTIPDOC = 1
                WHERE rec.CROESTADO = 1
                  AND rec.CROFECOBJ >= ?
                  AND rec.CROFECOBJ < ?
            ) obj ON obj.CRNCXC = cxc.OID
            LEFT JOIN GENTERCER ter WITH (NOLOCK) ON ter.OID = cxc.GENTERCER
            LEFT JOIN (
                SELECT
                    CRNCXC,
                    SUM(ISNULL(CCVALABO, 0)) AS Abonos,
                    SUM(ISNULL(CCVALTRA, 0)) AS Traslados,
                    SUM(ISNULL(CCVALCRE, 0)) AS NotasCredito
                FROM CRNCXCC WITH (NOLOCK)
                GROUP BY CRNCXC
            ) cuo ON cuo.CRNCXC = cxc.OID
            LEFT JOIN (
                SELECT
                    q.CRNCXC,
                    SUM(ISNULL(ca.CCAVALOR, 0)) AS RecaudoPeriodo
                FROM CRNCXCCA ca WITH (NOLOCK)
                INNER JOIN CRNCXCC q WITH (NOLOCK) ON q.OID = ca.CRNCXCC
                WHERE ca.CCAFECHA >= ?
                  AND ca.CCAFECHA < ?
                GROUP BY q.CRNCXC
            ) recp ON recp.CRNCXC = cxc.OID
            LEFT JOIN (
                SELECT
                    CRNCXC,
                    SUM(ISNULL(CMTNVALOR, 0)) AS TrasladosCert
                FROM CRNMTRASL WITH (NOLOCK)
                GROUP BY CRNCXC
            ) tra ON tra.CRNCXC = cxc.OID
            WHERE 1=1
              {cxc_ent_clause}
            ORDER BY RecaudoCajaPeriodo DESC, AbonosTotales DESC
            """
            cur.execute(sql_rec_fac, [t_start, t_end, t_start, t_end] + cxc_ent_params)
            facturas_recaudo = [
                {
                    "numero_factura": _clean_text(r[0]),
                    "nit_entidad": _clean_text(r[1]),
                    "entidad_eps": _clean_text(r[2]) or "SIN ENTIDAD",
                    "valor_inicial": float(r[3] or 0),
                    "saldo_actual": float(r[4] or 0),
                    "abonos_totales": float(r[5] or 0),
                    "recaudo_caja_periodo": float(r[6] or 0),
                    "traslados_pagos": float(r[7] or 0),
                    "notas_credito": float(r[8] or 0),
                }
                for r in cur.fetchall()
            ]

            tot_fac = sum(x["valor_facturado"] for x in por_entidad)
            tot_glos = sum(x["valor_glosado"] for x in por_entidad)
            tot_saldo = sum(x["saldo_actual"] for x in por_entidad)
            tot_abono = sum(x["abonos_totales"] for x in por_entidad)
            tot_caja = sum(x["recaudo_caja_periodo"] for x in por_entidad)
            tot_tras = sum(x["traslados_pagos"] for x in por_entidad)
            tot_nc = sum(x["notas_credito"] for x in por_entidad)
            tot_rec_eff = tot_abono + tot_tras

            # 2. Reincidencia por Centro de Costo + Causal (Punto 10)
            sql_reinc = f"""
            SELECT TOP 50
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C') AS CodigoCentroCosto,
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO') AS NombreCentroCosto,
                con.CCOCODIGO          AS CodigoMotivo,
                con.CCONOMBRE          AS NombreMotivo,
                COUNT(*)               AS Ocurrencias,
                COUNT(DISTINCT cxc.CXCDOCUME) AS FacturasAfectadas,
                COUNT(DISTINCT CONVERT(VARCHAR(7), rec.CROFECOBJ, 120)) AS MesesConIncidencia,
                SUM(ISNULL(det.CROVALOBJ, 0)) AS ValorGlosado
            FROM CRNRECOBJC rec WITH (NOLOCK)
            INNER JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID AND doc.CDTIPDOC = 1
            INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
            INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
            {_SQL_ENTIDAD_FULL_JOINS}
            LEFT JOIN SLNSERPRO ser WITH (NOLOCK) ON ser.OID = det.SLNSERPRO
            LEFT JOIN CTNCENCOS cc WITH (NOLOCK) ON cc.OID = COALESCE(det.CTNCENCOS, ser.CTCENCOS1)
            WHERE rec.CROESTADO = 1
              AND rec.CROFECOBJ >= ?
              AND rec.CROFECOBJ < ?
              {ent_clause}
            GROUP BY
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C'),
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO'),
                con.CCOCODIGO,
                con.CCONOMBRE
            HAVING COUNT(*) >= 2
            ORDER BY Ocurrencias DESC, ValorGlosado DESC
            """
            cur.execute(sql_reinc, [t_start, t_end] + ent_params)
            reincidencia = [
                {
                    "codigo_centro_costo": _clean_text(r[0]) or "S/C",
                    "nombre_centro_costo": _clean_text(r[1]) or "SIN CENTRO DE COSTO",
                    "codigo_motivo": _clean_text(r[2]),
                    "nombre_motivo": _clean_text(r[3]),
                    "ocurrencias": int(r[4] or 0),
                    "facturas_afectadas": int(r[5] or 0),
                    "meses_con_incidencia": int(r[6] or 0),
                    "valor_glosado": float(r[7] or 0),
                }
                for r in cur.fetchall()
            ]

            return {
                "fecha_desde": d_desde.isoformat(),
                "fecha_hasta": d_hasta.isoformat(),
                "recaudo": {
                    "resumen": {
                        "total_facturas": sum(x["facturas"] for x in por_entidad),
                        "valor_facturado": tot_fac,
                        "valor_glosado": tot_glos,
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
        entidad_clean = _clean_text(entidad_filter)
        if entidad_clean.upper() in ("", "TODAS", "TODOS", "ALL"):
            entidad_clean = ""

        ent_clause, ent_params = self._build_entity_filter_sql(entidad_clean, group_by_entity)
        t_start = self._to_sql_timestamp(d_desde)
        t_end = self._to_sql_timestamp(d_hasta + timedelta(days=1))

        if pyodbc is None:
            raise RuntimeError("pyodbc no esta disponible en este entorno.")
        conn = pyodbc.connect(self.build_connection_string(), timeout=self.timeout)
        try:
            cur = conn.cursor()

            sql_det = f"""
            SELECT
                doc.CDCONSEC             AS NumeroGlosaInterno,
                rec.CROREFERE            AS ReferenciaGlosaEPS,
                cxc.CXCDOCUME            AS NumeroFactura,
                cxc.CXCDOCFECHA          AS FechaFactura,
                rec.CROFECOBJ            AS FechaDevolucion,
                {_SQL_NIT_EXPR}          AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
                con.CCOCODIGO            AS CodigoMotivo,
                con.CCONOMBRE            AS Concepto,
                CASE rec.CROESTCXC
                    WHEN 0 THEN 'Factura Devuelta'
                    WHEN 1 THEN 'Glosa Inicial'
                    WHEN 2 THEN 'Glosa Ratificada'
                    ELSE 'Devolucion'
                END AS EstadoObjecionCXC,
                ISNULL(cxc.CRNVALOR, 0)  AS ValorFacturado,
                ISNULL(det.CROVALOBJ, 0) AS ValorDevuelto,
                rec.CROOBSERV            AS ObservacionGeneral
            FROM CRNRECOBJC rec WITH (NOLOCK)
            INNER JOIN CRNDOCUME doc WITH (NOLOCK)   ON doc.OID = rec.OID
            INNER JOIN CRNRECOBJD det WITH (NOLOCK)  ON det.CRNRECOBJC = rec.OID
            INNER JOIN CRNCONOBJ con WITH (NOLOCK)   ON con.OID = det.CRNCONOBJ
            {_SQL_ENTIDAD_FULL_JOINS}
            WHERE doc.CDTIPDOC = 1
              AND rec.CROESTADO = 1
              AND (con.CCOTIPCON = 1 OR rec.CROESTCXC = 0)
              AND rec.CROFECOBJ >= ?
              AND rec.CROFECOBJ < ?
              {ent_clause}
            ORDER BY det.CROVALOBJ DESC, rec.CROFECOBJ DESC
            """
            cur.execute(sql_det, [t_start, t_end] + ent_params)
            detalle = []
            for r in cur.fetchall():
                f_fac = r[3].date().isoformat() if isinstance(r[3], datetime) else (r[3].isoformat() if isinstance(r[3], date) else _clean_text(r[3])[:10])
                f_dev = r[4].date().isoformat() if isinstance(r[4], datetime) else (r[4].isoformat() if isinstance(r[4], date) else _clean_text(r[4])[:10])
                detalle.append(
                    {
                        "id_glosa": _clean_text(r[0]),
                        "referencia_glosa_eps": _clean_text(r[1]),
                        "numero_factura": _clean_text(r[2]),
                        "fecha_factura": f_fac,
                        "fecha_glosa": f_dev,
                        "nit_entidad": _clean_text(r[5]),
                        "entidad_eps": _clean_text(r[6]) or "SIN ENTIDAD",
                        "codigo_glosa": _clean_text(r[7]),
                        "concepto_glosa": _clean_text(r[8]),
                        "estado_cxc": _clean_text(r[9]) or "Factura Devuelta",
                        "valor_facturado": float(r[10] or 0),
                        "valor_devuelto": float(r[11] or 0),
                        "observacion_general": _clean_text(r[12]),
                    }
                )

            tot_val = sum(d["valor_devuelto"] for d in detalle)
            tot_fac = len({d["numero_factura"] for d in detalle if d["numero_factura"]})

            # Agrupacion por causal de devolucion
            mot_map: dict[str, dict[str, Any]] = {}
            for d in detalle:
                cod = d["codigo_glosa"] or "DE"
                if cod not in mot_map:
                    mot_map[cod] = {
                        "codigo_concepto": cod,
                        "nombre_concepto": d["concepto_glosa"],
                        "cantidad": 0,
                        "_facs": set(),
                        "valor_devuelto": 0.0,
                    }
                mot_map[cod]["cantidad"] += 1
                if d["numero_factura"]:
                    mot_map[cod]["_facs"].add(d["numero_factura"])
                mot_map[cod]["valor_devuelto"] += d["valor_devuelto"]

            por_motivo = [
                {
                    "codigo_concepto": v["codigo_concepto"],
                    "nombre_concepto": v["nombre_concepto"],
                    "cantidad": v["cantidad"],
                    "facturas": len(v["_facs"]),
                    "valor_devuelto": v["valor_devuelto"],
                    "participacion_pct": round((v["valor_devuelto"] / tot_val) * 100.0, 2) if tot_val > 0 else 0.0,
                }
                for v in sorted(mot_map.values(), key=lambda x: x["valor_devuelto"], reverse=True)
            ]

            # Agrupacion por entidad EPS / NIT
            ent_map: dict[str, dict[str, Any]] = {}
            for d in detalle:
                ekey = f"{d['nit_entidad']}::{d['entidad_eps']}"
                if ekey not in ent_map:
                    ent_map[ekey] = {
                        "nit_entidad": d["nit_entidad"],
                        "entidad_eps": d["entidad_eps"],
                        "cantidad": 0,
                        "_facs": set(),
                        "valor_devuelto": 0.0,
                    }
                ent_map[ekey]["cantidad"] += 1
                if d["numero_factura"]:
                    ent_map[ekey]["_facs"].add(d["numero_factura"])
                ent_map[ekey]["valor_devuelto"] += d["valor_devuelto"]

            por_entidad = [
                {
                    "nit_entidad": v["nit_entidad"],
                    "entidad_eps": v["entidad_eps"],
                    "cantidad": v["cantidad"],
                    "facturas": len(v["_facs"]),
                    "valor_devuelto": v["valor_devuelto"],
                    "participacion_pct": round((v["valor_devuelto"] / tot_val) * 100.0, 2) if tot_val > 0 else 0.0,
                }
                for v in sorted(ent_map.values(), key=lambda x: x["valor_devuelto"], reverse=True)
            ]

            return {
                "fecha_desde": d_desde.isoformat(),
                "fecha_hasta": d_hasta.isoformat(),
                "resumen": {
                    "total_devoluciones": len(detalle),
                    "total_facturas": tot_fac,
                    "valor_total_devuelto": tot_val,
                    "promedio_por_devolucion": (tot_val / len(detalle)) if detalle else 0.0,
                },
                "por_motivo": por_motivo,
                "por_entidad": por_entidad,
                "detalle": detalle,
            }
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
