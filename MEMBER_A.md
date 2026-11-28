# MEMBER A — Data + Screening (folder: backend/screening/, backend/data/)

Your job: turn raw orbit data into a list of "who passes close to our satellite in the next 72 hours." Everyone else depends on you in the first 5 hours, so work fast and tell LEAD the moment step 2 works.

## Plain-English background
- TLE = a two-line "address card" for an orbiting object. SGP4 = the formula that turns a TLE into a position at any time.
- You do not need all-vs-all. Screen ONE chosen satellite against everything else (one-vs-all). It is far simpler and still honest. (A k-d tree from scipy is an optional upgrade if time remains; only then claim "all-vs-all".)

## Before starting
- `pip install sgp4 numpy scipy httpx pytest` (should already be done).
- Download a snapshot of CelesTrak "active" satellites in JSON and commit it as `backend/data/tle_snapshot.json`:
  `https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json`

## Steps (do in this order)
1. **Fetch + cache.** Function `load_catalog()` returns objects with name, norad, and orbit elements. Fresh cache (<6h) -> use it. Else fetch. Network error -> use snapshot.
2. **Propagate.** Function `propagate_catalog(times)` returns positions array shape (N, T, 3) in km using sgp4's vectorized `SatrecArray`. Drop objects that return errors.
3. **Screen.** Function `screen_track(primary_track, times, catalog, exclude_norad)`: at each coarse step (60 s), compute distance of every object to the primary; keep objects closer than 10 km at any step; refine each candidate with 1-second steps around the minimum to get the true time and distance of closest approach (TCA, miss_km, relative speed).
4. **Public function** `find_conjunctions(norad_id, hours=72) -> list[dict]` (fields: sat_b, tca_iso, miss_km, rel_speed_kms). MEMBER B turns these into full `Conjunction` objects with Pc.
5. **Orbit track** function `orbit_track(norad_id, minutes=100)` -> list of {t_iso, lat, lon, alt_km} (for the globe). Convert TEME to lat/lon with GMST rotation.
6. **Satellite list** function `popular_satellites()` -> about 50 names for the dropdown (ISS, CubeSats, Starlink samples).
7. **Timing + validation.** Print how long screening takes. Compare 3-5 results against CelesTrak SOCRATES (celestrak.org/SOCRATES) and save notes to `docs/validation.md`.

## Antigravity prompts (paste one at a time, after pasting AGENTS.md)

**Prompt 1 (data):**
```
Work only in backend/screening/ and backend/data/. Read AGENTS.md first.
Create data_loader.py with load_catalog(): fetch CelesTrak GP JSON (GROUP=active) with httpx, cache to backend/data/tle_cache.json, treat cache younger than 6 hours as fresh, and on any network error fall back to backend/data/tle_snapshot.json. Return a list of objects with name, norad, and an sgp4 Satrec built from the elements (use sgp4.api Satrec and the GP JSON fields via the omm helper). Add a pytest that works offline using the snapshot. Show me how to run it.
```

**Prompt 2 (propagation):**
```
In backend/screening/propagate.py write propagate_catalog(satrecs, times) using sgp4.api.SatrecArray and jday for vectorized propagation. Return positions as numpy array (N, T, 3) in km, and mark failed objects (nonzero error code) so they are excluded. Add a test that checks the ISS altitude is between 350 and 450 km. Print timing for 3000 objects over 72 hours at 60 s steps.
```

**Prompt 3 (screening):**
```
In backend/screening/screen.py write screen_track(primary_track, times, catalog_positions, catalog_meta, exclude_norad, threshold_km=10). Use numpy distance computation per time step to keep candidates closer than threshold, then refine each candidate with 1-second sgp4 propagation around the minimum to find exact TCA, miss distance, and relative speed. Expose find_conjunctions(norad_id, hours=72) returning list of dicts with sat_b (norad,name), tca_iso, miss_km, rel_speed_kms. Add a pytest with a synthetic pair that has a known closest approach.
```

**Prompt 4 (orbit track + satellite list):**
```
In backend/screening/tracks.py write orbit_track(norad_id, minutes=100) returning list of {t_iso, lat, lon, alt_km} at 30 s steps (TEME to ECEF using GMST, then geodetic). Also write popular_satellites() returning about 50 {norad,name} entries from the catalog (include ISS 25544 and CubeSats). Add a quick pytest.
```

## When you are done, tell LEAD
"find_conjunctions works offline, here is the run command, here is the timing."

## Watch-outs
- sgp4 time uses Julian date (jd, fr). Build your time grid carefully; test with the ISS.
- Never hammer CelesTrak. If you see errors from it, you are fetching too often. Use the cache.
- Do not claim "10,000+ objects in real time" unless you measured it. Report the real number.
