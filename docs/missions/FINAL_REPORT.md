# NASA robotic mission heritage: Parker, Juno, Cassini-Huygens — final report

Three Relive experiences, each rendered in Unity (WebGL) inside the existing Relive framework: Parker Solar Probe, Juno and Cassini-Huygens (with ESA's Huygens descent to Titan). Status as of 2026-11-13.

## Redesign after the user's screen recordings (13 Nov 2026)
The first deployed version passed every automated check but, played end to end, showed bare orbit circles for ~40 % of the time, no stars, dark spacecraft and a camera that clipped into the models. Frame-by-frame review and the redesign: [`../qa/video-review/2026-11-13-findings.md`](../qa/video-review/2026-11-13-findings.md).

## A. Research
* **NASA sources only.** NASA Science, NASA.gov, NASA/JPL press kits, JPL Horizons, NASA NSSDCA, NASA 3D Resources, the NASA Photojournal, NASA SVS and NASA Historical Sounds. Each source has an id, URL, retrieval date (2026-11-13) and what was taken from it: [`shared/nasa-data-sources.md`](shared/nasa-data-sources.md) and `frontend/src/missions/sources.ts`.
* **Per-mission research:** [Parker](parker-solar-probe/research.md), [Juno](juno/research.md), [Cassini-Huygens](cassini-huygens/research.md).
  * Each covers objectives, launch, the timeline (UTC, with published wording kept), the spacecraft, instruments, trajectory sources, status, uncertainties, and what is illustrative.
* **Trajectories.** JPL Horizons vectors (the navigation teams' solutions) for -96, -61, -82 and -150, plus planets and moons. They are written by `scripts/missions/fetch_horizons.py` with fine windows at every perihelion, perijove and periapsis and at each flyby (1-minute cores).
* **SPICE.** CK/FK/IK kernels exist on NAIF for Juno and Cassini but not for Parker. Attitude is therefore *reconstructed* from documented rules and labelled; reading the CK kernels is a listed follow-up.
* **Corrections found:**
  * Parker's speed is **0.064 % of light speed** (190.8 km/s at perihelion 22), not 6 %.
  * Juno's Earth flyby was on **9 Oct 2013**, not 1 Oct.
  * NASA's Cassini timeline headings use US dates; UTC times are shown where NASA or the trajectory gives them.
* **Status:**
  * Parker is operating, extended into 2029 (NASA, 10 Sep 2026).
  * Juno is listed as "Active Mission" by NASA, but NASA's text still gives September 2025 as the end. JPL's reconstruction runs to perijove 87 (9 Sep 2026). No end date is claimed.
  * Cassini ended on 15 Sep 2017.
* **Asset provenance:** [`shared/asset-provenance.md`](shared/asset-provenance.md).
  * The app's existing planet maps turned out to be Solar System Scope (CC BY), not NASA, so these experiences use NASA imagery instead: Blue Marble (SVS 2915), Jupiter PIA07782, and Saturn colours from PIA06193. Where no NASA map exists, a labelled model is used.

## B. Implementation
* **One framework.** `MissionScript` gains `renderer: 'unity'`, and `ReliveMission` mounts `missions3d/UnityMissionView` instead of the Three.js scene. The timeline, cards, evidence panels, story layer, speeds, resume, audio and the honesty tests are all shared. Apollo 11 and Opportunity are unchanged.
* **Unity player "MissionsExplorer"** (`unity/CosmicAtlas`, `Editor/MissionsBuild.cs`). One scene; the mission is chosen by the page; each mission's prefab is loaded from Resources only when that mission is played.
  * **Large-world rendering.** A near camera draws the spacecraft in metres with a floating origin. A far camera draws the scaled Sun, planets, moons and orbits at 1 unit = 1,000 km, placed in double precision.
  * **Bridge.** Unity reads the web clock and shot each frame through `window.__missionState` (`MissionBridge.jslib`, doubles). It reports `ready`, `frame` (screen positions of the spacecraft and the instrument anchors) and `pick`.
* **Spacecraft.** NASA 3D Resources models (Parker; Juno (A); Cassini-Huygens (A) with and without the probe; the probe alone), decoded from Draco and WebP and imported by `Editor/MissionModelImporter.cs`.
  * One change: material-less 1 m helper cubes in NASA's files are skipped and logged.
  * Parker's heat shield is NASA's own (2.25–2.33 m × 12.6 cm, within about 5 % of the published 2.4 m × 11.43 cm).
* **Mission behaviour:**
  * **Parker:** heat shield always toward the Sun; Sun as a 5,772 K blackbody with limb darkening and no invented sunspots; corona from the Baumbach profile, display-stretched; solar-wind visualisation overlay.
  * **Juno:** spins at the documented 1, 2 or 5 rpm (real speed on the wall clock) about its HGA axis; Jupiter oblate with its IAU pole, System III rotation and the PIA07782 map; Galilean moons; dipole field visualisation.
  * **Cassini:** 3-axis attitude with the HGA toward the Sun–Earth direction; the probe until release on 25 Dec 2004; Huygens' descent on Horizons' *predicted* trajectory, with NASA's entry (09:05:56) and landing (11:38:11) times and the 8.5 m parachute; rings from the NSSDCA radii and optical depths (Beer–Lambert, Saturn's shadow); Enceladus plume visualisation; the spacecraft simply stops at loss of signal (10:32 SCET / 11:55 ERT), with no explosion.
* **Instruments.**
  * Parker 9, Juno 12, Cassini 16 inspectable parts, each with what it does, where it is, sources and how its position on the model was found (named part, matched, or approximate).
  * They are framed by Unity and labelled on the model by the web layer.
* **Story and sound.**
  * A gentle story layer for each event, conclusion cards, and catalogue records (Parker and Juno are new; Cassini existed).
  * Mission Control gains a "Sun & outer planets" filter.
  * NASA's Cassini RPWS sonifications play at their events, labelled "data converted into sound". Juno's "HI" recording is listed by NASA, but its file link is dead (404), so it is not played and the experience says so.

## C. Technical quality
*(numbers from this machine: Chrome with GPU, 1440 × 900, headless; the machine runs thermally throttled — an empty page manages ~30 fps)*
* **Player size:** 90.8 MB uncompressed, about 36 MB gzipped (data 21 MB, wasm 15.4 MB).
* **Trajectory files:** Parker 2.5 MB, Juno 7.3 MB and Cassini 7.0 MB raw (1.1, 2.9 and 2.8 MB gzip). Parse in Unity takes about 0.2 s for Parker.
* **Responsiveness.** A **90-second freeze** on opening a mission was found and fixed (see G). After the fix, the 3D view is ready about 4 s after clicking Relive, the main thread's longest delay is 8–138 ms, and the largest single block is 0.58 s (during loading).
* **Frame rate:** 48–60 fps during playback through the Parker encounters on this machine.

## D. Validation
* **Unit tests:** see [`shared/scientific-validation.md`](shared/scientific-validation.md). Each mission's Horizons data and event times are checked against NASA's figures: Parker 7, Juno 6, Cassini 7 tests. The honesty contract runs on all five Relive scripts.
* **End-to-end, in the real app** (`scripts/e2e/missions_check.py`): Parker **12/12**, Juno **11/11**, Cassini **11/11**, with 0 console errors. The checks cover:
  * the player reaching ready;
  * the trajectory loading;
  * every key event rendering (screenshots in `docs/missions/qa/<mission>/`);
  * the readout matching published or reconstructed values;
  * every instrument framed and labelled;
  * the overlays;
  * playback frame rate;
  * closing quitting the player;
  * a Pixel 7 emulated phone, with no overflow and the readout fitting on screen.
* **Freeze probe:** clicking Relive in Mission Control, then measuring main-thread latency and a normal control: see C.
* **Regressions:** see section E.

## E. Regression and UI defects (this machine, local dev server)
* Unit tests 343/343; TypeScript clean.
* Missions e2e: Parker 13/13, Juno 12/12, Cassini 12/12 (new D10: each replay opens on the launch pad with a T-clock, then hands over to the trajectory), 0 console errors.
* Existing experiences: Relive check (Apollo 11, Opportunity) PASS; abandoned journey 44/44; Moon reconstruction 24/24; surface layout 78/78; seven Mars sites 119/119; Mars exploration 48/48 (one earlier 35/36 run lost the inspect card ~1 s after it opened; it did not reproduce and is recorded as flaky).
* UI defects audit (`scripts/e2e/ui_defects_audit.py`, `docs/qa/ui-defects/before` vs `after`), desktop 1440, tablet 768, phone 390:
  * Search (Mars, Uranus): overlapping rows before, 0 after.
  * Hero dimmed after a replay: root cause the tile class `relive` colliding with the full-screen `.relive` overlay; renamed.
  * "Back in the present" toast: now fixed top-right under the nav (full width on phones), overlapping no card.
  * Relive story card vs live read-out: no overlap at any view (cards avoid `data-relive-reserve` areas).
  * No horizontal overflow at any view.

## F. Deployment
* Unity player `d0014fe890d3` published as release `unity-missions-d0014fe890d3` in the public Assets repo (gzipped, with manifest), pinned in `frontend/unity-player.json`; a clean build downloaded and verified it (size and SHA-256).
* Commit `410a9ad` fast-forward pushed to `Agneay-Community-Hub/Abandoned-But-Not-Forgotten` main (no force); Render auto-deploys.
* **Live verification** (https://abandoned-but-not-forgotten.onrender.com, build id `d0014fe890d3` served = the local build):
  * Missions e2e against production: Parker 13/13, Juno 12/12, Cassini 12/12, 0 console errors; ready in 16–17 s on a warm cache, 60 fps median playback; phone emulation passes.
  * The very first runs timed out (240 s) on Parker and Juno while Render's CDN served the new 36 MB player cold, and one Juno phone pass failed before the app initialised. Reruns passed, so this was first-load latency, not a fault, but a first visitor after a deploy may wait well over a minute.
  * UI defects audit against production: no search-row overlap, no horizontal overflow, toast overlapping no card, at desktop, tablet and phone.

## G. Limitations and honest notes
* **Fixed during testing:**
  * A **90-second freeze** on opening a mission, caused by `Shader.WarmupAllShaders()` (added to remove a 0.6 s stutter). It compiled every URP shader variant on the main thread; removed. The automated checks had waited it out, which hid it.
  * System views ignored distances under 0.5 (the AU values were clamped).
  * Night-side framings; the magenta helper cube; Parker's flyby altitudes (sampling); Cassini's interpolation through Saturn at orbit insertion.
* **Real NASA data:** the trajectories (JPL navigation solutions), event dates and times, spacecraft models, the Jupiter map, the Blue Marble, the NSSDCA ring parameters, the Cassini sonifications.
* **Reconstructed:** spacecraft attitude (all three; no CK kernels used); the Huygens probe orientation and parachute shape; instrument anchor positions marked "approximate".
* **Illustrative:** the corona's streamer shape; Saturn's band map (colours from PIA06193, mirrored north, hexagon outline); Titan as a featureless haze ball; Mercury and Venus as uniform spheres; Earth's tilt and rotation phase; Jupiter's clouds are those of December 2000, not of each date.
* **Visualisations (not visible light):** the solar wind, the Jovian dipole field, the Enceladus jets.
* **Launches:** shown in NASA's own photographs (credited, with image IDs); no reconstructed rockets. The trajectory read-out starts once JPL Horizons has the spacecraft.
* **Not built:** measured instrument data (PDS time series) in the visualisations; CK attitude; Saturn's storms.
* **Mobile:** tested in desktop Chrome with phone emulation only, not on real devices; iOS Safari is untested.
