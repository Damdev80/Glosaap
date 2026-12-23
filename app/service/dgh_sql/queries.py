"""Consultas DGH y filtros parametrizados para SQL Server."""
from __future__ import annotations

from typing import Any

from .expressions import (
    _SQL_CODIGO_SERVICIO_EXPR,
    _SQL_CUM_EXPR,
    _SQL_ENTIDAD_FULL_JOINS,
    _SQL_ENTIDAD_NOMBRE_EXPR,
    _SQL_ENTIDAD_TRAIL_JOINS,
    _SQL_ES_DEVOLUCION,
    _SQL_ES_GLOSA,
    _SQL_IUM_EXPR,
    _SQL_MOTIVO_CODE_EXPR,
    _SQL_NIT_EXPR,
    _SQL_PLAN_EXPR,
    _SQL_SERVICIO_JOINS,
    _SQL_TIPO_SERVICIO_EXPR,
)


class _QueryBuilders:
    """Constructores compartidos por el proveedor, sin acceso a la conexión."""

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
        escaped = entidad_clean.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_").replace("[", r"\[")
        like_val = f"%{escaped}%"
        like = r"LIKE ? ESCAPE '\'"
        if mode == "plan":
            return f"  AND {_SQL_PLAN_EXPR} {like}\n", [like_val]
        return (
            f"  AND ({_SQL_NIT_EXPR} {like} OR {_SQL_ENTIDAD_NOMBRE_EXPR} {like} OR {_SQL_PLAN_EXPR} {like})\n",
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
            f"{_SQL_ENTIDAD_FULL_JOINS}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON IN (0, 1)\n"
            f"  AND {_SQL_ES_GLOSA}\n"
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
            f"{_SQL_ENTIDAD_FULL_JOINS}"
            "LEFT JOIN  SLNFACTUR fac WITH (NOLOCK)   ON fac.OID = cxc.SLNFACTUR\n"
            "LEFT JOIN  GENUSUARIO usu WITH (NOLOCK)  ON usu.OID = fac.GENUSUARIO1\n"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON IN (0, 1)\n"
            f"  AND {_SQL_ES_GLOSA}\n"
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
            f"{_SQL_ENTIDAD_FULL_JOINS}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON IN (0, 1)\n"
            f"  AND {_SQL_ES_GLOSA}\n"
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
            f"{_SQL_ENTIDAD_FULL_JOINS}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON IN (0, 1)\n"
            f"  AND {_SQL_ES_GLOSA}\n"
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
            f"{_SQL_ENTIDAD_FULL_JOINS}"
            "WHERE doc.CDTIPDOC = 1\n"
            "  AND rec.CROESTADO = 1\n"
            "  AND con.CCOTIPCON IN (0, 1)\n"
            f"  AND {_SQL_ES_GLOSA}\n"
            "  AND rec.CROFECOBJ >= ?\n"
            "  AND rec.CROFECOBJ < ?\n"
            f"{entidad_where}"
            f"GROUP BY {_SQL_MOTIVO_CODE_EXPR}\n"
            "ORDER BY TotalValorGlosado DESC"
        )


def _build_factura_items_sql(join_clause: str) -> str:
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


def _build_estado_cartera_sql(cantidad: int) -> str:
    """Estado de cartera (CXCESTCAR) de facturas confirmadas, por numero de documento."""
    marcadores = ", ".join("?" * cantidad)
    return (
        "SELECT cxc.CXCDOCUME AS NumeroFactura, cxc.CXCESTCAR AS CodigoEstado "
        "FROM CRNCXC cxc WITH (NOLOCK) "
        "WHERE cxc.CXCTIPO = 1 AND cxc.CXCESTADO = 1 "
        f"AND cxc.CXCDOCUME IN ({marcadores}) "
        "ORDER BY cxc.OID DESC"
    )


def _build_pendientes_total_sql(ent_clause: str) -> str:
    return f"""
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


def _build_pendientes_sql(ent_clause: str) -> str:
    return f"""
            SELECT TOP 150
                doc.CDCONSEC             AS NumeroGlosaInterno,
                cxc.CXCDOCUME            AS NumeroFactura,
                rec.CROFECOBJ            AS FechaGlosa,
                {_SQL_NIT_EXPR}          AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
                CASE WHEN MAX(CASE WHEN {_SQL_ES_DEVOLUCION} THEN 1 ELSE 0 END) = 1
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


def _build_estado_cxc_sql(ent_clause: str) -> str:
    return f"""
            SELECT
                cxc.CXCESTCAR,
                COUNT(DISTINCT cxc.OID) AS Facturas,
                SUM(ISNULL(cxc.CRNSALDO, 0)) AS SaldoPendiente
            FROM CRNCXC cxc WITH (NOLOCK)
            {_SQL_ENTIDAD_TRAIL_JOINS}
            WHERE cxc.CXCESTCAR IN (3, 10, 11, 13)
              {ent_clause}
            GROUP BY cxc.CXCESTCAR
            ORDER BY SaldoPendiente DESC
            """


def _build_tramites_centro_costo_sql(ent_clause: str) -> str:
    return f"""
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


def _build_tramites_entidad_sql(ent_clause: str) -> str:
    return f"""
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


def _build_conciliaciones_sql(ent_clause: str) -> tuple[str, str]:
    conc_from_where = f"""
            FROM CRNCONCILC conc WITH (NOLOCK)
            INNER JOIN CRNDOCUME cdoc WITH (NOLOCK) ON cdoc.OID = conc.OID AND cdoc.CDTIPDOC = 6
            INNER JOIN CRNCXC cxc WITH (NOLOCK) ON cxc.OID = conc.CRNCXC
            {_SQL_ENTIDAD_TRAIL_JOINS}
            WHERE cdoc.CDFECCRE >= ?
              AND cdoc.CDFECCRE < ?
              {ent_clause}
            """
    sql_conc_tot = f"""
            SELECT
                COUNT(*) AS TotalConciliaciones,
                SUM(ISNULL(conc.CCOVALSOP, 0)) AS ValorSoportado,
                SUM(ISNULL(conc.CCOVALACE, 0)) AS ValorAceptado,
                SUM(ISNULL(conc.CCOVALCON, 0)) AS ValorConciliado,
                SUM(ISNULL(conc.CCOVALPEN, 0)) AS ValorPendiente
            {conc_from_where}
            """
    sql_conc = f"""
            SELECT TOP 100
                cdoc.CDCONSEC            AS NumeroConciliacion,
                cdoc.CDFECCRE            AS FechaConciliacion,
                cxc.CXCDOCUME            AS NumeroFactura,
                {_SQL_NIT_EXPR} AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
                ISNULL(conc.CCOVALSOP, 0) AS ValorSoportado,
                ISNULL(conc.CCOVALACE, 0) AS ValorAceptado,
                ISNULL(conc.CCOVALCON, 0) AS ValorConciliado,
                ISNULL(conc.CCOVALPEN, 0) AS ValorPendiente
            {conc_from_where}
            ORDER BY cdoc.CDFECCRE DESC, conc.CCOVALCON DESC
            """
    return sql_conc_tot, sql_conc


def _build_recaudo_entidad_sql(ent_clause: str) -> str:
    return f"""
            SELECT
                {_SQL_NIT_EXPR} AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
                COUNT(DISTINCT cxc.OID)                AS Facturas,
                SUM(ISNULL(cxc.CRNVALOR, 0))           AS ValorFacturado,
                SUM(ISNULL(obj.ValorGlosado, 0))       AS ValorGlosado,
                SUM(ISNULL(cxc.CRNSALDO, 0))           AS SaldoActual,
                SUM(ISNULL(cuo.Abonos, 0))             AS AbonosTotales,
                SUM(ISNULL(recp.RecaudoPeriodo, 0))    AS RecaudoCajaPeriodo,
                SUM(ISNULL(tra.TrasladosCert, 0) + ISNULL(cuo.Traslados, 0)) AS TrasladosPagos,
                SUM(ISNULL(cuo.NotasCredito, 0))       AS NotasCredito,
                SUM(ISNULL(obj.ValorDevuelto, 0))      AS ValorDevuelto
            FROM (
                SELECT
                    rec.CRNCXC,
                    SUM(CASE WHEN {_SQL_ES_GLOSA} THEN det.CROVALOBJ ELSE 0 END) AS ValorGlosado,
                    SUM(CASE WHEN {_SQL_ES_DEVOLUCION} THEN det.CROVALOBJ ELSE 0 END) AS ValorDevuelto
                FROM CRNRECOBJC rec WITH (NOLOCK)
                INNER JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID AND doc.CDTIPDOC = 1
                INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
                INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
                WHERE rec.CROESTADO = 1
                  AND rec.CROFECOBJ >= ?
                  AND rec.CROFECOBJ < ?
                GROUP BY rec.CRNCXC
            ) obj
            INNER JOIN CRNCXC cxc WITH (NOLOCK) ON cxc.OID = obj.CRNCXC
            {_SQL_ENTIDAD_TRAIL_JOINS}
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
              {ent_clause}
            GROUP BY
                {_SQL_NIT_EXPR},
                {_SQL_ENTIDAD_NOMBRE_EXPR}
            ORDER BY ValorGlosado DESC
            """


def _build_recaudo_facturas_sql(ent_clause: str) -> str:
    return f"""
            SELECT TOP 60
                cxc.CXCDOCUME                          AS NumeroFactura,
                {_SQL_NIT_EXPR} AS NitEntidad,
                {_SQL_ENTIDAD_NOMBRE_EXPR} AS Entidad,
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
                INNER JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
                INNER JOIN CRNCONOBJ con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ AND con.CCOTIPCON IN (0, 1)
                WHERE rec.CROESTADO = 1
                  AND rec.CROFECOBJ >= ?
                  AND rec.CROFECOBJ < ?
            ) obj ON obj.CRNCXC = cxc.OID
            {_SQL_ENTIDAD_TRAIL_JOINS}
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
              {ent_clause}
            ORDER BY RecaudoCajaPeriodo DESC, AbonosTotales DESC
            """


def _build_reincidencia_sql(ent_clause: str) -> str:
    return f"""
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
              AND {_SQL_ES_GLOSA}
              {ent_clause}
            GROUP BY
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCCODIGO)), ''), 'S/C'),
                COALESCE(NULLIF(LTRIM(RTRIM(cc.CCNOMBRE)), ''), 'SIN CENTRO DE COSTO'),
                con.CCOCODIGO,
                con.CCONOMBRE
            HAVING COUNT(*) >= 2
            ORDER BY Ocurrencias DESC, ValorGlosado DESC
            """


def _build_devoluciones_sql(ent_clause: str) -> str:
    return f"""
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
              AND con.CCOTIPCON IN (0, 1)
              AND {_SQL_ES_DEVOLUCION}
              AND rec.CROFECOBJ >= ?
              AND rec.CROFECOBJ < ?
              {ent_clause}
            ORDER BY det.CROVALOBJ DESC, rec.CROFECOBJ DESC
            """
