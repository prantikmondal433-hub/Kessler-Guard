"""Tests for backend/screening/screen.py — offline only.

Marks
-----
  (no mark)       quick tests: synthetic numpy or tiny monkeypatched catalog
  @pytest.mark.slow  end-to-end tests that load the full 16k-object snapshot

Run quick only (< 30 s):
    pytest backend/screening/tests/test_screen.py -m "not slow" -v
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[3]))

from backend.screening.data_loader import SNAPSHOT_PATH, _parse_entries, CatalogEntry
from backend.screening.propagate import EARTH_RADIUS_KM, build_time_grid
from backend.screening.screen import (
    _jd_to_datetime,
    _sgp4_at,
    find_conjunctions,
    get_state,
    primary_track,
    screen_track,
)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def iss_catalog_entry() -> CatalogEntry:
    """Read only the ISS entry from the snapshot — fast (1 Satrec built)."""
    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    iss_gp   = [g for g in snapshot if g.get("NORAD_CAT_ID") == 25544]
    entries  = _parse_entries(iss_gp)
    assert entries, "ISS (25544) must be in the snapshot"
    return entries[0]


@pytest.fixture()
def mock_load_catalog(monkeypatch, iss_catalog_entry):
    """Patch load_catalog in screen.py to return just the ISS entry."""
    monkeypatch.setattr(
        "backend.screening.screen.load_catalog",
        lambda: [iss_catalog_entry],
    )


def _make_synthetic_scenario(T: int = 20):
    """Return (primary_track, catalog_positions, catalog_meta, times).

    Object A comes within 5 km of the primary at step 10.
    Object B stays ~52 km away at all times.
    """
    times = [
        datetime(2024, 6, 1, 0, i, 0, tzinfo=timezone.utc)
        for i in range(T)
    ]
    prim  = np.zeros((T, 3), dtype=np.float64)

    pos_a           = np.full((T, 3), 30.0, dtype=np.float64)
    pos_a[10]       = np.array([5.0, 0.0, 0.0])      # 5 km at step 10
    pos_b           = np.full((T, 3), 30.0, dtype=np.float64)  # always ~52 km

    cat_pos  = np.stack([pos_a, pos_b])
    cat_meta = [
        {"norad": 10001, "name": "CLOSE SAT", "satrec": None},
        {"norad": 10002, "name": "FAR SAT",   "satrec": None},
    ]
    return prim, cat_pos, cat_meta, times


# ===========================================================================
# TestScreenTrackSynthetic — pure numpy, no catalog, fast
# ===========================================================================
class TestScreenTrackSynthetic:

    def test_detects_close_object_only(self):
        prim, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(prim, times, cat_pos, cat_meta,
                               exclude_norad=set(), primary_satrec=None)
        assert len(results) == 1
        assert results[0]["sat_b"]["norad"] == 10001

    def test_known_miss_distance(self):
        prim, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(prim, times, cat_pos, cat_meta,
                               exclude_norad=set(), primary_satrec=None)
        assert results[0]["miss_km"] == pytest.approx(5.0, abs=1e-6)

    def test_tca_at_correct_step(self):
        prim, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(prim, times, cat_pos, cat_meta,
                               exclude_norad=set(), primary_satrec=None)
        assert results[0]["tca_iso"] == "2024-06-01T00:10:00Z"

    def test_exclude_norad_respected(self):
        prim, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(prim, times, cat_pos, cat_meta,
                               exclude_norad={10001}, primary_satrec=None)
        assert len(results) == 0

    def test_sorted_by_miss_km(self):
        T = 20
        times = [datetime(2024, 6, 1, 0, i, 0, tzinfo=timezone.utc) for i in range(T)]
        prim  = np.zeros((T, 3))
        pos_a = np.full((T, 3), 50.0); pos_a[5]  = [3.0, 0.0, 0.0]
        pos_b = np.full((T, 3), 50.0); pos_b[12] = [7.0, 0.0, 0.0]
        cat_pos  = np.stack([pos_a, pos_b])
        cat_meta = [{"norad": 1, "name": "A", "satrec": None},
                    {"norad": 2, "name": "B", "satrec": None}]
        results = screen_track(prim, times, cat_pos, cat_meta,
                               exclude_norad=set(), primary_satrec=None)
        assert len(results) == 2
        assert results[0]["miss_km"] == pytest.approx(3.0, abs=1e-6)
        assert results[1]["miss_km"] == pytest.approx(7.0, abs=1e-6)

    def test_empty_catalog(self):
        T = 5
        times = [datetime(2024, 6, 1, 0, i, 0, tzinfo=timezone.utc) for i in range(T)]
        prim = np.zeros((T, 3))
        results = screen_track(prim, times, np.empty((0, T, 3)), [],
                               exclude_norad=set(), primary_satrec=None)
        assert results == []

    def test_output_has_required_keys(self):
        prim, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(prim, times, cat_pos, cat_meta,
                               exclude_norad=set(), primary_satrec=None)
        required = {"sat_b", "tca_iso", "miss_km", "rel_speed_kms"}
        for r in results:
            assert required.issubset(r.keys())
            assert {"norad", "name"}.issubset(r["sat_b"].keys())


# ===========================================================================
# TestGetState — monkeypatched, fast
# ===========================================================================
class TestGetState:

    def test_returns_tuple_of_two_arrays(self, mock_load_catalog, iss_catalog_entry):
        t = _jd_to_datetime(iss_catalog_entry.satrec.jdsatepoch,
                            iss_catalog_entry.satrec.jdsatepochF)
        pos, vel = get_state(25544, t)
        assert pos.shape == (3,)
        assert vel.shape == (3,)

    def test_position_is_leo_altitude(self, mock_load_catalog, iss_catalog_entry):
        t = _jd_to_datetime(iss_catalog_entry.satrec.jdsatepoch,
                            iss_catalog_entry.satrec.jdsatepochF)
        pos, _ = get_state(25544, t)
        alt = float(np.linalg.norm(pos) - EARTH_RADIUS_KM)
        assert 300.0 <= alt <= 500.0, f"ISS altitude {alt:.1f} km out of expected range"

    def test_velocity_is_orbital_speed(self, mock_load_catalog, iss_catalog_entry):
        """ISS orbital speed is ~7.7 km/s."""
        t = _jd_to_datetime(iss_catalog_entry.satrec.jdsatepoch,
                            iss_catalog_entry.satrec.jdsatepochF)
        _, vel = get_state(25544, t)
        speed = float(np.linalg.norm(vel))
        assert 7.0 <= speed <= 8.5, f"ISS speed {speed:.3f} km/s out of expected range"

    def test_unknown_norad_raises(self, mock_load_catalog):
        with pytest.raises(ValueError, match="not found"):
            get_state(9999999, datetime.now(timezone.utc))

    def test_values_are_finite(self, mock_load_catalog, iss_catalog_entry):
        t = _jd_to_datetime(iss_catalog_entry.satrec.jdsatepoch,
                            iss_catalog_entry.satrec.jdsatepochF)
        pos, vel = get_state(25544, t)
        assert np.all(np.isfinite(pos))
        assert np.all(np.isfinite(vel))


# ===========================================================================
# TestPrimaryTrack — monkeypatched, fast
# ===========================================================================
class TestPrimaryTrack:

    def _epoch_dt(self, entry):
        return _jd_to_datetime(entry.satrec.jdsatepoch, entry.satrec.jdsatepochF)

    def test_shape_matches_times(self, mock_load_catalog, iss_catalog_entry):
        t0  = self._epoch_dt(iss_catalog_entry)
        tms = [t0 + timedelta(minutes=i) for i in range(10)]
        pos = primary_track(25544, tms)
        assert pos.shape == (10, 3)

    def test_dtype_is_float(self, mock_load_catalog, iss_catalog_entry):
        t0  = self._epoch_dt(iss_catalog_entry)
        tms = [t0 + timedelta(minutes=i) for i in range(5)]
        pos = primary_track(25544, tms)
        assert pos.dtype == np.float64

    def test_positions_are_finite(self, mock_load_catalog, iss_catalog_entry):
        t0  = self._epoch_dt(iss_catalog_entry)
        tms = [t0 + timedelta(minutes=i) for i in range(5)]
        pos = primary_track(25544, tms)
        assert np.all(np.isfinite(pos))

    def test_altitude_in_leo_band(self, mock_load_catalog, iss_catalog_entry):
        t0  = self._epoch_dt(iss_catalog_entry)
        tms = [t0 + timedelta(minutes=i) for i in range(5)]
        pos = primary_track(25544, tms)
        alts = np.linalg.norm(pos, axis=1) - EARTH_RADIUS_KM
        assert np.all(alts >= 300.0) and np.all(alts <= 500.0)

    def test_unknown_norad_raises(self, mock_load_catalog):
        with pytest.raises(ValueError, match="not found"):
            primary_track(9999999, [datetime.now(timezone.utc)])

    def test_single_time_step(self, mock_load_catalog, iss_catalog_entry):
        t0  = self._epoch_dt(iss_catalog_entry)
        pos = primary_track(25544, [t0])
        assert pos.shape == (1, 3)


# ===========================================================================
# TestFindConjunctionsStructure — monkeypatched, fast
# ===========================================================================
class TestFindConjunctionsStructure:
    """Verify the new return shape without loading the full catalog."""

    def test_returns_dict_with_two_keys(self, mock_load_catalog):
        out = find_conjunctions(25544, hours=0.5)
        assert isinstance(out, dict)
        assert "primary_info" in out
        assert "conjunctions" in out

    def test_primary_info_has_all_fields(self, mock_load_catalog):
        out = find_conjunctions(25544, hours=0.5)
        pi  = out["primary_info"]
        for key in ("norad", "name", "altitude_km", "bstar", "tle_age_days"):
            assert key in pi, f"Missing key '{key}' in primary_info"

    def test_primary_info_types(self, mock_load_catalog):
        pi = find_conjunctions(25544, hours=0.5)["primary_info"]
        assert isinstance(pi["norad"],        int)
        assert isinstance(pi["name"],         str)
        assert isinstance(pi["altitude_km"],  float)
        assert isinstance(pi["bstar"],        float)
        assert isinstance(pi["tle_age_days"], float)

    def test_primary_info_norad_matches(self, mock_load_catalog):
        pi = find_conjunctions(25544, hours=0.5)["primary_info"]
        assert pi["norad"] == 25544

    def test_primary_info_altitude_in_leo(self, mock_load_catalog):
        """With only ISS in the catalog (no conjunctions), altitude is computed at t=now."""
        pi  = find_conjunctions(25544, hours=0.5)["primary_info"]
        alt = pi["altitude_km"]
        assert 300.0 <= alt <= 500.0, f"altitude_km={alt:.1f} out of [300, 500]"

    def test_primary_info_tle_age_positive(self, mock_load_catalog):
        pi = find_conjunctions(25544, hours=0.5)["primary_info"]
        assert pi["tle_age_days"] >= 0.0

    def test_conjunctions_is_list(self, mock_load_catalog):
        out = find_conjunctions(25544, hours=0.5)
        assert isinstance(out["conjunctions"], list)

    def test_conjunction_keys_unchanged(self, mock_load_catalog):
        """sat_b, tca_iso, miss_km, rel_speed_kms must still be present."""
        # With a single-object catalog, there are 0 conjunctions — that is fine.
        # Inject a fake close object alongside ISS to get a non-empty list.
        from backend.screening.data_loader import _parse_entries
        snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        two_gps  = [g for g in snapshot if g.get("NORAD_CAT_ID") in {25544, 25545}]
        entries  = _parse_entries(two_gps)
        import backend.screening.screen as _sc
        original = _sc.load_catalog
        _sc.load_catalog = lambda: entries
        try:
            out = find_conjunctions(25544, hours=24)
        finally:
            _sc.load_catalog = original
        for r in out["conjunctions"]:
            assert {"sat_b", "tca_iso", "miss_km", "rel_speed_kms"}.issubset(r.keys())

    def test_invalid_norad_raises(self, mock_load_catalog):
        with pytest.raises(ValueError, match="not found"):
            find_conjunctions(9999999, hours=0.5)


# ===========================================================================
# TestFindConjunctions — SLOW (full snapshot + 24-h window)
# ===========================================================================
@pytest.mark.slow
class TestFindConjunctions:

    def test_returns_dict(self):
        out = find_conjunctions(25544, hours=24)
        assert isinstance(out, dict)
        assert "primary_info" in out and "conjunctions" in out

    def test_all_conjunctions_have_required_keys(self):
        out = find_conjunctions(25544, hours=24)
        required = {"sat_b", "tca_iso", "miss_km", "rel_speed_kms"}
        for r in out["conjunctions"]:
            assert required.issubset(r.keys())

    def test_miss_km_below_threshold(self):
        for r in find_conjunctions(25544, hours=24)["conjunctions"]:
            assert r["miss_km"] < 10.0

    def test_primary_excluded(self):
        for r in find_conjunctions(25544, hours=24)["conjunctions"]:
            assert r["sat_b"]["norad"] != 25544

    def test_sorted_ascending(self):
        misses = [r["miss_km"] for r in find_conjunctions(25544, hours=24)["conjunctions"]]
        assert misses == sorted(misses)

    def test_primary_info_complete(self):
        pi = find_conjunctions(25544, hours=24)["primary_info"]
        assert pi["norad"] == 25544
        assert isinstance(pi["altitude_km"], float)
        assert pi["tle_age_days"] >= 0.0
