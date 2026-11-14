# Asteroid belt: root cause and fix

The belt is part of the three.js orbital renderer (`frontend/src/scene/AsteroidBeltLayer.tsx`), not Unity. It draws
real asteroids from the JPL Small-Body Database (`public/assets/astronomy/data/main_belt_sbdb_h13.5.json`: 10,842
objects with H < 13.5 and their osculating elements). The referenced screenshot was not attached. The defect was
reproduced and measured in the live app in real Chrome on the GPU (Chrome / ANGLE / Direct3D 11).

## Root cause

The **data and the orbital maths were correct.** A CPU replica of the old shader put every asteroid 1.77–5.09 AU from
the Sun, in the planets' ecliptic frame, with the same transform as the planets. The fault was in how it was **drawn**:

1. **Undefined shader behaviour.** The fragment shader cut round dots with `discard` and
   `smoothstep(0.25, 0.10, d²)`. Reversed edges (`edge0 > edge1`) are undefined in GLSL. On this GPU path the belt then
   drew only from some camera angles: viewed from more than about 45° above the ecliptic it drew **nothing**, even when
   forced to opaque red.
2. **Mask on 1-pixel dots.** `gl_PointCoord` is not reliably the pixel centre for 1-px points on ANGLE / Direct3D 11,
   so a round-dot mask on them erases them.
3. **Stale uniforms.** The uniforms were an inline object literal recreated on React re-renders, so per-frame writes
   could land on an object the GPU no longer used (seen: the size uniform stuck at its initial value).
4. **Saturated disc from the default view.** From the homepage overview (50 AU), every asteroid was at least 1 px at
   fixed opacity. 10,842 such pixels in a ring about 60 px wide merged into a solid, sand-coloured disc around the Sun
   that also covered Mars's orbit.
5. **Objects that aren't the main belt** were included: 521 Hilda and Cybele asteroids beyond 3.3 AU (aphelia up to
   6.3 AU, past Jupiter's orbit).

Together these made the belt look like a dense cloud hugging the inner planets from the default view, and vanish from
others.

## Changes

| File | Change |
|---|---|
| `frontend/src/scene/asteroidBelt.ts` (new) | Pure selection and propagation. **Main belt = 2.1 ≤ a ≤ 3.3 AU, perihelion beyond Mars's aphelion, aphelion inside Jupiter's perihelion** (JPL's main-belt definition: no Mars-crossers). Both planetary limits are computed from the same JPL Keplerian elements the planets use (`astro/ephemeris.ts`): 1.666 AU and 4.951 AU. Kepler's equation is solved on the CPU in float64; positions are heliocentric ecliptic J2000 in AU. |
| `frontend/src/scene/AsteroidBeltLayer.tsx` (rewritten) | Uses the **planets' orbit-line placement convention**: a group at the Sun's camera-relative position, scaled by the adaptive scene scale, rotated ecliptic → galactic → scene, holding true-scale positions. No hand-made world coordinates and no custom matrix uniform. Positions are re-propagated when the simulation clock moves by more than 0.5 day. The shader uses no `discard` and only well-defined `smoothstep`; the round mask applies only to dots of 2 px or more. Dot size and opacity follow the **true camera distance in AU**, with sub-pixel coverage as opacity and a floor that falls with distance. **Variation:** size by absolute magnitude, an S-type → C-type colour trend across the belt, and a per-asteroid ±18% tone and slight hue jitter. The uniforms object is stable for the material's lifetime. |
| `frontend/src/scene/asteroidBelt.test.ts` (new) | 5 tests: boundaries come from the planets' elements; the selection stays in 2.1–3.3 AU; **at four dates (1969–2050) every asteroid lies between Mars's and Jupiter's orbits, and Mars and Jupiter themselves are inside and outside it**; it is a thin, Sun-centred disk in the ecliptic; inner asteroids move faster (Kepler's third law). |
| `scripts/e2e/asteroid_belt_check.py` (new) | GPU acceptance in real Chrome, described below. |

No other planetary system, orbit line, label or animation was changed.

## Astronomical positioning used

* Main belt: semi-major axis 2.1–3.3 AU; the core 2.2–3.2 AU holds most of the population.
* Inner limit: perihelion > Mars aphelion, 1.666 AU. Outer limit: aphelion < Jupiter perihelion, 4.951 AU.
* 10,321 of the 10,842 sample asteroids qualify. The 521 beyond 3.3 AU are excluded; no Mars-crossers remained in the range.
* Thickness is the asteroids' **real inclinations**, independent of the radial distribution (mean |z| is a few tenths
  of an AU). It is centred on the Sun, in the ecliptic plane.
* The scene uses true distances (no compression at Solar System scale), the same as the planets.

## Validation

| Check | Result |
|---|---|
| `tsc --noEmit` | clean |
| `vitest` | 32 files, **296 tests pass** (5 new belt tests) |
| `npm run build` | passes |
| `asteroid_belt_check.py` (real Chrome, GPU) | **14/14** |
| · drawn from every angle, moved in sequence (10/30/50/70/90° at 13 AU) | 18,459 / 22,604 / 23,113 / 23,392 / 23,560 belt pixels (before: nothing above about 45°) |
| · top-down calibration | Mars measured on screen at 1.60 AU vs 1.61 AU true |
| · **belt between Mars and Jupiter in the rendered image** | p1–p99 of the belt's pixels: 1.88–3.79 AU from 13 AU, 1.85–3.79 AU from 30 AU (Mars 1.61 AU, Jupiter 5.32 AU on this date). The spread is slightly wider than the orbits because of the dots' own pixel radius. |
| · nothing near Mercury, Venus or Earth | 0 belt pixels within 1.15 × Earth's distance |
| · during animation (30 days/s for 3 s) | asteroids move up to 1.13 AU along their orbits; the belt stays at p1 1.89 / p99 3.80 AU (Mars 1.66, Jupiter 5.35) |
| · homepage overview | a light, grainy ring; 5.7% of its pixels fall inside Mars's on-screen distance (projection of the inclined ring), against a solid disc before |
| · console errors | none |

Screenshots: `docs/transformation/asteroid-belt/` (overview, elevation sweep, top-down 13 AU and 30 AU, after animation,
at Mars, `sheet.jpg`).

## Remaining limitations

* The sample is the 10,842 brightest asteroids (H < 13.5). The real belt has over a million objects above 1 km; this
  is a representative, sourced subset, drawn as points rather than shaped rocks.
* Kirkwood gaps appear only as far as this sample shows them; nothing is added artificially.
* Drawn when orbits are on, the same toggle and the same distance range as the planetary orbit lines.
