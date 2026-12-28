/* =====================================================================================================
   DASHBOARD GLOSAPP — CAMBIOS PARA QUE CUADRE CON GLOSAAP
   Archivo base: dashboard_glosapp_consultas.sql (PARTE 1, SQL Server). La PARTE 2 (MySQL) no cambia.

   Glosaap ya adoptó el criterio del tablero en Respuestas (última respuesta confirmada, aceptado
   acotado) y en Pendientes (renglón sin respuesta, dentro del periodo). Verificado contra DGH en
   noviembre de 2026: aceptado y pendiente salen idénticos.

   Para que el resto cuadre, el tablero tiene que hacer 3 cambios:

     1. NO quitar glosas repetidas. Se cuentan todos los renglones glosados del periodo.
        (Se elimina det_keep / FIRST_VALUE, la tabla #g y la consulta 1.2.)
     2. "Factura devuelta" es devolución, no glosa: excluir las recepciones con CROESTCXC = 0
        aunque su concepto sea de glosa.
     3. EPS: si la factura no tiene tercero (CRNCXC.GENTERCER vacío), usar el tercero del contrato
        (GENDETCON -> GENCONTRA.GENTERCER1). Así no quedan facturas "sin EPS".

   Abajo van completas solo las consultas que cambian: 1.0, 1.1 y 1.3. Las consultas 1.4 a 1.13 no
   cambian: siguen leyendo de #gr. Cada cambio va marcado con  -- [CAMBIO n].
   ===================================================================================================== */

USE DGEMPRES70;   -- o DGEMPRES91 (pruebas)
SET NOCOUNT ON;

DECLARE @d1   date = '20260101';   -- filtro "Desde" (fecha de la glosa)
DECLARE @d2   date = '20261222';   -- filtro "Hasta" + 1 día (límite exclusivo)
DECLARE @eps  int  = 0;            -- filtro EPS: OID de GENTERCER; 0 = todas
DECLARE @meta int  = 21;           -- días calendario para "respondida en término" (≈ 15 días hábiles)
DECLARE @hoy  date = CAST(GETDATE() AS date);


/* -----------------------------------------------------------------------------------------------------
   1.0 Catálogo de EPS del filtro: terceros con glosas en los últimos 24 meses
   ----------------------------------------------------------------------------------------------------- */
SELECT ter.OID AS id, LTRIM(RTRIM(ter.TERNOMCOM)) AS nombre, ter.TERNUMDOC AS nit, x.n
  FROM (SELECT COALESCE(cxc.GENTERCER, gco.GENTERCER1) AS GENTERCER, COUNT(*) n      -- [CAMBIO 3]
          FROM CRNRECOBJC rec WITH (NOLOCK)
          JOIN CRNDOCUME doc WITH (NOLOCK) ON doc.OID = rec.OID
          JOIN CRNCXC cxc WITH (NOLOCK) ON cxc.OID = rec.CRNCXC
          LEFT JOIN GENDETCON gde WITH (NOLOCK) ON gde.OID = cxc.GENDETCON            -- [CAMBIO 3]
          LEFT JOIN GENCONTRA gco WITH (NOLOCK) ON gco.OID = gde.GENCONTRA1           -- [CAMBIO 3]
         WHERE doc.CDTIPDOC = 1 AND rec.CROESTADO = 1
           AND COALESCE(rec.CROESTCXC, -1) <> 0                                        -- [CAMBIO 2]
           AND rec.CROFECOBJ >= DATEADD(month, -24, @hoy)
         GROUP BY COALESCE(cxc.GENTERCER, gco.GENTERCER1)) x                          -- [CAMBIO 3]
  JOIN GENTERCER ter WITH (NOLOCK) ON ter.OID = x.GENTERCER
 ORDER BY x.n DESC;


/* -----------------------------------------------------------------------------------------------------
   1.1 Base de trabajo #g0: renglones glosados del periodo
       Glosa = objeción confirmada (CRNRECOBJC.CROESTADO = 1) de un documento "Recepción de objeción"
       (CRNDOCUME.CDTIPDOC = 1), con concepto de tipo glosa (CRNCONOBJ.CCOTIPCON = 0) y recepción que
       no es "Factura devuelta" (CROESTCXC <> 0).
       EPS = tercero de la factura y, si no tiene, el del contrato.
       Centro de costo = el del renglón y, si no tiene, el del servicio (SLNSERPRO.CTCENCOS1).
       [CAMBIO 1] Ya no se calcula det_keep: se cuentan todos los renglones.
   ----------------------------------------------------------------------------------------------------- */
IF OBJECT_ID('tempdb..#g0') IS NOT NULL DROP TABLE #g0;
SELECT det.OID AS det_oid, rec.OID AS rec_oid, rec.CRNCXC AS cxc_oid, CAST(rec.CROFECOBJ AS date) AS fecha,
       COALESCE(cxc.GENTERCER, gco.GENTERCER1) AS ter_oid,                                 -- [CAMBIO 3]
       cxc.SLNFACTUR AS fac_oid, cxc.CXCDOCUME AS factura, cxc.CRNVALOR AS valor_factura,
       con.CCOCODIGO AS concepto, det.CROVALOBJ AS valor,
       COALESCE(det.CTNCENCOS, ser.CTCENCOS1) AS cc_oid, det.SLNSERPRO AS ser_oid
  INTO #g0
  FROM CRNRECOBJC rec WITH (NOLOCK)
  JOIN CRNDOCUME  doc WITH (NOLOCK) ON doc.OID = rec.OID
  JOIN CRNRECOBJD det WITH (NOLOCK) ON det.CRNRECOBJC = rec.OID
  JOIN CRNCONOBJ  con WITH (NOLOCK) ON con.OID = det.CRNCONOBJ
  JOIN CRNCXC     cxc WITH (NOLOCK) ON cxc.OID = rec.CRNCXC
  LEFT JOIN GENDETCON gde WITH (NOLOCK) ON gde.OID = cxc.GENDETCON                    -- [CAMBIO 3]
  LEFT JOIN GENCONTRA gco WITH (NOLOCK) ON gco.OID = gde.GENCONTRA1                   -- [CAMBIO 3]
  LEFT JOIN SLNSERPRO ser WITH (NOLOCK) ON ser.OID = det.SLNSERPRO
 WHERE doc.CDTIPDOC = 1 AND rec.CROESTADO = 1 AND con.CCOTIPCON = 0
   AND COALESCE(rec.CROESTCXC, -1) <> 0                                                -- [CAMBIO 2]
   AND rec.CROFECOBJ >= @d1 AND rec.CROFECOBJ < @d2
   AND (@eps = 0 OR COALESCE(cxc.GENTERCER, gco.GENTERCER1) = @eps);                  -- [CAMBIO 3]
CREATE CLUSTERED INDEX ix_g0 ON #g0 (det_oid);

-- [CAMBIO 1] Se eliminan la tabla #g y la consulta 1.2 ("Glosas repetidas excluidas").


/* -----------------------------------------------------------------------------------------------------
   1.3 Respuesta: última respuesta confirmada de cada renglón glosado
       Respuesta = CRNTRAOBJC/CRNTRAOBJD confirmada (CROESTADO = 1); CRNTRAOBJD.CRNRECOBJD apunta al renglón.
       CTDVALOBJ = valor que la IPS ACEPTA. En #gr el valor aceptado se acota entre 0 y el valor glosado.
       [CAMBIO 1] La respuesta se busca en el propio renglón (det_oid), ya no en sus copias (det_keep).
   ----------------------------------------------------------------------------------------------------- */
IF OBJECT_ID('tempdb..#r') IS NOT NULL DROP TABLE #r;
SELECT x.det_oid, x.aceptado, x.fecha_resp, x.cod_resp
  INTO #r
  FROM (SELECT g0.det_oid AS det_oid, td.CTDVALOBJ AS aceptado, CAST(dr.CDFECDOC AS date) AS fecha_resp,  -- [CAMBIO 1]
               cr.CCOCODIGO AS cod_resp,
               ROW_NUMBER() OVER (PARTITION BY g0.det_oid ORDER BY dr.CDFECDOC DESC, tc.OID DESC) AS rn  -- [CAMBIO 1]
          FROM CRNTRAOBJD td WITH (NOLOCK)
          JOIN #g0 g0 ON g0.det_oid = td.CRNRECOBJD
          JOIN CRNTRAOBJC tc WITH (NOLOCK) ON tc.OID = td.CRNTRAOBJC
          JOIN CRNDOCUME  dr WITH (NOLOCK) ON dr.OID = tc.OID
          LEFT JOIN CRNCONOBJ cr WITH (NOLOCK) ON cr.OID = td.CRNCONOBJ
         WHERE tc.CROESTADO = 1) x
 WHERE x.rn = 1;
CREATE CLUSTERED INDEX ix_r ON #r (det_oid);

-- #gr: cada glosa con su respuesta (si la tiene). Las consultas 1.4 a 1.13 leen de aquí, sin cambios.
IF OBJECT_ID('tempdb..#gr') IS NOT NULL DROP TABLE #gr;
SELECT g.*, r.fecha_resp, r.cod_resp,
       CASE WHEN r.det_oid IS NULL THEN 0 ELSE 1 END AS respondida,
       CASE WHEN r.aceptado IS NULL THEN 0
            WHEN r.aceptado > g.valor THEN g.valor
            WHEN r.aceptado < 0 THEN 0
            ELSE r.aceptado END AS aceptado
  INTO #gr
  FROM #g0 g                                                                           -- [CAMBIO 1] antes #g
  LEFT JOIN #r r ON r.det_oid = g.det_oid;


/* ... 1.4 a 1.13 iguales al archivo original ... */


/* 1.14 Limpieza  [CAMBIO 1] ya no existe #g */
DROP TABLE #gr; DROP TABLE #r; DROP TABLE #g0;
GO
