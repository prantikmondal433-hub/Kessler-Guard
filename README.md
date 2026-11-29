# Kessler Guard

**Free, plain-English collision early-warning and fuel-optimal avoidance burn planner for CubeSat teams.**

Built by **Team TOUCH GRASS LATER**:
- **Saptadeepa Dutta** (Team Leader) — Pitching, Demo Video & Documentation
- **Amalina Guin** — System Architecture, Backend Integration, Risk & Space-Weather Engine
- **Prantik Mondal** — 3D Frontend & Mission-Control UI (CesiumJS)
- **Shreejato Ghosh** — Orbital Data & SGP4 Screening Engine

---

## What It Does
1. **72-Hour SGP4 Screening:** Screens a selected satellite against the CelesTrak active catalog (~14,000+ objects) using vectorized SGP4 propagation and 1-second TCA refinement (`~18.8 s` initial propagation, `~1.6 s` per subsequent satellite switch).
2. **Space-Weather-Aware Risk (`Pc`):** Fetches live F10.7 and Kp from NOAA SWPC, applies a drag-uncertainty heuristic, and estimates collision probability (`HIGH` / `WATCH` / `LOW`) with plain-English `"1 in N"` odds and an expandable *"How we estimated this"* drawer. Includes a **Simulate solar storm** toggle.
3. **Fuel-Optimal Burn Planner:** Searches along-track burn lead times (`6`–`30` hours before TCA) using `dv ≈ shift / (3 * t)` and the rocket equation (`cold_gas` Isp 60 s / `electric` Isp 1500 s) to compare propellant savings against a last-minute burn, plus post-maneuver re-screening.
4. **3D Mission-Control Globe:** Interactive CesiumJS Earth globe with orbit track, green satellite marker, pulsing close-approach indicator, and **Demo Mode**.

---

## Quick Start

### 1. Backend (Python 3.11+)
```powershell
pip install fastapi uvicorn pydantic sgp4 numpy scipy httpx pytest
$env:USE_MOCK="false"
python -m uvicorn backend.main:app --port 8000
```
*(Offline/mock fallback: set `$env:USE_MOCK="true"`.)*

### 2. Frontend (Node 18+)
```powershell
cd frontend
Copy-Item .env.example .env
# Add your free Cesium ion token to frontend/.env: VITE_CESIUM_TOKEN=...
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## API Endpoints
- `GET /health` → `{"ok": true}`
- `GET /satellites` → `[{norad, name}]` (50 popular CubeSats/satellites)
- `GET /spaceweather?simulate=live|storm|quiet` → `SpaceWeather`
- `GET /conjunctions?norad_id=25544&hours=72&weather=live|storm|quiet` → `list[Conjunction]`
- `GET /orbit/{norad_id}?minutes=100` → `[{t_iso, lat, lon, alt_km}]`
- `POST /burn` (`{"conjunction_id": "..."}`) → `BurnResult`
- `GET /demo?weather=live|storm|quiet` → `list[Conjunction]` (labeled `"Demo mode"`)

---

## Data Sources
- **Orbit Elements (TLE / GP JSON):** [CelesTrak](https://celestrak.org/) (6-hour cache + committed offline fallback `backend/data/tle_snapshot.json`)
- **Space Weather (F10.7 & Kp):** [NOAA SWPC](https://www.swpc.noaa.gov/) (1-hour cache + offline default fallback)

---

## Honest Limitations (Decision Support Only)
- **Estimated `Pc`:** Public TLEs do not include covariance/uncertainty data, so position uncertainty (`1σ`) is modeled from TLE age, altitude, BSTAR, and space weather, with a conservative upper bound.
- **Space-weather drag:** The `drag_factor` is an engineering heuristic for atmospheric-density uncertainty, not a calibrated thermospheric density model (future work: NRLMSISE-00 / JB2008).
- **Burn planner:** Uses a simplified near-circular along-track drift approximation (`dv ≈ shift / (3 * t)`), not flight software.
- **Demo Mode:** Synthetic test scenario clearly labeled `"Demo mode"` on screen.
