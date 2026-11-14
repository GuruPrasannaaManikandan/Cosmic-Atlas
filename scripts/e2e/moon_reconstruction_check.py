"""
Browser verification of the lunar exploration reconstruction (Neil, lighting, torch, landing, takeoff, discovery, audio).

  A  Neil: the fictional avatar is identified as Neil (never as Neil Armstrong), visible after egress
  B  Torch: on / off (button and T), beam width, a manual choice survives sunset, auto-on in the dark otherwise,
     real illumination (pixels brighter where the beam falls), spotlight with shadows and physical falloff
  C  Lighting: exposure metered from the Sun's elevation (no ambient boost: ambient stays 0.03), shadows stay dark
  D  Landing: approach -> powered descent -> touchdown -> Neil steps out; never "Touchdown" while the lander is up
  E  Takeoff: "Engines starting" -> "Liftoff · N m" -> the return flight; the Moon below stays opaque (no black void)
  F  Rendering: no large black holes in the lit terrain views
  G  Discovery: compact card (Neil discovered, mission, purpose, why it matters, Inspect), Inspect opens the record
  H  Audio: Moon medium = no wind / dust / external engine; suit fan and breathing only (contact path)

Usage: python scripts/e2e/moon_reconstruction_check.py --base http://localhost:5173 --out docs/qa/moon-reconstruction
"""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

SU = "window.__surface.state()"
DBG = "window.__surface.debug"
SITE = "apollo-15"


def stats(png: bytes, box=None):
    im = Image.open(io.BytesIO(png)).convert("L")
    if box:
        w, h = im.size
        im = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    px = list(im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata())
    n = len(px)
    return {"mean": round(sum(px) / n, 1), "black": round(sum(1 for v in px if v < 6) / n, 3), "dark": round(sum(1 for v in px if v < 25) / n, 3)}


async def wait_for(page, js, timeout, step=0.25):
    for _ in range(int(timeout / step)):
        try:
            if await page.evaluate(js):
                return True
        except Exception:
            pass
        await asyncio.sleep(step)
    return False


async def main(base: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rep = {"checks": [], "errors": [], "metrics": {}}

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "pass": bool(ok), "detail": detail if isinstance(detail, (dict, list)) else str(detail)[:400]})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + json.dumps(detail)[:260]) if detail != '' else ''}", flush=True)

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script("try{localStorage.setItem('cosmic_academy_dismissed','1');localStorage.setItem('abnf.opening.seen','1');sessionStorage.removeItem('abnf.moon.torch')}catch(e){}")
        page = await ctx.new_page()
        page.on("console", lambda m: rep["errors"].append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: rep["errors"].append("PAGEERROR " + str(e)[:200]))

        async def shot(name):
            png = await page.screenshot(type="png")
            Image.open(io.BytesIO(png)).convert("RGB").save(out / f"{name}.jpg", quality=84)
            return png

        light = lambda: page.evaluate(f"() => {DBG}.lighting && {DBG}.lighting()")
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store && window.__expedition")
        await page.mouse.click(5, 450)  # a user gesture: unlocks the audio context
        await asyncio.sleep(2)

        # ------------------------------------------------------------ D: approach + landing
        await page.evaluate(f"() => window.__expedition.start('moon', '{SITE}')")
        await asyncio.sleep(1.5)
        phases = await page.evaluate("window.__relive.clock.script.phases.map(p => [p.id, p.t0, p.t1])")
        rep["metrics"]["outboundPhases"] = [ph[0] for ph in phases]
        last = phases[-1]
        for f in (0.2, 0.75):
            t = last[1] + (last[2] - last[1]) * f
            await page.evaluate(f"window.__relive.relive.pause(); window.__relive.relive.seekMet({t})")
            await asyncio.sleep(2.6)
            png = await shot(f"m01_approach_{last[0]}_{int(f * 100)}")
            rep["metrics"][f"approach_{int(f * 100)}"] = stats(png, (0, 0.5, 1, 1))
        await page.evaluate("window.__relive.relive.play()")
        await page.evaluate("window.__expedition.skip()")
        ok = await wait_for(page, "document.querySelector('[data-testid=surface-lander]')?.dataset.phase === 'descent'", 40)
        check("D1 the expedition ends with the lander descending onto the site (not a cut)", ok)
        samples, early = [], []
        shots_at = {"m02_descent_high": 150, "m03_descent_low": 15}
        taken = set()
        t_end = asyncio.get_event_loop().time() + 60
        while asyncio.get_event_loop().time() < t_end:
            s = await page.evaluate(f"() => ({{ phase: document.querySelector('[data-testid=surface-lander]')?.dataset.phase ?? 'parked', text: document.querySelector('[data-testid=lander-status]')?.textContent ?? '', alt: {SU}.landerAlt, hidden: {SU}.lander.phase !== 'parked' }})")
            samples.append(s)
            for name, alt in shots_at.items():
                if name not in taken and s["phase"] == "descent" and s["alt"] < alt:
                    taken.add(name)
                    await shot(name)
            if "Touchdown" in s["text"] and "m04_touchdown" not in taken:
                taken.add("m04_touchdown")
                await shot("m04_touchdown")
            if s["phase"] == "parked":
                break
            await asyncio.sleep(0.12)
        bad = [s for s in samples if "Touchdown" in s["text"] and s["alt"] > 0.3]
        alts = [round(s["alt"]) for s in samples if s["phase"] == "descent"]
        check("D2 powered descent shows the real height, falling to the ground", len(alts) > 5 and alts[0] > 100 and min(alts) <= 1 and any("Powered descent" in s["text"] for s in samples), {"first": alts[:3], "last": alts[-3:]})
        check("D3 no 'Touchdown' message while the lander is still above the ground", not bad and any("Touchdown" in s["text"] for s in samples), {"violations": bad[:3]})
        check("D4 Neil steps out only after touchdown (hidden through the descent)", all(s["hidden"] for s in samples if s["phase"] == "descent"))
        await wait_for(page, f"!{SU}.intro && {SU}.lander.phase === 'parked'", 20)
        await asyncio.sleep(1.5)
        await shot("m05_neil_after_egress")

        # ------------------------------------------------------------ A: Neil
        head = await page.locator(".surf-top").inner_text()
        scr = await page.evaluate(f"() => {DBG}.astronautScreen && {DBG}.astronautScreen()")
        check("A1 the avatar is presented as Neil, the lunar explorer (no Armstrong in his identity)", "NEIL" in head and "ARMSTRONG" not in head.upper(), head.split("\n")[0][:120])
        check("A2 Neil is on screen in the third-person view after egress", bool(scr) and scr.get("visible") and scr.get("heightFrac", 0) > 0.1, scr)

        # ------------------------------------------------------------ H: audio on the Moon
        await asyncio.sleep(1)
        au = await page.evaluate("() => window.__planetaryAudio && ({ owner: window.__planetaryAudio.stats.owner(), medium: window.__planetaryAudio.stats.medium, levels: { ...window.__planetaryAudio.stats.levels } })")
        lv = (au or {}).get("levels", {})
        check("H1 Moon soundscape: no wind, dust or external engine; Neil's suit (fan + breathing) only", bool(au) and au["owner"] == "moon-surface" and au["medium"] == "moon" and lv.get("wind", 0) == 0 and lv.get("dust", 0) == 0 and lv.get("engine", 0) == 0 and (lv.get("suit", 0) > 0 or lv.get("breath", 0) > 0), au)
        rep["metrics"]["audio_moon"] = au

        # ------------------------------------------------------------ C: lighting at the landing-time Sun
        L0 = await light()
        png = await shot("m06_lighting_day")
        st_day = stats(png, (0, 0.45, 1, 0.95))
        rep["metrics"]["lighting_day"] = {**L0, "frame": st_day}
        check("C1 exposure is metered from the low Sun (not a fixed exposure, not an ambient boost)", L0["sunUp"] and L0["exposure"] > 1.0 and L0["sunElDeg"] < 30, L0)
        check("C2 the sunlit ground is readable and shadows remain dark", st_day["mean"] > 45 and st_day["dark"] > 0.002, st_day)

        # ------------------------------------------------------------ B: torch
        tog = page.get_by_test_id("torch-toggle")
        check("B1 an unobtrusive torch control is in the top actions", await tog.count() == 1, await tog.inner_text() if await tog.count() else "")
        await tog.click()
        await asyncio.sleep(0.8)
        L1 = await light()
        check("B2 switching the torch on lights a shadow-casting spotlight from Neil's helmet with physical falloff", L1["torch"]["intensity"] > 100 and L1["torch"]["castShadow"] and L1["torch"]["decay"] == 2 and L1["torch"]["distance"] == 60, L1["torch"])
        await page.get_by_test_id("torch-beam").click()
        await asyncio.sleep(0.6)
        L2 = await light()
        check("B3 the beam is adjustable (wide -> narrow)", abs(L2["torch"]["angle"] - 0.33) < 1e-6 and L2["torch"]["intensity"] > L1["torch"]["intensity"], {"angle": L2["torch"]["angle"], "intensity": L2["torch"]["intensity"]})
        await page.get_by_test_id("torch-beam").click()
        await page.keyboard.press("KeyT")
        await asyncio.sleep(0.8)
        L3 = await light()
        su = await page.evaluate(f"() => {SU}.torch")
        check("B4 T switches it off; the choice is manual", L3["torch"]["intensity"] < 2 and not L3["torch"]["visible"] and su["manual"] and not su["on"], su)

        # night: the Sun below the horizon (half a synodic month after the landing-time daylight)
        day_ms = (await page.evaluate(f"() => {DBG}.terrain()"))["daylightMs"]
        night_ms = day_ms + 14.77 * 86400000
        await page.evaluate(f"() => window.__store.getState().setSim({night_ms})")
        await asyncio.sleep(2.5)
        Ln = await light()
        su = await page.evaluate(f"() => {SU}.torch")
        check("B5 a manual 'off' is not overridden at night", not Ln["sunUp"] and not su["on"], {"sunEl": Ln["sunElDeg"], "torch": su})
        off_png = await shot("m07_night_torch_off")
        await page.keyboard.press("KeyT")
        await asyncio.sleep(1.2)
        on_png = await shot("m08_night_torch_on")
        beam = (0.3, 0.5, 0.45, 0.68)  # the regolith beside Neil, where the beam falls (not his own suit)
        s_off, s_on = stats(off_png, beam), stats(on_png, beam)
        rep["metrics"]["torch_night"] = {"off": s_off, "on": s_on, "lighting": await light()}
        check("B6 the torch really illuminates the ground in front of Neil at night", s_on["mean"] > s_off["mean"] + 8, {"off": s_off["mean"], "on": s_on["mean"]})
        sky = (0.0, 0.0, 1.0, 0.18)
        check("B7 no visible beam in the vacuum (the sky stays black with the torch on)", abs(stats(on_png, sky)["mean"] - stats(off_png, sky)["mean"]) < 3, {"skyOff": stats(off_png, sky)["mean"], "skyOn": stats(on_png, sky)["mean"]})
        # automatic: a non-manual torch switches itself on after sunset
        await page.evaluate(f"() => {{ const S = window.__surface.state(); S.set({{ torch: {{ on: false, manual: false, beam: 'wide' }} }}); window.__store.getState().setSim({day_ms}) }}")
        await asyncio.sleep(2)
        auto_day = await page.evaluate(f"() => {SU}.torch.on")
        await page.evaluate(f"() => window.__store.getState().setSim({night_ms})")
        await asyncio.sleep(2)
        auto_night = await page.evaluate(f"() => {SU}.torch")
        check("B8 the torch turns itself on in the dark when the user has not chosen", not auto_day and auto_night["on"] and not auto_night["manual"], {"day": auto_day, "night": auto_night})
        await page.evaluate(f"() => window.__store.getState().setSim({day_ms})")
        await asyncio.sleep(2)

        # ------------------------------------------------------------ G: discovery
        objs = (await page.evaluate(f"() => {DBG}.terrain()"))["objects"]
        undiscovered = await page.evaluate(f"() => {SU}.discovered")
        tgt = next((o for o in objs if o["id"] not in undiscovered and "alsep" in o["id"]), None) or next(o for o in objs if o["id"] not in undiscovered)
        await page.evaluate(f"() => {DBG}.teleport({tgt['x'] - 3}, {tgt['z'] - 1})")
        ok = await wait_for(page, "!!document.querySelector('[data-testid=discovery-card]')", 6)
        card = await page.get_by_test_id("discovery-card").inner_text() if ok else ""
        await shot("m09_discovery_card")
        check("G1 approaching hardware shows Neil's compact discovery card (name, mission, purpose, why it matters, Inspect)", ok and "NEIL DISCOVERED" in card and "APOLLO" in card and "Why it matters" in card and "Inspect" in card, {"object": tgt["id"], "card": card[:300]})
        if ok:
            await page.get_by_test_id("discovery-inspect").click()
            await asyncio.sleep(1.5)
            panel = await page.locator(".discovery").inner_text() if await page.locator(".discovery").count() else ""
            check("G2 Inspect opens the record of that instrument", await page.evaluate(f"() => {SU}.panel && {SU}.panel.objectId") == tgt["id"], panel[:120])
            await page.get_by_test_id("torch-toggle").click()
            await asyncio.sleep(1)
            Li = await light()
            d = ((Li["torch"]["target"][0] - tgt["x"]) ** 2 + (Li["torch"]["target"][2] - tgt["z"]) ** 2) ** 0.5
            check("G3 while inspecting, the torch is aimed at the instrument", Li["torch"]["intensity"] > 100 and d < 0.6, {"targetOffsetM": round(d, 2)})
            await shot("m10_inspect_with_torch")
            await page.keyboard.press("Escape")
            await asyncio.sleep(0.6)

        # ------------------------------------------------------------ E: takeoff + return
        await page.get_by_test_id("return-to-orbit").click()
        seen, took = [], set()
        for i in range(120):
            s = await page.evaluate(f"() => ({{ phase: document.querySelector('[data-testid=surface-lander]')?.dataset.phase ?? null, text: document.querySelector('[data-testid=lander-status]')?.textContent ?? '', alt: {SU}.landerAlt, relive: document.querySelector('[data-testid=relive-root]')?.dataset.kind ?? null }})")
            seen.append(s)
            if s["phase"] == "ascent" and s["alt"] > 20 and "m11_liftoff" not in took:
                took.add("m11_liftoff")
                await shot("m11_liftoff")
            if s["relive"]:
                break
            await asyncio.sleep(0.15)
        check("E1 liftoff: 'Engines starting' then 'Liftoff · N m' with the real height", any("Engines starting" in s["text"] for s in seen) and any("Liftoff" in s["text"] and s["alt"] > 1 for s in seen), [s["text"][:50] for s in seen[::12]])
        ok = await wait_for(page, "!!window.__relive?.clock?.script && window.__relive.clock.script.kind === 'expedition'", 20)
        check("E2 the return flight takes over above the site", ok, "" if ok else await page.evaluate(f"() => ({{ lander: {SU}.lander, siteId: {SU}.siteId, surface: window.__store.getState().surfaceSiteId, exp: window.__expedition.state(), relive: !!window.__relive?.clock?.script }})"))
        await asyncio.sleep(2)
        rph = await page.evaluate("window.__relive.clock.script ? window.__relive.clock.script.phases.map(p => [p.id, p.t0, p.t1]) : []")
        rep["metrics"]["returnPhases"] = [r[0] for r in rph]
        voids = {}
        for ph in rph[:3]:
            for f in ((0.01, 0.04, 0.1, 0.3, 0.6) if ph[0] == 'ascent' else (0.1, 0.6)):
                t = ph[1] + (ph[2] - ph[1]) * f
                await page.evaluate(f"window.__relive.relive.pause(); window.__relive.relive.seekMet({t})")
                await asyncio.sleep(2.6)
                png = await shot(f"m12_return_{ph[0]}_{int(f * 100)}")
                voids[f"{ph[0]}_{int(f * 100)}"] = stats(png, (0, 0.6, 1, 1))
        rep["metrics"]["return_frames"] = voids
        first = [v for k, v in voids.items() if k.startswith("ascent")]
        check("E3 through the ascent the measured lunar surface stays in the frame below the craft (no black void)", bool(first) and all(v["black"] < 0.25 for v in first), first)
        await page.evaluate("window.__relive.relive.play()")

        rep["errors"] = [e for e in rep["errors"] if "favicon" not in e]
        check("Z1 no console errors", not rep["errors"], rep["errors"][:5])
        await b.close()
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    n_ok = sum(c["pass"] for c in rep["checks"])
    print(f"{n_ok}/{len(rep['checks'])} passed")
    return 0 if n_ok == len(rep["checks"]) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--out", default="docs/qa/moon-reconstruction")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, Path(a.out))))
