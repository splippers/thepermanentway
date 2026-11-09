#!/usr/bin/env python3
"""Trace railway centrelines on the 1890s 25-inch map: warp the NLS tiles to a BNG-aligned grey image, snap a rough polyline onto the drawn track band
(the pair of thin rails plus the dark ballast/hatch strip), and draw overlays for checking by eye.  Region coordinates = metres from E 583934 N 206024.

    import map_snap as MS;  g = MS.warp(x0, x1, y0, y1, res);  P = MS.snap(g, rough_polyline)
"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_region as PR
PACK = '/mnt/SANDIEGO/Projects/maldon-reborn/opensim/maldon-west'; E0, N0 = 583934, 206024; Z = 18


class Grid:
    def __init__(self, a, x0, y1, res):
        self.a, self.x0, self.y1, self.res = a, x0, y1, res
    def px(self, x, y): return ((x - self.x0) / self.res, (self.y1 - y) / self.res)
    def xy(self, u, v): return (self.x0 + u * self.res, self.y1 - v * self.res)


def warp(x0, x1, y0, y1, res=.5):
    to_ll = PR.fit(E0 + 256, N0 + 256)
    w, h = int((x1 - x0) / res), int((y1 - y0) / res)
    xs = x0 + (np.arange(w) + .5) * res; ys = y1 - (np.arange(h) + .5) * res
    EE, NN = np.meshgrid(E0 + xs, N0 + ys); lat, lon = to_ll(EE, NN); X, Y = PR.merc_arr(lat, lon)
    tx0, tx1, ty0, ty1 = int(X.min() // 256), int(X.max() // 256), int(Y.min() // 256), int(Y.max() // 256)
    ox, oy = tx0 * 256, ty0 * 256
    W = Image.new('L', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), 255)
    os.makedirs(PACK + '/tiles', exist_ok=True)
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            f = f'{PACK}/tiles/{Z}_{tx}_{ty}.png'
            if not os.path.exists(f) or os.path.getsize(f) < 100:
                os.system(f"curl -s -m 30 -A 'thepermanentway-research/0.1 (jon@splippers.com)' -o {f} https://mapseries-tilesets.s3.amazonaws.com/25_inch/essex/{Z}/{tx}/{ty}.png")
            try:
                im = Image.open(f).convert('RGBA'); bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im); W.paste(bg.convert('L'), ((tx - tx0) * 256, (ty - ty0) * 256))
            except Exception:
                pass
    A = np.asarray(W, 'float32'); g = map_coordinates(A, [Y - oy - .5, X - ox - .5], order=1, mode='nearest')
    return Grid(g, x0, y1, res)


def resample(P, step):
    P = np.asarray(P, float); sg = np.hypot(*np.diff(P, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); s = np.arange(0, cc[-1] + 1e-6, step)
    return np.stack([np.interp(s, cc, P[:, 0]), np.interp(s, cc, P[:, 1])], 1)


def snap(G, rough, reach=10.0, along=30.0, passes=2, smooth=3.0):
    """Move each point of `rough` sideways (max `reach` m) to the centre of the dark track band."""
    P = resample(rough, 2.0)
    ink = np.clip((200 - G.a) / 120.0, 0, 1)
    for _ in range(passes):
        d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9; n = np.stack([-d[:, 1], d[:, 0]], 1)
        off = np.arange(-reach, reach + 1e-6, .5); sh = []
        for i in range(len(P)):
            prof = np.zeros(len(off))
            for a in np.arange(-along / 2, along / 2 + 1e-6, 1.0):
                q = P[i] + d[i] * a + n[i][None, :] * off[:, None]
                u = (q[:, 0] - G.x0) / G.res; v = (G.y1 - q[:, 1]) / G.res
                prof += map_coordinates(ink, [v, u], order=1, mode='nearest')
            # rail-pair signature: ink at +-0.72 m (the two rails), minus ink at +-2.2 m, so one long parallel pair beats an embankment edge or hatching
            k0 = lambda o: np.interp(o, off, prof, left=0, right=0)
            sc = np.array([k0(o - .72) + k0(o + .72) - .6 * (k0(o - 2.3) + k0(o + 2.3)) for o in off])
            prof = gaussian_filter1d(sc, 1.2) * np.exp(-(off / (reach * .9)) ** 2)
            sh.append(off[int(np.argmax(prof))])
        sh = gaussian_filter1d(np.array(sh), smooth / 2.0, mode='nearest')
        P = P + n * sh[:, None]
    return P


def overlay(G, lines, path, grid=50, scale=1.0, label=True):
    im = Image.fromarray(G.a.astype('uint8')).convert('RGB'); d = ImageDraw.Draw(im)
    x1 = G.x0 + im.width * G.res; y0 = G.y1 - im.height * G.res
    for gx in range(int(np.ceil(G.x0 / grid) * grid), int(x1) + 1, grid):
        d.line([G.px(gx, y0), G.px(gx, G.y1)], fill=(255, 0, 255), width=1)
        if label: d.text(G.px(gx + 1, G.y1 - 1), str(gx), fill=(180, 0, 180))
    for gy in range(int(np.ceil(y0 / grid) * grid), int(G.y1) + 1, grid):
        d.line([G.px(G.x0, gy), G.px(x1, gy)], fill=(255, 0, 255), width=1)
        if label: d.text(G.px(G.x0 + 1, gy + 8), str(gy), fill=(180, 0, 180))
    cols = [(220, 0, 0), (0, 150, 0), (0, 0, 220), (230, 120, 0), (0, 160, 160), (150, 0, 150)]
    for k, (name, P) in enumerate(lines.items()):
        d.line([G.px(*p) for p in P], fill=cols[k % len(cols)], width=2)
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    im.save(path)


def fit_tracks(G, rough, reach=12.0, along=32.0, step=4.0, passes=2, spacings=(3.3, 3.6, 3.9), smooth=2.5, prefer_double=0.0):
    """Fit one or two tracks to the map along `rough`: single = rails at c +- 0.72 m; double = four rails at c +- s/2 +- 0.72 m.
    Returns (centre_polyline, spacing_per_point, score_single, score_double). A double track needs `prefer_double` extra to win (negative favours it)."""
    P = resample(rough, step); ink = np.clip((200 - G.a) / 120.0, 0, 1)
    spacing = np.zeros(len(P)); res = []
    for _ in range(passes):
        d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9; n = np.stack([-d[:, 1], d[:, 0]], 1)
        off = np.arange(-reach, reach + 1e-6, .25); sh = np.zeros(len(P)); ss = np.zeros(len(P)); sc1 = np.zeros(len(P)); sc2 = np.zeros(len(P))
        for i in range(len(P)):
            prof = np.zeros(len(off))
            for a in np.arange(-along / 2, along / 2 + 1e-6, 1.0):
                q = P[i] + d[i] * a + n[i][None, :] * off[:, None]
                prof += map_coordinates(ink, [(G.y1 - q[:, 1]) / G.res, (q[:, 0] - G.x0) / G.res], order=1, mode='nearest')
            prof /= (along + 1)
            at = lambda o: np.interp(o, off, prof, left=0, right=0)
            best1 = (-9, 0)
            for c in off[::2]:
                v = at(c - .72) + at(c + .72) - .5 * (at(c - 2.4) + at(c + 2.4)); 
                if v > best1[0]: best1 = (v, c)
            best2 = (-9, 0, 0)
            for sp in spacings:
                for c in off[::2]:
                    v = (at(c - sp / 2 - .72) + at(c - sp / 2 + .72) + at(c + sp / 2 - .72) + at(c + sp / 2 + .72)) * .5 - .5 * (at(c - sp / 2 - 2.4) + at(c + sp / 2 + 2.4))
                    if v > best2[0]: best2 = (v, c, sp)
            sc1[i], sc2[i] = best1[0], best2[0]
            if best2[0] - prefer_double > best1[0]: sh[i], ss[i] = best2[1], best2[2]
            else: sh[i], ss[i] = best1[1], 0.0
        sh = gaussian_filter1d(sh, smooth, mode='nearest'); P = P + n * sh[:, None]; spacing = ss
    return P, spacing, sc1, sc2


def follow(G, rough, spacing=3.6, reach=10.0, along=20.0, step=3.0, lam=2.0, maxjump=1.0, smooth=1.5):
    """Dynamic-programming fit: one smooth lateral offset per sample (<= `maxjump` m between samples), scoring the double-track rail signature
    (spacing 0 = a single track).  Returns the centre polyline and the mean score."""
    P = resample(rough, step); ink = np.clip((200 - G.a) / 120.0, 0, 1)
    d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9; n = np.stack([-d[:, 1], d[:, 0]], 1)
    off = np.arange(-reach, reach + 1e-6, .25); K = len(off); U = np.zeros((len(P), K))
    for i in range(len(P)):
        prof = np.zeros(K)
        for a in np.arange(-along / 2, along / 2 + 1e-6, 1.0):
            q = P[i] + d[i] * a + n[i][None, :] * off[:, None]
            prof += map_coordinates(ink, [(G.y1 - q[:, 1]) / G.res, (q[:, 0] - G.x0) / G.res], order=1, mode='nearest')
        prof /= (along + 1); at = lambda o: np.interp(o, off, prof, left=0, right=0)
        for k, c in enumerate(off):
            if spacing:
                U[i, k] = (at(c - spacing / 2 - .72) + at(c - spacing / 2 + .72) + at(c + spacing / 2 - .72) + at(c + spacing / 2 + .72)) * .5 - .5 * (at(c - spacing / 2 - 2.4) + at(c + spacing / 2 + 2.4))
            else:
                U[i, k] = at(c - .72) + at(c + .72) - .5 * (at(c - 2.4) + at(c + 2.4))
    mj = int(maxjump / .25); cost = -U.copy(); back = np.zeros((len(P), K), int)
    for i in range(1, len(P)):
        prev = cost[i - 1]; best = np.full(K, 1e9); arg = np.zeros(K, int)
        for dj in range(-mj, mj + 1):
            sh = np.full(K, 1e9)
            if dj >= 0: sh[dj:] = prev[:K - dj]
            else: sh[:dj] = prev[-dj:]
            c = sh + lam * (dj * .25) ** 2; m = c < best; best[m] = c[m]; arg[m] = (np.arange(K) - dj)[m]
        cost[i] = best - U[i]; back[i] = arg
    k = int(np.argmin(cost[-1])); path = [k]
    for i in range(len(P) - 1, 0, -1): k = back[i][k]; path.append(k)
    sh = off[np.array(path[::-1])]; sh = gaussian_filter1d(sh, smooth, mode='nearest')
    return P + n * sh[:, None], float(U[np.arange(len(P)), [int(np.argmin(abs(off - v))) for v in sh]].mean()), sh
