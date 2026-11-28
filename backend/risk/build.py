"""Convert raw screening encounters into scored, sorted Conjunction models."""

from backend.models import Conjunction, SatRef, SpaceWeather
from backend.risk.risk import classify, estimate_pc, explain


def build_conjunctions(
    raw_events: list[dict],
    primary_info: dict,
    weather: SpaceWeather,
) -> list[Conjunction]:
    """Score raw screening events and return Conjunction objects sorted by Pc descending."""
    norad_a = int(primary_info["norad"])
    name_a = str(primary_info["name"])
    alt_km = float(primary_info.get("altitude_km", 420.0))
    bstar = float(primary_info.get("bstar", 1e-4))
    tle_age_days = float(primary_info.get("tle_age_days", 1.0))

    sat_a = SatRef(norad=norad_a, name=name_a)
    sigma_note = (
        f"TLE age {tle_age_days:.1f} d, space weather {weather.status}, "
        f"altitude {alt_km:.0f} km, BSTAR {bstar:.2e}"
    )

    conjunctions: list[Conjunction] = []
    for event in raw_events:
        sat_b_raw = event["sat_b"]
        sat_b = SatRef(norad=int(sat_b_raw["norad"]), name=str(sat_b_raw["name"]))
        miss_km = float(event["miss_km"])
        rel_speed_kms = float(event["rel_speed_kms"])
        tca_iso = str(event["tca_iso"])

        pc, sigma_km = estimate_pc(
            miss_km=miss_km,
            rel_speed_kms=rel_speed_kms,
            tle_age_days=tle_age_days,
            altitude_km=alt_km,
            bstar=bstar,
            drag_factor=weather.drag_factor,
        )
        level = classify(pc)
        sentence = explain(
            sat_a_name=name_a,
            sat_b_name=sat_b.name,
            miss_km=miss_km,
            tca_iso=tca_iso,
            pc=pc,
            weather_status=weather.status,
        )
        conjunctions.append(
            Conjunction(
                id=f"conj-{norad_a}-{sat_b.norad}",
                sat_a=sat_a,
                sat_b=sat_b,
                tca_iso=tca_iso,
                miss_km=miss_km,
                rel_speed_kms=rel_speed_kms,
                pc=pc,
                level=level,
                explain=sentence,
                sigma_km=sigma_km,
                sigma_note=sigma_note,
            )
        )

    conjunctions.sort(key=lambda item: item.pc, reverse=True)
    return conjunctions


if __name__ == "__main__":
    from backend.risk.fake_input import FAKE_PRIMARY_INFO, FAKE_RAW_EVENTS
    from backend.risk.spaceweather import get_space_weather

    for mode in ("quiet", "storm"):
        sw = get_space_weather(mode)
        scored = build_conjunctions(FAKE_RAW_EVENTS, FAKE_PRIMARY_INFO, sw)
        print(f"--- {mode.upper()} ({sw.status}, drag={sw.drag_factor}) ---")
        for c in scored:
            print(f"  {c.level:5s} | {c.sat_b.name:15s} | Pc={c.pc:.2e} | sigma={c.sigma_km} km")
