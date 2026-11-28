"""Estimated collision probability (Pc), risk classification, and plain-English explanations."""

from datetime import datetime, timezone
import math

from backend.risk import config


def _clamp(value: float, low: float, high: float) -> float:
    """Clamp a float to [low, high]."""
    return max(low, min(high, value))


def estimate_pc(
    miss_km: float,
    rel_speed_kms: float,
    tle_age_days: float,
    altitude_km: float = 420.0,
    bstar: float = 1e-4,
    drag_factor: float = 1.0,
) -> tuple[float, float]:
    """Return (estimated_pc, sigma_km) using a circular Gaussian model with a conservative upper bound.

    When sigma > miss_km / sqrt(2), Pc is evaluated at sigma_eff = miss_km / sqrt(2),
    which is the mathematical maximum of (R^2 / (2*sigma^2)) * exp(-d^2 / (2*sigma^2))
    for a given miss distance d, preventing large uncertainty from artificially lowering Pc.
    """
    _ = rel_speed_kms  # Reserved for future 3D covariance projection
    alt_factor = _clamp(
        math.exp((config.ALT_FACTOR_REF_KM - altitude_km) / config.ALT_FACTOR_SCALE_KM),
        config.ALT_FACTOR_MIN,
        config.ALT_FACTOR_MAX,
    )
    bstar_factor = _clamp(
        math.sqrt(abs(bstar) / config.BSTAR_REF),
        config.BSTAR_FACTOR_MIN,
        config.BSTAR_FACTOR_MAX,
    )
    sigma_km = (
        config.SIGMA_BASE_KM
        + config.SIGMA_GROWTH_PER_DAY_KM
        * max(tle_age_days, 0.0)
        * max(drag_factor, 1.0)
        * alt_factor
        * bstar_factor
    )

    d = max(miss_km, 1e-6)
    sigma_bound = d / math.sqrt(2.0)
    sigma_eff = min(sigma_km, sigma_bound) if sigma_km > sigma_bound else sigma_km

    r_sq = config.HARD_BODY_RADIUS_KM ** 2
    two_var = 2.0 * (sigma_eff ** 2)
    pc = (r_sq / two_var) * math.exp(-(d ** 2) / two_var)
    pc = _clamp(pc, 0.0, 1.0)
    return pc, round(sigma_km, 4)


def classify(pc: float) -> str:
    """Classify estimated collision probability into HIGH, WATCH, or LOW."""
    if pc >= config.PC_HIGH_THRESHOLD:
        return "HIGH"
    if pc >= config.PC_WATCH_THRESHOLD:
        return "WATCH"
    return "LOW"


def _hours_until(tca_iso: str) -> int | None:
    """Compute rounded hours from now until tca_iso, or None if unparseable."""
    try:
        tca = datetime.fromisoformat(tca_iso.replace("Z", "+00:00"))
        delta_h = (tca - datetime.now(timezone.utc)).total_seconds() / 3600.0
        return max(0, round(delta_h))
    except Exception:
        return None


def explain(
    sat_a_name: str,
    sat_b_name: str,
    miss_km: float,
    tca_iso: str,
    pc: float,
    weather_status: str = "QUIET",
) -> str:
    """Build a plain-English risk sentence with estimated '1 in N' odds."""
    odds_n = max(1, round(1.0 / pc)) if pc > 0 else 1_000_000_000
    hours = _hours_until(tca_iso)
    when = f"in {hours} hours" if hours is not None else f"at {tca_iso}"
    sentence = (
        f"{sat_b_name} may pass {miss_km:.2f} km from {sat_a_name} {when} "
        f"(estimated risk 1 in {odds_n:,})."
    )
    if weather_status.upper() != "QUIET":
        sentence += " Elevated solar activity increases drag uncertainty."
    return sentence
