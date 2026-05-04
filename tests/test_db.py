"""
tests/test_db.py
Tests unitaires pour db.py — utilise une DB SQLite en mémoire.
"""

import os
import sys

import pytest


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    """Redirige DB_PATH vers un fichier temporaire pour chaque test."""
    db_file = str(tmp_path / "test.db")
    monkeypatch.setenv("DB_PATH", db_file)
    # Recharge le module db avec la nouvelle variable d'environnement
    import importlib
    import db as db_module
    db_module.DB_PATH = db_file
    db_module.init_db()
    yield db_module


# ---------------------------------------------------------------------------
# init_db
# ---------------------------------------------------------------------------

class TestInitDb:
    def test_creates_table(self, tmp_db):
        """La table locations doit exister après init_db."""
        import sqlite3
        con = sqlite3.connect(tmp_db.DB_PATH)
        tables = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='locations'"
        ).fetchall()
        con.close()
        assert len(tables) == 1

    def test_idempotent(self, tmp_db):
        """Appeler init_db plusieurs fois ne doit pas lever d'exception."""
        tmp_db.init_db()
        tmp_db.init_db()


# ---------------------------------------------------------------------------
# upsert_location
# ---------------------------------------------------------------------------

class TestUpsertLocation:
    def test_insert_returns_id(self, tmp_db):
        loc_id = tmp_db.upsert_location(
            "Bahnhofstrasse 1 Zürich", "detail", 2_683_471, 1_247_502, 8.539866, 47.376887
        )
        assert isinstance(loc_id, int)
        assert loc_id > 0

    def test_insert_persists(self, tmp_db):
        tmp_db.upsert_location(
            "Bahnhofstrasse 1 Zürich", "detail", 2_683_471, 1_247_502, 8.539866, 47.376887
        )
        locs = tmp_db.get_all_locations()
        assert len(locs) == 1
        assert locs[0]["label"] == "Bahnhofstrasse 1 Zürich"

    def test_upsert_updates_existing(self, tmp_db):
        tmp_db.upsert_location(
            "Test Adresse", "old detail", 2_600_000, 1_200_000, 7.0, 46.0
        )
        tmp_db.upsert_location(
            "Test Adresse", "new detail", 2_700_000, 1_300_000, 8.0, 47.0
        )
        locs = tmp_db.get_all_locations()
        assert len(locs) == 1
        assert locs[0]["detail"] == "new detail"
        assert locs[0]["x_lv95"] == 2_700_000

    def test_upsert_returns_nonzero_id_on_update(self, tmp_db):
        """lastrowid doit être > 0 même lors d'un ON CONFLICT DO UPDATE."""
        tmp_db.upsert_location("Addr", "d", 1, 1, 1.0, 1.0)
        loc_id = tmp_db.upsert_location("Addr", "d2", 2, 2, 2.0, 2.0)
        assert isinstance(loc_id, int)
        assert loc_id > 0

    def test_multiple_distinct_labels(self, tmp_db):
        tmp_db.upsert_location("Adresse A", "d", 1, 1, 1.0, 1.0)
        tmp_db.upsert_location("Adresse B", "d", 2, 2, 2.0, 2.0)
        locs = tmp_db.get_all_locations()
        assert len(locs) == 2


# ---------------------------------------------------------------------------
# get_all_locations
# ---------------------------------------------------------------------------

class TestGetAllLocations:
    def test_empty_db_returns_empty_list(self, tmp_db):
        assert tmp_db.get_all_locations() == []

    def test_returns_list_of_dicts(self, tmp_db):
        tmp_db.upsert_location("X", "d", 1, 1, 1.0, 1.0)
        locs = tmp_db.get_all_locations()
        assert isinstance(locs, list)
        assert isinstance(locs[0], dict)


# ---------------------------------------------------------------------------
# get_location_by_id
# ---------------------------------------------------------------------------

class TestGetLocationById:
    def test_existing_id(self, tmp_db):
        loc_id = tmp_db.upsert_location("Z", "d", 1, 1, 1.0, 1.0)
        loc = tmp_db.get_location_by_id(loc_id)
        assert loc is not None
        assert loc["label"] == "Z"

    def test_nonexistent_id_returns_none(self, tmp_db):
        assert tmp_db.get_location_by_id(9999) is None


# ---------------------------------------------------------------------------
# update_coordinates
# ---------------------------------------------------------------------------

class TestUpdateCoordinates:
    def test_updates_values(self, tmp_db):
        loc_id = tmp_db.upsert_location("U", "d", 1, 1, 1.0, 1.0)
        result = tmp_db.update_coordinates(loc_id, 2_650_000, 1_220_000, 7.5, 46.5)
        assert result is True
        loc = tmp_db.get_location_by_id(loc_id)
        assert loc["x_lv95"] == 2_650_000
        assert loc["lat"] == 46.5

    def test_nonexistent_id_returns_false(self, tmp_db):
        result = tmp_db.update_coordinates(9999, 0, 0, 0.0, 0.0)
        assert result is False


# ---------------------------------------------------------------------------
# delete_location
# ---------------------------------------------------------------------------

class TestDeleteLocation:
    def test_deletes_existing(self, tmp_db):
        loc_id = tmp_db.upsert_location("Del", "d", 1, 1, 1.0, 1.0)
        assert tmp_db.delete_location(loc_id) is True
        assert tmp_db.get_location_by_id(loc_id) is None

    def test_delete_nonexistent_returns_false(self, tmp_db):
        assert tmp_db.delete_location(9999) is False
