"""Constantes, expresiones SQL de DGH y normalización de entradas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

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

# Un estado CXC nulo no indica devolución. COALESCE permite negar la misma
# condición en los desgloses sin perder esas glosas por la lógica ternaria de SQL.
_SQL_ES_DEVOLUCION = "(con.CCOTIPCON = 1 OR COALESCE(rec.CROESTCXC, -1) = 0)"
_SQL_ES_GLOSA = f"NOT {_SQL_ES_DEVOLUCION}"

# Glosas del periodo (renglón por renglón) para Respuestas y Pendientes. Mismo
# universo que el informe de glosas: concepto de glosa y recepción que no es
# "Factura devuelta". Lleva 2 parámetros (desde, hasta exclusivo) y va primero.
_SQL_GLOSAS_PERIODO_CTE = (
    "glosas_periodo AS (\n"
    "    SELECT det.OID AS det_oid\n"
    "    FROM CRNRECOBJC rec WITH (NOLOCK)\n"
    "    INNER JOIN CRNDOCUME doc WITH (NOLOCK)  ON doc.OID = rec.OID AND doc.CDTIPDOC = 1\n"
    "    INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID\n"
    "    INNER JOIN CRNCONOBJ con WITH (NOLOCK)  ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON = 0\n"
    "    WHERE rec.CROESTADO = 1\n"
    "      AND COALESCE(rec.CROESTCXC, -1) <> 0\n"
    "      AND rec.CROFECOBJ >= ?\n"
    "      AND rec.CROFECOBJ < ?\n"
    ")"
)

# Última respuesta confirmada (CROESTADO = 1) de cada renglón glosado del periodo.
_SQL_RESPUESTAS_CTE = (
    "respuestas AS (\n"
    "    SELECT x.det_oid, x.aceptado, x.nota_credito, x.tra_oid\n"
    "    FROM (\n"
    "        SELECT g.det_oid,\n"
    "               tdet.CTDVALOBJ    AS aceptado,\n"
    "               tdet.CTDVALAFENOT AS nota_credito,\n"
    "               tra.OID           AS tra_oid,\n"
    "               ROW_NUMBER() OVER (PARTITION BY g.det_oid\n"
    "                                  ORDER BY tdoc.CDFECDOC DESC, tra.OID DESC) AS rn\n"
    "        FROM glosas_periodo g\n"
    "        INNER JOIN CRNTRAOBJD tdet WITH (NOLOCK) ON tdet.CRNRECOBJD = g.det_oid\n"
    "        INNER JOIN CRNTRAOBJC tra WITH (NOLOCK)  ON tra.OID = tdet.CRNTRAOBJC AND tra.CROESTADO = 1\n"
    "        INNER JOIN CRNDOCUME tdoc WITH (NOLOCK)  ON tdoc.OID = tra.OID\n"
    "    ) x\n"
    "    WHERE x.rn = 1\n"
    ")"
)

# Renglón glosado (alias g) sin ninguna respuesta confirmada.
_SQL_SIN_RESPUESTA = (
    "NOT EXISTS (\n"
    "                  SELECT 1 FROM CRNTRAOBJD tdet WITH (NOLOCK)\n"
    "                  INNER JOIN CRNTRAOBJC tra WITH (NOLOCK) ON tra.OID = tdet.CRNTRAOBJC AND tra.CROESTADO = 1\n"
    "                  WHERE tdet.CRNRECOBJD = g.det_oid\n"
    "              )"
)

# Aceptado acotado entre 0 y el valor glosado del renglón.
_SQL_ACEPTADO_ACOTADO = (
    "CASE WHEN resp.aceptado IS NULL OR resp.aceptado < 0 THEN 0\n"
    "                     WHEN resp.aceptado > ISNULL(det.CROVALOBJ, 0) THEN ISNULL(det.CROVALOBJ, 0)\n"
    "                     ELSE resp.aceptado END"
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
    {_SQL_MOTIVO_CODE_EXPR} AS MotivoGeneralCodigo,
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
    CASE WHEN {_SQL_ES_DEVOLUCION} THEN 'Devolucion' ELSE 'Glosa' END AS TipoObjecion,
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
  AND con.CCOTIPCON IN (0, 1)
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
