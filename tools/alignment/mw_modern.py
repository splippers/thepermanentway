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
dtm = np.load(os.path.join(pack, 'dtm_1m.npy')).astype('float64')
dsm = np.array(Image.open(os.path.join(pack, 'dsm_1m.tif'))).astype('float64')
dsm = np.where(np.isfinite(dsm) & (dsm > -50), dsm, dtm)
h = np.clip(dsm - dtm, 0, None)
SRF = dsm.copy()
dsm = ndimage.gaussian_filter(dsm, 0.9)                              # soften the 1 m canopy spikes for the mesh

# ---- colour at 4 px per metre over the whole 512 m square ----
K = 4
def up(a, order=1):
    return ndimage.zoom(a, K, order=order)
dsm_u = up(dsm, 3); h_u = np.clip(up(h, 1), 0, None)
rng = np.random.default_rng(58)
n1 = ndimage.gaussian_filter(rng.standard_normal(dsm_u.shape), 2.0); n1 /= n1.std() + 1e-9
n2 = ndimage.gaussian_filter(rng.standard_normal(dsm_u.shape), 9.0); n2 /= n2.std() + 1e-9
rough = ndimage.generic_filter(dsm, np.std, size=3)               # 1 m scale roughness: canopy is rough, roofs and lawns are not
rough_u = up(rough, 1)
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

# ---- tiles ----
blocks = {'sw': (0, 1), 'se': (1, 1), 'nw': (0, 0), 'ne': (1, 0)}      # (column block, row block), row 0 = north
for k, (ci, ri) in blocks.items():
    d_ = os.path.join(out, 'maldon-west-' + k); os.makedirs(d_, exist_ok=True)
    dsm[ri * 256:(ri + 1) * 256, ci * 256:(ci + 1) * 256].astype('<f4').tofile(os.path.join(d_, 'terrain.r32'))
    tile = col[ri * 256 * K:(ri + 1) * 256 * K, ci * 256 * K:(ci + 1) * 256 * K]
    Image.fromarray(np.clip(tile, 0, 255).astype('uint8')).save(os.path.join(d_, 'ground_1024.png'), optimize=True)
    print(k, 'ok')
