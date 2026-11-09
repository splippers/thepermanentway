#!/usr/bin/env python3
"""Snap a rough railway line to the crest of its embankment (or the floor of its cutting) in the LIDAR: for each sample, search sideways for the offset where
the flat-topped formation stands out most from the ground 8-12 m either side. Region coordinates (E 583934, N 206024 origin)."""
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter, gaussian_filter1d

def load(path_npy, x0, y1):
    a = np.load(path_npy); b = np.nan_to_num(a, nan=np.nanmean(a)); return b, x0, y1

def crest(D, rough, reach=9.0, along=24.0, sign=+1, passes=2, smooth=4.0, formation=4.0):
    b, x0, y1 = D
    P = np.asarray(rough, float)
    sg = np.hypot(*np.diff(P, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); s = np.arange(0, cc[-1] + 1e-6, 2.0); P = np.stack([np.interp(s, cc, P[:, 0]), np.interp(s, cc, P[:, 1])], 1)
    smooth_b = gaussian_filter(b, 1.0)
    f = lambda q: map_coordinates(smooth_b, [y1 - q[:, 1], q[:, 0] - x0], order=1, mode='nearest')
    for _ in range(passes):
        d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9; n = np.stack([-d[:, 1], d[:, 0]], 1)
        off = np.arange(-reach, reach + 1e-6, .5); sh = []
        for i in range(len(P)):
            prof = np.zeros(len(off)); out = np.zeros(len(off))
            for a_ in np.arange(-along / 2, along / 2 + 1e-6, 2.0):
                c0 = P[i] + d[i] * a_
                prof += f(c0[None, :] + n[i][None, :] * off[:, None])
                out += .5 * (f(c0[None, :] + n[i][None, :] * (off[:, None] - formation / 2 - 6)) + f(c0[None, :] + n[i][None, :] * (off[:, None] + formation / 2 + 6)))
            score = sign * (prof - out) * np.exp(-(off / (reach * .9)) ** 2)
            sh.append(off[int(np.argmax(score))])
        sh = gaussian_filter1d(np.array(sh), smooth / 2.0, mode='nearest'); P = P + n * sh[:, None]
    return P
