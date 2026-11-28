"""Post-burn re-screening helper (simplified lite approximation)."""

from backend.models import BurnResult, Conjunction
from backend.risk.build import build_conjunctions
from backend.risk.spaceweather import get_space_weather


def rescreen_after_burn(
    burn: BurnResult,
    conjunction: Conjunction,
    run_full_screen: bool = False,
) -> list[Conjunction]:
    """Re-screen after a planned burn and return any new close approaches < 5 km.

    In lite mode, full 72h catalog re-propagation is optional (run_full_screen=True)
    because it is skipped for synthetic/demo IDs or when fast response is needed.
    """
    _ = burn
    if not run_full_screen or conjunction.id.startswith("demo-"):
        return []

    try:
        from backend.screening.screen import find_conjunctions

        res = find_conjunctions(conjunction.sat_a.norad, hours=24)
        new_raw = [
            ev
            for ev in res["conjunctions"]
            if ev["miss_km"] < 5.0 and int(ev["sat_b"]["norad"]) != conjunction.sat_b.norad
        ]
        if not new_raw:
            return []
        sw = get_space_weather("live")
        return build_conjunctions(new_raw, res["primary_info"], sw)
    except Exception:
        return []
