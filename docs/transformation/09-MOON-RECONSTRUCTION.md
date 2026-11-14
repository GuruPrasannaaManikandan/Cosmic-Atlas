# Lunar exploration reconstruction: Neil, lighting, torch, landing, takeoff, discovery

Neil is the name of this application's **fictional** exploration avatar. Neil is not Neil Armstrong and is never
presented as him. The historical astronauts appear only in the sourced mission stories.

Evidence (screenshots and the JSON report) is in `docs/qa/moon-reconstruction/`. The check script is
`scripts/e2e/moon_reconstruction_check.py`.

## 1. Audit (before), with a comparison to Mars

| Area | Finding (traced in code) | Mars, for comparison |
|---|---|---|
| Darkness | `SurfaceScene` used a **fixed** tone-mapping exposure. The Apollo landings happened with the Sun 10–25° above the horizon, so sunlit regolith received only sin(10–25°) = 0.17–0.42 of the overhead light and every site rendered underexposed. The darkness was an exposure problem, not missing light. | Unity's HDRP-style exposure follows the Sun and dust (`ApplySun`). |
| No torch | There was no light source for the shadowed or night side, so night dates were black apart from Earthshine. | THEIA has headlights. |
| Astronaut | A simple capsule rig: no hands, visor frame, life-support detail or identity. | THEIA is a detailed model. |
| Landing text | The overlay said "Touchdown on the measured LROC terrain…" during the **whole** descent, before the lander touched down. | The Unity carrier reports its own phases. |
| Relive Moon | The Moon environment used illustrative crater caps, not the measured terrain. | Mars already used the planet-attached site packages (task 07). |
| Return ascent | A chase camera from below the lander looked straight up into the sky, so the takeoff looked like a black void. The Sun in the flight was illustrative, not the site's. | Fixed for Mars in task 07 with "top" shots. |
| Discovery | A large full-width "DISCOVERED" banner with only the name. | Mars uses a compact card. |
| Audio | No lunar audio model. | Mars has the propagated soundscape (task A). |

## 2. What changed

### Neil (`surface/models/Astronaut.tsx`)
* Documented as the fictional avatar NEIL.
* Added:
  * a name tag (a CanvasTexture reading "NEIL");
  * gloves with fingers and boot treads;
  * umbilical hoses and PLSS vents;
  * a visor frame;
  * two helmet-lamp housings whose lenses glow when the torch is on.
* The HUD header says "MOON SURFACE · APOLLO NN · NEIL, LUNAR EXPLORER". Check A1 confirms "Armstrong" never appears in Neil's identity.

### Lighting (`ExposureMeter` in `surface/SurfaceScene.tsx`)
* Exposure is metered for sunlit regolith, the way the Apollo cameras were set:
  * by day, `exposure = clamp(0.6 / max(0.12, sin(Sun elevation)), 1, 3.4)`, eased over about 0.5 s;
  * at night, a fixed 1.5 (Earthshine plus the torch).
* **No light is added.** The ambient term stays at 0.03 and there is still no sky light, so shadows stay deep (there is no air to scatter light into them).
* Measured at Apollo 15, Sun 18°:
  * exposure 1.09;
  * ground mean luminance 58 / 255;
  * 9 % of ground pixels still black shadow (check C2).

### Neil's helmet torch
* **The light.** A real `spotLight` from the helmet (feet + 1.72 m):
  * aimed along the view direction, 0.18 rad down;
  * **aimed at the instrument** while inspecting (measured 0.04 m from the object, check G3).
* **Physical properties:**
  * decay 2 (inverse square) and a 60 m range;
  * penumbra 0.45;
  * a 1024² shadow map.
* **Beam:** wide (0.6 rad, 140 cd-equivalent) or narrow (0.33 rad, 260).
* **No visible beam.** There is no volumetric cone (no air to scatter it): the torch shows only where it lands. Check B7 shows the sky luminance unchanged (12.6 → 13.2).
* **Controls:**
  * the "🔦 Torch" button in the top actions, plus a beam toggle while it is on;
  * the **T** key in exploration and inspection modes.
* **Auto-on** when the Sun is below 3°, **unless the user has chosen**. A manual choice is kept for the session (`sessionStorage abnf.moon.torch`) and never overridden (checks B5 and B8).
* **Performance fix found by the test.** Switching `.visible` changed the scene's light count, which forces three.js to recompile every material: the first switch-on stalled (intensity 21 / 140 after 1.6 s). Now:
  * the light always stays in the scene and only its intensity changes;
  * while it is off, its shadow map is not re-rendered (`shadow.autoUpdate = false`).
  * Switching is now immediate: 140 after 0.8 s (check B2).
* Measured at night (Sun −18°): the ground beside Neil goes from luminance 2.3 to 42.5 (check B6).

### Landing (approach → descent → touchdown → deployment)
* The flight ends with the conceptual lander's powered descent onto the measured LROC terrain (not a cut).
* The overlay follows the lander's **real height** (`landerAlt`, published from the scene):
  * "Powered descent · N m above the landing point" while it is up;
  * "Touchdown on the measured LROC terrain. Neil is getting ready to step out." only below 0.3 m.
* The state starts at 420 m, so the first frame can never say touchdown.
* Neil stays hidden for the whole descent and steps out after touchdown.
* Measured (checks D2–D4): the height goes 420 → 0 m and there is **no** "Touchdown" sample while the lander was above 0.3 m.

### Takeoff and return to orbit
* **Liftoff overlay:** "Engines starting: Neil is aboard", then "Liftoff · N m · the historic hardware stays where it was left", with the real height.
* **Return flight (`relive/expeditionFlight.ts` `moonReturn`):**
  * The Relive Moon environment now draws the measured site package (`moon:apollo-NN`: LROC DTM plus LOLA horizon, curvature included) on the globe, with the same hole and feather shader used on Mars. The ascent therefore climbs over the same terrain Neil stood on.
  * The Sun is the real direction at the site for that moment (`sunDirectionAtLunarSite`), so the light does not jump.
  * **Shots:** a broadside at liftoff, then "top" shots pulling back (220 m → 2.5 km → 20 km), then a Sun-side `lit` wide shot of the lunar orbit.
    * The old chase camera from below and its night-side wide shot (azimuth 120° + 0.6 rad ≈ 154° from the Sun) are gone.
* Measured (check E3), the black fraction of the lower frame across the ascent at 1, 4, 10, 30 and 60 %: 0.0, 0.0, 0.08, 0.006, 0.036. Before the fix it was 0.72 and 0.68.

### Discovery
* **The card.** "NEIL DISCOVERED · APOLLO 15", with:
  * the instrument name;
  * what it is and what it does (`plainObject`);
  * "Why it matters" (the sourced story's significance, discoveries or objectives part);
  * an **E · Inspect** button.
* **Placement.** When the find is the nearest object, the card takes the place of the "E Inspect" prompt. When another object is nearer, the card sits above that object's prompt, so E always means the nearest (found by the regression D2). The guide bubble docks above it through the existing HUD layout registry. It fades after 9 s, then the normal prompt returns.
* Inspect opens the record (check G2) and points the torch at the instrument.

### Audio on the Moon
* No sound travels outside: there is no wind or dust, and the lander's engine is not heard (pressure 0).
* Inside Neil's suit you hear only its fan and his breathing (contact path).
* Measured: wind 0, dust 0, engine 0; suit 0.05, breath 0.02 (check H1).
* See `08-PLANETARY-AUDIO.md`.

## 3. Results

**`moon_reconstruction_check.py`: 24/24 PASS** (final run, Chrome with GPU, 1440×900).

| Test | Checks | Result |
|---|---|---|
| A Neil | A1 identity, A2 on screen after egress | PASS |
| B Torch | B1 control, B2 spotlight with shadows and falloff, B3 beam width, B4 T key and manual choice, B5 manual off kept at night, B6 real illumination, B7 no beam in vacuum, B8 auto-on | PASS |
| C Lighting | C1 metered exposure, C2 readable ground with deep shadows | PASS |
| D Landing | D1 descent (not a cut), D2 real height, D3 no early touchdown, D4 egress after touchdown | PASS |
| E Takeoff | E1 liftoff text with height, E2 the return flight takes over, E3 no black void | PASS |
| G Discovery | G1 card contents, G2 Inspect, G3 torch on the instrument | PASS |
| H Audio | H1 vacuum, suit only | PASS |
| Z | no console errors | PASS |

**F Rendering** is covered by the frames in `docs/qa/moon-reconstruction/` (m05, m06, m09, m10, m12_*) and by
C2 and E3: no black overlays, spheres or holes were found in the lit views. Tranquility Base has no LROC DTM in the
packages, so its Relive frames still use the illustrative terrain there.

**One flaky run.** One of the four full runs failed E1/E2: the liftoff overlay disappeared about 0.4 s after
"Engines starting" and the return flight did not open. That run was made while vitest was running in parallel. A
dedicated reproduction under the same load (state sampled every 100 ms) did not reproduce it: the ascent ran normally
and the return flight took over at 13.4 s. The final run passed. The cause is not identified.

Regression results are listed in `08-PLANETARY-AUDIO.md` §9 (one table for both tasks).

## 4. Files

* **Created:**
  * `scripts/e2e/moon_reconstruction_check.py`
  * `docs/qa/moon-reconstruction/*`
* **Modified:**
  * `surface/SurfaceScene.tsx`: exposure meter; torch; auto torch; lander height; Moon soundscape; debug `lighting()`; T key.
  * `surface/SurfaceExperience.tsx`: torch control; Neil header; discovery card; landing and liftoff text; the Sound control in the surface header.
  * `surface/surfaceState.ts`: `torch`, `saveTorch`, `landerAlt`, debug type.
  * `surface/models/Astronaut.tsx`
  * `input/inputManager.ts`: `torch` action (T).
  * `relive/marsSurfaceData.ts`: `moonLayers`, `moon:` packages.
  * `relive/scene/marsSurface.tsx`: per-body globe holes.
  * `relive/scene/env.tsx`: measured Moon packages in the Moon environment.
  * `relive/expeditionFlight.ts`: Moon site `pkg`; real Sun on return; ascent shots.
  * `expedition/expedition.ts`: `pkg` for every site; `landerAlt` reset on liftoff.
  * `ui/styles.css`: card and torch styles.
  * `scripts/e2e/surface_exploration_check.py`, `scripts/e2e/surface_layout_check.py`: the card replaces the banner.

## 5. Limitations

* NEIL is still a procedural, primitive-based model with a walk cycle. He is not a sculpted or skinned character.
* The torch is a single spotlight. There is no bounce light from the lit regolith (real regolith would fill shadows slightly when lit by the torch at close range).
* Tranquility Base has no measured DTM package; the Relive frames there remain illustrative.
* The lander is conceptual (not a NASA vehicle), and so are its descent and ascent profiles.
