# Mars landing to rover exploration: root causes and reconstruction

Two experiences share the problem described in the review. The stage list in the brief (mission introduction, Earth
departure, cruise, entry, parachute, touchdown, rover deployment) matches both:

* **The Opportunity replay** (Relive engine, web): introduction → launch → cruise → entry → parachute → airbag landing → egress → fourteen years on Meridiani Planum.
  * Its post-touchdown part is the one in the review: "the rover becomes extremely difficult to see", "terrain dominates the camera", "the exploration appears to happen underneath the terrain", "the rover floats".
* **The THEIA expedition** (Relive flight, then the Unity Mars player): departure → cruise → entry → parachute and powered descent → the conceptual carrier lands → THEIA drives out → exploration.

Both were reproduced in the running application, measured, and fixed. **The opening stages were not redesigned.**
Regression checks prove they are intact (§7).

Evidence: `docs/transformation/mars-landing/`.
* `before/`: both experiences as they were. The Opportunity frames are in `before/opportunity/`.
* `after/`: the same checkpoints after the changes.
* `grounding_mismatch_before.json`: the measured placement error per site, from the terrain data.

## 1. Root causes: the rover floating

| # | Where | Cause (traced in code, measured) |
|---|---|---|
| F1 | Unity (THEIA, the carrier, hardware, rocks, the Opportunity model) | **The surface drawn and the surface stood on were different.**<br>• The terrain mesh is built at the quality profile's post stride: *Balanced* (the default) draws **2 m** posts, *Performance* 4 m.<br>• `MarsTerrain.Sample()`, used for every wheel, footpad, model and the camera's ground check, interpolated the **1 m** grid bilinearly.<br>• Measured over the central 300 m of Victoria crater, the error is: median 5 cm, 95th percentile 32 cm, max 1.5 m; 26 % of positions floating more than 5 cm, 26 % sunk. *Performance* is twice as bad (95th percentile 60 cm).<br>• The landing sites are smoother: 95th percentile 2–6 cm. See `grounding_mismatch_before.json`. |
| F2 | Unity | **Objects placed before the mesh existed.** The carrier (site mode and Victoria) and the Opportunity model were placed **before** `ApplyProfile` built the mesh, and were never re-grounded after a quality switch. In the Gale "before" frame, one carrier footpad is sunk out of sight. |
| F3 | Unity | **Suspension zeroed during deployment.** `DeployPose` / `CarrierFinal` reset THEIA's six-wheel suspension to zero, so during the drive-out all wheels sat on the mean plane and some floated over rough ground. |
| F4 | Relive (Opportunity) | **The same mismatch on the web side.** `groundUp()` sampled the full-resolution posts bilinearly, while the layers are drawn as triangles every 1st–4th post (stride capped at 1000 posts per side). The rover's shadow fell clearly **away** from its wheels at Endurance and at the Victoria entry. |
| F5 | Relive | **Overlapping layers.** Where layers overlap, the visible ground is the **highest** drawn surface: a coarser product (CTX/MOLA) can stand a metre or more above a finer one near the edge of its coverage. `groundUp()` returned the *first* layer with data, so the rover could be under the visible ground. |
| F6 | Relive | **A fixed `+0.05 m` and a two-point normal.** The rover was placed at `ground + 0.05 m`, tilted by a 2 m two-point normal. The MER model's origin is already the bottom of its wheels (NasaModel puts the bounding-box bottom at the origin), so it hovered 5 cm on flat ground and lifted wheels on slopes. |

## 2. Root causes: the rover obscured / "under the terrain"

| # | Where | Cause |
|---|---|---|
| O1 | Relive | **The illustrative Eagle-crater patch sat at one height.** The 120 m patch was placed at the measured height at the landing point + 0.15 m, while the measured terrain around it rises and falls by metres. Where the measured layer was higher, it covered the patch, and Opportunity, standing on the patch, was **under** the visible ground (the "Mars once had water" frame). |
| O2 | Relive | **The egress camera inside the terrain.** The egress shot (`low`, 7 m, about 2 m up) put the eye **inside** the measured terrain. A raycast from the camera to the lander hit a measured layer 1.3 m in front of the lens. The screen showed the underside of the ground (the "terrain wall"). The director had no ground or line-of-sight awareness. |
| O3 | Relive | **Shots framed the wrong subject.** Surface shots framed the bounding box of **all** objects, including the lander left in Eagle crater, so as the rover drove away the camera centred between them (rover out of frame at the Eagle exit). |
| O4 | Relive | **Dark lighting.** The surface milestones carry date-level UTC times that fell at dusk or night in Meridiani's local solar time, so the scene was dark. |
| O5 | Unity | **No line-of-sight check in the orbit camera.** The camera (every mode: arrival, deployment, exploration, inspection, replay) only kept its *own position* 0.7 m above the ground. It never checked the line of sight, so a ridge or crater wall between it and the subject hid THEIA. |
| O6 | Unity | **No establishing view or close-up.** After touchdown the arrival held only 1.5 s, then the camera swung straight into the chase view behind THEIA. In the touchdown "before" frame, the camera is low over near-field relief, which fills the bottom of the frame. |

## 3. What changed

### Unity (`unity/CosmicAtlas/Assets/CosmicAtlas/Runtime/Mars/`)

**`MarsTerrain.Sample()` now returns the rendered surface.** It interpolates on the LOD0 mesh's own triangles: the same stride grid and the same `(a,b,c)/(b,d,c)` diagonal as `BuildChunk`.
* `SampleGrid()` keeps the bilinear 1 m grid for data use.
* `SetRenderStride()` declares the stride at load, so the first placement is already on the final surface.
* This is not an offset. Every consumer (wheels, footpads, ramp, hardware, rocks, the camera) now agrees with what is drawn.

**`KeepDetailNear()`.** The chunks within 40 m of THEIA (and so the carrier) always draw LOD0, so the 80 m establishing view never swaps a coarser LOD under the wheels or footpads. Chunk bounds are cached at build time; the per-frame cost is one loop over the chunks.

**`RegroundStatics()`, after every terrain build.** It puts the Opportunity model, the carrier (`GroundCarrier`, `RegroundCarrier`), the site hardware (`RegroundHardware`, keeping each model's documented lift) and THEIA back on the new surface.

**`WheelSuspension()`.** Per-wheel contact on the rendered ground (range ±0.30 m, was ±0.22). It is used in exploration, in `DeployPose` (once off the ramp) and in `CarrierFinal`. THEIA's root is on the wheel-contact plane (wheels at `WheelR` above it), so no height offset is involved.

**`Orbit()`, the terrain-aware camera for every mode.**
* If the rendered terrain stands between the camera and the subject, the camera rises in 0.07 rad pitch steps.
* If that isn't enough, it moves in to 85 % of the distance to the first obstruction.
* The correction eases in and out, with no jumps.

**The arrival sequence (`CarrierArrivalLate`).**
* **descent:** unchanged.
* **touchdown** (1.5 → 4 s): an **establishing view** easing out to 27 m and drifting round the landed carrier.
* **ramp:** unchanged, ending closer at 15 m.
* **deploy:** the camera comes round to a **front three-quarter** view of THEIA rolling down the ramp.
* **ready** (new, 4.5 s): THEIA parked on the ground; a **close-up arc** at 5.5 m (wheels, mast, deck), then an eased hand-over to the 7.5 m exploration camera.
* The web side shows "THEIA on Mars" for the new phase (`frontend/src/mars/TheiaArrival.tsx`).

**Ground-truth report in the pose message** (both scene modes).
* each wheel's gap to the rendered surface;
* the camera's clearance;
* line of sight to THEIA;
* THEIA's height on screen;
* the render stride.

### Relive (`frontend/src/relive/`)

**`marsSurfaceData.groundUp()` is the drawn surface.**
* `sampleDrawn()` uses the mesh's stride (`layerStride`, with `MAX_GRID` shared with the mesh builder) and its b–d triangle diagonal.
* Where layers overlap, it takes the **highest** drawn layer.

**The Eagle-crater patch.**
* It is now a disc in the package frame whose heights **are** `oppGround()`: the measured drawn surface plus the illustrative Eagle relief, faded out between 42 and 56 m.
* The measured layers are **opened** under it (`surfaceHole`, a shader `discard` in the layer material), so the two never cover each other.
* Fixed while verifying: the planet-mode instance in the hidden `mars` environment reset the hole every frame, because `useFrame` runs for hidden environments too.

**Rover contact (`oppSurface.roverContact`).** A plane fitted to the drawn ground under the six MER wheels gives the tilt; the rover is raised just enough that no wheel is below the ground. The `+0.05 m` is gone. The egress roll-off ends on the same contact.

**Terrain-aware director (`ReliveScene.terrainSafeEye`), in `mars-local` with a package.** The eye stays at least 1.2 m above the drawn ground and rises until the subject is in view; the free camera can't go under the ground either.

**The surface shots frame the rover.** The lander is marked `scenery`: drawn, but not the subject. The final orbit shot is 16 m (was 22).

**Lighting.** From egress on, each dated sol is lit at an **illustrative 14:00 local true solar time**: hour angle +30°, with the date's own declination, as in the Unity scenes. Entry, descent and landing keep the real Sun for their published times.

**Ground grain.** An **illustrative** fine grain on the measured layers near the camera (procedural, a few per cent of brightness at 1–2 m scale, gone by 400 m), so the 24 m and 200 m posts give the wheels a ground reference. The colour stays the measured or globe map.

### What was preserved
* The Opportunity introduction, launch, cruise, entry, parachute, airbag and bounce sequence and its camera shots are unchanged. Only the post-egress shots were touched: the subject, the camera clearance and the final orbit distance.
* The THEIA expedition's Relive flight is unchanged; in Unity, the descent is unchanged.
* The landing architectures are unchanged: MER airbags for Opportunity, the conceptual carrier with a ramp for THEIA. No sky crane anywhere.

## 4. Results

All numbers below were measured in the running application (headless Chrome with GPU) from the player's own reports or
the page's drawn-ground functions. They are not inferred from the build.

### THEIA expedition: `scripts/e2e/mars_landing_check.py`

| Site / viewport | Result | Wheel gap off the ramp, incl. ~47 m of driving | Camera clearance (min) | Line of sight blocked | THEIA on screen (close-up / exploring min) |
|---|---|---|---|---|---|
| Victoria crater, 1600×900 | **10/10** | −3 … +3 mm (131 samples, pitch ≤ 3.9°, roll ≤ 4.4°) | 2.8 m | 0 of 192 | 63 % / 40 % |
| Gale crater (Curiosity), 1600×900 | **10/10** | −1 … +7 mm (pitch ≤ 8.1°, roll ≤ 7.5°) | 2.65 m | 0 | ≥ 25 % / 39 % |
| Gusev (Spirit), 1600×900 | **10/10** | −1 … +3 mm | 2.9 m | 0 | ≥ 25 % / 35 % |
| Victoria crater, 1024×768 | **10/10** | −2 … +3 mm | 2.8 m | 0 | ≥ 25 % / 40 % |

* Every run plays the full sequence: departure, cruise, approach, entry, parachute and powered descent (Relive), then descent → touchdown → ramp → deployment → **ready (close-up)** → exploration (Unity). Zero console errors.
* **Before**, on the old build at Victoria and Gale: no close-up phase; the ground-truth numbers did not exist. The data-level mismatch the old code placed objects with is in `grounding_mismatch_before.json` (Victoria: 95th percentile 32 cm, max 1.5 m).
* **Unity build:** Succeeded (100,770,924 bytes). The 6 "errors" are the same URP host-type notices as every previous build; there are no compiler errors.

### Opportunity replay: `scripts/e2e/opportunity_ground_check.py`, 7/7

Covered: egress and every surface milestone, each with its establishing and close shot (36 shots).

| Check | Measured |
|---|---|
| R1 the carrying wheel touches, none below the ground | min gap 0.0 cm (the egress shot was −3.2 cm before the side-vector fix) |
| R2 no wheel high above the ground | max 9.8 cm (rigid MER model, Victoria rim) |
| R3 camera never in or under the terrain | min clearance 1.2 m |
| R4 rover never hidden behind terrain | 0 shots |
| R5 rover in frame | all 36 (the Eagle exit was out of frame before the `scenery` fix) |
| R6 close shots show the rover clearly | all ≥ 8 % of the screen height (11–33 %) |
| R7 lit | Sun above about 12° in every shot |

Before and after frames: `before/opportunity/` (egress showed the underside of the terrain; "water" showed the rover under the ground) and `after/opportunity/`.

### Opening sequence preserved
* `opportunity_storyboard_check.py`: **39/39**, run after every change to the replay.
* The expedition flight phases and handover: O1, T0 and T1 pass at all sites.

### Unit tests and types
* `vitest`: **311/311**.
* `tsc --noEmit`: clean.

### Regression
Final batch, after the Unity rebuild and the Relive changes:

| Check | Result |
|---|---|
| `opportunity_storyboard_check` | **39/39** |
| `relive_check` (Apollo 11, Opportunity) | **PASS**, 60.3 fps both |
| `expedition_check` | **25/25** |
| `abandoned_journey_check` | **44/44** |
| `planetary_audio_check` (incl. THEIA in Unity, storm) | **22/22** |
| `moon_reconstruction_check` | **24/24** |
| `m4_sites_check` (7 landing sites in Unity) | **119/119** |
| `mars_exploration_check` | **48/48** |
| `vitest` / `tsc` / `npm run build` | 311/311 / clean / succeeded |

The journey check first failed 3 checks in this batch (M06/M07). It waited 30 s for exploration, and the arrival is now about 32 s by design: the touchdown hold and the close-up were added. Its timeout was raised to 60 s, and on rerun it passed 44/44.


## 5. Limitations
* **The MER model is rigid.** Its six wheels rest on a fitted plane, so on rough ground the non-carrying wheels can be up to about 10 cm above the surface (measured maximum 9.8 cm at the Victoria rim). THEIA has a per-wheel suspension and touches with every wheel.
* **Low-resolution terrain in some places.** Where the 2 m HiRISE tile has no data (parts of the route between Eagle, Endurance and Victoria), the visible ground is the 24 m horizon layer or the 200 m far ring. Its image resolution is what it is; the grain only adds an illustrative surface scale.
* **Illustrative choices, labelled as such:** the 14:00 lighting of date-level milestones, the Eagle-crater relief, and the grain.
* **Terrain-only occlusion test in Unity.** The camera's occlusion avoidance tests the line of sight against the rendered terrain heightfield, not against models (the carrier, the historical hardware). The arrival shots are composed so those stay clear.
