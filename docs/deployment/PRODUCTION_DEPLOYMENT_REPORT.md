# Production deployment: Abandoned But Not Forgotten

| | |
|---|---|
| **Website** | https://abandoned-but-not-forgotten.onrender.com |
| **API (same origin)** | https://abandoned-but-not-forgotten.onrender.com/api/ |
| API service (diagnostics) | https://abandoned-but-not-forgotten-api.onrender.com/api/health |
| Source (private) | `Agneay-Community-Hub/Abandoned-But-Not-Forgotten`, `main` at `e4f3ee4` (mobile fixes) on `fa3f36c` (the project), on the original `7f442d2` LICENSE/README commit |
| Unity player assets (public) | `Agneay-Community-Hub/Abandoned-But-Not-Forgotten-Assets`, release `unity-mars-b2ca08f4d080` |
| Render | Blueprint `abandoned-but-not-forgotten`: static site (global CDN) + Docker web service (Singapore, free). Auto-deploy on push to `main`. |

## 1. What was done

### Unity player: build `b2ca08f4d080`
* **Why not `4ca392d07699`.** The archives staged earlier (`4ca392d07699`) predate this session's Mars fixes (THEIA's ground contact, the terrain-aware camera, the arrival close-up). Publishing them would have deployed the floating and hidden-rover behaviour. The current build was packaged instead.
* **Packaging.** The four files were gzip-compressed, round-trip SHA-256 verified, and published with a `manifest.json` to the public asset repo (README only, no source).
* **Public download.** All four files download without authentication (HTTP 200). The decompressed SHA-256 matches the local build.
* **Clean-checkout reproduction.** `frontend/unity-player.json` points to the release. A clean checkout's `npm run build` downloads, validates and reproduces build ID `b2ca08f4d080`. `fetch-unity-player.mjs` is unchanged.

### Git
* **A new, independent history.** None of the earlier Cosmic-Atlas history is included; the workspace `.git` (Cosmic-Atlas) was not used, and the backup stays untouched (202 files).
* **One commit on top of the remote's `7f442d2`.** Pushed as a fast-forward `7f442d2..fa3f36c`, without force. The MIT LICENSE is preserved; the README is replaced with the project README.
* **2,513 files.** The `.gitignore` set minus `.claude/`.
* **Audit before the push:**
  * no `.env` or secrets (pattern scan; the one match is minified Draco decoder data);
  * no `node_modules`, `dist`, Unity `Library/Builds/Logs/UserSettings`, SQLite or caches;
  * largest file 11.9 MB.
* **The staged tree, tested before the push:** `npm ci`, `tsc` clean, vitest 311/311, a production build downloading the Unity player, backend pytest 12/12.

### Render
* Created from `render.yaml` (Blueprint).
* **Configuration changes, no application code:**
  * service names `abandoned-but-not-forgotten` and `abandoned-but-not-forgotten-api`;
  * the `/api/*` rewrite and the CORS origin;
  * `Cache-Control` for `/unity/*` (7 days) and `/mars-sites/*` (1 day).
* **URLs.** The assigned URLs have no uniqueness suffix and match `render.yaml` exactly (read from the dashboard), so no follow-up change was needed.
* **Secrets.** `ANTHROPIC_API_KEY` is left unset (optional; not used by the deployed features).

## 2. Production verification

These were run against the live site with headless Chrome and the GPU on this machine (not a real phone).

| Check | Result |
|---|---|
| `/api/health`, `/api/ready` (through the site's rewrite) | 200 |
| `/api/catalogue/horizons?body=mars&date=…` | 200, a live NASA/JPL Horizons vector (1.4 s) |
| SPA fallback (unknown route) | the app (200) |
| `/unity/mars/build-info.json` | build `b2ca08f4d080` |
| `abandoned_journey_check` (homepage → missions → Moon and Mars surfaces, Unity) | **44/44**, 0 console errors |
| `mars_landing_check` Victoria crater | **10/10**: flight, descent, touchdown, ramp, deployment, close-up, exploration; wheels within mm of the drawn ground; camera clear |
| `mars_landing_check` Gale crater (Curiosity) | **10/10** |
| `opportunity_ground_check` (Opportunity replay, 36 shots) | **7/7** |
| `moon_reconstruction_check` (Neil, torch, lighting, landing, takeoff, discovery, audio) | **24/24** |
| `planetary_audio_check` (including the THEIA motor and the dust storm in Unity) | **22/22** |
| `relive_check` (Apollo 11, Opportunity) | **PASS**, 60.3 fps |

### Asset delivery (production)

| File | Served | Compression | Cache |
|---|---|---|---|
| `MarsExplorer.wasm` | 14.3 MB (58.5 MB raw) | Brotli (Render) | 7 days |
| `MarsExplorer.data` | 41.7 MB | none (Render does not compress `binary/octet-stream`) | 7 days |
| framework / loader JS | 0.1 MB | Brotli | 7 days |
| `curiosity.glb` (largest model) | 11.9 MB | none | 1 day |

## 3. Performance: local vs production

Same machine, Chrome with GPU, 1440×900. A cold run uses an empty cache; a warm run is a second visit in the same profile.

| | Production cold | Production warm | Local dev cold | Local dev warm |
|---|---|---|---|---|
| Homepage ready | 1.6 s | 0.8 s | 1.3 s | 1.3 s |
| Homepage transfer | 3.5 MB | 0 | 18.4 MB (unbundled dev server) | 16.7 MB |
| Solar System | 60 fps | 60 fps | 60 fps | 60 fps |
| Unity Mars ready | 16.4 s | 11.4 s | 8.3 s | 7.2 s |
| Unity Mars | 60 fps, 17 ms p50 | 60 fps | 60 fps | 60 fps |
| Total transferred | 64 MB | 54.8 MB | 117 MB | 113 MB |
| JS heap | 81 MB | 82 MB | 94 MB | 92 MB |

**After the caching fix (`e4f3ee4`, production):**

| | Production cold | Production warm (in-memory profile) | Return visit (on-disk profile) |
|---|---|---|---|
| Homepage ready | 1.8 s | 1.1 s | |
| Unity Mars ready | 17.1 s | **4.1 s** (was 11.4 s) | **4.5 s** (19.0 s on the first visit) |
| Unity player traffic | 53.6 MB | 13.7 MB (the `.wasm` only) | **0 MB** |
| Total transferred | 64 MB | **13.7 MB** (was 54.8 MB) | |
| Rendering | 60 fps, 17 ms p50 | 60 fps | |

The `.data` file (41.7 MB) is now kept in Unity's IndexedDB cache. The `.wasm` (14.3 MB) is reused from the browser's HTTP cache, which a normal browser profile keeps on disk. Playwright's default contexts are incognito-like, with an in-memory HTTP cache that skips such a large entry; that is why the in-memory column still shows 13.7 MB. Raw data: `docs/deployment/production/after-mobile/perf.json`.

**Reading the comparison (before the fix):**
* **Rendering.** Once loaded, production renders exactly like local (60 fps, the same Unity frame time).
* **Unity start-up.** Production's Unity start-up is longer: about 42 MB of uncompressed `.data` plus 14 MB of `.wasm` over the network, against a local disk.
* **Repeat visits re-download the player.** The second visit downloads about 55 MB again, and the same happens locally (113 MB). The app does not let the Unity loader cache the player (no `cacheControl` policy), although the player URLs are versioned by build ID. This was an app-side behaviour, not a hosting issue; it is fixed in `e4f3ee4` (§5, results above).

## 4. Responsive and mobile evaluation (emulated)

`scripts/e2e/ui_audit.py` against production, at:
* 360×640, 390×844, 430×932 and 844×390, with mobile emulation (mobile user agent, touch);
* 768×1024 and 1024×768, with touch;
* 1440×900.

Screenshots: `docs/deployment/production/responsive/`.

| Area | Result |
|---|---|
| Horizontal overflow | none, on any screen at any viewport |
| Homepage, menus, search, dialogs, site picker, help, about | lay out within the viewport |
| Solar System, phone | renders; the object list starts closed; touch orbit and pinch zoom are supported by the scene controls |
| Moon, phone | renders; joystick and touch buttons for walking; drag to look |
| **Unity Mars, phone (360×640 to 430×932)** | **initialises and renders** (scene ready at every size) |

**Defects found in the first evaluation (all fixed in `e4f3ee4`, see §5):**
1. **Mars has no touch driving.** Unity's input comes from the web input manager, which reads only the keyboard for movement; the Moon's touch joystick is not mounted on Mars, and its values are not passed to Unity. Camera drag works. Zoom is wheel-only (no pinch).
2. **The keyboard legend shows on touch devices** on the Mars surface and is cut off at the right edge on a 360 px phone.
3. **The surface header** (Moon and Mars) wraps to three rows on a 360 px phone (about 40 % of the screen).
4. **Tablet portrait (768 px):** the Solar System object list opens over the whole view.
5. **The Missions dialog tab row** is cut off on a 360 px phone.

**Not done:** no physical phones or tablets were available, and only Chromium was used. iOS Safari and Android Firefox were **not tested**. Unity WebGL memory on low-RAM phones is unverified: the player needs about 100 MB of downloads plus the Unity heap.

## 5. Mobile changes (approved, implemented and deployed in `e4f3ee4`)

1. **Mars touch driving.** The Moon's on-screen joystick (`TouchStick`) is mounted on the Mars surface on touch devices (`(pointer: coarse)`). Its axes, now in `input/virtualInput.ts`, are added to the movement Unity already reads through `window.__marsInput` (`mars/marsBridge.ts`). **No Unity C# change.** Keyboard and mouse are unchanged.
2. **Pinch zoom.**
   * Mars: `mars/viewGestures.ts` (one pointer orbits, two pinch, the wheel as before), feeding Unity's existing zoom input.
   * Moon: two-pointer pinch in `surface/SurfaceScene.tsx`, sharing the wheel's clamped zoom; `pointercancel` is handled.
3. **Touch-device layout.**
   * The keyboard legend is hidden on touch devices.
   * Below 480 px, the surface header keeps its actions on one horizontally scrolling row.
   * Below 600 px, the Mars telemetry card shrinks so the joystick stays fully on screen. This was found in the phone screenshots during this change.
4. **Solar System.** The object list starts closed on portrait tablets (`ui/Home.tsx`).
5. **Missions dialog.** Tabs scroll horizontally on phones, and the selected tab is scrolled into view.
6. **Unity player caching.** `cacheControl: () => 'immutable'` in `createUnityInstance`. This is safe because the player URLs carry the build ID (`?v=b2ca08f4d080`), so a new build gets new URLs.

**Verification (emulated, Chrome + GPU on this PC; `scripts/e2e/mobile_touch_check.py`):**

| Check | Local | Production |
|---|---|---|
| M0 Unity Mars reaches exploration on a phone (Pixel 7 emulation, 390×844, touch) | PASS | PASS |
| M1 joystick replaces the keyboard legend on touch | PASS | PASS |
| M2 joystick drives THEIA (forward m, turn rad) | PASS (6.02, 1.57) | PASS (5.46, 1.55) |
| M3 Mars pinch: camera distance | PASS (7.5 → 4) | PASS (7.5 → 4) |
| M4 Moon pinch: follow distance | PASS (4.4 → 12) | PASS (4.4 → 12) |
| L1 surface header on a 360×640 phone | PASS (17 % of the height, was ~40 %) | PASS (17 %) |
| L2 selected Missions tab inside a 360 px viewport | PASS | PASS |
| L3 object list closed on a portrait tablet | PASS | PASS |
| C1 return visit (on-disk profile) re-downloads < 2 MB of the Unity player | not applicable: the dev server sends `no-cache` | **PASS (53.6 → 0 MB)** |

**Regressions after the change:**
* Desktop, local: vitest 311/311; `mars_exploration_check` 48/48; `abandoned_journey_check` 44/44; `surface_exploration_check` 35/35; `surface_layout_check` 78/78; `m4_sites_check` 119/119; `moon_reconstruction_check` 24/24.
* Production, after the deploy: `abandoned_journey_check` 44/44 (0 console errors); `mars_landing_check` Victoria 10/10; `moon_reconstruction_check` 24/24; `surface_layout_check` 78/78; `mars_exploration_check` 48/48; `opportunity_ground_check` 7/7.

Screenshots: `docs/deployment/mobile/local/`, `docs/deployment/mobile/production/`, `docs/deployment/production/after-mobile/`.

## 6. Remaining limitations
* **Free plan:** the API spins down after 15 minutes idle (about 1 minute cold start for the first `/api` request). The SQLite Horizons cache is ephemeral.
* **Uncompressed Unity data:** `MarsExplorer.data` is served uncompressed (41.7 MB). Building the player with Brotli compression would shrink it, but needs a Unity rebuild and loader settings.
* **Mobile testing is emulation only.** Everything above ran in desktop Chrome with phone emulation (viewport, mobile user agent, touch events, synthetic multi-touch) on this PC's GPU.
  * No physical phone or tablet was tested, so mobile compatibility is **not claimed** for real devices.
  * **Not tested:** iOS Safari (WebKit), Android Chrome on a real device, Android Firefox, and Samsung Internet.
  * Also unverified: Unity WebGL memory and thermal behaviour on low-RAM phones (about 54 MB to download, plus a Unity heap of a few hundred MB), and real-finger ergonomics of the joystick and pinch.
* **Further possible improvement (not done):** building the Unity player with Brotli compression would cut the first visit's 41.7 MB `.data`. This needs a Unity rebuild.
