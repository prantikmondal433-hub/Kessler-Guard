"""Sample screening inputs for offline risk testing."""

FAKE_PRIMARY_INFO = {
    "norad": 25544,
    "name": "ISS (ZARYA)",
    "altitude_km": 550.0,
    "bstar": 1.0e-4,
    "tle_age_days": 0.4,
}

FAKE_RAW_EVENTS = [
    {
        "sat_b": {"norad": 49114, "name": "DEBRIS-7714"},
        "tca_iso": "2026-11-30T10:00:00Z",
        "miss_km": 0.35,
        "rel_speed_kms": 11.4,
    },
    {
        "sat_b": {"norad": 39228, "name": "ROCKET-BODY-02"},
        "tca_iso": "2026-12-01T03:00:00Z",
        "miss_km": 0.55,
        "rel_speed_kms": 9.8,
    },
    {
        "sat_b": {"norad": 55102, "name": "SAT-C"},
        "tca_iso": "2026-12-01T11:00:00Z",
        "miss_km": 6.3,
        "rel_speed_kms": 7.6,
    },
]
