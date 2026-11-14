# Juno: research and provenance

Read from NASA and NASA/JPL pages on **2026-11-13**. The source ids are listed in [`../shared/nasa-data-sources.md`](../shared/nasa-data-sources.md).

## 1. Mission objectives
* "Juno's principal goal is to understand the origin and evolution of Jupiter": its interior, atmosphere, magnetic field and moons [juno-mission].
* It is a New Frontiers mission flying a highly elliptical polar orbit, with perijove about 1.06 Jupiter radii and apojove about 39 Jupiter radii (the original design) [horizons-juno].

## 2. Launch
| | Value | Source |
|---|---|---|
| Date | 2011-08-05, 16:25 UTC | horizons-juno, juno-mission |
| Vehicle | Atlas V-551, Cape Canaveral | horizons-juno |
| Separation | 2011-08-05 17:24:56.12 UTC | horizons-juno |
| Launch mass | 7,992 lb (3,625 kg) | juno-facts |

## 3. Historical timeline (UTC)
| Date and time | Event | Source |
|---|---|---|
| 2011-08-05 16:25 | Launch | horizons-juno |
| 2012-08-30 22:29 | Deep-space manoeuvre 1 (344.95 m/s) | horizons-juno |
| 2012-09-03 22:29 | Deep-space manoeuvre 2 (387.77 m/s) | horizons-juno |
| 2013-10-09 19:21:25 | **Earth flyby**, 558.8 km altitude (34.17° S, 34.01° E); umbral shadow 19:19:36–19:39:01 | horizons-juno |
| 2016-07-05 02:30 | **Jupiter orbit insertion** (4 Jul in US time zones); 53.5-day capture orbit; Δv 541.7 m/s | horizons-juno, juno-mission |
| 2016-10-19 | Period-reduction manoeuvre to a 14-day orbit **cancelled** (helium check-valve concern); Juno stays in the 53-day orbit | horizons-juno |
| 2021-06-07 (perijove 34) | **Ganymede flyby**, 1,038 km from the surface; period 53 → 43 days | horizons-juno, juno-extension |
| 2022-09-29 (perijove 45) | **Europa flyby**; period 43 → 38 days | horizons-juno, juno-extension |
| 2023-12-30 (perijove 57) | **Io flyby** | horizons-juno, juno-extension |
| 2024-02-03 (perijove 58) | **Io flyby**; period 38 → 33 days | horizons-juno, juno-extension |
| 2026-05 | Thebe imaged during a close pass (NASA Photojournal, published 2026-05-05) | juno-thebe |
| 2026-07-22 | NASA publishes MWR results on Io's subsurface heat | juno-stories |

**Corrections to the brief:**
* The Earth flyby is **9 October 2013** (JPL navigation, Horizons), not 1 October.
* Jupiter orbit insertion is 5 Jul 2016 02:30 UTC, which is 4 Jul in US time.

## 4. Status (as verified, not assumed)
* The NASA mission page (last updated 2026-11-03) says **"Status: Active Mission"**. Its text still says that exploration continues "through September 2025", the end of the extension announced on 2021-01-13 [juno-mission, juno-extension].
* NASA published Juno observations made in 2026: Thebe in May 2026, and Io results on 2026-07-22 [juno-thebe, juno-stories].
* JPL Horizons -61 (revised 2026-11-03): a reconstructed trajectory to 2026-09-26, then a prediction to 2027-01-20 and a reference trajectory to 2028-09-02 [horizons-juno].
* No NASA announcement of a new end date was found. The experience shows: **"Active mission according to NASA (Nov 2026). The published extended mission ended Sept 2025; NASA has not published a new end date in the sources read."**

## 5. Spacecraft [juno-facts, juno-spacecraft, horizons-juno]
| Item | Value |
|---|---|
| Bus | hexagonal, 3.5 m high, 3.5 m diameter |
| Solar arrays | three, each 9 m × 2.65 m; 11 panels in total; 18,698 cells; span over 20 m |
| Power | about 14 kW at Earth's distance, about 400 W at Jupiter |
| Stabilisation | spin-stabilised: **1 rpm cruise, 2 rpm science, 5 rpm main-engine manoeuvres** |
| Radiation vault | titanium, about 200 kg; walls about 1 cm thick; holds most instrument electronics |
| Propulsion | Leros 1B bipropellant main engine, 635 N, Isp 316.2 s; RCS thrusters; total Δv budget 2,107 m/s |
| Magnetometer | on a boom at the end of one solar array (the model's longest arm) |

**Motion rules (experience):**
* Juno spins about its axis (the HGA axis) at the documented rate for the phase: 1 rpm cruise, 2 rpm in Jupiter orbit, 5 rpm only during JOI and the DSMs.
* The arrays are fixed to the bus and never rotate independently.
* When an event's exact spin rate is not documented, the design value is used and labelled "design spin rate".

## 6. Instruments [juno-mission]
| Instrument | Purpose (NASA wording, condensed) |
|---|---|
| MWR, Microwave Radiometer | water and ammonia in the deep atmosphere; temperature profiles |
| MAG, Magnetometer | maps the magnetic field and the dynamics of the interior |
| Gravity Science | maps the interior mass distribution through its effect on the radio signal |
| JEDI | high-energy ions and electrons in the auroras and near the moons |
| JADE | low-energy ions and electrons in the same regions |
| Waves | identifies the auroral current regions behind Jovian radio emissions |
| UVS | ultraviolet images of the polar auroras |
| JIRAM | infrared images of the auroras; composition and temperature of the moons' surfaces |
| JunoCam | visible light: cloud dynamics and moon surfaces; public outreach |

**Placement.** The NASA model does not name the instruments. The MWR patch antennas on the bus sides, the MAG at the boom tip and the JunoCam position are taken from NASA images and descriptions. They are marked as **placement from NASA description**.

## 7. Discoveries (each introduced at its point in the replay) [juno-mission]
* The belts and zones extend about 3,000 km below the cloud tops (MWR, gravity).
* The core is larger than expected and partly dissolved, a "fuzzy" core (gravity science).
* The magnetic field is "far more intense than anyone expected" (MAG).
* The north pole has a central cyclone ringed by eight more (JIRAM, JunoCam).
* There are ammonia–water hailstones, and lightning is a polar phenomenon (MWR, Waves).
* The auroras form by processes unlike Earth's (UVS, JEDI, JADE).
* Io holds warm magma under a cooled crust (MWR; 2026 results, to be read in full before use).

## 8. Trajectory data
* **JPL Horizons -61**: navigation reconstruction `spk_rec_110805_*_260824` from 2011-08-05 17:19 to 2026-09-26 15:04 TDB [horizons-juno]. Cruise vectors are heliocentric; Jupiter-orbit vectors are Jupiter-centred, from the same source.
* SPICE CK attitude and IK instrument kernels: availability is still to be checked; this is listed as a gap.

## 9. 3D model
* **NASA 3D Resources "Juno (A)"**: 8,999,028 bytes (Draco, WebP); 17,124 triangles; textured [nasa-3d-juno-a].
  * Measured: arrays reach about 10.7 m from the bus axis (a 9 m array starting at the edge of a 3.5 m bus); tip to tip about 19.3 m (NASA: "more than 66 feet (20 m)"); HGA 2.38 m.
* "Juno (B)" is a different, untextured build whose material names come from another spacecraft model. It is not used.

## 10. Audio
* NASA historical sounds: "Juno: Morse code 'HI' received from Earth" [nasa-sounds].
  * The archive page gives only the title. Its link to the Earth flyby (2013-10-09) must be confirmed from a NASA page describing the recording before the clip is placed at that event.
  * Until then it is not placed on the timeline.
* "Voyager: Lightning on Jupiter" is Voyager data, not Juno. If used, it is labelled as Voyager.

## 11. Gaps and illustrative content
* Instrument placement is from NASA descriptions, not drawings.
* The magnetic-field, radiation-belt and aurora overlays are scientific visualisations, labelled as not visible light.
* Spin phase and camera paths are illustrative; the spin rates are documented.
