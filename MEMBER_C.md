# MEMBER C — Frontend: 3D globe + alerts + burn panel (folder: frontend/)

Your job: make the project look and feel amazing. Design is 25% of the score and this is the first thing judges see. You build what LEAD designs.

## Plain-English background
- CesiumJS is a free 3D globe library. You will draw satellites, orbit lines and a glowing marker where two objects nearly meet.
- You are never blocked: from hour 1 use the JSON in `backend/mock/` (LEAD provides it) and switch to the real API later by changing one base URL.

## Before starting
- Node 18+, `npm create vite@latest frontend -- --template vanilla`, `npm i cesium`.
- Get a free Cesium ion token (cesium.com/ion) and put it in `frontend/.env` as `VITE_CESIUM_TOKEN=...`. Do not commit it.
- Wait for LEAD's `frontend/design-tokens.css` and wireframe (hour 1-2); start with the globe meanwhile.

## Screen layout (LEAD will refine)
```
+--------------------------------------------------------------+
| KESSLER GUARD      [Satellite dropdown]  [Demo mode toggle]  |
+----------------+-----------------------------+---------------+
| CONJUNCTIONS   |                             | BURN PLAN     |
| red card       |        3D GLOBE             | dv, fuel      |
| amber card     |   orbit + pulsing marker    | Pc before/after|
| green card     |                             | re-screen OK  |
+----------------+-----------------------------+---------------+
| plain-English summary bar                                    |
+--------------------------------------------------------------+
```

## Steps (do in this order)
1. Globe renders with night-sky look and token from env.
2. Satellite dropdown (from `/satellites` or mock) and an orbit line (from `/orbit/{id}`).
3. Conjunction list as red/amber/green cards, sorted by risk; click selects.
4. On select: fly the camera, show the second object and a pulsing marker at the close approach.
5. Burn panel: button "Plan avoidance burn" -> POST `/burn` -> show dv, fuel, Pc before -> after, and the re-screen badge.
6. Demo mode toggle -> `/demo`.
7. Loading, empty ("No risky approaches in 72h"), and error states (offline banner). Polish with smooth animations.
8. Responsive enough to project on a big screen. Test at 1920x1080 and a laptop size.

## Antigravity prompts (paste after AGENTS.md; attach LEAD's design tokens and wireframe)

**Prompt 1 (globe):**
```
Work only in frontend/. Read AGENTS.md first.
Set up a Vite vanilla JS app with CesiumJS (npm i cesium, copy Cesium static assets as Vite requires). Read the token from VITE_CESIUM_TOKEN. Render a dark, cinematic globe with a starry background, no default UI clutter. Add a satellite dropdown and draw the selected satellite's orbit as a glowing polyline using data from a function getOrbit(noradId) that reads backend/mock/orbit.json for now. Keep an api.js file with BASE_URL and a USE_MOCK flag.
```

**Prompt 2 (alerts):**
```
Using design-tokens.css, build the left conjunction list from getConjunctions(noradId). Each card shows level color (HIGH red, WATCH amber, LOW green), the other object's name, time to close approach as "in 41 h", miss distance, estimated Pc as "1 in N", and the plain-English explain sentence. Clicking a card flies the Cesium camera to the encounter and shows a pulsing marker plus the second object's position.
```

**Prompt 3 (burn panel):**
```
Build the right-side burn panel. Button "Plan avoidance burn" calls POST /burn with the selected conjunction id. Show delta-v in m/s, fuel in grams, Pc before -> after with an animated bar, and a green badge "Re-screen: no new conjunction" or an amber list of new conjunctions. Add loading and error states. Include a clear small label: "Estimated. Decision support only."
```

**Prompt 4 (polish):**
```
Polish the UI for a hackathon demo: smooth camera fly-to, pulsing close-approach marker, skeleton loaders, offline banner, Demo mode toggle calling /demo with a visible "DEMO MODE" tag, keyboard shortcuts for next/prev conjunction, and a layout that looks great on a 1920x1080 projector. Do not change the API contract.
```

**Prompt 5 (wire to real API):**
```
Switch USE_MOCK to false, point BASE_URL at http://localhost:8000, and add a CORS-friendly fetch wrapper with timeouts and a friendly error banner. Verify every endpoint in AGENTS.md renders correctly.
```

## When done, tell LEAD
"Frontend works on mock data; ready to connect to the real API."

## Watch-outs
- Cesium assets (workers, widgets CSS) must be copied/configured correctly or the globe is blank. If stuck over 30 minutes, tell LEAD.
- Don't drop thousands of entities on the globe at once. Show only the selected pair, plus a light sample of others.
- Keep the token out of Git.
