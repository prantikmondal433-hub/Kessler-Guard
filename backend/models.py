"""Shared Pydantic data models for Kessler Guard."""

from pydantic import BaseModel


class SatRef(BaseModel):
    """Reference to an orbiting object by NORAD ID and display name."""

    norad: int
    name: str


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
