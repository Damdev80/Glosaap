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
from app.core.date_utils import parse_email_date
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
    'CONFIRMADA'            AS EstadoGlosa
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
            top_conceptos = [
                {
                    "codigo_concepto": _clean_text(r[0]),
                    "nombre_concepto": _clean_text(r[1]),
                    "clase_objecion": _clean_text(r[2]) or "Ninguno",
                    "cantidad_glosas": int(r[3] or 0),
                    "facturas_afectadas": int(r[4] or 0),
                    "total_valor_glosado": r[5] or 0,
                }
                for r in cur.fetchall()
            ]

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

        conn = self._connect()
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
