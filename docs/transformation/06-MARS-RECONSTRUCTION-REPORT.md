# Mars exploration: reconstruction report

Companion to the audit (`05-MARS-AUDIT.md`). Everything below was implemented, run and measured. The evidence (screenshots, JSON results) is in `docs/transformation/mars/`.

## 1. Root causes (summary)

| # | Symptom | Root cause | Correction |
|---|---|---|---|
| T1 | Victoria: a black void around a "floating" terrain tile (recording 0:12–0:28) | Built-in Victoria mode drew only its 1 m HiRISE tile (1.3 × 1.7 km, 19 % no-data). Only site mode had horizon or far rings. | New CTX/MOLA rings built at the data source and loaded by the player (§2) |
| T1b | The first CTX ring disagreed with the tile by ±45 m | The HiRISE and CTX products are controlled separately and are **452 m / 34 m apart** horizontally (measured). | Correlation registration step in the pipeline |
| T2 | Black wedge beyond ~9 km seen from altitude at the M4 sites (carrier descent) | Only Curiosity had a far ring. The others ended at the 24 m HiRISE horizon (the strip of the DTM). | Far rings for the other six sites, CTX + MOLA gap-fill (§2.4) |
| N1 | Each site was isolated: another site meant orbit → picker → a new flight from Earth | No shared registry, no global map, no surface-to-surface travel | Destination registry, unified map, nearby guide, carrier hop (§3) |
| N2 | Nothing remembered between sites; discovery banners repeated | Only discovery levels were kept (sessionStorage) | Session: visited sites, journey, guide target; banners seeded from progress |
| U1 | Docked side windows covered the scene during inspection; the replay had a fixed timeline column | `DiscoveryPanel` / `Inspector` docked as grid columns; `ReplayTimeline` in column 1 | Compact contextual card, full record on demand, bottom-strip timeline (§5) |
| S1 | The replay listed the whole mission next to a scene that shows ~2 years, at 15 sol/s, with no narrative. No mission story in the Mars views. | Replay events = all milestones; no story layer | Chaptered stories from sourced records; replay beats limited to the recorded span (§4) |

## 2. Terrain corrections

### 2.1 Victoria crater: `scripts/mars/build_victoria_surroundings.py` (new)

Two rings around the tile, in the scene's exact ENU frame (origin = the fitted crater centre):

| Layer | Posts | Extent | Data |
|---|---|---|---|
| tile (unchanged) | 1 m | 1.3 × 1.7 km | HiRISE DTM DTEEC_001414_1780_001612_1780_U01 |
| `horizon.*` | 24 m | ±9 km | 10 USGS controlled CTX DTMs |
| `far.*` | 200 m | ±30 km | 12 CTX DTMs; gaps from MGS MOLA 463 m (labelled) |

Continuity is solved in the data, not with colour:

0. **Registration.** The tile's relief is correlated with the CTX DTM that best covers the crater (coarse ±1 km, fine ±30 m). Result: **dE −452 m, dN −34 m**, p90 height difference 44.8 → 19.5 m. CTX is then read in the tile's frame. Curiosity's product needed a similar 571 m shift, already documented in `mars_sites.py`.
1. **Datum.** Median (HiRISE − CTX) on the overlap: −296.4 m. This is a constant reference difference, not relief.
2. **Local residual.** The residual is measured on the overlap, carried outward and faded to zero over 600 m.
3. **Edge blend.** The last 4 ring cells blend into the tile's edge height.
4. **Overlap.** The ring runs two cells under the tile edge, 0.5 m lower (no crack, no z-fighting), and fills the tile's no-data notches (3,124 nodes inside the tile's bounding box).
5. **Robust mosaic.** Each product's 60 m stereo edge is trimmed. Values more than 8 m from the per-node median are rejected. The rest are averaged with weights feathered over each product's last 5 posts, which removed the terraces seen in the first build. Single-post speckle (more than 4 m off the 3 × 3 median) is replaced. Only holes ≤ 0.1 km² are inpainted.
6. **Ground shade.** CTX orthoimages are mapped per channel onto the tile's own (ILLUSTRATIVE-tinted) ground image by least squares on the overlap, so the tone carries across the seam.

Measured: **seam step p90 1.67 m** (24 m posts) between the ring and the adjacent tile posts. The 60 km composite has 0.0008 % no-data, against 69 % around the tile before.

Evidence:
* `victoria_seam_2km_before.png` / `victoria_seam_2km.png` (hill-shade of the composite);
* `victoria_rings_19km.png`, `victoria_far_60km.png` (Endeavour crater appears ~20 km south-east);
* `a_victoria_horizon_*.png` (in the player, four directions).

Two faults were found and fixed during this work:
* **Box-filter round-off.** A ~1e-17 weight from the box filter produced ±165 km spikes, which stretched the uint16 quantisation step to 3.9 m (terraces). The step is now 5 mm.
* **Despiking tolerance.** The first despike tolerance (15 m) flattened the real crater walls. It is now 60 m.

`write_grid` now refuses implausible relief (> 3 km range).

### 2.2 Unity: `Runtime/Mars/MarsPrototype.Surroundings.cs` (new) + `MarsPrototype.cs` (one line)
* Built-in mode fetches `/mars-sites/victoria/{horizon,far}.*` after `ready`.
* It builds them with the same LOD mesher, no shadows, and the same haze and clip distances as site mode.
* It reports `surroundings` (horizon 1,083,858 triangles / 36 chunks; far 181,094 / 9).
* The ring material copies the terrain material with the tile-specific maps neutralised. The detail map is a linear 0.5 grey, which is neutral for URP's scaled and ×2 detail variants, so no shader variant changes.
* If the files are missing, the scene stays as before.
* Unity 6000.3.28f1 WebGL build: **Succeeded** in 12 min. The 6 "errors" are URP package host-type notices, not compile errors.

### 2.3 Performance
Victoria with the rings, Balanced profile, Chrome GPU: **p50 17 ms / p95 17 ms**, 1.52 M triangles, 394 draw calls. The Balanced gate is 33 ms.

### 2.4 M4 sites: far rings (`scripts/mars/build_far.py`)
* Added a MOLA gap-fill, tied by the median offset plus the carried-out residual, and counted in `far.json` as `gapFill`.
* The DTM asset name `dtm` is now accepted (the Viking 1 and Pathfinder products name it that).
* Built for Spirit, Viking 1, Viking 2, Pathfinder, Phoenix and InSight. Curiosity's was rebuilt so the MOLA fill closes the empty strips east and west of Gale (CTX coverage 62 % → 99.4 %).
* `site_defs.py` writes each ring into its site's `site.json` (verified: no other field changed), and the player loads them.

Each ring is 250 m posts over 100 km:

| Site | CTX DTMs | MOLA-filled nodes | Valid | HiRISE − CTX datum | Albedo from CTX |
|---|---|---|---|---|---|
| Spirit | many (500 intersect) | 70,589 | 99.5 % | −6.9 m | 56 % |
| Viking 1 | 1 | 142,051 | 98.9 % | +82.7 m | 12 % |
| Viking 2 | 3 | 96,399 | 99.3 % | +102.6 m | 40 % |
| Pathfinder | 2 | 142,727 | 99.3 % | +9.7 m | 11 % |
| Phoenix | 0 (MOLA only) | 160,801 | 99.4 % | −1.0 m | 0 % (median tone) |
| InSight | many (500 intersect) | 90,867 | 99.2 % | +53.0 m | 44 % |
| Curiosity | many (500 intersect) | 59,718 | 99.4 % | −8.7 m | 63 % |

Recognisable real landforms check the registration:
* Heimdal crater east of Phoenix;
* Mount Sharp and the Gale rim at Curiosity;
* Endeavour crater south-east of Victoria.

Arrival at Spirit from the carrier now shows continuous terrain to the horizon (`c_arrival_spirit.png`); before, it showed a black wedge.

### 2.5 Per-site geology
Relief is measured everywhere (HiRISE, CTX, MOLA). Ground shade is the HiRISE or CTX orthoimage brightness with an ILLUSTRATIVE colour ramp, because HiRISE RED and CTX are single-band. No per-site hue is invented; this is stated in each site's provenance line.

## 3. Navigation architecture

```
UNITY_SITES ─┐
SITE_DISCOVERIES ─┼─▶ mars/marsDestinations.ts  (registry, derived; great-circle maths; session store)
MISSION catalogue ─┘          │
                              ├─▶ MarsWorldMap  ── "This site": hardware · landmarks · carrier → Guide me
                              │                 └─ "Mars": every site, distance, hop time, visited; Not explorable yet
                              ├─▶ MarsGuideChip + minimap marker  (nearby: you drive; arrival notice)
                              └─▶ expedition.hop(to)
                                     1 THEIA drives back, boards, carrier lifts off   (Unity, existing Depart)
                                     2 relive/expeditionFlight.marsHop               (Relive engine; never orbit)
                                     3 store.switchSurface(to): next player loads under the flight
                                     4 Unity carrier landing + THEIA drive-out        (existing arrival)
```

* **Nearby.** Hardware, measured landmarks and the carrier. The guide shows target, distance and turn direction in a chip, on the minimap and on the map. You drive there; nothing is teleported. The target is kept in the session per site. Arrival clears it with a notice.
* **Distant.** Another landing site only via the carrier hop. A transport screen explains the steps first.
* **The hop.** Climb to 9 km over the first site, then a great-circle arc over the real Mars albedo globe (apex 8 % of the distance, 60–450 km), then powered descent to ~300 m over the destination.
* **Timing.** The hop arrives at the destination's own scene moment. Each site keeps its historical date; this is said in the flight's "How this is built" list.
* **No orbit.** `relive.openScript` no longer exits the surface for a hop (`player.ts`), and `store.switchSurface` keeps the orbital return point.
* **Players.** One Unity player at a time is preserved. The destination's player boots while the flight plays and is paused (`setMarsSuspended(reliving && ready)`) once it is ready.
* **Session.** Visited sites, the journey (hops with distance) and guide targets are kept for the session. Revisits keep their discoveries without repeated banners.

## 4. Storytelling and timeline

`mars/missionChapters.ts` (new) builds the chapters:

| # | Chapter |
|---|---|
| 1 | Introduction |
| 2 | Launch and journey to Mars |
| 3 | Entry, descent and landing |
| 4 | Deployment |
| 5 | Science operations |
| 6 | Discoveries |
| 7 | Milestones |
| 8 | Challenges |
| 9 | Conclusion |
| 10 | Legacy |

It uses only two kinds of input:
* **Catalogue records.** Milestones, landing, end and status facts, and hardware instruments and findings, placed automatically.
* **Curated lines.** Each one restates a statement read on 12 Nov 2026 on the NASA Science mission page or NSSDCA record already cited in `missions/sources.ts`. Numbers and dates are copied, not rounded.

Every line carries its source ids and is tagged **Mission record**, **Worked out** (e.g. launch → landing days) or **Reconstruction** (what the 3-D scene is). Chapters with nothing sourced are left out and listed as "not yet in the sourced records". For example, Curiosity has no sourced challenges and InSight has no sourced deployment dates.

`mars/MissionStory.tsx` (new) is a bottom sheet (≤ 52 vh, measured 220 px of 900):
* a **Timeline** view: narrative card, play / pause, previous / next, a dated mark per event, and "Show it here" for events at this site;
* a **Chapters** view.

`mars/MarsReplay.tsx` (rewritten) is the Opportunity Victoria replay.
* **Beats.** The story's dated items that fall inside the recorded drives (sol 951–1686), plus the start and end of the recorded data:
  * arrival (Sep 2006, month-only → approximate sol);
  * the July 2007 dust-storm power figure;
  * entry on 11 Sep 2007 (sol 1291).
* **Controls.** Play, pause and resume. Previous / next and the marks move Opportunity to the beat's sol. The narrative card follows the scene as each beat is passed.
* **Whole mission.** Opens the whole mission story on demand.
* **Removed.** The left timeline column. No event outside the span is drawn on the 3-D timeline.

## 5. UI changes
* **Compact contextual card** (`mars/MarsContextCard.tsx`): name · mission · location · plain purpose · key discovery · Explore / View details / Mission story / Relive.
  * Nearby mode replaces the "E Inspect" prompt.
  * Inspect mode adds a single scrollable row of the object's own instrument chips and the selected part's line.
* **Full record on demand.** The full record (`Inspector` on sites, the shared `DiscoveryPanel` at Victoria) opens only from **View details** and closes back to the card.
* **Moon unchanged.** `DiscoveryPanel` got an optional `onClose`; the Moon still ends inspection as before.
* **No empty column.** The layout reserves the record column only while the record is open (`data-panel`).
* **Unified map** replaces both single-site maps. The HUD adds **🧭 Travel** and **📖 Story**.

## 6. Mission and instrument coverage

| Mission | Scene | Nature | Story chapters | Timeline events |
|---|---|---|---|---|
| Viking 1 | Chryse Planitia | stationary lander | 8 | 5 |
| Viking 2 | Utopia Planitia | stationary lander | 8 | 9 |
| Pathfinder + Sojourner | Ares Vallis | lander + rover | 9 | 6 |
| Spirit | Gusev crater | rover | 10 | 15 |
| Opportunity | Victoria crater | rover | 9 | 14 |
| Phoenix | Vastitas Borealis | stationary lander | 7 | 6 |
| Curiosity | Gale crater | rover | 8 | 3 |
| InSight | Elysium Planitia | stationary lander | 8 | 4 |
| Perseverance + Ingenuity | — | — | — | — |

Perseverance is listed under "Not explorable yet" because the catalogue has no sourced landing coordinate and no terrain package exists. It is not placed or faked.

Instruments come from each object's own catalogue components (`OBJECT_BY_ID[id].components`), so another mission's instruments cannot appear. This was verified for Spirit (E4).

## 7. Build and test results

All runs are against the live dev server (Vite, port 5174) in real Chrome on the GPU (ANGLE / Direct3D 11), using the new Unity player.

| Check | Result |
|---|---|
| `tsc --noEmit` | clean |
| `vitest` | **33 files, 306 tests pass**, including the new `mars/marsNav.test.ts` (10). It covers: the registry derives one destination per scene; landers stay landers; Perseverance is reported, not placed; great-circle distance and bearing; the hop starts and ends ~300 m above the sites, stays ≤ 450 km and never enters orbit, and is timed to the destination's scene moment; chapters in brief order, timelines chronological; every story line cites an existing source; unsourced chapters are omitted; Opportunity's 11 Sep 2007 = sol 1290–1292. |
| `npm run build` | passes (the existing >900 kB vendor-chunk warning only) |
| Unity WebGL build (6000.3.28f1) | Succeeded, 12 min |
| **`scripts/e2e/mars_exploration_check.py` (new)** | **48 / 48** |
| `m4_sites_check.py` (selectors updated to the card) | **119 / 119**, 0 skipped |
| `abandoned_journey_check.py` (Mars + Moon, updated for details-on-demand and layered Esc) | **44 / 44**, 0 console errors |
| `moon_sites_check.py` | all PASS, no FAIL (Moon untouched) |
| `relive_check.py` | PASS, 0 console errors |
| `expedition_check.py` | 25 / 25 |

### Tests A–F (`mars_exploration_check.py`, evidence in `docs/transformation/mars/`)

**A — Terrain**
* Rings built: horizon 1.08 M triangles, far 181 k.
* Near-black pixels below the horizon: N 0.44 %, W 0.20 %, S 0.23 %, E 0.33 % (gate < 1 %).
* Frame time p50 / p95 17 / 17 ms; 1.52 M triangles, 394 draw calls.

**B — Nearby**
* The map lists Opportunity and the carrier.
* The guide target persists in the session.
* The chip shows distance and turn direction.
* Driving 92 m → 6 m brings the arrival notice, and the guide clears.
* The contextual card appears near the hardware.

**C — Distant**
* All 8 sites are on the Mars layer; the site card gives the distance (Victoria → Spirit 9,683 km) and the hop time.
* The transport screen appears before the hop starts.
* Unity departure (THEIA boards).
* The hop flight plays.
* The Spirit player loads behind the flight.
* The carrier lands and THEIA drives out.
* **`surfaceSiteId` was never null in 358 samples** (no orbit exit).
* The session records both visits and the hop.

**D — Opportunity replay**
* Compact card, no docked side window.
* No timeline side column.
* 5 beats, all inside sol 951–1686.
* Play / pause / resume work.
* "Into Victoria crater" moves the scene to sol 1291 and shows its narrative.
* Next / previous move the scene.
* The whole mission story (14 dated events) opens on demand.
* Back to present restores the pose exactly.

**E — Missions**
* All 8 have ≥ 7 chapters and a dated timeline, with every line sourced.
* Landers stay landers.
* Perseverance is reported as not explorable.
* Spirit's card lists only Spirit's components.

**F — UI**
* No persistent side window.
* The card's top sits at 73 % of the screen height.
* Details open on demand and Esc returns to the card.
* The story sheet is 220 px of 900.

## 8. Files

**New**
* `scripts/mars/build_victoria_surroundings.py`
* `scripts/e2e/mars_exploration_check.py`
* `unity/.../Runtime/Mars/MarsPrototype.Surroundings.cs`
* `frontend/src/mars/`:
  * `marsDestinations.ts`
  * `MarsWorldMap.tsx`
  * `MarsContextCard.tsx`
  * `missionChapters.ts`
  * `MissionStory.tsx`
  * `marsNav.css`
  * `marsNav.test.ts`
* `frontend/public/mars-sites/victoria/`:
  * `horizon.{bin,json}`, `horizon_albedo.jpg`
  * `far.{bin,json}`, `far_albedo.jpg`
  * `surroundings.json`
  * `albedo.jpg` (the player's own Victoria ground image, for the map)
* `docs/transformation/05-MARS-AUDIT.md`, this report, `docs/transformation/mars/*`

**Modified**

| Area | Files |
|---|---|
| Unity | `MarsPrototype.cs` (one call) |
| Terrain pipeline | `scripts/mars/build_far.py` (MOLA gap fill, `dtm` asset key) |
| Far rings | `frontend/public/mars-sites/{viking-1,viking-2,pathfinder,spirit,phoenix,insight,curiosity}/far.*` + `site.json` (far entry) |
| Mars views | `MarsExperience.tsx`, `MarsSiteExperience.tsx`, `MarsReplay.tsx` (rewritten), `MarsMiniMap.tsx` (guide marker), `marsBridge.ts` |
| Flights and store | `expedition/expedition.ts` (`hop`), `relive/expeditionFlight.ts` (`marsHop`), `relive/player.ts` (a hop stays on the surface), `relive/types.ts`, `relive/story.ts`, `relive/ReliveMission.tsx` (hop title), `store/store.ts` (`switchSurface`), `replay/replay.ts` (`opportunitySolOf`) |
| Shared panel | `surface/DiscoveryPanel.tsx` (optional `onClose`; the Moon's behaviour is unchanged) |
| Existing checks | `scripts/e2e/m4_sites_check.py`, `scripts/e2e/abandoned_journey_check.py` |

Nothing was committed, pushed or merged. The original project directory was not touched. Backups made before overwriting are in the session scratchpad:
* the previous Unity build;
* the site.json files;
* Curiosity's previous far ring.

## 9. Remaining limitations
* **Driving limits.** THEIA can drive only on the 1 m HiRISE tiles. The rings are visual (the vehicle stops at the tile edge), so "nearby" means within one site's measured terrain.
* **Resolution.**
  * CTX posts are ~20 m, so Victoria's steep walls are smoothed in the ring. The tile itself is unchanged, and it covers the crater.
  * MOLA-filled areas are 463 m data and look smooth.
  * Faint product-edge lines remain in some CTX mosaics (InSight).
* **Ground colour** beyond the HiRISE orthoimage is the ILLUSTRATIVE soil ramp, or a fit to the tile's tint at Victoria. Phoenix has no CTX orthoimage, so it uses one median tone.
* **The carrier hop** is conceptual (labelled). Its apex and ground speed are illustrative, and it is shown compressed.
* **Scene dates.** Each site keeps its own historical scene date, so a hop can arrive on an earlier date than it left. The flight notes say so.
* **Stories.**
  * Story depth follows what the sources say: Curiosity's NASA page gives no landing method or challenges, and InSight's gives no deployment dates or marsquake counts. Those chapters are omitted, not filled.
  * Adding sourced records extends them automatically.
* **"Show it here"** frames the site's main hardware at its landing position. The M4 scenes show one moment, so later events elsewhere on Mars are marked "not in this scene".
* **Missing missions.** Perseverance / Ingenuity has no scene: there is no sourced landing coordinate in the catalogue and no terrain package.
* **Instrument framing.** Some catalogue components are not separate parts of the 3-D models, so the camera frames the whole vehicle for them. Each chip says so.
