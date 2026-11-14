"""Watch a whole mission replay the way a visitor does and keep a frame every few seconds (visual review).

    python scripts/e2e/mission_playback_review.py --mission parker [--base http://localhost:5173] [--every 3] [--cinematic]

Plays from the start at normal speed until the replay ends, saving <out>/<mission>/f_<seconds>.jpg and contact sheets
(sheet_NN.jpg, 12 frames each, labelled with the replay time). Written after the 13 Nov 2026 review of the user's
screen recordings, where automated checks had passed while most of the playback showed bare orbit lines.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from playwright.async_api import async_playwright

SCRIPT = {"parker": "parker-solar-probe", "juno": "juno", "cassini": "cassini"}


async def main(base: str, mission: str, out: Path, every: float, cinematic: bool, limit: float) -> int:
    out = out / mission
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.jpg"):
        f.unlink()
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        pg = await ctx.new_page()
        errors: list[str] = []
        pg.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
        await pg.goto(base, wait_until="load", timeout=120000)
        await pg.wait_for_function("!!window.__relive", timeout=90000)
        await pg.evaluate(f"window.__relive.relive.open('{SCRIPT[mission]}', {{ restart: true }})")
        await pg.wait_for_function("document.querySelector('[data-testid=m3d-view]')?.dataset.status === 'ready'", timeout=300000)
        await pg.evaluate("window.__relive.relive.seekMet(-120); window.__relive.relive.play && window.__relive.relive.play()")
        if cinematic:
            btn = await pg.query_selector("button:has-text('Cinematic')")
            if btn:
                await btn.click()
        t0 = time.time()
        frames = []
        while True:
            el = time.time() - t0
            st = await pg.evaluate("window.__relive.state ? window.__relive.state().status : (window.__relive.useRelive?.getState?.().status ?? '')")
            path = out / f"f_{int(el):04d}.jpg"
            await pg.screenshot(path=str(path), type="jpeg", quality=80)
            frames.append((int(el), path))
            if st == "ended" or el > limit:
                break
            await asyncio.sleep(max(0.0, every - (time.time() - t0 - el)))
        await b.close()
    tiles = []
    for sec, path in frames:
        im = cv2.imread(str(path))
        im = cv2.resize(im, (576, 360))
        cv2.putText(im, f"{mission} t={sec}s", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        tiles.append(im)
    for k in range(0, len(tiles), 12):
        g = tiles[k:k + 12]
        while len(g) < 12:
            g.append(np.zeros_like(tiles[0]))
        cv2.imwrite(str(out / f"sheet_{k // 12:02d}.jpg"), np.vstack([np.hstack(g[r * 4:r * 4 + 4]) for r in range(3)]), [cv2.IMWRITE_JPEG_QUALITY, 80])
    print(f"{mission}: {len(frames)} frames, {int(frames[-1][0])} s, console errors: {len(errors)}")
    for e in errors[:5]:
        print("  ", e)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--mission", choices=list(SCRIPT), required=True)
    ap.add_argument("--out", default="docs/qa/video-review/after")
    ap.add_argument("--every", type=float, default=3.0)
    ap.add_argument("--cinematic", action="store_true")
    ap.add_argument("--limit", type=float, default=420)
    a = ap.parse_args()
    sys.exit(asyncio.run(main(a.base, a.mission, Path(a.out), a.every, a.cinematic, a.limit)))
