"""Quick smoke test for all Kessler Guard API endpoints (real + mock fallback)."""

import os

from backend.main import (
    BurnRequest,
    get_conjunctions,
    get_demo,
    get_orbit,
    get_satellites,
    get_spaceweather,
    health,
    post_burn,
)


def run_smoke_test() -> None:
    """Call every endpoint in real mode (including /burn and /demo with storm)."""
    os.environ["USE_MOCK"] = "false"

    assert health()["ok"] is True

    sw_storm = get_spaceweather(simulate="storm")
    assert sw_storm.status == "STORM"

    sats = get_satellites()
    assert len(sats) >= 10

    orbit = get_orbit(25544, minutes=100)
    assert len(orbit) > 0

    conj = get_conjunctions(norad_id=25544, hours=1, weather="quiet")
    assert isinstance(conj, list)

    demo_quiet = {c.sat_b.name: c for c in get_demo(weather="quiet")}
    demo_storm = {c.sat_b.name: c for c in get_demo(weather="storm")}
    assert demo_quiet["DEMO-ROCKET-STAGE"].level == "WATCH"
    assert demo_storm["DEMO-ROCKET-STAGE"].level == "HIGH"

    target_conj = conj[0] if conj else demo_quiet["DEMO-DEBRIS-ALPHA"]
    burn = post_burn(BurnRequest(conjunction_id=target_conj.id))
    assert burn.pc_after < burn.pc_before
    assert burn.fuel_g > 0.0

    print(
        f"SMOKE_OK | sats={len(sats)} | orbit_pts={len(orbit)} | "
        f"conj_1h={len(conj)} | storm_kp={sw_storm.kp} | "
        f"burn_dv={burn.dv_ms} | fuel_g={burn.fuel_g} | demo_storm=HIGH"
    )


if __name__ == "__main__":
    run_smoke_test()
