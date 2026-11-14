# Parker Solar Probe: research and provenance

Every fact below was read from a NASA or NASA/JPL page on **2026-11-13** (the retrieval date for all sources here). Each claim carries a source id; the ids are resolved in [`../shared/nasa-data-sources.md`](../shared/nasa-data-sources.md). Values not found in a NASA source are marked **unverified** and are not shown in the experience as fact.

## 1. Mission objectives
* NASA lists the objective as "Solar Orbit". The science goal is to study the corona, the solar wind, energetic particles and the Sun's magnetic fields from inside the corona [psp-mission, psp-instruments].
* NASA states that "over seven years, the spacecraft will complete 24 orbits around the Sun" (prime mission) [psp-mission].

## 2. Launch
| | Value | Source |
|---|---|---|
| Date and time | 12 Aug 2018, 07:31 UTC (03:31 EDT) | psp-mission, psp-reference |
| Vehicle | Delta IV-Heavy with Upper Stage | psp-mission, psp-reference |
| Site | Space Launch Complex 37, Cape Canaveral Air Force Station, Florida | psp-reference |
| Launch mass | 1,510 lb (685 kg) | psp-mission |

## 3. Historical timeline (UTC dates unless stated)
| Date | Event | Basis | Source |
|---|---|---|---|
| 2018-08-12 07:31 | Launch | mission record | psp-mission |
| 2018-10-03 | Venus flyby 1 | mission record (date) | nasa-venus-exploration |
| 2019-12-26 | Venus flyby 2 | mission record (date) | nasa-venus-exploration |
| 2020-06-09 | Perihelion 5: 11.6 million miles from the surface, about 244,225 mph; records for the closest and fastest human-made object at the time | mission record | psp-reference |
| 2020-07-11 | Venus flyby 3 | mission record (date) | nasa-venus-exploration |
| 2021-02-20 | Venus flyby 4 | mission record (date) | nasa-venus-exploration |
| 2021-04-28 | **First passage through the corona.** During the eighth flyby (perihelion 8), Parker crossed the Alfvén critical surface at 18.8 solar radii (about 8.1 million miles). The first passage "lasted only a few hours"; Parker also dipped below 15 solar radii inside a pseudostreamer. | mission record | psp-corona |
| 2021-10-16 | Venus flyby 5 | mission record (date) | nasa-venus-exploration |
| 2021-12-14 | NASA announces the corona crossing (at the AGU Fall Meeting) | mission record | psp-corona |
| 2023-08-21 | Venus flyby 6 | mission record (date) | nasa-venus-exploration |
| 2024-11-06 | Venus flyby 7, the final one | mission record (date) | nasa-venus-exploration |
| 2024-12-24 | Closest approach: about 3.8 million miles from the solar surface at about 430,000 mph, the record. Contact was lost during the pass; a beacon was received just before midnight EST on 26 Dec. | mission record | psp-dec2024, psp-dec2024-beacon |
| 2025-03-22 | Close approach 23, matching the record distance and speed | mission record | psp-24th |
| 2025-06 | Close approach 24 | mission record | psp-24th |
| 2026-03 | Close approach 27 | mission record | psp-27th |
| 2026-06 | Close approach 28 | mission record | psp-28th |
| 2026-09-04 | Close approach 29: within 3.8 million miles at 430,000 mph; "systems were operating normally on Sept. 7" | mission record | psp-sep2026 |

* **Derived:** the 24 Dec 2024 pass is close approach 22. That follows from NASA numbering the 22 Mar 2025 pass 23rd; NASA's December 2024 articles do not number it.
* **Encounter and discovery pairing.** Discoveries are attached only to the encounter that NASA's article names. The corona crossing is perihelion 8 (28 Apr 2021) [psp-corona]. Switchback origins and magnetic funnels are reported from encounters NASA does not tie to one date; the experience presents them as "results from the 2021 encounters" with the announcement date, not as a single-day event.

## 4. Speed in context (correction recorded)
* 430,000 mph equals 692,000 km/h, or 192 km/s. That is 192 / 299,792 = **0.064 % of the speed of light**, not 6 %. NASA rounds the speed to "approximately 430,000 mph (700,000 kph)" [psp-mission].
* **Distance:** NASA gives "about 3.9 million miles (6.2 million km)" on the mission page and "3.8 million miles" in the 2024–2026 encounter articles. The experience uses 3.8 million miles (6.1 million km) for the record encounters, quoting the article, and notes that the mission page rounds to 3.9.

## 5. Spacecraft architecture
| Item | Value | Status | Source |
|---|---|---|---|
| Size | "about the size of a small car" | verified | psp-reference |
| Thermal Protection System (heat shield) | 8 ft (2.4 m) diameter, 4.5 in (11.43 cm) thick | verified | psp-tps-2017, psp-melt |
| TPS construction | carbon-composite foam sandwiched between two carbon plates; white ceramic paint on the Sun-facing plate | verified | psp-melt |
| TPS temperature | Sun-facing surface about 2,500 °F (1,377 °C); spacecraft body behind it at about 85 °F (30 °C) | verified | psp-mission, psp-melt |
| Solar arrays | water-cooled. About 1 gallon (3.7 L) of deionized water is pumped through two radiators, and the arrays retract behind the shield's shadow at each close approach. | verified | psp-melt |
| Attitude safety | sensors on the body ("about half the size of a cell phone") detect sunlight and the computer corrects attitude autonomously | verified | psp-melt |
| Attitude control (wheels, thrusters), propulsion | not in the sources read | unverified | — |
| Communication | a high-gain antenna is present in the NASA 3D model (node `HGA`); its size is not in the sources read | model only | nasa-3d-psp |
| Solar-array retraction | documented ("the solar arrays retract behind the heat shield's shadow") but the angles are not published; the experience **states** it and does not animate an invented angle | stated, not animated | psp-melt |

**Heat-shield orientation rule (experience).** The shield's Sun-facing plate faces the Sun at every close approach. The experience never shows the bus or arrays in direct sunlight inside the record-encounter phase. Far from the Sun the real attitude varies (communication and Venus flybys); without CK attitude data (§8) the cruise attitude is shown Sun-pointing and labelled "attitude reconstructed: shield to the Sun".

## 6. Scientific instruments [psp-instruments]
| Suite | Lead | Measures | Hardware and mounting |
|---|---|---|---|
| **FIELDS** | UC Berkeley Space Sciences Laboratory (PI Stuart D. Bale) | electric and magnetic fields, waves, turbulence | Five electric antennas, each 2 m long. Four stick out beyond the heat shield into sunlight; the fifth sits perpendicular to them in the shield's shade. Three magnetometers (a search coil, MAGi, MAGo), each "about the size of a fist", on the boom (the NASA model's `magnetometers` node). |
| **WISPR** | Naval Research Laboratory (PI Russell Howard) | large-scale structure of the corona and solar wind (CMEs, jets) imaged before Parker flies through them | two cameras with radiation-hardened CMOS APS detectors, baffles and occulters; "about the size of a shoebox"; uses the heat shield to block most sunlight |
| **SWEAP** | built at Smithsonian Astrophysical Observatory and UC Berkeley SSL (PI Justin Kasper, University of Michigan) | solar-wind electrons, protons and helium ions: velocity, density, temperature | **Solar Probe Cup** (Faraday cup) peeks over the heat shield in full sunlight, front grids up to 3,000 °F, up to 146 measurements per second. **SPAN-A** (electrons and ions) and **SPAN-B** (electrons) are wide-field analysers. |
| **ISʘIS** | Princeton University (PI David McComas); built largely at JHU APL and Caltech | energetic electrons, protons and ions: origin, acceleration, transport | **EPI-Lo**: an octagonal dome with 80 dime-sized viewfinders. **EPI-Hi**: three stacked sensors, up to 100,000 particles per second at closest approach. |

**Instrument placement in the 3D model.** The NASA model (§9) names the FIELDS electric antennas, the magnetometer boom, the HGA, the solar arrays and the cooling system. The remaining instruments sit inside a single `Instruments` mesh. Each instrument's inspection target is placed on the part of that mesh that matches NASA's description and image captions ("diving-board" WISPR, SPC over the shield edge, EPI-Lo's dome). Each target is marked **placement from NASA description + NASA model geometry**, not from engineering drawings.

## 7. Discoveries used in the story (introduced at their event, never in the opening)
| Discovery | Event and date | Instrument basis | Source |
|---|---|---|---|
| The corona's edge (Alfvén critical surface) is not a smooth sphere; it has spikes and valleys | perihelion 8, 2021-04-28 | magnetic-field and solar-wind data, images | psp-corona |
| Switchbacks: one origin is at the visible surface, linked to magnetic funnels from the photosphere | 2021 encounters (announced 2021-12-14) | FIELDS, SWEAP | psp-corona |
| Pseudostreamer transit below 15 solar radii | perihelion 8 | FIELDS, SWEAP, WISPR | psp-corona |

The experience will add only discoveries from NASA articles read with this same method. The "Explosion near the Sun" (2026-04-15) and record radio-burst (2026-05-14) articles will be read before they are used.

## 8. Trajectory and geometry data
* **JPL Horizons, spacecraft -96** ("Parker Solar Probe / Sun", revised 2026-11-03): "Fit to post-launch tracking data through 2026-Sep-29. Reference planning trajectory for subsequent times." [horizons-psp]
  * The experience uses the reconstructed interval (launch to 2026-09-29), heliocentric ecliptic J2000, sampled per phase. The planning interval is not shown as history.
* **SPICE.** The Parker SPICE archive (attitude CK and frame FK) is to be checked in the next step and is listed under uncertainties until then.
* **Venus.** Horizons body 299, the same frame. The flyby geometry is drawn from the Horizons vectors of both bodies at the flyby epochs.

## 9. 3D model
* **NASA 3D Resources "Parker Solar Probe"** (`3D Models/Parker Solar Probe/Parker Solar Probe.glb`, 443,572 bytes): Blender glTF export, Draco and WebP. Decoded with `scripts/missions/gltf_decompress.mjs` [nasa-3d-psp].
  * 39,257 triangles; nodes `BUS`, `boom`/`magnetometers`, `CoolingSystem`, `CoolingSystem_frame`, `heatShield_Mounting`, `HGA`, `Instruments`, `electricAntennas`, `solarArray_arms`, `solarWing_Left/RightBacking`, `vents`.
  * Overall 5.75 × 5.26 × 6.61 m, including the antennas and boom; the boom points along +z, away from the shield.
* **Model check against NASA figures.** The shield is the largest connected component of the `Instruments` mesh: an octagon **2.25 m across the flats and 2.33 m across the corners, 12.6 cm thick**, at the Sun-facing end (z = -1.42 m).
  * NASA gives 2.4 m diameter and 11.43 cm thickness [psp-tps-2017, psp-melt], so the model is within about 5 %.
  * `heatShield_Mounting` (2.4 cm thick) is the mount behind the shield, not the shield.
  * **The NASA model is used as delivered; no reconstruction is needed.**
  * The first measurement mistook the mounting plate for the shield; this was corrected after the mesh was split into connected components (`scratchpad/tools/components.py`).
* **Instrument anchors**, from connected components matched to NASA's descriptions:
  * **High confidence:** the shield; the FIELDS antennas (named node, and four symmetric mounts at the rim); the magnetometers (named boom node); the Solar Probe Cup (a small cup on the shield rim at x = 0, matching "peeks over the heat shield"); the HGA (named node).
  * **Approximate:** the two SPAN analysers (a mirrored pair on opposite sides of the bus).
  * **Approximate, to be checked against NASA's labelled images once rendered:** WISPR and ISʘIS (EPI-Lo, EPI-Hi).

## 10. Audio
* **NASA historical sounds** has no Parker or solar-wind recording [nasa-sounds].
* **Candidates still to check:** NASA SVS and NASA Science sonifications of Parker FIELDS data. If none can be verified as NASA-published, Parker uses no "space sound": only the restrained interface and narration bed of the existing audio engine, labelled as such.
* No roaring Sun.

## 11. Uncertainties and gaps
* There is no published exact UTC time for each Venus flyby in the sources read. Dates are shown to day precision.
* Parker's attitude history (CK) is not yet checked. Cruise attitude is reconstructed (Sun-pointing shield), labelled.
* Instrument positions inside the NASA model's combined `Instruments` mesh come from NASA descriptions and captions, not from drawings.
* "Mission status: Primary Mission in Progress" on the NASA mission page (last updated 2026-03-19) is older than the 2026-09-10 extension article. The experience shows: "Operating; extended into 2029 by the 2026 Heliophysics Senior Review (NASA, 10 Sep 2026); 29th close approach on 4 Sep 2026."

## 12. Illustrative (not historical)
* The corona, streamer and solar-wind rendering: an artistic rendering guided by NASA WISPR and SDO imagery, labelled illustrative.
* Particle and field visualisations: an explanation of what FIELDS and SWEAP measure, **not** recorded data. They are labelled as such unless PDS data is loaded (Phase 7).
* Camera paths, time compression and the cruise attitude.
