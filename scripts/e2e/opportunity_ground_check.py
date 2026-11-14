"""
Opportunity replay after touchdown: is the rover on the DRAWN ground, in view, with the camera above the terrain?

For egress and every surface milestone (its establishing shot and its close shot), measured in the page:
  - wheel gaps: the six MER wheel contact points against the drawn surface (window.__oppGround: the same function the
    patch mesh and the measured layers' drawn heights use) -> min / max gap (m)
  - camera clearance above the drawn ground (m)
  - line of sight from the camera to the rover above the drawn terrain
  - the rover inside the frame (NDC) and its size on screen (fraction of the height)

Usage: python scripts/e2e/opportunity_ground_check.py [--out docs/transformation/mars-landing/after/opportunity]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from playwright.async_api import async_playwright

PROBE = r"""async () => {
  const S = window.__reliveScene, L = S.live, f = L.frame, G = window.__oppGround
  const V3 = S.camera.position.constructor // three's Vector3, without importing three (dev server and production)
  const rover = f.objects.find((o) => o.key === 'rover')
  if (!rover) return null
  const F = f.focus, ce = L.camEye, cam = [F[0] + ce[0], F[1] + ce[1], F[2] + ce[2]]
  // wheel gaps for the rover's pose: its up vector is fwd, its side is side (front = fwd x side)
  const up = rover.fwd, side = rover.side
  const front = [up[1] * side[2] - up[2] * side[1], up[2] * side[0] - up[0] * side[2], up[0] * side[1] - up[1] * side[0]]
  const wheels = [[-0.6, 0.7], [-0.6, 0], [-0.6, -0.68], [0.6, 0.7], [0.6, 0], [0.6, -0.68]]
  const gaps = wheels.map(([x, z]) => {
    const p = [rover.pos[0] + side[0] * x + front[0] * z, rover.pos[1] + side[1] * x + front[1] * z, rover.pos[2] + side[2] * x + front[2] * z]
    return p[1] - G.ground(p[0], -p[2])
  })
  const camGround = cam[1] - G.ground(cam[0], -cam[2])
  // sight: camera -> rover centre (0.7 m up), above the drawn terrain (2 m around the rover excluded)
  const tgt = [rover.pos[0], rover.pos[1] + 0.7, rover.pos[2]]
  const d = [cam[0] - tgt[0], cam[1] - tgt[1], cam[2] - tgt[2]], len = Math.hypot(...d)
  let blocked = 0
  for (let i = 1; i < 80; i++) { const u = i / 80; if (u * len < 2) continue; const q = [tgt[0] + d[0] * u, tgt[1] + d[1] * u, tgt[2] + d[2] * u]; if (G.ground(q[0], -q[2]) + 0.25 > q[1]) blocked++ }
  const ndc = new V3(rover.pos[0] - F[0], rover.pos[1] + 0.7 - F[1], rover.pos[2] - F[2]).project(S.camera)
  const top = new V3(rover.pos[0] - F[0], rover.pos[1] + 1.5 - F[1], rover.pos[2] - F[2]).project(S.camera)
  const bot = new V3(rover.pos[0] - F[0], rover.pos[1] - F[1], rover.pos[2] - F[2]).project(S.camera)
  return { gapMin: Math.min(...gaps), gapMax: Math.max(...gaps), camGround, blocked, inFrame: Math.abs(ndc.x) < 1 && Math.abs(ndc.y) < 1 && ndc.z < 1, screen: Math.abs(top.y - bot.y) / 2, sunUp: f.sun[1] }
}"""


async def main(out: Path, base: str = 'http://localhost:5173') -> int:
    out.mkdir(parents=True, exist_ok=True)
    rep = {"shots": {}, "checks": [], "errors": []}

    def check(name, ok, detail=""):
        rep["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {('- ' + json.dumps(detail)[:300]) if detail != '' else ''}", flush=True)

    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        ctx = await b.new_context(viewport={"width": 1600, "height": 900})
        await ctx.add_init_script("try{localStorage.setItem('abnf.opening.seen','1')}catch(e){}")
        page = await ctx.new_page()
        page.on("console", lambda m: rep["errors"].append(m.text[:200]) if m.type == "error" else None)
        await page.goto(base, wait_until="networkidle")
        await asyncio.sleep(3)
        await page.click('[data-testid="relive-mer-opportunity"]')
        await page.wait_for_selector('[data-testid="relive-intro"]')
        await page.click('[data-testid="relive-begin"]')
        await asyncio.sleep(2)
        await page.wait_for_function("() => window.__oppGround")
        evs = await page.evaluate("window.__relive.clock.script.events.map(e => [e.id, e.t])")
        ids = [e for e in evs if e[0] in ("egress",)] + [e for e in evs if e[1] >= next(x[1] for x in evs if x[0] == "water")]
        for k, (eid, t) in enumerate(ids):
            nxt = ids[k + 1][1] if k + 1 < len(ids) else t + 86400
            for tag, tt in (("set", t + 5), ("close", t + (nxt - t) * 0.3 + 5)):
                await page.evaluate(f"window.__relive.relive.pause(); window.__relive.relive.seekMet({tt})")
                await asyncio.sleep(2.4)
                m = await page.evaluate(PROBE)
                if m:
                    rep["shots"][f"{eid}:{tag}"] = {k2: (round(v, 3) if isinstance(v, float) else v) for k2, v in m.items()}
                    await page.screenshot(path=str(out / f"{eid}_{tag}.jpg"), type="jpeg", quality=82)
        S = rep["shots"]
        print(json.dumps(S, indent=0)[:3000])
        gmin = min(v["gapMin"] for v in S.values()); gmax = max(v["gapMax"] for v in S.values())
        check("R1 the rover rests on the drawn ground at every milestone (no wheel below it; the carrying wheel touches: min gap <= 2 cm)", gmin >= -0.005 and all(v["gapMin"] <= 0.02 for v in S.values()), {"minGap": gmin, "maxGap": gmax})
        check("R2 no wheel floats far above the ground (max gap <= 25 cm, rigid model on rough ground)", gmax <= 0.25, {"maxGap": gmax})
        cg = min(v["camGround"] for v in S.values())
        check("R3 the camera is never below or inside the drawn terrain (>= 1 m)", cg >= 1.0, {"minClearance": round(cg, 2)})
        bl = {k: v["blocked"] for k, v in S.items() if v["blocked"]}
        check("R4 the rover is not hidden behind terrain in any shot", not bl, bl)
        out_of = [k for k, v in S.items() if not v["inFrame"]]
        check("R5 the rover is in the frame in every shot", not out_of, out_of)
        small = {k: v["screen"] for k, v in S.items() if k.endswith(":close") and v["screen"] < 0.08}
        check("R6 the close shots show the rover clearly (>= 8 % of the screen height)", not small, small)
        dark = [k for k, v in S.items() if v["sunUp"] < 0.2]
        check("R7 the surface milestones are lit (Sun above ~12 deg)", not dark, dark)
        await b.close()
    (out / "opportunity_ground_report.json").write_text(json.dumps(rep, indent=1))
    n = sum(c["pass"] for c in rep["checks"])
    print(f"{n}/{len(rep['checks'])} passed")
    return 0 if n == len(rep["checks"]) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/transformation/mars-landing/after/opportunity")
    ap.add_argument("--base", default="http://localhost:5173")
    a = ap.parse_args()
    sys.exit(asyncio.run(main(Path(a.out), a.base)))
