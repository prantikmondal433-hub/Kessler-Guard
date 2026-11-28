"""Vectorized SGP4 propagation for the full satellite catalog.

Usage:
    python -m backend.screening.propagate
"""

from __future__ import annotations

import logging
import time as _time
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import numpy as np
from sgp4.api import SatrecArray, Satrec, jday

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
EARTH_RADIUS_KM = 6371.0   # mean Earth radius for altitude approximation


# ---------------------------------------------------------------------------
# Output type
# ---------------------------------------------------------------------------
class PropagationResult(NamedTuple):
    """Vectorized propagation output — only valid objects are included."""

    positions: np.ndarray    # (N_valid, T, 3) km  — TEME frame
    velocities: np.ndarray   # (N_valid, T, 3) km/s
    valid_indices: np.ndarray  # 1-D int array: original indices of valid objects


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------
def build_time_grid(
    start: datetime,
    hours: float,
    step_seconds: float = 60.0,
) -> tuple[np.ndarray, np.ndarray, list[datetime]]:
    """Build Julian-date arrays for the requested propagation span.

    Returns (jd_array, fr_array, datetime_list) all of length T.
    jd + fr is the full Julian date required by sgp4.
    """
    n_steps = int(hours * 3600 / step_seconds) + 1
    dt_list: list[datetime] = [
        start + timedelta(seconds=i * step_seconds) for i in range(n_steps)
    ]
    jd_arr = np.empty(n_steps, dtype=np.float64)
    fr_arr = np.empty(n_steps, dtype=np.float64)
    for i, t in enumerate(dt_list):
        jd_arr[i], fr_arr[i] = jday(
            t.year, t.month, t.day,
            t.hour, t.minute,
            t.second + t.microsecond * 1e-6,
        )
    return jd_arr, fr_arr, dt_list


def propagate_catalog(
    satrecs: list[Satrec],
    jd_arr: np.ndarray,
    fr_arr: np.ndarray,
) -> PropagationResult:
    """Propagate all satrecs over the given time grid using SatrecArray.

    Objects that return a nonzero SGP4 error code at *any* time step are
    silently excluded from the returned arrays.

    Args:
        satrecs:  List of sgp4.api.Satrec objects (N objects).
        jd_arr:   Julian date whole parts, shape (T,).
        fr_arr:   Julian date fractional parts, shape (T,).

    Returns:
        PropagationResult with:
          positions     (N_valid, T, 3) km  in TEME frame
          velocities    (N_valid, T, 3) km/s
          valid_indices 1-D int array of the original list indices kept
    """
    T = len(jd_arr)

    if not satrecs:
        empty = np.empty((0, T, 3), dtype=np.float64)
        return PropagationResult(empty, empty, np.array([], dtype=np.intp))

    sat_array = SatrecArray(satrecs)
    e, r, v = sat_array.sgp4(jd_arr, fr_arr)
    # e: (N, T) int   r: (N, T, 3) float   v: (N, T, 3) float

    # Keep objects that had zero error codes at every time step
    valid_mask = np.all(e == 0, axis=1)      # (N,) bool
    valid_indices = np.where(valid_mask)[0]  # 1-D int

    n_dropped = len(satrecs) - valid_indices.size
    if n_dropped:
        log.debug("Dropped %d / %d objects with SGP4 errors.", n_dropped, len(satrecs))

    log.debug(
        "Propagated %d valid objects over %d steps (%.1f h at %.0f s cadence).",
        valid_indices.size, T, (T - 1) * (jd_arr[1] - jd_arr[0]) * 86400 if T > 1 else 0,
        (jd_arr[1] - jd_arr[0]) * 86400 if T > 1 else 0,
    )

    return PropagationResult(
        positions=r[valid_indices],
        velocities=v[valid_indices],
        valid_indices=valid_indices,
    )


def altitude_km(pos: np.ndarray) -> np.ndarray:
    """Compute altitude above Earth's surface from TEME position vector(s).

    pos may be shape (3,), (T, 3), or (N, T, 3).
    Returns scalar, (T,), or (N, T) altitudes respectively.
    """
    return np.linalg.norm(pos, axis=-1) - EARTH_RADIUS_KM


# ---------------------------------------------------------------------------
# CLI entry point — timing benchmark
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parents[2]))

    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format="%(levelname)s: %(message)s")

    from backend.screening.data_loader import load_catalog

    catalog = load_catalog()
    satrecs = [entry.satrec for entry in catalog[:3000]]
    norads  = [entry.norad  for entry in catalog[:3000]]

    start = datetime.now(timezone.utc)
    HOURS, STEP_S = 72.0, 60.0
    jd_arr, fr_arr, _ = build_time_grid(start, hours=HOURS, step_seconds=STEP_S)

    print(
        f"\nBenchmark: {len(satrecs)} objects | "
        f"{HOURS:.0f} h | {STEP_S:.0f} s steps | "
        f"{len(jd_arr)} time steps"
    )

    t0 = _time.perf_counter()
    result = propagate_catalog(satrecs, jd_arr, fr_arr)
    elapsed = _time.perf_counter() - t0

    print(f"Propagation time : {elapsed:.2f} s")
    print(f"Valid objects     : {result.valid_indices.size} / {len(satrecs)}")
    print(f"Positions shape  : {result.positions.shape}")

    # Spot-check ISS altitude at t=0
    ISS_NORAD = 25544
    if ISS_NORAD in norads:
        orig_idx = norads.index(ISS_NORAD)
        where = np.where(result.valid_indices == orig_idx)[0]
        if where.size:
            pos0 = result.positions[where[0], 0]
            alt  = altitude_km(pos0)
            print(f"ISS altitude t=0 : {alt:.1f} km")
        else:
            print("ISS was excluded (SGP4 error)")
    else:
        print("ISS not in first 3000 entries")
