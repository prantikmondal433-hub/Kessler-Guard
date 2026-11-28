# LEAD — Design, time, integration, pitch (this is YOU)

Your five jobs: (1) design before anyone builds, (2) keep the order of work, (3) wire everything together, (4) guard honesty and scope, (5) own the pitch and demo.

## Before the event (tonight)
- Make a GitHub repo `kessler-guard`, add the 3 teammates, create branches `a-screening`, `b-risk`, `c-frontend`, `lead`.
- Everyone installs Antigravity, Python 3.11, Node 18, Git (see list in the chat).
- Register on Space-Track (optional), get Cesium ion token for Member C.
- Download `tle_snapshot.json` (offline backup) and commit it.
- Put AGENTS.md and the 3 member files in the repo.

## Hour 0-1: your setup tasks (everyone waits for these)
1. Create `backend/models.py` from AGENTS.md.
2. Create `backend/mock/` with: `satellites.json`, `conjunctions.json` (3 events: HIGH, WATCH, LOW), `orbit.json`, `burn.json`, `demo.json`. Antigravity can generate these; you check they match the contract.
3. Create `backend/main.py` with all endpoints returning mock data (so Member C's code works immediately).
4. Draw the wireframe (paper or Figma) and write `frontend/design-tokens.css`.

**Prompt for you (Antigravity):**
```
Read AGENTS.md. Create backend/models.py with the pydantic models from the file. Create backend/mock/*.json matching the contract (3 realistic conjunctions: HIGH Pc 3.2e-4 in 41h, WATCH 8.0e-6 in 58h, LOW 2.1e-8 in 66h; a burn result; a 100-minute orbit track). Create backend/main.py with FastAPI and CORS enabled for http://localhost:5173 serving every endpoint from mock files. Add a USE_MOCK env flag. Show me the run command.
```

## Design spec (give to Member C)
- Style: "mission control". Near-black background `#05070F`, panels `#0E1230`, border `#2A3170`.
- Accent cyan `#4FC3F7`, indigo `#4F46E5`. Risk colors: red `#EF4444`, amber `#F59E0B`, green `#22C55E`.
- Text: white for titles, soft grey-blue `#9AA5CE` for body. Font: Inter or system sans; numbers in a monospace font.
- Rules: big readable numbers, plain-English first, jargon second. One strong glow on the HIGH alert, everything else calm. Always show the label "Estimated. Decision support only."
- Matching your slide deck colors makes the demo feel like one product.

**Prompt to create the design tokens + a static mockup (Antigravity):**
```
Create frontend/design-tokens.css with CSS variables for the colors above, spacing, radius 14px, and typography. Create a static mockup.html of the 3-panel mission-control layout using those tokens and mock data so we can review the look before Cesium is wired in.
```

## Integration order (you run this)
1. Hour 1-2: mock backend + design tokens done -> tell members to start.
2. After A's step 3: switch `/conjunctions` to real data (A's function wrapped by B's builder).
3. After B's step 4: connect `/burn` and `/demo`.
4. After C's prompt 3: connect real API (USE_MOCK=false).
5. Run the full flow end-to-end: dropdown -> conjunction list -> burn -> re-screen. Fix gaps.

**Prompt for wiring (Antigravity):**
```
In backend/main.py replace mock responses with real calls: /satellites -> screening.popular_satellites; /orbit -> screening.orbit_track; /conjunctions -> risk.build_conjunctions(screening.find_conjunctions(...)); /burn -> risk.plan_burn + risk.rescreen_after_burn; /demo -> risk.demo_conjunctions. Keep USE_MOCK as a fallback and keep an in-memory conjunction cache keyed by id. Add a smoke test script that calls every endpoint.
```

## Pitch + demo (write into docs/pitch.md)
Demo script (about 2 minutes): open app -> pick satellite -> red alert appears -> click it, globe flies to the encounter -> read the plain-English line -> "Plan avoidance burn" -> Pc drops, fuel shown -> "re-screen OK."
Slide order: problem -> who suffers -> demo -> how it works (one diagram) -> honest limits -> impact -> next steps.
Say the words "innovative," "scalable" and "free" with evidence next to each.

## Likely judge questions (prepare short answers)
- "Is the Pc real?" -> It's an estimate. Public TLEs have no uncertainty data, so we assume it and show our assumptions. With CDM data from Space-Track, the same engine can use real covariance.
- "How is this different from Space-Track / commercial services?" -> Free, explainable, built for small teams, shows fuel cost and checks the burn doesn't create a new risk.
- "Does it scale?" -> Screens one satellite against the whole catalog in X seconds (use Member A's measured number).
- "What did you actually build in 24 hours?" -> Be exact and show the working flow.
- "What would you do next?" -> Slack/email alerts, real covariance, multi-satellite fleets.

## Your honesty checklist (before demo)
- Every number on screen comes from the code, not the old slide mockup.
- Demo mode is labeled. Unbuilt features are labeled "future work."
- Backup demo video recorded and a local copy of the app runs without internet.

## Your daily rhythm
Every 2 hours: 5-minute standup (done / blocked / next). Merge to main only when the run command works. Hour 23: freeze code.
