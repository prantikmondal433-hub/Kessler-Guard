# Kessler Guard — Pitch & Live Demo Script

**Team:** TOUCH GRASS LATER  
**Presenter:** Saptadeepa Dutta (Team Leader)  
**Team Members:** Amalina Guin (Architecture, Backend Integration & Risk Engine), Prantik Mondal (3D Frontend & UI), Shreejato Ghosh (Orbital Data & SGP4 Screening)

---

## 30-Second Opener
"A student CubeSat can't afford collision warnings, and every dodge costs fuel it can't refill. Kessler Guard is a free early warning for Low Earth Orbit. It finds close approaches in the next 72 hours, estimates the risk, accounts for solar activity that makes orbit predictions less certain, and recommends the cheapest burn—then checks that the burn doesn't create a new problem."

## 2-Minute Live Demo Script (Real Screen Numbers)
1. **Open `http://localhost:5173`:** Point out the 3-panel mission-control layout and the green **Space weather: QUIET** chip (`Kp` & `F10.7` live from NOAA SWPC).
2. **Pick a satellite / Demo Mode:** Show real SGP4 screening across ~14,000 CelesTrak objects (`~18.8 s` initial propagation, `~1.6 s` per satellite switch). Switch to **Demo Mode** to show `DEMO-DEBRIS-ALPHA` (`0.35 km`, `HIGH`) and `DEMO-ROCKET-STAGE` (`0.55 km`, `WATCH`, `1 in 14,052`).
3. **Toggle "Simulate solar storm":** Chip turns red (`STORM`, `Kp 8.0 · F10.7 220`, `SIMULATED`). `DEMO-ROCKET-STAGE` escalates from **WATCH → HIGH** (`1 in 8,308`).
   - *Say:* "Solar storms heat the upper atmosphere and increase drag uncertainty, so the same pass becomes more dangerous."
4. **Click the escalated HIGH card:** The 3D CesiumJS globe flies to the encounter and highlights the close-approach vector. Open **"How we estimated this"** to show `1σ = 0.36 km` and the exact TLE age, altitude, and BSTAR assumptions.
5. **Click "Plan avoidance burn":**
   - `0.014 m/s` along-track at `T - 30 h`
   - `0.1 g` of cold gas — **80% less fuel** than a last-minute burn (`0.5 g` at `T - 6 h`)
   - `Re-screen: no new conjunction` green badge
6. **Close honestly:** "Everything is labeled **Estimated. Decision support only.** and **Demo mode** is a synthetic scenario running on the real risk engine."

## Slide Order
1. Problem (Kessler Syndrome + scarce CubeSat fuel)
2. Who suffers (university & startup CubeSat teams)
3. Live Demo (2 minutes above)
4. How it works (1 diagram: CelesTrak + NOAA → SGP4 → Risk/Pc → Fuel-Optimal Burn → Re-screen → CesiumJS)
5. Honest limits (TLEs have no covariance, heuristic drag, simplified burn math)
6. Impact (free, open-source, explainable)
7. Next steps (Space-Track CDM covariance, NRLMSISE-00 density, Slack/email alerts, fleet batching)
