"""
Relive UX capture: opens a replay, seeks to key events, screenshots each one and measures frame times there
(average FPS, mean / p95 / p99 frame time, the scene's own per-frame update time, renderer draw calls and memory).
Used for the before/after comparison of the mission-player UX rework, and as a performance probe.

Usage: python scripts/e2e/relive_ux_capture.py --base http://localhost:5174 --out docs/transformation/ux/before
       [--mission mer-opportunity] [--quality ultra] [--width 1600 --height 900]
"""
import argparse, asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

EVENTS = {
    'mer-opportunity': ['liftoff', 'gem-airlit', 'fairing', 'seco1', 'sep', 'cruise', 'approach', 'entry', 'chute', 'lander-sep', 'airbags', 'rad', 'impact', 'rest', 'petals', 'egress', 'water', 'last-contact'],
    'apollo-11': ['liftoff', 'maxq', 'sic-sep', 'les-jett', 'eoi', 'tli-ign', 'docking', 'loi-ign', 'undock', 'pdi', 'landing', 'first-step', 'lrrr', 'lm-liftoff', 'redocking', 'tei-ign', 'entry', 'drogue', 'splashdown'],
}

PROBE = """async (ms) => new Promise(res => {
  const ft = []; let last = performance.now(); const t0 = last; const upd = [];
  const f = () => { const now = performance.now(); ft.push(now - last); last = now;
    const L = window.__reliveScene?.live; if (L) upd.push(L.updateMs);
    if (now - t0 < ms) requestAnimationFrame(f); else {
      ft.shift(); const s = [...ft].sort((a, b) => a - b); const q = (p) => s[Math.min(s.length - 1, Math.floor(p * s.length))];
      const mean = ft.reduce((a, b) => a + b, 0) / ft.length;
      const gl = window.__reliveScene?.gl; const info = gl ? gl.info : null;
      res({ fps: +(1000 / mean).toFixed(1), meanMs: +mean.toFixed(2), p95Ms: +q(0.95).toFixed(2), p99Ms: +q(0.99).toFixed(2),
        sceneUpdateMs: upd.length ? +(upd.reduce((a, b) => a + b, 0) / upd.length).toFixed(2) : null,
        drawCalls: info ? info.render.calls : null, triangles: info ? info.render.triangles : null,
        geometries: info ? info.memory.geometries : null, textures: info ? info.memory.textures : null,
        heapMB: performance.memory ? +(performance.memory.usedJSHeapSize / 1048576).toFixed(1) : null })
    } }; requestAnimationFrame(f) })"""


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='http://localhost:5174'); ap.add_argument('--out', required=True)
    ap.add_argument('--mission', default='mer-opportunity'); ap.add_argument('--quality', default='ultra')
    ap.add_argument('--width', type=int, default=1600); ap.add_argument('--height', type=int, default=900)
    ap.add_argument('--probe-ms', type=int, default=2500)
    ap.add_argument('--dpr', type=float, default=1.0); ap.add_argument('--events', default='')
    ap.add_argument('--no-shots', action='store_true')
    ap.add_argument('--uncapped', action='store_true'); ap.add_argument('--noblur', action='store_true')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rep = {'mission': a.mission, 'quality': a.quality, 'viewport': [a.width, a.height], 'dpr': a.dpr, 'events': {}, 'console': []}
    async with async_playwright() as p:
        extra = ['--disable-gpu-vsync', '--disable-frame-rate-limit'] if a.uncapped else []
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-precise-memory-info'] + extra)
        ctx = await b.new_context(viewport={'width': a.width, 'height': a.height}, device_scale_factor=a.dpr)
        await ctx.add_init_script(f"try{{localStorage.setItem('abnf.opening.seen','1');localStorage.setItem('cosmic-atlas.relive.quality','{a.quality}')}}catch(e){{}}")
        page = await ctx.new_page()
        if a.noblur:
            await ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent='*{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}';document.head.appendChild(s)})")
        page.on('console', lambda m: rep['console'].append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: rep['console'].append('pageerror: ' + str(e)))
        await page.goto(a.base); await page.wait_for_function('!!window.__relive', timeout=60000); await asyncio.sleep(3)
        await page.evaluate(f"window.__relive.relive.open('{a.mission}')")
        await page.wait_for_selector('[data-testid="relive-begin"]', timeout=30000)
        await page.click('[data-testid="relive-begin"]'); await asyncio.sleep(4)
        ids = await page.evaluate("window.__relive.clock.script.events.map(e => e.id)")
        for ev in (a.events.split(',') if a.events else EVENTS[a.mission]):
            if ev not in ids:
                continue
            i = ids.index(ev)
            await page.evaluate(f"(() => {{ const R = window.__relive.relive; R.seekEvent({i}); R.play() }})()")
            await asyncio.sleep(2.2)  # the card appears with the event and the camera settles on its shot
            perf = await page.evaluate(PROBE, a.probe_ms)
            if not a.no_shots: await page.screenshot(path=str(out / f'{a.mission}_{i:02d}_{ev}.png'))
            ui = await page.evaluate("""(() => { const vis = (s) => { const el = document.querySelector(s); if (!el) return null; const r = el.getBoundingClientRect(); return r.width && r.height ? [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)] : null };
              return { card: vis('[data-testid=relive-card]'), top: vis('.relive-top'), bottom: vis('.relive-bottom'), tele: vis('[data-testid=relive-telemetry]') } })()""")
            rep['events'][ev] = {'perf': perf, 'ui': ui}
            print(ev, json.dumps(perf), json.dumps(ui), flush=True)
        await b.close()
    (out / 'capture.json').write_text(json.dumps(rep, indent=1))
    fps = [e['perf']['fps'] for e in rep['events'].values()]
    print('mean fps over events:', round(sum(fps) / len(fps), 1), 'console errors:', len(rep['console']), rep['console'][:5])

asyncio.run(main())
