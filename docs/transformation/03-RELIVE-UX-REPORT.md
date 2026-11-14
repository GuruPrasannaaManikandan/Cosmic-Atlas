# Relive Mission and exploration UX reconstruction

Source recording: `C:\Users\srikr\Videos\Captures\COSMIC ATLAS - Google Chrome 2026-11-11 22-52-20.mp4` (306.5 s,
2304×1440, 26.3 fps). It was reviewed as 77 frames, one every 4 s, in contact sheets. The supplied screenshot was
not attached and could not be found on disk, so the audit uses the recording and the live app. The recording shows
the original Cosmic Atlas build. The player UI it shows was identical in this copy before this work.

All files live in this copy only. Nothing was committed or pushed.

## 1. Timestamped defect report (Opportunity recording)

| Time | Stage | Defect | Kind | Fixed by |
|---|---|---|---|---|
| 0:00–3:40 (every event) | all | The event card, 560×~280 px, sits in the **lower centre over the vehicle**. It shows TIME, WHERE, VEHICLE, RECORD with a **LOW / MEDIUM / HIGH CONFIDENCE** badge, HOW TIMED and SHOWN AS. | UI | §2 story card |
| 0:00–3:40 | all | A "TELEMETRY — **No published value for this moment**" box is shown almost the whole time. | UI | §2 values only when published |
| 0:00–3:40 | all | The toolbar has two rows (112 px) and the timeline three rows (128 px): 27% of the height at 1600×900. | UI | §2 layout |
| 0:16–0:20 | ascent | The Delta II is small in the frame during boost. | 3-D framing | unchanged (chase from 160 m shows the plume trail) |
| 0:36–0:40 | fairing jettison | The fairing halves are **a few pixels** (framed from 90 m). | 3-D framing | new 24 m side shot |
| 0:44–0:52 | parking orbit | The orbit starts over the night side, so the frame is **almost black**. | 3-D framing | `lit` wide shot from the Sun's side |
| 1:04 | spacecraft separation | **The frame is empty**: no vehicle at all (0 triangles rendered). | 3-D bug | director fix (§3) |
| 1:12–1:20 | cruise | A wide AU-scale view; the spacecraft is a marker. | acceptable | unchanged (it shows the trajectory) |
| 1:24–1:28 | approach | The Sun disc and Earth fill the frame; **Mars and the spacecraft are not visible**. | 3-D framing | chase shot of the spacecraft |
| 2:00–2:08 | lander separation | The card covers the lander, and the backshell is a dot (seen from the ground 7 km below). | UI + framing | corner card, side shot |
| 2:44–2:48 | petals open | The scene is **black**: the surface phase runs at about 15 h/s, so night falls and **day and night flash** every ~1.6 s. | 3-D lighting | presentation light (§3) |
| 2:52–2:56 | egress | The card covers the middle, where the rover drives off. | UI | corner card |
| 3:00–3:40 | surface years | The orbital overview is fine; the card covers Mars. | UI | corner card |
| 3:44 | ending | A large modal with a technical "final status" table. | UI | plain ending + "What it left behind"; record behind "How do we know?" |
| 4:24–5:04 | Mars Victoria crater (Unity) | The arrival card is bottom-centre, below the landing carrier, with long technical notes (landing-spot statistics). | UI | compact corner card; details moved to a tooltip |
| 4:28–4:44 | carrier descent | The edge of the terrain tile shows as a dark void beyond the DTM. | Unity content | **not changed**: Unity is out of scope for edits (protected). Recorded as debt. |

## 2. What changed (all missions, all expeditions)

### Shared mission player (`relive/ReliveMission.tsx`, `relive.css`)
* **Toolbar is one row (49 px):** mission · phase, mission clock, sound, explanations (💬), **Cinematic**, **Events**, **How do we know?**, settings ⚙ (quality, FPS, volume, free look, key list) and Return.
* **Bottom bar is two rows (82 px):** restart, previous, play/pause, next, speed and the scrolling phase jumps in one row, with the scrubbable timeline (phase labels, event ticks) under it. Every timeline function is kept. Ticks and the event list now use plain titles.
* **Chrome:** 131 px of 900 (15%), down from 240 px (27%). Tablet 11%, phone 15%.
* **Story card** (`relive/story.ts`): a plain title, one or two sentences, and "This step is called *<technical term>*" when the term matters. **All 160 events** of Apollo 11 (90), Opportunity (48) and the four conceptual expedition flights (22) were rewritten, each **only from that event's own sourced text**. A self-review removed claims that weren't in the text. Events without a line fall back to their own title and first sentence. Future missions are covered.
* **Card placement:** the scene now reports the subject's on-screen box (`live.subjectRect` and `live.subjectScreen`). The card waits for the camera to settle (0.8 s) and appears in the place that covers the vehicle least. It is re-checked as the camera moves and moves **only** if it has come to cover the vehicle. If every place would cover it (a parachute stack filling a portrait phone), the card collapses to a tappable title. It fades after 10 s, and the 💬 button (`E`) hides explanations.
* **How do we know?** (testid `relive-info-panel`), from the toolbar or the card: this event's sourced text with citations, a plain statement of how its time is known (for example "NASA did not publish an exact time for this event…"), the statement that the 3-D scene is a reconstruction and not NASA footage and the sound is recreated, then the **full record** (time, precision, vehicle, place, classification · confidence, how timed, shown as), how the replay is built, what is drawn without a source, and every source. **No data was removed;** confidence labels moved out of the default view.
* **Values (telemetry):** shown **only when a published value covers the moment**, with plain labels ("Height above the ground 7,520 m"). Values between published points are marked "about"; the box is tagged *historical*, or *simulated* for expeditions. The empty box is gone.
* **Cinematic mode** (`H`): all chrome fades away and the pointer hides. The story becomes a one-line subtitle, placed top or bottom away from the vehicle. Moving the pointer brings the controls back for 2.5 s; `Esc` leaves cinematic mode, not the replay. Audio and event sequencing keep running.
* **Ending:** a plain account of what happened and **what it left behind** (`CONCLUSIONS` in `story.ts`, from each script's sourced conclusion), with the sourced record and final-status table under "How do we know?".
* **Lighter blur** on the player's panels (8 px instead of 18 px plus saturation).

### 3-D scene fixes (`relive/scene/*`, `relive/scripts/opportunity.ts`)
* **Empty separation and cruise frames (bug):** the frame's focus point drifts from the hardware far from Earth (109 m at despin, 414 m at separation, 1,008 m in cruise). The director framed only parts within 400 m, so it aimed at nothing. It now frames from the nearest visible part. This is general, so it applies to every mission.
* **Mars-surface night and fast-forward:** while a Mars surface phase runs faster than 30 min/s, or the Sun is low, the scene is lit from the Sun's **real compass direction** raised to 35°. The hardware stays visible instead of going black or flashing. Disclosed under "How do we know? › Drawn without a source". The Earth night launch is unchanged (it stays a night launch, lit by its engines).
* **Opportunity shots:** fairing at 24 m, the parking orbit seen from the sunlit side (new `lit` shot option), approach as a chase of the spacecraft, and lander-on-bridle as a side view. No event, time or source changed.

### Moon and Mars exploration
* **`discovery/plain.ts`:** a plain one-to-two-sentence line for **every catalogued object (33) and every instrument or mechanism (~110)**, each reworded from that record's own description. There are no new facts. It is enforced by `discovery/plain.test.ts`, which fails if any object or instrument lacks a line.
* **Component record** (shared by the Moon and all eight Mars sites): the plain line first; the full sourced record (description, where, how it works, measures, specs, findings, 3-D placement, sources) sits under **"How do we know? · full record and sources"**. Discovery tracking is unchanged.
* **Moon record panel:** the plain line above the tabs; "Overview" is renamed **Record** (sources and verification badges are still there).
* **Mars inspector:** the **About** tab starts with the plain line and an "🔍 Inspect its instruments (N)" button; the mission record and model and position notes are under "How do we know?". The **Instruments** tab is still the second tab, which the Mars test relies on.
* **Approach prompts** ("E Inspect …") on the Moon, Victoria crater and the seven M4 sites now include the plain line, for example *"A panel of special glass cubes. Scientists on Earth bounce laser light off it to measure the distance to the Moon."*
* **THEIA arrival and departure cards:** a compact bottom-left corner card that keeps the carrier and ramp clear, with one plain line, "THEIA and its carrier are imagined vehicles, not NASA hardware." The landing-spot statistics and timing notes are tooltips.
* All controls, landing, ascent and return sequences, minimaps, coordinates, Unity scenes and data are unchanged. No Unity file was edited.

## 3. Performance (measured, Opportunity, this machine, headless Chrome on the GPU)

Display-matched run: 1536×960 CSS px at 1.5× pixel ratio (2304×1440 device px, as in the recording), vsync on.

| Profile | Mean FPS over 10 events | Mean frame | p95 | p99 | Draw calls | Triangles (max) | JS heap |
|---|---|---|---|---|---|---|---|
| Ultra | 60.0 | 16.7 ms | 18.7–19.1 ms | 19.3–20.8 ms | 4–59 | 319,696 | 73–88 MB |
| High | 60.0 | 16.7 ms | 18.3–19.4 ms | 18.8–20.0 ms | 4–59 | 269,244 | 70–93 MB |
| Balanced | 60.0 | 16.7 ms | 18.3–19.0 ms | 19.1–20.7 ms | 4–59 | 269,244 | 68–86 MB |

* The scene's own per-frame CPU work (flight frame and camera director) is **0.07–0.28 ms**.
* **Uncapped** (vsync off, Ultra, 2× pixel ratio, 1920×1080 = 3840×2160 px): the p95 frame is **1.0–7.6 ms**, so the GPU has wide headroom. The averages there are dominated by **rare stalls of up to 1.5 s right after a seek** across environments (likely first use of a shader or texture). This is a real, separate issue, listed as debt.
* **The 34 FPS** in your screenshot was not reproduced: every profile holds 60 Hz here at your display resolution. The likely contributors are the screen recorder (encoding 2304×1440 alongside rendering) and the old layout's large frosted-glass areas, which re-blur the moving scene every frame. Glass area is now roughly half and the player's blur is lighter. I did **not** measure the blur effect in isolation (the A/B run hung), so no improvement figure is claimed.
* GPU frame time, texture memory and render-target memory were not available from the browser APIs used, so they were not measured.

## 4. Verification

| Check | Result |
|---|---|
| `tsc --noEmit` | clean |
| `vitest` | **31 files, 291 tests pass** (re-run after the last change), including the new `plain.test.ts` (every object, instrument and Relive event has plain wording; titles and texts are short; no "confidence" or "time not published" wording on default cards) |
| `npm run build` | passes. `index.js` 517.21 kB (unchanged); `ReliveMission` chunk 123.9 kB (was 94.5 kB: the 160 story lines; lazy-loaded) |
| `scripts/e2e/relive_ux_check.py` (new, real Chrome) | **16/16:** card never over the vehicle (12 Opportunity events); chrome under 18%; no internal vocabulary on the card; no empty values box; values shown when published; How do we know? holds the full record and sources; explanations toggle; cinematic hides chrome and keeps playing; pointer reveals; Esc leaves cinematic only; ending shows what was left behind; Apollo 11 plain cards; tablet and phone with no overflow, chrome 11% / 15%; Moon reflector plain line; 0 console errors |
| Before / after captures | `docs/transformation/ux/before/`, `after/`, `compare/` (18 side-by-side pairs), `check/` |
| Full regression suites | see §5 |

Not done: a new full-length screen recording. Video capture of the desktop isn't available from this session; the per-event before/after captures and contact sheets stand in for it.

## 5. Regression suites after the rework

Run against the copy (http://localhost:5174) in real Chrome with the GPU, after all changes:

| Suite | Result |
|---|---|
| `relive_check.py` (Apollo 11 and Opportunity: intro, playback, 22 and 15 seek points, card after Next, How do we know? panel, ending and hand-off, close, snapshot restored, resume offered) | **PASS**, 60.3 fps, 0 console errors. The first run failed `cardAfterNext`: the card waited 0.8 s to settle, and the test expects it within 0.5 s of pressing Next while paused. Fixed in the app: while paused the card now shows after 0.3 s (the camera cuts straight to the shot); during playback it keeps 0.8 s. |
| `moon_sites_check.py` | **PASS 42/42** (it now starts from the new homepage entry instead of the removed "EXPLORE FREELY" button) |
| `m4_sites_check.py` (seven Mars sites in the Unity player, plus Victoria) | **PASS 119/119**, including landing, THEIA deployment, inspection and Return to orbit at every site, with no Unity errors |
| `expedition_check.py` (conceptual flights to and from the Moon and Mars) | **PASS 25/25** |
| `abandoned_journey_check.py` (the full Moon and Mars journey) | **PASS 43/43**, 0 console errors |
| `relive_ux_check.py` (this rework) | **PASS 16/16** |

## 6. Remaining debt

* Unity: the terrain-tile edge shows as a dark void during the THEIA carrier descent at Victoria crater. It needs a horizon or skirt in the Unity scene, which this pass deliberately did not edit.
* Stalls of up to about 1.5 s on the first visit to an environment after a seek (shader or texture warm-up).
* Opportunity's cruise frame (L+01:29) is in Earth's shadow and dark. That is physically right, but a visitor sees very little; a lit-side shot could follow.
* Expedition story lines are plain but short; the expeditions have no "How do we know?" record beyond the conceptual notice, by design.
