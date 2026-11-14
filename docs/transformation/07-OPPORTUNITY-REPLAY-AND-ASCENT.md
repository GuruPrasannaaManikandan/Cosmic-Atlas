# Opportunity replay storyboard, Mars opacity, and the surface-to-orbit ascent

This report covers the two recordings of 12 Nov 2026:
* 06:36, 64 s: the Opportunity replay;
* 06:38, 62 s: "Return to orbit".

Both were reviewed frame by frame at 2 s intervals, including the final seconds. Evidence (screenshots, JSON) is in `docs/transformation/opportunity/`.

## Root causes

| # | Defect in the recordings | Root cause (traced in code) |
|---|---|---|
| 1 | Mars looks transparent: stars visible on the disc (replay 0:08–1:04) | `relive/scene/effects.tsx` `Stars`: the starfield is a camera-centred shell of radius **1e5 m**, drawn transparent with depth test. The scene uses a log depth buffer with the far plane at 1e13 m. From more than ~100 km away the planet is farther than the shell, so every star passes the depth test **in front of** Mars. `SkyDome` (radius 9e4 m) did the same, tinting the globe. The planet material was always opaque (MeshStandardMaterial, depthWrite on, no alpha); the shells were in the wrong place. |
| 2 | After egress, 14 years shown as a tiny dot on a global Mars | `relive/scripts/opportunity.ts` + `flight.ts` `merFrame`: by design, `t ≥ MER_OVERVIEW_T0` returned an orbital frame with **no objects**, and the phases were flagged `told`. The timeline advanced through 17 dated milestones over the same globe and marker. |
| 3 | Surface / global switches without reason | The cuts were caused by (2) and by the descent and ascent frames switching between a flat local plane and a bare globe (5). |
| 4 | Completion screen covering the planet | `ReliveMission.tsx`: the ending reused the centred intro card (`relive-intro`, ~560 px). |
| 5 | Ascent: brown backdrop, then Mars suddenly appears at ~100 km; square terrain platform | `relive/expeditionFlight.ts` `marsReturn` / `marsHop`: below 9 km the frames used `mars-local`, a **flat illustrative plane** in a site-local frame with no planet. Above it, `mars` showed a **bare globe** with no terrain at the site. The two frames shared nothing, and the camera jumped between them. In Unity, the Victoria tile was isolated (fixed in task 05/06 with the CTX / MOLA rings). |
| 6 | Displayed altitude vs visuals | The counter was `frame.alt` from the same function as the position, so it was consistent, but in two unrelated frames. It now drives one planet-centred position: the tests require the altitude and the vehicle's distance from the centre (minus R) to agree within 2 m. |

## What changed

### Mars opacity (all Relive Mars views)
* `Stars` sits at half the camera's far plane (5e12 m) and `SkyDome` at 0.45 × far. Both are behind every body, so the planet's depth hides them.
* Stars and the Sun sprite are excluded from fog.
* The atmosphere rim is unchanged: it is a separate additive shell outside the surface.
* Not a black sphere and not a hidden starfield. Measured: **0 star pixels** on 253,734 Mars-surface pixels; 1,209 star pixels in open space in the same view (`opacity_diff_cruise_sep.png`).
* The orbital explorer's starfield is the catalogue at light-year distances (always behind), so it was not affected.

### One planet-attached terrain system (new)
`relive/marsSurfaceData.ts`, `relive/scene/marsSurface.tsx`:
* **Data.** The same site packages the Unity player draws, in the package frame (east / north / up, curvature included):
  * the HiRISE tile (Victoria 2 m; landing sites 1 m read every 4th post);
  * the 24 m ring;
  * the 200–250 m CTX / MOLA far ring.
* **Planet-centred frames.** Layers sit on the sphere at the site (`SITE·R + e·east + n·north + u·up`).
  * The globe's shader discards a disc under the far ring, so a crater below the reference sphere (Endeavour, Victoria) is not buried.
  * The far ring's outer band is blended radially onto the sphere where the globe resumes.
* **Colour.**
  * The far ring and the landing-site 24 m rings use the globe's own map (per-vertex UV from each vertex's planet direction), so colour is continuous by construction.
  * Layers with their own HiRISE / CTX image are toned to the globe's mean colour around the site; both images are measured.
* **Under-layers.** A coarser layer is filled under the finer ones with their height minus 1–3 m (it was cut out there, so the browser mesh had a one-cell gap along every boundary). The 25 m lowering the Unity pipeline applies to landing-site far rings is added back.
* **Level of detail.** HiRISE → 24 m → 200–250 m → globe, nested and drawn together, handing over to the globe at 2,500 km, where the site is a few pixels across.
* **Haze.** `MarsHaze` (`effects.tsx`) is exponential fog at the camera's height (scale height 11.1 km): thick near the ground, gone in orbit, thicker in dust storms. It is ILLUSTRATIVE density.

### Opportunity storyboard (`scripts/opportunity.ts`, `flight.ts`, new `oppSurface.ts`, `craters.ts`)
Each event maps to a scene, a camera and the hardware.

| Events | Scene (what the student sees) | Data behind it |
|---|---|---|
| Launch → stage 3 → separation | Delta II 7925H, nine strap-on solid boosters (GEMs), fairing halves, Star-48B, spacecraft; the camera follows | unchanged (PDS / JPL values) |
| Cruise | the cruise stage up close, then the Type I trajectory between Earth and Mars, then the spacecraft again before the approach (new shots) | computed planet positions |
| Approach, entry | aeroshell over the real globe; **now over the measured Victoria terrain package** | reconstructed EDL times (Desai & Knocke 2004) |
| Parachute, heat shield, bridle, retro-rockets, airbags, 26 bounces, rest | full-size hardware in the airbag sequence (no sky crane) | unchanged |
| Petals, airbag retraction, egress | the lander opening, the rover rolling off (close camera) | unchanged |
| Water (Eagle outcrop), out of Eagle | rover beside the lander inside Eagle crater, then on its rim | Eagle = traverse origin |
| Endurance | establishing view of the crater, then the rover inside | Endurance = the traverse box of sols 94–319 |
| Heat Shield Rock, Purgatory | rover south of Endurance; ~2 km south (APPROXIMATE) | script's sourced location |
| Victoria arrival, dust storm, entry | the real crater (HiRISE DTM); the rover on its **recorded drives**; the scene darkens in the storm | WUSTL traverse sols 951–1686 |
| Viking record, Endeavour, LRV record, Solander, marathon, steepest slope | across the plains to Endeavour's rim (CTX / MOLA, ~22 km crater) | rim measured; arrival spot ILLUSTRATIVE |
| Perseverance Valley, last signal, end | the last traverse point (sol 5081); the 2018 storm darkens the scene | `fit_traverse.json` final point |

* **Positions.** `scripts/mars/build_opportunity_replay.py` (new) writes `mars-sites/victoria/opportunity_route.json` (anchors, plus how each was obtained), `tile2m.*` and `tile_albedo.jpg`.
* **Rover placement.** The rover stands on the measured ground, tilted to the slope and turned along its travel. The lander stays in Eagle crater.
* **Shots.** Each surface milestone opens with an establishing view of its setting, then cuts to the rover up close at 30 % of the milestone. Scrubbing or jumping recomputes the same pure frame function, so the scene, the card and the timeline always show the same event.
* **Labels.** `illustrative` in the script says what is data and what is illustrative (straight routes between milestones; spots inside Eagle and Endurance; Purgatory; Endeavour arrival). The rover model is not articulated, so arm work is shown by stopping at the target.

### Educational layer (`relive/story.ts`, `ReliveMission.tsx`)
* 27 events gained **"Why it mattered"** under the card's what / how text, in plain words.
* Claims are kept to what the sources support; two first drafts were softened (the "first meteorite" and "older rocks" wording).

### Completion screen
* A **compact corner panel** (16 % of the screen) over the final scene: the rover in Perseverance Valley stays visible.
* Content:
  * planned vs actual (90 sols, about 1 km vs more than 14 years);
  * 45.16 km;
  * four achievements;
  * final status (NASA, 13 Feb 2019);
  * what it left behind;
  * sources.
* Actions: **Replay a milestone…** (all jumps), Explore Victoria crater, Return, Watch again.

### Surface-to-orbit ascent, carrier hop, expedition landing (`expeditionFlight.ts`, `expedition.ts`)
* `marsReturn`, `marsHop` and the outbound descent now use **one planet-centred frame** from the ground to orbit, over the site's measured terrain.
* There is no `mars-local` → `mars` switch, so the camera never cuts.
* Altitude is the position: `frame.alt` equals the vehicle's distance from the centre minus R.
* Shot ladder: carrier at 45 m → 160 m → 900 m → 6 km ("Atmosphere") → 60 km ("Upper atmosphere") → orbit, eased in log distance. The haze thins with height and the stars appear naturally.
* The conceptual label remains on every flight. Opportunity's own replay contains no return-to-orbit (it never had one).

## Test results (real Chrome, GPU, with the backend running)

| Check | Result |
|---|---|
| `tsc --noEmit` | clean |
| `vitest` | 33 files, **306 / 306**. The design tests were updated to the new behaviour, and nothing was loosened: the surface years have the rover and lander on `pkg: victoria`; the expedition flights stay planet-centred with altitude = position; the ascent is monotonic with no jumps; Eagle is at its traverse offset. |
| `npm run build` | passes |
| **`scripts/e2e/opportunity_storyboard_check.py` (new)** | **39 / 39** |
| `relive_check.py` | PASS, 0 console errors |
| `expedition_check.py` | 25 / 25 |
| `mars_exploration_check.py` | 48 / 48 |

What the storyboard check verifies:
* **25 events, launch to last signal.** The expected hardware is in the frame and the subject is large on screen, from 0.06 of the screen height (the cruise stage) to more than 1. Surface events are on the measured terrain (`pkg victoria`), with the close view within 60 m and no far-away marker.
* **Dust.** The 2007 storm darkens the scene.
* **Opacity.** **0 star pixels on 253,734 Mars-disc pixels**, with 1,209 star pixels in open space in the same view (`opacity_diff_cruise_sep.png`).
* **Completion.** The panel covers 16 % of the screen and shows 45.16 km and the status, with "Replay a milestone". The rover stays in the scene.
* **Ascent.** At 300 m, 393 m, 2.4 km, 8.1 km, 20 km, 44 km, 106 km and 366 km:
  * one `mars` frame throughout;
  * `frame.alt` matches the vehicle's planet distance to well under 2 m (to the millimetre in practice);
  * altitude never decreases;
  * 0 % black below the horizon up to 106 km (at 366 km the black is space beside the globe);
  * terrain is drawn at every stage up to the orbital view.

Screenshots in `docs/transformation/opportunity/`:
* `NN_<event>_a/b.jpg`: establishing view and close view;
* `asc_*.jpg`: the ascent ladder;
* `99_completion.jpg`.

Two earlier failures were caused by the test environment, not the app:
* The HTTP 500 came from the app's `/api/health` probe while the optional backend was not running. It was rerun with the backend; the storyboard check now records failing URLs and ignores only `/api/`.
* One D-test read a card before it rendered; the test now waits for it.

## Files
* **New**
  * `frontend/src/relive/marsSurfaceData.ts`
  * `frontend/src/relive/scene/marsSurface.tsx`
  * `frontend/src/relive/oppSurface.ts`
  * `frontend/src/relive/craters.ts` (moved out of `env.tsx`)
  * `scripts/mars/build_opportunity_replay.py`
  * `scripts/e2e/opportunity_storyboard_check.py`
  * `frontend/public/mars-sites/victoria/{opportunity_route.json, tile2m.bin, tile2m.json, tile_albedo.jpg}`
  * this report
* **Modified**
  * `relive/scene/effects.tsx` (stars and sky at infinity, `MarsHaze`)
  * `relive/scene/env.tsx` (globe hole, terrain in both Mars environments, Eagle patch on measured ground)
  * `relive/scene/ReliveScene.tsx` (haze, dust light)
  * `relive/flight.ts` (`pkg` / `dust` on frames; Opportunity entry and local frames on the Victoria package; surface-years frame)
  * `relive/scripts/opportunity.ts` (phases, storyboard shots, cruise shots, illustrative notes)
  * `relive/expeditionFlight.ts` (planet-centred descent, return and hop; `ExpeditionTarget.pkg`)
  * `expedition/expedition.ts` (`pkg`)
  * `relive/story.ts` ("why it mattered"; `COMPLETION`)
  * `relive/ReliveMission.tsx` (why line; compact completion)
  * `relive/relive.css`
  * tests: `relive/relive.test.ts`, `relive/lifecycle.test.ts`, `relive/expedition.test.ts`, `mars/marsNav.test.ts`
  * `scripts/e2e/mars_exploration_check.py`

Nothing was committed or pushed.

## Remaining limitations
* **Traverse positions.**
  * Only the Victoria part (sols 951–1686) uses Opportunity's recorded drives.
  * The other anchors come from the earlier fit of the full WUSTL traverse, whose CSV is not on this machine: Eagle (the origin), Endurance (the sols 94–319 box) and the final sol 5081 point.
  * Between milestones the route is a straight line, labelled illustrative. The full CSV (a download, which needs your approval) would put every day on its recorded spot.
* **Rover model.** The NASA rover model in the replay is not articulated, so arm and instrument work is shown by the rover stopping at its target with a close camera. The articulated MER is in the Unity scene, not the Relive engine.
* **Landing-site edges.** The tile's edge shows as a change of texture and tone against the 24 m ring when seen low from a landing site's edge; it is not a gap. MOLA-filled areas look smooth because that is the data's resolution.
* **Haze strength, dust-storm dimming and the ascent apex** are illustrative values.
* **Unity's own carrier lift-off** (before the flight takes over at ~300 m) uses the rings from task 06. The Relive flight continues on the same data, coarser.
