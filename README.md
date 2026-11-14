# Abandoned but Not Forgotten

*Every machine has a story. Every mission left a legacy.*

A planetary exploration and historical space-mission experience. It opens with a flight from a Milky Way overview into
the Solar System. From there you can explore the planets, land at the six Apollo sites on the Moon and eight
landing sites on Mars, find and inspect the landers, rovers and instruments left there, and relive documented NASA
missions from launch to their recorded conclusion.

> This project was transformed from **Cosmic Atlas**, a general universe explorer. The unrelated features (Cosmic
> Events, Cosmic Academy, deep-sky and galaxy navigation, live SIMBAD search, the Data Intelligence workspace) were
> removed. The planetary, mission and Unity work was kept intact. See
> [docs/transformation/](docs/transformation/) for the audit and the full deletion and preservation report.

## Run it

Requirements: Node 18+ (tested 22.14), Python 3.10+ (tested 3.13).

```bash
cd backend && pip install -r requirements.txt && python -m uvicorn app.main:app --port 8000
```
```bash
cd frontend && npm install && npm run dev
```
Open http://localhost:5173 (Vite proxies `/api` to the backend). Everything works **without the backend** except the
planet Inspector's live JPL Horizons comparison.

### The experience

| | |
|---|---|
| **Opening** | First visit: the camera starts above an *illustrative* model of the Milky Way, marks the Sun's approximate position, and flies into the Solar System on the normal renderer. **Skip intro** (or `Esc`) at any time. **Reduce motion** replaces the flight with a fade. Returning visitors start in the Solar System and can replay the opening from the homepage or **More › Replay the opening**. |
| **Solar System** | The Sun, eight planets, their major moons, dwarf planets and asteroids, on approximate JPL Keplerian orbits (1800–2050). Free flight is confined to the Solar System (about 1,900 AU). Includes a guided **Solar System tour** and **Travel Mode** (pilot a spacecraft). |
| **Moon** | Six Apollo sites on LROC NAC terrain, explored on foot as an astronaut under lunar gravity. The LM descent stages, ALSEP stations, retroreflectors and LRVs stand at their LRO-measured positions. |
| **Mars** | Eight sites in the embedded Unity 6.3 player: Victoria crater (Opportunity), Viking 1, Viking 2, Pathfinder and Sojourner, Spirit, Phoenix, Curiosity and InSight, on HiRISE terrain. THEIA, a *conceptual* rover, arrives in a *conceptual* carrier and drives or walks you to the historical hardware. |
| **Missions** (`G`) | Relive (Apollo 11 and Opportunity, launch to documented end), Explore (land at any site), Mission catalogue (dates, hardware and sources for every mission), Discovered (what you found). Available from the header, the homepage and the Moon and Mars HUDs. |
| **Search** (`/` or `Ctrl+K`) | Planets, moons, landing sites, missions, replays, historical hardware, instruments and landmarks. |

### Mars renderer (Unity)

The dev server serves the Unity player from `unity/CosmicAtlas/Builds/MarsExplorer`. That folder is a generated
artefact (about 100 MB) and is not in git. Build it once with Unity 6000.3.28f1 (4–9 minutes):

```bash
"C:/Program Files/Unity/Hub/Editor/6000.3.28f1/Editor/Unity.exe" -batchmode -nographics -projectPath unity/CosmicAtlas -executeMethod CosmicAtlas.Rendering.Editor.MarsPrototypeBuild.Build -logFile unity-build.log
```

`npm run build` uses the local build when it exists. Otherwise it downloads the pinned player listed in
`frontend/unity-player.json`, then copies it into `dist/unity/mars/`.

### Build and tests

```bash
cd frontend && npm run build && npm test
```
```bash
cd backend && python -m pytest -q
```

Browser acceptance journeys (real Chrome, screenshots and JSON reports):

```bash
python scripts/e2e/relive_check.py --base http://localhost:5173 --out docs/qa/relive
```
```bash
python scripts/e2e/moon_sites_check.py --base http://localhost:5173 --out docs/qa/moon
```
```bash
python scripts/e2e/m4_sites_check.py --base http://localhost:5173 --out docs/qa/m4
```
```bash
python scripts/e2e/abandoned_journey_check.py --base http://localhost:5173 --out docs/qa/abandoned-but-not-forgotten
```

### Deploy

See [DEPLOYMENT.md](DEPLOYMENT.md) (Render blueprint, Docker Compose, nginx). The deployment config and the hosted
service still carry the former `cosmic-atlas` service names. They are infrastructure identifiers and were
deliberately not renamed; nothing has been redeployed from this copy.

## Architecture

```
frontend/src
  opening/*        Milky Way → Solar System opening cinematic (drives the normal renderer and travel engine)
  ui/Home.tsx      homepage: five entry points + mission cards (only implemented missions)
  ui/Search.tsx    search UI; search/searchIndex.ts is the index (planets, sites, missions, hardware, instruments)
  scene/*          R3F orbital renderer: camera-relative, adaptive scale, planets, moons, orbits, Milky Way model
  astro/*          frames, Keplerian ephemerides, IAU planet orientation, scale
  store/*          navigation (double-precision ly, Solar System boundary) and UI state
  travel/*         flight engine, Travel Mode spacecraft
  surface/*        Moon: Apollo sites, LROC terrain, astronaut, hardware, discovery, spacecraft archive
  mars/*           Mars: Unity bridge, site mode, THEIA arrival, minimap
  missions/*       sourced mission catalogue (dates, coordinates, hardware, instruments, sources)
  missionControl/* the Missions panel (Relive · Explore · Catalogue · Discovered)
  relive/*         historical mission replays (Apollo 11, Opportunity) and the expedition flights
  discovery/*, replay/*, realism/*, input/*, audio/*
backend/app        FastAPI: /api/health, /api/ready, /api/catalogue/horizons (+ legacy dataset ingestion, unused by the UI)
unity/CosmicAtlas  Unity 6.3 project: MarsPrototype scene (all Mars sites, THEIA, the carrier)
```

## Scientific honesty

Everything shown is labelled as one of three kinds:

- **Recorded / data-based:** LROC and HiRISE terrain, catalogue dates and coordinates.
- **Documented / reconstructed:** hardware rebuilt from published dimensions, replay events placed from mission records.
- **Illustrative / conceptual:** THEIA and its carrier, sky colour, the Milky Way model.

Sources are cited per fact in the Missions panel. Unverified or conflicting dates are marked. The Milky Way in the
opening is a procedural model, not a photograph. Planet sizes and the Sun are enlarged for visibility.
