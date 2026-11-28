# Kessler Guard: next prompts (3 laptops) + accuracy upgrade + schedule

Status from your GitHub screenshot: `a-screening` has A1, A2 and A3 (by M1). Phase 1 is on `main`. Member B's laptop is down, so his work is split below.
Rule for everyone: paste ONE prompt, run it, fix it, commit, push, then paste the next.

## 0. What the mentor asked, in builder terms

| Mentor said | What we build | Honest wording for judges |
|---|---|---|
| Solar storms matter | Space-weather module: live F10.7 and Kp from NOAA, a drag factor, a "Simulate solar storm" toggle | "Solar activity heats the upper atmosphere, so drag rises and orbit predictions get less certain. We widen the uncertainty and show it." |
| "Vacuum pockets" | Atmospheric density variation, modeled as uncertainty (altitude, BSTAR, solar activity) | There are no literal vacuum pockets. Density varies with solar activity, day/night and storms. That variation is the real effect, and we model it as uncertainty. It is an engineering heuristic, not a calibrated density model (future: NRLMSISE-00 or JB2008). |
| Solar-controlled satellites | Propulsion presets (cold gas vs electric) in config, shown in the fuel card | Many CubeSats are solar powered, and power limits thruster use. We model the thruster type, not the power budget (future work). |
| Better fuel efficiency | Burn-time optimizer: a burn made earlier shifts the satellite more per m/s, so we search lead times and pick the cheapest. Compare with a last-minute burn. | "About 3 x dv x lead time of along-track shift, so earlier is cheaper. But earlier means older data, so we recommend a re-check with fresh orbit data before burning." |

**Important correction.** The mock burn values (0.42 m/s) are far too large for a CubeSat. For a burn 18 h before closest approach, a 5.8 km shift needs about 0.03 m/s and about 0.2 g of cold gas. A burn 2 h before needs about 0.27 m/s and about 1.8 g. Fix the mocks (prompt L5) and let the real planner produce the numbers.

## 1. Who does what now

| Person | Owns | Tasks, in order |
|---|---|---|
| **M1** | backend/screening, backend/risk/burn.py, rescreen.py, demo.py | A3b (extra outputs), A4, B3 (optimized burn), B4 |
| **M3** | frontend/ | C2 (if not done), C3, C3b (space-weather chip + storm toggle), C3c (fuel card + "how we estimated this"), C4, C5 |
| **Lead** | models.py, main.py, mock/, backend/risk/ (risk.py, config.py, spaceweather.py, build.py), docs/ | merge a-screening, L5, L6 (risk + space weather), L3 (wiring), L7 (final wiring), docs |
| **M2 (no laptop)** | docs and rehearsal, from a phone or borrowed laptop | Read JUDGES_QA.md aloud with the team, draft the pitch slides, compare 3-5 results with the CelesTrak SOCRATES web page by hand for docs/validation.md, record the backup demo video at the end |

## 2. Lead: git first (not a prompt)
```
git checkout main
git pull origin main
git merge origin/a-screening
git push origin main
```
Run the A1-A3 tests. Then tell M1 and M3: "main now has screening; merge origin/main."

## 3. LEAD PROMPTS

**L5: contract, models, mock fixes (do this first, push it, tell M1 and M3)**
```
Read AGENTS.md. Member B is unavailable, so update ownership in AGENTS.md: backend/risk/ risk.py, config.py, build.py, spaceweather.py, fake_input.py are owned by LEAD; burn.py, rescreen.py, demo.py are owned by MEMBER A.
In backend/models.py add: class SpaceWeather(BaseModel): f107: float; kp: float; status: str  # QUIET|ACTIVE|STORM; drag_factor: float; source: str  # live|cached|simulated; updated_iso: str.
Extend Conjunction with optional sigma_km: float | None and sigma_note: str | None.
Extend BurnResult with optional fields: burn_lead_h: float | None, fuel_naive_g: float | None, fuel_saved_pct: float | None, propulsion: str | None, alternatives: list[dict] (each {label, dv_ms, fuel_g, note}).
Update the API contract in AGENTS.md: GET /spaceweather?simulate=live|storm|quiet returns SpaceWeather; GET /conjunctions accepts weather=live|storm|quiet.
Update backend/mock/*.json and mock main.py: add /spaceweather mock (QUIET, kp 2, f107 150, drag_factor 1.3, source cached, plus storm variant kp 8 f107 220 drag_factor 4.5). Fix the mock burn to physically plausible values: dv 0.03 m/s, burn_lead_h 18, fuel_g 0.2, fuel_naive_g 1.8 (burn 2 h before), fuel_saved_pct 89, propulsion cold_gas, new miss 5.8 km, two alternatives (T-2h: 0.27 m/s, 1.8 g; T-30h: 0.02 m/s, 0.1 g with note "earlier burn means older data, re-check with a fresh TLE"). Add sigma_km and sigma_note to the mock conjunctions, and make the mock WATCH conjunction escalate to HIGH in the storm variant.
Do not touch other folders. Show the run command and confirm every endpoint returns data.
```

**L6: risk + space weather (backend/risk/)**
```
Work only in backend/risk/ (risk.py, config.py, spaceweather.py, build.py, fake_input.py). Read backend/models.py.
1) spaceweather.py: get_space_weather(mode="live"). For live: fetch NOAA SWPC JSON https://services.swpc.noaa.gov/products/summary/10cm-flux.json (F10.7) and https://services.swpc.noaa.gov/json/planetary_k_index_1m.json (Kp). Inspect the real responses first and parse defensively. Cache to backend/data/spaceweather_cache.json (fresh if under 1 hour). On any failure use the cache, then a built-in default (F10.7 150, Kp 2) with source "cached". mode "storm" returns simulated F10.7 220, Kp 8, source "simulated"; mode "quiet" returns F10.7 80, Kp 1. status: QUIET if Kp<4, ACTIVE if 4<=Kp<6, STORM if Kp>=6. drag_factor = (1 + 0.004*max(F107-100,0)) * (1 + 0.12*Kp), clamped 1.0 to 6.0. In the file's docstring state clearly that this is an engineering heuristic for atmospheric-density uncertainty, not a calibrated density model.
2) risk.py: estimate_pc(miss_km, rel_speed_kms, tle_age_days, altitude_km, bstar, drag_factor=1.0) -> (pc, sigma_km). sigma_km = sigma_base + sigma_growth_per_day * tle_age_days * drag_factor * alt_factor * bstar_factor, where alt_factor = clamp(exp((600 - altitude_km)/250), 0.5, 3.0) and bstar_factor = clamp(sqrt(abs(bstar)/1e-4), 0.7, 2.0). Pc = (R²/(2σ²))·exp(-d²/(2σ²)). If sigma > d/sqrt(2), compute Pc at sigma = d/sqrt(2) instead, which is the maximum Pc for that miss distance (a conservative bound; document it). classify(pc): HIGH >= 1e-4, WATCH >= 1e-6, else LOW. explain(): one plain sentence with "1 in N" odds; if space weather is not QUIET, add "Elevated solar activity increases drag uncertainty."
3) config.py: every constant in one place, including propulsion presets cold_gas (Isp 60 s) and electric (Isp 1500 s), spacecraft mass 4 kg, hard-body radius 0.01 km.
4) build.py: build_conjunctions(raw_events, primary_info, weather) -> list[models.Conjunction], with sigma_km and sigma_note ("TLE age X d, space weather STATUS, altitude Y km, BSTAR Z"), sorted by Pc descending.
5) pytests: bigger miss gives smaller Pc; storm weather gives sigma larger than quiet; one fake WATCH event becomes HIGH under storm; Pc never exceeds the conservative bound. Label every output "estimated".
```

**L3 (updated): wire the real backend (after M1's A3b and L6 are merged)**
```
In backend/main.py replace mock responses with real calls. /conjunctions?norad_id=&hours=&weather=live|storm|quiet -> risk.build_conjunctions(screening.find_conjunctions(norad_id, hours), primary_info, spaceweather.get_space_weather(weather)). Add GET /spaceweather?simulate=live|storm|quiet. Keep an in-memory conjunction cache keyed by id, keep USE_MOCK as a fallback, and add a smoke-test script that calls every endpoint. Wire /satellites, /orbit, /burn and /demo only as each real function becomes available; leave the others on mock.
```

**L7 (final wiring, after M1's B3 and B4)**
```
Wire /burn (risk burn.plan_burn with the weather used for the conjunction), /demo (demo.demo_conjunctions), /orbit and /satellites to the real functions. Keep USE_MOCK fallback. Extend the smoke test to call every endpoint including /spaceweather?simulate=storm and confirm the demo WATCH event becomes HIGH under storm. Add docs/README run steps for backend and frontend.
```

## 4. MEMBER 1 (M1) PROMPTS (branch a-screening)
Start by merging main: `git merge origin/main`.

**A3b: extra outputs the risk module needs**
```
Work only in backend/screening/. find_conjunctions must also return primary info for the screened satellite: primary_info = {norad, name, altitude_km (at closest approach), bstar (from the Satrec), tle_age_days (now minus TLE epoch)}. Add get_state(norad_id, t) returning (position_km, velocity_kms) from SGP4, and a function primary_track(norad_id, times). Keep the existing return shape for sat_b, tca_iso, miss_km, rel_speed_kms. Update tests. Tell me the exact function names and signatures.
```
Notify Lead when this runs (L3 depends on it).

**A4: orbit track + satellite list (M3's globe needs this)**
```
In backend/screening/tracks.py write orbit_track(norad_id, minutes=100) returning {t_iso, lat, lon, alt_km} at 30 s steps (TEME to ECEF using GMST, then geodetic), and popular_satellites() returning about 50 {norad, name} entries including ISS 25544 and CubeSats. Add quick pytests.
```

**B3: fuel-optimal burn planner (backend/risk/burn.py)**
```
Work only in backend/risk/burn.py (you own burn.py, rescreen.py and demo.py). Read models.BurnResult and backend/risk/config.py.
Implement plan_burn(conjunction, primary_state_fn, propulsion="cold_gas", target_miss_km=5.0).
1) First guess from physics: for a near-circular orbit an along-track burn dv made t seconds before closest approach shifts the position by about 3*dv*t, so dv ≈ shift/(3*t). Use it only as the starting point.
2) Verify with an RK4 two-body integrator: propagate unburned and burned states from burn time to TCA, take delta_r, add it to the SGP4 position at TCA, recompute the miss distance and Pc.
3) Search burn lead times from 4 h up to min(36 h, time to TCA minus 2 h) in 2-hour steps, prograde and retrograde. For each, find the smallest dv that reaches target_miss_km (bisection). Choose the option with the least fuel. Fuel from the rocket equation, m_prop = m*(1-exp(-dv/(Isp*9.80665))), with Isp from the propulsion preset in config.
4) Fill models.BurnResult: dv_ms, direction, burn_time_iso, burn_lead_h, fuel_g, pc_before, pc_after, fuel_naive_g (fuel for the latest allowed burn, 2 h before TCA), fuel_saved_pct, propulsion, alternatives (2-3 other lead times with dv, fuel and a note: "earlier burn = less fuel but based on older data; re-check with a fresh TLE before burning").
5) pytests: burn lowers Pc; required dv falls as lead time grows; fuel grows with dv; zero burn changes nothing; the electric preset uses far less propellant than cold gas for the same dv.
```

**B4: re-screen + demo scenario**
```
In backend/risk/rescreen.py write rescreen_after_burn(burn, primary_track, ...) that applies delta_r after burn time and calls screening.screen_track to return NEW conjunctions. In backend/risk/demo.py write demo_conjunctions(weather) returning one synthetic HIGH event, and one synthetic WATCH event that becomes HIGH when weather is "storm" (compute it with risk.estimate_pc and the storm drag_factor). Mark all of it "Demo mode" in the explain text. Add tests.
```

## 5. MEMBER 3 (M3) PROMPTS (branch c-frontend)
Start by merging main: `git merge origin/main`. Use the dashboard board on the design canvas as the visual reference.

**C2 (if not done): alert cards**
```
Build the left conjunction list from getConjunctions(noradId, weather). Each card shows level color (HIGH red, WATCH amber, LOW green), the other object's name, time to closest approach, miss distance, estimated Pc as "1 in N", and the explain sentence. Clicking a card flies the camera to the encounter and shows a pulsing marker and the second object.
```

**C3: burn panel**
```
Build the right burn panel. Button "Plan avoidance burn" calls POST /burn. Show delta-v in m/s, fuel in grams, Pc before and after as animated bars, and a green badge "Re-screen: no new conjunction" or an amber list of new conjunctions. Add loading and error states and the label "Estimated. Decision support only."
```

**C3b: space weather chip + storm toggle**
```
Add a Space Weather chip to the top bar: call GET /spaceweather and show "Space weather: QUIET / ACTIVE / STORM" with Kp and F10.7 in small mono text, colored green/amber/red, with a tooltip: "Solar activity heats the upper atmosphere, which increases drag and makes orbit predictions less certain." Add a toggle "Simulate solar storm" that calls /spaceweather?simulate=storm and reloads /conjunctions?weather=storm, shows a visible "SIMULATED" tag, and animates any card whose level changes (for example WATCH to HIGH) with the note "Escalated by solar storm".
```

**C3c: fuel efficiency card + explainability drawer**
```
In the burn panel add a "Fuel efficiency" section from BurnResult: fuel_g large, a two-bar comparison "Our plan" vs "Last-minute burn" using fuel_naive_g, and "X% less fuel" from fuel_saved_pct. Show burn_lead_h as "Burn T - 18 h" and the propulsion type. List the alternatives as small rows (lead time, dv, fuel, note). On each conjunction card add an expandable "How we estimated this" drawer showing sigma_km and sigma_note with the line "Estimated from public TLE data; assumptions are shown, not hidden."
```

**C4: polish**
```
Polish for a demo: smooth camera fly-to, pulsing close-approach marker, skeleton loaders, offline banner, a Demo mode toggle calling /demo with a visible "DEMO MODE" tag, next/previous keyboard shortcuts, and a layout that looks right at 1920x1080. Do not change the API contract.
```

**C5: real API (only after Lead says real endpoints are live)**
```
Set USE_MOCK to false, point BASE_URL at http://localhost:8000, add a fetch wrapper with timeouts and a friendly error banner, and verify every endpoint in AGENTS.md renders correctly, including /spaceweather and the storm toggle.
```

## 6. Schedule: who does what after what, and who to notify

| Order | Who | Does | Notify when done |
|---|---|---|---|
| 1 | Lead | git merge a-screening into main, run tests | M1 and M3: "merge origin/main" |
| 2 | Lead | L5 (contract, models, mock fixes), push | **M1 and M3**: "pull main, new models are in" |
| 3a | M1 | A3b | **Lead** |
| 3b | Lead | L6 (risk + space weather) | M1 (it feeds B3) |
| 3c | M3 | C2 then C3 on mock data | Lead |
| 4 | Lead | Merge a-screening, run L3 | **M1, M3**: "real /conjunctions and /spaceweather are live" |
| 5a | M1 | A4, then B3, then B4 | Lead after A4 (globe needs it), after B3, after B4 |
| 5b | M3 | C3b then C3c (on mock data, then switch) | Lead |
| 5c | M2 | Read JUDGES_QA.md, build slides, SOCRATES notes | Team |
| 6 | Lead | L7 after B3 and B4 are merged; full-flow check: pick satellite, see alerts, toggle storm (WATCH becomes HIGH), plan the fuel-optimal burn, see the fuel-saved card, re-screen OK | Everyone: "M3 run C5" |
| 7 | M3 | C4 then C5 | Lead |
| 8 | All | Fix bugs, make every number on screen come from the real output, record the backup video, test with Wi-Fi off | Lead |
| 9 | All | Rehearse 3 times with JUDGES_QA.md; Lead quizzes each person on their part | |
| 10 | All | Freeze: no new code, only demo-breaking fixes | |

**If time runs short, cut in this order:** SOCRATES validation notes, the alternatives list, the electric preset, the "How we estimated this" drawer. Never cut: real /conjunctions, the burn, the globe, the storm toggle.

## 7. Demo script (2 minutes, includes the new features)
1. Open the app. Space-weather chip shows QUIET.
2. Pick the CubeSat. The list shows one HIGH, one WATCH and one LOW.
3. Toggle "Simulate solar storm." The WATCH card escalates to HIGH. Say: "Solar storms raise drag, so our uncertainty grows and the same pass becomes more dangerous."
4. Click the HIGH card. The globe flies to the encounter. Read the plain-English line.
5. Click "Plan avoidance burn." Show the fuel card: "burn at T minus 18 h, 0.03 m/s, about 0.2 g, 89% less fuel than a last-minute burn."
6. Show the green "re-screen: no new conflict" badge, then open "How we estimated this" to show the assumptions.
7. Say: "Estimated, decision support only. Demo mode is a labeled test scenario on the real engine."

## 8. Slides: update only what is built
Change the PPT wording to match: add "Space-weather-aware uncertainty" and "Fuel-optimal burn timing" only after those work. Remove anything not built (Slack alerts, Redis, and so on) or mark it "future work."

## 9. Honest limits to say out loud
- The drag factor is a heuristic for atmospheric-density uncertainty, not a physics-grade density model.
- Pc is estimated from public TLE data without covariance.
- We model thruster type, not the satellite's solar power budget.
- Burn physics is a simplified two-body model. This is decision support, not flight software.
