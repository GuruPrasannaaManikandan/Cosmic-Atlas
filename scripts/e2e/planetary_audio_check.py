"""
Browser verification of the planetary audio system (one engine, real settings, physics-gated sound).

  A  Autoplay: the context waits for a user gesture, then starts (one context for the whole app)
  B  Settings: category volume persists across a reload; the panel shows where-you-are acoustics
  C  Mute: the master switch silences the graph (master gain -> 0) and narration (volume 0)
  D  Earth launch (Apollo 11 replay): engine roar in air on the pad; in space the external engine / airflow are gone
  E  Mars landing (Opportunity replay): the airbag landing cues play; no sky-crane cue exists for MER
  F  THEIA (Unity Mars scene): driving starts the motor + wheel grains; stopping silences the motor
  G  Dust storm: the simulated storm raises wind / dust audio and is applied in the Unity scene (weather report)
  H  Narration ducking: while the narrator speaks, ambience is ducked; it recovers afterwards
  I  Performance: frame time on Mars with the soundscape running vs muted

Usage: python scripts/e2e/planetary_audio_check.py --base http://localhost:5173 --out docs/qa/planetary-audio
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

PROBE = "window.__soundProbe()"
PA = "({ owner: window.__planetaryAudio.stats.owner(), medium: window.__planetaryAudio.stats.medium, levels: { ...window.__planetaryAudio.stats.levels }, grains: window.__planetaryAudio.stats.grains, oneShots: window.__planetaryAudio.stats.oneShots })"
MA = "({ requested: window.__missionAudio.stats.cuesRequested, played: window.__missionAudio.stats.cuesPlayed, silenced: window.__missionAudio.stats.cuesSilenced, last: window.__missionAudio.stats.last.slice(-12) })"
READY = 'window.__marsBridge.last.ready'
POSE = 'window.__marsBridge.last.pose'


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


async def main(base: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rep = {"checks": [], "errors": [], "metrics": {}}

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "pass": bool(ok), "detail": detail if isinstance(detail, (dict, list)) else str(detail)[:400]})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + json.dumps(detail)[:300]) if detail != '' else ''}", flush=True)

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        ctx = await b.new_context(viewport={"width": 1600, "height": 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1');localStorage.setItem('cosmic_academy_dismissed','1')}catch(e){}")
        # record what the narrator hands to the speech engine (volume), without needing a voice in headless Chrome
        await ctx.add_init_script("""(() => { if (!window.speechSynthesis) return; window.__spoken = []; const sp = window.speechSynthesis.speak.bind(window.speechSynthesis);
          window.speechSynthesis.speak = (u) => { window.__spoken.push({ volume: u.volume, text: (u.text || '').slice(0, 40) }); try { sp(u) } catch (e) {} } })()""")
        page = await ctx.new_page()
        page.on("console", lambda m: rep["errors"].append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: rep["errors"].append("PAGEERROR " + str(e)[:200]))
        shot = lambda name: page.screenshot(path=str(out / f"{name}.png"))
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__soundProbe && window.__planetaryAudio")
        await asyncio.sleep(2)

        # ------------------------------------------------------------ A: autoplay
        s0 = await page.evaluate(PROBE)
        await page.mouse.click(8, 450)  # the first gesture
        await asyncio.sleep(0.6)
        s1 = await page.evaluate(PROBE)
        check("A1 no sound before a user gesture; the first click starts the one shared audio context", s0["state"] in ("none", "suspended") and s1["state"] == "running", {"before": s0["state"], "after": s1["state"]})
        check("A2 one context and four buses (ambience, mechanical, mission, cinematic)", sorted(s1["buses"].keys()) == ["ambience", "cinematic", "mechanical", "mission"], s1["buses"])

        # ------------------------------------------------------------ B: settings persist
        await page.get_by_test_id("sound-button").click()
        await page.get_by_test_id("sound-panel").wait_for()
        await page.get_by_test_id("vol-ambience").fill("30")
        await page.get_by_test_id("vol-master").fill("55")
        await asyncio.sleep(0.4)
        await shot("b_sound_panel")
        stored = await page.evaluate("JSON.parse(localStorage.getItem('abnf.audio.v1'))")
        await page.reload(wait_until="networkidle")
        await page.wait_for_function("() => window.__soundProbe")
        await page.mouse.click(8, 450)
        await asyncio.sleep(2)  # the buses ease to their level (time constant 0.25 s)
        s2 = await page.evaluate(PROBE)
        check("B1 category and master volumes are saved and restored after a reload", abs(stored["ambience"] - 0.3) < 1e-6 and abs(s2["settings"]["ambience"] - 0.3) < 1e-6 and abs(s2["settings"]["master"] - 0.55) < 1e-6, {"stored": stored, "afterReload": s2["settings"]})
        check("B2 the restored volumes are applied on the audio graph", abs((s2["buses"]["ambience"] or 0) - 0.3) < 0.02 and abs((s2["master"] or 0) - 0.55) < 0.02, {"master": s2["master"], "buses": s2["buses"]})

        # ------------------------------------------------------------ C: mute
        await page.get_by_test_id("sound-button").click()
        await page.get_by_test_id("sound-toggle").click()
        await asyncio.sleep(0.6)
        s3 = await page.evaluate(PROBE)
        check("C1 the master switch silences everything (master gain 0, narration volume 0)", s3["settings"]["muted"] and s3["master"] < 0.005 and s3["narration"] == 0, {"master": s3["master"], "narration": s3["narration"]})
        await page.get_by_test_id("sound-toggle").click()
        await asyncio.sleep(0.6)
        s4 = await page.evaluate(PROBE)
        check("C2 switching it back on restores the chosen master volume", not s4["settings"]["muted"] and abs(s4["master"] - 0.55) < 0.02, {"master": s4["master"]})
        await page.keyboard.press("Escape")

        # ------------------------------------------------------------ D: Earth launch
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__soundProbe")
        await asyncio.sleep(3)  # the Relive card click below is the user gesture
        await page.click('[data-testid="relive-apollo-11"]')
        await page.wait_for_selector('[data-testid="relive-intro"]', timeout=30000)
        await page.click('[data-testid="relive-begin"]')
        await asyncio.sleep(2)
        ev = await page.evaluate("Object.fromEntries(window.__relive.clock.script.events.map(e=>[e.id,e.t]))")
        rep["metrics"]["a11Events"] = list(ev.keys())[:20]
        t_lift = ev.get("liftoff", 0)
        await page.evaluate(f"window.__relive.relive.seekMet({t_lift + 4}); window.__relive.relive.play()")
        await asyncio.sleep(3.5)
        pad = await page.evaluate(PA)
        await shot("d_launch_pad")
        check("D1 at liftoff (in air, near the pad) the engine is heard through the air", pad["owner"] == "relive" and pad["medium"] == "earth" and pad["levels"].get("engine", 0) > 0.3, pad)
        await page.evaluate(f"window.__relive.relive.seekMet({t_lift + 3 * 3600}); window.__relive.relive.play()")
        await asyncio.sleep(3.5)
        spc = await page.evaluate(PA)
        await shot("d_space")
        lv = spc["levels"]
        check("D2 in space there is no external engine, airflow or wind (vacuum)", spc["medium"] == "space" and lv.get("engine", 0) == 0 and lv.get("air", 0) == 0 and lv.get("wind", 0) == 0, spc)
        await page.evaluate("window.__relive.relive.close && window.__relive.relive.close()")
        await asyncio.sleep(2)

        # ------------------------------------------------------------ E: Opportunity landing
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__soundProbe")
        await asyncio.sleep(3)  # the Relive card click below is the user gesture
        await page.click('[data-testid="relive-mer-opportunity"]')
        await page.wait_for_selector('[data-testid="relive-intro"]', timeout=30000)
        await page.click('[data-testid="relive-begin"]')
        await asyncio.sleep(2)
        await page.wait_for_function("() => window.__missionAudio")
        cues = await page.evaluate("window.__relive.clock.script.events.map(e => [e.id, e.t, e.cue || null])")
        rep["metrics"]["oppCues"] = cues
        all_cues = {c[2] for c in cues if c[2]}
        check("E1 the MER landing uses airbags, retro-rockets, retraction, petals and egress; no sky-crane cue", {"airbag", "retro", "retract", "petals", "egress"} <= all_cues and not any("crane" in (c or "") for c in all_cues), sorted(all_cues))
        t_air = next(c[1] for c in cues if c[2] == "airbag")
        before = await page.evaluate(MA)
        await page.evaluate(f"window.__relive.relive.seekMet({t_air - 3}); window.__relive.relive.play()")
        await wait_for(page, "window.__missionAudio.stats.last.some(x => x.cue === 'airbag')", 25)
        after = await page.evaluate(MA)
        played = [x["cue"] for x in after["last"]]
        rep["metrics"]["oppCueLog"] = after
        check("E2 playing through the airbag inflation plays an audible cue in the Martian air", after["requested"] > before["requested"] and "airbag" in played and all(x["medium"] == "mars" and x["gain"] > 0.05 for x in after["last"] if x["cue"] == "airbag"), after["last"][-4:])
        await page.evaluate("window.__relive.relive.close && window.__relive.relive.close()")

        # ------------------------------------------------------------ F/G/I: THEIA, storm, performance (Unity)
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store && window.__soundProbe")
        await page.mouse.click(8, 450)
        await page.evaluate("window.__store.getState().enterSurface('victoria-crater')")
        ok = await wait_for(page, f"{READY} && !{READY}.siteId", 300)
        check("F0 the Unity Mars scene is ready (Victoria crater)", ok)
        if ok:
            await wait_for(page, f"{POSE} && {POSE}.mode === 'Explore'", 30)
            await asyncio.sleep(3)
            canvas = await page.query_selector("#mars-canvas")
            box = await canvas.bounding_box()
            await page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            idle = await page.evaluate(PA)
            g0 = idle["grains"]
            await page.keyboard.down("KeyW")
            await asyncio.sleep(3)
            drv = await page.evaluate(PA)
            await shot("f_theia_driving")
            await page.keyboard.up("KeyW")
            check("F1 driving THEIA: motor whine and wheel-on-regolith grains (in thin Martian air)", drv["owner"] == "mars-surface" and drv["medium"] == "mars" and drv["levels"].get("motor", 0) > 0 and drv["grains"] > g0, {"motor": drv["levels"].get("motor"), "grains": drv["grains"] - g0})
            await asyncio.sleep(3)
            stop = await page.evaluate(PA)
            check("F2 when THEIA stops, the motor stops (nothing continues after its event)", stop["levels"].get("motor", 1) < 0.002, {"motor": stop["levels"].get("motor")})
            calm = stop["levels"]
            st_on = await page.evaluate("window.__mars && window.__mars.stats")
            # storm: the pause menu (Esc) -> Simulate a dust storm
            await page.keyboard.press("Escape")
            await asyncio.sleep(0.6)
            await page.get_by_test_id("weather-storm").click()
            await asyncio.sleep(20)
            w = await page.evaluate("window.__marsWeather.state()")
            storm = await page.evaluate(PA)
            rep_w = await page.evaluate("window.__marsBridge.last.weather || null")
            await shot("g_dust_storm")
            check("G1 the simulated dust storm builds up: wind and dust audio rise above the calm levels", w["mode"] == "storm" and storm["levels"].get("wind", 0) > calm.get("wind", 0) * 1.5 and storm["levels"].get("dust", 0) > calm.get("dust", 0), {"weather": {k: w[k] for k in ("mode", "dust", "windMs")}, "calm": {k: calm.get(k) for k in ("wind", "dust")}, "storm": {k: storm["levels"].get(k) for k in ("wind", "dust")}})
            check("G2 the storm is applied in the Unity scene (dust particles, optical depth, fog)", bool(rep_w) and rep_w.get("dust", 0) > 0.3 and rep_w.get("tau", 0) > 0.6, rep_w)
            check("G3 a storm chip says it is simulated", await page.get_by_test_id("weather-chip").count() == 1, await page.get_by_test_id("weather-chip").inner_text() if await page.get_by_test_id("weather-chip").count() else "")
            await page.get_by_test_id("weather-chip").click()  # end the storm from its chip
            await wait_for(page, "window.__marsWeather.state().dust < 0.07", 60)  # let the dust clear (frame time)
            await asyncio.sleep(3)
            # I: performance, sound on vs muted (same scene, a few seconds each), using the surface's own Sound control
            snd = page.locator(".surf-top-actions [data-testid=sound-button]")
            check("I0 the Sound settings are reachable on the Mars surface (the app bar is hidden there)", await snd.count() == 1)
            stats = "window.__mars && window.__mars.stats"
            toggle = page.locator(".surf-top-actions [data-testid=sound-toggle]")
            centre = (box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.6)
            await asyncio.sleep(12)  # the scene settles after the storm
            samples = {"on": [], "off": []}
            muted = None
            for k, state in enumerate(["on", "off", "on", "off", "on"]):
                if k > 0:
                    await snd.click()
                    await toggle.click()
                    await asyncio.sleep(0.6)  # the master gain eases (time constant 50 ms)
                    if state == "off" and muted is None:
                        muted = await page.evaluate(PROBE)
                    await page.mouse.click(*centre)  # close the panel
                await asyncio.sleep(6)
                st = await page.evaluate(stats)
                if st:
                    samples[state].append(st["msP50"])
            rep["metrics"]["perf"] = {"p50": samples, "beforeStorm": st_on}
            check("I1 muting from the surface silences the soundscape", muted is not None and muted["master"] < 0.005, {"master": muted and muted["master"]})
            if len(samples["on"]) == 3 and len(samples["off"]) == 2:
                med = lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else sum(v) / len(v)
                check("I2 the soundscape does not cost frame time (median p50 sound on vs muted, within 10 % / 2 ms)", med(samples["on"]) <= max(med(samples["off"]) * 1.1, med(samples["off"]) + 2), samples)

        # ------------------------------------------------------------ H: ducking (Moon surface narrator)
        await page.goto(base, wait_until="networkidle")
        await page.wait_for_function("() => window.__store && window.__soundProbe")
        await page.mouse.click(8, 450)
        await page.evaluate("window.__store.getState().enterSurface('apollo-15')")  # the narrator belongs to the surface views
        await page.wait_for_function("() => window.__narrator", timeout=60000)
        await asyncio.sleep(2)
        await page.evaluate("() => { const n = window.__narrator.state(); n.set && n.set({ voice: true }); n.load('a11-lrrr', 'short'); n.play(0) }")
        await asyncio.sleep(0.6)
        dk = await page.evaluate(PROBE)
        spoken = await page.evaluate("window.__spoken || []")
        speech = await page.evaluate("'speechSynthesis' in window")
        check("H1 while the narrator speaks, ambience is ducked (and speech uses the narration volume)", (not speech) or (dk["duck"] < 1 and bool(spoken) and abs(spoken[-1]["volume"] - dk["narration"]) < 1e-6), {"duck": dk["duck"], "spoken": spoken[-1:], "narration": dk["narration"], "speechEngine": speech})
        await page.evaluate("() => window.__narrator.state().stop()")
        await asyncio.sleep(0.5)
        dk2 = await page.evaluate(PROBE)
        check("H2 stopping the narrator restores the ambience", dk2["duck"] == 1, {"duck": dk2["duck"]})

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
    ap.add_argument("--out", default="docs/qa/planetary-audio")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, Path(a.out))))
