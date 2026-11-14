# UI/UX and visual-quality overhaul

Evidence is in `docs/transformation/ui-overhaul/`:
* `before/`: screenshots of every state below, captured before any change;
* `after/`: the same states after the changes;
* `audit.json`: the rendered-DOM measurements.

The capture and measurement script is `scripts/e2e/ui_audit.py`. It visits about 20 screens and states at six viewports:
* 1920×1080 and 1440×900 (desktop);
* 1366×768 (laptop);
* 768×1024 (tablet);
* 390×844 and 844×390 (phone portrait and landscape).

For each one it measures, in the **rendered** page:
* horizontal overflow;
* overlapping controls and text;
* controls covered by unrelated elements;
* clipped text;
* targets under 24 px;
* unlabelled controls;
* text under 11 px;
* console errors.

A note on the brief's "attached screenshot": no image arrived with the message, so the first audit pass is the "before".

## 1. Issues found and their root causes

| # | Screen | Issue (seen in the browser) | Root cause |
|---|---|---|---|
| 1 | Homepage | Neptune's and Uranus's orbits crossed the hero panel and every mission card; planets showed through the translucent cards | The homepage sits over the live explorer camera, which ends the opening ~50 AU from the Sun **centred in the window**: the Sun was behind the hero, and the 30 AU orbits spanned the whole screen. The cards were 84 % opaque. |
| 2 | Homepage | The Solar System read as a speck; the outer orbits dominated | The same framing at a 55° field of view: the inner system covered a few dozen pixels |
| 3 | Homepage | The last mission card was cut at the window edge (Viking 1); the actions were misaligned between cards (Record wrapped to a second row on two cards) | `grid-auto-columns: minmax(230px, 1fr)` in a horizontal scroller gives fractional cards; three buttons did not fit one row |
| 4 | Homepage | Two accents for one action ("Relive" was a blue-violet gradient on the cards and gold in the hero); heavy uppercase title; unequal tiles (four tiles plus one full-width tile); five secondary links of equal weight | No shared tokens: each component chose its own colours and sizes |
| 5 | Homepage, laptop 1366×768 | The card actions fell below the fold | Hero and strip heights exceeded short windows |
| 6 | Homepage, cards | Clamped text showed an ellipsis on line 2 and then drew line 3 anyway | `-webkit-line-clamp` on a flex-grown paragraph: the box was taller than the clamp |
| 7 | Solar System | Asteroids (Hygiea, Vesta) were labelled at the overview while Earth and Mars were not | Small bodies fell under the label rule's `default` case (always visible), so they took the free label slots |
| 8 | Solar System | Nine controls in the bottom dock, plus the frame and scale shown twice (breadcrumb pills and the readout) | Every setting added inline over time |
| 9 | Solar System, phone | The object list opened over the whole screen and the selection chip collided with its header | `leftOpen: true` on every viewport |
| 10 | Relive | Event ticks overlapped the phase names on the timeline; ticks were 3×8 px targets | A 26 px bar holding ticks at 3–12 px and labels anchored 3 px from the bottom |
| 11 | Relive intro | The Saturn V showed through the intro card; "Begin" (the only action) looked secondary | Translucent glass card; the button used a secondary style |
| 12 | Mars site picker | Every card had a heavy gold border; "Land ▾" suggested a dropdown | Styling for "available" applied to every card (all are available); a misleading glyph |
| 13 | Mars / Moon surface | The data-source line was cut in the middle of a third line; 10 px text | `-webkit-line-clamp: 2` with 4 px of vertical padding let half of line 3 show |
| 14 | Menus and popovers | A blur pass for surfaces that are opaque anyway | `backdrop-filter` on opaque panels |
| 15 | Small targets | The search clear button was 20×20 px; the card "Record" link was 39×23 px | No minimum target size |

No horizontal page overflow and no console errors were found in any state, before or after.

**Audit false positives.** The first audit reported many overlaps in the dialogs; these came from the page behind an open modal and from content inside closed `<details>` rows. The audit was corrected to measure only the topmost dialog, to skip closed `<details>`, and to treat wrapping `<label>` elements as labels. The before and after numbers below use the corrected audit.

## 2. Design system (`ui/styles.css`, "Design system" section, placed last)

* **Spacing:** `--s-1…--s-12` (4, 8, 12, 16, 20, 24, 32, 48 px).
* **Type:** `--fs-xs` 11.5 / `--fs-sm` 13 / `--fs-base` 14 / `--fs-md` 16 / `--fs-lg` 20 / `--fs-xl` 28. The homepage title uses a clamp up to 40 px.
* **Surfaces:** `--surface-1/2/3`, at 90–95 % opacity, so text over the live scene stays readable. Menus and popovers are fully opaque.
* **Lines:** `--line`, `--line-hi`, `--line-strong`.
* **Radii:** 8 / 12 / 16 px.
* **Two accents with fixed roles:**
  * **cyan** for focus and selection;
  * **amber** (`--accent`) only for the primary action: `.btn.primary`, the "Begin" and "Relive …" starters (`.exp-start-btn`), and the primary homepage tile.
* **No gradients on controls.** Glow was removed from the primary and "on" buttons.
* **Muted text** is lightened to `#93a6c8` for small text on the surfaces.
* **Focus rings:** a visible 2 px cyan ring on buttons, tiles, links, tabs and menu items.

## 3. Changes

### Homepage (`ui/Home.tsx`, `ui/home.css`)
* **Layered composition.** Deep space and stars, then the planets, framed into the open area, then opaque content surfaces, then the navigation.
* **`HomeFraming`** (`scene/Scene.tsx`):
  * While the homepage shows, the projection centre moves into the space right of the hero and above the cards (`camera.setViewOffset`). The field of view narrows from 55° to 32°, so the planets read.
  * Both ease back when the user leaves.
  * On narrow screens the system sits between the hero and the cards.
  * The camera itself, navigation, travel and the opening are untouched.
  * Orbit lines are dimmed by 55 % on the homepage only.
* **Hero.**
  * Title case instead of heavy uppercase.
  * Four **equal** tiles: Moon, Mars, Relive (the primary, in amber) and the Solar System.
  * One quiet row of secondary links: the catalogue, the conceptual flights to the Moon and Mars, and the opening replay.
  * On short windows: no lede, a one-line title, and compact tiles.
* **Mission strip.**
  * A whole number of cards per row at every width (6 / 5 / 4 / 3 / 1.15 columns).
  * Scroll-snap, plus ‹ › page buttons that disable at the ends.
  * Equal-height cards, with actions pinned to one row at the bottom.
  * "Record" moved to the card header.
  * A 96 % opaque surface.
* **Every test id and action is kept** (`home-explore-solar`, `open-sites-*`, `home-relive`, `home-missions`, `start-expedition-*`, `home-replay-opening`, `home-card-*`, `relive-*`, `home-land-*`).

### Solar System explorer
* **Labels (`ui/Labels.tsx`).** Asteroids and dwarf planets are labelled only within about 12 AU, or when selected.
* **Dock (`ui/App.tsx`).**
  * Date, Free flight, Orbits and Labels stay inline.
  * Camera speed, flight time, Reduce motion, Quality and Diagnostics moved into a "⚙ Settings" popover, which closes on an outside click or Escape. Nothing was removed.
* **Breadcrumbs (`ui/ScaleBreadcrumbs.tsx`).** The duplicate frame and scale pills were removed; the readout above the dock shows them once.
* **Phones.** The object list starts closed (the "☰ Objects" button reopens it).

### Relive
* The timeline bar is 32 px, with ticks in the top band and phase names in the bottom band, so they no longer overlap.
* Each 3 px tick has an invisible 13×16 px hit area.
* The intro card is opaque (97 %, no blur), and "Begin" is the primary action.

### Dialogs and pickers
* **Mission dialog.** "Relive Apollo 11" and "Relive Opportunity" use the primary style.
* **Site picker.**
  * Neutral card borders, with hover and focus states.
  * "Descend →" and "Land here →" replace the misleading "▾".
  * The "Available" badge is kept: it separates the built sites from the catalogued-only list below.

### Moon and Mars surfaces
* The data-source line is one readable 11 px line that opens in full on hover or keyboard focus (`tabIndex=0`). Nothing is cut mid-line.
* The Sound control is in the surface headers (from the audio task).

### Unity integration
* Inspected at desktop. Canvas scaling, the HUD overlays, the loading transition and input are correct; the only defect found was #13, fixed on the web side.
* **Unity was not changed in this task.**

## 4. Results

### Audit, before and after (desktop, corrected audit)

| State | Before | After |
|---|---|---|
| Homepage | cards clipped; orbits through the content (screenshot) | whole cards; system framed (screenshot); 0 overlaps, 0 covered |
| Homepage, laptop | actions below the fold | all actions visible |
| Missions dialogs (Relive, Explore, Catalogue, Discovered, Record) | 0–7 small, 0 overlaps | unchanged structure; primary actions styled |
| Solar System | 8 small, 2 overlaps | 5 small, 0 overlaps |
| Solar System, phone | panel over the view, 14 overlaps | 0 overlaps |
| Horizontal overflow | none | none |
| Console errors | 0 | 0 |

### What the remaining flags are
* **Relive event ticks** (`small` 92, `covered` 28–78) are intentionally dense: 90 dated events on one bar. Each has a 13×16 px hit area, and every event is also listed in Events and in the phase chips.
* **Inline source links** ("[NSSDCA]", "[NASA]") are inline text, which is exempt from the 24 px target rule.
* **The search dropdown** over the hero is an intended popup.

### Regression
Run after the UI changes (Chrome with GPU, dev server):

| Check | Result |
|---|---|
| `abandoned_journey_check` (homepage → missions → surfaces) | **44/44** |
| `expedition_check` | **25/25** |
| `surface_layout_check` (7 viewports) | **78/78** |
| `surface_exploration_check` | **35/35** |
| `moon_sites_check` | **42/42** |
| `moon_reconstruction_check` | **24/24** |
| `opportunity_storyboard_check` | **39/39** |
| `planetary_audio_check` | **22/22** |
| `m4_sites_check` | **119/119** |
| `mars_exploration_check` | **48/48** |
| `relive_check` | all functional checks pass (intro, cards, info panel, end, hand-off, close, snapshot, resume, 0 console errors), but its **frame-rate gate failed: 30.3 fps vs 40** on both missions |
| `vitest` / `tsc` / `npm run build` | 311/311, clean, succeeded |

**On the Relive frame-rate gate.** At the time of those runs, a blank page in the same headless Chrome measured only **24.9 fps** of `requestAnimationFrame`, so the machine was throttling frame scheduling. Earlier the same day `relive_check` measured 60.3 fps. **Re-verified:** in the final regression batch (after the UI and Mars changes), `relive_check` **passed, at 60.3 fps on both missions**.

## 5. Limitations and further work (not done here)

* **Not a redesign of every screen.** The Mission dialogs, the discovery catalogue, the inspector and the Relive HUD received token-level consistency (buttons, surfaces, focus, primary action), not new layouts. They were inspected and found structurally sound.
* **Inner planets are unlabelled at the overview.** Their labels still collide with the Sun's at 50 AU, which is a limit of scale. They appear when zooming in.
* **Not changed:**
  * planet textures and the Sun's rendering (inspected; no defect found at the homepage framing);
  * the Moon and Mars terrain (covered by tasks 07 and 09);
  * Unity's internal UI.
* **Not tested:**
  * browser zoom at 200 %;
  * keyboard-only walkthroughs beyond focus-ring visibility (focus states are styled and the menus keep their keyboard handling, but no screen-reader session was run).
* **Mobile:** the explorer dock wraps its ⚙ button to a second row at 390 px.
