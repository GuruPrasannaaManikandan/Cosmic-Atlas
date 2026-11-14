# Asset provenance: Parker, Juno, Cassini-Huygens

**Usage terms** [nasa-media-guidelines]:
* NASA material "generally [is] not subject to copyright in the United States" and may be used for educational or informational purposes.
* NASA must be acknowledged as the source.
* Use must not imply NASA endorsement.
* NASA insignia and logotypes are protected.
* Third-party material that NASA marks as copyrighted is **not** used.
* Every asset below is NASA-produced. The app credits "NASA / NASA 3D Resources" or "NASA/JPL-Caltech" on each experience's "How this is built" panel.

## 3D models (NASA 3D Resources, github.com/nasa/NASA-3D-Resources, master branch, downloaded 2026-11-13)
| Asset | File (bytes) | Use | Changes |
|---|---|---|---|
| Parker Solar Probe | `Parker Solar Probe.glb` (443,572) | Parker experience | Draco decoded and WebP converted to PNG (lossless) with `scripts/missions/`. The model's own shield (2.25–2.33 m, 12.6 cm) is within about 5 % of NASA's 2.4 m × 11.43 cm. One change: the `_root` node carries a 1 m cube (12 triangles) **with no material**, a Blender modelling helper that NASA's own preview render does not show. The importer skips primitives without a material and logs each one. Nothing else is changed. |
| Juno (A) | `Juno (A).glb` (8,999,028) | Juno experience | decoded and converted; geometry unchanged |
| Cassini-Huygens (A) | `Cassini-Huygens (A).glb` (1,660,492) | Cassini with Huygens attached (cruise) | decoded and converted; geometry unchanged |
| Cassini-Huygens (A) (without Hyugens) | `… (without Hyugens).glb` (1,653,316) | Cassini after the Huygens release | decoded and converted; geometry unchanged |
| Huygens | existing `/assets/models/nasa/huygens.glb` (from Cassini-Huygens (A), already in the app) | Titan descent | unchanged |

Models checked and **not used**:
* Juno (B): untextured, with materials from another spacecraft model.
* Cassini-Huygens (B): 306 small primitives, untextured.
* Cassini Assembly: 454,000 triangles, in non-metre units.

## Audio (NASA Historical Sounds)
| Clip | URL | Label in the experience |
|---|---|---|
| Cassini: Saturn Radio Emissions #1 | https://www.nasa.gov/wp-content/uploads/2015/01/584791main_spookysaturn.mp3 | "Cassini RPWS radio data converted to sound (sonification)" |
| Cassini: Saturn Radio Emissions #2 | https://www.nasa.gov/wp-content/uploads/2015/01/584795main_saturn_radio_waves.mp3 | same |
| Cassini: Enceladus Sound | https://www.nasa.gov/wp-content/uploads/2015/01/584796main_enceladus.mp3 | "Cassini plasma-wave data near Enceladus converted to sound (sonification)" |
| Juno: Morse code "HI" received from Earth | http://www.jpl.nasa.gov/multimedia/sounds/RingTone01_Longer.mp3 | placed only after its recording context is confirmed |

**Rules:**
* No synthetic sound is presented as a NASA recording.
* Interface, narration-bed and ambience sounds come from the app's existing synthesised audio engine and are labelled "sound design".

## Imagery and textures
**Audit of the app's existing maps (`data/assetRegistry.ts`, 2026-11-13).**
* The Sun, Earth, Mercury, Venus, Jupiter, Saturn and ring textures are **Solar System Scope (INOVE), CC BY 4.0**, derived from NASA data but **not NASA products**.
* The Galilean moon and Enceladus maps are **USGS Astrogeology** mosaics of NASA spacecraft data.

**Decision for these three experiences (NASA sources only):**
| Body | What is drawn | Provenance class |
|---|---|---|
| Sun | A physical model: photosphere with linear limb darkening (u = 0.6) and procedural granulation; restrained corona and streamer shells. No map. | model / illustrative (labelled) |
| Earth | **NASA SVS 2915** "Blue Marble – A Seamless Image Mosaic of the Earth", 2048 × 1024 (https://svs.gsfc.nasa.gov/2915, `bluemarble-2048.png`), saved as `frontend/public/missions/textures/earth_bluemarble_2k.jpg` (JPEG q88). Earth's axial tilt and rotation phase are **not** modelled. | NASA imagery |
| Mercury, Venus | Uniform spheres in documented tones; at Parker's scale both are small discs, and Venus' visible cloud deck is nearly featureless | illustrative (labelled) |
| Jupiter | A NASA Photojournal Cassini or Juno global map (chosen when Juno is built) | NASA imagery |
| Saturn, rings | NASA Photojournal Cassini imagery; ring opacity from a NASA PDS Ring-Moon Systems Node radial profile (chosen when Cassini is built) | NASA imagery / NASA data |
| Titan, Enceladus, Galilean moons | NASA Photojournal Cassini, Galileo or Juno global maps where they exist; otherwise the USGS mosaic, labelled "USGS Astrogeology, from NASA mission data" | NASA imagery, or USGS (labelled) |

Every texture used is added to the registry with its NASA source URL before it ships.
