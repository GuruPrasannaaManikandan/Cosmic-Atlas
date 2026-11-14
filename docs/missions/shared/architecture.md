# Unity mission experiences: architecture

## Audit summary (2026-11-13)
* **Relive engine** (`frontend/src/relive/`): mission scripts are data (`types.ts`).
  * Each event carries its sources, a time basis and its precision, enforced by `relive.test.ts`.
  * `player.ts` owns the clock and states (intro, playing, paused, ended), seeking, resume and event listeners.
  * `ReliveMission.tsx` is the UI: timeline, event and story cards, evidence panel, captions, settings.
  * Only the 3-D view (`scene/ReliveScene.tsx`, Three.js) is tied to Apollo 11 and Opportunity.
* **Unity** (`unity/CosmicAtlas`, Unity 6000.3.28f1, URP 17.3):
  * Players are built in batch mode by Editor scripts that create their scenes procedurally (`MarsPrototypeBuild.cs`).
  * The web bridge is a `.jslib`:
    * Unity → web: reports on `window.__mars` and the `__marsEvent` callback.
    * Web → Unity: the host's state is read each frame through a `window.__marsInput` function, plus `SendMessage` commands.
  * Players are fetched and versioned by build ID (`frontend/unity-player.json`, `scripts/fetch-unity-player.mjs`, `vite.config.ts`).
* **Audio**: one engine (`audio/CosmicAudioEngine.ts`) with persisted channels; Relive cues go through `relive/audio.ts`.
* **Catalogue**: `missions/` (sources, curated facts, stories). Cassini and Huygens have records; Juno is a chronology row; Parker is absent.

## Design
1. **One Relive framework.**
   * `MissionScript` gains `renderer: 'unity'` and `unity: { scene }`.
   * `ReliveMission.tsx` renders `UnityMissionView` instead of `ReliveScene` for those scripts.
   * The timeline, cards, evidence, captions, speed, resume, audio and the honesty tests stay shared.
2. **One new Unity player, "MissionsExplorer"**, with one scene per mission: Parker, Juno, Cassini (the Huygens descent is a mode of the Cassini scene).
   * Only the active scene is loaded; leaving a mission unloads the scene and calls `Resources.UnloadUnusedAssets`.
   * The Mars player is not touched: its validated build stays as it is.
3. **The web owns time; Unity owns 3-D.**
   * Every frame Unity calls `window.__missionState()` and receives the mission time, playback rate, active shot, overlay toggles and inspected instrument.
   * Unity reports `ready`, `frame` (spacecraft screen position, for card placement) and `pick` (the instrument tapped) through `MissionReport` to `window.__missionEvent`.
   * There is no per-frame `SendMessage`.
4. **Trajectories are data.**
   * `scripts/missions/fetch_horizons.py` pulls JPL Horizons vectors (positions and velocities, TDB, ecliptic J2000) into `frontend/public/missions/<id>/trajectory.json`.
   * Unity fetches the same file and interpolates it with cubic Hermite in **double precision**. The web HUD reads the same file, so both show the same distance and speed.
5. **Large-world rendering.**
   * A *near* camera draws the spacecraft in metres at the origin (floating origin: the spacecraft is always at 0).
   * A *far* camera draws the Sun, planets, moons and orbits in "scaled space" (1 unit = 1,000 km), with the same angular sizes.
   * They are URP base and overlay cameras, so there is no depth-precision or float-jitter problem at heliocentric distances.
6. **Spacecraft models** are NASA 3D Resources GLBs, decoded by `scripts/missions/gltf_decompress.mjs` (Draco) and `webp_to_png.py`.
   * `MissionModelImporter.cs` imports them in the Editor into meshes and URP materials, keeping node names; the instrument targets use those names.
   * Reconstructions are separate, named objects (for example, Parker's heat shield).
7. **Honesty labels.** Every visual layer carries a provenance class: `nasa-model`, `reconstructed`, `trajectory` (Horizons), `illustrative`, `visualisation` (not visible light). The "How this is built" panel lists them.

## Time
* **Historical date** = UTC computed from the script `epochMs` plus mission time.
* **Replay elapsed** = playback seconds.
* **Simulation rate** = mission seconds per playback second, shown as "× N".
* **Present date**: the app clock, which is never changed by a replay.
