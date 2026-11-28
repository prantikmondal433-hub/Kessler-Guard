"""FastAPI entrypoint for Kessler Guard (L3: real screening, risk, spaceweather, orbit, satellites)."""

import json
import os
from pathlib import Path
import time
from typing import Any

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
    from backend.screening.screen import find_conjunctions
    from backend.screening.tracks import orbit_track, popular_satellites
except ImportError:  # pragma: no cover - supports running from backend/
    from models import BurnResult, Conjunction, SatRef, SpaceWeather
    from risk.build import build_conjunctions
    from risk.burn import plan_burn
    from risk.demo import demo_conjunctions
    from risk.rescreen import rescreen_after_burn
    from risk.spaceweather import get_space_weather
    from screening.screen import find_conjunctions
    from screening.tracks import orbit_track, popular_satellites

MOCK_DIR = Path(__file__).resolve().parent / "mock"
SCREENING_CACHE_TTL_S = 600.0

_SCREENING_CACHE: dict[tuple[int, int], tuple[float, dict[str, Any]]] = {}
_CONJUNCTION_CACHE: dict[str, Conjunction] = {}


def _use_mock() -> bool:
    """Check whether mock mode is enabled via USE_MOCK env var."""
    return os.getenv("USE_MOCK", "false").lower() in {"1", "true", "yes"}


app = FastAPI(title="Kessler Guard API", version="0.3.0")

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


def _cached_find_conjunctions(norad_id: int, hours: int) -> dict[str, Any]:
    """Return cached find_conjunctions result if <10 min old, else compute and cache."""
    key = (norad_id, hours)
    now = time.monotonic()
    entry = _SCREENING_CACHE.get(key)
    if entry is not None and (now - entry[0]) < SCREENING_CACHE_TTL_S:
        return entry[1]
    result = find_conjunctions(norad_id, hours=hours)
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
    try:
        return orbit_track(norad_id, minutes=minutes)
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
