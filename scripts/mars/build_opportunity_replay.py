"""
Opportunity replay assets for the browser (Relive engine), all in the Victoria package frame (origin = Victoria crater
centre fitted to the HiRISE rim crest; east / north / up in metres; curvature included like the other layers):

  frontend/public/mars-sites/victoria/tile2m.bin / .json     the 1 m HiRISE tile averaged to 2 m (the 3-D replay draws
                                                             it at the crater; the Unity scene keeps the 1 m tile)
  frontend/public/mars-sites/victoria/tile_albedo.jpg        the tile's ground image at 1 m/px
  frontend/public/mars-sites/victoria/opportunity_route.json Opportunity's positions for the replay, each with how it
                                                             was obtained:
     landing / Eagle crater   the traverse origin (WUSTL MERB_traverse_5130 CORRECTED_X/Y = metres from the landing
                              site), carried into this frame by the Victoria tie (fit_victoria.json, traverse centre)
     Endurance crater         the centre of the box the sols 94-319 traverse points occupy (fit_traverse.json T2)
     Victoria crater          the recorded drives, sols 951-1686 (victoria_route.json, the same tie)
     final position, sol 5081 fit_traverse.json finalPoint (Doppler-registered lat / lon) -> this frame
     Endeavour crater         rim centre and radius MEASURED here in the CTX / MOLA far ring (Victoria package)
  Everything not listed (e.g. the Purgatory dune, ~2 km south of Endurance) is marked APPROXIMATE / ILLUSTRATIVE.

  python -I scripts/mars/build_opportunity_replay.py
"""
import json, math
from pathlib import Path

import numpy as np
import scipy.ndimage as nd
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'unity' / 'CosmicAtlas' / 'Assets' / 'CosmicAtlas' / 'Mars' / 'Data'
OUT = ROOT / 'frontend' / 'public' / 'mars-sites' / 'victoria'
QA = ROOT / 'docs' / 'qa' / 'space-exploration' / 'mars-prototype'
R = 3396190.0
D = math.pi / 180

tm = json.loads((DATA / 'victoria_height.json').read_text())
lat0, lon0 = tm['originLatLon']


def enu_of(lat, lon):
    """exact sphere ENU (east, north) of (lat, lon) about the origin, tangent-plane coordinates"""
    la, lo, la0, lo0 = lat * D, lon * D, lat0 * D, lon0 * D
    p = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)]) * R
    E = np.array([-math.sin(lo0), math.cos(lo0), 0.0])
    N = np.array([-math.sin(la0) * math.cos(lo0), -math.sin(la0) * math.sin(lo0), math.cos(la0)])
    return float(p @ E), float(p @ N)


# ---------------------------------------------------------------- tile at 2 m (mean of 2 x 2 valid posts)
q = np.fromfile(DATA / 'victoria_height.bytes', dtype='<u2').reshape(tm['height'], tm['width'])
h = np.where(q == 65535, np.nan, tm['upMinM'] + q * tm['quantStepM'])
H2, W2 = tm['height'] // 2, tm['width'] // 2
b = h[:H2 * 2, :W2 * 2].reshape(H2, 2, W2, 2)
import warnings
with warnings.catch_warnings():
    warnings.simplefilter('ignore', RuntimeWarning)
    h2 = np.nanmean(b, axis=(1, 3))
lo_, hi_ = float(np.nanmin(h2)), float(np.nanmax(h2))
step = (hi_ - lo_) / 65534
np.where(np.isnan(h2), 65535, np.round((np.nan_to_num(h2, nan=lo_) - lo_) / step)).astype('<u2').tofile(OUT / 'tile2m.bin')
se, sn = tm['spacingM']
(OUT / 'tile2m.json').write_text(json.dumps({
    'width': W2, 'height': H2, 'rowOrder': 'north-to-south', 'spacingM': [se * 2, sn * 2],
    'gridEastOfOriginM': tm['gridEastOfOriginM'] + se / 2, 'gridNorthOfOriginM': tm['gridNorthOfOriginM'] - sn / 2,
    'upMinM': lo_, 'upMaxM': hi_, 'quantStepM': step, 'nodata': 65535,
    'source': tm['source'] + ', 2 x 2 mean of the 1 m posts', 'curvature': tm['curvature'],
}, indent=1))
alb = Image.open(DATA / 'victoria_albedo_hr.jpg').convert('RGB')
alb.resize((alb.width // 2, alb.height // 2), Image.LANCZOS).save(OUT / 'tile_albedo.jpg', quality=86)

# ---------------------------------------------------------------- positions
ft = json.loads((QA / 'fit_traverse.json').read_text())
fv = json.loads((QA / 'fit_victoria.json').read_text())
tc = fv['nasa-doppler']['traverseCentre']  # Victoria crater centre in traverse coordinates (m from the landing site)
landing = [-tc[0], -tc[1]]  # the traverse origin, in this frame (the local Victoria tie)
ex0, ex1, ey0, ey1 = 667.7, 834.8, -219.4, -43.2  # Endurance DTM grid box in traverse coordinates (fit_traverse.py T2)
endurance = [(ex0 + ex1) / 2 - tc[0], (ey0 + ey1) / 2 - tc[1]]
fp = ft['finalPoint']['nasa-doppler']
final = list(enu_of(fp['lat'], fp['lonE']))

# Endeavour crater measured in the far ring: the deepest smoothed basin within 35 km, its floor region, then the rim crest
fm = json.loads((OUT / 'far.json').read_text())
fq = np.fromfile(OUT / 'far.bin', dtype='<u2').reshape(fm['height'], fm['width'])
fh = np.where(fq == 65535, np.nan, fm['upMinM'] + fq * fm['quantStepM'])
sp = fm['spacingM'][0]
ax = fm['gridEastOfOriginM'] + np.arange(fm['width']) * sp
ay = fm['gridNorthOfOriginM'] - np.arange(fm['height']) * sp
EE, NN = np.meshgrid(ax, ay)
rel = fh + (EE ** 2 + NN ** 2) / (2 * R)  # relief without the sphere drop
sm = nd.gaussian_filter(np.nan_to_num(rel, nan=np.nanmedian(rel)), 6)
# search near the final point (sol 5081 lies inside Endeavour's DTM per fit_traverse): basin centre = lowest smoothed relief within 15 km of it
near = np.hypot(EE - final[0], NN - final[1]) < 15000
iy, ix = np.unravel_index(np.argmin(np.where(near, sm, np.inf)), sm.shape)
c0 = np.array([EE[iy, ix], NN[iy, ix]])
# refine: centre = mean of the azimuthal rim-crest points (radial maximum of the relief, 5-16 km out)
best = None
for _ in range(4):
    crest = []
    for az in np.arange(0, 360, 5) * D:
        rr = np.arange(5000, 16000, sp)
        xs, ys = c0[0] + rr * math.sin(az), c0[1] + rr * math.cos(az)
        ci = np.round((xs - ax[0]) / sp).astype(int); ri = np.round((ay[0] - ys) / sp).astype(int)
        ok = (ci >= 0) & (ri >= 0) & (ci < fm['width']) & (ri < fm['height'])
        if ok.sum() < 10:
            continue
        prof = np.full(rr.shape, np.nan); prof[ok] = rel[ri[ok], ci[ok]]
        if np.isnan(prof).all():
            continue
        k = int(np.nanargmax(prof))
        crest.append((xs[k], ys[k], rr[k]))
    cr = np.array(crest)
    c0 = cr[:, :2].mean(0)
    best = (c0, float(np.median(cr[:, 2])), float(np.std(np.hypot(cr[:, 0] - c0[0], cr[:, 1] - c0[1]))), len(cr))
centre, rim_r, rim_sd, nrim = best
# Opportunity arrived from the north-west (from Victoria): the rim point on the line from Victoria to the centre
dirv = -centre / np.linalg.norm(centre)
# the sourced size (about 22 km across, NASA) places the rim; the measured crest radius is noisy on this broken rim
arrival = (centre + dirv * 11000.0).tolist()

route = json.loads((DATA / 'victoria_route.json').read_text())
out = {
    'frame': 'Victoria package frame: metres east / north of the Victoria crater centre (HiRISE rim-crest fit)',
    'anchors': {
        'landing': {'eastM': landing[0], 'northM': landing[1], 'how': 'DATA: traverse origin (WUSTL MERB_traverse_5130, metres from the landing site) carried into this frame by the Victoria tie (traverse centre of the rim drive = DTM rim-crest centre); about 330 m absolute uncertainty (fit_victoria.json)'},
        'endurance': {'eastM': endurance[0], 'northM': endurance[1], 'how': 'DATA: centre of the box occupied by the sols 94-319 traverse points (fit_traverse.json T2), same tie'},
        'final': {'eastM': final[0], 'northM': final[1], 'sol': fp['sol'], 'how': 'DATA: last traverse point (sol 5081), Doppler-registered latitude / longitude (fit_traverse.json finalPoint), in this frame'},
        'endeavourCentre': {'eastM': float(centre[0]), 'northM': float(centre[1]), 'rimRadiusM': rim_r, 'rimScatterM': rim_sd, 'rimSamples': nrim, 'how': 'MEASURED here: rim crest (radial maximum of the CTX/MOLA far-ring relief in 5-degree steps) around the basin nearest the final point'},
        'endeavourArrival': {'eastM': arrival[0], 'northM': arrival[1], 'how': 'ILLUSTRATIVE spot: 11 km (half of the ~22 km NASA diameter) from the measured centre, facing Victoria (Opportunity arrived from the north-west); the exact arrival point needs the full traverse'},
    },
    'victoria': {'startSol': route['startSol'], 'eastM': route['eastM'], 'northM': route['northM'], 'how': 'DATA: recorded drives sols 951-1686 (victoria_route.json; WUSTL / PDS traverse, locally registered, ~15 m RMS)'},
}
(OUT / 'opportunity_route.json').write_text(json.dumps(out))
d_e = math.hypot(final[0] - centre[0], final[1] - centre[1])
print(json.dumps({'tile2m': [W2, H2], 'landing': landing, 'endurance': endurance, 'final': final, 'endeavour': {'centre': centre.tolist(), 'rimR': rim_r, 'rimSd': rim_sd, 'finalFromCentreM': d_e}, 'arrival': arrival}, indent=1))
