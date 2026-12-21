"""Repositorio SQLite local para Planes de Accion y Compromisos (Punto 10)."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

VALID_ESTADOS_COMPROMISO = ("PENDIENTE", "EN_PROGRESO", "CUMPLIDO", "VENCIDO")
DEFAULT_COMPROMISOS_DB = (
    Path(__file__).resolve().parents[2] / "data" / "glosaap_compromisos.db"
)


class CompromisosStore:
    """Almacen local SQLite para compromisos de prevencion de glosas."""

    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_COMPROMISOS_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS compromisos_glosas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    causal TEXT NOT NULL,
                    centro_costo TEXT NOT NULL,
                    responsable TEXT NOT NULL,
                    fecha_limite TEXT NOT NULL,
                    estado TEXT NOT NULL DEFAULT 'PENDIENTE',
                    observacion TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "causal": str(row["causal"]),
            "centro_costo": str(row["centro_costo"]),
            "responsable": str(row["responsable"]),
            "fecha_limite": str(row["fecha_limite"]),
            "estado": str(row["estado"]),
            "observacion": str(row["observacion"] or ""),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
        }

    def list_compromisos(self, estado: str | None = None) -> list[dict[str, Any]]:
        norm_estado = str(estado or "").strip().upper()
        with self._connect() as conn:
            if norm_estado and norm_estado in VALID_ESTADOS_COMPROMISO:
                rows = conn.execute(
                    "SELECT * FROM compromisos_glosas WHERE estado = ? ORDER BY fecha_limite ASC, id DESC",
                    (norm_estado,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM compromisos_glosas ORDER BY fecha_limite ASC, id DESC"
                ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def create_compromiso(
        self,
        causal: str,
        centro_costo: str,
        responsable: str,
        fecha_limite: str,
        estado: str = "PENDIENTE",
        observacion: str = "",
    ) -> dict[str, Any]:
        c_val = str(causal or "").strip()
        cc_val = str(centro_costo or "").strip()
        resp_val = str(responsable or "").strip()
        f_val = str(fecha_limite or "").strip()[:10]
        est_val = str(estado or "PENDIENTE").strip().upper()
        if est_val not in VALID_ESTADOS_COMPROMISO:
            est_val = "PENDIENTE"
        if not c_val or not cc_val or not resp_val or not f_val:
            raise ValueError("causal, centro_costo, responsable y fecha_limite son obligatorios.")

        now_iso = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO compromisos_glosas
                    (causal, centro_costo, responsable, fecha_limite, estado, observacion, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (c_val, cc_val, resp_val, f_val, est_val, str(observacion or "").strip(), now_iso, now_iso),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM compromisos_glosas WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return self._row_to_dict(row)

    def update_compromiso(
        self,
        compromiso_id: int,
        estado: str | None = None,
        responsable: str | None = None,
        fecha_limite: str | None = None,
        observacion: str | None = None,
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM compromisos_glosas WHERE id = ?",
                (int(compromiso_id),),
            ).fetchone()
            if existing is None:
                return None

            new_est = str(estado).strip().upper() if estado is not None else str(existing["estado"])
            if new_est not in VALID_ESTADOS_COMPROMISO:
                new_est = str(existing["estado"])
            new_resp = str(responsable).strip() if responsable is not None else str(existing["responsable"])
            new_fecha = str(fecha_limite).strip()[:10] if fecha_limite is not None else str(existing["fecha_limite"])
            new_obs = str(observacion).strip() if observacion is not None else str(existing["observacion"])
            now_iso = datetime.now().isoformat(timespec="seconds")

            conn.execute(
                """
                UPDATE compromisos_glosas
                SET estado = ?, responsable = ?, fecha_limite = ?, observacion = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_est, new_resp, new_fecha, new_obs, now_iso, int(compromiso_id)),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM compromisos_glosas WHERE id = ?",
                (int(compromiso_id),),
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def delete_compromiso(self, compromiso_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM compromisos_glosas WHERE id = ?",
                (int(compromiso_id),),
            )
            conn.commit()
            return cur.rowcount > 0
