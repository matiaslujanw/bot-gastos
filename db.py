"""Acceso a la base de datos SQLite donde se guardan los gastos."""
import sqlite3
from datetime import datetime
from contextlib import contextmanager

from config import DB_PATH


@contextmanager
def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Crea la tabla de gastos si no existe."""
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS gastos (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha       TEXT    NOT NULL,
                monto       REAL    NOT NULL,
                rubro       TEXT    NOT NULL,
                descripcion TEXT,
                texto_orig  TEXT,
                user_id     INTEGER
            )
            """
        )


def agregar_gasto(monto, rubro, descripcion, texto_orig, user_id):
    """Inserta un gasto y devuelve su id."""
    with _conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO gastos (fecha, monto, rubro, descripcion, texto_orig, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (datetime.now().isoformat(), monto, rubro, descripcion, texto_orig, user_id),
        )
        return cur.lastrowid


def borrar_gasto(gasto_id, user_id):
    """Borra un gasto por id. Devuelve True si borró algo."""
    with _conn() as conn:
        cur = conn.execute(
            "DELETE FROM gastos WHERE id = ? AND user_id = ?", (gasto_id, user_id)
        )
        return cur.rowcount > 0


def total_rango(desde, hasta, user_id):
    """Total gastado entre desde (inclusive) y hasta (exclusive), en ISO."""
    with _conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(monto), 0) AS total FROM gastos "
            "WHERE fecha >= ? AND fecha < ? AND user_id = ?",
            (desde, hasta, user_id),
        ).fetchone()
        return row["total"]


def total_por_rubro_rango(desde, hasta, user_id):
    """Lista de (rubro, total) en el rango, ordenada de mayor a menor."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT rubro, SUM(monto) AS total FROM gastos "
            "WHERE fecha >= ? AND fecha < ? AND user_id = ? "
            "GROUP BY rubro ORDER BY total DESC",
            (desde, hasta, user_id),
        ).fetchall()
        return [(r["rubro"], r["total"]) for r in rows]


def total_de_rubro_rango(rubro, desde, hasta, user_id):
    with _conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(monto), 0) AS total FROM gastos "
            "WHERE fecha >= ? AND fecha < ? AND user_id = ? AND rubro = ?",
            (desde, hasta, user_id, rubro),
        ).fetchone()
        return row["total"]


def ultimos_gastos(user_id, limite=10):
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, fecha, monto, rubro, descripcion FROM gastos "
            "WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limite),
        ).fetchall()
        return [dict(r) for r in rows]


def rubros_existentes(user_id):
    """Devuelve los rubros que el usuario ya usó, del más al menos frecuente."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT rubro FROM gastos WHERE user_id = ? "
            "GROUP BY rubro ORDER BY COUNT(*) DESC",
            (user_id,),
        ).fetchall()
        return [r["rubro"] for r in rows]
