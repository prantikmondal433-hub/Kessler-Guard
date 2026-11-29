"""FastAPI entrypoint for Kessler Guard (with shared 72h catalog propagation cache)."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
import time
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

try:
    from backend.models import BurnResult, Conjunction, SatRef, SpaceWeather
    from backend.risk.build import build_conjunctions
    from backend.risk.burn import plan_burn
    from backend.risk.demo import demo_conjunctions
    from backend.risk.rescreen import rescreen_after_burn
    from backend.risk.spaceweather import get_space_weather
    from backend.screening.data_loader import load_catalog
    from backend.screening.propagate import EARTH_RADIUS_KM, build_time_grid, propagate_catalog
    from backend.screening.screen import COARSE_STEP_S, _jd_to_datetime, _sgp4_at, find_conjunctions, screen_track
    from backend.screening.tracks import orbit_track, popular_satellites
except ImportError:  # pragma: no cover - supports running from backend/
    from models import BurnResult, Conjunction, SatRef, SpaceWeather
    from risk.build import build_conjunctions
    from risk.burn import plan_burn
    from risk.demo import demo_conjunctions
    from risk.rescreen import rescreen_after_burn
    from risk.spaceweather import get_space_weather
    from screening.data_loader import load_catalog
    from screening.propagate import EARTH_RADIUS_KM, build_time_grid, propagate_catalog
    from screening.screen import COARSE_STEP_S, _jd_to_datetime, _sgp4_at, find_conjunctions, screen_track
    from screening.tracks import orbit_track, popular_satellites

MOCK_DIR = Path(__file__).resolve().parent / "mock"
SCREENING_CACHE_TTL_S = 600.0
MAX_CACHED_HOURS = 72

_SCREENING_CACHE: dict[tuple[int, int], tuple[float, dict[str, Any]]] = {}
_CATALOG_PROP_CACHE: dict[str, Any] = {}
_ORBIT_CACHE: dict[tuple[int, int], tuple[float, list[dict[str, Any]]]] = {}
_CONJUNCTION_CACHE: dict[str, Conjunction] = {}
_PROP_LOCK = threading.Lock()


def _use_mock() -> bool:
    """Check whether mock mode is enabled via USE_MOCK env var."""
    return os.getenv("USE_MOCK", "false").lower() in {"1", "true", "yes"}


app = FastAPI(title="Kessler Guard API", version="0.3.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BurnRequest(BaseModel):
    """Request payload for planning an avoidance burn."""

    conjunction_id: str


def _load_mock(filename: str) -> Any:
    """Load a JSON fixture from backend/mock."""
    path = MOCK_DIR / filename
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _get_propagated_catalog() -> dict[str, Any]:
    """Propagate the full 72h catalog once and cache it for 10 minutes."""
    now_mono = time.monotonic()
    if _CATALOG_PROP_CACHE and (now_mono - _CATALOG_PROP_CACHE["ts"]) < SCREENING_CACHE_TTL_S:
        return _CATALOG_PROP_CACHE

    with _PROP_LOCK:
        now_mono = time.monotonic()
        if _CATALOG_PROP_CACHE and (now_mono - _CATALOG_PROP_CACHE["ts"]) < SCREENING_CACHE_TTL_S:
            return _CATALOG_PROP_CACHE

        catalog = load_catalog()
        start = datetime.now(timezone.utc)
        jd_arr, fr_arr, dt_list = build_time_grid(start, hours=MAX_CACHED_HOURS, step_seconds=COARSE_STEP_S)
        prop_result = propagate_catalog([e.satrec for e in catalog], jd_arr, fr_arr)

        catalog_meta = [
            {"norad": catalog[vi].norad, "name": catalog[vi].name, "satrec": catalog[vi].satrec}
            for vi in prop_result.valid_indices
        ]
        norad_to_pos_idx = {catalog[vi].norad: pos_idx for pos_idx, vi in enumerate(prop_result.valid_indices)}
        norad_to_entry = {e.norad: e for e in catalog}

        _CATALOG_PROP_CACHE.clear()
        _CATALOG_PROP_CACHE.update({
            "ts": time.monotonic(),
            "start": start,
            "dt_list": dt_list,
            "positions": prop_result.positions,
            "catalog_meta": catalog_meta,
            "norad_to_pos_idx": norad_to_pos_idx,
            "norad_to_entry": norad_to_entry,
        })
        return _CATALOG_PROP_CACHE


@app.on_event("startup")
def _prewarm_catalog_on_startup() -> None:
    """Pre-warm the 72h propagated catalog in the background so dropdowns are fast."""
    if not _use_mock():
        threading.Thread(target=_get_propagated_catalog, daemon=True).start()


def _fast_find_conjunctions(norad_id: int, hours: int) -> dict[str, Any]:
    """Screen one satellite using the shared propagated catalog (fast dropdown switches)."""
    if hours > MAX_CACHED_HOURS:
        return find_conjunctions(norad_id, hours=hours)

    cache = _get_propagated_catalog()
    entry = cache["norad_to_entry"].get(norad_id)
    if entry is None:
        raise ValueError(f"NORAD {norad_id} not found in catalog.")
    pos_idx = cache["norad_to_pos_idx"].get(norad_id)
    if pos_idx is None:
        raise ValueError(f"NORAD {norad_id} propagation failed — object may have decayed.")

    n_steps = min(len(cache["dt_list"]), max(2, int(hours * 3600 / COARSE_STEP_S) + 1))
    times = cache["dt_list"][:n_steps]
    cat_positions = cache["positions"][:, :n_steps, :]
    prim_positions = cat_positions[pos_idx]

    conjunctions = screen_track(
        primary_track=prim_positions,
        times=times,
        catalog_positions=cat_positions,
        catalog_meta=cache["catalog_meta"],
        exclude_norad={norad_id},
        primary_satrec=entry.satrec,
    )

    epoch_dt = _jd_to_datetime(entry.satrec.jdsatepoch, entry.satrec.jdsatepochF)
    tle_age_days = (datetime.now(timezone.utc) - epoch_dt).total_seconds() / 86400.0
    if conjunctions:
        tca_dt = datetime.strptime(conjunctions[0]["tca_iso"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        pos_at_tca, _ = _sgp4_at(entry.satrec, tca_dt)
        altitude_km = float(np.linalg.norm(pos_at_tca) - EARTH_RADIUS_KM)
    else:
        pos_now, _ = _sgp4_at(entry.satrec, cache["start"])
        altitude_km = float(np.linalg.norm(pos_now) - EARTH_RADIUS_KM)

    return {
        "primary_info": {
            "norad": entry.norad,
            "name": entry.name,
            "altitude_km": altitude_km,
            "bstar": float(entry.satrec.bstar),
            "tle_age_days": tle_age_days,
        },
        "conjunctions": conjunctions,
    }


def _cached_find_conjunctions(norad_id: int, hours: int) -> dict[str, Any]:
    """Return cached screening result if <10 min old, else compute via shared catalog."""
    key = (norad_id, hours)
    now = time.monotonic()
    entry = _SCREENING_CACHE.get(key)
    if entry is not None and (now - entry[0]) < SCREENING_CACHE_TTL_S:
        return entry[1]
    result = _fast_find_conjunctions(norad_id, hours)
    _SCREENING_CACHE[key] = (now, result)
    return result


@app.get("/health")
def health() -> dict[str, bool]:
    """Return service health status."""
    return {"ok": True}


@app.get("/satellites", response_model=list[SatRef])
def get_satellites() -> list[SatRef]:
    """Return popular satellites for the selector dropdown."""
    if _use_mock():
        return [SatRef(**item) for item in _load_mock("satellites.json")]
    return [SatRef(**item) for item in popular_satellites()]


@app.get("/spaceweather", response_model=SpaceWeather)
def get_spaceweather(
    simulate: str = Query("live", pattern="^(live|storm|quiet)$"),
) -> SpaceWeather:
    """Return current or simulated space-weather conditions."""
    if _use_mock():
        if simulate == "storm":
            return SpaceWeather(**_load_mock("spaceweather_storm.json"))
        data = _load_mock("spaceweather.json")
        if simulate == "quiet":
            data["f107"] = 80.0
            data["kp"] = 1.0
            data["drag_factor"] = 1.12
            data["source"] = "simulated"
        return SpaceWeather(**data)
    return get_space_weather(mode=simulate)


@app.get("/conjunctions", response_model=list[Conjunction])
def get_conjunctions(
    norad_id: int = Query(25544, description="Primary satellite NORAD ID"),
    hours: int = Query(72, ge=1, le=168, description="Lookahead window in hours"),
    weather: str = Query("live", pattern="^(live|storm|quiet)$"),
) -> list[Conjunction]:
    """Return predicted close approaches for the selected satellite."""
    if _use_mock():
        filename = "conjunctions_storm.json" if weather == "storm" else "conjunctions.json"
        conjs = [Conjunction(**item) for item in _load_mock(filename)]
    else:
        try:
            screening_res = _cached_find_conjunctions(norad_id, hours)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        sw = get_space_weather(mode=weather)
        conjs = build_conjunctions(
            screening_res["conjunctions"],
            screening_res["primary_info"],
            sw,
        )

    for c in conjs:
        _CONJUNCTION_CACHE[c.id] = c
    return conjs


@app.get("/orbit/{norad_id}")
def get_orbit(
    norad_id: int,
    minutes: int = Query(100, ge=10, le=300, description="Orbit track duration"),
) -> list[dict[str, Any]]:
    """Return predicted geodetic orbit track points."""
    if _use_mock():
        return _load_mock("orbit.json")
    key = (norad_id, minutes)
    now_mono = time.monotonic()
    cached = _ORBIT_CACHE.get(key)
    if cached is not None and (now_mono - cached[0]) < SCREENING_CACHE_TTL_S:
        return cached[1]
    try:
        pts = orbit_track(norad_id, minutes=minutes)
        _ORBIT_CACHE[key] = (now_mono, pts)
        return pts
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/burn", response_model=BurnResult)
def post_burn(req: BurnRequest) -> BurnResult:
    """Plan an avoidance burn for a given conjunction ID."""
    if _use_mock():
        data = _load_mock("burn.json")
        data["conjunction_id"] = req.conjunction_id
        return BurnResult(**data)

    conj = _CONJUNCTION_CACHE.get(req.conjunction_id)
    if conj is None:
        fallback_items = demo_conjunctions("live") + [
            Conjunction(**item) for item in (_load_mock("demo.json") + _load_mock("conjunctions.json"))
        ]
        for item in fallback_items:
            _CONJUNCTION_CACHE[item.id] = item
        conj = _CONJUNCTION_CACHE.get(req.conjunction_id)
    if conj is None:
        raise HTTPException(status_code=404, detail=f"Conjunction {req.conjunction_id} not found.")

    result = plan_burn(conj)
    result.new_conjunctions = rescreen_after_burn(result, conj)
    return result


@app.get("/demo", response_model=list[Conjunction])
def get_demo(
    weather: str = Query("live", pattern="^(live|storm|quiet)$"),
) -> list[Conjunction]:
    """Return seeded demo scenario with a guaranteed HIGH-risk event."""
    if _use_mock():
        conjs = [Conjunction(**item) for item in _load_mock("demo.json")]
    else:
        conjs = demo_conjunctions(weather=weather)
    for c in conjs:
        _CONJUNCTION_CACHE[c.id] = c
    return conjs
