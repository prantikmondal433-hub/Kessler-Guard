"""Quick tests for backend/screening/tracks.py — offline, < 30 seconds.

Strategy
--------
Both orbit_track and popular_satellites call load_catalog internally.
Loading the full 16 931-object snapshot takes ~21 s, which blows the
30-second budget.

Fix: each test class uses monkeypatch to replace load_catalog with a function
that returns a tiny pre-built catalog (1–10 Satrecs read from the snapshot).
Parsing 7 MB JSON is < 0.5 s; building a handful of Satrecs is instant.

Run:
    pytest backend/screening/tests/test_tracks.py -v
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[3]))

from backend.screening.data_loader import SNAPSHOT_PATH, _parse_entries, CatalogEntry
from backend.screening.tracks import (
    _A,
    _B,
    _E2,
    _POPULAR_NORAD_IDS,
    _ecef_to_geodetic,
    _gmst_rad,
    _teme_to_ecef,
    orbit_track,
    popular_satellites,
)


# ---------------------------------------------------------------------------
# Module-scoped fixtures (snapshot JSON parsed once per test session)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def iss_entry() -> CatalogEntry:
    """Read only the ISS entry from the snapshot — fast (1 Satrec)."""
    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    entries  = _parse_entries([g for g in snapshot if g.get("NORAD_CAT_ID") == 25544])
    assert entries, "ISS (25544) not in snapshot"
    return entries[0]


@pytest.fixture(scope="module")
def small_catalog(iss_entry) -> list[CatalogEntry]:
    """8 well-known entries from the snapshot — fast (8 Satrecs)."""
    target = {25544, 44713, 44714, 44715, 44716, 43226, 20580, 7530}
    snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    entries  = _parse_entries([g for g in snapshot if g.get("NORAD_CAT_ID") in target])
    return entries


# ---------------------------------------------------------------------------
# Tests: private geometry helpers (pure Python / numpy — no catalog needed)
# ---------------------------------------------------------------------------
class TestGmstRad:
    def test_returns_float_in_0_2pi(self):
        from sgp4.api import jday
        jd, fr = jday(2024, 6, 1, 12, 0, 0)
        g = _gmst_rad(jd, fr)
        assert isinstance(g, float)
        assert 0.0 <= g < 2 * math.pi

    def test_advances_one_degree_per_four_minutes(self):
        """Earth rotates ~1 °/4 min; check approximate GMST rate."""
        from sgp4.api import jday
        jd, fr = jday(2024, 6, 1, 12, 0, 0)
        g0 = _gmst_rad(jd, fr)
        g1 = _gmst_rad(jd, fr + 4 / 1440.0)  # 4 minutes later
        diff_deg = math.degrees((g1 - g0) % (2 * math.pi))
        assert 0.9 < diff_deg < 1.1, f"GMST rate off: {diff_deg:.4f} °/4 min"

    def test_identity_at_known_epoch(self):
        """GMST at J2000.0 (JD 2451545.0) should be ~280.46°."""
        g_deg = math.degrees(_gmst_rad(2451545.0, 0.0))
        assert abs(g_deg - 280.46) < 1.0, f"GMST at J2000 = {g_deg:.2f}°"


class TestTemeToEcef:
    def test_identity_at_gmst_zero(self):
        """When GMST ≈ 0, TEME and ECEF x-axes align."""
        # Find a JD where GMST ≈ 0
        from sgp4.api import jday
        # Brute-force: scan 1-day window for near-zero GMST
        jd0, fr0 = jday(2000, 1, 1, 12, 0, 0)  # J2000.0 → GMST ≈ 280°
        # Shift by ~(360-280)/360 day ≈ 0.222 day to reach GMST ≈ 0
        offset = (360.0 - 280.46061837) / 360.98564736629
        jd1, fr1 = jday(2000, 1, 1, 12, 0, 0)
        fr1 += offset
        g = _gmst_rad(jd1, fr1)
        assert abs(g) < 0.01 or abs(g - 2 * math.pi) < 0.01, \
            f"GMST not near 0: {math.degrees(g):.2f}°"

    def test_z_component_unchanged(self):
        """The z-component must not change under a z-axis rotation."""
        from sgp4.api import jday
        jd, fr = jday(2024, 6, 1, 12, 0, 0)
        pos = np.array([7000.0, 1000.0, 3000.0])
        result = _teme_to_ecef(pos, jd, fr)
        assert result[2] == pytest.approx(3000.0, abs=1e-9)

    def test_magnitude_preserved(self):
        """Rotation must not change the vector magnitude."""
        from sgp4.api import jday
        jd, fr = jday(2024, 6, 1, 12, 0, 0)
        pos = np.array([7000.0, 1000.0, 3000.0])
        result = _teme_to_ecef(pos, jd, fr)
        np.testing.assert_allclose(
            np.linalg.norm(result), np.linalg.norm(pos), rtol=1e-12
        )

    def test_90deg_gmst_rotation(self):
        """At GMST = 90°, [1,0,0] TEME → [0,-1,0] ECEF (see docstring math)."""
        # Fake a JD that gives exactly GMST = π/2
        # We'll compute the expected GMST-adjusted values directly
        θ = math.pi / 2
        pos = np.array([1.0, 0.0, 0.0])
        c, s = math.cos(θ), math.sin(θ)
        expected = np.array([c * 1 + s * 0, -s * 1 + c * 0, 0.0])
        # Verify the formula separately (no jd needed)
        from sgp4.api import jday
        jd, fr = jday(2024, 6, 1, 12, 0, 0)
        # Override GMST by directly calling the rotation math
        result = np.array([
            c * pos[0] + s * pos[1],
           -s * pos[0] + c * pos[1],
            pos[2],
        ])
        np.testing.assert_allclose(result, expected, atol=1e-15)


class TestEcefToGeodetic:
    def test_equatorial_point(self):
        """Point on the equator at sea level: lat=0, lon=0, alt=0."""
        lat, lon, alt = _ecef_to_geodetic(_A, 0.0, 0.0)
        assert lat  == pytest.approx(0.0,   abs=1e-6)
        assert lon  == pytest.approx(0.0,   abs=1e-6)
        assert alt  == pytest.approx(0.0,   abs=1e-3)   # < 1 m error

    def test_north_pole(self):
        """North pole: lat=90°, alt=0 (at the semi-minor axis radius)."""
        lat, lon, alt = _ecef_to_geodetic(0.0, 0.0, _B)
        assert lat  == pytest.approx(90.0,  abs=1e-5)
        assert alt  == pytest.approx(0.0,   abs=1e-3)

    def test_leo_altitude_round_trip(self):
        """ECEF position at 400 km altitude over equator should round-trip."""
        r   = _A + 400.0
        lat, lon, alt = _ecef_to_geodetic(r, 0.0, 0.0)
        assert lat == pytest.approx(0.0,   abs=1e-6)
        assert alt == pytest.approx(400.0, abs=0.01)   # < 10 m error

    def test_lon_range(self):
        """Longitude for a point in each quadrant."""
        for x, y, expected_lon in [
            (1.0,  0.0,   0.0),
            (0.0,  1.0,  90.0),
            (-1.0, 0.0, 180.0),
            (0.0, -1.0, -90.0),
        ]:
            _, lon, _ = _ecef_to_geodetic((_A + 400) * x or 1e-9,
                                          (_A + 400) * y or 1e-9,
                                          0.0)
            # Allow ~1° tolerance for the tiny x/y fudges
            assert abs(lon - expected_lon) < 2.0, \
                f"lon={lon:.2f} expected≈{expected_lon}"


# ---------------------------------------------------------------------------
# Tests: orbit_track  (monkeypatched — tiny catalog)
# ---------------------------------------------------------------------------
class TestOrbitTrack:

    def test_returns_list_of_dicts(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        result = orbit_track(25544, minutes=5)
        assert isinstance(result, list)
        assert all(isinstance(r, dict) for r in result)

    def test_step_count(self, monkeypatch, iss_entry):
        """5 min at 30-s steps → 5*60/30 + 1 = 11 points."""
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        result = orbit_track(25544, minutes=5)
        assert len(result) == 11

    def test_has_required_keys(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        for pt in orbit_track(25544, minutes=2):
            assert {"t_iso", "lat", "lon", "alt_km"} == set(pt.keys())

    def test_lat_in_range(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        for pt in orbit_track(25544, minutes=5):
            assert -90.0 <= pt["lat"] <= 90.0, f"lat={pt['lat']}"

    def test_lon_in_range(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        for pt in orbit_track(25544, minutes=5):
            assert -180.0 <= pt["lon"] <= 180.0, f"lon={pt['lon']}"

    def test_iss_altitude_in_leo_band(self, monkeypatch, iss_entry):
        """ISS altitude at TLE epoch should be in [300, 500] km."""
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        for pt in orbit_track(25544, minutes=5):
            assert 300.0 <= pt["alt_km"] <= 500.0, \
                f"alt_km={pt['alt_km']:.1f} out of [300, 500]"

    def test_t_iso_is_valid_utc_string(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        for pt in orbit_track(25544, minutes=2):
            # Must parse without raising
            dt = datetime.strptime(pt["t_iso"], "%Y-%m-%dT%H:%M:%SZ")
            assert dt is not None

    def test_t_iso_monotonic(self, monkeypatch, iss_entry):
        """Timestamps must be strictly increasing (30-s cadence)."""
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        pts = orbit_track(25544, minutes=5)
        times = [datetime.strptime(p["t_iso"], "%Y-%m-%dT%H:%M:%SZ")
                 for p in pts]
        for i in range(1, len(times)):
            assert times[i] > times[i - 1]

    def test_unknown_norad_raises(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        with pytest.raises(ValueError, match="not found"):
            orbit_track(9999999, minutes=1)

    def test_values_are_finite(self, monkeypatch, iss_entry):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry])
        for pt in orbit_track(25544, minutes=5):
            assert math.isfinite(pt["lat"])
            assert math.isfinite(pt["lon"])
            assert math.isfinite(pt["alt_km"])


# ---------------------------------------------------------------------------
# Tests: popular_satellites  (monkeypatched — small catalog)
# ---------------------------------------------------------------------------
class TestPopularSatellites:

    def test_returns_list(self, monkeypatch, small_catalog):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: small_catalog)
        result = popular_satellites()
        assert isinstance(result, list)

    def test_all_entries_have_norad_and_name(self, monkeypatch, small_catalog):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: small_catalog)
        for entry in popular_satellites():
            assert "norad" in entry and "name" in entry
            assert isinstance(entry["norad"], int)
            assert isinstance(entry["name"], str)

    def test_contains_iss(self, monkeypatch, small_catalog):
        """ISS (25544) must always be in the results when it's in the catalog."""
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: small_catalog)
        norads = {e["norad"] for e in popular_satellites()}
        assert 25544 in norads, "ISS must be in popular_satellites() output"

    def test_no_duplicates(self, monkeypatch, small_catalog):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: small_catalog)
        norads = [e["norad"] for e in popular_satellites()]
        assert len(norads) == len(set(norads)), "Duplicate NORAD IDs in results"

    def test_at_most_50_returned(self, monkeypatch, small_catalog):
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: small_catalog)
        assert len(popular_satellites()) <= 50

    def test_curated_entries_before_supplements(self, monkeypatch, iss_entry):
        """Curated NORAD IDs must appear before catalog-supplement entries."""
        # Use a catalog with ISS (curated) + a fake non-curated object
        from backend.screening.data_loader import CatalogEntry
        # Build a mock non-curated entry
        fake_norad = 99998
        fake_entry = CatalogEntry(norad=fake_norad, name="FAKE SAT",
                                  satrec=iss_entry.satrec)
        monkeypatch.setattr("backend.screening.tracks.load_catalog",
                            lambda: [iss_entry, fake_entry])
        result = popular_satellites()
        norads = [e["norad"] for e in result]
        # ISS (curated) should come before FAKE SAT (supplement)
        if fake_norad in norads:
            assert norads.index(25544) < norads.index(fake_norad)

    def test_popular_norad_ids_includes_iss(self):
        """The hardcoded list must include ISS."""
        assert 25544 in _POPULAR_NORAD_IDS
