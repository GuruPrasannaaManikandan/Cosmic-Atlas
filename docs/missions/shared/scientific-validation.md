# Scientific validation: Parker, Juno, Cassini-Huygens

Each experience plays a JPL Horizons trajectory (the navigation teams' solutions). The checks below compare that data, and the replay's event times, with NASA's published numbers. They are enforced by unit tests (`frontend/src/missions3d/*.test.ts`) and repeated in the running app (`scripts/e2e/missions_check.py`).

## Parker Solar Probe (`parker.test.ts`, 7 tests)
| Published (NASA / JPL) | From the trajectory |
|---|---|
| Dec. 24, 2024: about 3.8 million miles from the surface, about 430,000 mph | 6.167 million km (3.83 million miles), 190.8 km/s = 686,768 km/h ≈ 426,700 mph |
| Speed as a fraction of light speed (the brief's correction: not 6 %) | **0.0636 %** of c |
| Seven Venus flybys on NASA's dates | Seven closest approaches, all on those dates; flyby 1 at 08:44:30 UTC (JPL event list: 8:44) |
| Final Venus flyby: within 233 miles (376 km) of the surface | **377 km** |
| First corona crossing April 28, 2021, at 18.8 solar radii | 18.8 solar radii reached on 2021-04-28 (13:09 UTC) |
| 29th close approach Sept. 4, 2026 | Perihelion 29 on 2026-09-04, 3.83 million miles |
| Perihelion numbering (JPL event list) | 29 perihelia in the data; P22 = 2024-12-24 |

## Juno (`juno.test.ts`, 6 tests)
| Published | From the trajectory |
|---|---|
| Earth flyby Oct 9, 2013 19:21:25 UTC, 558.8 km (JPL) | 19:21:20 UTC; altitude within a few km |
| Ganymede June 7, 2021, 1,038 km (JPL) | 1,034 km on June 7 |
| Europa Sept 29, 2022; Io Dec 30, 2023 and Feb 3, 2024 (NASA) | Closest approaches on those dates (about 354, 1,500 and 1,516 km) |
| Perijove numbering (NASA: JOI = PJ0; PJ34, 45, 57, 58) | PJ34 2021-06-08, PJ45 2022-09-29, PJ57 2023-12-30, PJ58 2024-02-03 |
| Status (NASA page: "Active Mission") | Reconstruction to 2026-09-26 includes **perijove 87 on 2026-09-09** |

## Cassini-Huygens (`cassini.test.ts`, 7 tests)
| Published | From the trajectory |
|---|---|
| 294 Saturn orbits (NASA quick facts) | **294** periapses between orbit insertion and the end |
| 22 Grand Finale dives from April 26, 2017; closest approaches ~1,600–4,000 km | 22 periapses, first on 2017-04-26; lowest 1,602 km |
| Saturn orbit insertion June 30, 2004 (PDT) | Closest approach 2004-07-01 02:38 UTC, ~19,960 km above the cloud tops |
| Closest Enceladus pass ~16 miles (25 km), Oct. 2008 | 24 km on 2008-10-09 |
| 127th and final Titan flyby ~608 miles (979 km) | 980 km on 2017-04-22 |
| Huygens landing 11:38:11 UT (NASA) | The PREDICTED descent (Horizons -150) reaches the surface at that time |
| Venus 2 about 370 miles, Earth about 700 miles, Jupiter about 6.2 million miles | 603 km, 1,172 km, 9.8 million km |

## Corrections and flags found while validating
* **Parker's Venus-flyby altitudes.** The first table used the nearest 5-minute sample and overstated the altitudes (1,201 km for flyby 7). The fetcher now takes 1-minute samples around each flyby, which gives 377 km, matching NASA's 376 km.
* **Cassini's periapses.** With 6-hour samples, orbit insertion interpolated to 37,000 km *below* the cloud tops. Every periapsis now gets a 5-minute window, which gives about 19,960 km.
* **Juno's Earth flyby date** is 9 October 2013 (JPL), not 1 October as in the brief.
* **NASA's Cassini timeline headings use US dates.** Where the text or the trajectory gives a UTC time, the replay shows that time and keeps the heading as the published value (Venus 1: heading April 25, closest approach April 26 13:45 UTC).
* **Juno's status.** NASA's mission page says "Active Mission" but still gives the September 2025 extension end. The replay states both, plus JPL's reconstruction through perijove 87, and claims no end date.
* **Parker's NASA model.** Its root carries a 1 m material-less helper cube, which rendered magenta in Unity. The importer now skips material-less primitives (the Cassini and Huygens files have the same cube).
