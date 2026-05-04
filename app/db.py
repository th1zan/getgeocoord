"""
db.py
Opérations SQLite pour la persistance adresse ↔ coordonnées.
Une seule entrée par adresse (label) : INSERT ou REPLACE.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = str(Path(os.environ.get("DB_PATH", "/data/geocoord.db")).resolve())

DDL = """
CREATE TABLE IF NOT EXISTS locations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    label      TEXT    NOT NULL UNIQUE,
    detail     TEXT,
    x_lv95     REAL    NOT NULL,
    y_lv95     REAL    NOT NULL,
    lon        REAL    NOT NULL,
    lat        REAL    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""


@contextmanager
def _conn():
    """Gestionnaire de connexion SQLite (commit / rollback automatique)."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    """Crée la table si elle n'existe pas encore."""
    with _conn() as con:
        con.executescript(DDL)


def upsert_location(
    label: str,
    detail: str,
    x_lv95: float,
    y_lv95: float,
    lon: float,
    lat: float,
) -> int:
    """
    Insère ou met à jour une localisation (clé unique : label).

    Retourne l'id de la ligne insérée/mise à jour.
    """
    now = datetime.now(timezone.utc).isoformat()
    sql = """
        INSERT INTO locations (label, detail, x_lv95, y_lv95, lon, lat, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(label) DO UPDATE SET
            detail     = excluded.detail,
            x_lv95     = excluded.x_lv95,
            y_lv95     = excluded.y_lv95,
            lon        = excluded.lon,
            lat        = excluded.lat,
            updated_at = excluded.updated_at
    """
    with _conn() as con:
        cur = con.execute(sql, (label, detail, x_lv95, y_lv95, lon, lat, now, now))
        # lastrowid vaut 0 lors d'un ON CONFLICT ... DO UPDATE — récupérer l'id réel
        row_id = cur.lastrowid
        if not row_id:
            row_id = con.execute(
                "SELECT id FROM locations WHERE label = ?", (label,)
            ).fetchone()["id"]
        return row_id


def get_all_locations() -> list[dict]:
    """Retourne toutes les localisations triées par updated_at DESC."""
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM locations ORDER BY updated_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_location_by_id(location_id: int) -> dict | None:
    """Retourne une localisation par son id, ou None si introuvable."""
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM locations WHERE id = ?", (location_id,)
        ).fetchone()
    return dict(row) if row else None


def update_coordinates(
    location_id: int,
    x_lv95: float,
    y_lv95: float,
    lon: float,
    lat: float,
) -> bool:
    """
    Met à jour les coordonnées d'une localisation existante.

    Retourne True si une ligne a été modifiée, False sinon.
    """
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as con:
        cur = con.execute(
            """
            UPDATE locations
            SET x_lv95 = ?, y_lv95 = ?, lon = ?, lat = ?, updated_at = ?
            WHERE id = ?
            """,
            (x_lv95, y_lv95, lon, lat, now, location_id),
        )
    return cur.rowcount > 0


def delete_location(location_id: int) -> bool:
    """Supprime une localisation. Retourne True si supprimée."""
    with _conn() as con:
        cur = con.execute("DELETE FROM locations WHERE id = ?", (location_id,))
    return cur.rowcount > 0
