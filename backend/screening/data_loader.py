"""Load and cache the CelesTrak GP satellite catalog.

Usage:
    python -m backend.screening.data_loader
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sgp4.api import Satrec, WGS72

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = Path(__file__).parent          # backend/screening/
_DATA = _HERE.parent / "data"          # backend/data/
CACHE_PATH = _DATA / "tle_cache.json"
SNAPSHOT_PATH = _DATA / "tle_snapshot.json"

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CELESTRAK_URL = (
    "https://celestrak.org/NORAD/elements/gp.php"
    "?GROUP=active&FORMAT=json"
)
CACHE_MAX_AGE_SECONDS = 6 * 3600      # 6 hours


# ---------------------------------------------------------------------------
# Data type
# ---------------------------------------------------------------------------
@dataclass
class CatalogEntry:
    """One satellite: metadata + a ready-to-use SGP4 Satrec."""

    norad: int
    name: str
    satrec: Satrec


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _cache_is_fresh() -> bool:
    """Return True if the on-disk cache exists and is younger than 6 hours."""
    if not CACHE_PATH.exists():
        return False
    age = time.time() - CACHE_PATH.stat().st_mtime
    return age < CACHE_MAX_AGE_SECONDS


def _build_satrec(gp: dict[str, Any]) -> Satrec | None:
    """Build an sgp4 Satrec from a CelesTrak GP/OMM JSON object.

    Returns None if the object is unusable (bad epoch, wrong type, etc.).
    """
    try:
        sat = Satrec()
        sat.sgp4init(
            WGS72,
            "i",                                    # 'i' = improved mode
            int(gp["NORAD_CAT_ID"]),
            _epoch_to_days_since_1949_dec_31(gp["EPOCH"]),
            float(gp["BSTAR"]),
            float(gp["MEAN_MOTION_DOT"]) / (2 * 1440),   # rev/day -> rev/day²  (÷ 2 is SGP4 convention)
            0.0,                                    # ndot2 (MEAN_MOTION_DDOT always 0 in GP)
            float(gp["ECCENTRICITY"]),
            _deg2rad(float(gp["ARG_OF_PERICENTER"])),
            _deg2rad(float(gp["INCLINATION"])),
            _deg2rad(float(gp["MEAN_ANOMALY"])),
            float(gp["MEAN_MOTION"]) * (2 * 3.141592653589793 / 1440),  # rev/day -> rad/min
            _deg2rad(float(gp["RA_OF_ASC_NODE"])),
        )
        return sat
    except Exception as exc:
        log.debug("Skipping NORAD %s: %s", gp.get("NORAD_CAT_ID"), exc)
        return None


def _epoch_to_days_since_1949_dec_31(epoch_iso: str) -> float:
    """Convert an ISO-8601 epoch string to the SGP4 epoch (days since 1949-12-31)."""
    epoch_iso = epoch_iso.replace("Z", "+00:00")
    dt = datetime.fromisoformat(epoch_iso).replace(tzinfo=timezone.utc)
    # SGP4 epoch day 0 == 1949-12-31 00:00:00 UTC
    ref = datetime(1949, 12, 31, tzinfo=timezone.utc)
    return (dt - ref).total_seconds() / 86400.0


def _deg2rad(deg: float) -> float:
    import math
    return deg * math.pi / 180.0


def _parse_entries(gp_list: list[dict[str, Any]]) -> list[CatalogEntry]:
    """Build CatalogEntry objects from a raw GP JSON list, dropping bad ones."""
    entries: list[CatalogEntry] = []
    for gp in gp_list:
        sat = _build_satrec(gp)
        if sat is None:
            continue
        entries.append(
            CatalogEntry(
                norad=int(gp["NORAD_CAT_ID"]),
                name=str(gp["OBJECT_NAME"]).strip(),
                satrec=sat,
            )
        )
    return entries


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
_MEM_CATALOG: dict[tuple[str, str], tuple[float, list[CatalogEntry]]] = {}
_MEM_CACHE_TTL_S = 600.0


def load_catalog() -> list[CatalogEntry]:
    """Return the full active-satellite catalog as CatalogEntry objects.

    Priority:
    1. In-memory catalog cache (< 10 min) for the active cache/snapshot paths.
    2. On-disk cache younger than 6 hours.
    3. Fresh fetch from CelesTrak (5 s timeout, then written to cache).
    4. Offline snapshot committed in the repo.
    """
    mem_key = (str(CACHE_PATH), str(SNAPSHOT_PATH))
    now_mono = time.monotonic()
    mem_hit = _MEM_CATALOG.get(mem_key)
    if mem_hit is not None and (now_mono - mem_hit[0]) < _MEM_CACHE_TTL_S:
        return mem_hit[1]

    # 1. Fresh cache
    if _cache_is_fresh():
        log.info("Using fresh TLE cache: %s", CACHE_PATH)
        try:
            gp_list = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            entries = _parse_entries(gp_list)
            log.info("Loaded %d satellites from cache.", len(entries))
            _MEM_CATALOG[mem_key] = (now_mono, entries)
            return entries
        except Exception as exc:
            log.warning("Cache read failed (%s); will fetch.", exc)

    # 2. Fetch from CelesTrak
    log.info("Fetching TLE catalog from CelesTrak...")
    try:
        resp = httpx.get(CELESTRAK_URL, timeout=5.0)
        resp.raise_for_status()
        gp_list = resp.json()
        _DATA.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(
            json.dumps(gp_list, separators=(",", ":")), encoding="utf-8"
        )
        log.info("Fetched and cached %d objects.", len(gp_list))
        entries = _parse_entries(gp_list)
        log.info("Parsed %d valid satellites.", len(entries))
        _MEM_CATALOG[mem_key] = (now_mono, entries)
        return entries
    except Exception as exc:
        log.warning("CelesTrak fetch failed (%s); falling back to snapshot.", exc)

    # 3. Offline snapshot fallback
    log.info("Using offline snapshot: %s", SNAPSHOT_PATH)
    gp_list = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    entries = _parse_entries(gp_list)
    log.info("Loaded %d satellites from snapshot.", len(entries))
    _MEM_CATALOG[mem_key] = (now_mono, entries)
    return entries


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format="%(levelname)s: %(message)s")
    t0 = time.perf_counter()
    catalog = load_catalog()
    elapsed = time.perf_counter() - t0
    print(f"\nLoaded {len(catalog)} satellites in {elapsed:.2f}s.")
    # Show first 5
    for entry in catalog[:5]:
        print(f"  NORAD {entry.norad:6d}  {entry.name}")
