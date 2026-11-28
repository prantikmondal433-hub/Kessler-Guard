"""Shared Pydantic data models for Kessler Guard."""

from pydantic import BaseModel, Field


class SatRef(BaseModel):
    """Reference to an orbiting object by NORAD ID and display name."""

    norad: int
    name: str


class SpaceWeather(BaseModel):
    """Solar and geomagnetic space-weather indices affecting LEO drag."""

    f107: float
    kp: float
    status: str  # QUIET | ACTIVE | STORM
    drag_factor: float
    source: str  # live | cached | simulated
    updated_iso: str


class Conjunction(BaseModel):
    """Predicted close approach between our satellite and another object."""

    id: str
    sat_a: SatRef
    sat_b: SatRef
    tca_iso: str
    miss_km: float
    rel_speed_kms: float
    pc: float
    level: str
    explain: str
    sigma_km: float | None = None
    sigma_note: str | None = None


class BurnResult(BaseModel):
    """Avoidance burn plan and post-maneuver re-screening outcome."""

    conjunction_id: str
    dv_ms: float
    direction: str
    burn_time_iso: str
    fuel_g: float
    pc_before: float
    pc_after: float
    new_conjunctions: list[Conjunction]
    burn_lead_h: float | None = None
    fuel_naive_g: float | None = None
    fuel_saved_pct: float | None = None
    propulsion: str | None = None
    alternatives: list[dict] = Field(default_factory=list)
