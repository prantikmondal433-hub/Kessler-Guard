"""Tests for backend/screening/data_loader.py — fully offline."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Ensure imports resolve regardless of how pytest is invoked
# ---------------------------------------------------------------------------
import sys
sys.path.insert(0, str(Path(__file__).parents[3]))  # repo root -> backend visible

from backend.screening.data_loader import (
    CACHE_PATH,
    SNAPSHOT_PATH,
    CatalogEntry,
    _cache_is_fresh,
    _parse_entries,
    load_catalog,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture()
def tiny_gp_list():
    """Minimal GP JSON list that covers ISS (NORAD 25544) and one debris object."""
    return [
        {
            "OBJECT_NAME": "ISS (ZARYA)",
            "NORAD_CAT_ID": 25544,
            "EPOCH": "2024-06-01T00:00:00.000000",
            "MEAN_MOTION": 15.49560748,
            "ECCENTRICITY": 0.0002174,
            "INCLINATION": 51.6416,
            "RA_OF_ASC_NODE": 247.4627,
            "ARG_OF_PERICENTER": 130.5360,
            "MEAN_ANOMALY": 325.0288,
            "BSTAR": 0.0003149,
            "MEAN_MOTION_DOT": 0.00022136,
            "MEAN_MOTION_DDOT": 0,
            "EPHEMERIS_TYPE": 0,
            "CLASSIFICATION_TYPE": "U",
            "ELEMENT_SET_NO": 999,
            "REV_AT_EPOCH": 44893,
        },
        {
            # Intentionally broken entry — should be silently skipped
            "OBJECT_NAME": "BAD OBJECT",
            "NORAD_CAT_ID": 99999,
            "EPOCH": "not-a-date",
            "MEAN_MOTION": 0,
            "ECCENTRICITY": 0,
            "INCLINATION": 0,
            "RA_OF_ASC_NODE": 0,
            "ARG_OF_PERICENTER": 0,
            "MEAN_ANOMALY": 0,
            "BSTAR": 0,
            "MEAN_MOTION_DOT": 0,
            "MEAN_MOTION_DDOT": 0,
            "EPHEMERIS_TYPE": 0,
            "CLASSIFICATION_TYPE": "U",
            "ELEMENT_SET_NO": 999,
            "REV_AT_EPOCH": 0,
        },
    ]


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------
class TestParseEntries:
    def test_good_entry_returned(self, tiny_gp_list):
        entries = _parse_entries(tiny_gp_list)
        norads = {e.norad for e in entries}
        assert 25544 in norads, "ISS should be in the parsed catalog"

    def test_bad_entry_dropped(self, tiny_gp_list):
        entries = _parse_entries(tiny_gp_list)
        norads = {e.norad for e in entries}
        assert 99999 not in norads, "Broken entry should be silently dropped"

    def test_returns_catalog_entries(self, tiny_gp_list):
        entries = _parse_entries(tiny_gp_list)
        for e in entries:
            assert isinstance(e, CatalogEntry)
            assert isinstance(e.norad, int)
            assert isinstance(e.name, str)
            # satrec must be callable with sgp4
            from sgp4.api import jday
            jd, fr = jday(2024, 6, 1, 12, 0, 0)
            err, pos, vel = e.satrec.sgp4(jd, fr)
            assert err == 0, f"SGP4 error code {err} for NORAD {e.norad}"
            # Position must be a reasonable Earth orbit: ~6371 to ~50000 km radius
            import math
            r = math.sqrt(sum(x**2 for x in pos))
            assert 5000 < r < 50000, f"Unexpected orbital radius {r:.0f} km"


class TestCacheIsFresh:
    def test_missing_cache_is_not_fresh(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            "backend.screening.data_loader.CACHE_PATH",
            tmp_path / "nonexistent.json",
        )
        assert not _cache_is_fresh()

    def test_old_cache_is_not_fresh(self, tmp_path, monkeypatch):
        old_cache = tmp_path / "tle_cache.json"
        old_cache.write_text("[]")
        # Backdate mtime by 7 hours
        old_mtime = time.time() - 7 * 3600
        import os
        os.utime(old_cache, (old_mtime, old_mtime))
        monkeypatch.setattr("backend.screening.data_loader.CACHE_PATH", old_cache)
        assert not _cache_is_fresh()

    def test_fresh_cache_is_fresh(self, tmp_path, monkeypatch):
        fresh_cache = tmp_path / "tle_cache.json"
        fresh_cache.write_text("[]")
        monkeypatch.setattr("backend.screening.data_loader.CACHE_PATH", fresh_cache)
        assert _cache_is_fresh()


class TestLoadCatalog:
    """These tests are fully offline — they always use the committed snapshot."""

    def test_loads_offline_snapshot_when_no_cache(self, tmp_path, monkeypatch):
        """Force snapshot path; ensure load_catalog works with no network."""
        missing_cache = tmp_path / "tle_cache.json"
        monkeypatch.setattr("backend.screening.data_loader.CACHE_PATH", missing_cache)
        # SNAPSHOT_PATH points to the real committed snapshot
        entries = load_catalog()
        assert len(entries) > 100, "Snapshot should contain many satellites"

    def test_snapshot_contains_iss(self, tmp_path, monkeypatch):
        missing_cache = tmp_path / "tle_cache.json"
        monkeypatch.setattr("backend.screening.data_loader.CACHE_PATH", missing_cache)
        entries = load_catalog()
        norads = {e.norad for e in entries}
        assert 25544 in norads, "ISS (NORAD 25544) must be in the snapshot"

    def test_all_entries_have_satrec(self, tmp_path, monkeypatch):
        missing_cache = tmp_path / "tle_cache.json"
        monkeypatch.setattr("backend.screening.data_loader.CACHE_PATH", missing_cache)
        entries = load_catalog()
        for e in entries:
            assert e.satrec is not None

    def test_uses_fresh_cache_when_available(self, tmp_path, monkeypatch):
        """Write a tiny valid cache; load_catalog must use it without touching snapshot."""
        gp_list = [
            {
                "OBJECT_NAME": "CACHED SAT",
                "NORAD_CAT_ID": 11111,
                "EPOCH": "2024-06-01T00:00:00.000000",
                "MEAN_MOTION": 15.49560748,
                "ECCENTRICITY": 0.0002174,
                "INCLINATION": 51.6416,
                "RA_OF_ASC_NODE": 247.4627,
                "ARG_OF_PERICENTER": 130.5360,
                "MEAN_ANOMALY": 325.0288,
                "BSTAR": 0.0003149,
                "MEAN_MOTION_DOT": 0.00022136,
                "MEAN_MOTION_DDOT": 0,
                "EPHEMERIS_TYPE": 0,
                "CLASSIFICATION_TYPE": "U",
                "ELEMENT_SET_NO": 999,
                "REV_AT_EPOCH": 1,
            }
        ]
        fresh_cache = tmp_path / "tle_cache.json"
        fresh_cache.write_text(json.dumps(gp_list))
        monkeypatch.setattr("backend.screening.data_loader.CACHE_PATH", fresh_cache)
        entries = load_catalog()
        assert len(entries) == 1
        assert entries[0].norad == 11111
        assert entries[0].name == "CACHED SAT"
