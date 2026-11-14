"""
Mobile behaviour in Chromium's mobile emulation (mobile user agent, touch, small viewports). Touch input is sent as
pointer events with pointerType 'touch' (what a phone's browser delivers). NOT a physical device.

  M1 Mars (Unity): the on-screen joystick replaces the keyboard legend on a touch device
  M2 pushing the joystick forward drives THEIA forward (pose distance), pushing it sideways steers (heading)
  M3 a two-finger pinch on the Mars view changes the Unity camera distance
  M4 Moon: a two-finger pinch changes the follow-camera distance
  L1 the surface header is compact on a 360 x 640 phone (<= 28 % of the height)
  L2 the Missions dialog keeps the selected tab inside the viewport on a 360 px phone
  L3 the Solar System object list starts closed on a portrait tablet (768 x 1024)
  C1 a second visit to Mars does not download the Unity player again

Usage: python scripts/e2e/mobile_touch_check.py [--base http://localhost:5173] [--out docs/deployment/mobile]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

POSE = "window.__marsBridge && window.__marsBridge.last.pose"
TOUCH = """(a) => { const el = document.elementFromPoint(a.x, a.y) || document.body;
  el.dispatchEvent(new PointerEvent(a.type, { pointerId: a.id, pointerType: 'touch', isPrimary: a.id === 11, clientX: a.x, clientY: a.y, bubbles: true, cancelable: true, buttons: a.type === 'pointerup' ? 0 : 1 }));
  return el.className && el.className.baseVal === undefined ? String(el.className).slice(0, 40) : el.tagName }"""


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


async def touch(page, type_, pid, x, y, target=None):
    if target:  # dispatch on a fixed element (pointer capture semantics: moves keep going to the element pressed)
        return await page.evaluate("""(a) => { const el = document.querySelector(a.sel); el.dispatchEvent(new PointerEvent(a.type, { pointerId: a.id, pointerType: 'touch', isPrimary: a.id === 11, clientX: a.x, clientY: a.y, bubbles: true, cancelable: true, buttons: a.type === 'pointerup' ? 0 : 1 })); return a.sel }""", {"type": type_, "id": pid, "x": x, "y": y, "sel": target})
    return await page.evaluate(TOUCH, {"type": type_, "id": pid, "x": x, "y": y})


async def pinch(page, sel, cx, cy, d0, d1, steps=12):
    for pid, s in ((11, -1), (12, 1)):
        await touch(page, "pointerdown", pid, cx + s * d0 / 2, cy, sel)
    for i in range(1, steps + 1):
        d = d0 + (d1 - d0) * i / steps
        for pid, s in ((11, -1), (12, 1)):
            await touch(page, "pointermove", pid, cx + s * d / 2, cy, sel)
        await asyncio.sleep(0.05)
    for pid, s in ((11, -1), (12, 1)):
        await touch(page, "pointerup", pid, cx + s * d1 / 2, cy, sel)


async def main(base: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rep = {"checks": [], "errors": []}

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + json.dumps(detail)[:260]) if detail != '' else ''}", flush=True)

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        phone = p.devices["Pixel 7"]
        ctx = await b.new_context(**{**phone, "viewport": {"width": 390, "height": 844}})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1');localStorage.setItem('cosmic_academy_dismissed','1')}catch(e){}")
        page = await ctx.new_page()
        page.on("console", lambda m: rep["errors"].append(m.text[:200]) if m.type == "error" else None)
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store")
        await asyncio.sleep(2)

        # ── Mars (Unity) on a phone
        await page.evaluate("window.__store.getState().enterSurface('victoria-crater')")
        ok = await wait_for(page, f"{POSE} && {POSE}.mode === 'Explore'", 360)
        check("M0 the Unity Mars scene starts and reaches exploration on a phone (390 x 844, touch)", ok)
        await asyncio.sleep(2)
        stick = await page.query_selector("[data-testid=touch-controls]")
        legend = await page.query_selector(".mars-root .surf-keys")
        check("M1 the on-screen joystick replaces the keyboard legend on a touch device", stick is not None and legend is None)
        await page.screenshot(path=str(out / "mars_phone_joystick.png"))
        if stick:
            bb = await stick.bounding_box()
            cx, cy = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
            p0 = await page.evaluate(f"() => {POSE}")
            await touch(page, "pointerdown", 21, cx, cy, "[data-testid=touch-controls]")
            await touch(page, "pointermove", 21, cx, cy - 50, "[data-testid=touch-controls]")
            await asyncio.sleep(3)
            p1 = await page.evaluate(f"() => {POSE}")
            await touch(page, "pointermove", 21, cx + 50, cy - 20, "[data-testid=touch-controls]")
            await asyncio.sleep(2)
            p2 = await page.evaluate(f"() => {POSE}")
            await touch(page, "pointerup", 21, cx + 50, cy - 20, "[data-testid=touch-controls]")
            await asyncio.sleep(1.5)
            moved = math.hypot(p1["x"] - p0["x"], p1["z"] - p0["z"])
            turned = abs(math.atan2(math.sin(p2["heading"] - p1["heading"]), math.cos(p2["heading"] - p1["heading"])))
            check("M2 the joystick drives THEIA forward and steers it", moved > 2 and turned > 0.15, {"forwardM": round(moved, 2), "turnRad": round(turned, 2)})
            await page.screenshot(path=str(out / "mars_phone_driving.png"))
            d0 = (await page.evaluate(f"() => {POSE}"))["camDist"]
            await pinch(page, ".mars-root .surf-canvas", 195, 430, 80, 260)
            await asyncio.sleep(1.5)
            d1 = (await page.evaluate(f"() => {POSE}"))["camDist"]
            check("M3 a two-finger pinch (spread) brings the Unity camera closer", d1 < d0 * 0.8, {"before": round(d0, 2), "after": round(d1, 2)})
        await page.evaluate("window.__store.getState().exitSurface && window.__store.getState().exitSurface()")

        # ── Moon on a phone
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store")
        await page.evaluate("window.__store.getState().enterSurface('apollo-15')")
        await page.wait_for_function("() => window.__surface && window.__surface.debug.camera", timeout=60000)
        await page.evaluate("window.__surface.state().set({ intro: false })")
        await asyncio.sleep(3)
        dist = "(() => { const c = window.__surface.debug.camera().pos, p = window.__surface.debug.character().pos; return Math.hypot(c[0] - p[0], c[1] - p[1] - 1.5, c[2] - p[2]) })()"
        m0 = await page.evaluate(f"() => {dist}")
        await pinch(page, "[data-testid=surface-root] canvas", 195, 420, 260, 80)  # pinch in = farther
        await asyncio.sleep(1.5)
        m1 = await page.evaluate(f"() => {dist}")
        check("M4 Moon: a two-finger pinch changes the follow-camera distance (pinch in = farther)", m1 > m0 * 1.25, {"before": round(m0, 2), "after": round(m1, 2)})
        await page.screenshot(path=str(out / "moon_phone_pinch.png"))
        await ctx.close()

        # ── layout: 360 x 640 phone, the surface header and the Missions tabs
        ctx = await b.new_context(**{**phone, "viewport": {"width": 360, "height": 640}})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store && window.__missionControl")
        await page.evaluate("window.__store.getState().enterSurface('apollo-15')")
        await page.wait_for_function("() => window.__surface && window.__surface.debug.camera", timeout=60000)
        await page.evaluate("window.__surface.state().set({ intro: false })")
        await asyncio.sleep(2)
        hh = await page.evaluate("() => document.querySelector('.surf-top').getBoundingClientRect().height / innerHeight")
        await page.screenshot(path=str(out / "moon_phone_small_header.png"))
        check("L1 the surface header is compact on a 360 x 640 phone (<= 28 % of the height)", hh <= 0.28, {"fraction": round(hh, 3)})
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__missionControl")
        await page.evaluate("window.__missionControl.open('catalogue', { dest: 'all' })")
        await asyncio.sleep(1)
        r = await page.evaluate("() => { const t = document.querySelector('.mc-tabs [role=tab][aria-selected=true]').getBoundingClientRect(); return { left: t.left, right: t.right, vw: innerWidth } }")
        await page.screenshot(path=str(out / "missions_phone_small_tabs.png"))
        check("L2 the selected Missions tab is inside the viewport on a 360 px phone", r["left"] >= 0 and r["right"] <= r["vw"], r)
        await ctx.close()

        # ── tablet portrait: the Solar System object list starts closed
        ctx = await b.new_context(viewport={"width": 768, "height": 1024}, has_touch=True)
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store")
        await asyncio.sleep(2)
        await page.click("[data-testid=home-explore-solar]")
        await asyncio.sleep(4)
        left = await page.evaluate("() => window.__store.getState().leftOpen")
        await page.screenshot(path=str(out / "solar_tablet_portrait.png"))
        check("L3 the Solar System object list starts closed on a portrait tablet", left is False, {"leftOpen": left})
        await ctx.close()

        await b.close()

        # ── caching: Mars on two separate browser launches sharing one ON-DISK profile (desktop, to keep it quick).
        # A plain new_context() is incognito-like: its HTTP cache is in memory and skips large entries, so the 14 MB
        # .wasm (HTTP-cached; the .data is in Unity's IndexedDB cache) would be re-fetched there although a normal
        # browser profile keeps it. The persistent profile is what a returning visitor actually has.
        import tempfile
        sizes, ready = [], []
        with tempfile.TemporaryDirectory(prefix="abnf-cache-") as prof:
            for visit in range(2):
                ctx = await p.chromium.launch_persistent_context(prof, channel="chrome", headless=True, viewport={"width": 1280, "height": 800}, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
                await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
                page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                await page.goto(base, wait_until="load", timeout=90000)
                await page.wait_for_function("() => window.__store", timeout=90000)
                t0 = time.time()
                await page.evaluate("window.__store.getState().enterSurface('victoria-crater')")
                await wait_for(page, "window.__marsBridge && window.__marsBridge.last.ready", 360)
                ready.append(round(time.time() - t0, 1))
                mb = await page.evaluate("() => performance.getEntriesByType('resource').filter((e) => e.name.includes('/unity/')).reduce((s, e) => s + (e.transferSize || 0), 0) / 1048576")
                sizes.append(round(mb, 1))
                await ctx.close()
        check("C1 a return visit (same on-disk browser profile) does not download the Unity player again (< 2 MB of /unity/ traffic)", sizes[1] < 2,
              {"firstVisitMB": sizes[0], "secondVisitMB": sizes[1], "marsReadyS": ready})
    rep["errors"] = [e for e in rep["errors"] if "favicon" not in e]
    (out / "mobile_touch_report.json").write_text(json.dumps(rep, indent=1))
    n = sum(c["pass"] for c in rep["checks"])
    print(f"{n}/{len(rep['checks'])} passed; console errors: {len(rep['errors'])}")
    return 0 if n == len(rep["checks"]) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--out", default="docs/deployment/mobile")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, Path(a.out))))
