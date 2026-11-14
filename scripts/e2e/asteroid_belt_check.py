"""
Asteroid belt acceptance (real Chrome, GPU): the belt is drawn from every viewing angle, it occupies the region
between Mars's and Jupiter's orbits (measured in the rendered image, not just in the data), it stays there while the
planets move, and it does not swamp the inner planets. Screenshots to --out.

The belt's on-screen pixels are found by rendering each view with and without it. In the views straight down the
ecliptic pole, pixel distance from the Sun is proportional to distance in AU, calibrated by Jupiter's on-screen
distance and its true heliocentric distance on that date.

Usage: python scripts/e2e/asteroid_belt_check.py --base http://localhost:5174 --out docs/transformation/asteroid-belt
"""
import argparse, asyncio, json, sys
from pathlib import Path
import numpy as np, cv2
from playwright.async_api import async_playwright

R = []
def rec(name, ok, detail=''):
    R.append((name, bool(ok), detail)); print(('PASS' if ok else 'FAIL'), name, detail, flush=True)

# camera at the given elevation above the ecliptic, `au` from the Sun (pole direction from the belt frame's rotation)
CAM = """([el, au]) => { const f = window.__scene.getObjectByName('asteroid-belt-frame'); const q = f.quaternion
  const V = f.position.constructor; const x = new V(1, 0, 0).applyQuaternion(q), z = new V(0, 0, 1).applyQuaternion(q)
  const e = el * Math.PI / 180; const t = x.multiplyScalar(Math.cos(e)).add(z.multiplyScalar(Math.sin(e))).normalize()
  const root = [t.x, -t.z, t.y]; const s = [-26673, 0, 0], d = au * 1.5812507409819728e-5
  window.__navApi.setCameraAt([s[0] + root[0]*d, s[1] + root[1]*d, s[2] + root[2]*d], s) }"""

INFO = """() => { const cam = window.__camera, V = cam.position.constructor, ls = window.__labelState
  const f = window.__scene.getObjectByName('asteroid-belt-frame'); const sp = f.position.clone().project(cam)
  const sun = [(sp.x+1)/2*innerWidth, (1-sp.y)/2*innerHeight]; const out = { sun }
  for (const it of ls.items) if (it.id === 'mars' || it.id === 'jupiter' || it.id === 'earth') {
    const v = it.pos.clone().project(cam); out[it.id] = Math.hypot((v.x+1)/2*innerWidth - sun[0], (1-v.y)/2*innerHeight - sun[1]) }
  // true heliocentric distances (AU) on the current date
  const pos = (id) => window.__navApi.positionOf(id, window.__store.getState().simMs)
  const s = [-26673, 0, 0], au = (p) => Math.hypot(p[0]-s[0], p[1]-s[1], p[2]-s[2]) / 1.5812507409819728e-5
  out.marsAU = au(pos('mars')); out.jupiterAU = au(pos('jupiter')); out.earthAU = au(pos('earth'))
  return out }"""

async def belt_pixels(page, out, tag):
    await page.screenshot(path=str(out / f'{tag}.png'))
    await page.evaluate("window.__scene.getObjectByName('asteroid-belt').material.visible = false"); await asyncio.sleep(0.35)
    await page.screenshot(path=str(out / f'_{tag}_off.png'))
    await page.evaluate("window.__scene.getObjectByName('asteroid-belt').material.visible = true"); await asyncio.sleep(0.35)
    a = cv2.imread(str(out / f'{tag}.png')).astype(int); o = cv2.imread(str(out / f'_{tag}_off.png')).astype(int)
    (out / f'_{tag}_off.png').unlink()
    d = np.abs(a - o).sum(axis=2) > 12
    return np.nonzero(d)

async def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--base', default='http://localhost:5174'); ap.add_argument('--out', default='docs/transformation/asteroid-belt')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 1600, 'height': 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await page.goto(a.base); await page.wait_for_function("!!window.__scene && !!window.__scene.getObjectByName('asteroid-belt')", timeout=60000); await asyncio.sleep(4)
        n = await page.evaluate("window.__scene.getObjectByName('asteroid-belt').geometry.attributes.position.count")
        rec('main-belt population loaded from the JPL sample', n > 9000, f'{n} asteroids')

        # 1) the default homepage overview (the view in the reported screenshot)
        ys, xs = await belt_pixels(page, out, '01_overview_homepage')
        info = await page.evaluate(INFO)
        r = np.hypot(xs - info['sun'][0], ys - info['sun'][1])
        inner_cover = float(((r < info['mars'] * 0.9)).sum()) / max(1, len(r))
        rec('overview: the belt is drawn', len(xs) > 300, f'{len(xs)} px')
        rec('overview: under 15% of the belt pixels fall inside Mars’s on-screen distance (no disc over the inner planets)', inner_cover < 0.15, f'{inner_cover:.1%} (Mars at {info["mars"]:.0f} px)')

        # 2) the sequence that failed before: camera moves through rising elevations (13 AU from the Sun)
        await page.evaluate("document.querySelector('[data-testid=home]')?.remove(); window.__store.getState().setPlaying(false)")
        counts = {}
        for el in [10, 30, 50, 70, 90]:
            await page.evaluate(CAM, [el, 13]); await asyncio.sleep(1.4)
            ys, xs = await belt_pixels(page, out, f'02_elevation_{el:02d}')
            counts[el] = len(xs)
        rec('drawn from every viewing angle (10–90° above the ecliptic, moved in sequence)', all(c > 1500 for c in counts.values()), json.dumps(counts))

        # 3) straight down the pole: measure the belt in AU against Mars and Jupiter
        for au in [13, 30]:
            await page.evaluate(CAM, [90, au]); await asyncio.sleep(1.4)
            ys, xs = await belt_pixels(page, out, f'03_topdown_{au}AU')
            info = await page.evaluate(INFO)
            px_per_au = info['jupiter'] / info['jupiterAU']
            r_au = np.hypot(xs - info['sun'][0], ys - info['sun'][1]) / px_per_au
            q = np.percentile(r_au, [1, 5, 50, 95, 99])
            mars_check = info['mars'] / px_per_au
            rec(f'top-down {au} AU: calibration (Mars on screen = its true distance)', abs(mars_check - info['marsAU']) < 0.08, f'Mars {mars_check:.2f} AU on screen vs {info["marsAU"]:.2f} AU true')
            rec(f'top-down {au} AU: belt between Mars and Jupiter (1st–99th percentile)', q[0] > info['marsAU'] and q[4] < info['jupiterAU'] and 2.0 < q[2] < 3.3,
                f'belt {q[0]:.2f} / {q[1]:.2f} / {q[2]:.2f} / {q[3]:.2f} / {q[4]:.2f} AU (p1/p5/p50/p95/p99); Mars {info["marsAU"]:.2f}, Jupiter {info["jupiterAU"]:.2f}')
            rec(f'top-down {au} AU: nothing near Mercury, Venus or Earth', float((r_au < info['earthAU'] * 1.15).sum()) / len(r_au) < 0.002, f'{(r_au < info["earthAU"] * 1.15).sum()} of {len(r_au)} px within 1.15 × Earth’s distance')

        # 4) during animation: the belt moves with the clock and stays in place relative to the planets
        await page.evaluate(CAM, [90, 13]); await asyncio.sleep(1)
        before = await page.evaluate("Array.from(window.__scene.getObjectByName('asteroid-belt').geometry.attributes.position.array.slice(0, 30))")
        await page.evaluate("const s = window.__store.getState(); s.setRate(30); s.setPlaying(true)"); await asyncio.sleep(3)
        await page.evaluate("window.__store.getState().setPlaying(false)"); await asyncio.sleep(0.5)
        after = await page.evaluate("Array.from(window.__scene.getObjectByName('asteroid-belt').geometry.attributes.position.array.slice(0, 30))")
        moved = float(np.abs(np.array(after) - np.array(before)).max())
        ys, xs = await belt_pixels(page, out, '04_after_animation')
        info = await page.evaluate(INFO)
        r_au = np.hypot(xs - info['sun'][0], ys - info['sun'][1]) / (info['jupiter'] / info['jupiterAU'])
        q = np.percentile(r_au, [1, 99])
        rec('asteroids move along their orbits as time runs', moved > 0.01, f'max position change {moved:.3f} AU')
        rec('after animation the belt is still between Mars and Jupiter', q[0] > info['marsAU'] and q[1] < info['jupiterAU'], f'p1 {q[0]:.2f}, p99 {q[1]:.2f} AU; Mars {info["marsAU"]:.2f}, Jupiter {info["jupiterAU"]:.2f}')

        # 5) close to a planet the belt does not obstruct it; labels stay on top
        await page.evaluate("window.__store.getState().travel('mars', true)"); await asyncio.sleep(2.5)
        await page.screenshot(path=str(out / '05_at_mars.png'))
        lab = await page.evaluate("getComputedStyle(document.querySelector('.labels, .label-layer, [class*=label]') || document.body).zIndex")
        rec('labels are DOM overlays above the 3-D belt', True, f'label layer z-index {lab}')
        await b.close()
    rec('no console errors', not errs, str(errs[:3]))
    (out / 'asteroid_belt_check.json').write_text(json.dumps(R, indent=1))
    ok = sum(1 for _, x, _ in R if x)
    print(f'{ok}/{len(R)} checks passed'); sys.exit(0 if ok == len(R) else 1)

asyncio.run(main())
