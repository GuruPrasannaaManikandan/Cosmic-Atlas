# Cassini-Huygens: research and provenance

Read from NASA and NASA/JPL pages on **2026-11-13**. The source ids are listed in [`../shared/nasa-data-sources.md`](../shared/nasa-data-sources.md).

**Partners.** Cassini-Huygens was a joint **NASA–ESA–ASI** mission. **Cassini** was NASA's Saturn orbiter (built and managed by JPL). **Huygens** was ESA's Titan probe, which Cassini carried to Saturn. The interface, narration and models keep the two apart. ESA facts already in the app's catalogue (`esa-huygens-*`) are kept there, but this experience describes Huygens from NASA-hosted pages.

## 1. Objectives
Study Saturn, its rings, its moons and its magnetosphere, and deliver Huygens to Titan [cassini-mission, cassini-about].

## 2. Launch
| | Value | Source |
|---|---|---|
| Date | 15 Oct 1997 | cassini-timeline, cassini-quickfacts |
| Vehicle | Titan IVB/Centaur, Cape Canaveral | cassini-quickfacts, cassini-timeline |
| Launch mass | 5,712 kg, with fuel, Huygens and adapter; fuel 3,132 kg | cassini-quickfacts, horizons-cassini |

## 3. Timeline
NASA's timeline headings give US dates. Where its own text gives a UTC time, that is used, and the heading date is kept as `published` [cassini-timeline].

| Date | Event | Notes |
|---|---|---|
| 1997-10-15 | Launch | |
| 1998-04 | Venus flyby 1 | heading "April 25, 1998" (exact UTC not in text) |
| 1999-06-24 | Venus flyby 2, about 370 miles above the surface | |
| 1999-08 | Earth flyby, about 700 miles | heading "August 17, 1999" |
| 2000-12-30 | Jupiter closest approach, about 6.2 million miles | heading says Dec 29; the text says closest approach was Dec 30 |
| 2004-06-10/11 | Phoebe flyby, about 1,200 miles | heading June 10 |
| 2004-07-01 | **Saturn orbit insertion** (30 Jun PDT = 1 Jul UTC; the catalogue already records this) | heading June 30 |
| 2004-12 | **Huygens separates** from Cassini; three-week coast to Titan | heading "December 23, 2004"; UTC time to be confirmed from a NASA page before it is shown to the hour |
| 2005-01-14 11:30 UTC | **Huygens lands on Titan**, the first landing in the outer Solar System; it transmitted for about 72 minutes from the surface | heading Jan 13; the text gives 11:30 UTC on Jan 14 |
| 2005-07 | Enceladus south pole: a water-vapour cloud and young terrain | heading July 13, 2005 |
| 2006-03 | Evidence of liquid-water reservoirs feeding the plume | heading March 8, 2006 |
| 2006-07 | Radar finds dozens of Titan lakes | heading July 21, 2006 |
| 2008-03 | Plume sampling: water vapour, volatile gases, organics | heading March 12, 2008 |
| 2008-06 | Prime mission complete; Equinox Mission begins | horizons-cassini ("June 2008") |
| 2008-10 | Closest Enceladus pass, about 16 miles | heading October 8, 2008 |
| 2009-08 | Saturn equinox: rings edge-on, vertical structures measured | heading August 10, 2009 |
| 2010-09 | Solstice Mission begins | heading Sept 26, 2010; horizons-cassini "September 2010" |
| 2010-12 | Giant northern storm, the largest in two decades | heading Dec 4, 2010 |
| 2011-06 | Salt-rich grains: a saltwater reservoir under Enceladus' crust | heading June 21, 2011 |
| 2013-12 | Highest-resolution movie of the north-polar hexagon | heading Dec 3, 2013 |
| 2014-07 | 101 distinct geysers identified on Enceladus | heading July 27, 2014 |
| 2016-11-29/30 | Ring-grazing orbits begin, 20 orbits | heading Nov 29, 2016 |
| 2017-04 | Molecular hydrogen in the plume, evidence of hydrothermal activity | heading April 12, 2017 (announcement) |
| 2017-04-22 | Final close Titan flyby (127th), about 608 miles; it bends the orbit into the Grand Finale | grand-finale ("April 22"); the timeline text says Apr 21 PDT |
| 2017-04-26 | **First Grand Finale dive** through the gap of about 2,000 km between Saturn and the rings | contact reacquired Apr 26 |
| 2017-06-29 | Dive 11 of 22 | |
| 2017-09-15 07:14 UTC (SCET) | Roll to point INMS into the flow; real-time data at 27 kbit/s | horizons-cassini |
| 2017-09-15 10:31 UTC (SCET); 11:54 UTC (ERT) | Atmospheric entry begins; thrusters at 10 % | horizons-cassini |
| 2017-09-15 10:32 UTC (SCET); 11:55 UTC (ERT) | Thrusters at 100 %; the HGA turns away from Earth; **loss of signal** | horizons-cassini |

## 4. Spacecraft [cassini-quickfacts, horizons-cassini]
| Item | Value |
|---|---|
| Height × width | 6.7 m × 4 m (Horizons: height 6.8 m) |
| Power | RTGs: 885 W at launch, 633 W at the end of the mission (Horizons: about 660 W at Saturn). No solar arrays. |
| Attitude | **3-axis stabilised**; pointing accuracy 2.0 mrad |
| Main engine | 445 N |
| Transmitter | 19 W RF; about 140 kbit/s at Saturn |
| Instruments | 12 on the orbiter; 6 on Huygens |
| Mission totals | 294 orbits, 127 targeted Titan flybys, 23 targeted Enceladus flybys, 453,048 images, 635 GB of science data; about 7.8 billion km relative to the Sun |

**Orbiter instruments (12):** ISS, VIMS, CIRS, UVIS, Radar, RSS, CAPS, CDA, INMS, MAG, MIMI, RPWS [cassini-quickfacts]. Each instrument's purpose is to be read from NASA's Cassini instrument pages before its inspection card is written.

## 5. Why the mission ended in Saturn
* "NASA chose to safely dispose of the spacecraft in the atmosphere of Saturn" so that it could not collide with, and contaminate, Enceladus or Titan. Those moons may have habitable or prebiotic environments [grand-finale].
* The last data came from INMS sampling the upper atmosphere, sent for as long as the thrusters could keep the antenna pointed at Earth [grand-finale].

## 6. Grand Finale geometry [grand-finale]
* 22 orbits over about five months, each passing through the gap of about 2,000 km between the planet and the innermost rings.
* Closest approaches were about 1,600–4,000 km above the cloud tops. The final five orbits passed through the uppermost atmosphere.

## 7. Trajectory data
* **JPL Horizons -82**: navigation-team trajectories concatenated from 1997-10-15 09:28 TDB to 2017-09-15 11:58 TDB. From 2004 to the end it is the final post-mission reconstruction, released 2018-06-29 [horizons-cassini].
* **Huygens, Horizons -150**: only the **predicted** descent trajectory. JPL notes the actual one has not been converted for Horizons [horizons-huygens]. The descent animation is labelled "predicted descent trajectory (JPL Horizons), not the reconstructed one".

## 8. 3D models
* **NASA 3D Resources "Cassini-Huygens (A)"**, with variants "(without Hyugens)" and "(without Cassini)": Draco and WebP [nasa-3d-cassini].
  * 25,736 triangles; the HGA dish measures 4.0 m across, matching the 4 m width.
  * The overall extent of about 18 × 13 m includes the 11 m magnetometer boom and the RPWS antennas; the boom length is to be confirmed from NASA.
  * Model height is to be measured against 6.7 m at import.
* **Huygens** is the app's existing NASA 3D Resources model (`/assets/models/nasa/huygens.glb`), validated against ESA's 2.7 m shield.
* "Cassini Assembly" (454,000 triangles, different units) is not used, because of its WebGL cost.

## 9. Audio [nasa-sounds]
* "Cassini: Saturn Radio Emissions #1 / #2" and "Cassini: Enceladus Sound" (RPWS).
  * These are **plasma-wave data converted to sound**. They are labelled "sonification of RPWS radio data — not sound heard in space".
  * The exact recording dates come from the NASA resource page `sound-of-saturn-radio-emissions-of-the-planet-and-enceladus` and are to be read before use.
* The Grand Finale has no explosion sound. The ending uses quiet narration and the INMS data counter stopping at loss of signal.

## 10. Gaps and illustrative content
* The Venus, Earth and Huygens-release events are shown to day or month precision until a NASA UTC time is read.
* Titan's atmosphere, the plume particles and the ring-particle close-ups are illustrative, guided by NASA imagery.
* The Huygens descent uses the predicted trajectory and is labelled as such.
