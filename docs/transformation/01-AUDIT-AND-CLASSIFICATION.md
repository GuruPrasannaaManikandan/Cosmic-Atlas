# Milestone 1: Project protection and audit

Written before any deletion. Shows the codebase as copied from the original Cosmic Atlas project.

## 1. Project protection

| Item | Value |
|---|---|
| **Original (do not touch)** | `A:\NASA\PS-1 Abandoned but not Forgotten Storytelling about NASA's Discarded Equipment on the Moon and Mars` (created 17 Oct 2026) |
| **Working copy** | `A:\NASA\Abandoned but not forgotten` (created 11 Nov 2026, 22:37) |
| Git HEAD (both) | `9f7a0c254304b6153a7592b81588018ea12af06a` on `main`, with the same 49 uncommitted entries |
| Completeness check | `robocopy /L` dry-run compare: 3,558 dirs and 40,438 files in the original. 40,437 matched by size and time. The one missing file (`docs/qa/local-verify/relive-m5/perf_final-auto-dpr1.5.json`, a QA output) was copied in. Nothing extra in the copy. |
| Unity | `unity/CosmicAtlas` (Assets, Packages, ProjectSettings, Library) is present. The local WebGL player at `unity/CosmicAtlas/Builds/MarsExplorer/Build` (4 files) is present. |
| Baseline snapshot | `docs/transformation/baseline/` holds `HEAD.txt`, `status.txt` (54 entries with untracked files expanded), `working-tree.patch` and `bundle-sizes.txt`. The original folder remains the real fallback. |
| Git policy | No commit, push, merge, reset, stash or branch change. |

## 2. Baseline build status (before any change)

| Check | Result |
|---|---|
| `tsc --noEmit` | Clean (0 errors) |
| `vitest run` | 31 files, 309 tests, all passed |
| `vite build` | Built in 11.2 s. `index.js` 569.95 kB (176.70 kB gzip), `index.css` 101.47 kB (19.58 kB gzip), `vendor-three` 1,052 kB (292 kB gzip) |

## 3. Architecture

* **Frontend**: React 18, Vite 5, three.js through @react-three/fiber and drei, zustand. One `App.tsx` shell. No router: everything is phase and state driven (`store/store.ts` `phase: intro | explore | tour | travel`, `surfaceSiteId`, `relive.id`, `expedition.stage`).
* **3-D renderer**: `scene/Scene.tsx` `CosmicCanvas`. Camera-relative, double-precision light-year frame centred on the Galactic Centre. It draws the procedural Milky Way particle model, the cosmic web, planets, moons, orbits, the asteroid belt, the Travel Mode spacecraft and the Cosmic Event layer.
* **Navigation**: `store/nav.ts` (free flight and follow), `travel/travelEngine.ts` (flights between any two catalogue objects, log-distance easing), `travel/shipState.ts` (Travel Mode spacecraft physics).
* **Planetary surfaces**: `surface/*` (Moon: six Apollo sites, LROC DTM terrain, astronaut, lunar gravity, hardware, discovery). `mars/*` (Unity WebGL bridge, the M4 seven-site mode, THEIA, the carrier).
* **Missions**: `missions/*` (catalogue, sources, stories), `missionControl/*` (Relive, Explore, Catalogue and Discovered panel), `relive/*` (Apollo 11 and Opportunity historical replays), `replay/*`, `discovery/*`, `expedition/*`.
* **Backend** (FastAPI, `backend/app`): `/api/health`, `/api/ready`, dataset ingestion (`/api/ingest`, `/api/datasets/*`), `/api/catalogue/simbad`, `/api/catalogue/horizons`. **No mission, planet or Unity data is served by the backend.**
* **Unity**: `unity/CosmicAtlas`. `MarsPrototype.unity` is the Mars Explorer player (all Mars sites, THEIA and the carrier). `Showcase.unity` is a rendering showcase that shares `AtlasSunSource`, shaders and the `CosmicAtlas.Astro` namespace with Mars.

## 4. Dependency map of features slated for removal

| Feature | UI and modules | Entry points | Shared hooks into retained code |
|---|---|---|---|
| **Cosmic Events** | `src/events/*` (modal, HUD, controls, supernova, pulsar, black-hole and nebula renderers, state, catalogue, test) | TopNav "Cosmic Events", homepage chips (Supernova, M87*), Inspector buttons (Betelgeuse, Carina), Academy completion modal | `Scene.tsx` (camera override, `CosmicEventLayer`, `EventControls`), `AsteroidBeltLayer.tsx`, `Labels.tsx`, `App.tsx` (hides UI while an event runs) |
| **Cosmic Academy** | `src/tutorial/*` (overlay, welcome, completion, missions, state, test) | TopNav "Academy", homepage button, automatic first-visit welcome modal, `HelpModal` button | `App.tsx` only |
| **Deep-sky catalogue** | 14 catalogue objects in `data/catalog.ts` (Laniakea, Coma, Virgo, Local Sheet, Local Group, Andromeda, M33, Carina, Orion's Belt ×3, Betelgeuse, Pleiades, Aldebaran), plus Andromeda, Carina and Betelgeuse textures | Object browser groups, search, homepage direct jumps, breadcrumbs | `nav.ts` (`referenceFrameLabel` reads `local-group`), `catalog.ts` `positionOf` (`local-group` special case), `Scene.tsx` `ObjectVisual` (texture special cases) |
| **Universe-scale navigation** | Cosmic web particles, Galactic distance grid, Laniakea, Local Group and Milky Way breadcrumbs, start camera at 10⁹ ly | `ScaleBreadcrumbs.tsx`, the "Milky Way" jump in TopNav, the dock "# Grid" toggle | The Milky Way particle model is **kept** (the intro reuses it) |
| **Find Home tour** | `data/tour.ts` (23 stops from Laniakea to Earth), `TourCard` | TopNav, homepage | The tour engine in `store.ts` is generic: **refactor** the stops to a Solar System tour |
| **SIMBAD live search** | `App.tsx` `liveSearch`, `api.simbad`, backend `/api/catalogue/simbad` and `connectors/live.py` `simbad_lookup` and `parse_simbad_tap` | Search dropdown | None. Horizons in the same module is **kept** (the planet Inspector uses it). |
| **Data Intelligence** | `ui/DataPanel.tsx`, `Scene.tsx` `DatasetLayer`, `store.datasetPoints`. Backend `ingest/*`, `repo.py`, ingest routes and tests. | TopNav "Data Intelligence" | Plots RA, Dec and distance star catalogues in galactic space, so it is not planetary. |

## 5. Classification

### A: Essential, preserved untouched
Solar System renderer (`Scene.tsx` planets, moons, orbits, asteroid belt, IAU frames, atmospheres, rings), `astro/*`, `data/solarSystem.ts`, `data/satellitePhaseFit.ts`, planet and moon textures, Travel Mode (spacecraft, cockpit, NavMap: already Solar-System-only), `expedition/*`, `surface/*` (all six Apollo sites, terrain, astronaut, controls, gravity, hardware, DiscoveryPanel, SurfaceMap, SpacecraftArchive, MoonReplay), `mars/*` (MarsExperience, MarsSiteExperience, TheiaArrival, MiniMap, marsBridge, MarsReplay), `relive/*`, `replay/*`, `missions/*`, `discovery/*`, `realism/*`, `input/*`, `audio/*`, `public/assets/terrain`, `public/assets/models`, `public/mars-sites`, `public/draco`, **all of `unity/`**, the Horizons connector, `/api/health` and `/api/ready`.

### B: Remove
Cosmic Events, Cosmic Academy, the deep-sky catalogue objects and their three textures, the cosmic web, the Galactic grid, the Laniakea and Local Group breadcrumbs, the SIMBAD live search (frontend and backend), the Data Intelligence frontend, the homepage deep-space shortcuts, and the TopNav items for these.

### C: Refactor
* **Mission Control**: keep the panel and all its functions (Relive, Explore, Catalogue, Discovered, context awareness, the G shortcut, HUD buttons on Moon and Mars). Rename it to **Missions** and open it straight to the right section from the new navigation (Explore, Missions, Discoveries).
* **Search**: change it to "Search missions, planets and discoveries". Results come from planets and moons, mission sites, missions with replays, and historical hardware and instruments.
* **Find Home**: change it to a Solar System tour (Sun to the planets to Earth and the Moon).
* **Travel Mode**: keep (Solar System only). Remove only the galaxy framing branches that no remaining object uses.
* **Opening**: replace the cosmic-web orbit intro with a Milky Way to Solar System cinematic that reuses `initiateTravel` and the existing renderer.
* **Navigation boundary**: confine free flight in explore mode to the Solar System.

### Preserved on purpose (uncertain or shared: not deleted)
* `unity/CosmicAtlas/Assets/CosmicAtlas/Scenes/Showcase.unity`, `Runtime/Showcase.cs` and `Editor/ShowcaseCapture.cs`. The scene is in the Build Settings and shares shaders, `AtlasSunSource` and the astro namespace with Mars. **Unity rule: preserve.**
* Backend dataset ingestion (`app/ingest/*`, `repo.py`, ingest routes, `tests/test_ingest.py`). It is self-contained and tested. Only its frontend is removed. See the final report for the recommendation.
* `scripts/e2e/*` historical QA scripts that mention removed features. They are documentation of past verification, not part of the build.
