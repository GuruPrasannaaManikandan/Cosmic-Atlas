"""
End-to-end check of the Mars expedition: the opening flight (kept as it is) and the post-touchdown experience.

Checkpoints (screenshots): departure, cruise, approach, entry, parachute / powered descent (Relive flight), then in the
Unity player: carrier descent, touchdown (establishing view), ramp opening, THEIA deployment, THEIA close-up ('ready'),
exploration, driving over uneven ground.

Measured from the player's own report (pose): each wheel's gap to the RENDERED surface (+ floating / - sunk), the
camera's clearance above the ground, a clear line of sight to THEIA, THEIA's height on screen.

Usage: python scripts/e2e/mars_landing_check.py [--site victoria-crater] [--out docs/transformation/mars-landing/after]
       [--width 1600 --height 900] [--tag victoria]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

POSE = "window.__marsBridge && window.__marsBridge.last.pose"


async def wait_for(page, expr, secs, poll=0.25):
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            if await page.evaluate(f"() => !!({expr})"):
                return True
        except Exception:
            pass
        await asyncio.sleep(poll)
    return False


async def main(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = {"site": a.site, "viewport": [a.width, a.height], "checks": [], "phases": {}, "errors": []}
    tag = a.tag or a.site

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + json.dumps(detail)[:300]) if detail != '' else ''}", flush=True)

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        ctx = await b.new_context(viewport={"width": a.width, "height": a.height})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1');localStorage.setItem('cosmic_academy_dismissed','1')}catch(e){}")
        page = await ctx.new_page()
        page.on("console", lambda m: rep["errors"].append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: rep["errors"].append("PAGEERROR " + str(e)[:200]))
        shot = lambda name: page.screenshot(path=str(out / f"{tag}_{name}.png"))
        await page.goto(a.base, wait_until="networkidle")
        await page.wait_for_function("() => window.__expedition && window.__store")
        await asyncio.sleep(2)

        # ── the opening flight (Relive engine): checkpoints at fractions of each phase
        await page.evaluate(f"() => window.__expedition.start('mars', '{a.site}')")
        await page.wait_for_function("() => window.__relive && window.__relive.clock.script", timeout=30000)
        await asyncio.sleep(1.5)
        phases = await page.evaluate("window.__relive.clock.script.phases.map(p => [p.id, p.t0, p.t1])")
        rep["flightPhases"] = [x[0] for x in phases]
        for pid, f in (("depart", 0.05), ("cruise", 0.5), ("approach", 0.6), ("entry", 0.4), ("landing", 0.15), ("landing", 0.6), ("landing", 0.95)):
            ph = next((x for x in phases if x[0] == pid), None)
            if not ph:
                continue
            t = ph[1] + (ph[2] - ph[1]) * f
            await page.evaluate(f"window.__relive.relive.pause(); window.__relive.relive.seekMet({t})")
            await asyncio.sleep(2.6)
            await shot(f"flight_{pid}_{int(f * 100)}")
        check("O1 the opening flight has its phases (departure, cruise, approach, entry, parachute and powered descent)", {"depart", "cruise", "approach", "entry", "landing"} <= set(rep["flightPhases"]), rep["flightPhases"])
        await page.evaluate("window.__relive.relive.play(); window.__expedition.skip()")

        # ── the Unity player: arrival, sampled until exploration
        ok = await wait_for(page, f"{POSE} && {POSE}.mode === 'Arrival'", 300)
        check("T0 the flight hands over to the carrier's arrival on the measured terrain", ok)
        seen = {}
        shots_taken = set()
        t0 = time.time()
        while time.time() - t0 < 90:
            pose = await page.evaluate(f"() => {POSE}")
            if not pose:
                await asyncio.sleep(0.2)
                continue
            ph = pose.get("arrivalPhase") or ("explore" if pose.get("mode") == "Explore" else pose.get("mode"))
            rec = seen.setdefault(ph, {"n": 0, "gapMin": None, "gapMax": None, "camGroundMin": None, "sightFalse": 0, "sightN": 0, "screenMin": None, "screenMax": None})
            rec["n"] += 1
            for k_in, k_min, k_max in (("wheelGapMin", "gapMin", None), ("wheelGapMax", None, "gapMax")):
                v = pose.get(k_in)
                if v is None:
                    continue
                if k_min:
                    rec[k_min] = v if rec[k_min] is None else min(rec[k_min], v)
                if k_max:
                    rec[k_max] = v if rec[k_max] is None else max(rec[k_max], v)
            if pose.get("camGround") is not None:
                rec["camGroundMin"] = pose["camGround"] if rec["camGroundMin"] is None else min(rec["camGroundMin"], pose["camGround"])
            if "camSight" in pose:
                rec["sightN"] += 1
                rec["sightFalse"] += 0 if pose["camSight"] else 1
            if pose.get("theiaScreen") is not None and ph in ("deploy", "ready", "explore"):
                v = pose["theiaScreen"]
                rec["screenMin"] = v if rec["screenMin"] is None else min(rec["screenMin"], v)
                rec["screenMax"] = v if rec["screenMax"] is None else max(rec["screenMax"], v)
            at = pose.get("arrivalT", 1)
            for name, cond in (("arr_descent", ph == "descent" and at > 0.15), ("arr_touchdown", ph == "touchdown" and rec["n"] > 6),
                               ("arr_door", ph == "door" and rec["n"] > 6), ("arr_deploy", ph == "deploy" and rec["n"] > 14),
                               ("arr_ready_closeup", ph == "ready" and rec["n"] > 8), ("arr_ready_handover", ph == "ready" and rec["n"] > 19),
                               ("explore_start", ph == "explore" and rec["n"] > 4)):
                if cond and name not in shots_taken:
                    shots_taken.add(name)
                    await shot(name)
            if ph == "explore" and rec["n"] > 6:
                break
            await asyncio.sleep(0.2)
        rep["phases"] = seen
        arrival = [k for k in ("descent", "touchdown", "door", "deploy", "ready") if k in seen]
        check("T1 the arrival plays descent -> touchdown -> ramp -> deployment -> close-up -> exploration", arrival == ["descent", "touchdown", "door", "deploy", "ready"] and "explore" in seen, list(seen.keys()))

        # ── drive over the terrain: forward, turns, back (wheel contact on uneven ground, the chase camera)
        canvas = await page.query_selector("#mars-canvas")
        box = await canvas.bounding_box()
        await page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.6)
        drive = {"gapMin": 9, "gapMax": -9, "sightFalse": 0, "n": 0, "camGroundMin": 99, "screenMin": 1, "pitchMax": 0, "rollMax": 0, "dist": 0}
        x0 = None
        for keys, secs in ((["KeyW", "ShiftLeft"], 5), (["KeyW", "KeyD"], 3), (["KeyW"], 4), (["KeyW", "KeyA"], 4), (["KeyW", "ShiftLeft"], 5)):
            for k in keys:
                await page.keyboard.down(k)
            t1 = time.time()
            while time.time() - t1 < secs:
                pz = await page.evaluate(f"() => {POSE}")
                if pz and pz.get("wheelGapMin") is not None:
                    if x0 is None:
                        x0 = (pz["x"], pz["z"])
                    drive["n"] += 1
                    drive["gapMin"] = min(drive["gapMin"], pz["wheelGapMin"]); drive["gapMax"] = max(drive["gapMax"], pz["wheelGapMax"])
                    drive["sightFalse"] += 0 if pz.get("camSight", True) else 1
                    drive["camGroundMin"] = min(drive["camGroundMin"], pz.get("camGround") or 99)
                    drive["screenMin"] = min(drive["screenMin"], pz.get("theiaScreen") or 0)
                    drive["pitchMax"] = max(drive["pitchMax"], abs(pz.get("pitchDeg", 0))); drive["rollMax"] = max(drive["rollMax"], abs(pz.get("rollDeg", 0)))
                    drive["dist"] = ((pz["x"] - x0[0]) ** 2 + (pz["z"] - x0[1]) ** 2) ** 0.5
                await asyncio.sleep(0.15)
            for k in keys:
                await page.keyboard.up(k)
            await shot(f"drive_{len([s for s in shots_taken if s.startswith('drive')])}")
            shots_taken.add(f"drive_{time.time()}")
        rep["drive"] = drive

        # ── acceptance
        # from the close-up on (during deployment THEIA is on the bay floor and the ramp, 0.85 m above the terrain)
        ground = {k: v for k, v in seen.items() if k in ("ready", "explore") and v["gapMin"] is not None}
        gmin = min([v["gapMin"] for v in ground.values()] + [drive["gapMin"]])
        gmax = max([v["gapMax"] for v in ground.values()] + [drive["gapMax"]])
        check("G1 every wheel touches the rendered ground once THEIA is off the ramp and while driving (gap within +-3 cm)", drive["n"] > 20 and -0.03 <= gmin and gmax <= 0.03, {"minGapM": round(gmin, 3), "maxGapM": round(gmax, 3), "driveSamples": drive["n"], "pitchMaxDeg": round(drive["pitchMax"], 1), "rollMaxDeg": round(drive["rollMax"], 1)})
        check("G2 THEIA actually drove over the terrain (not a static pose)", drive["dist"] > 8, {"metres": round(drive["dist"], 1)})
        cgm = min([v["camGroundMin"] for v in seen.values() if v["camGroundMin"] is not None] + [drive["camGroundMin"]])
        check("C1 the camera never goes under or into the terrain (clearance >= 0.5 m)", drive["n"] > 20 and cgm >= 0.5, {"minClearanceM": round(cgm, 2)})
        sf = sum(v["sightFalse"] for k, v in seen.items() if k in ("deploy", "ready", "explore")) + drive["sightFalse"]
        sn = sum(v["sightN"] for k, v in seen.items() if k in ("deploy", "ready", "explore")) + drive["n"]
        check("C2 THEIA is in clear view (no terrain between camera and rover) after deployment and while driving (>= 97 % of samples)", sn > 0 and sf / sn <= 0.03, {"blocked": sf, "samples": sn})
        rd = seen.get("ready", {})
        check("V1 the close-up shows THEIA large on screen (>= 25 % of the height)", (rd.get("screenMax") or 0) >= 0.25, {"readyMax": rd.get("screenMax")})
        check("V2 THEIA stays clearly visible while exploring (>= 8 % of the screen height)", drive["n"] > 20 and drive["screenMin"] >= 0.08, {"min": round(drive["screenMin"], 3)})
        rep["errors"] = [e for e in rep["errors"] if "favicon" not in e]
        check("Z1 no console errors", not rep["errors"], rep["errors"][:4])
        await b.close()
    (out / f"{tag}_report.json").write_text(json.dumps(rep, indent=1))
    n_ok = sum(c["pass"] for c in rep["checks"])
    print(f"{n_ok}/{len(rep['checks'])} passed")
    return 0 if n_ok == len(rep["checks"]) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--site", default="victoria-crater")
    ap.add_argument("--out", default="docs/transformation/mars-landing/after")
    ap.add_argument("--tag", default="")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=900)
    sys.exit(asyncio.run(main(ap.parse_args())))
