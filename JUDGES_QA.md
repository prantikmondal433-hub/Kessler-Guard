# Kessler Guard: judges and mentor Q&A

Use only the answers that match what you really built. Fill every [brackets] with a number you measured. If a feature isn't done, say "that's our next step."

## The 30-second opener
"A student CubeSat can't afford collision warnings, and every dodge costs fuel it can't refill. Kessler Guard is a free early warning for Low Earth Orbit. It finds close approaches in the next 72 hours, estimates the risk, accounts for solar activity that makes orbit predictions less certain, and recommends the cheapest burn. Then it re-checks that the burn doesn't create a new problem."

---

## A. Problem and idea

**1. What problem are you solving, in one sentence?**
Small satellite teams have no free, understandable way to know if they should spend scarce fuel to dodge a close approach.

**2. Who is it for?**
University and startup CubeSat teams in Low Earth Orbit. They fly small satellites with limited fuel and no dedicated flight-dynamics expert.

**3. Why does this matter? Isn't space big?**
Objects in LEO cross at about 7 km/s, and a collision creates many fragments that threaten other satellites. That chain reaction is the Kessler Syndrome. LEO is getting crowded with constellations, so more small teams need these warnings.

**4. How is this different from what exists?**
Commercial services and government feeds exist, but they're aimed at large operators, often need expertise to interpret, and rarely say how much fuel a dodge costs. Ours is free, written in plain English, and fuel-aware. It also checks that a burn doesn't create a new risk.

**5. What's the innovation?**
Three things together: space-weather-aware uncertainty, a fuel-optimal burn-timing search, and an automatic re-screen after the burn, all explained in plain language.

---

## B. Accuracy (the mentor's focus)

**6. How accurate is your risk number?**
It's an estimate. Public TLE data has no uncertainty information, so we assume a position uncertainty and show the assumptions on screen. Official operators use covariance data from tracking agencies. If real covariance is available, the same engine can use it.

**7. You mentioned solar storms. How do they affect your result?**
Solar activity heats the upper atmosphere and raises its density at satellite altitudes. More density means more drag, which changes where a satellite really is compared with where the orbit data says. We read F10.7 and Kp from NOAA's space weather service, turn them into a drag factor, and widen the uncertainty. For the demo, a "Simulate solar storm" toggle shows a WATCH event escalating to HIGH. It is labeled as a simulation.

**8. Is the storm effect real or made up?**
The effect is real. SpaceX reported losing up to 38 of 49 newly launched Starlink satellites after a geomagnetic storm in February 2022, because the extra drag was too much to climb out of. Our drag factor is a simple engineering heuristic for that effect, not a calibrated density model. A future version would use a model such as NRLMSISE-00 or JB2008.

**9. What about "vacuum pockets" in space?**
There aren't literal vacuum pockets in LEO. What changes is the density of the very thin upper atmosphere, which varies with solar activity, day and night, latitude and storms. That variation is why predictions drift, so we treat it as uncertainty that depends on altitude, the satellite's drag sensitivity (BSTAR) and solar activity.

**10. Do you use anything beyond miss distance?**
Yes. Uncertainty grows with the age of the orbit data, is larger at lower altitudes, scales with the object's drag sensitivity, and increases during active space weather. We also report a conservative maximum probability so that a large uncertainty never makes the risk look smaller than it could be.

**11. How did you validate it?**
[Say what you really did.] We compared [N] results with CelesTrak's SOCRATES report and the closest approach times and distances matched within [X]. Our unit tests cover [list]. We don't claim certified accuracy.

**12. What about solar radiation pressure and solar-powered satellites?**
Radiation pressure is a smaller effect than drag at these altitudes, but it matters for satellites with large panels relative to their mass. Many CubeSats are solar powered, and available power limits electric thrusters. We model the thruster type, not the power budget. Both are next steps.

**13. What if the orbit data is wrong or old?**
Uncertainty grows with data age, so old data produces a wider, more cautious estimate. We also recommend re-checking with a fresh orbit update before committing to a burn.

---

## C. Fuel efficiency

**14. How do you save fuel?**
For a near-circular orbit, an along-track burn shifts the satellite by about 3 × delta-v × lead time. A burn made earlier needs much less delta-v for the same shift. Our planner searches burn times and directions and picks the cheapest one that reaches the target miss distance. In our demo, a burn 18 hours ahead uses about [0.2 g] versus about [1.8 g] for a last-minute burn, around [89%] less. [Use the real numbers from your planner.]

**15. If earlier is cheaper, why not burn immediately?**
Earlier burns rely on older, less certain data, and the event might disappear after a data update. So the tool shows the trade-off and recommends re-checking before burning. Burning on a bad prediction wastes the fuel you were trying to save.

**16. What about different thrusters?**
We have presets for cold-gas thrusters and electric thrusters. Electric thrusters have far higher efficiency, so the same delta-v costs much less propellant. [Say whether the UI shows it.]

**17. Are there fuel-free options?**
Yes. Some operators use differential drag by changing the satellite's attitude to change its cross-section, which shifts timing without propellant. It's on our roadmap, not built.

**18. Does the burn plan create new risks?**
We re-screen the post-burn orbit against the catalog and show any new close approach. The result is "no new conflict" or a list.

---

## D. Technical

**19. What's your tech stack and why?**
Python with FastAPI for the backend, the SGP4 library for propagation, NumPy and SciPy for the math, CelesTrak and NOAA for free public data, and CesiumJS for the 3D globe. All of it is free and open, which fits our free-for-small-teams goal.

**20. Does it scale?**
Screening one satellite against [N] objects over 72 hours takes [X seconds] on a laptop. Screening a whole fleet would batch that work. We haven't built that part.

**21. What happens if the internet fails?**
We cache the orbit data and space weather, and keep an offline snapshot. The app falls back to saved data and says so on screen.

**22. Why only LEO?**
Collisions concentrate there, and it's where CubeSats and constellations live. GEO has a different, slower problem.

**23. How did you use AI tools?**
We used the Antigravity IDE with AI agents to write code, but we set the architecture, API contract and folder ownership first, ran every module's tests ourselves, and each member can explain their own part. The design choices, assumptions and honest limits are ours.

---

## E. Design and UX

**24. Why this interface?**
Mission-control layout so a first-time user understands it in seconds: alerts on the left, a 3D globe with the encounter in the middle, and the plan on the right. Plain English comes first and the technical numbers second. Only the HIGH alert glows, and red, amber and green are reserved for risk.

**25. How do you avoid overwhelming non-experts?**
Each alert ends with a next step. The "How we estimated this" drawer shows assumptions only when someone asks.

---

## F. Impact and feasibility

**26. What's the impact?**
It gives small teams a decision they couldn't make before, so they can avoid unnecessary burns and respond to real risks. That helps protect their mission and keeps orbits safer for everyone.

**27. Is it feasible to run for real?**
The data sources are free and public, and the whole stack is open source. A real deployment needs better uncertainty data, a validated density model and operator feedback.

**28. How would it make money or sustain itself?**
Free for students and small teams. Possible paid tiers for fleet monitoring, alerts and API access. [Mention only if asked, and keep it short.]

**29. Could this be misused?**
It's decision support using public data. We label it as an estimate and recommend verifying with official sources before any maneuver.

---

## G. Tough ones

**30. What's not finished?**
Be exact, for example: "Fleet monitoring, email and Slack alerts, a calibrated density model, power-budget modeling and differential drag. The core flow of screening, risk, optimized burn and re-screen works end to end."

**31. What would you do with another month?**
Add real covariance data, a proper density model, fleet monitoring, alerts and validation against more historical events.

**32. Why should you win?**
"A working, honest tool for a real problem, with the one thing most teams skip: it tells you what its numbers mean, how sure it is, and how much it costs you in fuel."

---

## Tips
- Answer in two sentences, then stop. Judges follow up if they want more.
- If you don't know, say "we haven't tested that, our assumption is X."
- Give each member a topic: M1 screening and burn, M3 interface and design, Lead the risk model and pitch, M2 the problem and impact.
- Never say "accurate" without "estimated." Never claim a feature you haven't shown working.
