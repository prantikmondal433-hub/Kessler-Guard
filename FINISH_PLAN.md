# Kessler Guard: finish everything from ONE laptop (Lead's laptop)

## Where you are (from your GitHub screenshots)
- `main` already has: A1 to A3, A3b (primary_info, get_state), A4 (orbit track + satellite list), L5, L6, the `.env` untracking.
- `c-frontend` has C3, C3b, C3c (burn panel, space weather chip + storm toggle, fuel card + estimation drawer). **Not on main yet.**
- Not done anywhere: L3 (real wiring), the burn planner (B3), re-screen + demo (B4), the real-API switch (C5).
- `b-risk` and `lead` branches are stale. Ignore them. Work only on `main` from now on.

## Ground rules for one laptop
1. Work on `main` only. Commit after every step.
2. **One agent per folder.** You may run two agent conversations at the same time only if they touch different folders: Agent 1 = backend/, Agent 2 = frontend/.
3. Every prompt ends with: "Run only a quick smoke test with a 30-second timeout, leave no server running, and stop when it passes."
4. Time boxes: if a step takes more than 30 minutes, stop it and use the lite version or cut it.
5. Never claim in the pitch something that isn't working on screen.

## Commands you'll use
Backend (real data): `$env:USE_MOCK="false"; python -m uvicorn backend.main:app --port 8000`
Backend (mock): `$env:USE_MOCK="true"; python -m uvicorn backend.main:app --port 8000`
Frontend: `cd frontend` then `npm install` (first time) then `npm run dev` (opens on http://localhost:5173)
Tests: `python -m pytest`

---

## STEP 0: bring the frontend into main (10 min)
```
git checkout main
git pull origin main
git merge origin/c-frontend
```
- If it conflicts on `frontend/.env`: run `git rm --cached frontend/.env`, then `git commit`.
- `frontend/.env` may disappear from your folder. Recreate it from `frontend/.env.example` and paste a Cesium token into it. Get the token from M3 privately, or make your own free one at cesium.com/ion. Never paste the token into chat or commit it.
- Run `npm install` inside `frontend/`.
- Push: `git push origin main`.

Open the app against the mock server to confirm the UI works (backend with `USE_MOCK=true`, then `npm run dev`).

## STEP 1: L3, real /conjunctions + /spaceweather + /orbit + /satellites (Agent 1, backend)
A4 is already on main, so wire all four now.
```
In backend/main.py replace mock responses with real calls, reading the exact function names and signatures from the code first rather than guessing.
- GET /conjunctions?norad_id=&hours=&weather=live|storm|quiet -> risk.build_conjunctions(screening.find_conjunctions(norad_id, hours), primary_info, spaceweather.get_space_weather(weather)), using the primary_info returned by find_conjunctions.
- GET /spaceweather?simulate=live|storm|quiet -> spaceweather.get_space_weather.
- GET /satellites -> screening.popular_satellites.
- GET /orbit/{norad_id}?minutes=100 -> screening.orbit_track.
Keep an in-memory conjunction cache keyed by id and cache find_conjunctions results per (norad_id, hours) for 10 minutes so repeated calls are fast. Keep USE_MOCK as a fallback (when USE_MOCK is true keep serving the mock files). Leave /burn and /demo on mock for now. Add a smoke-test script that calls every endpoint.
Run only a quick smoke test with a 30-second timeout, leave no server running, and stop when it passes.
```
Check yourself (backend real mode, then in a second terminal):
```
Invoke-RestMethod "http://localhost:8000/spaceweather?simulate=storm"
Invoke-RestMethod "http://localhost:8000/satellites"
Invoke-RestMethod "http://localhost:8000/conjunctions?norad_id=25544&hours=72&weather=live"
```
Commit and push: `git add .` then `git commit -m "L3: real conjunctions, spaceweather, orbit, satellites"` then `git push origin main`.

**Important for the demo:** real close approaches can be rare. Run /conjunctions for a few satellites and note one that shows an alert. If real data shows nothing, the demo uses `/demo` (next step).

## STEP 2: burn + re-screen + demo, the lite version (Agent 1, backend)
Do this only if M1 has not already pushed B3/B4 to `a-screening`. Ask M1 now. If M1's version exists, run `git merge origin/a-screening` and skip this step.
```
Create backend/risk/burn.py, backend/risk/rescreen.py and backend/risk/demo.py (read models.BurnResult, config.py and risk.py first).
1) burn.plan_burn(conjunction, propulsion="cold_gas", target_miss_km=5.0): for lead times of 6, 12, 18, 24 and 30 hours before closest approach (skip any longer than the time to TCA minus 2 hours), compute the along-track dv needed as dv = shift / (3 * t), where shift = target_miss_km*1000 minus the current miss in metres and t is the lead time in seconds (this is the near-circular-orbit approximation: an along-track burn shifts the satellite by about 3 * dv * t). Fuel from the rocket equation m*(1-exp(-dv/(Isp*9.80665))) using the preset in config. Choose the lead time with the least fuel. Fill models.BurnResult: dv_ms, direction, burn_time_iso, burn_lead_h, fuel_g, pc_before, pc_after (recompute Pc with the new miss distance), fuel_naive_g (fuel for the shortest allowed lead time), fuel_saved_pct, propulsion, alternatives (the other lead times with dv, fuel and the note "earlier burn = less fuel but based on older data; re-check with a fresh TLE before burning"). State in the docstring that this is a simplified approximation, not flight software.
2) rescreen.rescreen_after_burn(burn, conjunction): approximate the post-burn orbit by shifting the primary satellite's along-track position by the computed shift after the burn time, re-run screening.find_conjunctions for the same satellite and return any conjunctions with a miss below 5 km that were not in the original list. If a full re-screen is too slow, document the limitation and return an empty list.
3) demo.demo_conjunctions(weather): one synthetic HIGH event, and one synthetic WATCH event that becomes HIGH when weather is "storm" (compute with risk.estimate_pc and the storm drag_factor). Mark the explain text as "Demo mode".
Add pytests: burn lowers Pc, dv falls as lead time grows, fuel grows with dv, the storm demo event escalates.
Run only a quick smoke test with a 30-second timeout, leave no server running, and stop when it passes.
```
Commit and push.

## STEP 3: L7-lite, wire /burn and /demo (Agent 1)
```
In backend/main.py wire POST /burn (body {conjunction_id}) to burn.plan_burn plus rescreen.rescreen_after_burn, looking the conjunction up in the in-memory cache (and fall back to the mock/demo conjunctions if the id is a demo id), and GET /demo?weather=live|storm|quiet to demo.demo_conjunctions. Keep USE_MOCK as a fallback. Extend the smoke test to call /burn and /demo including weather=storm.
Run only a quick smoke test with a 30-second timeout, leave no server running, and stop when it passes.
```
Commit and push.

## STEP 4: C5, switch the frontend to the real API (Agent 2, frontend)
Run this while Step 3 is running (different folder).
```
Work only in frontend/. Set USE_MOCK to false and BASE_URL to http://localhost:8000 (keep it overridable through an env variable), add a fetch wrapper with timeouts and a friendly error banner, and verify every endpoint in AGENTS.md renders correctly in the UI: satellite dropdown from /satellites, orbit line from /orbit, alert cards from /conjunctions, the space weather chip and the storm toggle (/spaceweather and weather=storm), the burn panel and fuel card (/burn), and Demo mode (/demo). Fix any field-name mismatch between the UI and the real API responses. Do not change the API contract.
Run only a quick build/smoke check with a 30-second timeout and leave no server running.
```

## STEP 5: full-flow test (you, 15 min)
Start both (real mode). Check this exact path:
1. Pick a satellite. Alerts appear (or turn on Demo mode).
2. Click the red card: globe flies, marker pulses.
3. Toggle "Simulate solar storm": a card escalates, tag says SIMULATED.
4. "Plan avoidance burn": dv, fuel card, risk before/after, re-screen badge.
5. Open "How we estimated this".
6. Turn the internet off briefly: the app falls back to saved data and says so (or at least doesn't crash).

Write down every problem. Fix in this order: crashes, then wrong numbers on screen, then looks.

## STEP 6: polish and safety net (rest of the time)
- **Make the screen numbers real:** the pitch numbers must come from what the app shows now. Update `PITCH_SCRIPT.md` brackets with them.
- **C4 polish (Agent 2):** use this if time allows.
  ```
  Polish for a demo: smooth camera fly-to, skeleton loaders, an offline banner, next/previous keyboard shortcuts, a visible "DEMO MODE" tag, and a layout that looks right at 1920x1080. Do not change the API contract.
  ```
- **README (Agent 1):**
  ```
  Create README.md with: what Kessler Guard is, one-command run steps for backend and frontend (including the Cesium token setup from frontend/.env.example), the API list, honest limitations, and the data sources (CelesTrak, NOAA SWPC).
  ```
- **Backup video:** record the full demo with Windows Game Bar (Win + G) or OBS, 2 to 3 minutes.
- **Offline test:** turn off Wi-Fi, run the demo once.
- **Final push:** `git push origin main`. Check on GitHub that `.env` is not in the repo.

## If time runs short, cut in this order
1. "How we estimated this" polish, alternatives list, electric preset
2. Re-screen (show "re-screen" only if it works; otherwise remove that line from the pitch)
3. Keyboard shortcuts, skeleton loaders
**Never cut:** real `/conjunctions`, the globe, the burn with fuel card, the storm toggle, Demo mode.

## What M1, M3 and M2 do now
- **M1:** if B3 and B4 are not yet pushed, say so now. If they are close, M1 finishes and pushes and you merge (`git merge origin/a-screening`). Otherwise M1 helps test the full flow and writes the SOCRATES notes.
- **M3:** test the UI on the integrated build and send you specific change requests, one at a time.
- **M2:** slides, Q&A drilling, backup video.
