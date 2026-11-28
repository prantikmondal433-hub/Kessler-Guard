"""Unit tests for backend/risk (space weather, Pc estimation, conjunction builder)."""

import math

from backend.risk import config
from backend.risk.build import build_conjunctions
from backend.risk.fake_input import FAKE_PRIMARY_INFO, FAKE_RAW_EVENTS
from backend.risk.risk import classify, estimate_pc
from backend.risk.spaceweather import get_space_weather


def test_bigger_miss_gives_smaller_pc() -> None:
    """Increasing miss distance monotonically reduces estimated Pc."""
    pc_close, _ = estimate_pc(0.5, 10.0, 0.5, altitude_km=500.0, bstar=1e-4, drag_factor=1.0)
    pc_far, _ = estimate_pc(2.5, 10.0, 0.5, altitude_km=500.0, bstar=1e-4, drag_factor=1.0)
    assert pc_far < pc_close


def test_pc_never_exceeds_conservative_bound() -> None:
    """Estimated Pc is bounded by the analytical maximum R^2 / (d^2 * e)."""
    miss_km = 0.8
    bound = (config.HARD_BODY_RADIUS_KM ** 2) / ((miss_km ** 2) * math.e)
    for drag in (1.0, 2.5, 6.0):
        pc, _ = estimate_pc(miss_km, 11.0, 3.0, altitude_km=350.0, bstar=3e-4, drag_factor=drag)
        assert pc <= bound + 1e-12


def test_storm_gives_larger_sigma_than_quiet() -> None:
    """Storm space weather produces higher drag factor and larger sigma_km."""
    quiet = get_space_weather("quiet")
    storm = get_space_weather("storm")
    assert storm.status == "STORM"
    assert storm.drag_factor > quiet.drag_factor

    _, sigma_quiet = estimate_pc(1.0, 10.0, 1.0, altitude_km=420.0, bstar=1e-4, drag_factor=quiet.drag_factor)
    _, sigma_storm = estimate_pc(1.0, 10.0, 1.0, altitude_km=420.0, bstar=1e-4, drag_factor=storm.drag_factor)
    assert sigma_storm > sigma_quiet


def test_watch_event_escalates_to_high_under_storm() -> None:
    """A WATCH event in quiet weather escalates to HIGH under simulated storm."""
    quiet = get_space_weather("quiet")
    storm = get_space_weather("storm")

    quiet_conjs = {c.sat_b.name: c for c in build_conjunctions(FAKE_RAW_EVENTS, FAKE_PRIMARY_INFO, quiet)}
    storm_conjs = {c.sat_b.name: c for c in build_conjunctions(FAKE_RAW_EVENTS, FAKE_PRIMARY_INFO, storm)}

    assert quiet_conjs["ROCKET-BODY-02"].level == "WATCH"
    assert storm_conjs["ROCKET-BODY-02"].level == "HIGH"
    assert "Elevated solar activity" in storm_conjs["ROCKET-BODY-02"].explain


def test_outputs_sorted_and_labeled_estimated() -> None:
    """Built conjunctions are sorted by Pc descending and labeled as estimated."""
    quiet = get_space_weather("quiet")
    conjs = build_conjunctions(FAKE_RAW_EVENTS, FAKE_PRIMARY_INFO, quiet)
    pcs = [c.pc for c in conjs]
    assert pcs == sorted(pcs, reverse=True)
    for c in conjs:
        assert "estimated" in c.explain.lower()
        assert c.level == classify(c.pc)
        assert c.sigma_km is not None
        assert c.sigma_note is not None
