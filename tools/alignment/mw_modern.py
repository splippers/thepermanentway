#!/usr/bin/env python3
"""Modern-day (today) tiles for the Maldon West viewer's 1889 <-> Today slider.

    python3 mw_modern.py PACK_DIR OUT_DIR [osm_modern.json]

PACK_DIR holds dtm_1m.npy (bare earth) and dsm_1m.tif (first-return surface, EA LIDAR composite, 1 m, same 512 m square).
Writes OUT_DIR/maldon-west-{sw,se,nw,ne}/terrain.r32 (the DSM, 256x256 float32, row 0 = north) and ground_1024.png
(colour from what the LIDAR sees: bare ground, scrub, bushes, trees, roofs; OSM roads drawn on top when the optional JSON is given).
Contains Environment Agency information (c) Environment Agency and/or database right, OGL v3.0. Roads (c) OpenStreetMap contributors, ODbL.
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

pack, out = sys.argv[1], sys.argv[2]
osmf = sys.argv[3] if len(sys.argv) > 3 else None
old = sys.argv[4] if len(sys.argv) > 4 else None     # the viewer's data/1889 folder: ground under the surviving structures stays as modelled
dtm = np.load(os.path.join(pack, 'dtm_1m.npy')).astype('float64')
dsm = np.array(Image.open(os.path.join(pack, 'dsm_1m.tif'))).astype('float64')
dsm = np.where(np.isfinite(dsm) & (dsm > -50), dsm, dtm)
h = np.clip(dsm - dtm, 0, None)
SRF = dsm.copy()
rough_raw = ndimage.generic_filter(SRF, np.std, size=3)            # 1 m scale roughness: canopy is rough, roofs and lawns are not
cand = (h > 2.4) & (rough_raw < 0.30)
cand = ndimage.binary_opening(cand, iterations=1)
lab, nl = ndimage.label(cand)
area = ndimage.sum(cand, lab, range(1, nl + 1))
bld = np.isin(lab, [i + 1 for i, a_ in enumerate(area) if a_ >= 18])                                   # a building: flat-topped, smooth, at least about 18 square metres
bld_d = ndimage.binary_dilation(bld, iterations=1)
dtm_s = ndimage.gaussian_filter(dtm, 0.6)
Hm = np.where(bld_d, SRF, dtm_s)                                                                      # ground = bare earth, with modern roofs standing on it
dsm = Hm
print('buildings: %d components, %d m2' % (len([a_ for a_ in area if a_ >= 18]), int(bld.sum())))

# ---- colour at 4 px per metre over the whole 512 m square ----
K = 4
def up(a, order=1):
    return ndimage.zoom(a, K, order=order)
dsm_u = up(dsm, 3); h_u = np.clip(up(h, 1), 0, None)
rng = np.random.default_rng(58)
n1 = ndimage.gaussian_filter(rng.standard_normal(dsm_u.shape), 2.0); n1 /= n1.std() + 1e-9
n2 = ndimage.gaussian_filter(rng.standard_normal(dsm_u.shape), 9.0); n2 /= n2.std() + 1e-9
rough_u = up(rough_raw, 1)
# hillshade (sun from the south-west, low)
gy, gx = np.gradient(dsm_u, 1.0 / K)
slope = np.hypot(gx, gy)
az, alt = np.radians(225), np.radians(40)
asp = np.arctan2(-gx, gy)
shade = np.sin(alt) * np.cos(np.arctan(slope)) + np.cos(alt) * np.sin(np.arctan(slope)) * np.cos(az - asp)
shade = np.clip(shade, 0, 1)

col = np.zeros(dsm_u.shape + (3,))
def put(mask, rgb, w=1.0):
    for c in range(3):
        col[..., c] = np.where(mask, col[..., c] * (1 - w) + rgb[c] * w, col[..., c])
ground = np.array([112, 126, 76]) + n2[..., None] * np.array([9, 8, 6]) + n1[..., None] * np.array([6, 6, 4])
col[:] = ground
bank = slope > 0.55                                               # steep cutting side: bare earth
put(bank & (h_u < 0.6), (118, 104, 78), .75)
put((h_u >= .35) & (h_u < 1.5), (96, 118, 60), .85)               # rough grass / scrub
put((h_u >= 1.5) & (h_u < 4.0), (62, 96, 46), .92)                # bushes
put(h_u >= 4.0, (40, 72, 36), .95)                                # trees
roof = (h_u >= 2.4) & (rough_u < 0.35)                            # flat-topped and smooth: a building
put(roof, (122, 112, 104), .95)
col += (n1[..., None] * 5)
col *= (0.55 + 0.6 * shade)[..., None]

# ---- OSM roads on top (road widths in metres) ----
img = Image.fromarray(np.clip(col, 0, 255).astype('uint8'))
if osmf and os.path.exists(osmf):
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import importlib.util
        spec = importlib.util.spec_from_file_location('pr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pack_region.py'))
        pr = importlib.util.module_from_spec(spec); spec.loader.exec_module(pr)
        # same BNG<->lat/lon affine the pack was cut with: centre E 584190 N 206280, 512 m square, SW corner E 583934 N 206024
        ec, nc = 584190, 206280
        to_ll = pr.fit(ec, nc)
        # invert the affine numerically on a small grid
        E = np.array([[e, n] for e in (ec - 300, ec + 300) for n in (nc - 300, nc + 300)] + [[ec, nc]], float)
        LL = np.array([to_ll(e, n) for e, n in E])
        A = np.c_[LL, np.ones(len(LL))]
        inv, *_ = np.linalg.lstsq(A, E, rcond=None)
        j = json.load(open(osmf))
        d = ImageDraw.Draw(img)
        W = {'motorway': 12, 'trunk': 11, 'primary': 9, 'secondary': 8, 'tertiary': 7, 'unclassified': 6, 'residential': 6.5, 'service': 4,
             'track': 3, 'footway': 1.6, 'path': 1.4, 'cycleway': 2.4, 'pedestrian': 3, 'living_street': 5}
        COL = {'footway': (150, 140, 120), 'path': (140, 125, 95), 'track': (128, 112, 86), 'cycleway': (150, 150, 150)}
        for el in sorted(j.get('elements', []), key=lambda e: W.get(e.get('tags', {}).get('highway'), 0)):
            hw = el.get('tags', {}).get('highway')
            if hw not in W or 'geometry' not in el:
                continue
            pts = []
            for g in el['geometry']:
                e_, n_ = np.array([g['lat'], g['lon'], 1.0]) @ inv
                pts.append(((e_ - 583934) * K, (512 - (n_ - 206024)) * K))
            wpx = max(2, int(W[hw] * K))
            rgb = COL.get(hw, (82, 84, 88))
            d.line(pts, fill=rgb, width=wpx, joint='curve')
            if hw not in COL:                                           # kerb lines
                pass
        print('osm roads drawn')
    except Exception as ex:
        print('osm skipped:', ex)
col = np.array(img).astype('float64')

# ---- surviving structures keep their modelled ground: south portal, Station Master's house and its plot, goods shed ----
def _bng(pts):
    return [(240 + x / 12.0, 366 - y / 12.0) for x, y in pts]
PLOT = _bng([(283, 742), (415, 437), (540, 120), (558, 111), (578, 117), (590, 160), (655, 655)])      # mw_house.SURFACES['plot'] traced pixels
SHED = [(251.35, 114.81), (265.43, 115.32), (266.37, 69.49), (252.65, 69.35)]
PORTAL = [(250, 276), (298, 276), (298, 322), (250, 322)]                                              # tunnel south face at (273.6, 302) plus its approach cutting
keep = np.zeros((512 * K, 512 * K), 'float32')
for poly, grow in ((PLOT, 8), (SHED, 9), (PORTAL, 0)):
    m_ = Image.new('L', (512 * K, 512 * K), 0)
    ImageDraw.Draw(m_).polygon([(x * K, (512 - y) * K) for x, y in poly], fill=255)
    a_ = np.array(m_).astype('float32') / 255
    if grow: a_ = (ndimage.distance_transform_edt(a_ < .5) < grow * K).astype('float32')
    keep = np.maximum(keep, a_)
keep = ndimage.gaussian_filter(keep, 5 * K)                                                           # feather about 5 m
keep = np.clip(keep * 1.6, 0, 1)
keep_h = keep[K // 2::K, K // 2::K][:512, :512]
old_h = old_t = None
if old and os.path.isdir(old):
    old_h = np.zeros((512, 512), 'float64'); old_t = np.zeros((512 * K, 512 * K, 3), 'float64')
    for k_, (ci, ri) in {'sw': (0, 1), 'se': (1, 1), 'nw': (0, 0), 'ne': (1, 0)}.items():
        old_h[ri * 256:(ri + 1) * 256, ci * 256:(ci + 1) * 256] = np.fromfile(os.path.join(old, 'maldon-west-' + k_, 'terrain.r32'), '<f4').reshape(256, 256)
        t_ = Image.open(os.path.join(old, 'maldon-west-' + k_, 'ground_1024.png')).convert('RGB')
        old_t[ri * 256 * K:(ri + 1) * 256 * K, ci * 256 * K:(ci + 1) * 256 * K] = np.array(t_)
    dsm = dsm * (1 - keep_h) + old_h * keep_h
    col = col * (1 - keep[..., None]) + old_t * keep[..., None]
    print('kept the modelled ground under the portal, house plot and goods shed')

# ---- trees and bushes: local maxima of the canopy height, outside buildings, roads and the surviving structures ----
cv = np.where(bld_d, 0, h)
cvs = ndimage.gaussian_filter(cv, 0.8) + rng.random(cv.shape) * 1e-3                     # tiny noise breaks ties on flat canopy tops
mx = (cvs == ndimage.maximum_filter(cvs, size=5)) & (cvs > 1.2)
roadm = np.zeros((512 * K, 512 * K), bool)
try:
    roadm = (np.abs(col[..., 0] - col[..., 1]) < 14) & (col[..., 0] < 120) & (col[..., 2] > 70)         # grey painted roads
except Exception:
    pass
trees = []
yy, xx = np.nonzero(mx)
for r_, c_ in zip(yy, xx):
    x_, y_ = c_ + .5, 512 - (r_ + .5)
    if keep[int((512 - y_) * K), int(x_ * K)] > .25: continue
    if roadm[min(512 * K - 1, int((512 - y_) * K)), min(512 * K - 1, int(x_ * K))]: continue
    hh = float(cvs[r_, c_] * 1.12); rr = float(np.clip(.32 * hh + .9, .9, 4.6))
    trees.append([round(x_, 1), round(y_, 1), round(float(dtm_s[r_, c_]), 2), round(hh, 1), round(rr, 1), int(rng.integers(0, 1000))])
if len(trees) > 3:                                                                                    # crown size from the gap to the nearest neighbour, so the canopy fills as the survey shows
    from scipy.spatial import cKDTree
    pts_ = np.array([[t_[0], t_[1]] for t_ in trees]); dd_, _ = cKDTree(pts_).query(pts_, k=2)
    for t_, nn_ in zip(trees, dd_[:, 1]):
        t_[4] = round(float(np.clip(max(t_[4], .62 * nn_), .9, 6.0)), 1)
print('trees and bushes:', len(trees))

# ---- tiles ----
blocks = {'sw': (0, 1), 'se': (1, 1), 'nw': (0, 0), 'ne': (1, 0)}      # (column block, row block), row 0 = north
for k, (ci, ri) in blocks.items():
    d_ = os.path.join(out, 'maldon-west-' + k); os.makedirs(d_, exist_ok=True)
    dsm[ri * 256:(ri + 1) * 256, ci * 256:(ci + 1) * 256].astype('<f4').tofile(os.path.join(d_, 'terrain.r32'))
    tile = col[ri * 256 * K:(ri + 1) * 256 * K, ci * 256 * K:(ci + 1) * 256 * K]
    Image.fromarray(np.clip(tile, 0, 255).astype('uint8')).save(os.path.join(d_, 'ground_1024.png'), optimize=True)
    x0_, y0_ = ci * 256, (1 - ri) * 256
    tt = [t_ for t_ in trees if x0_ <= t_[0] < x0_ + 256 and y0_ <= t_[1] < y0_ + 256]
    json.dump(tt, open(os.path.join(d_, 'trees.json'), 'w'), separators=(',', ':'))
    print(k, 'ok', len(tt), 'trees')
