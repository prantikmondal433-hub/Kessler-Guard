"""Tests for backend/screening/propagate.py — offline only."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[3]))

from backend.screening.data_loader import load_catalog
from backend.screening.propagate import (
    PropagationResult,
    altitude_km,
    build_time_grid,
    propagate_catalog,
    EARTH_RADIUS_KM,
)

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def catalog():
    """Full catalog from the offline snapshot (loaded once per module)."""
    return load_catalog()


@pytest.fixture(scope="module")
def iss_satrec(catalog):
    """Return the ISS Satrec from the snapshot catalog."""
    for entry in catalog:
        if entry.norad == 25544:
            return entry.satrec
    pytest.skip("ISS (25544) not found in snapshot")


@pytest.fixture(scope="module")
def short_time_grid():
    """A short 10-minute grid at 60 s cadence — fast for unit tests."""
    start = datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
    return build_time_grid(start, hours=10 / 60, step_seconds=60.0)


# ---------------------------------------------------------------------------
# build_time_grid
# ---------------------------------------------------------------------------
class TestBuildTimeGrid:
    def test_output_lengths_match(self):
        jd, fr, dt = build_time_grid(
            datetime(2024, 1, 1, tzinfo=timezone.utc), hours=1, step_seconds=60
        )
        assert len(jd) == len(fr) == len(dt) == 61   # 0..60 inclusive

    def test_step_size_is_correct(self):
        jd, fr, dt = build_time_grid(
            datetime(2024, 1, 1, tzinfo=timezone.utc), hours=1, step_seconds=60
        )
        # Combined JD step should be 60 s / 86400 s/day.
        # Julian dates are large (~2.4M days), so float64 rounding limits us to ~1e-6 rtol.
        combined = jd + fr
        diffs = np.diff(combined)
        expected = 60.0 / 86400.0
        np.testing.assert_allclose(diffs, expected, rtol=1e-6)

    def test_datetime_list_monotonic(self):
        _, _, dt = build_time_grid(
            datetime(2024, 1, 1, tzinfo=timezone.utc), hours=2, step_seconds=30
        )
        gaps = [(dt[i + 1] - dt[i]).total_seconds() for i in range(len(dt) - 1)]
        assert all(g == pytest.approx(30.0) for g in gaps)


# ---------------------------------------------------------------------------
# propagate_catalog — shape and validity
# ---------------------------------------------------------------------------
class TestPropagateCatalog:
    def test_empty_input(self):
        jd, fr, _ = build_time_grid(
            datetime(2024, 6, 1, tzinfo=timezone.utc), hours=1
        )
        result = propagate_catalog([], jd, fr)
        assert result.positions.shape == (0, len(jd), 3)
        assert result.valid_indices.size == 0

    def test_output_shape(self, catalog, short_time_grid):
        jd, fr, _ = short_time_grid
        small = [e.satrec for e in catalog[:50]]
        result = propagate_catalog(small, jd, fr)
        N_valid = result.valid_indices.size
        assert result.positions.shape == (N_valid, len(jd), 3)
        assert result.velocities.shape == (N_valid, len(jd), 3)

    def test_valid_indices_in_range(self, catalog, short_time_grid):
        jd, fr, _ = short_time_grid
        small = [e.satrec for e in catalog[:50]]
        result = propagate_catalog(small, jd, fr)
        assert np.all(result.valid_indices >= 0)
        assert np.all(result.valid_indices < 50)

    def test_returns_propagation_result(self, catalog, short_time_grid):
        jd, fr, _ = short_time_grid
        result = propagate_catalog([catalog[0].satrec], jd, fr)
        assert isinstance(result, PropagationResult)

    def test_positions_are_finite(self, catalog, short_time_grid):
        jd, fr, _ = short_time_grid
        small = [e.satrec for e in catalog[:100]]
        result = propagate_catalog(small, jd, fr)
        assert np.all(np.isfinite(result.positions))


# ---------------------------------------------------------------------------
# ISS altitude check  (the core correctness gate)
# ---------------------------------------------------------------------------
class TestISSAltitude:
    def test_iss_altitude_between_350_and_500_km(self, iss_satrec):
        """ISS altitude near its TLE epoch must be in the expected LEO band.

        We propagate starting from the TLE epoch (not a hardcoded date) so this
        test stays valid regardless of which snapshot is on disk.  The ISS
        altitude varies between ~370 km and ~460 km over its operational history,
        so [350, 500] km is a safe sentinel that would catch a totally wrong
        result (e.g. geocentre, GEO altitude, or error-filled NaN positions).
        """
        from sgp4.api import jday as _jday
        # Use the satrec's own epoch so the TLE is as fresh as possible
        # satrec.jdsatepoch + satrec.jdsatepochF is the epoch Julian date
        epoch_jd = iss_satrec.jdsatepoch
        epoch_fr = iss_satrec.jdsatepochF
        # Build a 1-hour grid starting exactly at the TLE epoch
        jd_arr = np.array([epoch_jd] * 61, dtype=np.float64)
        fr_arr = epoch_fr + np.arange(61, dtype=np.float64) * (60.0 / 86400.0)

        result = propagate_catalog([iss_satrec], jd_arr, fr_arr)

        assert result.valid_indices.size == 1, "ISS satrec should propagate without errors"

        alts = altitude_km(result.positions[0])   # shape (T,)
        assert alts.shape == (len(jd_arr),)

        for t_idx, alt in enumerate(alts):
            assert 350.0 <= alt <= 500.0, (
                f"ISS altitude at step {t_idx} = {alt:.1f} km is outside [350, 500] km"
            )

    def test_iss_in_snapshot(self, catalog):
        """Sanity: ISS NORAD 25544 must exist in the offline snapshot."""
        norads = {e.norad for e in catalog}
        assert 25544 in norads


# ---------------------------------------------------------------------------
# altitude_km helper
# ---------------------------------------------------------------------------
class TestAltitudeKm:
    def test_single_vector(self):
        # A point directly above the equator at LEO altitude
        alt_target = 400.0
        r = EARTH_RADIUS_KM + alt_target
        pos = np.array([r, 0.0, 0.0])
        assert altitude_km(pos) == pytest.approx(alt_target)

    def test_batch_vectors(self):
        alts = np.array([400.0, 500.0, 600.0])
        positions = np.column_stack([
            EARTH_RADIUS_KM + alts,
            np.zeros(3),
            np.zeros(3),
        ])
        result = altitude_km(positions)
        np.testing.assert_allclose(result, alts, rtol=1e-10)
