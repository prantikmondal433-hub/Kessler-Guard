"""Tests for backend/screening/screen.py — offline only.

Synthetic pair
--------------
The core correctness test builds two fake tracks in numpy:
  - primary  : stationary at [0, 0, 0] for all T steps
  - object A : at [30, 30, 30] km most of the time, but at step 10
                passes through [5, 0, 0] km  →  5 km miss (< 10 km threshold)
  - object B : always at [30, 30, 30] km  →  ~52 km, never detected

No real TLEs are needed for this, so it runs offline instantly.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[3]))

from backend.screening.propagate import build_time_grid
from backend.screening.screen import (
    _refine_approach,
    find_conjunctions,
    screen_track,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _make_synthetic_scenario(T: int = 20):
    """Return (primary_track, catalog_positions, catalog_meta, times).

    Object A comes within 5 km of the primary at step 10.
    Object B stays ~52 km away at all times.
    """
    times = [
        datetime(2024, 6, 1, 0, i, 0, tzinfo=timezone.utc)
        for i in range(T)
    ]
    primary_track = np.zeros((T, 3), dtype=np.float64)

    pos_a = np.full((T, 3), 30.0, dtype=np.float64)   # ~52 km at all steps …
    pos_a[10] = np.array([5.0, 0.0, 0.0])              # … except step 10 → 5 km

    pos_b = np.full((T, 3), 30.0, dtype=np.float64)    # always ~52 km

    catalog_positions = np.stack([pos_a, pos_b])        # (2, T, 3)
    catalog_meta = [
        {"norad": 10001, "name": "CLOSE SAT", "satrec": None},
        {"norad": 10002, "name": "FAR SAT",   "satrec": None},
    ]
    return primary_track, catalog_positions, catalog_meta, times


# ---------------------------------------------------------------------------
# Tests: screen_track — synthetic
# ---------------------------------------------------------------------------
class TestScreenTrackSynthetic:

    def test_detects_close_object_only(self):
        """Only the object within 10 km should appear in results."""
        primary, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=cat_meta,
            exclude_norad=set(),
            primary_satrec=None,
            threshold_km=10.0,
        )
        assert len(results) == 1
        assert results[0]["sat_b"]["norad"] == 10001

    def test_known_miss_distance(self):
        """Coarse miss distance must be 5 km (the synthetic minimum)."""
        primary, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=cat_meta,
            exclude_norad=set(),
            primary_satrec=None,
            threshold_km=10.0,
        )
        assert results[0]["miss_km"] == pytest.approx(5.0, abs=1e-6)

    def test_tca_at_correct_step(self):
        """TCA ISO string must correspond to the step where A is 5 km away (step 10)."""
        primary, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=cat_meta,
            exclude_norad=set(),
            primary_satrec=None,
            threshold_km=10.0,
        )
        assert results[0]["tca_iso"] == "2024-06-01T00:10:00Z"

    def test_exclude_norad_respected(self):
        """exclude_norad must filter out the matching object."""
        primary, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=cat_meta,
            exclude_norad={10001},      # exclude the close object
            primary_satrec=None,
            threshold_km=10.0,
        )
        assert len(results) == 0

    def test_sorted_by_miss_km(self):
        """Results must be sorted ascending by miss_km."""
        T = 20
        times = [datetime(2024, 6, 1, 0, i, 0, tzinfo=timezone.utc) for i in range(T)]
        primary = np.zeros((T, 3))

        pos_a = np.full((T, 3), 50.0)
        pos_a[5] = [3.0, 0.0, 0.0]   # 3 km

        pos_b = np.full((T, 3), 50.0)
        pos_b[12] = [7.0, 0.0, 0.0]  # 7 km

        cat_pos = np.stack([pos_a, pos_b])
        cat_meta = [
            {"norad": 1, "name": "A", "satrec": None},
            {"norad": 2, "name": "B", "satrec": None},
        ]
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=cat_meta,
            exclude_norad=set(),
            primary_satrec=None,
            threshold_km=10.0,
        )
        assert len(results) == 2
        assert results[0]["miss_km"] <= results[1]["miss_km"]
        assert results[0]["miss_km"] == pytest.approx(3.0, abs=1e-6)
        assert results[1]["miss_km"] == pytest.approx(7.0, abs=1e-6)

    def test_empty_catalog(self):
        """An empty catalog should return an empty list without crashing."""
        T = 5
        times = [datetime(2024, 6, 1, 0, i, 0, tzinfo=timezone.utc) for i in range(T)]
        primary = np.zeros((T, 3))
        cat_pos = np.empty((0, T, 3))
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=[],
            exclude_norad=set(),
            primary_satrec=None,
            threshold_km=10.0,
        )
        assert results == []

    def test_output_has_required_keys(self):
        """Every result dict must contain the four keys MEMBER B depends on."""
        primary, cat_pos, cat_meta, times = _make_synthetic_scenario()
        results = screen_track(
            primary_track=primary,
            times=times,
            catalog_positions=cat_pos,
            catalog_meta=cat_meta,
            exclude_norad=set(),
            primary_satrec=None,
            threshold_km=10.0,
        )
        required = {"sat_b", "tca_iso", "miss_km", "rel_speed_kms"}
        for r in results:
            assert required.issubset(r.keys())
            assert {"norad", "name"}.issubset(r["sat_b"].keys())


# ---------------------------------------------------------------------------
# Tests: find_conjunctions — end-to-end offline
# ---------------------------------------------------------------------------
class TestFindConjunctions:
    """These tests use real sgp4 propagation over the committed snapshot.
    They may take 20-40 seconds for a 72-h window over the full catalog.
    """

    def test_returns_a_list(self):
        results = find_conjunctions(25544, hours=24)
        assert isinstance(results, list)

    def test_all_results_have_required_keys(self):
        results = find_conjunctions(25544, hours=24)
        required = {"sat_b", "tca_iso", "miss_km", "rel_speed_kms"}
        for r in results:
            assert required.issubset(r.keys()), f"Missing keys in {r}"
            assert isinstance(r["sat_b"]["norad"], int)
            assert isinstance(r["sat_b"]["name"], str)
            assert isinstance(r["miss_km"], float)
            assert isinstance(r["rel_speed_kms"], float)

    def test_miss_km_below_threshold(self):
        """All returned conjunctions must be below the 10-km threshold."""
        results = find_conjunctions(25544, hours=24)
        for r in results:
            assert r["miss_km"] < 10.0, (
                f"{r['sat_b']['name']} has miss_km={r['miss_km']:.3f} ≥ 10 km"
            )

    def test_primary_excluded(self):
        """The primary satellite (ISS itself) must not appear as sat_b."""
        results = find_conjunctions(25544, hours=24)
        for r in results:
            assert r["sat_b"]["norad"] != 25544

    def test_sorted_ascending(self):
        results = find_conjunctions(25544, hours=24)
        misses = [r["miss_km"] for r in results]
        assert misses == sorted(misses)

    def test_invalid_norad_raises(self):
        with pytest.raises(ValueError, match="not found in catalog"):
            find_conjunctions(9999999, hours=1)
