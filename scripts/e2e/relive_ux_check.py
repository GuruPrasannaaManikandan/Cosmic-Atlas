"""
Mission-player UX acceptance (real Chrome): story cards in a corner and never over the vehicle, compact chrome,
cinematic mode, explanations toggle, "How do we know?" with the full record, empty telemetry hidden, tablet / phone
layouts, Apollo 11 cards, and the plain-language Moon inspection. Screenshots go to --out.

Usage: python scripts/e2e/relive_ux_check.py --base http://localhost:5174 --out docs/transformation/ux/check
"""
import argparse, asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

R = []
def rec(name, ok, detail=''):
    R.append((name, bool(ok), detail)); print(('PASS' if ok else 'FAIL'), name, detail, flush=True)

BOX = "(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return r.width ? [r.x, r.y, r.width, r.height] : null }"

async def open_replay(page, mid):
    await page.evaluate(f"window.__relive.relive.open('{mid}')"); await page.wait_for_selector('[data-testid=relive-begin]')
    await page.click('[data-testid=relive-begin]'); await asyncio.sleep(2)

async def seek(page, ev):
    await page.evaluate(f"(() => {{ const R = window.__relive; const i = R.clock.script.events.findIndex(e => e.id === '{ev}'); R.relive.seekEvent(i); R.relive.play() }})()")
    await asyncio.sleep(4.4)

async def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--base', default='http://localhost:5174'); ap.add_argument('--out', default='docs/transformation/ux/check')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': 1600, 'height': 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await page.goto(a.base); await page.wait_for_function('!!window.__relive', timeout=60000); await asyncio.sleep(2)

        # ── Opportunity: card placement against the vehicle, chrome size
        await open_replay(page, 'mer-opportunity')
        bad = []
        for ev in ['liftoff', 'fairing', 'sep', 'entry', 'chute', 'lander-sep', 'airbags', 'impact', 'rest', 'petals', 'egress', 'water']:
            await seek(page, ev)
            card = await page.evaluate(BOX, '[data-testid=relive-card]')
            subj = await page.evaluate("(() => { const s = window.__reliveScene.live.subjectScreen; return [(s.x + 1) / 2 * innerWidth, (1 - s.y) / 2 * innerHeight, s.r * innerHeight / 2] })()")
            inside = card and card[0] <= subj[0] <= card[0] + card[2] and card[1] <= subj[1] <= card[1] + card[3]
            if not card or inside: bad.append(ev)
        rec('story card shown and never over the vehicle centre (12 events)', not bad, str(bad))
        top = await page.evaluate(BOX, '.relive-top'); bot = await page.evaluate(BOX, '.relive-bottom')
        rec('toolbar + timeline use under 18% of the height', top and bot and (top[3] + bot[3]) / 900 < 0.18, f'{top[3] if top else None} + {bot[3] if bot else None} px')
        txt = await page.inner_text('[data-testid=relive-card]')
        rec('default card has no internal record vocabulary', not any(w in txt.upper() for w in ['CONFIDENCE', 'HOW TIMED', 'SHOWN AS', 'TIME NOT PUBLISHED']), txt[:80])
        await seek(page, 'fairing')
        tele = await page.evaluate(BOX, '[data-testid=relive-telemetry]')
        rec('no empty telemetry box when nothing was published', tele is None)
        await seek(page, 'chute')
        rec('historical values shown when published (parachute)', await page.evaluate(BOX, '[data-testid=relive-telemetry]') is not None)
        await page.screenshot(path=str(out / 'opportunity_chute.png'))
        # How do we know?
        await page.click('[data-testid=relive-card-know]'); await asyncio.sleep(0.5)
        panel = await page.inner_text('[data-testid=relive-info-panel]')
        await page.click('[data-testid=relive-evidence] details summary'); await asyncio.sleep(0.3)
        rec('"How do we know?" holds the full record and sources', 'Full record' in panel and await page.is_visible('[data-testid=relive-card-record]') and 'Sources' in panel.title() or 'SOURCES' in panel.upper())
        await page.screenshot(path=str(out / 'opportunity_how_do_we_know.png'))
        await page.keyboard.press('Escape'); await asyncio.sleep(0.3)
        # explanations toggle
        await seek(page, 'airbags')
        await page.click('[data-testid=relive-explain]'); await asyncio.sleep(0.3)
        hidden = not await page.is_visible('[data-testid=relive-card]')
        await page.click('[data-testid=relive-explain]'); await asyncio.sleep(0.3)
        rec('explanations can be hidden and shown', hidden)
        # cinematic mode
        await page.click('[data-testid=relive-cinema]'); await page.mouse.move(5, 5); await asyncio.sleep(3.2)
        st = await page.evaluate("(() => { const R = document.querySelector('[data-testid=relive-root]'); return { chrome: R.dataset.chrome, top: getComputedStyle(document.querySelector('.relive-top')).opacity, status: R.dataset.status } })()")
        await page.screenshot(path=str(out / 'opportunity_cinematic.png'))
        rec('cinematic mode hides the chrome and keeps playing', st['chrome'] == 'hidden' and float(st['top']) < 0.1 and st['status'] == 'playing', json.dumps(st))
        await page.mouse.move(600, 400); await asyncio.sleep(0.6)
        rec('moving the pointer reveals the controls in cinematic mode', await page.evaluate("document.querySelector('[data-testid=relive-root]').dataset.chrome") != 'hidden')
        await page.keyboard.press('Escape'); await asyncio.sleep(0.4)
        rec('Esc leaves cinematic mode (not the replay)', await page.evaluate("!document.querySelector('[data-testid=relive-root]').dataset.cinema && !!document.querySelector('[data-testid=relive-root]')"))
        # ending
        await page.evaluate("(() => { const R = window.__relive; R.relive.seek(R.state().length - 1.5); R.relive.play() })()"); await asyncio.sleep(4)
        end = await page.inner_text('[data-testid=relive-ended]')
        rec('the ending says what happened and what was left behind', 'left behind' in end.lower() and await page.is_visible('[data-testid=relive-to-surface]'))
        await page.screenshot(path=str(out / 'opportunity_ended.png'))
        await page.click('[data-testid=relive-exit]'); await asyncio.sleep(1)

        # ── Apollo 11
        await open_replay(page, 'apollo-11')
        for ev in ['liftoff', 'les-jett', 'landing', 'lrrr', 'splashdown']:
            await seek(page, ev); await page.screenshot(path=str(out / f'apollo11_{ev}.png'))
        t = await page.inner_text('[data-testid=relive-card]')
        rec('Apollo 11 cards use plain language (splashdown)', 'Splashdown' in t, t[:70])
        await page.click('[data-testid=relive-exit]'); await asyncio.sleep(1)

        # ── tablet and phone
        for name, vp in (('tablet', (820, 1180)), ('phone', (390, 844))):
            await page.set_viewport_size({'width': vp[0], 'height': vp[1]})
            await open_replay(page, 'mer-opportunity'); await seek(page, 'chute')
            ov = await page.evaluate("document.documentElement.scrollWidth > innerWidth")
            top = await page.evaluate(BOX, '.relive-top'); bot = await page.evaluate(BOX, '.relive-bottom'); card = await page.evaluate(BOX, '[data-testid=relive-card]')
            share = (top[3] + bot[3]) / vp[1] if top and bot else 1
            rec(f'{name}: no horizontal overflow, chrome under 22%, card on screen', not ov and share < 0.22 and card and card[0] >= 0 and card[0] + card[2] <= vp[0] + 1, f'chrome {share:.2f}')
            await page.screenshot(path=str(out / f'opportunity_{name}.png'))
            await page.click('[data-testid=relive-exit]'); await asyncio.sleep(1)
        await page.set_viewport_size({'width': 1600, 'height': 900})

        # ── Moon: a plain first line when inspecting hardware
        await page.evaluate("window.__store.getState().set({ phase: 'explore' }); window.__store.getState().enterSurface('tranquility-base')")
        await page.wait_for_function("!!document.querySelector('.surf-top')", timeout=60000); await asyncio.sleep(8)
        await page.evaluate("window.__surface.state().set({ intro: false, panel: { objectId: 'a11-lrrr', tab: 'inspect' } })")
        await asyncio.sleep(1.5)
        plain = await page.evaluate("document.querySelector('[data-testid=object-plain]')?.textContent || null")
        rec('Moon: inspecting the laser reflector opens with a plain explanation', plain and 'laser' in plain.lower(), (plain or '')[:90])
        await page.screenshot(path=str(out / 'moon_lrrr_record.png'))
        await b.close()
    rec('no console errors', not errs, str(errs[:4]))
    (out / 'relive_ux_check.json').write_text(json.dumps(R, indent=1))
    passed = sum(1 for _, ok, _ in R if ok)
    print(f'{passed}/{len(R)} checks passed')
    sys.exit(0 if passed == len(R) else 1)

asyncio.run(main())
