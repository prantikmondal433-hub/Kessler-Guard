"""Simplified near-circular avoidance burn planner for CubeSat decision support.

NOTE: Uses the first-order Clohessy-Wiltshire along-track drift approximation
(delta_s ≈ 3 * dv * t). This is decision support, not flight software.
"""

from datetime import datetime, timedelta, timezone
import math

from backend.models import BurnResult, Conjunction
from backend.risk import config
from backend.risk.risk import estimate_pc

G0 = 9.80665
CANDIDATE_LEAD_HOURS = (6.0, 12.0, 18.0, 24.0, 30.0)


def _propellant_grams(dv_ms: float, propulsion: str) -> float:
    """Compute propellant mass in grams via the Tsiolkovsky rocket equation."""
    preset = config.PROPULSION_PRESETS.get(propulsion, config.PROPULSION_PRESETS[config.DEFAULT_PROPULSION])
    isp_s = float(preset["isp_s"])
    mass_kg = config.SPACECRAFT_MASS_KG
    prop_kg = mass_kg * (1.0 - math.exp(-max(dv_ms, 0.0) / (isp_s * G0)))
    return prop_kg * 1000.0


def _parse_tca(tca_iso: str) -> datetime:
    """Parse UTC ISO-8601 TCA string into an aware datetime."""
    try:
        return datetime.fromisoformat(tca_iso.replace("Z", "+00:00"))
    except Exception:
        return datetime.now(timezone.utc) + timedelta(hours=24)


def plan_burn(
    conjunction: Conjunction,
    propulsion: str = config.DEFAULT_PROPULSION,
    target_miss_km: float = config.TARGET_MISS_KM,
) -> BurnResult:
    """Select the fuel-optimal along-track burn lead time using dv ≈ shift / (3 * t)."""
    tca_dt = _parse_tca(conjunction.tca_iso)
    hours_to_tca = max(2.5, (tca_dt - datetime.now(timezone.utc)).total_seconds() / 3600.0)
    max_lead_h = max(2.0, hours_to_tca - 2.0)

    valid_leads = [h for h in CANDIDATE_LEAD_HOURS if h <= max_lead_h]
    if not valid_leads:
        valid_leads = [round(max_lead_h, 2)]

    shift_m = max((target_miss_km - conjunction.miss_km) * 1000.0, 0.0)

    options: list[dict] = []
    for lead_h in valid_leads:
        t_sec = lead_h * 3600.0
        dv_ms = shift_m / (3.0 * t_sec)
        fuel_g = _propellant_grams(dv_ms, propulsion)
        options.append({"lead_h": lead_h, "dv_ms": dv_ms, "fuel_g": fuel_g})

    best = min(options, key=lambda opt: opt["fuel_g"])
    shortest = min(options, key=lambda opt: opt["lead_h"])

    best_lead_h = float(best["lead_h"])
    best_dv = float(best["dv_ms"])
    best_fuel = float(best["fuel_g"])
    naive_fuel = float(shortest["fuel_g"])
    saved_pct = round((1.0 - best_fuel / naive_fuel) * 100.0, 1) if naive_fuel > 0 else 0.0

    burn_dt = tca_dt - timedelta(hours=best_lead_h)
    burn_time_iso = burn_dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    new_miss_km = max(target_miss_km, conjunction.miss_km)
    pc_after, _ = estimate_pc(
        miss_km=new_miss_km,
        rel_speed_kms=conjunction.rel_speed_kms,
        tle_age_days=1.0,
    )

    alternatives = [
        {
            "label": f"T-{opt['lead_h']:g}h",
            "dv_ms": round(opt["dv_ms"], 4),
            "fuel_g": round(opt["fuel_g"], 3),
            "note": "earlier burn = less fuel but based on older data; re-check with a fresh TLE before burning",
        }
        for opt in options
        if opt["lead_h"] != best_lead_h
    ]

    return BurnResult(
        conjunction_id=conjunction.id,
        dv_ms=round(best_dv, 4),
        direction="along-track",
        burn_time_iso=burn_time_iso,
        fuel_g=round(best_fuel, 3),
        pc_before=conjunction.pc,
        pc_after=pc_after,
        new_conjunctions=[],
        burn_lead_h=best_lead_h,
        fuel_naive_g=round(naive_fuel, 3),
        fuel_saved_pct=saved_pct,
        propulsion=propulsion,
        alternatives=alternatives,
    )
