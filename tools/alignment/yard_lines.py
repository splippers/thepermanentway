#!/usr/bin/env python3
"""Pull the railway lines out of the 1890s 25-inch map for the Maldon West yard: warp the cached NLS tiles onto the BNG grid at 0.25 m/px,
keep the long thin dark linework (tracks) and drop short strokes (cutting hachures, text, hatching). Writes yard_mask.png / yard_overlay.png beside the pack."""
import json, math, os, sys
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import map_coordinates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_region as PR
PACK = '/mnt/SANDIEGO/Projects/maldon-reborn/opensim/maldon-west'; E0, N0 = 583934, 206024
Z = 18; NT = 2 ** Z
RES = .25
def run(x0, x1, y0, y1, tag):
    to_ll = PR.fit(E0 + 256, N0 + 256)
    w = int((x1 - x0) / RES); h = int((y1 - y0) / RES)
    xs = x0 + (np.arange(w) + .5) * RES; ys = y1 - (np.arange(h) + .5) * RES
    EE, NN = np.meshgrid(E0 + xs, N0 + ys); lat, lon = to_ll(EE, NN); X, Y = PR.merc_arr(lat, lon)
    tx0, tx1, ty0, ty1 = int(X.min() // 256), int(X.max() // 256), int(Y.min() // 256), int(Y.max() // 256)
    ox, oy = tx0 * 256, ty0 * 256
    W = Image.new('L', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), 255)
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            f = f'{PACK}/tiles/{Z}_{tx}_{ty}.png'
            if not os.path.exists(f):
                os.system(f"curl -s -m 30 -A 'thepermanentway-research/0.1 (jon@splippers.com)' -o {f} https://mapseries-tilesets.s3.amazonaws.com/25_inch/essex/{Z}/{tx}/{ty}.png")
            try:
                im = Image.open(f).convert('RGBA'); bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im); W.paste(bg.convert('L'), ((tx - tx0) * 256, (ty - ty0) * 256))
            except Exception:
                pass
    A = np.asarray(W, 'float32'); g = map_coordinates(A, [Y - oy - .5, X - ox - .5], order=1, mode='nearest')
    Image.fromarray(g.astype('uint8')).save(f'/tmp/mwtest/{tag}_gray.png')
    ink = (g < 120).astype('uint8')
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    keep = np.zeros_like(ink)
    for i in range(1, n):
        x, y, ww, hh, a = st[i]
        ext = max(ww, hh) * RES
        fill = a / max(1, ww * hh)
        if ext > 35 and fill < .35:                    # long, thin and not hatching: a track or boundary line
            keep[lab == i] = 1
    cv2.imwrite(f'/tmp/mwtest/{tag}_mask.png', keep * 255)
    ov = cv2.cvtColor(g.astype('uint8'), cv2.COLOR_GRAY2BGR); ov[keep > 0] = (0, 0, 255)
    cv2.imwrite(f'/tmp/mwtest/{tag}_overlay.png', ov)
    np.save(f'/tmp/mwtest/{tag}_keep.npy', keep)
    print(tag, w, h, 'components kept', int(keep.sum()))
if __name__ == '__main__':
    run(215, 345, 20, 315, 'yard')
