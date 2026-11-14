# Planetary audio: a scientifically grounded sound system

**Every sound in the application is ORIGINAL SYNTHESIS** (Web Audio oscillators, filtered noise and envelopes). No
recording is used, so there is nothing to license and no NASA or other recording is presented as such. Where a sound is
*informed by* a real recording (Perseverance on Mars), it is labelled as a reconstruction, never as the recording.

Evidence is in `docs/qa/planetary-audio/` (screenshots and JSON). The check script is
`scripts/e2e/planetary_audio_check.py`.

## 1. Audit (before)

| # | Finding (traced in code) | Consequence |
|---|---|---|
| 1 | **Two AudioContexts**: `CosmicAudioEngine` (music synthesis, UI clicks, plus unused supernova and pulsar functions) and a second one in `relive/audio.ts` `MissionAudio`. | Two independent volume and mute paths. Browsers limit contexts. |
| 2 | `missionAudio.update()` was **never called**. | Replays had event cues only: no engine, airflow or environment. |
| 3 | The narrator (`speechSynthesis`) ignored mute and volume. | "Sound off" still spoke. |
| 4 | The Relive sound toggle was separate from the app's master switch. | Two switches that disagreed. |
| 5 | Cues ignored the medium. | A staging "bang" was audible in vacuum. |
| 6 | The Unity Mars player has no AudioSource or AudioListener. | Mars was silent: no THEIA, wind or carrier. |
| 7 | No Moon audio model. | — |
| 8 | Scrubbing the replay correctly fires no cues. | Kept. |
| 9 | The Opportunity script used generic `touchdown` and `bounce` cues for airbag, retro and petal events. | The landing architecture was not reflected. |

## 2. Research summary (sources)

* **Maurice, S. et al. (2022), "In situ recording of Mars soundscape", *Nature* 605, 653–658, doi:10.1038/s41586-022-04679-0.** The Perseverance SuperCam microphone recorded from 20 Hz to 50 kHz. Findings used here:
  * **two speeds of sound** about 10 m/s apart (around 240 m/s below and around 250 m/s above about 240 Hz), caused by CO₂ vibrational relaxation at low pressure;
  * **strong attenuation above about 2 kHz** that grows with distance;
  * the soundscape is very quiet, mostly wind.
* **NASA JPL / LANL public material** (Perseverance "Sounds of Mars" pages and podcast):
  * Mars is about **20 dB quieter** than Earth for the same source and distance;
  * few natural sounds besides wind;
  * about 20 % seasonal pressure variation.
* **Press descriptions of the Perseverance chassis-microphone driving recording.** Used only as the *character* of THEIA's wheels: metallic rattles and squeaks over a low rumble. Nothing is copied.
* **The Moon** has an exosphere only (surface pressure of order 10⁻¹⁰ Pa). No sound propagates. Apollo crews heard their suits (fans, pumps, breathing) and radio, plus structure-borne vibration while in contact with the vehicle.
* **Earth.** Rocket noise propagates in air with spherical spreading. Above about 100 km there is no medium. Entry airflow and plasma noise exist only where there is air.
* **Not used because not confirmed:** an "84 Hz Ingenuity" figure that appears in secondary sources could not be traced to a primary source.
* **Not downloaded.** NASA's public-domain Perseverance and Apollo recordings could replace some reconstructions. Downloading them needs the user's permission (a standing project rule), so none were fetched. §5 lists where they would fit.

## 3. Acoustic model (`frontend/src/audio/acoustics.ts`)

| Medium | Carries external sound | Level vs Earth | Speed of sound | High-frequency loss with distance d (illustrative curve) |
|---|---|---|---|---|
| Earth | yes | 0 dB | 343 m/s | cutoff max(2.5 kHz, 16 kHz / (1 + d/1500)) |
| Mars | yes | **−20 dB** | about 240 m/s | cutoff max(260 Hz, 2.2 kHz / (1 + d/6)): high pitches fade within metres |
| Moon | **no** | — | — | — |
| Space | **no** | — | — | — |

* **`propagate(medium, d, pressure)`.** 1/d spreading × the medium's level × source-air density, plus the low-pass cutoff above. Returns `audible: false` in vacuum.
* **`canHear(medium, path)`.** Paths are `external` (needs a medium), `contact` (suit or structure) and `radio`. Contact and radio work anywhere.
* **`mediumAt(body, altitude)`.** The atmosphere thins with its scale height. Earth becomes "space" above the point where pressure is negligible. The Moon is always vacuum.
* Unit tests in `src/audio/acoustics.test.ts` (5) pin these rules down.

## 4. Architecture: one engine

```
CosmicAudioEngine (the ONE AudioContext; settings; autoplay unlock; master gain)
 ├─ bus: ambience    ← planetaryAudio wind, dust
 ├─ bus: mechanical  ← planetaryAudio engine, airflow, THEIA motor, wheel grains, instruments
 ├─ bus: mission     ← MissionAudio replay cues (gated by propagate), radio tones, suit
 ├─ bus: cinematic   ← optional generative music (off unless started), UI clicks
 └─ narration        → speechSynthesis volume = master × narration (0 when muted); ducks ambience / cinematic
```

* **`planetaryAudio`** (`src/audio/planetaryAudio.ts`) is the environment, vehicle, suit and radio layer manager.
  * A view **claims** it while active (`'relive' | 'mars-surface' | 'moon-surface'`) and describes the listener every frame (`SceneAudio`: medium, wind, dust, vehicle, thrusters, airflow, suit, paused).
  * Layers are persistent nodes; there is no per-frame node creation. Grains and one-shots are short-lived nodes.
  * On release or pause, every layer ramps to 0, so nothing continues after its event.
* **Relive** (`relive/scene/ReliveScene.tsx` `sceneAudio`). Every frame:
  * the medium comes from the camera's body and altitude;
  * thrusters come from the objects, with distance and source air density;
  * airflow ∝ density × (speed / 700–900 m/s)²;
  * wind is 5 m/s on the launch pad, and on Mars 4 + 18 × dust.
  * Then `missionAudio.setContext(...)`, so cues are physically gated.
* **Mars surface** (`mars/marsAudio.ts`), from the Unity pose at 10 Hz:
  * THEIA speed, turn rate from the heading, roughness from the tilt per metre, and pan from the camera bearing;
  * the carrier's thrusters during arrival and departure;
  * the simulated weather;
  * instrument sounds when a part is inspected (camera, arm, drill).
* **Moon surface** (`surface/SurfaceScene.tsx`): medium `moon`; the suit (fan + breathing) only while Neil is out; the lander's thrusters are passed with pressure 0, so they stay silent outside.

## 5. Sound inventory and classification

| Sound | Where | Path | Classification | Basis |
|---|---|---|---|---|
| Wind (Earth) | launch pad | external | physically informed synthesis | broadband noise, gusts |
| Wind (Mars) | Mars surface, Mars replay | external | **physically informed reconstruction** | low-passed, −20 dB, low-frequency dominant (Perseverance / Maurice 2022). Not the recording. |
| Dust (grains) | Mars storm | external | illustrative reconstruction | grains carried by storm-strength wind |
| Rocket and engine roar | launches, carrier, lander | external | illustrative | propagated through the medium; silent in vacuum |
| Entry and ascent airflow | Earth or Mars atmosphere | external | illustrative | only with air around the vehicle |
| THEIA motors | Mars | external | illustrative, conceptual vehicle | two detuned saw oscillators tracking speed and turn |
| THEIA wheels | Mars | external | illustrative | "clanky, squeaky" character of the Perseverance driving recording; not copied |
| Instruments (camera, arm, drill) | Mars inspection | external | illustrative | short mechanism one-shots, distance-filtered |
| Airbag inflation, bounce, retro rockets, retraction, petals, egress | Opportunity replay | external (Mars air) | illustrative, **matched to the MER airbag architecture** | no sky-crane sound exists for MER |
| Pyro, staging, ignition, chute, splash, sonic | replays | external | illustrative | gated by `propagate` (silent in vacuum) |
| Radio tones (beep; 2525 / 2475 Hz pair) | replays, events | radio | illustrative reconstruction | radio needs no medium |
| Suit fan, breathing | Moon | contact | illustrative reconstruction | inside Neil's suit |
| Generative music | optional, cinematic bus | — | original composition | **off unless the user starts it** |
| Narration | stories | — | browser text-to-speech (synthetic voice, labelled as such) | |

**Licensing.** No third-party audio assets are included. If the user permits downloads, these public-domain NASA
recordings could replace reconstructions, each credited as such:
* Perseverance SuperCam wind and driving recordings (Mars wind, THEIA's reference);
* Ingenuity flight audio (rotor reference);
* Apollo air-to-ground radio (radio path).

## 6. Settings (`ui/AudioPlayer.tsx`, persisted in `localStorage abnf.audio.v1`)

* A **master switch**, obeyed by every sound including narration.
* A master volume plus **five categories**: Environment, Vehicles & equipment, Mission, Narration, Cinematic.
  * The four sound categories are buses; narration is the speech volume.
* An autoplay notice ("starts after your first click"). The first pointer or key press anywhere unlocks the context.
* "Where you are": the current medium's note (vacuum, thin air, and so on).
* The old `cosmic_audio_vol` and `cosmic_audio_mute` keys are migrated.
* The Relive sound button is the master switch, and its slider is the Mission category, so there are not two switches.

## 7. Mars weather (dust storm)

* **`useMarsWeather`:** calm (dust 0.05, wind 3 m/s) or storm (dust 1, wind 22 m/s). It is a simulated event, labelled as such.
  * It ramps: a storm builds over about 25 s and clears over about 20 s.
  * The **pause menu** has "🌪 Simulate a dust storm" / "End the simulated dust storm". A chip shows while a storm is active.
* **Unity (`MarsPrototype.Weather.cs`):** `SetWeather` scales the dust particles (count, size, alpha, wind velocity) and raises the optical depth (`TauNow = τ + 2.5 × dust`). This dims and reddens the Sun through the existing `ApplySun`, and closes the fog (down to 1.2 km). The scene reports back with `weather`.
* **Audio:** Mars wind rises with the storm (still −20 dB and low-passed) and dust grains are added.

## 8. Synchronisation and rules

* Replay cues fire on event crossings only, never on scrubs.
* Continuous layers follow the frame, so when an engine stops in the replay its roar stops.
* On pause, a release, or leaving a view, all layers ramp to 0 within about 0.25 s.
* Narration ducks ambience and cinematic to 35 % (mechanical to 67 %) and restores them afterwards.
* There is no music by default.

## 9. Results

### Fixes found by the browser tests
* **Inaudible launches (D1).** Source power was a small multiplier on a 1/d law referenced to 1 m, so a Saturn V seen from about 700 m played at −41 dB, and the MER airbag cue at 0.005. Each source's power is now the distance at which it reaches full scale under 1/d spreading. The values are illustrative:
  * launch vehicle 1.5 km;
  * staging 800 m;
  * MER retro rockets 100–300 m;
  * airbags and bounces 150 m;
  * the conceptual carrier 60 m;
  * egress 30 m.

  Result: at liftoff, engine level 0.9 (was 0.0085); airbag in Martian air 0.20 (was 0.005). The vacuum and the Mars −20 dB are unchanged.
* **Sound settings unreachable on the surfaces (I0).** The app's top bar, where the Sound panel lives, is hidden on the Moon and Mars surfaces. The same `AudioPlayer` (one control, not a second system) is now in the surface headers (Moon, Mars sites, Victoria), shown as an icon only.

### `scripts/e2e/planetary_audio_check.py`: 22/22 PASS (final run)

| Test | Result | Measured |
|---|---|---|
| A1 no sound before a gesture; the first click starts the context | PASS | `none` → `running` |
| A2 one context, four buses | PASS | ambience, mechanical, mission, cinematic |
| B1 volumes saved and restored after a reload | PASS | ambience 0.3, master 0.55 |
| B2 restored volumes applied on the graph | PASS | bus 0.3, master gain 0.55 |
| C1 master switch silences everything | PASS | master gain 0, narration volume 0 |
| C2 switching back on restores the volume | PASS | 0.55 |
| D1 Apollo 11 liftoff heard through air | PASS | engine 0.9, wind 0.08 (pad) |
| D2 in space: no engine, airflow or wind | PASS | all 0 |
| E1 MER cues: airbag, retro, retract, petals, egress; no sky crane | PASS | |
| E2 airbag cue audible in Martian air | PASS | gain 0.20, medium `mars` |
| F0 Unity Victoria scene ready | PASS | |
| F1 THEIA driving: motor and wheel grains | PASS | motor 0.089, 22 grains in 3 s |
| F2 THEIA stops, motor stops | PASS | motor 0 |
| G1 storm raises wind and dust audio | PASS | wind 0.10 → 0.44, dust 0 → 0.03 (Mars −20 dB) |
| G2 storm applied in Unity | PASS | dust 0.89, τ 3.13, fog end 9.6 km (still building; 1.2 km at full storm) |
| G3 "Simulated dust storm" chip | PASS | |
| I0 Sound settings reachable on the Mars surface | PASS | |
| I1 muting there silences the soundscape | PASS | master 0 |
| I2 no frame-time cost (median p50, sound on vs muted, alternated) | PASS | on 21 / 19 / 21 ms, muted 20 / 30 ms: run-to-run noise in headless Chrome exceeds any audio cost |
| H1 narration ducks ambience; speech uses the narration volume | PASS | duck 0.35; utterance volume 0.55 = master × narration |
| H2 stopping the narrator restores the ambience | PASS | duck 1 |
| Z1 no console errors | PASS | |

Earlier runs of this script failed for reasons in the test itself, all fixed:
* reading volumes before their 0.25 s ramps finished;
* a click that closed the home overlay holding the Relive cards;
* the lazy-loaded `__narrator` and `__missionAudio`;
* an edit made during a run, whose hot reload reset the weather store.

The two real defects above came out of those runs.

### Moon audio
`moon_reconstruction_check.py` H1 PASS: medium `moon`; wind, dust and engine 0; suit 0.05, breath 0.02 (see `09-MOON-RECONSTRUCTION.md`).

### Unit tests
`vitest`: **311/311** (34 files), including `src/audio/acoustics.test.ts` (5: vacuum, Mars −20 dB, CO₂ high-frequency loss, distance and pressure, medium by body and altitude) and `audio.test.ts` (7).

### Regression (both tasks)
All scripts were run in Chrome (GPU) against the dev server. Final results:

| Check | Result |
|---|---|
| `planetary_audio_check.py` | **22/22 PASS** |
| `moon_reconstruction_check.py` | **24/24 PASS** |
| `mars_exploration_check.py` | **48/48 PASS** |
| `m4_sites_check.py` | **119/119 PASS** |
| `opportunity_storyboard_check.py` | **39/39 PASS** |
| `expedition_check.py` | **25/25 PASS** |
| `relive_check.py` (Apollo 11, Opportunity) | **PASS**, 0 console errors |
| `abandoned_journey_check.py` | **44/44 PASS** |
| `moon_sites_check.py` | **42/42 PASS** |
| `surface_exploration_check.py` | **35/35 PASS** (after test updates, below) |
| `surface_layout_check.py` (7 viewports) | **78/78 PASS** (after test updates, below) |
| `vitest` | **311/311** |
| `tsc --noEmit` | clean |
| `npm run build` | succeeded (only the existing chunk-size warning for `vendor-three`) |

**Defect found by the regressions and fixed.** When two objects were discovered at once, the discovery card showed the newer one while hiding the prompt of the nearest one, which is what **E** acts on (surface D2). Now:
* the card replaces the prompt only when it is about the nearest object;
* otherwise it sits above that object's prompt, and its button drops the E hint.

**Test scripts updated because they predated committed behaviour, not because of regressions:**
* `surface_layout_check`:
  * the homepage button "EXPLORE FREELY" is now `home-explore-solar`;
  * the inspector has 6 tabs since `10052b3` (Science), not 5.
* `surface_exploration_check`:
  * since the committed M3 expeditions, "Return to orbit" lifts off and flies the return before reaching the orbital view, instead of jumping back within 1.5 s (R3 now waits for that);
  * Travel Mode lives in the More menu (R4);
  * the discovery card replaced the banner (D2).

**Earlier failing runs** were caused by source edits made while a run was in progress (Vite's hot reload remounted the views): `moon_sites_check` `debug.terrain`, and the audio G checks. Both passed on clean reruns.


## 10. Files

* **Created:**
  * `src/audio/acoustics.ts`, `src/audio/acoustics.test.ts`, `src/audio/planetaryAudio.ts`
  * `src/ui/audioSettings.css`
  * `src/mars/marsAudio.ts`
  * `unity/.../Runtime/Mars/MarsPrototype.Weather.cs`
  * `scripts/e2e/planetary_audio_check.py`
* **Modified:**
  * `src/audio/CosmicAudioEngine.ts`: buses, settings, persistence, unlock, ducking, probe.
  * `src/relive/audio.ts`: shared engine, propagation-gated cues, source power as full-scale distance.
  * `src/relive/types.ts`: cues.
  * `src/relive/scripts/opportunity.ts`: MER cues.
  * `src/relive/scene/ReliveScene.tsx`: `sceneAudio`.
  * `src/relive/ReliveMission.tsx`: one switch.
  * `src/surface/narrator.ts`: volume, mute, ducking.
  * `src/ui/AudioPlayer.tsx`
  * `src/mars/MarsSiteExperience.tsx`, `src/mars/MarsExperience.tsx`: soundscape, instruments, storm, and the Sound control in the surface header.
  * `src/mars/marsBridge.ts`: weather report.
  * `src/mars/marsNav.css`
  * `src/surface/SurfaceScene.tsx`: Moon.
  * `src/surface/SurfaceExperience.tsx`: the Sound control in the Moon surface header.
  * `unity/.../MarsPrototype.cs`: `TauNow`, weather fog.
* **Unity WebGL build:** rebuilt with `SetWeather` (Succeeded, 100,757,143 bytes). The previous build is backed up in the session scratchpad.

## 11. Limitations

* Every sound is synthesised. These are reconstructions, not recordings; with permission, NASA recordings could replace some of them (§5).
* The Mars high-frequency curve is illustrative. It follows the published trend (strong loss above about 2 kHz, growing with distance) but is not a fitted absorption model. The two-speed dispersion is documented but not rendered: it would need a split-band delay, which is inaudible at the in-app distances.
* Spatialisation is stereo panning plus distance filtering, not HRTF.
* Headless test browsers have no speech voices, so narration was verified through the volume handed to the speech engine, not by listening.
