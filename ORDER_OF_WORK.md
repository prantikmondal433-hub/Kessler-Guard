# Kessler Guard — Order of work + Drawbacks and fixes

## PART 1: Order of work (what comes after what; each phase ends with a GATE you check)

**Phase 0 — Before the event**
Installs, repo, branches, tokens, offline snapshot, files committed.
GATE: everyone can run `python --version`, `node --version`, open Antigravity, and push to GitHub.

**Phase 1 — Foundation (LEAD only, others wait or prepare)**
Lead: models.py -> mock data -> mock FastAPI -> wireframe -> design tokens.
Others: read their file, set up their folder, make a "hello world" run.
GATE: `GET /conjunctions` returns mock data; Member C can fetch it.

**Phase 2 — Parallel build, round 1 (everyone works at once)**
A: load_catalog -> propagate -> screen -> find_conjunctions.
B: Pc + levels + explanation -> build Conjunction objects (using fake input).
C: globe -> dropdown -> orbit line -> conjunction cards (using mock).
Lead: finish design review, test mock end-to-end, help whoever is stuck.
GATE (important): real conjunctions from A, scored by B, appear in C's list through the real API. If this is not done, stop adding anything new until it is.

**Phase 3 — Parallel build, round 2**
A: orbit_track, satellite list, validation against SOCRATES.
B: burn planner -> fuel -> re-screen -> demo scenario.
C: fly-to, pulsing marker, burn panel, loading/error states.
Lead: wire /burn and /demo, test the full flow.
GATE: the full demo works start to finish at least once without internet issues.

**Phase 4 — Polish and honesty**
Design polish (animations, readable numbers), correct all labels and numbers, write docs/validation.md and docs/pitch.md, update slide numbers to match the real output.
GATE: someone who has never seen the project can use it without help.

**Phase 5 — Safety net**
Record a backup demo video, test offline mode, run on the exact laptop and screen used for presenting, push final code, README with run steps.
GATE: app starts with one command; video exists.

**Phase 6 — Pitch**
Rehearse 3 times with a timer; practice judge questions; assign who speaks about what.
GATE: pitch fits the time limit with the live demo inside it.

**Phase 7 — Freeze**
No new code. Only fix demo-breaking bugs. Rest.

---

## PART 2: Drawbacks and their solutions

| # | Drawback | Why it hurts | Solution |
|---|---|---|---|
| 1 | Slide promises more than 24 hours can build (10,000+ objects, Slack/email alerts, Redis, Space-Track CDM) | Judges test claims; overclaiming costs technical and credibility points | Build the 3-feature MVP. Say "future work" for the rest. Report the real object count and timing |
| 2 | Pc from TLEs is not scientifically exact | A technical judge may challenge it | Label "estimated Pc," show assumptions in config, explain TLE has no covariance, show a few SOCRATES comparisons |
| 3 | Real close approaches are rare, so the demo may look empty | Boring or empty demo = low innovation/design score | Seeded Demo mode with a clearly labeled test scenario plus the real engine; also screen a busy orbit satellite |
| 4 | Burn physics is simplified (two-body + SGP4 difference) | Expert mentor may object | State the method honestly: differential correction; "decision support, not flight software" |
| 5 | Slide mockup numbers (38 g, 0.42 m/s) won't match real output | Looks inconsistent | Show real outputs; the slide says "concept mockup," but update numbers if you edit slides |
| 6 | Many teams build plain dashboards; yours could look similar | Design is 25% | Spend real effort on the globe, color story, plain-English wording, smooth animation |
| 7 | Venue Wi-Fi fails or CelesTrak blocks you | Live demo dies | Offline snapshot, cache, local run, backup video |
| 8 | Teammates blocked waiting for each other | Wasted hours | Mock API and fake inputs from hour 1; strict API contract |
| 9 | Merge conflicts / AI agents editing each other's files | Broken code near the end | Folder ownership, separate branches, only Lead merges |
| 10 | Cesium setup eats hours (blank globe) | Frontend delay | Member C starts first, 30-minute limit then ask Lead; fallback to a simpler Cesium example |
| 11 | AI-generated code that nobody understands | Judges ask "how does it work?" | Each member can explain their module in 1 minute; Lead quizzes them before the pitch |
| 12 | Too much text in the pitch | Judges lose interest | One diagram, big numbers, live demo as the main part |
| 13 | Over-engineering and feature creep | Unfinished app | Freeze features at Phase 4; anything new goes in "next steps" |
| 14 | Team fatigue | Silly bugs, weak pitch | Sleep in shifts, regular water/food, no big changes in last 3 hours |
| 15 | Rule risk: "must be built during the event" | Disqualification | Do only setup tonight (installs, repo, mock data structure, design sketch); write the actual project code during the event. Check the DevNexus rules first |

## PART 3: Impress the mentor (during mentoring sessions)
- Show the working flow first, then ask one specific question ("Is our Pc assumption reasonable?").
- Bring one number you measured (screening time, SOCRATES match).
- Ask what they would cut or improve, and visibly apply it.

## PART 4: Should you go? Chances
- Go. You already have a clear, original-feeling idea, free tools, and a split plan. The cost is one weekend; the gain is a portfolio project, a demo video, and real winning chances even if you don't place.
- My rough estimate (I cannot see the other teams, so this is a judgment, not data):
  - Working demo, good design, honest claims: about 30-40% for top 3, about 65-75% for top 10.
  - Demo breaks or looks plain: under 10% for top 3.
  - If you also nail the pitch and design: it can go to 40-45%.
- The biggest factors you control are the live demo and the UI polish.
