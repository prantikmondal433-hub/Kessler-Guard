"""Centralized physical, statistical, and spacecraft constants for risk scoring."""

HARD_BODY_RADIUS_KM = 0.01  # 10 m combined hard-body radius

SIGMA_BASE_KM = 0.15
SIGMA_GROWTH_PER_DAY_KM = 0.15

ALT_FACTOR_REF_KM = 600.0
ALT_FACTOR_SCALE_KM = 250.0
ALT_FACTOR_MIN = 0.5
ALT_FACTOR_MAX = 3.0

BSTAR_REF = 1e-4
BSTAR_FACTOR_MIN = 0.7
BSTAR_FACTOR_MAX = 2.0

DRAG_FACTOR_MIN = 1.0
DRAG_FACTOR_MAX = 6.0

PC_HIGH_THRESHOLD = 1e-4
PC_WATCH_THRESHOLD = 1e-6

SPACECRAFT_MASS_KG = 4.0
PROPULSION_PRESETS = {
    "cold_gas": {"isp_s": 60.0, "label": "Cold Gas"},
    "electric": {"isp_s": 1500.0, "label": "Electric"},
}
DEFAULT_PROPULSION = "cold_gas"
BURN_LEAD_DEFAULT_H = 18.0
TARGET_MISS_KM = 5.0

SPACEWEATHER_CACHE_TTL_SECONDS = 3600
DEFAULT_F107 = 150.0
DEFAULT_KP = 2.0
STORM_F107 = 220.0
STORM_KP = 8.0
QUIET_F107 = 80.0
QUIET_KP = 1.0
KP_ACTIVE_MIN = 4.0
KP_STORM_MIN = 6.0

NOAA_F107_URL = "https://services.swpc.noaa.gov/products/summary/10cm-flux.json"
NOAA_KP_URL = "https://services.swpc.noaa.gov/json/planetary_k_index_1m.json"
