"""
Application-wide UI audit: visits every major screen / state at several viewports, takes screenshots and measures the
RENDERED page (not the source): horizontal overflow, overlapping interactive or text elements, clipped text, small tap
targets, unlabelled controls, tiny text, and console errors.

Usage: python scripts/e2e/ui_audit.py --out docs/transformation/ui-overhaul/before [--states home,solar,...] [--unity]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BASE = 'http://localhost:5173'
VIEWPORTS = {"desktop-xl": (1920, 1080), "desktop": (1440, 900), "laptop": (1366, 768), "tablet-land": (1024, 768), "tablet": (768, 1024), "phone-large": (430, 932), "mobile": (390, 844), "phone-small": (360, 640), "mobile-land": (844, 390)}

MEASURE = r"""() => {
  const vis = (el) => { const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < 0.05) return false; const r = el.getBoundingClientRect(); if (el.closest('details:not([open])') && !el.closest('summary')) return false; return r.width > 2 && r.height > 2 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth }
  // with a dialog open, only the topmost dialog is measured (the page behind it is meant to be covered)
  const dlg = [...document.querySelectorAll('[role=dialog], [aria-modal=true]')].filter(vis).pop()
  const inScope = (e) => !dlg || dlg.contains(e)
  const name = (el) => (el.dataset.testid ? '#' + el.dataset.testid : el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '')) + (el.textContent ? ' "' + el.textContent.trim().slice(0, 28) + '"' : '')
  // a visible element is "covered" when the topmost element at its centre is unrelated to it
  const covered = (el) => { const r = el.getBoundingClientRect(); const x = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2)); const t = document.elementFromPoint(x, y); if (!t || t === el || el.contains(t) || t.contains(el)) return null; const m = t.closest('[role=dialog], [aria-modal=true], .mc-overlay, .modal, .surf-pause'); return m && !m.contains(el) ? null : t }
  const ctrls = [...document.querySelectorAll('button, a[href], input, select, [role=button], [role=tab], [role=menuitem]')].filter((e) => vis(e) && inScope(e))
  const texts = [...document.querySelectorAll('h1, h2, h3, h4, p, li, label, b, small, span')].filter((e) => vis(e) && inScope(e) && e.children.length === 0 && e.textContent.trim().length > 2)
  const overlaps = []
  const boxes = [...ctrls, ...texts.filter((t) => !ctrls.some((c) => c.contains(t)))].map((e) => [e, e.getBoundingClientRect()])
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const [a, ra] = boxes[i], [b, rb] = boxes[j]
    if (a.contains(b) || b.contains(a)) continue
    const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left), h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top)
    if (w > 3 && h > 3 && w * h > 0.15 * Math.min(ra.width * ra.height, rb.width * rb.height)) overlaps.push([name(a), name(b)])
  }
  const coveredCtrls = ctrls.map((c) => [c, covered(c)]).filter(([, t]) => t).map(([c, t]) => [name(c), name(t)])
  const clipped = texts.filter((e) => { const p = e.parentElement; const cs = getComputedStyle(e); return (e.scrollWidth > e.clientWidth + 1 && cs.overflow !== 'visible' && cs.textOverflow !== 'ellipsis') }).map(name)
  const small = ctrls.filter((c) => { const r = c.getBoundingClientRect(); return r.height < 24 || r.width < 24 }).map((c) => name(c) + ` ${Math.round(c.getBoundingClientRect().width)}x${Math.round(c.getBoundingClientRect().height)}`)
  const unlabelled = ctrls.filter((c) => !(c.textContent.trim() || c.closest('label') || c.getAttribute('aria-label') || c.getAttribute('title') || c.getAttribute('placeholder'))).map(name)
  const tiny = texts.filter((e) => parseFloat(getComputedStyle(e).fontSize) < 11).map((e) => name(e) + ' ' + getComputedStyle(e).fontSize)
  const fonts = {}
  for (const e of texts) { const k = getComputedStyle(e).fontSize; fonts[k] = (fonts[k] || 0) + 1 }
  return { overflowX: document.documentElement.scrollWidth > innerWidth + 1 || document.body.scrollWidth > innerWidth + 1, overlaps: overlaps.slice(0, 40), nOverlaps: overlaps.length, covered: coveredCtrls.slice(0, 30), nCovered: coveredCtrls.length, clipped: clipped.slice(0, 20), small: small.slice(0, 30), nSmall: small.length, unlabelled, tiny: tiny.slice(0, 20), nTiny: tiny.length, fontSizes: fonts, nCtrls: ctrls.length }
}"""


async def main(out: Path, only: set[str] | None, unity: bool, vps: list[str]) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rep = {"states": {}, "errors": []}
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])

        async def fresh(vp):
            w, h = VIEWPORTS[vp]
            ctx = await b.new_context(viewport={"width": w, "height": h}, is_mobile=w < 700, has_touch=w < 900)
            await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1');localStorage.setItem('cosmic_academy_dismissed','1')}catch(e){}")
            page = await ctx.new_page()
            page.on("console", lambda m: rep["errors"].append(f"[{vp}] {m.text[:180]}") if m.type == "error" else None)
            page.on("pageerror", lambda e: rep["errors"].append(f"[{vp}] PAGEERROR {str(e)[:180]}"))
            await page.goto(BASE, wait_until="networkidle")
            await page.wait_for_function("() => window.__store && window.__missionControl")
            await asyncio.sleep(3.5)
            return ctx, page

        async def record(page, vp, state):
            key = f"{state}@{vp}"
            await page.screenshot(path=str(out / f"{state}__{vp}.png"))
            m = await page.evaluate(MEASURE)
            rep["states"][key] = m
            print(f"{key:34s} overflowX={m['overflowX']!s:5s} overlaps={m['nOverlaps']:3d} covered={m['nCovered']:3d} small={m['nSmall']:3d} tiny={m['nTiny']:3d} unlabelled={len(m['unlabelled'])}", flush=True)

        want = lambda s: only is None or s in only
        for vp in vps:
            ctx, page = await fresh(vp)
            if want("home"):
                await record(page, vp, "home")
            if want("more"):
                await page.click("[data-testid=nav-more]")
                await asyncio.sleep(0.5)
                await record(page, vp, "more")
                await page.keyboard.press("Escape")
            if want("sound"):
                btn = page.locator("header [data-testid=sound-button]")
                if await btn.count() and await btn.is_visible():
                    await btn.click()
                    await asyncio.sleep(0.4)
                    await record(page, vp, "sound")
                    await page.keyboard.press("Escape")
                    await page.mouse.click(5, 5)
            if want("search"):
                s = page.locator("[data-testid=search-input]")
                if await s.count() and await s.is_visible():
                    await s.click()
                    await s.type("apollo", delay=30)
                    await asyncio.sleep(0.8)
                    await record(page, vp, "search")
                    await page.keyboard.press("Escape")
            for tab in ("relive", "explore", "catalogue", "discovered"):
                if want(f"mc-{tab}"):
                    await page.evaluate(f"window.__missionControl.open('{tab}', {{ dest: 'all' }})")
                    await asyncio.sleep(0.8)
                    await record(page, vp, f"mc-{tab}")
                    await page.evaluate("window.__missionControl.close()")
                    await asyncio.sleep(0.3)
            if want("record"):
                await page.evaluate("window.__missionControl.open('catalogue', { dest: 'moon', focus: 'apollo-11' })")
                await asyncio.sleep(1)
                await record(page, vp, "record")
                await page.evaluate("window.__missionControl.close()")
            if want("picker"):
                await page.goto(BASE, wait_until="networkidle")
                await asyncio.sleep(3)
                await page.click("[data-testid=open-sites-mars]")
                await asyncio.sleep(1)
                await record(page, vp, "picker")
                await page.keyboard.press("Escape")
                await asyncio.sleep(0.4)
            if want("help") or want("about"):
                for st, label in (("help", "Help & controls"), ("about", "Scientific notes")):
                    if not want(st):
                        continue
                    await page.click("[data-testid=nav-more]")
                    await asyncio.sleep(0.3)
                    await page.get_by_role("menuitem", name=label).click()
                    await asyncio.sleep(0.7)
                    await record(page, vp, st)
                    await page.keyboard.press("Escape")
                    await asyncio.sleep(0.4)
            if want("relive"):
                await page.goto(BASE, wait_until="networkidle")
                await asyncio.sleep(3)
                await page.click("[data-testid=relive-apollo-11]")
                await page.wait_for_selector("[data-testid=relive-intro]", timeout=30000)
                await asyncio.sleep(2)
                await record(page, vp, "relive-intro")
                await page.click("[data-testid=relive-begin]")
                await asyncio.sleep(5)
                await record(page, vp, "relive-play")
                await page.evaluate("window.__relive.relive.close && window.__relive.relive.close()")
                await asyncio.sleep(1)
            if want("solar"):
                await page.goto(BASE, wait_until="networkidle")
                await asyncio.sleep(3)
                await page.click("[data-testid=home-explore-solar]")
                await asyncio.sleep(7)
                await record(page, vp, "solar")
                await page.evaluate("window.__store.getState().select && window.__store.getState().select('mars')")
                await asyncio.sleep(2)
                await record(page, vp, "planet")
            if want("moon"):
                await page.evaluate("window.__store.getState().enterSurface('apollo-15')")
                await page.wait_for_function("() => window.__surface && window.__surface.debug.terrain", timeout=60000)
                await page.evaluate("window.__surface.state().set({ intro: false })")
                await asyncio.sleep(3)
                await record(page, vp, "moon")
                o = (await page.evaluate("window.__surface.debug.terrain()"))["objects"][0]
                await page.evaluate(f"window.__surface.state().set({{ panel: {{ objectId: '{o['id']}', tab: 'inspect' }} }})")
                await asyncio.sleep(2)
                await record(page, vp, "moon-inspect")
                await page.evaluate("window.__surface.state().set({ panel: null })")
                await page.evaluate("window.__store.getState().exitSurface && window.__store.getState().exitSurface()")
                await asyncio.sleep(1)
            if unity and want("mars"):
                await page.goto(BASE, wait_until="networkidle")
                await asyncio.sleep(2)
                await page.evaluate("window.__store.getState().enterSurface('victoria-crater')")
                await asyncio.sleep(4)
                await record(page, vp, "mars-loading")
                try:
                    await page.wait_for_function("() => window.__marsBridge.last.ready", timeout=300000)
                    await asyncio.sleep(6)
                    await record(page, vp, "mars")
                except Exception as e:  # noqa: BLE001
                    rep["errors"].append(f"[{vp}] mars not ready: {e}")
            await ctx.close()
        await b.close()
    (out / "audit.json").write_text(json.dumps(rep, indent=1))
    print("console errors:", len(rep["errors"]), rep["errors"][:6])
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/transformation/ui-overhaul/before")
    ap.add_argument("--states", default="")
    ap.add_argument("--vps", default=",".join(VIEWPORTS))
    ap.add_argument("--unity", action="store_true")
    ap.add_argument("--base", default="http://localhost:5173")
    a = ap.parse_args()
    BASE = a.base
    sys.exit(asyncio.run(main(Path(a.out), set(a.states.split(",")) if a.states else None, a.unity, a.vps.split(","))))
