# AGENTS.md — Kessler Guard (shared rules for ALL agents)

Save this at the repo root. If Antigravity does not read it automatically, paste it at the start of every agent session.
Read NEXT_PROMPTS.md for current tasks and ownership.

## Project
Kessler Guard: free collision early-warning + burn planner for CubeSat teams.
Flow: live TLE data -> SGP4 propagation -> find close approaches (72h) -> estimated collision probability (Pc) -> small avoidance burn -> re-screen -> 3D globe + plain-English alerts.

## Stack
Python 3.11, FastAPI, sgp4, numpy, scipy, httpx, pytest. Frontend: Vite + vanilla JS + CesiumJS. No database. No Redis. Cache to JSON files in backend/data/.

## Folder ownership (never edit outside your folder)
```
kessler-guard/
  AGENTS.md
  backend/
    main.py              <- LEAD (wiring only)
    models.py            <- LEAD (shared data shapes, hour 1)
    screening/           <- MEMBER A
    risk/                <- LEAD (risk.py, config.py, build.py, spaceweather.py, fake_input.py) & MEMBER A (burn.py, rescreen.py, demo.py)
    data/                <- A writes cache; tle_snapshot.json committed as offline fallback
    mock/                <- LEAD (fake JSON so frontend is never blocked)
  frontend/              <- MEMBER C (design from LEAD)
  docs/                  <- LEAD (pitch, validation notes)
```

## Shared data shapes (backend/models.py, owned by LEAD)
```python
class SatRef(BaseModel): norad: int; name: str
class Conjunction(BaseModel):
    id: str
    sat_a: SatRef            # our satellite
    sat_b: SatRef            # the other object
    tca_iso: str             # time of closest approach, UTC ISO
    miss_km: float
    rel_speed_kms: float
    pc: float                # ESTIMATED collision probability
    level: str               # "HIGH" | "WATCH" | "LOW"
    explain: str             # plain-English sentence
    sigma_km: float | None = None
    sigma_note: str | None = None
class BurnResult(BaseModel):
    conjunction_id: str
    dv_ms: float
    direction: str           # "along-track"
    burn_time_iso: str
    fuel_g: float
    pc_before: float
    pc_after: float
    new_conjunctions: list[Conjunction]
    burn_lead_h: float | None = None
    fuel_naive_g: float | None = None
    fuel_saved_pct: float | None = None
    propulsion: str | None = None
    alternatives: list[dict] = []  # each {label, dv_ms, fuel_g, note}
class SpaceWeather(BaseModel):
    f107: float
    kp: float
    status: str              # "QUIET" | "ACTIVE" | "STORM"
    drag_factor: float
    source: str              # "live" | "cached" | "simulated"
    updated_iso: str
```

## API contract (frontend and backend both follow this exactly)
- GET  /health -> {"ok": true}
- GET  /satellites -> [{norad, name}]  (about 50 popular CubeSats/sats for the dropdown)
- GET  /conjunctions?norad_id=25544&hours=72&weather=live|storm|quiet -> list[Conjunction]
- GET  /orbit/{norad_id}?minutes=100 -> [{t_iso, lat, lon, alt_km}]
- POST /burn  body {"conjunction_id": "..."} -> BurnResult
- GET  /demo -> list[Conjunction]  (seeded demo scenario, always has one HIGH event)
- GET  /spaceweather?simulate=live|storm|quiet -> SpaceWeather
- Mock versions of all of these exist in backend/mock/*.json from hour 1.

## Coding rules
- Short, readable functions with type hints and one-line docstrings.
- Every module gets a pytest and a runnable `python -m ...` example.
- No new dependencies without telling LEAD. Network may be down: always fall back to data/tle_snapshot.json.
- Be polite to CelesTrak: cache TLEs, refresh at most every 6 hours, never loop-fetch.
- Honest labels: Pc is "estimated", output is "decision support", demo data is "Demo mode".

## Git rules
- Branches: `a-screening`, `b-risk`, `c-frontend`, `lead`. Commit every 30-45 minutes. Push often.
- Merge into `main` only through LEAD. Never force-push.

## Definition of done (for every task)
1. Runs with one command. 2. Has a test or a visible check. 3. Works with the offline snapshot. 4. LEAD has been told it is ready.
