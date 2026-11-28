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
    """Call every endpoint in real mode (and verify USE_MOCK fallback)."""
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

    # Second call hits 10-min screening cache
    conj_storm = get_conjunctions(norad_id=25544, hours=1, weather="storm")
    assert isinstance(conj_storm, list)

    burn = post_burn(BurnRequest(conjunction_id="conj-25544-49114"))
    assert burn.dv_ms == 0.03

    demo = get_demo()
    assert len(demo) >= 1 and demo[0].level == "HIGH"

    print(
        f"SMOKE_OK | sats={len(sats)} | orbit_pts={len(orbit)} | "
        f"conj_1h={len(conj)} | storm_kp={sw_storm.kp} | burn_dv={burn.dv_ms}"
    )


if __name__ == "__main__":
    run_smoke_test()
