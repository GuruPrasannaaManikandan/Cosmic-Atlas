"""
Local vs production performance: cold (empty cache) and warm (same profile, second visit) loads.

  home ready      navigation start -> the app's store and homepage mounted (ms)
  solar fps       frame rate of the Solar System view over 5 s (requestAnimationFrame)
  mars ready      enterSurface('victoria-crater') -> the Unity player reports its scene ready (ms)
  transferred     bytes over the network (Resource Timing transferSize; 0 = served from cache)
  raf baseline    requestAnimationFrame rate of an empty page in the same browser (machine throttling indicator)

Usage: python scripts/e2e/perf_compare.py --base https://... --label production [--out docs/deployment/production/perf.json]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

FPS = "() => new Promise(r => { let n = 0; const t0 = performance.now(); const f = () => { n++; if (performance.now() - t0 < 5000) requestAnimationFrame(f); else r(n / ((performance.now() - t0) / 1000)) }; requestAnimationFrame(f) })"
BYTES = "() => performance.getEntriesByType('resource').reduce((s, e) => s + (e.transferSize || 0), 0) + (performance.getEntriesByType('navigation')[0]?.transferSize || 0)"


async def visit(ctx, base: str) -> dict:
    page = await ctx.new_page()
    t0 = time.time()
    await page.goto(base, wait_until="domcontentloaded")
    await page.wait_for_function("() => window.__store && document.querySelector('[data-testid=home]')", timeout=120000)
    home_ms = (time.time() - t0) * 1000
    await asyncio.sleep(2)
    home_bytes = await page.evaluate(BYTES)
    await page.click("[data-testid=home-explore-solar]")
    await asyncio.sleep(6)
    solar_fps = await page.evaluate(FPS)
    t1 = time.time()
    await page.evaluate("window.__store.getState().enterSurface('victoria-crater')")
    await page.wait_for_function("() => window.__marsBridge && window.__marsBridge.last.ready", timeout=600000)
    mars_ms = (time.time() - t1) * 1000
    await asyncio.sleep(4)
    mars_fps = await page.evaluate(FPS)
    stats = await page.evaluate("() => window.__mars && window.__mars.stats")
    total_bytes = await page.evaluate(BYTES)
    heap = await page.evaluate("() => performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null")
    await page.close()
    return {"homeReadyMs": round(home_ms), "homeBytesMB": round(home_bytes / 1048576, 1), "solarFps": round(solar_fps, 1),
            "marsReadyMs": round(mars_ms), "marsFps": round(mars_fps, 1), "unityFrameP50ms": (stats or {}).get("msP50"),
            "totalTransferMB": round(total_bytes / 1048576, 1), "jsHeapMB": heap}


async def main(base: str, label: str, out: Path) -> int:
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        blank = await b.new_page()
        await blank.set_content("<html><body></body></html>")
        raf = await blank.evaluate(FPS)
        await blank.close()
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        cold = await visit(ctx, base)
        warm = await visit(ctx, base)
        await b.close()
    res = {"label": label, "base": base, "rafBaselineFps": round(raf, 1), "cold": cold, "warm": warm}
    print(json.dumps(res, indent=1))
    data = json.loads(out.read_text()) if out.exists() else {}
    data[label] = res
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", default="docs/deployment/production/perf.json")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, a.label, Path(a.out))))
