"""Seeded demo conjunction scenario with storm-escalation support."""

from datetime import datetime, timedelta, timezone

from backend.models import Conjunction, SpaceWeather
from backend.risk.build import build_conjunctions
from backend.risk.spaceweather import get_space_weather


def demo_conjunctions(weather: str | SpaceWeather = "live") -> list[Conjunction]:
    """Return synthetic demo conjunctions: one HIGH and one WATCH that escalates under storm."""
    sw = weather if isinstance(weather, SpaceWeather) else get_space_weather(weather)
    now = datetime.now(timezone.utc).replace(microsecond=0)

    primary_info = {
        "norad": 25544,
        "name": "ISS (ZARYA)",
        "altitude_km": 550.0,
        "bstar": 1.0e-4,
        "tle_age_days": 0.4,
    }
    raw_events = [
        {
            "sat_b": {"norad": 99901, "name": "DEMO-DEBRIS-ALPHA"},
            "tca_iso": (now + timedelta(hours=24)).isoformat().replace("+00:00", "Z"),
            "miss_km": 0.35,
            "rel_speed_kms": 12.1,
        },
        {
            "sat_b": {"norad": 99902, "name": "DEMO-ROCKET-STAGE"},
            "tca_iso": (now + timedelta(hours=36)).isoformat().replace("+00:00", "Z"),
            "miss_km": 0.55,
            "rel_speed_kms": 9.5,
        },
    ]

    conjs = build_conjunctions(raw_events, primary_info, sw)
    for c in conjs:
        c.id = c.id.replace("conj-", "demo-", 1)
        c.explain = f"Demo mode: {c.explain}"
    return conjs


if __name__ == "__main__":
    for mode in ("quiet", "storm"):
        items = demo_conjunctions(mode)
        print(mode.upper(), [(c.sat_b.name, c.level, f"{c.pc:.2e}") for c in items])
