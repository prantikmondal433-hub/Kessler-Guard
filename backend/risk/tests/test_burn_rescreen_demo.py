"""Unit tests for lite burn planner, re-screening, and demo scenario."""

from backend.risk.burn import _propellant_grams, plan_burn
from backend.risk.demo import demo_conjunctions
from backend.risk.rescreen import rescreen_after_burn


def test_burn_lowers_pc_and_saves_fuel() -> None:
    """Planning a burn lowers estimated Pc and saves fuel vs shortest lead time."""
    high_conj = demo_conjunctions("quiet")[0]
    result = plan_burn(high_conj, propulsion="cold_gas", target_miss_km=5.0)
    assert result.pc_after < result.pc_before
    assert result.dv_ms > 0.0
    assert result.fuel_g > 0.0
    assert result.fuel_naive_g is not None and result.fuel_g <= result.fuel_naive_g
    assert result.fuel_saved_pct is not None and result.fuel_saved_pct > 0.0
    assert len(result.alternatives) >= 1


def test_dv_falls_as_lead_time_grows_and_fuel_grows_with_dv() -> None:
    """Earlier burns require less dv, and larger dv requires more propellant."""
    high_conj = demo_conjunctions("quiet")[0]
    result = plan_burn(high_conj, propulsion="cold_gas", target_miss_km=5.0)
    # Best option is the longest lead time, so its dv is smaller than every earlier alternative
    for alt in result.alternatives:
        assert result.dv_ms <= alt["dv_ms"]
        assert result.fuel_g <= alt["fuel_g"]

    assert _propellant_grams(0.05, "cold_gas") < _propellant_grams(0.5, "cold_gas")
    assert _propellant_grams(0.1, "electric") < _propellant_grams(0.1, "cold_gas")


def test_demo_conjunctions_escalate_under_storm() -> None:
    """Demo mode labels every item and escalates the WATCH event to HIGH under storm."""
    quiet = {c.sat_b.name: c for c in demo_conjunctions("quiet")}
    storm = {c.sat_b.name: c for c in demo_conjunctions("storm")}

    assert quiet["DEMO-DEBRIS-ALPHA"].level == "HIGH"
    assert quiet["DEMO-ROCKET-STAGE"].level == "WATCH"
    assert storm["DEMO-ROCKET-STAGE"].level == "HIGH"
    for c in storm.values():
        assert "Demo mode:" in c.explain


def test_rescreen_after_burn_handles_demo() -> None:
    """Re-screening a demo conjunction returns a clean list."""
    high_conj = demo_conjunctions("quiet")[0]
    burn = plan_burn(high_conj)
    new_conjs = rescreen_after_burn(burn, high_conj)
    assert new_conjs == []
