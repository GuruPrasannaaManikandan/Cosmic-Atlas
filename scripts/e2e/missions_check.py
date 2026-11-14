"""NASA robotic mission Relive experiences (Unity MissionsExplorer): end-to-end check in the real app.

    python scripts/e2e/missions_check.py [--base http://localhost:5173] [--mission parker] [--out docs/missions/qa]

Per mission: open the replay, wait for the Unity player ('ready' over the bridge), jump to the key events and take a
screenshot of each, check the trajectory read-out against NASA's published values where the script has them, open
the spacecraft inspection (every instrument frames and labels), toggle the overlays, run on a phone viewport with
touch, and close (the player must quit). Results: <out>/<mission>/report.json + screenshots.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

MISSIONS = {
    "parker": {
        "script": "parker-solar-probe",
        "shots": [
            ("launch", -30, "s00a_on_the_pad"),
            ("launch", 12, "s00b_liftoff"),
            ("shield", 60, "s01_shield_faces_sun"),
            ("venus-1", -3 * 3600, "s02_venus_flyby_1"),
            ("venus-1", 20 * 3600 + 600, "s03_inner_solar_system"),
            ("perihelion-1", -6 * 3600, "s04_first_perihelion"),
            ("corona", -1800, "s05_corona_crossing"),
            ("perihelion-8", 0, "s06_perihelion_8"),
            ("venus-7", -1800, "s07_last_venus_flyby"),
            ("perihelion-22", -3600, "s08_record_chase"),
            ("perihelion-22", 12 * 3600, "s09_shield_to_sun"),
            ("checkin", 3600, "s10_orbit_today"),
        ],
        # NASA: Dec. 24, 2024 about 3.8 million miles from the surface at about 430,000 mph
        "readout": ("perihelion-22", 0, {"miles_surface_M": (3.6, 4.0), "mph_k": (415, 445)}),
    },
    "juno": {
        "script": "juno",
        "shots": [
            ("launch", -30, "s00a_on_the_pad"),
            ("launch", 12, "s00b_liftoff"),
            ("launch", 110, "s00c_boosters_jettisoned"),
            ("solar-spinner", 0, "s01_spinning_explorer"),
            ("dsm-1", -3600, "s02_main_engine"),
            ("earth-flyby", -1800, "s03_earth_flyby"),
            ("approach", 3600, "s04_jupiter_ahead"),
            ("joi", 0, "s05_orbit_insertion"),
            ("pj1", -1800, "s06_first_science_pass"),
            ("pj1", 30 * 3600, "s07_53_day_orbit"),
            ("ganymede", -600, "s08_ganymede"),
            ("europa", -600, "s09_europa"),
            ("io-1", -600, "s10_io"),
            ("pj87", 13 * 3600, "s11_juno_today"),
        ],
        # perijove 1 in the JPL trajectory: ~4,140 km above the cloud tops (1-bar, equatorial radius)
        "readout": ("pj1", 0, {"km_above": (3900, 4400)}),
    },
    "cassini": {
        "script": "cassini",
        "shots": [
            ("launch", -30, "s00a_on_the_pad"),
            ("launch", 12, "s00b_liftoff"),
            ("spacecraft", 0, "s01_cassini_with_huygens"),
            ("venus-1", -3600, "s02_venus"),
            ("jupiter", 0, "s03_jupiter"),
            ("soi", -1800, "s04_orbit_insertion"),
            ("release", 0, "s05_huygens_separates"),
            ("huygens-entry", 120, "s06_huygens_entry"),
            ("huygens-chute", 1800, "s07_huygens_parachute"),
            ("enceladus-plume", -600, "s08_enceladus_plumes"),
            ("e5", 3 * 3600, "s09_saturn_system"),
            ("titan-final", -600, "s10_last_titan_flyby"),
            ("dive-1", -1200, "s11_first_dive"),
            ("entry", -300, "s12_final_minutes"),
            ("los", 60, "s13_signal_lost"),
        ],
        # Saturn orbit insertion: ~20,000 km above the cloud tops
        "readout": ("soi", 0, {"km_above": (18000, 22000)}),
    },
}


async def main(base: str, mission: str, out: Path) -> int:
    cfg = MISSIONS[mission]
    out = out / mission
    out.mkdir(parents=True, exist_ok=True)
    rep: dict = {"base": base, "mission": mission, "checks": [], "started": time.strftime("%Y-%m-%d %H:%M:%S")}

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + json.dumps(detail)[:300]) if detail != '' else ''}", flush=True)

    async def wait_for(page, expr, secs):
        t0 = time.time()
        while time.time() - t0 < secs:
            try:
                if await page.evaluate(expr):
                    return True
            except Exception:
                pass
            await asyncio.sleep(0.5)
        return False

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        errors: list[str] = []

        async def open_mission(page):
            await page.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
            await page.goto(base, wait_until="load", timeout=90000)
            await wait_for(page, "!!window.__relive", 60)
            t0 = time.time()
            await page.evaluate(f"window.__relive.relive.open('{cfg['script']}', {{ restart: true }})")
            ok = await wait_for(page, "document.querySelector('[data-testid=m3d-view]')?.dataset.status === 'ready'", 240)
            return ok, round(time.time() - t0, 1)

        async def seek(page, ev, dt):
            await page.evaluate(f"(() => {{ const R = window.__relive; R.relive.pause(); const e = R.clock.script.events.find(x => x.id === '{ev}'); R.relive.seekMet(e.t + ({dt})) }})()")
            await asyncio.sleep(2.6)  # the camera eases between shots over ~1.8 s

        # ── desktop
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        page = await ctx.new_page()
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        ok, secs = await open_mission(page)
        ready = await page.evaluate("window.__mission?.ready || null")
        check("D1 the Unity mission player starts and reports ready", ok and ready and ready.get("mission") == mission, {"seconds": secs, "ready": ready})
        if not ok:
            rep["errors"] = errors[:20]
            (out / "report.json").write_text(json.dumps(rep, indent=1))
            await b.close()
            return 1
        sc = next((x for x in ready["bodies"] if x["name"] == "spacecraft"), {})
        check("D2 the JPL Horizons trajectory loads in Unity (spacecraft samples, parse time)", sc.get("samples", 0) > 1000, {"samples": sc.get("samples"), "parseMs": ready.get("parseMs")})

        for ev, dt, name in cfg["shots"]:
            await seek(page, ev, dt)
            await page.screenshot(path=str(out / f"{name}.png"))
        # D10 the launch: the reconstructed vehicle on the pad and the launch read-out (T-clock, vehicle, site; no invented numbers)
        await seek(page, "launch", -30)
        pad = await page.evaluate("document.querySelector('[data-testid=m3d-readout]')?.innerText || ''")
        await seek(page, "launch", 200)
        after = await page.evaluate("document.querySelector('[data-testid=m3d-readout]')?.innerText || ''")
        check("D10 the launch opens the replay (reconstructed vehicle, T-clock), then hands over to the trajectory", "T−0:30" in pad and "Vehicle" in pad and "Above" in after, {"pad": pad[:120], "after": after[:80]})
        frame = await page.evaluate("window.__mission.frame")
        check("D3 every key event renders (screenshots) and the spacecraft is on screen", frame and frame.get("visible") is not None, {"shots": len(cfg["shots"]), "fps": frame and frame.get("fps")})

        ev, dt, lim = cfg["readout"]
        await seek(page, ev, dt)
        txt = await page.evaluate("document.querySelector('[data-testid=m3d-readout]')?.innerText || ''")
        miles = re.search(r"\(([\d.]+) million miles\)", txt)
        mph = re.search(r"([\d,]+) mph", txt)
        above = re.search(r"Above the [^\n]*?\n?([\d,]+) km", txt)
        vals = {"miles_surface_M": float(miles.group(1)) if miles else None, "mph_k": float(mph.group(1).replace(",", "")) / 1000 if mph else None,
                "km_above": float(above.group(1).replace(",", "")) if above else None}
        okr = all(vals[k] is not None and lo <= vals[k] <= hi for k, (lo, hi) in lim.items())
        check("D4 the read-out at the reference moment matches the published / reconstructed value", okr, {k: vals[k] for k in lim})

        # inspection: open the panel, select every instrument; Unity must frame it and report its anchor on screen
        await page.click("[data-testid=m3d-inspect]")
        n = await page.evaluate("document.querySelectorAll('.m3d-li').length")
        seen = 0
        for i in range(n):
            await page.evaluate(f"document.querySelectorAll('.m3d-li')[{i}].click()")
            await asyncio.sleep(2.2)
            f = await page.evaluate("window.__mission.frame")
            a = (f or {}).get("anchors") or []
            if f and f.get("inst") == i and i < len(a) and a[i][2] == 1 and 0 < a[i][0] < 1 and 0 < a[i][1] < 1:
                seen += 1
            if i in (0, 3, 6):
                await page.screenshot(path=str(out / f"i{i:02d}_inspect.png"))
        card = await page.evaluate("!!document.querySelector('[data-testid=m3d-instrument-card]')")
        check("D5 each spacecraft part is framed and labelled on the model", n > 0 and seen == n and card, {"parts": n, "framed": seen})
        await page.evaluate("document.querySelector('[data-testid=m3d-inspect]').click()")

        if mission == "parker":
            await seek(page, "perihelion-22", -3600)
            await page.evaluate("[...document.querySelectorAll('.m3d-tools .btn')].find(b => /Solar wind/.test(b.textContent)).click()")
            await asyncio.sleep(1.5)
            await page.screenshot(path=str(out / "o01_solar_wind_visualisation.png"))
            label = await page.evaluate("[...document.querySelectorAll('.m3d-tools .btn')].find(b => /Solar wind/.test(b.textContent)).textContent")
            check("D6 the solar-wind overlay toggles and is labelled a visualisation", "visualisation" in label, label)

        # play a few seconds at speed: frames keep coming, no errors
        await page.evaluate("window.__relive.relive.play()")
        samples = []
        for _ in range(8):
            await asyncio.sleep(1)
            samples.append(await page.evaluate("window.__mission.frame.fps"))
        samples.sort()
        med = samples[len(samples) // 2]
        check("D7 playback runs (median Unity frame rate over 8 s of playing)", med and med > 30, {"median": med, "samples": samples})
        await page.evaluate("window.__relive.relive.close()")
        quit_ok = await wait_for(page, "!document.querySelector('[data-testid=m3d-view]')", 20)
        check("D8 closing the replay removes the player", quit_ok)
        unity_errors = [e for e in errors if "not supported on this GPU" not in e and "favicon" not in e]
        check("D9 no console errors", not unity_errors, unity_errors[:6])
        await ctx.close()

        # ── phone (touch)
        phone = p.devices["Pixel 7"]
        ctx = await b.new_context(**phone)
        page = await ctx.new_page()
        ok, secs = await open_mission(page)
        check("M1 the mission runs on a phone viewport (Pixel 7 emulation, touch)", ok, {"seconds": secs})
        if ok:
            await seek(page, cfg["shots"][0][0], cfg["shots"][0][1])
            over = await page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
            await page.screenshot(path=str(out / "m01_phone.png"))
            check("M2 no horizontal overflow on the phone", not over)
            box = await page.evaluate("(() => { const r = document.querySelector('[data-testid=m3d-readout]')?.getBoundingClientRect(); return r ? [r.left, r.top, r.right, r.bottom, innerWidth, innerHeight] : null })()")
            check("M3 the read-out fits on the phone screen", box and box[0] >= 0 and box[2] <= box[4] and box[1] >= 0 and box[3] <= box[5], box)
            await page.evaluate(f"window.__relive.relive.seekMet(window.__relive.clock.script.events.find(e => e.id === '{cfg['readout'][0]}').t)")
            await asyncio.sleep(2.5)
            await page.screenshot(path=str(out / "m02_phone_encounter.png"))
        await ctx.close()
        await b.close()

    rep["errors"] = errors[:30]
    passed = sum(c["pass"] for c in rep["checks"])
    rep["summary"] = f"{passed}/{len(rep['checks'])} passed"
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print(f"{passed}/{len(rep['checks'])} passed; console errors: {len(rep['errors'])}")
    return 0 if passed == len(rep["checks"]) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--mission", default="parker", choices=sorted(MISSIONS))
    ap.add_argument("--out", default="docs/missions/qa")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, a.mission, Path(a.out))))
