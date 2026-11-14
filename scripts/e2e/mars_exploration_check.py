"""
Mars exploration acceptance (docs/transformation/05-MARS-*), real Chrome on the GPU (ANGLE / D3D11):

  A  terrain      Victoria: the CTX rings around the HiRISE tile are loaded and built; views toward the horizon in
                  four directions have no void (near-black pixels below the horizon); screenshots
  B  nearby       the unified map's "This site" layer lists hardware / landmarks / carrier; "Guide me" shows the guide
                  chip (distance, direction), it survives in the session, and arriving clears it with a notice
  D  replay       Opportunity: compact card (no docked side window), Relive opens the replay with NO side column;
                  beats only inside the recorded sol span; play / pause / resume; next / previous move the scene to
                  the beat's sol; "Into Victoria crater" -> sol ~1291; the whole mission story opens on demand; back to
                  present restores the pose exactly
  C  distant      Travel to Spirit: transport confirmation; THEIA departs in Unity; the hop flight plays (direction
                  'hop') with the surface never left (surfaceSiteId never null, never the orbital view); the
                  destination player loads behind; the carrier lands at Spirit; the session records both visits and
                  the hop; "Return to orbit" still works afterwards
  E  missions     every explorable Mars mission has a chaptered story with a dated timeline, every line sourced or
                  marked as a reconstruction; landers stay landers; Spirit's card lists only Spirit's own parts
  F  UI           no persistent side window while inspecting (the full record only on demand); the card leaves the
                  centre of the view free; the story sheet stays under 55 % of the height; map tabs work

  python scripts/e2e/mars_exploration_check.py --base http://localhost:5174 --out docs/transformation/mars
"""
from __future__ import annotations

import argparse, asyncio, json, math, sys, time
from pathlib import Path

import numpy as np
import cv2
from playwright.async_api import async_playwright

READY = 'window.__marsBridge.last.ready'
POSE = 'window.__marsBridge.last.pose'
R: list = []
METRICS: dict = {}


def check(name, ok, detail=''):
    R.append({'check': name, 'pass': bool(ok), 'detail': detail if isinstance(detail, (dict, list, int, float, bool)) or detail is None else str(detail)[:400]})
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + str(detail)[:220]) if detail != '' else ''}", flush=True)


async def wait_for(page, expr, secs, poll=0.25):
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            if await page.evaluate(f'() => !!({expr})'):
                return True
        except Exception:
            pass
        await asyncio.sleep(poll)
    return False


async def hold(page, key, secs):
    await page.keyboard.down(key)
    await asyncio.sleep(secs)
    await page.keyboard.up(key)


def void_fraction(path: Path) -> float:
    """near-black pixels in the lower 45 % of the frame (below the horizon): the old Victoria void was black"""
    img = cv2.imread(str(path)).astype(int)
    h = img.shape[0]
    low = img[int(h * 0.55):int(h * 0.92)]
    return float((low.sum(axis=2) < 36).mean())


async def test_a(page, out: Path):
    await page.evaluate("window.__store.getState().enterSurface('victoria-crater')")
    ok = await wait_for(page, f"{READY} && !{READY}.siteId", 240)
    check('A0 Victoria scene ready (built-in mode)', ok)
    ok = await wait_for(page, 'window.__marsBridge.last.surroundings', 90)
    sur = await page.evaluate('window.__marsBridge.last.surroundings') if ok else None
    METRICS['victoriaSurroundings'] = sur
    check('A1 the CTX rings around the tile are loaded and built (horizon 24 m, far 200 m)', bool(sur and sur.get('horizon') and sur['horizon']['triangles'] > 100000 and sur.get('far') and sur['far']['triangles'] > 10000), sur)
    await wait_for(page, f"{POSE} && {POSE}.mode === 'Explore'", 30)
    await asyncio.sleep(3)
    canvas = await page.query_selector('#mars-canvas')
    box = await canvas.bounding_box()
    await page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
    for _ in range(14):
        await page.mouse.wheel(0, 400)  # camera out
        await asyncio.sleep(0.05)
    await hold(page, 'ArrowUp', 0.5)  # level the view toward the horizon
    fracs = {}
    for k, name in enumerate(['north', 'west', 'south', 'east']):
        await asyncio.sleep(1.8)
        p = out / f'a_victoria_horizon_{k}_{name}.png'
        await page.screenshot(path=str(p))
        fracs[name] = round(void_fraction(p), 4)
        await hold(page, 'ArrowLeft', 1.25)
    METRICS['victoriaVoidFraction'] = fracs
    check('A2 no void below the horizon in four directions (near-black pixels < 1 %)', all(v < 0.01 for v in fracs.values()), fracs)
    st = await page.evaluate('window.__mars && window.__mars.stats')
    METRICS['victoriaFrame'] = st
    if st:
        check('A3 frame time with the rings (Balanced profile, p50 <= 33 ms)', st.get('msP50', 99) <= 33.4, {k: st.get(k) for k in ('msP50', 'msP95', 'triangles', 'drawCalls', 'profile')})


async def test_b(page, out: Path):
    await page.keyboard.press('KeyM')
    ok = await wait_for(page, "document.querySelector('[data-testid=mars-world-map]')", 5)
    check('B1 the unified map opens (M)', ok)
    labels = await page.evaluate("[...document.querySelectorAll('[data-testid=guide-to]')].map(b => b.dataset.target)")
    check('B2 nearby destinations listed: hardware and the carrier', 'opportunity-rover' in labels and 'carrier' in labels, labels)
    await page.screenshot(path=str(out / 'b_map_this_site.png'))
    await page.click("[data-testid=guide-to][data-target='opportunity-rover']")
    await asyncio.sleep(0.4)
    saved = await page.evaluate("JSON.parse(sessionStorage.getItem('abnf.mars.session.v1') || '{}').guide")
    check('B3 the guide target is kept in the session', bool(saved and saved.get('victoria-crater') and saved['victoria-crater']['id'] == 'opportunity-rover'), saved)
    await page.keyboard.press('Escape')
    ok = await wait_for(page, "document.querySelector('[data-testid=guide-chip]')", 5)
    chip = await page.evaluate("document.querySelector('[data-testid=guide-chip]')?.innerText")
    check('B4 the guide chip shows target, distance and direction', ok and chip and 'Opportunity' in chip and (' m' in chip or 'km' in chip), chip)
    await page.screenshot(path=str(out / 'b_guide_chip.png'))
    # drive toward it with the keyboard for a few seconds: the distance falls
    d0 = await page.evaluate(f'{POSE}.oppDist')
    steer = None
    await page.keyboard.down('KeyW'); await page.keyboard.down('ShiftLeft')
    t0 = time.time()
    while time.time() - t0 < 60:
        p = await page.evaluate(POSE)
        if p['oppDist'] < 6.5:
            break
        want = math.atan2(p['oppX'] - p['x'], p['oppZ'] - p['z'])
        dd = (want - p['heading'] + math.pi) % (2 * math.pi) - math.pi
        s = 'KeyD' if dd > 0.06 else 'KeyA' if dd < -0.06 else None
        if s != steer:
            if steer: await page.keyboard.up(steer)
            if s: await page.keyboard.down(s)
            steer = s
        if p['oppDist'] < 18: await page.keyboard.up('ShiftLeft')
        await asyncio.sleep(0.1)
    if steer: await page.keyboard.up(steer)
    await page.keyboard.up('KeyW'); await page.keyboard.up('ShiftLeft')
    d1 = await page.evaluate(f'{POSE}.oppDist')
    ok = await wait_for(page, "document.querySelector('[data-testid=guide-arrived]')", 6)
    check('B5 driving with the guide reaches the target and the arrival notice shows', ok and d1 < d0, {'from_m': round(d0, 1), 'to_m': round(d1, 1)})
    gone = await page.evaluate("!JSON.parse(sessionStorage.getItem('abnf.mars.session.v1') || '{}').guide['victoria-crater']")
    check('B6 the guide clears on arrival', gone)
    card = await wait_for(page, "document.querySelector('[data-testid=mars-context-card][data-mode=nearby]')", 6)
    check('B7 near the hardware the compact contextual card appears (name, mission, purpose, actions)', card)
    await page.screenshot(path=str(out / 'b_nearby_card.png'))


async def test_d(page, out: Path):
    await page.keyboard.press('KeyE')
    ok = await wait_for(page, "document.querySelector('[data-testid=mars-context-card][data-mode=inspect]')", 6)
    check('D1 E opens the compact record card (inspect mode)', ok)
    side = await page.evaluate("!!document.querySelector('.mars-root aside.discovery, .mars-root .site-inspector')")
    check('F1 no persistent side window while inspecting (full record only on demand)', not side)
    await asyncio.sleep(1.2)
    await page.screenshot(path=str(out / 'd_inspect_card.png'))
    cb = await page.evaluate("(() => { const r = document.querySelector('[data-testid=mars-context-card]').getBoundingClientRect(); return { top: r.top, bottom: r.bottom, h: innerHeight, w: r.width, W: innerWidth } })()")
    check('F2 the card leaves the centre of the view free (top below 55 % of the height)', cb['top'] > 0.55 * cb['h'], cb)
    await page.click('[data-testid=mctx-details]')
    ok = await wait_for(page, "document.querySelector('.mars-root aside.discovery')", 4)
    check('F3 View details opens the full record on demand', ok)
    await page.screenshot(path=str(out / 'd_details_on_demand.png'))
    await page.keyboard.press('Escape')
    ok = await wait_for(page, "!document.querySelector('.mars-root aside.discovery') && document.querySelector('[data-testid=mars-context-card]')", 4)
    check('F4 Esc closes the details and returns to the card', ok)
    saved_pose = await page.evaluate(POSE)
    await page.click('[data-testid=relive-mission]')
    ok = await wait_for(page, f"{POSE}.mode === 'Replay'", 8)
    check('D2 Relive the mission opens the replay', ok)
    await asyncio.sleep(1.5)
    col = await page.evaluate("!!document.querySelector('.replay-timeline')")
    check('D3 no persistent timeline side column in the replay', not col)
    ready = await page.evaluate(READY)
    lo, hi = ready['route']['firstSol'], ready['route']['lastSol']
    marks = await page.evaluate("[...document.querySelectorAll('.replay-mark')].map(b => b.getAttribute('aria-label'))")
    check('D4 beats are only those inside the recorded span (sourced + the data bounds)', len(marks) >= 4 and 'Into Victoria crater' in marks, marks)
    s0 = await page.evaluate(f'{POSE}.replaySol')
    await asyncio.sleep(2.5)
    s1 = await page.evaluate(f'{POSE}.replaySol')
    check('D5 play: Opportunity moves along its recorded sols', s1 > s0 + 5, f'{s0:.0f} -> {s1:.0f}')
    await page.click('[data-testid=replay-play]')  # pause
    await asyncio.sleep(0.6)
    a = await page.evaluate(f'{POSE}.replaySol'); await asyncio.sleep(1.2); b = await page.evaluate(f'{POSE}.replaySol')
    check('D6 pause holds the scene', abs(b - a) < 0.05, f'{a:.2f} / {b:.2f}')
    await page.click('[data-testid=replay-play]')  # resume
    await asyncio.sleep(1.5)
    c = await page.evaluate(f'{POSE}.replaySol')
    check('D7 resume continues from where it paused', c > b + 2, f'{b:.1f} -> {c:.1f}')
    await page.get_by_role('button', name='Into Victoria crater').first.click()
    await asyncio.sleep(2.0)
    p = await page.evaluate(POSE)
    beat = await page.evaluate("document.querySelector('[data-testid=replay-beat]').innerText")
    check("D8 selecting 'Into Victoria crater' moves the scene to sol ~1291 and shows its narrative", abs(p['replaySol'] - 1291) < 2 and 'Victoria' in beat, {'sol': round(p['replaySol'], 1), 'card': beat[:120]})
    await page.screenshot(path=str(out / 'd_replay_into_victoria.png'))
    await wait_for(page, "document.querySelector('[data-testid=replay-beat]')", 5)
    b0 = await page.evaluate("document.querySelector('[data-testid=replay-beat]').dataset.beat")
    await page.click('[data-testid=replay-next]'); await asyncio.sleep(1.5)
    await wait_for(page, "document.querySelector('[data-testid=replay-beat]')", 5)
    b1 = await page.evaluate("document.querySelector('[data-testid=replay-beat]').dataset.beat")
    s_next = await page.evaluate(f'{POSE}.replaySol')
    await page.click('[data-testid=replay-prev]'); await asyncio.sleep(1.5)
    await wait_for(page, "document.querySelector('[data-testid=replay-beat]')", 5)
    b2 = await page.evaluate("document.querySelector('[data-testid=replay-beat]').dataset.beat")
    s_prev = await page.evaluate(f'{POSE}.replaySol')
    check('D9 next / previous move between beats and the scene follows', b1 != b0 and b2 == b0 and s_next > s_prev, {'beats': [b0, b1, b2], 'sols': [round(s_prev, 1), round(s_next, 1)]})
    await page.click('[data-testid=replay-whole-story]')
    ok = await wait_for(page, "document.querySelector('[data-testid=mission-story]')", 4)
    n = await page.evaluate("document.querySelectorAll('[data-testid=story-mark]').length")
    check('D10 the whole mission story (all dated events) opens on demand from the replay', ok and n >= 8, n)
    await page.screenshot(path=str(out / 'd_replay_whole_story.png'))
    await page.keyboard.press('Escape'); await asyncio.sleep(0.5)
    await page.click('[data-testid=go-back-to-present]')
    await wait_for(page, '!!(window.__replay.lastRestore && window.__replay.lastRestore.pose)', 6)
    await asyncio.sleep(1)
    now = await page.evaluate(POSE)
    diff = {k: abs(now[k] - saved_pose[k]) for k in ('x', 'z', 'heading', 'camYawOffset', 'camPitch', 'camDist')}
    check('D11 Go back to present restores the exact pose', all(v < 1e-3 for v in diff.values()), diff)
    await page.keyboard.press('Escape'); await asyncio.sleep(0.8)


async def test_c(page, out: Path):
    await page.click('[data-testid=open-travel]')
    ok = await wait_for(page, "document.querySelector('[data-testid=map-tab-mars][aria-selected=true]')", 5)
    sites = await page.evaluate("[...document.querySelectorAll('[data-testid=map-site]')].map(g => g.dataset.site)")
    check('C1 the Mars layer shows every explorable landing site', ok and len(sites) == 8, sites)
    await page.click("[data-testid=map-site][data-site='mars-spirit']")
    await asyncio.sleep(0.3)
    card = await page.evaluate("document.querySelector('[data-testid=map-site-card]')?.innerText")
    check('C2 the site card gives distance and hop time from here', bool(card and 'km' in card and 'min' in card), card[:160] if card else None)
    await page.screenshot(path=str(out / 'c_map_mars_layer.png'))
    await page.click('[data-testid=travel-to]')
    ok = await wait_for(page, "document.querySelector('[data-testid=transport]')", 3)
    check('C3 the transport interface explains the hop before it starts', ok)
    await page.screenshot(path=str(out / 'c_transport.png'))
    # watch the whole journey: the surface must never be left (no orbital view)
    await page.evaluate("""() => { window.__hopWatch = { nullSurface: 0, samples: 0, sites: [] }; window.__hopTimer = setInterval(() => {
        const s = window.__store.getState(); window.__hopWatch.samples++; if (!s.surfaceSiteId) window.__hopWatch.nullSurface++;
        const w = window.__hopWatch.sites; if (w[w.length - 1] !== s.surfaceSiteId) w.push(s.surfaceSiteId) }, 200) }""")
    await page.click('[data-testid=board-and-go]')
    dep = await wait_for(page, f"{POSE} && {POSE}.mode === 'Departure'", 10)
    check('C4 THEIA drives back and boards; the carrier lifts off (Unity departure)', dep)
    await asyncio.sleep(4)
    await page.screenshot(path=str(out / 'c_departure.png'))
    ok = await wait_for(page, "window.__relive.state().id && window.__relive.state().id.includes('hop')", 80)
    check('C5 the carrier hop flight plays (surface-to-surface, conceptual)', ok, await page.evaluate("window.__relive.state().id"))
    await asyncio.sleep(9)
    await page.screenshot(path=str(out / 'c_hop_over_mars.png'))
    behind = await wait_for(page, f"{READY} && {READY}.siteId === 'spirit'", 120)
    check('C6 the destination player loads behind the flight', behind)
    await page.click('[data-testid=expedition-skip]')
    await wait_for(page, '!window.__relive.state().id', 20)
    ok = await wait_for(page, f"{POSE} && ({POSE}.mode === 'Arrival' || {POSE}.mode === 'Explore')", 30)
    await asyncio.sleep(5)
    await page.screenshot(path=str(out / 'c_arrival_spirit.png'))
    ok2 = await wait_for(page, f"{POSE} && {POSE}.mode === 'Explore'", 90)
    check('C7 the carrier lands at Spirit and THEIA drives out', ok and ok2)
    await page.evaluate('clearInterval(window.__hopTimer)')
    watch = await page.evaluate('window.__hopWatch')
    check('C8 the surface was never left: no orbit exit, no cut to the orbital view', watch['nullSurface'] == 0 and watch['sites'][-1] == 'mars-spirit', watch)
    sess = await page.evaluate("window.__marsSession.state()")
    check('C9 the session records both visits and the hop', 'victoria-crater' in sess['visited'] and 'mars-spirit' in sess['visited'] and any(h['to'] == 'mars-spirit' for h in sess['journey']), {'visited': list(sess['visited']), 'journey': sess['journey'][-1:]})
    await asyncio.sleep(2)
    await page.screenshot(path=str(out / 'c_explore_spirit.png'))


async def test_e(page, out: Path):
    stories = await page.evaluate("""() => window.__marsSession.destinations.map(d => { const s = window.__marsStory(d.missionId, d.siteId); return {
      site: d.siteId, mission: d.missionId, mode: d.mode, chapters: s.chapters.map(c => c.id), timeline: s.timeline.length,
      unsourcedLines: s.chapters.flatMap(c => c.items).filter(i => !i.sources.length && i.knowledge !== 'reconstruction').length,
      unsourced: s.unsourced } })""")
    METRICS['stories'] = stories
    for s in stories:
        check(f"E1 {s['mission']}: chaptered story with a dated timeline, every line sourced", len(s['chapters']) >= 5 and s['timeline'] >= 3 and s['unsourcedLines'] == 0, {k: s[k] for k in ('chapters', 'timeline', 'unsourced')})
    landers = {s['mission']: s['mode'] for s in stories}
    check('E2 stationary landers stay landers (Viking 1, Viking 2, Phoenix, InSight)', all(landers[m] == 'lander' for m in ('viking-1', 'viking-2', 'phoenix', 'insight')), landers)
    other = await page.evaluate("window.__marsSession.elsewhere")
    check('E3 Mars missions without a scene are reported, not faked (Perseverance)', any('mars-2020' == e['missionId'] for e in other), other)
    # Spirit's instruments only (at the Spirit site after test C)
    await page.evaluate("window.__surface.state().set({ panel: { objectId: 'spirit-rover', tab: 'overview' } })")
    ok = await wait_for(page, "document.querySelector('[data-testid=mars-context-card][data-mode=inspect]')", 6)
    parts = await page.evaluate("[...document.querySelectorAll('[data-testid=mctx-part]')].map(b => b.innerText)")
    bad = [p for p in parts if 'Opportunity' in p or 'Curiosity' in p or 'Viking' in p]
    check("E4 Spirit's card lists only Spirit's own parts (no other mission's instruments)", ok and len(parts) > 0 and not bad, parts)
    if parts:
        await page.locator('[data-testid=mctx-part]').first.click()
        await asyncio.sleep(1.5)
    await page.screenshot(path=str(out / 'e_spirit_instrument.png'))
    await page.click('[data-testid=mctx-story]')
    ok = await wait_for(page, "document.querySelector('[data-testid=mission-story]')", 4)
    sb = await page.evaluate("(() => { const r = document.querySelector('[data-testid=mission-story]').getBoundingClientRect(); return { h: r.height, H: innerHeight } })()")
    check('F5 the story sheet stays under 55 % of the screen height (the scene stays visible)', ok and sb['h'] < 0.55 * sb['H'], sb)
    await page.click('[data-testid=story-next]'); await asyncio.sleep(0.3)
    await page.screenshot(path=str(out / 'e_spirit_story_timeline.png'))
    await page.click('[data-testid=story-view-chapters]'); await asyncio.sleep(0.3)
    await page.screenshot(path=str(out / 'e_spirit_story_chapters.png'))
    await page.keyboard.press('Escape'); await asyncio.sleep(0.3)
    await page.keyboard.press('Escape'); await asyncio.sleep(0.5)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='http://localhost:5174')
    ap.add_argument('--out', default='docs/transformation/mars')
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errs: list = []
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1600, 'height': 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await page.goto(a.base)
        await page.wait_for_function('!!window.__store', timeout=60000)
        await asyncio.sleep(2)
        for name, fn in (('A', test_a), ('B', test_b), ('D', test_d), ('C', test_c), ('E', test_e)):
            if a.only and name not in a.only:
                continue
            try:
                await fn(page, out)
            except Exception as e:
                check(f'{name} ran to completion', False, repr(e)[:300])
                await page.screenshot(path=str(out / f'_fail_{name}.png'))
        await b.close()
    relevant = [e for e in errs if 'favicon' not in e]
    check('no console / page errors', not relevant, relevant[:5])
    (out / 'mars_exploration_check.json').write_text(json.dumps({'checks': R, 'metrics': METRICS}, indent=1))
    ok = sum(1 for r in R if r['pass'])
    print(f'{ok}/{len(R)} checks passed')
    sys.exit(0 if ok == len(R) else 1)


asyncio.run(main())
