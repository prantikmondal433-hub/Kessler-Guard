"""Close-approach screening for Kessler Guard — Member A.

Pipeline
--------
1. Coarse pass  : numpy vectorised distances at 60-s steps, keep < threshold.
2. Fine pass    : 1-second SGP4 propagation ± 60 s around each coarse minimum
                  to find true TCA, miss distance, and relative speed.

Public API
----------
get_state(norad_id, t)                  -> (pos_km: ndarray(3,), vel_kms: ndarray(3,))
primary_track(norad_id, times)          -> ndarray(T, 3)
find_conjunctions(norad_id, hours=72)   -> dict
    {
      "primary_info": {norad, name, altitude_km, bstar, tle_age_days},
      "conjunctions":  [{sat_b, tca_iso, miss_km, rel_speed_kms}, ...]
    }
screen_track(primary_track, times,
             catalog_positions, catalog_meta,
             exclude_norad, primary_satrec,
             threshold_km)              -> list[dict]

Usage
-----
    python -m backend.screening.screen
"""

from __future__ import annotations

import logging
import time as _time
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from sgp4.api import SatrecArray, Satrec, jday

from backend.screening.data_loader import load_catalog
from backend.screening.propagate import (
    EARTH_RADIUS_KM,
    build_time_grid,
    propagate_catalog,
)

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
COARSE_STEP_S: float = 60.0
REFINE_WINDOW_S: int  = 120        # half-window (s) for 1-second refinement

# Julian date of 2000-01-01T12:00:00 UTC (J2000.0)
_J2000_JD = 2451545.0
_J2000_DT = datetime(2000, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------
def _jd_to_datetime(jd: float, fr: float) -> datetime:
    """Convert sgp4 Julian date components (jd + fr) to a UTC datetime."""
    days_from_j2000 = (jd + fr) - _J2000_JD
    return _J2000_DT + timedelta(days=days_from_j2000)


def _sgp4_at(satrec: Satrec, t: datetime) -> tuple[np.ndarray, np.ndarray]:
    """Propagate a single Satrec to time t.

    Returns (position_km (3,), velocity_kms (3,)).
    Raises RuntimeError on a nonzero SGP4 error code.
    """
    jd, fr = jday(
        t.year, t.month, t.day, t.hour, t.minute,
        t.second + t.microsecond * 1e-6,
    )
    err, pos, vel = satrec.sgp4(jd, fr)
    if err != 0:
        raise RuntimeError(
            f"SGP4 error {err} for sat {satrec.satnum} at {t.isoformat()}"
        )
    return np.asarray(pos, dtype=np.float64), np.asarray(vel, dtype=np.float64)


def _refine_approach(
    primary_satrec: Satrec,
    cand_satrec: Satrec,
    rough_tca: datetime,
    window_s: int = REFINE_WINDOW_S,
) -> tuple[datetime, float, float]:
    """Refine TCA, miss distance, and relative speed at 1-second resolution.

    Returns (tca_datetime, miss_km, rel_speed_kms).
    Returns (rough_tca, nan, nan) if SGP4 produces errors for all steps.
    """
    half = window_s // 2
    dt_list = [rough_tca + timedelta(seconds=s)
               for s in range(-half, half + 1)]

    jd_arr = np.empty(len(dt_list), dtype=np.float64)
    fr_arr = np.empty(len(dt_list), dtype=np.float64)
    for i, t in enumerate(dt_list):
        jd_arr[i], fr_arr[i] = jday(
            t.year, t.month, t.day, t.hour, t.minute,
            t.second + t.microsecond * 1e-6,
        )

    sat_arr = SatrecArray([primary_satrec, cand_satrec])
    e, r, v = sat_arr.sgp4(jd_arr, fr_arr)   # e(2,T)  r(2,T,3)  v(2,T,3)

    valid = (e[0] == 0) & (e[1] == 0)
    if not valid.any():
        log.warning("Refinement: no valid 1-s steps around %s", rough_tca.isoformat())
        return rough_tca, float("nan"), float("nan")

    r_p = r[0][valid]
    r_c = r[1][valid]
    v_p = v[0][valid]
    v_c = v[1][valid]

    dists   = np.linalg.norm(r_p - r_c, axis=1)
    min_i   = int(np.argmin(dists))

    miss_km       = float(dists[min_i])
    rel_speed_kms = float(np.linalg.norm(v_p[min_i] - v_c[min_i]))
    valid_dt      = [t for t, ok in zip(dt_list, valid) if ok]
    tca           = valid_dt[min_i]

    return tca, miss_km, rel_speed_kms


# ---------------------------------------------------------------------------
# Public: single-point state query
# ---------------------------------------------------------------------------
def get_state(
    norad_id: int,
    t: datetime,
) -> tuple[np.ndarray, np.ndarray]:
    """Return the TEME state of a satellite at an arbitrary time.

    Args:
        norad_id: NORAD catalog ID.
        t:        UTC datetime to evaluate.

    Returns:
        (position_km, velocity_kms) — each a numpy array of shape (3,).

    Raises:
        ValueError   if NORAD ID is not in the catalog.
        RuntimeError if SGP4 propagation fails (e.g., object has decayed).
    """
    catalog = load_catalog()
    entry   = next((e for e in catalog if e.norad == norad_id), None)
    if entry is None:
        raise ValueError(f"NORAD {norad_id} not found in catalog.")
    return _sgp4_at(entry.satrec, t)


# ---------------------------------------------------------------------------
# Public: position track for a single satellite over a list of times
# ---------------------------------------------------------------------------
def primary_track(
    norad_id: int,
    times: list[datetime],
) -> np.ndarray:
    """Return TEME positions for a satellite over an arbitrary time list.

    Args:
        norad_id: NORAD catalog ID.
        times:    List of UTC datetime objects (length T).

    Returns:
        ndarray of shape (T, 3) in km.  Steps where SGP4 returns an error
        are filled with NaN.

    Raises:
        ValueError if NORAD ID is not in the catalog.
    """
    catalog = load_catalog()
    entry   = next((e for e in catalog if e.norad == norad_id), None)
    if entry is None:
        raise ValueError(f"NORAD {norad_id} not found in catalog.")

    T = len(times)
    jd_arr = np.empty(T, dtype=np.float64)
    fr_arr = np.empty(T, dtype=np.float64)
    for i, t in enumerate(times):
        jd_arr[i], fr_arr[i] = jday(
            t.year, t.month, t.day, t.hour, t.minute,
            t.second + t.microsecond * 1e-6,
        )

    sat_arr = SatrecArray([entry.satrec])
    e, r, _ = sat_arr.sgp4(jd_arr, fr_arr)   # e(1,T)  r(1,T,3)

    positions = r[0].copy()                    # (T, 3)
    bad = e[0] != 0
    if bad.any():
        log.warning(
            "primary_track: %d / %d steps had SGP4 errors for NORAD %d.",
            bad.sum(), T, norad_id,
        )
        positions[bad] = np.nan
    return positions


# ---------------------------------------------------------------------------
# Public: screen a primary track against a propagated catalog
# ---------------------------------------------------------------------------
def screen_track(
    primary_track: np.ndarray,
    times: list[datetime],
    catalog_positions: np.ndarray,
    catalog_meta: list[dict[str, Any]],
    exclude_norad: set[int],
    primary_satrec: Satrec | None = None,
    threshold_km: float = 10.0,
) -> list[dict[str, Any]]:
    """Screen catalog objects against a primary satellite track.

    Args:
        primary_track:      (T, 3) TEME positions of the primary (km).
        times:              T datetime objects (UTC, 60-s grid).
        catalog_positions:  (N, T, 3) TEME positions of catalog objects (km).
        catalog_meta:       N dicts — each has 'norad', 'name', 'satrec'.
        exclude_norad:      NORAD IDs to skip (at minimum the primary itself).
        primary_satrec:     Satrec for 1-second refinement; if None the
                            coarse minimum values are used directly.
        threshold_km:       Coarse distance cut-off (default 10 km).

    Returns:
        List of dicts sorted by miss_km ascending:
        {sat_b: {norad, name}, tca_iso, miss_km, rel_speed_kms}
    """
    N = catalog_positions.shape[0]
    if N == 0:
        return []

    # --- Coarse pass: vectorised numpy distance at COARSE_STEP_S cadence ------
    diff      = catalog_positions - primary_track[np.newaxis, :, :]  # (N, T, 3)
    dists     = np.linalg.norm(diff, axis=2)                         # (N, T)
    min_dists = dists.min(axis=1)                                    # (N,)
    candidates = np.where(min_dists < threshold_km)[0]

    log.info(
        "Coarse screen: %d / %d objects within %.1f km.",
        candidates.size, N, threshold_km,
    )

    results: list[dict[str, Any]] = []

    for ci in candidates:
        meta = catalog_meta[ci]
        if meta["norad"] in exclude_norad:
            continue

        coarse_min_idx = int(np.argmin(dists[ci]))
        rough_tca      = times[coarse_min_idx]

        cand_satrec = meta.get("satrec")
        if primary_satrec is not None and cand_satrec is not None:
            tca, miss_km, rel_speed_kms = _refine_approach(
                primary_satrec, cand_satrec, rough_tca,
            )
        else:
            miss_km = float(min_dists[ci])
            # Approximate relative speed via finite difference of position diff
            if coarse_min_idx < len(times) - 1:
                d_diff = diff[ci, coarse_min_idx + 1] - diff[ci, coarse_min_idx]
            else:
                d_diff = diff[ci, coarse_min_idx] - diff[ci, coarse_min_idx - 1]
            rel_speed_kms = float(np.linalg.norm(d_diff) / COARSE_STEP_S)
            tca = rough_tca

        results.append({
            "sat_b":         {"norad": meta["norad"], "name": meta["name"]},
            "tca_iso":       tca.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "miss_km":       miss_km,
            "rel_speed_kms": rel_speed_kms,
        })

    results.sort(key=lambda x: x["miss_km"])
    return results


# ---------------------------------------------------------------------------
# Public: full pipeline entry point
# ---------------------------------------------------------------------------
def find_conjunctions(
    norad_id: int,
    hours: float = 72.0,
) -> dict[str, Any]:
    """Find close approaches for a satellite over the next *hours* hours.

    Args:
        norad_id: NORAD catalog ID of the primary satellite.
        hours:    Screening window in hours (default 72).

    Returns a dict with two keys:

    primary_info : dict
        norad         (int)   — NORAD ID
        name          (str)   — Catalog name
        altitude_km   (float) — Altitude at the primary's TCA of the closest
                                conjunction (or current altitude if none found)
        bstar         (float) — B* drag term from the TLE (m⁻¹)
        tle_age_days  (float) — Days between TLE epoch and now (UTC)

    conjunctions : list[dict]
        sat_b         {norad, name}
        tca_iso       (str)   UTC ISO-8601
        miss_km       (float)
        rel_speed_kms (float)
    """
    # 1. Load catalog
    catalog = load_catalog()

    # 2. Locate primary
    primary_entry     = None
    primary_orig_idx  = -1
    for i, entry in enumerate(catalog):
        if entry.norad == norad_id:
            primary_entry    = entry
            primary_orig_idx = i
            break
    if primary_entry is None:
        raise ValueError(f"NORAD {norad_id} not found in catalog.")

    # 3. Build time grid
    start = datetime.now(timezone.utc)
    jd_arr, fr_arr, dt_list = build_time_grid(
        start, hours=hours, step_seconds=COARSE_STEP_S,
    )
    log.info(
        "find_conjunctions: NORAD %d, %.0f h window, %d steps.",
        norad_id, hours, len(jd_arr),
    )

    # 4. Propagate entire catalog
    t_prop = _time.perf_counter()
    satrecs     = [e.satrec for e in catalog]
    prop_result = propagate_catalog(satrecs, jd_arr, fr_arr)
    log.info(
        "Propagation: %.2f s, %d valid objects.",
        _time.perf_counter() - t_prop, prop_result.valid_indices.size,
    )

    # 5. Locate primary in valid results
    pvi_arr = np.where(prop_result.valid_indices == primary_orig_idx)[0]
    if pvi_arr.size == 0:
        raise ValueError(
            f"NORAD {norad_id} propagation failed — object may have decayed."
        )
    pvi             = int(pvi_arr[0])
    prim_positions  = prop_result.positions[pvi]   # (T, 3)

    # 6. Build catalog_meta for valid objects
    catalog_meta: list[dict[str, Any]] = [
        {
            "norad":  catalog[vi].norad,
            "name":   catalog[vi].name,
            "satrec": catalog[vi].satrec,
        }
        for vi in prop_result.valid_indices
    ]

    # 7. Screen
    t_screen = _time.perf_counter()
    conjunctions = screen_track(
        primary_track=prim_positions,
        times=dt_list,
        catalog_positions=prop_result.positions,
        catalog_meta=catalog_meta,
        exclude_norad={norad_id},
        primary_satrec=primary_entry.satrec,
    )
    log.info(
        "Screening: %.2f s — %d conjunctions found.",
        _time.perf_counter() - t_screen, len(conjunctions),
    )

    # 8. Build primary_info
    # TLE age: epoch from satrec Julian date fields
    epoch_dt     = _jd_to_datetime(primary_entry.satrec.jdsatepoch,
                                    primary_entry.satrec.jdsatepochF)
    tle_age_days = (datetime.now(timezone.utc) - epoch_dt).total_seconds() / 86400.0

    # Altitude at closest approach (step 0 of closest conjunction, or now)
    if conjunctions:
        tca_dt = datetime.strptime(
            conjunctions[0]["tca_iso"], "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=timezone.utc)
        pos_at_tca, _ = _sgp4_at(primary_entry.satrec, tca_dt)
        altitude_km    = float(np.linalg.norm(pos_at_tca) - EARTH_RADIUS_KM)
    else:
        pos_now, _  = _sgp4_at(primary_entry.satrec, start)
        altitude_km = float(np.linalg.norm(pos_now) - EARTH_RADIUS_KM)

    primary_info: dict[str, Any] = {
        "norad":        primary_entry.norad,
        "name":         primary_entry.name,
        "altitude_km":  altitude_km,
        "bstar":        float(primary_entry.satrec.bstar),
        "tle_age_days": tle_age_days,
    }

    return {"primary_info": primary_info, "conjunctions": conjunctions}


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parents[2]))

    logging.basicConfig(
        level=logging.INFO, stream=sys.stdout, format="%(levelname)s: %(message)s",
    )

    ISS_NORAD = 25544
    print(f"\nRunning find_conjunctions for ISS (NORAD {ISS_NORAD}), 72-hour window…\n")

    t0  = _time.perf_counter()
    out = find_conjunctions(ISS_NORAD, hours=72)
    total = _time.perf_counter() - t0

    pi = out["primary_info"]
    print(f"Primary      : {pi['name']} (NORAD {pi['norad']})")
    print(f"Altitude     : {pi['altitude_km']:.1f} km")
    print(f"B*           : {pi['bstar']:.6e}")
    print(f"TLE age      : {pi['tle_age_days']:.2f} days")
    print(f"Conjunctions : {len(out['conjunctions'])}")
    print(f"Total time   : {total:.2f} s\n")
    for r in out["conjunctions"][:10]:
        print(
            f"  {r['sat_b']['name']:30s}  miss={r['miss_km']:6.2f} km  "
            f"speed={r['rel_speed_kms']:.3f} km/s  tca={r['tca_iso']}"
        )
