# MEMBER B — Risk score + Burn planner (folder: backend/risk/)

Your job: turn "two objects pass close" into "how dangerous is it, what small move fixes it, and is the fix safe." This is the brain of the project and the part judges will question, so keep it clear and honest.

## Plain-English background
- **Pc** = chance of collision. Big miss distance = small Pc. Big uncertainty about where objects really are = Pc gets bigger.
- TLEs have no uncertainty data, so we ASSUME one and label the result "estimated Pc." That honesty is a strength.
- **Burn** = a small thrust that shifts our satellite slightly forward/back along its path, so we arrive at the crossing point earlier or later and miss the other object.

## Inputs from Member A (use a fake stub until it is ready)
`find_conjunctions(norad_id, hours)` -> list of {sat_b, tca_iso, miss_km, rel_speed_kms}. Create `backend/risk/fake_input.py` with 3 sample events so you are never blocked.

## Steps (do in this order)
1. **Pc estimate** `estimate_pc(miss_km, rel_speed_kms, tle_age_days)`:
   - Simple circular approximation: `Pc ≈ (R² / (2σ²)) * exp(-miss² / (2σ²))`.
   - R = combined object radius (default 0.01 km = 10 m). σ = assumed position uncertainty in km (default `0.5 + 0.3 * tle_age_days`). Put every assumption in `risk/config.py`.
2. **Level**: HIGH if Pc >= 1e-4, WATCH if >= 1e-6, else LOW.
3. **Explanation**: one plain sentence, e.g. "Debris X may pass 0.4 km from your satellite in 41 hours (estimated risk 1 in 3,100)."
4. **Build full `Conjunction` objects** (see models.py) and sort by Pc, highest first.
5. **Burn planner** `plan_burn(conjunction)`:
   - Burn time = TCA minus about 12-24 hours (config).
   - Try along-track delta-v from 0.01 to 1.0 m/s in small steps. Keep the smallest one that makes estimated Pc < 1e-6 (or miss distance > 5 km).
   - **How to measure the effect:** take the primary satellite's state at burn time, propagate two versions with a simple two-body integrator (RK4): unburned and burned. The difference between them (δr) is the burn's effect. New position = SGP4 position + δr. This cancels most model error.
6. **Fuel**: `m_prop = m * (1 - exp(-dv / (Isp * 9.80665)))`. Defaults in config: mass 4 kg, Isp 60 s (cold gas). Make them adjustable.
7. **Re-screen**: apply the same δr to the primary's SGP4 track after the burn, call Member A's `screen_track` again, return any NEW conjunctions. Show "Re-screen: no new conjunction" when clean.
8. **Demo scenario** `demo_conjunctions()`: one synthetic debris object on a collision course with a chosen satellite, always HIGH, clearly labeled "Demo mode."
9. **Tests**: monotonic checks (bigger miss -> smaller Pc; burn lowers Pc; fuel grows with dv).

## Antigravity prompts (paste after AGENTS.md)

**Prompt 1 (risk):**
```
Work only in backend/risk/. Read AGENTS.md first.
Create config.py (hard-body radius, sigma base and growth per day, thresholds, spacecraft mass, Isp, burn lead time) and risk.py with estimate_pc(miss_km, rel_speed_kms, tle_age_days) using the circular Gaussian approximation Pc ≈ (R²/(2σ²))·exp(-d²/(2σ²)), classify(pc) -> HIGH/WATCH/LOW, and explain(conj) producing one plain-English sentence with "1 in N" odds. Add fake_input.py with 3 sample events and pytest tests checking Pc decreases as miss distance grows. Output must label Pc as "estimated".
```

**Prompt 2 (build Conjunction objects):**
```
In backend/risk/build.py write build_conjunctions(raw_events, primary_sat) that converts Member A's raw dicts into models.Conjunction objects (see backend/models.py), computes Pc/level/explain, assigns stable ids, and sorts by Pc descending. Test it with fake_input.py.
```

**Prompt 3 (burn planner):**
```
In backend/risk/burn.py implement plan_burn(conjunction, primary_state_fn) where we search along-track delta-v from 0.01 to 1.0 m/s. For each dv, propagate unburned and burned states with an RK4 two-body integrator from burn time to TCA, take the difference delta_r, add it to the SGP4 primary position at TCA, recompute miss distance and Pc. Return the smallest dv that gets Pc below 1e-6 as models.BurnResult, with fuel from the rocket equation (config mass, Isp). Add tests: burn lowers Pc, fuel increases with dv, zero burn changes nothing.
```

**Prompt 4 (re-screen + demo):**
```
In backend/risk/rescreen.py write rescreen_after_burn(burn, primary_track, ...) that adds delta_r to the primary SGP4 track after burn time and calls screening.screen_track from Member A to return any NEW conjunctions. In backend/risk/demo.py create demo_conjunctions() with one synthetic HIGH-risk event clearly marked as demo data. Add tests.
```

## When done, tell LEAD
"/burn logic works on fake input and on A's real output; here is the run command."

## Watch-outs
- Don't copy the "38 g" and "0.42 m/s" numbers from the slide mockup. Use whatever your real model outputs and say they come from the configured assumptions.
- Be ready to say: "Pc is an estimate because public TLEs have no covariance; official operators use CDM covariance."
- Do not call the burn plan "flight-ready." It is decision support.
