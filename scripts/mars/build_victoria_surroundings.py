"""
Victoria crater surroundings: the terrain around the 1 m HiRISE tile that the Unity player's built-in Victoria scene
draws, so the tile no longer ends in a void (audit T1, docs/transformation/05-MARS-AUDIT.md).

The Victoria HiRISE DTM (DTEEC_001414_1780_001612_1780_U01) covers only ~1.3 x 1.7 km, so - unlike the M4 sites - a
horizon cannot come from the same DTM. Around it, Meridiani Planum is covered by USGS Astrogeology CONTROLLED CTX DTMs
(STAC collection mro_ctx_controlled_usgs_dtms, ~20 m posts). Two rings are mosaicked from them in the scene's exact
ENU frame (origin = the Victoria scene origin, the crater centre fitted to the DTM rim):

  horizon.bin/.json + horizon_albedo.jpg   24 m posts out to +-9 km
  far.bin/.json     + far_albedo.jpg       200 m posts out to +-30 km (CTX; gaps: MGS MOLA 463 m, labelled)

Continuity with the tile is solved in the data, not by colouring:
  0. registration: the CTX and HiRISE products are controlled separately and differ horizontally (measured here by
     correlating the tile's relief with the CTX DTM; ~440 m at Victoria); CTX is read in the tile's frame;
  1. datum: the CTX mosaic is shifted by the median (HiRISE - CTX) where both exist;
  2. local residual: what still differs along the tile (CTX smooths the 1 m relief) is measured on the overlap,
     extended outward by normalised Gaussian convolution and faded to zero over ~600 m, so the ring meets the tile's
     edge at the tile's own height instead of with a step;
  2b. the last four ring cells before the tile blend into the tile's edge height (nearest tile post);
  3. overlap: ring nodes on the tile take the tile's height 0.5 m lower (no z-fighting; the tile draws on top), and only
     nodes more than two ring cells inside the tile's valid area are left out - so the ring runs under the tile edge
     (no crack) and fills the tile's no-data notches;
  4. the far ring treats the horizon ring the same way.
Ground shade: CTX orthoimages of the same DTMs, mapped per channel onto the tile's own (ILLUSTRATIVE-tinted) ground
image by a least-squares fit on the overlap, so the tone carries across the seam.

  python -I scripts/mars/build_victoria_surroundings.py [--cache <dir>]
"""
from __future__ import annotations

import argparse, json, math, os, sys, time, urllib.request
from pathlib import Path

import numpy as np
import rasterio
import scipy.ndimage as nd
from PIL import Image
from pyproj import CRS, Transformer
from rasterio.windows import from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mars_sites import GDAL_ENV, gdal_href  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'unity' / 'CosmicAtlas' / 'Assets' / 'CosmicAtlas' / 'Mars' / 'Data'
R = 3396190.0
MARS_GEO = CRS.from_proj4(f'+proj=longlat +R={R} +no_defs')
STAC = 'https://stac.astrogeology.usgs.gov/api/search'
MOLA_URL = 'https://planetarymaps.usgs.gov/mosaic/Mars_MGS_MOLA_DEM_mosaic_global_463m.tif'

ap = argparse.ArgumentParser()
ap.add_argument('--out', default=str(ROOT / 'frontend' / 'public' / 'mars-sites' / 'victoria'))
ap.add_argument('--cache', default=None)
ap.add_argument('--mid-half', type=float, default=9000)
ap.add_argument('--mid-spacing', type=float, default=24)
ap.add_argument('--far-half', type=float, default=30000)
ap.add_argument('--far-spacing', type=float, default=200)
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
cache = Path(a.cache) if a.cache else None
if cache:
    cache.mkdir(parents=True, exist_ok=True)
t0 = time.time()


class Frame:
    """exact local ENU frame about (lat0, lon0) on the Mars sphere (same as build_site.py / build_far.py)"""

    def __init__(self, lat0_deg, lon0_deg):
        la, lo = math.radians(lat0_deg), math.radians(lon0_deg)
        self.p0 = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
        self.E = np.array([-math.sin(lo), math.cos(lo), 0.0])
        self.N = np.array([-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)])

    def latlon(self, e, n):
        v = R * self.p0 + e[..., None] * self.E + n[..., None] * self.N
        v /= np.linalg.norm(v, axis=-1, keepdims=True)
        return np.degrees(np.arcsin(v[..., 2])), np.degrees(np.arctan2(v[..., 1], v[..., 0]))

    def up(self, e, n, h):
        v = R * self.p0 + e[..., None] * self.E + n[..., None] * self.N
        u = v / np.linalg.norm(v, axis=-1, keepdims=True)
        return (((R + h)[..., None] * u - R * self.p0) * self.p0).sum(-1)


def sample(href, lat, lon, res, env=None):
    """bilinear sample at (lat, lon) from a decimated window read of a (cloud-optimised) GeoTIFF over HTTP"""
    with rasterio.Env(**{**GDAL_ENV, **(env or {})}), rasterio.open(gdal_href(href)) as src:
        tf = Transformer.from_crs(MARS_GEO, src.crs, always_xy=True)
        X, Y = tf.transform(((lon + 180) % 360) - 180, lat)
        X, Y = np.asarray(X), np.asarray(Y)
        b = src.bounds
        inside = (X > b.left) & (X < b.right) & (Y > b.bottom) & (Y < b.top)
        res_out = np.full(lat.shape, np.nan)
        if not inside.any():
            return res_out
        f = max(1, int(round(res / abs(src.transform.a))))
        pad = 2 * res
        x0, x1 = max(b.left, X[inside].min() - pad), min(b.right, X[inside].max() + pad)
        y0, y1 = max(b.bottom, Y[inside].min() - pad), min(b.top, Y[inside].max() + pad)
        w = from_bounds(x0, y0, x1, y1, src.transform)
        shape = (max(2, int(w.height // f)), max(2, int(w.width // f)))
        arr = src.read(1, window=w, out_shape=shape, boundless=True, fill_value=src.nodata if src.nodata is not None else 0).astype(np.float64)
        tr = src.window_transform(w)
        nod = src.nodata
    if nod is not None:
        arr[arr == nod] = np.nan
    arr[(arr < -1e20) | (arr > 1e20)] = np.nan
    sx, sy = tr.a * w.width / shape[1], tr.e * w.height / shape[0]
    fx, fy = (X - tr.c) / sx - 0.5, (Y - tr.f) / sy - 0.5
    xi, yi = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - xi, fy - yi
    h, w_ = arr.shape
    ok = inside & (xi >= 0) & (yi >= 0) & (xi < w_ - 1) & (yi < h - 1)
    xc, yc = np.clip(xi, 0, w_ - 2), np.clip(yi, 0, h - 2)
    v = (arr[yc, xc] * (1 - tx) * (1 - ty) + arr[yc, xc + 1] * tx * (1 - ty) + arr[yc + 1, xc] * (1 - tx) * ty + arr[yc + 1, xc + 1] * tx * ty)
    res_out[ok] = v[ok]
    return res_out


def write_grid(path_bin, path_json, up, spacing, e0, n0, meta):
    valid = ~np.isnan(up)
    lo, hi = float(np.nanmin(up)), float(np.nanmax(up))
    assert hi - lo < 3000, f'implausible relief {lo:.0f}..{hi:.0f} m in {path_bin.name} (a processing fault, not terrain)'
    step = max((hi - lo) / 65534.0, 1e-4)
    q = np.where(valid, np.round((np.nan_to_num(up, nan=lo) - lo) / step), 65535).astype('<u2')
    q.tofile(path_bin)
    path_json.write_text(json.dumps({'width': int(up.shape[1]), 'height': int(up.shape[0]), 'rowOrder': 'north-to-south',
                                     'spacingM': [spacing, spacing], 'gridEastOfOriginM': e0, 'gridNorthOfOriginM': n0,
                                     'upMinM': lo, 'upMaxM': hi, 'quantStepM': step, 'nodata': 65535,
                                     'validCells': int(valid.sum()), 'cells': int(up.size), **meta}, indent=1))


# ---------------------------------------------------------------- the built-in Victoria tile (what Unity draws)
tm = json.loads((DATA / 'victoria_height.json').read_text())
TW, TH = tm['width'], tm['height']
tq = np.fromfile(DATA / 'victoria_height.bytes', dtype='<u2').reshape(TH, TW)
tile_up = np.where(tq == 65535, np.nan, tm['upMinM'] + tq.astype(np.float64) * tm['quantStepM'])
TSE, TSN = tm['spacingM']
TE0, TN0 = tm['gridEastOfOriginM'], tm['gridNorthOfOriginM']
lat0, lon0 = tm['originLatLon']
h0 = float(tm['elevationReferenceM'])
fr = Frame(lat0, lon0)
albedo_img = np.asarray(Image.open(DATA / 'victoria_albedo_hr.jpg').convert('RGB'), dtype=np.float64) / 255.0


def tile_at(e, n):
    """the tile's 'up' at (e, n), bilinear; NaN where any of the four posts is no-data or outside"""
    fc, frr = (e - TE0) / TSE, (TN0 - n) / TSN
    c, r = np.floor(fc).astype(int), np.floor(frr).astype(int)
    ok = (c >= 0) & (r >= 0) & (c < TW - 1) & (r < TH - 1)
    cc, rr = np.clip(c, 0, TW - 2), np.clip(r, 0, TH - 2)
    tc, tr = fc - c, frr - r
    v = (tile_up[rr, cc] * (1 - tc) * (1 - tr) + tile_up[rr, cc + 1] * tc * (1 - tr) + tile_up[rr + 1, cc] * (1 - tc) * tr + tile_up[rr + 1, cc + 1] * tc * tr)
    return np.where(ok, v, np.nan)


def tile_albedo_at(e, n):
    """the tile's ground image (RGB) at (e, n): the image spans the grid exactly (Unity UVs: c/(W-1), r/(H-1))"""
    u = (e - TE0) / (TSE * (TW - 1))
    v = (TN0 - n) / (TSN * (TH - 1))
    ok = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
    H_, W_ = albedo_img.shape[:2]
    x = np.clip((u * (W_ - 1)).astype(int), 0, W_ - 1)
    y = np.clip((v * (H_ - 1)).astype(int), 0, H_ - 1)
    rgb = albedo_img[y, x]
    rgb[~ok] = np.nan
    return rgb


# ---------------------------------------------------------------- CTX DTMs around the crater
def ctx_items(lat_box, lon_box):
    body = json.dumps({'collections': ['mro_ctx_controlled_usgs_dtms'], 'bbox': [lon_box[0], lat_box[0], lon_box[1], lat_box[1]], 'limit': 500}).encode()
    req = urllib.request.Request(STAC, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'terrain-pipeline'})
    return json.load(urllib.request.urlopen(req, timeout=120))['features']


def dem_href(it):
    for k in ('geoid_adjusted_dem', 'dem', 'dtm'):
        if k in it['assets']:
            return it['assets'][k]['href']
    raise KeyError('no DTM asset in ' + it['id'])


def despike(hgt, spacing):
    """failed stereo matches: a node far from its 5x5 median takes the median. The tolerance must stay above real
    relief over the window (Victoria's walls drop ~70 m within 120 m), so it is 60 m at 24 m posts, 80 m at 200 m."""
    hgt = hgt.copy()
    tol = 60.0 if spacing < 100 else 80.0
    n_bad = 0
    for _ in range(3):
        valid = ~np.isnan(hgt)
        med = nd.median_filter(np.where(valid, hgt, np.nanmedian(hgt)), size=5)
        bad = valid & (np.abs(hgt - med) > tol)
        hgt[bad] = med[bad]
        n_bad += int(bad.sum())
    print(f'  despiked {n_bad} nodes (tolerance {tol:.0f} m)', flush=True)
    return hgt


def register():
    """
    Horizontal registration CTX -> tile. The HiRISE and CTX products are each controlled on their own, and their frames
    can differ by hundreds of metres (Curiosity's HiRISE product needed 537 m E / -195 m N, mars_sites.py). Measured
    here, not assumed: the CTX DTM covering the crater best is sampled at 10 m over +-3 km, and the tile's relief
    (every 16th post) is matched against it over shifts of +-1 km (20 m steps), then +-30 m (2 m steps). The shift
    with the smallest 90th-percentile height difference (after removing the median) wins.
    Result: CTX(e + dE, n + dN) corresponds to the tile at (e, n).
    """
    from scipy.ndimage import map_coordinates
    ck = cache / 'victoria_registration.json' if cache else None
    if ck and ck.exists():
        return json.loads(ck.read_text())
    items = ctx_items((lat0 - 0.02, lat0 + 0.02), (lon0 - 360 - 0.02, lon0 - 360 + 0.02))
    ax = -3000 + np.arange(601) * 10.0
    E, N = np.meshgrid(ax, ax[::-1])
    la, lo = fr.latlon(E, N)
    best_item, C = None, None
    for it in items:
        try:
            v = sample(dem_href(it), la, lo, 10.0)
        except Exception as e:
            print(f'  registration skip {it["id"]}: {e!r}'[:120], flush=True)
            continue
        v[(v < -9000) | (v > 4000)] = np.nan
        cov = np.mean(~np.isnan(v[200:401, 200:401]))
        if C is None or cov > best_item[1]:
            best_item, C = (it['id'], cov), v
    te = TE0 + np.arange(0, TW, 16) * TSE
    tn = TN0 - np.arange(0, TH, 16) * TSN
    Te, Tn = np.meshgrid(te, tn)
    Tv = tile_up[::16, ::16]
    ok = ~np.isnan(Tv)
    Te, Tn, Tv = Te[ok], Tn[ok], Tv[ok]
    valid = (~np.isnan(C)).astype(float)
    Cf = np.where(np.isnan(C), 0.0, C)

    def score(sx, sy):
        col = (Te + sx + 3000) / 10.0
        row = (3000 - (Tn + sy)) / 10.0
        w = map_coordinates(valid, [row, col], order=1, cval=0.0)
        v = map_coordinates(Cf, [row, col], order=1, cval=0.0)
        m = w > 0.999
        if m.sum() < 0.6 * len(Tv):
            return 1e9
        d = Tv[m] - v[m]
        d = d - np.median(d)
        return float(np.percentile(np.abs(d), 90))

    s0 = score(0, 0)
    best = (s0, 0.0, 0.0)
    for sx in range(-1000, 1001, 20):
        for sy in range(-1000, 1001, 20):
            sc = score(sx, sy)
            if sc < best[0]:
                best = (sc, float(sx), float(sy))
    cx, cy = best[1], best[2]
    for sx in np.arange(cx - 30, cx + 31, 2.0):
        for sy in np.arange(cy - 30, cy + 31, 2.0):
            sc = score(sx, sy)
            if sc < best[0]:
                best = (sc, float(sx), float(sy))
    r = {'shiftEastM': best[1], 'shiftNorthM': best[2], 'p90BeforeM': s0, 'p90AfterM': best[0], 'product': best_item[0],
         'method': 'tile relief (every 16th post) matched to the CTX DTM sampled at 10 m; coarse +-1 km / 20 m, fine +-30 m / 2 m; minimum 90th-percentile height difference after the median'}
    print(f'[registration] CTX -> tile shift dE {best[1]:+.0f} m, dN {best[2]:+.0f} m (p90 {s0:.1f} -> {best[0]:.1f} m, {best_item[0]})', flush=True)
    if ck:
        ck.write_text(json.dumps(r))
    return r


def mosaic(name, half, spacing):
    """
    Robust CTX mosaic on a (2 half / spacing + 1)^2 grid:
      - each product loses its outermost posts (stereo edges are where CTX DTMs are least reliable: the stepped seams
        seen in the first build);
      - products are tied to each other by their median height difference on the overlap (rejected if they disagree
        beyond a datum shift), starting from the one covering the crater best;
      - each node averages the tied products covering it, outliers (> 8 m from the per-node median) removed and
        each product's weight feathered to zero over its last 5 posts (no terraces where products meet);
      - single-post speckle (> 4 m from the 3 x 3 median) is replaced by the median at the 24 m ring;
      - failed stereo matches are despiked; holes up to ~0.1 km^2 are inpainted from their rim (INTERPOLATED, counted),
        larger gaps stay empty (the coarser ring underneath shows there).
    """
    n = int(round(2 * half / spacing)) + 1
    ax = -half + np.arange(n) * spacing
    ee, nn = np.meshgrid(ax, ax[::-1])
    lat, lon = fr.latlon(ee + REG['shiftEastM'], nn + REG['shiftNorthM'])  # CTX read in the tile's frame (register())
    ck = cache / f'victoria_{name}_{n}_{int(spacing)}_r{int(REG["shiftEastM"])}_{int(REG["shiftNorthM"])}_reads.npz' if cache else None
    if ck and ck.exists():
        z = np.load(ck, allow_pickle=True)
        reads = [(it, v) for it, v in zip(list(z['items']), list(z['vals']))]
        print(f'[{name}] {len(reads)} CTX reads from cache', flush=True)
    else:
        items = ctx_items((float(lat.min()), float(lat.max())), (float(lon.min()), float(lon.max())))
        print(f'[{name}] {n}x{n} at {spacing:.0f} m over {2 * half / 1000:.0f} km; {len(items)} CTX DTMs intersect', flush=True)
        reads = []
        for it in items:
            try:
                v = sample(dem_href(it), lat, lon, spacing)
            except Exception as e:  # one unreadable product must not stop the mosaic
                print(f'  skip {it["id"]}: {e!r}'[:160], flush=True)
                continue
            v[(v < -9000) | (v > 4000)] = np.nan
            if np.isnan(v).all():
                continue
            reads.append(({'id': it['id'], 'ortho': it['assets'].get('orthoimage', {}).get('href')}, v))
            print(f'  read {it["id"]}: {np.mean(~np.isnan(v)):.1%}', flush=True)
        if ck:
            np.savez(ck, items=np.array([r[0] for r in reads], dtype=object), vals=np.array([r[1] for r in reads]))
    # trim each product's edge (60 m, at least one post)
    trim = max(1, int(round(60.0 / spacing)))
    trimmed = []
    for it, v in reads:
        ok = nd.binary_erosion(~np.isnan(v), iterations=trim, border_value=1)
        trimmed.append((it, np.where(ok, v, np.nan)))
    near = (np.abs(ee) < 1500) & (np.abs(nn) < 1500)
    trimmed.sort(key=lambda t: -int((~np.isnan(t[1]) & near).sum()))
    ref = trimmed[0][1].copy()
    tied = [(trimmed[0][0], trimmed[0][1], 0.0, None)]
    pending = list(range(1, len(trimmed)))
    while pending:
        progressed = False
        for k in list(pending):
            it, v = trimmed[k]
            ov = ~np.isnan(ref) & ~np.isnan(v)
            if ov.sum() < 200:
                continue
            d = ref[ov] - v[ov]
            shift = float(np.median(d))
            p90 = float(np.percentile(np.abs(d - shift), 90))
            pending.remove(k)
            progressed = True
            if p90 > 40:
                print(f'  reject {it["id"]}: inconsistent with the mosaic (p90 {p90:.0f} m)', flush=True)
                continue
            tied.append((it, v, shift, p90))
            fill = np.isnan(ref) & ~np.isnan(v)
            ref[fill] = v[fill] + shift
        if not progressed:
            break
    stack = np.stack([v + sh for _, v, sh, _ in tied])
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(stack, axis=0)
    # blend, not switch: values more than 8 m from the per-node median are outliers; the rest are averaged with weights
    # that fall to zero over the last 5 posts of each product (a hard switch between products leaves terraces)
    wsum = np.zeros(med.shape)
    hsum = np.zeros(med.shape)
    for k in range(stack.shape[0]):
        v = stack[k]
        ok = ~np.isnan(v)
        w = np.clip(nd.distance_transform_edt(ok) / 5.0, 0, 1)
        keep = ok & (np.abs(v - med) <= 8.0)
        wsum += np.where(keep, w, 0.0)
        hsum += np.where(keep, w * np.nan_to_num(v), 0.0)
    hgt = np.where(wsum > 1e-6, hsum / np.maximum(wsum, 1e-6), med)
    depth = (~np.isnan(stack)).sum(0)
    used = [{'id': it['id'], 'cells': int((~np.isnan(v)).sum()), 'shiftM': round(sh, 2), 'p90M': None if p is None else round(p, 1), 'ortho': it['ortho']} for it, v, sh, p in tied]
    hgt = despike(hgt, spacing)
    # CTX speckle (single-post pits and bumps from stereo matching): a post more than 4 m from its 3 x 3 median takes
    # the median (only at the 24 m ring; a real landform spans several posts and is kept)
    speckle = 0
    if spacing < 100:
        valid = ~np.isnan(hgt)
        m3 = nd.median_filter(np.where(valid, hgt, np.nanmedian(hgt)), size=3)
        bad = valid & (np.abs(hgt - m3) > 4.0)
        hgt[bad] = m3[bad]
        speckle = int(bad.sum())
    # inpaint small holes only (INTERPOLATED): averaged inward from the rim until they close
    holes = np.isnan(hgt)
    lab, nlab = nd.label(holes)
    sizes = nd.sum(holes, lab, index=np.arange(1, nlab + 1)) if nlab else np.array([])
    small = np.isin(lab, np.nonzero(sizes * spacing * spacing <= 1e5)[0] + 1) & holes
    filled = 0
    if small.any():
        h2 = hgt.copy()
        for _ in range(60):
            todo = small & np.isnan(h2)
            if not todo.any():
                break
            k = ~np.isnan(h2)
            w = nd.uniform_filter(k.astype(float), 3)
            sm = nd.uniform_filter(np.where(k, h2, 0.0), 3)
            grow = todo & (w > 0.1)  # at least one real neighbour (box-filter round-off leaves ~1e-17 elsewhere)
            h2[grow] = sm[grow] / w[grow]
        filled = int((small & ~np.isnan(h2)).sum())
        hgt = h2
    # far ring only: where no CTX DTM exists, the global MGS MOLA DEM (463 m) fills the gap, tied to the CTX mosaic by
    # the median difference and the local residual feathered into the gap (no step at the CTX edge). Labelled per node
    # count in far.json; MOLA is ~460 m per post, so these areas are smoother than the CTX ones (that is the data).
    mola = None
    if spacing >= 100 and np.isnan(hgt).any():
        try:
            mv = sample(MOLA_URL, lat, lon, spacing, env={'GDAL_HTTP_USERAGENT': 'terrain-pipeline'})
            mv[(mv < -9000) | (mv > 25000)] = np.nan
            both = ~np.isnan(mv) & ~np.isnan(hgt)
            off = float(np.median(hgt[both] - mv[both])) if both.sum() > 50 else 0.0
            res = feather_fill(np.where(both, hgt - (mv + off), 0.0), both, 1.5, 15)
            gap = np.isnan(hgt) & ~np.isnan(mv)
            hgt[gap] = mv[gap] + off + res[gap]
            mola = {'source': 'MGS MOLA global DEM 463 m (USGS Astrogeology mosaic)', 'nodes': int(gap.sum()), 'offsetM': round(off, 1)}
            print(f'[{name}] MOLA gap fill: {int(gap.sum())} nodes (offset {off:+.1f} m)', flush=True)
        except Exception as e:
            print(f'[{name}] MOLA gap fill unavailable: {e!r}'[:200], flush=True)
    dd = depth[depth > 0]
    print(f'[{name}] mosaic valid {np.mean(~np.isnan(hgt)):.3f} from {len(tied)} DTMs; median depth {np.median(dd):.0f}; {filled} nodes inpainted', flush=True)
    return ee, nn, lat, lon, hgt, used, {'inpaintedNodes': filled, 'speckleNodes': speckle, 'medianProductsPerNode': float(np.median(dd)), 'gapFill': mola}


def feather_fill(resid, known, sigma_cells, fade_cells):
    """
    extend a residual field from where it is known: smoothed inside (normalised Gaussian convolution), carried outward
    from the nearest known node, smoothed again (no creases), and faded linearly to 0 over fade_cells
    """
    w = nd.gaussian_filter(known.astype(float), sigma_cells)
    s = nd.gaussian_filter(np.where(known, resid, 0.0), sigma_cells)
    inside = np.where(known, s / np.maximum(w, 1e-6), 0.0)
    dist, (ri, ci) = nd.distance_transform_edt(~known, return_indices=True)
    ext = inside[ri, ci]
    ext = nd.gaussian_filter(ext, max(2.0, fade_cells / 6))
    return np.where(known, resid, ext * np.clip(1 - dist / fade_cells, 0, 1))


def ring(name, half, spacing, finer):
    """finer(e, n) -> 'up' of the finer layer (NaN where it has no data)"""
    ee, nn, lat, lon, hgt, used, mstats = mosaic(name, half, spacing)
    ctx_up = fr.up(ee, nn, hgt - h0)
    fine = finer(ee, nn)
    both = ~np.isnan(fine) & ~np.isnan(ctx_up)
    offset = float(np.median(fine[both] - ctx_up[both])) if both.sum() > 20 else 0.0
    ctx_up += offset
    resid_raw = fine - ctx_up
    p90_before = float(np.percentile(np.abs(resid_raw[both]), 90)) if both.sum() > 20 else None
    # local residual: smooth the finer layer to the ring's resolution first (only the long-wavelength misfit is moved)
    resid = feather_fill(np.where(both, resid_raw, 0.0), both, sigma_cells=1.5, fade_cells=max(3.0, 600.0 / spacing))
    up = ctx_up + resid
    on_fine = ~np.isnan(fine)
    # the last cells before the finer layer blend into its edge height (nearest finer node), so the surface is
    # continuous across the seam even where CTX's ~20 m posts cannot follow the 1 m relief; also fills CTX gaps there
    dist, (ri, ci) = nd.distance_transform_edt(~on_fine, return_indices=True)
    fine_near = fine[ri, ci] - 0.5
    BLEND = 4.0
    zone = ~on_fine & (dist <= BLEND)
    w = np.clip((dist - 0.5) / BLEND, 0, 1)
    up[zone] = np.where(np.isnan(up[zone]), fine_near[zone], w[zone] * up[zone] + (1 - w[zone]) * fine_near[zone])
    # on the finer layer: its own height, 0.5 m lower (it draws on top; no z-fighting, no step at its edge)
    up[on_fine] = fine[on_fine] - 0.5
    # leave out only what lies well inside the finer layer: the ring runs two cells under its edge (no crack)
    inner = nd.binary_erosion(on_fine, iterations=2, border_value=0)
    up[inner] = np.nan
    # continuity check: the ring's height just outside the finer layer vs the mean of the adjacent finer-layer nodes
    outside = nd.binary_dilation(on_fine) & ~on_fine & ~np.isnan(up)
    f0 = np.where(on_fine, fine, 0.0)
    nb_sum = nd.convolve(f0, np.ones((3, 3)), mode='constant')
    nb_cnt = nd.convolve(on_fine.astype(float), np.ones((3, 3)), mode='constant')
    step = np.abs(up[outside] - nb_sum[outside] / np.maximum(nb_cnt[outside], 1))
    seam_p90 = float(np.percentile(step, 90)) if step.size else None
    filled_gaps = int((np.isnan(fine) & ~np.isnan(up) & (np.abs(ee) < 900) & (np.abs(nn) < 1000)).sum())
    print(f'[{name}] datum HiRISE - CTX {offset:+.2f} m on {int(both.sum())} nodes; |residual| p90 before {p90_before}; ring valid {np.mean(~np.isnan(up)):.3f}', flush=True)
    stats = {**mstats, 'datumOffsetM': offset, 'overlapNodes': int(both.sum()), 'residualP90BeforeM': p90_before, 'seamP90M': seam_p90, 'tileGapNodesFilled': filled_gaps}
    return ee, nn, lat, lon, up, used, stats


def albedo(name, half, spacing_img, used, fine_rgb):
    """CTX orthoimage shade mapped onto the tile's ground image tone (least squares per channel on the overlap)"""
    n = int(round(2 * half / spacing_img)) + 1
    ax = -half + np.arange(n) * spacing_img
    ea, na = np.meshgrid(ax, ax[::-1])
    lat_a, lon_a = fr.latlon(ea + REG['shiftEastM'], na + REG['shiftNorthM'])
    g = np.full(lat_a.shape, np.nan)
    for u in used:
        if not u.get('ortho') or np.mean(~np.isnan(g)) > 0.995:
            continue
        try:
            v = sample(u['ortho'], lat_a, lon_a, spacing_img)
        except Exception as e:
            print(f'  ortho skip {u["id"]}: {e!r}'[:160], flush=True)
            continue
        v[v <= 0] = np.nan
        ov = ~np.isnan(g) & ~np.isnan(v)
        if ov.sum() > 100:
            v = v * (np.median(g[ov]) / np.median(v[ov]))  # each strip's own exposure
        new = np.isnan(g) & ~np.isnan(v)
        g[new] = v[new]
    ref = fine_rgb(ea, na)
    ok = ~np.isnan(g) & ~np.isnan(ref).any(-1)
    rgb = np.empty(g.shape + (3,))
    fit = []
    gm = np.nanmedian(g)
    for k in range(3):
        if ok.sum() > 200:
            A = np.stack([g[ok], np.ones(ok.sum())], -1)
            coef, *_ = np.linalg.lstsq(A, ref[ok][:, k], rcond=None)
        else:
            coef = np.array([0.0, [0.55, 0.38, 0.27][k]])
        fit.append([float(coef[0]), float(coef[1])])
        rgb[..., k] = np.clip(coef[0] * np.where(np.isnan(g), gm, g) + coef[1], 0, 1)
    Image.fromarray((rgb * 255).astype(np.uint8)).save(out / f'{name}_albedo.jpg', quality=88)
    print(f'[{name}] albedo {n}x{n}, valid {np.mean(~np.isnan(g)):.3f}, overlap {int(ok.sum())} px', flush=True)
    return {'file': f'{name}_albedo.jpg', 'spacingM': spacing_img, 'valid': float(np.mean(~np.isnan(g))), 'overlapPixels': int(ok.sum()), 'channelFit': fit,
            'source': 'CTX orthoimages of the same DTMs, mapped per channel onto the HiRISE tile\'s ground image (itself an ILLUSTRATIVE tint of the single RED band) by a least-squares fit where they overlap'}


REG = register()
report = {'origin': [lat0, lon0], 'elevationReferenceM': h0, 'tile': tm['source'], 'registration': REG}

# ---------------------------------------------------------------- mid ring (24 m, +-9 km)
ee, nn, lat, lon, up_mid, used_mid, st_mid = ring('horizon', a.mid_half, a.mid_spacing, tile_at)
write_grid(out / 'horizon.bin', out / 'horizon.json', up_mid, a.mid_spacing, float(ee[0, 0]), float(nn[0, 0]), {
    'source': 'USGS Astrogeology controlled CTX DTMs (mro_ctx_controlled_usgs_dtms): ' + ', '.join(u['id'] for u in used_mid),
    'elevationReferenceM': h0, **st_mid, 'registration': REG,
    'cutout': 'nodes more than two cells inside the HiRISE tile are left out; on the tile edge the ring takes the tile height 0.5 m lower',
    'curvature': 'up includes the sphere curvature about the origin', 'provenance': f'MEASURED (CTX DTM, ~20 m posts, sampled at {a.mid_spacing:.0f} m)',
})
mid_meta = json.loads((out / 'horizon.json').read_text())
mid_meta['albedo'] = albedo('horizon', a.mid_half, 12, used_mid, tile_albedo_at)
(out / 'horizon.json').write_text(json.dumps(mid_meta, indent=1))
report['horizon'] = {k: mid_meta[k] for k in ('width', 'height', 'spacingM', 'validCells', 'cells', 'datumOffsetM', 'seamP90M', 'tileGapNodesFilled')}

# ---------------------------------------------------------------- far ring (200 m, +-30 km)
mid_up_full = up_mid.copy()
mid_valid_grid = ~np.isnan(mid_up_full)
ME0, MN0, MS = float(ee[0, 0]), float(nn[0, 0]), a.mid_spacing
MW = mid_up_full.shape[1]


def mid_at(e, n):
    c, r = np.round((e - ME0) / MS).astype(int), np.round((MN0 - n) / MS).astype(int)
    ok = (c >= 0) & (r >= 0) & (c < MW) & (r < MW)
    v = np.full(e.shape, np.nan)
    v[ok] = mid_up_full[r[ok], c[ok]]
    # where the mid ring leaves nodes out for the tile, the tile is there: use it
    t = tile_at(e, n)
    return np.where(np.isnan(v), t, v)


mid_rgb_img = np.asarray(Image.open(out / 'horizon_albedo.jpg').convert('RGB'), dtype=np.float64) / 255.0


def mid_albedo_at(e, n):
    H_, W_ = mid_rgb_img.shape[:2]
    u = (e + a.mid_half) / (2 * a.mid_half)
    v = (a.mid_half - n) / (2 * a.mid_half)
    ok = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
    rgb = mid_rgb_img[np.clip((v * (H_ - 1)).astype(int), 0, H_ - 1), np.clip((u * (W_ - 1)).astype(int), 0, W_ - 1)]
    rgb[~ok] = np.nan
    return rgb


ee2, nn2, _, _, up_far, used_far, st_far = ring('far', a.far_half, a.far_spacing, mid_at)
write_grid(out / 'far.bin', out / 'far.json', up_far, a.far_spacing, float(ee2[0, 0]), float(nn2[0, 0]), {
    'source': 'USGS Astrogeology controlled CTX DTMs (mro_ctx_controlled_usgs_dtms): ' + ', '.join(u['id'] for u in used_far),
    'elevationReferenceM': h0, **st_far, 'registration': REG,
    'cutout': 'nodes more than two cells inside the 24 m ring are left out; on its edge the far ring takes its height 0.5 m lower',
    'curvature': 'up includes the sphere curvature about the origin', 'provenance': f'MEASURED (CTX DTM, ~20 m posts, sampled at {a.far_spacing:.0f} m)',
})
far_meta = json.loads((out / 'far.json').read_text())
far_meta['albedo'] = albedo('far', a.far_half, 100, used_far, mid_albedo_at)
(out / 'far.json').write_text(json.dumps(far_meta, indent=1))
report['far'] = {k: far_meta[k] for k in ('width', 'height', 'spacingM', 'validCells', 'cells', 'datumOffsetM', 'seamP90M')}
report['seconds'] = round(time.time() - t0)
(out / 'surroundings.json').write_text(json.dumps(report, indent=1))
print(json.dumps(report, indent=1), flush=True)
sys.stdout.flush()
os._exit(0)
