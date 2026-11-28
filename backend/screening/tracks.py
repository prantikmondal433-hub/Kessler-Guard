"""Orbit track and satellite-list utilities for Kessler Guard — Member A.

TEME -> ECEF conversion uses a standard GMST rotation (Vallado 2013).
ECEF -> geodetic uses WGS84 and Bowring's iterative method.

Public API
----------
orbit_track(norad_id, minutes=100) -> list[dict]
    {t_iso, lat, lon, alt_km}  at 30-second steps.

popular_satellites() -> list[dict]
    ~50 curated {norad, name} entries for the UI dropdown.

Usage
-----
    python -m backend.screening.tracks
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone

import numpy as np
from sgp4.api import SatrecArray, jday

from backend.screening.data_loader import load_catalog

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# WGS84 ellipsoid constants (km)
# ---------------------------------------------------------------------------
_A  = 6378.137                        # semi-major axis
_F  = 1.0 / 298.257223563             # flattening
_B  = _A * (1.0 - _F)                 # semi-minor axis
_E2 = 1.0 - (_B / _A) ** 2           # first eccentricity squared

# ---------------------------------------------------------------------------
# Track step size
# ---------------------------------------------------------------------------
_STEP_S: float = 30.0                 # seconds between track points

# ---------------------------------------------------------------------------
# Curated NORAD IDs for the dropdown  (~60 candidates; filtered to what's
# in the live catalog so the actual count varies with the snapshot).
# ---------------------------------------------------------------------------
_POPULAR_NORAD_IDS: list[int] = [
    # Crewed stations
    25544,   # ISS (ZARYA)
    48274,   # Chinese Space Station (Tianhe)
    # Science / legacy
    20580,   # HST (Hubble)
    7530,    # OSCAR 7 (AO-7) — oldest operational amateur sat
    7646,    # LAGEOS 1 (geodetic)
    # Weather
    43226,   # NOAA 20
    38771,   # NOAA 19
    33591,   # NOAA 18
    25338,   # NOAA 15
    # Earth observation
    27424,   # AQUA
    27383,   # TERRA
    39084,   # LANDSAT 8
    49260,   # LANDSAT 9
    # GPS (sample)
    32711,   # GPS BIIR-2
    28474,   # GPS BIIR-11
    29486,   # GPS BIIRM-1
    # CubeSats — Planet Labs / Spire
    39428,   # LEMUR-1
    40379,   # FLOCK 1B-1
    40380,   # FLOCK 1B-2
    42742,   # LEMUR-2 JOEL
    42017,   # FLOCK 2E-1
    40909,   # FLOCK 1-7
    # CubeSats — amateur / educational
    39090,   # SKYCUBE
    40025,   # FUNCUBE-1 (AO-73)
    39444,   # CUBEBUG-2 (LO-74)
    40014,   # UKUBE-1
    39418,   # FIREBIRD-A
    40900,   # BRICSAT-P
    42726,   # BRICSAT2
    43017,   # AO-91 (RADFXSAT)
    43016,   # FOX-1D (AO-92)
    43856,   # AO-95 (FOX-1CLIFF)
    44362,   # ARAPAIMA (ISS-deployed)
    44365,   # MAYA-1  (ISS-deployed)
    # Starlink (early operational batches)
    44713, 44714, 44715, 44716, 44717,
    44718, 44719, 44720, 44721, 44722,
    44723, 44724, 44725, 44726, 44727,
    # OneWeb (early)
    44057, 44058, 44059, 44060,
    # Other
    43536,   # BY70-2
    43013,   # WORLDVIEW-4 / LEGION-1
    41866,   # COSMIC-2 F1
    41474,   # NODES 1
    41475,   # NODES 2
]


# ---------------------------------------------------------------------------
# Private geometry helpers
# ---------------------------------------------------------------------------
def _gmst_rad(jd: float, fr: float) -> float:
    """Greenwich Mean Sidereal Time in radians.

    Uses the IAU 1982 theory (Vallado 2013 eq. 3-45 rewritten in degrees).
    Accurate to ~0.001° over the operational lifetime of any current TLE.
    """
    D = (jd - 2451545.0) + fr     # days since J2000.0
    T = D / 36525.0               # Julian centuries
    gmst_deg = (
        280.46061837
        + 360.98564736629 * D
        + 0.000387933    * T * T
        - T * T * T / 38710000.0
    )
    return math.radians(gmst_deg % 360.0)


def _teme_to_ecef(pos_teme: np.ndarray, jd: float, fr: float) -> np.ndarray:
    """Rotate a TEME Cartesian position (km) to ECEF via the GMST angle.

    r_ECEF = R_z(θ_GMST) × r_TEME   (Vallado 2013 eq. 3-90).
    """
    θ = _gmst_rad(jd, fr)
    c, s = math.cos(θ), math.sin(θ)
    return np.array([
         c * pos_teme[0] + s * pos_teme[1],
        -s * pos_teme[0] + c * pos_teme[1],
         pos_teme[2],
    ])


def _ecef_to_geodetic(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Convert ECEF (km) to WGS84 geodetic coordinates.

    Uses Bowring's iterative method (converges to < 0.1 mm in ≤ 5 iterations
    for LEO/MEO/GEO altitudes).

    Returns:
        (latitude_deg, longitude_deg, altitude_km)
    """
    lon = math.atan2(y, x)
    p   = math.sqrt(x * x + y * y)

    # Bowring initial estimate
    lat = math.atan2(z, p * (1.0 - _E2))
    for _ in range(10):
        sin_lat = math.sin(lat)
        N       = _A / math.sqrt(1.0 - _E2 * sin_lat * sin_lat)
        lat_new = math.atan2(z + _E2 * N * sin_lat, p)
        if abs(lat_new - lat) < 1e-12:
            lat = lat_new
            break
        lat = lat_new

    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    N = _A / math.sqrt(1.0 - _E2 * sin_lat * sin_lat)

    if abs(cos_lat) > 1e-10:
        alt = p / cos_lat - N
    else:
        alt = abs(z) / abs(sin_lat) - N * (1.0 - _E2)

    return math.degrees(lat), math.degrees(lon), alt


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------
def orbit_track(norad_id: int, minutes: float = 100) -> list[dict]:
    """Compute the ground track of a satellite over the next *minutes* minutes.

    Positions are sampled every 30 seconds.
    Conversion: SGP4 TEME → ECEF (GMST rotation) → WGS84 geodetic.

    Args:
        norad_id: NORAD catalog ID.
        minutes:  Track duration in minutes (default 100 ≈ 1 orbital period).

    Returns:
        List of dicts — one per 30-second step (skips any SGP4 error steps):
          t_iso   (str)   UTC ISO-8601 timestamp
          lat     (float) geodetic latitude  in degrees  [-90, 90]
          lon     (float) geodetic longitude in degrees  [-180, 180]
          alt_km  (float) altitude above WGS84 ellipsoid in km

    Raises:
        ValueError if NORAD ID is not in the catalog.
    """
    catalog = load_catalog()
    entry   = next((e for e in catalog if e.norad == norad_id), None)
    if entry is None:
        raise ValueError(f"NORAD {norad_id} not found in catalog.")

    n_steps = int(minutes * 60.0 / _STEP_S) + 1
    start   = datetime.now(timezone.utc)
    dt_list = [start + timedelta(seconds=_STEP_S * i) for i in range(n_steps)]

    jd_arr = np.empty(n_steps, dtype=np.float64)
    fr_arr = np.empty(n_steps, dtype=np.float64)
    for i, t in enumerate(dt_list):
        jd_arr[i], fr_arr[i] = jday(
            t.year, t.month, t.day, t.hour, t.minute,
            t.second + t.microsecond * 1e-6,
        )

    sat_arr         = SatrecArray([entry.satrec])
    err_arr, r_arr, _ = sat_arr.sgp4(jd_arr, fr_arr)   # (1,T)  (1,T,3)

    track: list[dict] = []
    for i in range(n_steps):
        if err_arr[0, i] != 0:
            log.debug("SGP4 error at step %d for NORAD %d.", i, norad_id)
            continue
        pos_ecef = _teme_to_ecef(r_arr[0, i], jd_arr[i], fr_arr[i])
        lat, lon, alt = _ecef_to_geodetic(
            float(pos_ecef[0]), float(pos_ecef[1]), float(pos_ecef[2])
        )
        track.append({
            "t_iso":  dt_list[i].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lat":    round(lat, 6),
            "lon":    round(lon, 6),
            "alt_km": round(alt, 3),
        })

    return track


def popular_satellites() -> list[dict]:
    """Return ~50 well-known satellites for the UI dropdown.

    Priority order:
    1. Curated NORAD list (ISS, CubeSats, Starlink samples, etc.)
    2. Any remaining catalog entries if the curated list is thin.

    Returns:
        List of up to 50 dicts: {norad (int), name (str)}.
    """
    catalog  = load_catalog()
    by_norad = {e.norad: e.name for e in catalog}

    results: list[dict] = []
    for norad in _POPULAR_NORAD_IDS:
        if norad in by_norad:
            results.append({"norad": norad, "name": by_norad[norad]})

    # Supplement with arbitrary catalog entries if fewer than 50 found
    if len(results) < 50:
        seen = {r["norad"] for r in results}
        for entry in catalog:
            if entry.norad not in seen:
                results.append({"norad": entry.norad, "name": entry.name})
            if len(results) >= 50:
                break

    return results[:50]


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parents[2]))
    logging.basicConfig(
        level=logging.INFO, stream=sys.stdout, format="%(levelname)s: %(message)s",
    )

    ISS = 25544
    print(f"\n--- orbit_track(ISS, 10 min) [{int(10*60/_STEP_S)+1} steps] ---")
    track = orbit_track(ISS, minutes=10)
    print(f"Steps returned: {len(track)}")
    for pt in track[:5]:
        print(f"  {pt['t_iso']}  lat={pt['lat']:8.3f}°  "
              f"lon={pt['lon']:9.3f}°  alt={pt['alt_km']:.1f} km")

    print(f"\n--- popular_satellites() ---")
    sats = popular_satellites()
    print(f"Total: {len(sats)}")
    for s in sats[:10]:
        print(f"  {s['norad']:6d}  {s['name']}")
