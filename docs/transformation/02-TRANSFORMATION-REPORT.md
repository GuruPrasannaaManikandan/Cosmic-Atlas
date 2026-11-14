# Cosmic Atlas → Abandoned but Not Forgotten: transformation report

*Every machine has a story. Every mission left a legacy.*

* **Working copy:** `A:\NASA\Abandoned but not forgotten`
* **Original, untouched:** `A:\NASA\PS-1 Abandoned but not Forgotten Storytelling about NASA's Discarded Equipment on the Moon and Mars`
* **Git:** nothing committed, pushed, merged, reset or stashed. All changes are uncommitted in the copy.
* **Audit and classification** (written before any deletion): [01-AUDIT-AND-CLASSIFICATION.md](01-AUDIT-AND-CLASSIFICATION.md)

---

## 1. Removed

| Feature | Frontend removed | Routes / entry points removed | Backend removed | Assets removed | Why |
|---|---|---|---|---|---|
| **Cosmic Events** | `src/events/` (12 files: modal, player HUD, controls, supernova, pulsar, black-hole and nebula renderers, state, catalogue, types, test). Hooks removed from `Scene.tsx` (event camera, `CosmicEventLayer`, `EventControls`), `AsteroidBeltLayer.tsx` and `Labels.tsx`. About 165 CSS rules. | TopNav "Cosmic Events". Homepage "Supernova Sim" and "M87* Black Hole" chips. Inspector "Simulate Supernova" and "Explore Gas Pillars" buttons. | none (frontend-only) | none exclusive | Unrelated astrophysics simulations. Not the Relive timelines, which are a separate system and kept. |
| **Cosmic Academy** | `src/tutorial/` (7 files: overlay, welcome and graduation modals, missions, state, types, 17-test file). The Academy box in `HelpModal`. | TopNav "Academy". Homepage "Cosmic Academy" button. The automatic first-visit welcome modal. | none | none | A tutorial for the removed universe features. The controls reference (`ControlsPanel`, Help) is kept. |
| **Deep-sky catalogue** | 14 objects in `data/catalog.ts`: Laniakea, Coma, Virgo, Local Sheet, Local Group, Andromeda, M33, Carina, Alnitak, Alnilam, Mintaka, Betelgeuse, Pleiades, Aldebaran. Their special visuals in `Scene.tsx`, the `local-group` position special case, and the browser groups (Cosmic, Galaxies, Landmarks). | Homepage Betelgeuse and Laniakea jumps. TopNav "Milky Way" jump. | none | `betelgeuse_surface_2k.jpg`, `andromeda_m31_disk.png`, `carina_emission_nebula.png`, plus their `asset-manifest.json` and `assetRegistry.ts` entries and getters. Each was referenced only by the removed objects and event renderers (grep across `src`, `backend` and Unity Assets). | Galaxy and deep-space destinations. |
| **Universe-scale navigation** | Cosmic-web particle cloud (`buildCosmicWeb`), the Galactic distance grid and its "# Grid" dock toggle, and the "Cosmic Web › Laniakea › Milky Way" breadcrumbs. The camera now stays within `SOLAR_BOUNDARY_LY` (0.03 ly, about 1,900 AU) of the Sun. | Same as above | none | none | The navigable scope is the Solar System. |
| **SIMBAD live search** | `liveSearch` in `App.tsx`, `api.simbad`, `registerObject` | Search "Query CDS SIMBAD live" | `/api/catalogue/simbad`, `simbad_lookup`, `parse_simbad_tap` and the SIMBAD URLs in `connectors/live.py`, plus its offline test | none | Deep-sky name resolver |
| **Data Intelligence (UI)** | `ui/DataPanel.tsx`, `DatasetLayer` in `Scene.tsx`, store `dataOpen` and `datasetPoints`, ingest calls in `api.ts`. About 37 CSS rules. | TopNav "Data Intelligence" | *kept*, see section 4 | none | Plots RA, Dec and distance star catalogues in galactic space |
| **Homepage clutter** | The old intro: "Observatory of scales" badge, universe copy, Academy, Find Home and Travel buttons, direct-jump bar, legend. About 17 CSS rules. | | | | Replaced by the new homepage |

Dependencies: **no npm or pip package removed.** Every package (react, three, @react-three/fiber, drei, zustand, vite,
vitest, fastapi, httpx and so on) is still used by retained code.

## 2. Preserved

**Unity: all 306 files are byte-identical to the pre-transformation snapshot** (SHA-1 compared:
`unity/CosmicAtlas/Assets` 252 files, `ProjectSettings` 25, `Packages` 2, `Builds` 27). That covers the
MarsPrototype scene, the Mars site data, models, materials, textures, shaders, terrain, THEIA, the carrier, landing,
deployment and boarding sequences, input, physics, the WebGL template and the Showcase scene. The four Unity
files listed as modified in `git status` were already modified in the original before this task.

The frontend planetary and mission systems are unchanged, file for file: `surface/` (33 files: the six Apollo sites,
LROC terrain, astronaut, controller, gravity, lighting, hardware, DiscoveryPanel, SurfaceMap, SpacecraftArchive,
MoonReplay, touch controls), `mars/` (7 files: MarsExperience, MarsSiteExperience, TheiaArrival, MiniMap, marsBridge,
MarsReplay), `relive/` (27 files: one two-line edit in `player.ts`, see below), `missions/` (catalogue, 600+ line
source list, stories), `discovery/`, `expedition/`, `replay/`, `realism/`, `astro/`, `audio/`, Travel Mode,
`public/assets/terrain`, `public/assets/models`, `public/mars-sites`, `public/draco`, and every planet and moon
texture.

Of the 597 hashed protected files, 584 are identical. The 13 that changed:

| File | Change |
|---|---|
| 3 deep-sky textures and `asset-manifest.json` | removed (section 1) |
| `relive/player.ts` | `dataOpen` dropped from the exploration snapshot, because the Data panel no longer exists. Snapshot and restore are otherwise identical (Relive check: `snapshotRestored: true`). |
| `missionControl/MissionControl.tsx`, `missionState.ts`, `missionControl.css` | renamed "Mission Control" to **Missions**. Added `open(tab, {dest, focus})` and an exported `leaveForSite` for search and the homepage, plus a focus highlight. Panel, tabs, context awareness and the `G` key are unchanged. |
| `input/inputManager.ts` | label text "Mission Control …" became "Missions …", plus a header comment. No binding changed. |
| `travel/travelEngine.ts` | optional `durationSec` for the opening cinematic, plus a header comment |
| `travel/TravelHUD.tsx` | tooltip text only |
| `astro/astro.test.ts`, `travel/travelEngine.test.ts` | assertions on deleted objects retargeted to retained ones (same code paths) |

## 3. Refactored (shared features redesigned, not deleted)

| Feature | Now |
|---|---|
| **Opening** (new, `src/opening/`) | Starts above the illustrative Milky Way model and marks "You are here · the Sun (approximate)". After a 4.2 s hold, the **existing** travel engine flies to the Sun over 16 s (nine orders of magnitude on its log-distance curve) and stops about 50 AU out with every planetary orbit in view, then hands over to the homepage. **Skip intro** and `Esc` are always available. **Reduce motion** (persisted; defaults to the OS setting) uses a fade instead of the flight. Any interaction mid-flight completes it. The first visit plays it automatically; returning visitors (`localStorage abnf.opening.seen`) start in the Solar System and can **Replay** it from the homepage or More. There is no second renderer, no extra loading, and the Unity player is untouched. |
| **Homepage** (`ui/Home.tsx`) | A hero with the name and tagline, and five entry points: Explore the Solar System, Explore the Moon, Explore Mars, Discover historical missions, Relive a mission. It also carries the two *conceptual* expeditions and Replay the opening. Mission cards cover only implemented missions (Apollo 11 and Opportunity with Relive; Spirit, Curiosity, Pathfinder, Viking 1, Phoenix and InSight with Visit the site), and each card links to its sourced record. It sits over the live Solar System. |
| **Navigation** (`ui/TopNav.tsx`) | Brand/Home · Search · **Solar System · Explore · Missions · Discoveries** · Audio · **More** (Relive a mission, Solar System tour, Travel Mode, Spacecraft archive, Replay the opening, Help, Scientific notes). Below 1240 px the four primary items collapse into More. There are no horizontal overflow or key conflicts: `/`, `Ctrl+K`, `G` and `Esc` are unchanged. |
| **Search** (`search/searchIndex.ts`, `ui/Search.tsx`) | "Search missions, planets and discoveries" covers planets, moons, dwarf planets, 14 landing sites, every catalogued mission, replays, historical hardware, instruments (components) and Mars landmarks. Each result acts: fly to it, land at the site, relive it, or open its record. 6 new unit tests. |
| **Mission Control → Missions** | See section 2. It stays reachable from the header, the homepage, `G`, and the Moon and Mars HUD buttons (now labelled "✪ Missions"). |
| **Find Home → Solar System tour** | Same tour engine (pause, resume, skip, interrupt). The new stops are Sun, Mercury, Venus, Earth, Moon, Mars, Jupiter, Saturn, Uranus and Neptune, with sourced mission notes. |
| **Travel Mode** | Unchanged. It was already Solar-System-only. |
| **Breadcrumbs, labels, status** | Solar System › parent › body. Frame labels are heliocentric or "Milky Way (introductory overview)". |
| **Object browser** | Planets, Moons and Small bodies tabs (all 60+ Solar System bodies kept) |
| **Branding** | Title, meta description, Open Graph and Twitter tags, a new inline SVG favicon, the header brand (now a keyboard-reachable `<button>`), loader, WebGL error, Help, Scientific notes (rewritten around the recorded, reconstructed and illustrative distinction), README, the npm package name and lockfile name, backend title and log lines, the Horizons User-Agent. **Not renamed on purpose:** the Unity project, namespaces and asset paths (`unity/CosmicAtlas`, `CosmicAtlas.*`), Unity `companyName: 'Cosmic Atlas'` in `marsBridge.ts` (it keys the player's persistent data path), the `cosmic-atlas.relive.*` localStorage keys (they keep users' saved replay positions), the Render, Docker and nginx service names, and the GitHub repository. |

## 4. Remaining technical debt (preserved on purpose)

* **Backend dataset ingestion** (`app/ingest/*`, `repo.py`, the `/api/ingest` and `/api/datasets/*` routes, `tests/test_ingest.py`). Self-contained and tested, but the UI no longer calls it. Recommendation: delete it in a follow-up once you confirm it isn't needed for the hackathon story. `comoving_distance_ly` stays for it.
* **Unity `Showcase.unity`**, `Runtime/Showcase.cs` and `Editor/ShowcaseCapture.cs`. A deep-space rendering showcase in the Unity Build Settings that shares shaders, `AtlasSunSource` and the astro namespace with Mars. Kept under the Unity rule.
* **`missions/catalog/deepSpace.ts`**: Solar System missions (for example Huygens, Voyager). Kept; they appear in search and the catalogue.
* **Generic visual cases** in `ObjectVisual` (`cluster`, `galaxy`, `nebula`, `starcluster`) and `computeIntelligentFraming` branches. No retained object uses them, but they are small and shared.
* **`scripts/build_astronomical_assets.py`** still knows how to regenerate the removed textures. Historical QA scripts and screenshots in `scripts/e2e`, `docs/qa` and the repo root mention removed features. They are records, not part of the build.
* **`vendor-three` chunk** (1,052 kB): three.js itself, unchanged. Splitting it further is a separate optimisation.

## 5. Build and verification

### Measured before and after (`vite build`, same machine)

| | Before | After | Change |
|---|---|---|---|
| `index.js` (initial app chunk) | 569.95 kB (176.70 kB gzip) | 517.31 kB (161.42 kB gzip) | −9.2% (−8.6% gzip) |
| `index.css` | 101.47 kB (19.58 kB gzip) | 83.11 kB (16.96 kB gzip) | −18.1% (−13.4% gzip) |
| Lazy chunks removed | `CosmicEventsModal`, `EventPlayerHUD`, `WelcomeModal`, `TutorialOverlay`, `AcademyCompleteModal`, `DataPanel` (about 31 kB) | none | |
| `vendor-three` | 1,052.08 kB | 1,052.07 kB | unchanged |
| `styles.css` source | 121.8 kB | about 90 kB | 219 dead rules removed (checked per selector) |

Startup time, memory and GPU frame time were **not** profiled before and after. No claim is made about them beyond the bundle sizes.

### Results

| Check | Result |
|---|---|
| `tsc --noEmit` | clean |
| `vitest run` | **30 files, 287 tests, all pass.** Baseline: 31 files, 309 tests. The Academy (17) and Events test files left with their features; 6 search tests were added. |
| Backend `pytest` | **12 passed** |
| Backend startup | uvicorn started (port 8001, because 8000 was in use) |
| `npm run build` (production) | passes. Local Unity player copied to `dist/unity/mars/` (build id `a46b950668c4`). |
| `vite preview` of `dist` | loads, opening plays, Skip works and persists, no failed requests, 0 console errors |
| Browser (dev): opening | galaxy hold, flight, arrival about 50 AU out, homepage. Stage `done`, `seen=1`. |
| Browser: search | Curiosity: site, rover, APXS, ChemCam, CheMin. Apollo 11: replay, site, mission, LM, EASEP. Bonneville: landmark. Titan: moon. Betelgeuse and Andromeda: none. |
| Browser: removed features | none of "Cosmic Events", "Academy", "Supernova", "Betelgeuse", "Laniakea", "Data Intelligence", "COSMIC ATLAS" or "Find Home" appears in the page text |
| Browser: boundary | a forced jump of 5,000 ly was clamped to 1,897 AU |
| Browser: Mars in orbit | planet renders. The "EXPLORE MARS" entry and the 🚀 Expedition chip are present. |
| Browser: Missions panel | opens in Mars context with all four tabs |
| Browser: layout | 1024, 1280 and 1600 px wide and 375 px phone: no horizontal overflow, More reachable |
| E2E `relive_check` (real Chrome) | **PASS.** Apollo 11 and Opportunity: intro, playing, MET clock, 22 and 15 seek points, event cards, ended, handoff, close, **snapshot restored**, resume offered. 60 fps, 0 console errors. |

<!-- E2E-RESULTS -->

### Not verified
* The opening and homepage on a real touch device. Only phone-width emulation was checked.
* Deployment. Nothing was deployed or pushed.
