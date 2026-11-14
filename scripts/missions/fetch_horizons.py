"""JPL Horizons -> frontend/public/missions/<mission>/trajectory.json (the trajectory both Unity and the web HUD read).

    python scripts/missions/fetch_horizons.py parker [--out frontend/public/missions]

Vectors (VEC_TABLE=2: position + velocity), km and km/s, ecliptic J2000 (REF_PLANE=ECLIPTIC, REF_SYSTEM=ICRF),
time scale UT. Every body is sampled at a coarse step over the whole span. The spacecraft is ALSO sampled at a fine
step in windows around:
  * each perihelion / perijove / periapsis (local minimum of its distance to the centre body, found in the coarse data);
  * each flyby listed in the mission config (local minimum of its distance to that body).
Samples are merged by time. Consumers interpolate with cubic Hermite (position + velocity), so the step bounds the
error, not the samples' accuracy (Horizons serves the navigation teams' solutions; see each object's header, which is
saved in the file).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://ssd.jpl.nasa.gov/api/horizons.api"

MISSIONS = {
    "parker": {
        "title": "Parker Solar Probe",
        "tracks": [{
            "name": "spacecraft", "command": "-96", "center": "500@10",  # Sun (body centre)
            # Horizons: "No ephemeris ... prior to 2018-AUG-12 08:15:14 UT" (launch 07:31 UTC); reconstruction fit through 2026-Sep-29
            "start": "2018-08-12 08:16", "stop": "2026-09-29 00:00", "coarse": "12 h",
            "bodies": {"mercury": {"command": "199", "step": "1 d"}, "venus": {"command": "299", "step": "1 d"}, "earth": {"command": "399", "step": "1 d"}},
            "periapsis": {"window_h": 36, "step": "15 m"},
            # tested on the COARSE samples (the craft moves ~10^5-10^6 km between them): real Venus flybys are < 10^6 km
            "flybys": {"venus": {"window_h": 24, "step": "5 m", "max_km": 1.0e6, "core_h": 3, "core_step": "1 m"}},
        }],
    },
    "juno": {
        "title": "Juno",
        # 0.1 km / 0.1 m/s: far below what the scene can show, and it keeps ten years of Jupiter orbits a few MB
        "precision": {"pos": 1, "vel": 4},
        "tracks": [
            {   # cruise: heliocentric, from Centaur separation (17:24:56 UTC) to just after Jupiter orbit insertion
                "name": "spacecraft", "command": "-61", "center": "500@10",
                "start": "2011-08-05 17:30", "stop": "2016-07-10 00:00", "coarse": "12 h",
                "bodies": {"earth": {"command": "399", "step": "1 d"}, "jupiter": {"command": "599", "step": "1 d"}, "mars": {"command": "499", "step": "1 d"}},
                "flybys": {"earth": {"window_h": 24, "step": "5 m", "max_km": 2.0e6, "core_h": 3, "core_step": "1 m"}},
            },
            {   # Jupiter years: Jupiter-centred, from approach to the end of the reconstruction (2026-Sep-26 15:04 TDB)
                "name": "spacecraft-jupiter", "command": "-61", "center": "500@599",
                "start": "2016-06-20 00:00", "stop": "2026-09-26 12:00", "coarse": "6 h",
                # the Sun as seen from Jupiter (sunlight direction for the Jupiter years) + the Galilean moons
                "bodies": {"sun": {"command": "10", "step": "1 d"}, "io": {"command": "501", "step": "6 h"},
                           # 12 h is 50/25/11 degrees of orbit: fine for cubic Hermite; every flyby gets 1-minute samples anyway
                           **{n: {"command": c, "step": "12 h"} for n, c in (("europa", "502"), ("ganymede", "503"), ("callisto", "504"))}},
                "periapsis": {"window_h": 3, "step": "2 m"},
                "flybys": {
                    "ganymede": {"window_h": 12, "step": "5 m", "max_km": 3.0e5, "core_h": 2, "core_step": "1 m"},
                    "europa": {"window_h": 12, "step": "5 m", "max_km": 3.0e5, "core_h": 2, "core_step": "1 m"},
                    "io": {"window_h": 12, "step": "5 m", "max_km": 3.0e5, "core_h": 2, "core_step": "1 m"},
                },
            },
        ],
    },
    "cassini": {
        "title": "Cassini-Huygens",
        "precision": {"pos": 1, "vel": 4},
        "tracks": [
            {   # cruise: heliocentric, launch (09:28 TDB first vector) to Saturn approach
                "name": "spacecraft", "command": "-82", "center": "500@10",
                "start": "1997-10-15 09:30", "stop": "2004-06-25 00:00", "coarse": "12 h",
                "bodies": {"venus": {"command": "299", "step": "1 d"}, "earth": {"command": "399", "step": "1 d"},
                           "jupiter": {"command": "599", "step": "1 d"}, "saturn": {"command": "699", "step": "1 d"}},
                "flybys": {
                    "venus": {"window_h": 24, "step": "5 m", "max_km": 1.0e6, "core_h": 3, "core_step": "1 m"},
                    "earth": {"window_h": 24, "step": "5 m", "max_km": 1.0e6, "core_h": 3, "core_step": "1 m"},
                },
            },
            {   # the Saturn years: Saturn-centred, from approach (SOI 2004-07-01) to the end (2017-09-15 ~11:55 TDB)
                "name": "spacecraft-saturn", "command": "-82", "center": "500@699",
                "start": "2004-06-20 00:00", "stop": "2017-09-15 10:40", "coarse": "6 h",
                "bodies": {"sun": {"command": "10", "step": "1 d"},
                           # Titan 12 h (11 degrees of orbit), Enceladus 6 h; every flyby also gets 1-minute samples
                           "titan": {"command": "606", "step": "12 h"}, "enceladus": {"command": "602", "step": "6 h"}},
                # every periapsis gets a fine window (6-hour samples cannot follow a fast pass close to Saturn:
                # without them, Saturn orbit insertion interpolated to 37,000 km BELOW the cloud tops)
                "periapsis": {"window_h": 3, "step": "5 m"},
                "flybys": {
                    "titan": {"window_h": 12, "step": "5 m", "max_km": 3.0e5, "core_h": 2, "core_step": "1 m",
                              "near": ["2004-10-26", "2004-12-13", "2005-01-14", "2006-07-22", "2017-04-22"]},
                    "enceladus": {"window_h": 12, "step": "5 m", "max_km": 3.0e5, "core_h": 2, "core_step": "1 m",
                                  "near": ["2005-07-14", "2008-03-12", "2008-10-09", "2015-10-28"]},
                },
                # the final hours at 1-minute steps (atmospheric entry 10:31 UTC SCET; trajectory ends ~11:58 TDB)
                "extra_windows": [["2017-09-15 04:00", "2017-09-15 10:40", "1 m"]],
            },
            {   # Huygens: JPL Horizons -150, Titan-centred PREDICTED descent (the actual one is not in Horizons)
                "name": "huygens", "command": "-150", "center": "500@606",
                "start": "2005-01-14 09:00", "stop": "2005-01-14 11:40", "coarse": "1 m",
                "optional": True,
            },
        ],
    },
}


def horizons(command: str, center: str, start: str, stop: str, step: str, retries: int = 4) -> tuple[str, list[list[float]]]:
    q = {
        "format": "text", "COMMAND": f"'{command}'", "OBJ_DATA": "'YES'", "MAKE_EPHEM": "'YES'", "EPHEM_TYPE": "'VECTORS'",
        "CENTER": f"'{center}'", "START_TIME": f"'{start}'", "STOP_TIME": f"'{stop}'", "STEP_SIZE": f"'{step}'",
        "VEC_TABLE": "'2'", "REF_PLANE": "'ECLIPTIC'", "REF_SYSTEM": "'ICRF'", "OUT_UNITS": "'KM-S'", "CSV_FORMAT": "'YES'",
        "VEC_LABELS": "'NO'", "TIME_TYPE": "'UT'",
    }
    url = API + "?" + urllib.parse.urlencode(q)
    for k in range(retries):
        try:
            txt = urllib.request.urlopen(url, timeout=180).read().decode("utf-8", "replace")
            break
        except Exception as e:  # network hiccup: back off and retry
            if k == retries - 1:
                raise
            time.sleep(3 * (k + 1))
    if "$$SOE" not in txt:
        raise RuntimeError(f"Horizons returned no ephemeris for {command} ({start}..{stop} {step}):\n{txt[:1500]}")
    head, rest = txt.split("$$SOE", 1)
    body, _ = rest.split("$$EOE", 1)
    rows = []
    for line in body.strip().splitlines():
        c = [x.strip() for x in line.split(",")]
        # JDUT, Calendar Date (UT), X, Y, Z, VX, VY, VZ
        jd = float(c[0])
        rows.append([jd_to_ms(jd)] + [float(v) for v in c[2:8]])
    return head, rows


def jd_to_ms(jd: float) -> float:
    return round((jd - 2440587.5) * 86400000.0, 1)


def ms_to_str(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def local_minima(rows: list[list[float]], dist) -> list[int]:
    d = [dist(r) for r in rows]
    return [i for i in range(1, len(d) - 1) if d[i] <= d[i - 1] and d[i] < d[i + 1]]


def interp_body(rows: list[list[float]], t: float) -> list[float]:
    """cubic Hermite position of a coarse body track at t (ms)"""
    lo, hi = 0, len(rows) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if rows[m][0] <= t: lo = m
        else: hi = m
    a, b = rows[lo], rows[hi]
    h = (b[0] - a[0]) / 1000.0
    s = 0.0 if h == 0 else ((t - a[0]) / 1000.0) / h
    h00, h10, h01, h11 = 2*s**3 - 3*s**2 + 1, s**3 - 2*s**2 + s, -2*s**3 + 3*s**2, s**3 - s**2
    return [h00*a[1+k] + h10*h*a[4+k] + h01*b[1+k] + h11*h*b[4+k] for k in range(3)]


def header_excerpt(head: str) -> str:
    keep = []
    for line in head.splitlines():
        if line.startswith("*****") and keep:
            break
        keep.append(line.rstrip())
    return "\n".join(keep[:80])


PRECISION = {"pos": 3, "vel": 6}


def pack(rows):
    pd, vd = PRECISION["pos"], PRECISION["vel"]
    return [[r[0]] + [round(v, pd) for v in r[1:4]] + [round(v, vd) for v in r[4:7]] for r in rows]


def fetch_track(mission: str, tr: dict, out: dict) -> None:
    """one spacecraft track (one centre) + the bodies in the same frame, with fine windows merged in"""
    name, cmd, center = tr["name"], tr["command"], tr["center"]
    print(f"[{mission}] {name}: {cmd} @ {center} coarse {tr['coarse']}", flush=True)
    try:
        head, sc = horizons(cmd, center, tr["start"], tr["stop"], tr["coarse"])
    except RuntimeError as e:
        if tr.get("optional"):
            print(f"[{mission}] {name}: not available from Horizons ({str(e).splitlines()[0]}); skipped", flush=True)
            return
        raise
    out["headers"][name] = header_excerpt(head)
    out["frames"][name] = center
    bodies: dict[str, list] = {}
    for bname, b in tr.get("bodies", {}).items():
        print(f"[{mission}] {bname} {b['command']} @ {center} {b['step']}", flush=True)
        _, rows = horizons(b["command"], center, tr["start"], tr["stop"], b["step"])
        bodies[bname] = rows
        out["frames"][bname] = center

    windows = []
    if "periapsis" in tr:
        p = tr["periapsis"]
        after = datetime.strptime(p["after"], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000 if "after" in p else -1e18
        for i in local_minima(sc, lambda r: math.hypot(r[1], r[2], r[3])):
            if sc[i][0] >= after:
                windows.append(("periapsis", sc[i][0], p["window_h"], p["step"]))
    for body, f in tr.get("flybys", {}).items():
        brow = bodies[body]
        def dist(r, brow=brow):
            return math.dist(r[1:4], interp_body(brow, r[0]))
        near = [datetime.strptime(x, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000 for x in f.get("near", [])]
        for i in local_minima(sc, dist):
            if dist(sc[i]) < f["max_km"] and (not near or any(abs(sc[i][0] - n) < 2.5 * 86400e3 for n in near)):
                windows.append((f"{body}-flyby", sc[i][0], f["window_h"], f["step"]))

    fine, body_fine = [], {k: [] for k in bodies}
    for t0, t1, step in tr.get("extra_windows", []):
        print(f"[{mission}] {name} extra window {t0} .. {t1} @ {step}", flush=True)
        _, rows = horizons(cmd, center, t0, t1, step)
        fine += rows
        out["windows"].append({"track": name, "kind": "extra", "from": t0, "to": t1, "step": step, "samples": len(rows)})
    for kind, t, wh, step in sorted(windows, key=lambda w: w[1]):
        t0, t1 = ms_to_str(t - wh * 3600e3), ms_to_str(t + wh * 3600e3)
        print(f"[{mission}] {name} {kind} window {t0} .. {t1} @ {step}", flush=True)
        _, rows = horizons(cmd, center, t0, t1, step)
        fine += rows
        out["windows"].append({"track": name, "kind": kind, "approxMs": t, "from": t0, "to": t1, "step": step, "samples": len(rows)})
        body = kind[:-len("-flyby")] if kind.endswith("-flyby") else None
        f = tr.get("flybys", {}).get(body) if body else None
        if f and "core_h" in f:
            # the path bends within minutes of closest approach: 1-minute samples, centred on the closest 5-minute sample,
            # for the spacecraft AND the body flown past (a moon moves tens of km per minute)
            tmin = min(rows, key=lambda r: math.dist(r[1:4], interp_body(bodies[body], r[0])))[0]
            c0, c1 = ms_to_str(tmin - f["core_h"] * 3600e3), ms_to_str(tmin + f["core_h"] * 3600e3)
            print(f"[{mission}] {name} {kind}-core {c0} .. {c1} @ {f['core_step']}", flush=True)
            _, core = horizons(cmd, center, c0, c1, f["core_step"])
            fine += core
            _, bcore = horizons(tr["bodies"][body]["command"], center, c0, c1, f["core_step"])
            body_fine[body] += bcore
            out["windows"].append({"track": name, "kind": kind + "-core", "approxMs": tmin, "from": c0, "to": c1, "step": f["core_step"], "samples": len(core)})

    def merge(base, extra):
        m = {round(r[0]): r for r in base}
        for r in extra:
            m[round(r[0])] = r
        return [m[k] for k in sorted(m)]
    out["bodies"][name] = pack(merge(sc, fine))
    for bname, rows in bodies.items():
        out["bodies"][bname] = pack(merge(rows, body_fine[bname]))
    print(f"[{mission}] {name}: {len(out['bodies'][name])} samples, {len(windows)} windows", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mission", choices=sorted(MISSIONS))
    ap.add_argument("--out", default="frontend/public/missions")
    a = ap.parse_args()
    cfg = MISSIONS[a.mission]
    PRECISION.update(cfg.get("precision", {}))
    out = {"mission": a.mission, "title": cfg["title"], "source": "JPL Horizons API (https://ssd.jpl.nasa.gov/horizons/)",
           "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
           "frame": "ecliptic J2000 (ICRF); each body's centre is listed in 'frames' (500@10 = Sun, 500@599 = Jupiter, 500@699 = Saturn)",
           "units": "time: Unix ms UT; position km; velocity km/s", "columns": ["tMs", "x", "y", "z", "vx", "vy", "vz"],
           "interpolation": "cubic Hermite on position + velocity", "bodies": {}, "frames": {}, "headers": {}, "windows": []}
    for tr in cfg["tracks"]:
        fetch_track(a.mission, tr, out)
    d = Path(a.out) / a.mission
    d.mkdir(parents=True, exist_ok=True)
    (d / "trajectory.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    sizes = ", ".join(f"{k} {len(v)}" for k, v in out["bodies"].items())
    print(f"[{a.mission}] wrote {d / 'trajectory.json'}: {sizes}; {len(out['windows'])} windows, {(d / 'trajectory.json').stat().st_size / 1e6:.2f} MB")

if __name__ == "__main__":
    main()
