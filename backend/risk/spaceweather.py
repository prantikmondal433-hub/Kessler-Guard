"""Space-weather fetcher and drag-uncertainty heuristic.

NOTE: The drag_factor computed here is an engineering heuristic for
atmospheric-density uncertainty, not a calibrated thermospheric density model.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any

import httpx

from backend.models import SpaceWeather
from backend.risk import config

CACHE_PATH = Path(__file__).resolve().parents[1] / "data" / "spaceweather_cache.json"


def _clamp(value: float, low: float, high: float) -> float:
    """Clamp a float to [low, high]."""
    return max(low, min(high, value))


def classify_weather(kp: float) -> str:
    """Map planetary Kp index to QUIET, ACTIVE, or STORM."""
    if kp >= config.KP_STORM_MIN:
        return "STORM"
    if kp >= config.KP_ACTIVE_MIN:
        return "ACTIVE"
    return "QUIET"


def compute_drag_factor(f107: float, kp: float) -> float:
    """Compute bounded drag-uncertainty multiplier from F10.7 and Kp."""
    raw = (1.0 + 0.004 * max(f107 - 100.0, 0.0)) * (1.0 + 0.12 * max(kp, 0.0))
    return round(_clamp(raw, config.DRAG_FACTOR_MIN, config.DRAG_FACTOR_MAX), 3)


def _now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 Z format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _build_weather(f107: float, kp: float, source: str, updated_iso: str | None = None) -> SpaceWeather:
    """Construct a SpaceWeather model from raw indices."""
    return SpaceWeather(
        f107=round(float(f107), 2),
        kp=round(float(kp), 2),
        status=classify_weather(float(kp)),
        drag_factor=compute_drag_factor(float(f107), float(kp)),
        source=source,
        updated_iso=updated_iso or _now_iso(),
    )


def _parse_f107(payload: Any) -> float:
    """Defensively extract F10.7 solar flux from NOAA SWPC JSON."""
    items = payload if isinstance(payload, list) else [payload]
    for item in reversed(items):
        if isinstance(item, dict):
            for key in ("flux", "Flux", "f107"):
                if key in item and item[key] is not None:
                    return float(item[key])
    raise ValueError("Missing F10.7 flux field in NOAA response")


def _parse_kp(payload: Any) -> float:
    """Defensively extract latest Kp index from NOAA SWPC JSON."""
    items = payload if isinstance(payload, list) else [payload]
    for item in reversed(items):
        if isinstance(item, dict):
            for key in ("estimated_kp", "kp_index", "Kp"):
                if key in item and item[key] is not None:
                    return float(item[key])
    raise ValueError("Missing Kp field in NOAA response")


def _read_cache(max_age_seconds: int | None) -> SpaceWeather | None:
    """Read cached space weather if present and optionally within max_age_seconds."""
    if not CACHE_PATH.exists():
        return None
    if max_age_seconds is not None:
        age = time.time() - CACHE_PATH.stat().st_mtime
        if age > max_age_seconds:
            return None
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        data["source"] = "cached"
        return SpaceWeather(**data)
    except Exception:
        return None


def _write_cache(weather: SpaceWeather) -> None:
    """Persist space weather snapshot to backend/data/spaceweather_cache.json."""
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(weather.model_dump_json(indent=2), encoding="utf-8")
    except Exception:
        pass


def get_space_weather(mode: str = "live") -> SpaceWeather:
    """Return live, cached, or simulated space-weather conditions."""
    normalized = mode.strip().lower()
    if normalized == "storm":
        return _build_weather(config.STORM_F107, config.STORM_KP, source="simulated")
    if normalized == "quiet":
        return _build_weather(config.QUIET_F107, config.QUIET_KP, source="simulated")

    fresh = _read_cache(max_age_seconds=config.SPACEWEATHER_CACHE_TTL_SECONDS)
    if fresh is not None:
        return fresh

    try:
        with httpx.Client(timeout=5.0) as client:
            f107_resp = client.get(config.NOAA_F107_URL)
            f107_resp.raise_for_status()
            kp_resp = client.get(config.NOAA_KP_URL)
            kp_resp.raise_for_status()
        f107 = _parse_f107(f107_resp.json())
        kp = _parse_kp(kp_resp.json())
        live = _build_weather(f107, kp, source="live")
        _write_cache(live)
        return live
    except Exception:
        stale = _read_cache(max_age_seconds=None)
        if stale is not None:
            return stale
        return _build_weather(config.DEFAULT_F107, config.DEFAULT_KP, source="cached")


if __name__ == "__main__":
    print("Live/cached:", get_space_weather("live").model_dump())
    print("Storm sim:", get_space_weather("storm").model_dump())
