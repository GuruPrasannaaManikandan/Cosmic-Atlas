# Mars exploration: technical audit

Scope: the Mars surface (Unity WebGL player plus the React HUD), the expedition flights (Relive engine), the Mars
mission catalogue, and how they connect. Evidence: the 4 min 16 s screen recording of 12 Nov 2026 (frames reviewed
at 1 s), the site screenshots, and the code listed below.

## Components involved

| Layer | Files | Role |
|---|---|---|
| Unity player | `unity/CosmicAtlas/Assets/CosmicAtlas/Runtime/Mars/MarsPrototype*.cs`, `MarsTerrain.cs`, `MarsRocks.cs`, `MarsRover.cs` | One player, two modes. **Built-in mode** = Victoria crater (data compiled in as TextAssets). **Site mode** = the seven M4 landing sites (packages fetched from `/mars-sites/<id>/`). |
| Terrain data | `scripts/mars/build_site.py`, `build_far.py`, `mars_sites.py`; `Assets/CosmicAtlas/Mars/Data/victoria_*` | USGS controlled HiRISE DTMs (1 m) and orthoimages; site mode also has a 24 m horizon ring and, at Curiosity, a CTX far ring. |
| Bridge | `frontend/src/mars/marsBridge.ts` | One player at a time: created when a Mars site opens, quit when it closes. |
| HUD | `mars/MarsExperience.tsx` (Victoria), `mars/MarsSiteExperience.tsx` (M4 sites), `MarsMiniMap.tsx`, `MarsReplay.tsx`, `TheiaArrival.tsx`, `surface/DiscoveryPanel.tsx` (shared with the Moon) | Header, compass, minimap, inspector, discoveries, replay. |
| Flights | `relive/expeditionFlight.ts`, `expedition/expedition.ts` | Earth → Mars (EDL hands over ~300 m above the site), Mars → orbit. |
| Records | `missions/catalog/mars.ts`, `marsHardware.ts`, `discovery/siteDiscoveries.ts`, `discovery/progress.ts` | Sourced missions, milestones, hardware, components, findings, landmarks; discovery progress (per session). |
| Moon (reference) | `surface/SurfaceExperience.tsx`, `SurfaceMap.tsx`, `surfaceState.ts` | Same surface state store and expedition flow. |

## Findings and root causes

### T1. Victoria: black void and a "floating tile" (recording 0:12–0:28)
* **Cause:** the built-in Victoria mode builds only its 1 m HiRISE tile (`MarsPrototype.Start` → `_terrain.Build`).
  The horizon and far rings exist only in site mode (`_horizon` and `_far` are loaded only by `SiteBoot`). Outside the
  tile and in its no-data notches (19 % of the grid, `validCells` 1,749,782 of 2,166,626) nothing is drawn, so the camera
  sees the empty background, and the tile's edge reads as a raised slab.
* The Victoria HiRISE DTM covers only about 1.3 × 1.7 km, so a horizon from the same DTM (as the M4 sites use) cannot
  help. **Twelve USGS controlled CTX DTMs** cover Meridiani around the crater (STAC `mro_ctx_controlled_usgs_dtms`).
* **Correction (at the data source, not a colour overlay):** build a 24 m mid ring (±9 km) and a 200 m far ring
  (±30 km) for Victoria from those CTX DTMs, in the scene's exact ENU frame. Tie the datum to the HiRISE tile, then
  remove the local residual and feather it outward, so the ring meets the tile edge continuously. The ring overlaps the
  tile edge by two cells, 0.5 m below it, and fills the tile's no-data notches. Built-in mode then loads the rings the
  way site mode does.

### T2. M4 sites
Continuous to the horizon in the recording and screenshots (24 m ring from the same DTM). Curiosity also has a CTX
far ring. Ground hue beyond the HiRISE orthoimage is one ILLUSTRATIVE tone (HiRISE RED is a single band): a labelled
limitation, not invented geology.

### N1. Sites are isolated
* The minimap and map show only the current site. Going to another site means "Return to orbit", the orbital view, the
  site picker and a new flight from Earth.
* No list of the other Mars destinations exists in the surface view.
* Nearby targets (hardware, landmarks, the carrier) have no "go to" guidance beyond the nearest-object chip.

### N2. Session state
* Discovery progress already persists per site for the session (`progress.ts`, sessionStorage).
* Visited sites and the current Mars journey are not recorded.
* `useSurface.discovered` resets on every site, so "DISCOVERED" banners repeat on a return visit.

### U1. Persistent side windows
* Victoria: the `DiscoveryPanel` docks on the right whenever a record is open.
* M4 sites: the `Inspector` aside does the same.
* The replay: a fixed "MISSION TIMELINE" column on the left, plus a dense footer.

Together they cover a large part of the 3-D view during inspection, which is exactly when the camera frames the
vehicle.

### S1. Replay mismatch and storytelling
* The Victoria replay lists all nine Opportunity milestones next to a 3-D scene that only covers the Victoria
  campaign, marked "SHOWN" or "TOLD".
* It plays at 15 sol/s with no narrative: the user sees a rover sliding along a line.
* The M4 sites have only a flat "Timeline" tab.
* No mission has a chaptered story (introduction → legacy) in the Mars view.

### S2. Mission coverage

| Mission | Explorable site | Nature |
|---|---|---|
| Viking 1 | yes | stationary lander |
| Viking 2 | yes | stationary lander |
| Pathfinder + Sojourner | yes | lander + rover |
| Spirit | yes | rover (+ lander platform) |
| Opportunity | yes (Victoria) | rover |
| Phoenix | yes | stationary lander |
| Curiosity | yes | rover |
| InSight | yes | stationary lander |
| Perseverance + Ingenuity | **no** | rover + helicopter |

Perseverance has catalogue records but no terrain package and no sourced landing coordinate. It is reported honestly,
not faked.

* Several missions' catalogue timelines have only launch, landing and end. Story chapters may only use sourced records,
  so the catalogue needs sourced additions for the story to be more than three lines.

### I1. Instruments
* Rover and lander instruments come from each object's own catalogue components (`OBJECT_BY_ID[objectId].components`),
  so another mission's instruments cannot appear.
* Victoria uses a separate hand-written ANCHOR table; the sites use the parts reported by the Unity model. The behaviour
  is the same, but the code paths and UIs are two.

### Moon vs Mars (reference)

| Concern | Moon (R3F) | Mars (Unity) | Action |
|---|---|---|---|
| Surface state | `useSurface` | same | keep |
| Map | one site, hill-shade | one site, ground image | add the global Mars layer |
| Record | `DiscoveryPanel`, docked | docked panel or aside | Mars: compact card, details on demand (the Moon is not changed) |
| Arrival and leaving | lander descent / ascent | carrier landing / boarding | reuse for site-to-site travel |
| Replay | descent + timeline | traverse + timeline column | chaptered timeline |

## Planned corrections
1. **Terrain (T1):** `scripts/mars/build_victoria_surroundings.py` (new) produces `mars-sites/victoria/horizon.*` and
   `far.*`. `MarsPrototype` built-in mode fetches and builds them with the same LOD, fog and clip settings site mode
   uses. Then a Unity rebuild.
2. **Registry (N1):** `mars/marsDestinations.ts` derives every Mars destination from the existing site, discovery and
   catalogue records, with great-circle distances. No second mission system.
3. **Unified map (N1):** a "This site" layer (hardware, landmarks, carrier, set a destination) and a "Mars" layer (every
   site; distance; visited; travel).
4. **Nearby navigation:** a destination guide (compass marker, distance, bearing, arrival notice) while the user drives.
5. **Distant travel:**
   * THEIA drives back and boards the carrier (the existing Unity departure).
   * A conceptual surface-to-surface hop on the Relive engine: ascent, ballistic arc over the real Mars globe along the
     great circle, descent.
   * The next site's player loads behind the flight.
   * The carrier lands and THEIA drives out (the existing arrival).

   No orbit exit, no cut. A `switchSurface` keeps the original orbital return point.
6. **Session (N2):** visited sites and the journey are kept for the session; banners are not repeated.
7. **UI (U1):** a compact contextual card (name, mission, location, purpose, key discovery, Explore / View details /
   Mission story); the full record is a dismissible sheet; the replay timeline becomes a bottom strip.
8. **Story and timeline (S1):** chapters built only from sourced records for every Mars mission, each line cited and
   marked record / derived / reconstruction. The Victoria replay timeline covers its true sol span, with play, pause,
   previous / next, and narrative cards.
