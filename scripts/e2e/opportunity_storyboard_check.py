"""
Opportunity replay storyboard + Mars rendering acceptance (real Chrome, GPU). For each milestone it checks that the
3-D scene SHOWS the event (the right hardware in the frame, on screen at a readable size — not the far-away marker)
and screenshots it; then Mars opacity (no stars on the planet's disc), the completion screen's footprint, and the
"Return to orbit" ascent from 300 m to orbit (one continuous frame on measured terrain, altitude = position).

  python scripts/e2e/opportunity_storyboard_check.py --base http://localhost:5173 --out docs/transformation/opportunity
"""
import argparse, asyncio, json, math, sys
from pathlib import Path
import numpy as np, cv2
from playwright.async_api import async_playwright

R = []
def check(name, ok, detail=''):
    R.append({'check': name, 'pass': bool(ok), 'detail': detail if isinstance(detail, (dict, list, int, float, bool)) or detail is None else str(detail)[:300]})
    print(('PASS' if ok else 'FAIL'), name, str(detail)[:200], flush=True)

# event id -> (expected model in the frame, establishing+close capture for the surface)
STORY = [
    ('liftoff', 'delta-core', False), ('fairing', 'fairing', False), ('stage3-ign', 'star48', False), ('sep', 'mer-cruise', False),
    ('cruise', 'mer-cruise', False), ('cruise-sep', 'mer-aeroshell', False), ('entry', 'mer-aeroshell', False), ('chute', 'mer-backshell', False),
    ('airbags', 'mer-lander', False), ('rad', 'mer-backshell', False), ('impact', 'mer-lander', False), ('rest', 'mer-lander', False),
    ('petals', 'mer-lander', False), ('egress', 'mer-rover', False),
    ('water', 'mer-rover', True), ('endurance', 'mer-rover', True), ('heat-shield-rock', 'mer-rover', True), ('freed', 'mer-rover', True),
    ('victoria-arrival', 'mer-rover', True), ('dust-2007', 'mer-rover', True), ('victoria-entry', 'mer-rover', True), ('endeavour', 'mer-rover', True),
    ('marathon', 'mer-rover', True), ('perseverance-valley', 'mer-rover', True), ('last-contact', 'mer-rover', True),
]

STATE = """() => { const L = window.__reliveScene.live, f = L.frame, cam = window.__reliveScene.camera;
  return { env: f.env, models: f.objects.map(o => o.model), pkg: f.site ? f.site.pkg || null : null, dust: f.dust || 0,
    subject: L.subjectScreen, marker: (() => { let m = false; window.__reliveScene.scene.traverse(o => { if (o.isSprite && o.renderOrder === 20 && o.visible) m = true }); return m })(),
    camDist: Math.hypot(...L.camEye), alt: f.alt, phase: window.__relive.state().phaseId } }"""

async def shot(page, out, name):
    p = out / f'{name}.jpg'
    await page.screenshot(path=str(p), type='jpeg', quality=82)
    return p

async def stars_on_disc(page, out, tag):
    """pixels that change when the starfield is hidden, inside the Mars disc vs outside it"""
    info = await page.evaluate("""() => { const S = window.__reliveScene, f = S.live.frame, cam = S.camera, V = cam.position.constructor
      const b = f.bodies.find(x => x.id === 'mars'); if (!b) return null
      const c = new V(b.pos[0] - f.focus[0], b.pos[1] - f.focus[1], b.pos[2] - f.focus[2])
      const d = c.distanceTo(cam.position); const p = c.clone().project(cam)
      const rpx = Math.atan(b.radius / d) / (cam.fov * Math.PI / 360) * innerHeight / 2
      return { x: (p.x + 1) / 2 * innerWidth, y: (1 - p.y) / 2 * innerHeight, r: rpx, front: p.z < 1 } }""")
    if not info or not info['front']:
        return None
    # only the planet and the stars are compared: the hardware is shrunk away in both captures (the scene places it each
    # frame but never rescales it)
    await page.evaluate("window.__reliveScene.scene.traverse(o => { if (o.userData && o.userData.model) { o.userData.s0 = o.scale.x; o.scale.setScalar(1e-6) } })")
    await asyncio.sleep(0.4)
    a = await shot(page, out, f'_{tag}_on')
    await page.evaluate("window.__reliveScene.scene.traverse(o => { if (o.isPoints && o.geometry.attributes.position.count === 5200) o.visible = false })")
    await asyncio.sleep(0.25)
    b = await shot(page, out, f'_{tag}_off')
    await page.evaluate("window.__reliveScene.scene.traverse(o => { if (o.isPoints && o.geometry.attributes.position.count === 5200) o.visible = true })")
    await page.evaluate("window.__reliveScene.scene.traverse(o => { if (o.userData && o.userData.s0) { o.scale.setScalar(o.userData.s0); delete o.userData.s0 } })")
    A = cv2.imread(str(a)).astype(int); B = cv2.imread(str(b)).astype(int)
    a.unlink(); b.unlink()
    diff = np.abs(A - B).sum(2) > 40
    H, W = diff.shape
    # the spacecraft's own screen box is excluded (the cruise stage spins on wall time between the two captures)
    sr = await page.evaluate("window.__reliveScene.live.subjectRect")
    if sr:
        x0, y0 = int((sr[0] + 1) / 2 * W) - 6, int((1 - sr[3]) / 2 * H) - 6
        x1, y1 = int((sr[2] + 1) / 2 * W) + 6, int((1 - sr[1]) / 2 * H) + 6
        diff[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = False
    yy, xx = np.mgrid[0:H, 0:W]
    disc = np.hypot(xx - info['x'], yy - info['y']) < info['r'] * 0.97
    # Mars's surface pixels only (reddish without the stars): the spacecraft in front of the disc is not the planet
    disc &= (B[..., 2] - B[..., 1]) > 25
    vis = cv2.cvtColor((A.clip(0, 255)).astype(np.uint8), cv2.COLOR_BGR2RGB)[..., ::-1].copy()
    vis[diff & disc] = (0, 0, 255); vis[diff & ~disc] = (0, 255, 0)
    cv2.circle(vis, (int(info['x']), int(info['y'])), int(info['r'] * 0.97), (255, 255, 0), 1)
    cv2.imwrite(str(out / f'_stars_{tag}.png'), vis)
    return {'insideDisc': int((diff & disc).sum()), 'outsideDisc': int((diff & ~disc).sum()), 'discPx': int(disc.sum()), 'disc': info}

async def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--base', default='http://localhost:5173'); ap.add_argument('--out', default='docs/transformation/opportunity')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 1600, 'height': 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'status of 500' not in m.text else None)
        # HTTP failures are recorded by URL: the app's optional backend health probe (/api/health, port 8000, not
        # running here) is reported separately and is not part of this check
        page.on('response', lambda r: errs.append(f'{r.status} {r.url}') if r.status >= 400 and '/api/' not in r.url else None)
        await page.goto(a.base); await page.wait_for_function('!!window.__relive', timeout=60000); await asyncio.sleep(2)
        await page.evaluate("window.__relive.relive.open('mer-opportunity')")
        await page.wait_for_function('!!window.__reliveScene', timeout=60000)
        await page.evaluate("window.__relive.relive.play()"); await asyncio.sleep(3)
        ids = await page.evaluate("window.__relive.clock.script.events.map(e => e.id)")
        results = {}
        for eid, model, surface in STORY:
            i = ids.index(eid)
            await page.evaluate(f"(() => {{ const R = window.__relive.relive; R.seekEvent({i}); R.play() }})()")
            # seekEvent starts 2 s of playback before the event: capture just after it (the establishing view)
            await asyncio.sleep(2.9)
            st = await page.evaluate(STATE)
            await shot(page, out, f'{i:02d}_{eid}_a')
            if surface:
                await asyncio.sleep(2.8)
                st2 = await page.evaluate(STATE)
                await shot(page, out, f'{i:02d}_{eid}_b')
            else:
                st2 = st
            results[eid] = {'a': st, 'b': st2}
            seen = model in st['models'] or model in st2['models']
            big = max(st['subject']['r'] if st['subject'] else 0, st2['subject']['r'] if st2['subject'] else 0)
            ok = seen and big > 0.012
            extra = ''
            if surface:
                ok = ok and st2['env'] == 'mars-local' and st2['pkg'] == 'victoria' and st2['camDist'] < 60 and not st2['marker']
                extra = f", close view {st2['camDist']:.1f} m"
            check(f'{eid}: the scene shows it ({model}, subject {big:.3f} of the screen{extra})', ok, {'env': st2['env'], 'models': st2['models'], 'pkg': st2['pkg']})
        dust = results['dust-2007']['b']['dust']
        check('dust storm 2007: the scene darkens (frame dust)', dust > 0.5, dust)
        # opacity: a view with Mars and space: the approach (cruise-stage separation) and the entry
        for eid in ['cruise-sep', 'entry']:
            i = ids.index(eid)
            await page.evaluate(f"(() => {{ const R = window.__relive.relive; R.seekEvent({i}); R.pause() }})()")
            await asyncio.sleep(2.5)
            r = await stars_on_disc(page, out, eid)
            if r:
                check(f'Mars is opaque at {eid}: no star pixels on the disc ({r["discPx"]} disc px; stars outside it: {r["outsideDisc"]})', r['insideDisc'] < max(20, r['discPx'] * 1e-4) and r['outsideDisc'] > 50, r)
        # completion
        await page.evaluate(f"(() => {{ const R = window.__relive.relive; R.seekEvent({ids.index('end')}); R.play() }})()")
        ok = False
        for _ in range(60):
            await asyncio.sleep(0.5)
            if await page.evaluate("!!document.querySelector('[data-testid=relive-ended]')"):
                ok = True; break
        await asyncio.sleep(1.5)
        await shot(page, out, '99_completion')
        box = await page.evaluate("(() => { const r = document.querySelector('[data-testid=relive-ended]').getBoundingClientRect(); return { w: r.width, h: r.height, x: r.x, y: r.y, W: innerWidth, H: innerHeight } })()") if ok else None
        stats = await page.evaluate("document.querySelector('[data-testid=relive-ended-stats]')?.innerText") if ok else None
        frac = box['w'] * box['h'] / (box['W'] * box['H']) if box else 1
        check('completion: compact panel (under 25 % of the screen), duration / distance / status shown, milestone replay offered', ok and frac < 0.25 and stats and '45.16' in stats and await page.evaluate("!!document.querySelector('[data-testid=relive-ended-jump]')"), {'areaFraction': round(frac, 3), 'stats': stats})
        st = await page.evaluate(STATE)
        check('completion: the rover is still in the scene behind the panel (Perseverance Valley)', 'mer-rover' in st['models'] and st['env'] == 'mars-local', st['models'])
        await page.evaluate("window.__relive.relive.close()"); await asyncio.sleep(1)

        # the ascent: "Return to orbit" from Spirit, as one continuous planet-centred flight over the measured terrain
        await page.evaluate("""async () => { const X = await import('/src/relive/expeditionFlight.ts'); const E = await import('/src/expedition/expedition.ts')
          const tg = E.targetFor('mars-spirit'); window.__asc = X.marsReturn(tg, Date.UTC(2004, 0, 20, 14)); window.__relive.relive.openScript(window.__asc, () => {}) }""")
        await page.wait_for_function('!!window.__reliveScene && window.__reliveScene.live.frame', timeout=30000)
        await asyncio.sleep(6)  # the measured terrain package loads
        prev_alt = 0
        for k, (t, label) in enumerate([(5, '0300m'), (60, '0600m'), (200, 'a3km'), (330, 'b10km'), (470, 'c40km'), (640, 'd100km'), (900, 'e250km'), (1450, 'f400km')]):
            await page.evaluate(f"(() => {{ const R = window.__relive.relive; const c = window.__relive.clock; const u = (await_ => 0)(); }})()")
            await page.evaluate(f"""(() => {{ const R = window.__relive.relive, sc = window.__relive.clock.script; let u = 0, best = 1e18; const L = sc.segments.reduce((s, g) => s + g.play, 0)
              for (let x = 0; x <= L; x += L / 4000) {{ let acc = 0, tt = sc.segments[0].t0; for (const g of sc.segments) {{ if (x <= acc + g.play) {{ tt = g.t0 + (g.t1 - g.t0) * (x - acc) / g.play; break }} acc += g.play }} if (Math.abs(tt - {t}) < best) {{ best = Math.abs(tt - {t}); u = x }} }}
              R.seek(u); R.pause() }})()""")
            await asyncio.sleep(2.8)
            s = await page.evaluate("""() => { const S = window.__reliveScene, L = S.live, f = L.frame; let terrain = false
              S.scene.traverse(o => { if (o.isMesh && o.geometry && o.geometry.attributes.uv && o.visible && o.parent && o.parent.parent && o.geometry.index && o.geometry.index.count > 20000 && o.material.map) terrain = true })
              const craft = f.objects.find(o => o.model === 'exp-mlander'); const rr = craft ? Math.hypot(...craft.pos) - 3396.2e3 : null
              return { env: f.env, alt: f.alt, craftAlt: rr, terrain, fog: S.scene.fog ? S.scene.fog.density : 0 } }""")
            p_ = await shot(page, out, f'asc_{k}_{label}')
            img = cv2.imread(str(p_)).astype(int)
            low = img[int(img.shape[0] * 0.55):int(img.shape[0] * 0.9)]
            black = float((low.sum(2) < 30).mean())
            # below ~200 km the lower part of the view is the planet (no black void allowed); from orbit black is space
            void_ok = black < 0.01 if s['alt'] < 2e5 else True
            check(f'ascent {label}: planet-centred frame, altitude = position ({s["alt"]:.0f} m vs {s["craftAlt"]:.0f} m), no void below (black {black:.3%})',
                  s['env'] == 'mars' and abs(s['alt'] - s['craftAlt']) < 2 and s['alt'] >= prev_alt - 1 and void_ok and (s['terrain'] or s['alt'] > 2e5), s)
            prev_alt = s['alt']
        await b.close()
    bad = [e for e in errs if 'favicon' not in e]
    check('no console / page errors', not bad, bad[:3])
    (out / 'opportunity_storyboard_check.json').write_text(json.dumps(R, indent=1))
    n = sum(1 for r in R if r['pass']); print(f'{n}/{len(R)} checks passed'); sys.exit(0 if n == len(R) else 1)

asyncio.run(main())
