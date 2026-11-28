"""FastAPI entrypoint for Kessler Guard (Phase 1/L5 mock-backed server)."""

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

try:
    from backend.models import BurnResult, Conjunction, SatRef, SpaceWeather
except ImportError:  # pragma: no cover - supports running from backend/
    from models import BurnResult, Conjunction, SatRef, SpaceWeather

MOCK_DIR = Path(__file__).resolve().parent / "mock"
USE_MOCK = os.getenv("USE_MOCK", "true").lower() in {"1", "true", "yes"}

app = FastAPI(title="Kessler Guard API", version="0.2.0")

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


@app.get("/health")
def health() -> dict[str, bool]:
    """Return service health status."""
    return {"ok": True}


@app.get("/satellites", response_model=list[SatRef])
def get_satellites() -> list[SatRef]:
    """Return popular satellites for the selector dropdown."""
    if not USE_MOCK:
        raise HTTPException(status_code=501, detail="Real screening not wired yet.")
    return [SatRef(**item) for item in _load_mock("satellites.json")]


@app.get("/spaceweather", response_model=SpaceWeather)
def get_spaceweather(
    simulate: str = Query("live", pattern="^(live|storm|quiet)$"),
) -> SpaceWeather:
    """Return current or simulated space-weather conditions."""
    if not USE_MOCK:
        raise HTTPException(status_code=501, detail="Real space weather not wired yet.")
    if simulate == "storm":
        return SpaceWeather(**_load_mock("spaceweather_storm.json"))
    data = _load_mock("spaceweather.json")
    if simulate == "quiet":
        data["f107"] = 80.0
        data["kp"] = 1.0
        data["drag_factor"] = 1.12
        data["source"] = "simulated"
    return SpaceWeather(**data)


@app.get("/conjunctions", response_model=list[Conjunction])
def get_conjunctions(
    norad_id: int = Query(25544, description="Primary satellite NORAD ID"),
    hours: int = Query(72, ge=1, le=168, description="Lookahead window in hours"),
    weather: str = Query("live", pattern="^(live|storm|quiet)$"),
) -> list[Conjunction]:
    """Return predicted close approaches for the selected satellite."""
    if not USE_MOCK:
        raise HTTPException(status_code=501, detail="Real screening not wired yet.")
    _ = (norad_id, hours)
    filename = "conjunctions_storm.json" if weather == "storm" else "conjunctions.json"
    return [Conjunction(**item) for item in _load_mock(filename)]


@app.get("/orbit/{norad_id}")
def get_orbit(
    norad_id: int,
    minutes: int = Query(100, ge=10, le=300, description="Orbit track duration"),
) -> list[dict[str, Any]]:
    """Return predicted geodetic orbit track points."""
    if not USE_MOCK:
        raise HTTPException(status_code=501, detail="Real orbit track not wired yet.")
    _ = (norad_id, minutes)
    return _load_mock("orbit.json")


@app.post("/burn", response_model=BurnResult)
def post_burn(req: BurnRequest) -> BurnResult:
    """Plan an avoidance burn for a given conjunction ID."""
    if not USE_MOCK:
        raise HTTPException(status_code=501, detail="Real burn planner not wired yet.")
    data = _load_mock("burn.json")
    data["conjunction_id"] = req.conjunction_id
    return BurnResult(**data)


@app.get("/demo", response_model=list[Conjunction])
def get_demo() -> list[Conjunction]:
    """Return seeded demo scenario with a guaranteed HIGH-risk event."""
    if not USE_MOCK:
        raise HTTPException(status_code=501, detail="Real demo scenario not wired yet.")
    return [Conjunction(**item) for item in _load_mock("demo.json")]
