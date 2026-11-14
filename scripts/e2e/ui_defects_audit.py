"""UI defect audit (before / after): homepage hero, search dropdown (Mars, Uranus), mission cards, the
"Back in the present" notification, and the Relive layout (story card vs live read-out).

    python scripts/e2e/ui_defects_audit.py [--base http://localhost:5173] [--out docs/qa/ui-defects/before]

Writes screenshots + report.json: for each search row, whether its name / description / category / action boxes
overlap; whether the notification overlaps a mission card; whether the Relive story card overlaps the read-out.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

VIEWS = {"desktop": (1440, 900, False), "tablet": (768, 1024, True), "phone": (390, 844, True)}

OVERLAP_JS = """
(sel) => {
  const rows = [...document.querySelectorAll(sel)].slice(0, 12)
  const out = []
  for (const r of rows) {
    const kids = [...r.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim())
    const boxes = kids.map(e => ({ t: e.textContent.trim().slice(0, 40), r: e.getBoundingClientRect() })).filter(b => b.r.width > 0)
    let hits = []
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i].r, b = boxes[j].r
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left), oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)
      if (ox > 2 && oy > 2) hits.push([boxes[i].t, boxes[j].t])
    }
    const rr = r.getBoundingClientRect()
    out.push({ text: r.innerText.replace(/\\s+/g, ' ').slice(0, 90), h: Math.round(rr.height), overlaps: hits.slice(0, 3), clipped: r.scrollWidth > r.clientWidth + 1 })
  }
  return out
}
"""


async def main(base: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rep: dict = {"base": base, "views": {}}
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        for vname, (w, h, touch) in VIEWS.items():
            ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch and w < 600)
            await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
            pg = await ctx.new_page()
            r: dict = {}
            await pg.goto(base, wait_until="load", timeout=90000)
            await pg.wait_for_function("!!window.__store", timeout=60000)
            await asyncio.sleep(3)
            await pg.screenshot(path=str(out / f"{vname}_01_home.png"))
            r["horizontalOverflow"] = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
            # hero contrast sample: text colour vs the panel's computed background
            r["hero"] = await pg.evaluate("""(() => { const h = document.querySelector('h1'); if (!h) return null; const p = h.closest('section,div'); const cs = getComputedStyle(p); return { heading: h.textContent.trim().slice(0, 60), panelBg: cs.backgroundColor, color: getComputedStyle(h).color } })()""")
            # search: Mars and Uranus
            for q in ["Mars", "Uranus"]:
                inp = await pg.query_selector("input[type=search], input[placeholder*=earch], [data-testid=search-input]")
                if not inp:
                    r["search"] = "no search input found"
                    break
                await inp.click()
                await inp.fill("")
                await inp.type(q, delay=40)
                await asyncio.sleep(1.2)
                await pg.screenshot(path=str(out / f"{vname}_02_search_{q.lower()}.png"))
                rows = await pg.evaluate(OVERLAP_JS, "[role=option], .search-result, [data-testid^=search-result]")
                r[f"search_{q}"] = {"rows": len(rows), "rowsWithOverlap": sum(1 for x in rows if x["overlaps"]), "sample": rows[:5]}
                await pg.keyboard.press("Escape")
            # mission cards / notification: open and close a replay, then look at the home screen
            await pg.evaluate("window.__relive && window.__relive.relive.open('parker-solar-probe', { restart: true })")
            await asyncio.sleep(6)
            # play from just before the first-Venus-flyby event so its story card is up next to the live read-out
            await pg.evaluate("(() => { const R = window.__relive; const e = R.clock.script.events.find(x => x.id === 'venus-1'); R.relive.seekMet(e.t - 2); R.relive.play && R.relive.play() })()")
            await asyncio.sleep(4)
            await pg.screenshot(path=str(out / f"{vname}_03_relive_parker.png"))
            r["reliveLayout"] = await pg.evaluate("""(() => {
              const box = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return r.width ? [r.left, r.top, r.right, r.bottom] : null }
              const ro = box('[data-testid=m3d-readout]'), card = box('.relive-card, [data-testid=relive-card], [data-testid=story-card]')
              const ov = ro && card ? (Math.min(ro[2], card[2]) - Math.max(ro[0], card[0]) > 2 && Math.min(ro[3], card[3]) - Math.max(ro[1], card[1]) > 2) : null
              return { readout: ro, card, overlap: ov }
            })()""")
            await pg.evaluate("window.__relive.relive.close()")
            await asyncio.sleep(3)
            await pg.screenshot(path=str(out / f"{vname}_04_after_return.png"))
            r["notification"] = await pg.evaluate("""(() => {
              const n = document.querySelector('[data-testid=present-toast]')
              if (!n) return null
              const nr = n.getBoundingClientRect()
              const cards = [...document.querySelectorAll('.mc-card, [class*=card]')].filter(c => !c.contains(n) && !n.contains(c)).map(c => c.getBoundingClientRect()).filter(c => c.width > 0)
              const hits = cards.filter(c => Math.min(nr.right, c.right) - Math.max(nr.left, c.left) > 2 && Math.min(nr.bottom, c.bottom) - Math.max(nr.top, c.top) > 2).length
              return { text: n.textContent.trim().slice(0, 80), rect: [nr.left, nr.top, nr.right, nr.bottom], overlapsCards: hits, position: getComputedStyle(n).position }
            })()""")
            rep["views"][vname] = r
            await ctx.close()
        await b.close()
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1)[:6000])
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--out", default="docs/qa/ui-defects/before")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, Path(a.out))))
