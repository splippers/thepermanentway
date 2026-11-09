#!/usr/bin/env python3
"""One smooth rail-level profile for the Maldon West -> Maldon East line and the yard south of the tunnel.

Trusted data only: where the LIDAR-fitted centreline is flagged 'measured' (the middle of the link, chainage 8300-9300); the Maldon West
station level (26.0 m OD, flat from the tunnel to N 206520); the viewer's heights for the short Witham tail into Maldon East; and the surviving
yard floor south of the tunnel. The stretches where the 1990 bypass was built on the trackbed (chainage 9300-9900) are NOT trusted and are bridged
by a smooth monotone curve. Writes data/alignments/mw_me_profile.json:
  link: [[s_m_from_MW_portal, z_OD], ...] (PCHIP knots), yard: [[N, z_OD], ...]
"""
import csv, json, math, os, sys
import numpy as np
from scipy.interpolate import PchipInterpolator
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
E0, N0 = 583934, 206024
def build():
    d = json.load(open(ROOT + '/data/alignments/mw_me_route.json'))
    P = np.array([[p[0], p[1], p[2]] for p in d['link'] + d['mc'][1:] + d['witham'][5:]], float)
    seg = np.hypot(*np.diff(P[:, :2], axis=0).T); ch = np.concatenate([[0], np.cumsum(seg)])
    s = np.arange(0, ch[-1], 2.0); R = np.stack([np.interp(s, ch, P[:, k]) for k in range(3)], 1)
    rows = [r for r in csv.DictReader(open(ROOT + '/data/alignments/wsw_centreline.csv'))]
    kn = {}
    for r in rows:
        c = float(r['chainage_m'])
        if r['flag'] != 'measured' or not (8350 <= c <= 9310):
            continue
        e, n = float(r['easting']), float(r['northing']); dd = np.hypot(R[:, 0] - e, R[:, 1] - n); i = int(np.argmin(dd))
        if dd[i] < 45:
            kn.setdefault(int(s[i] // 100), []).append((s[i], float(r['z_fit_m'])))
    link = [(0.0, 26.0), (134.0, 26.0)]                                                 # station level, flat from the tunnel to N 206520
    for b in sorted(kn):
        v = np.array(kn[b]); link.append((float(np.median(v[:, 0])), float(np.median(v[:, 1]))))
    # the Witham tail into Maldon East: the viewer's own heights past the junction
    js = float(s[int(np.argmin(np.hypot(R[:, 0] - 584756, R[:, 1] - 207767)))])
    for sv in np.arange(js + 50, s[-1], 120):
        i = int(np.argmin(np.abs(s - sv))); link.append((float(s[i]), float(R[i, 2])))
    link.append((float(s[-1]), float(R[-1, 2])))
    link.sort(); xs, zs = [], []
    for x, z in link:                                                                      # strictly increasing s, and never rising going away from MW
        if xs and x <= xs[-1] + 1: continue
        z = min(z, zs[-1]) if zs else z
        xs.append(x); zs.append(z)
    f = PchipInterpolator(xs, zs)
    grid = np.arange(0, xs[-1], 50.0); zz = f(grid)
    print('link knots:', len(xs)); print('s   z   gradient(1 in N)')
    for k in range(0, len(grid) - 4, 4):
        g = (zz[k] - zz[k + 4]) / 200.0
        print('%5.0f %5.1f  %s' % (grid[k], zz[k], '1 in %d' % round(1 / g) if g > 1e-4 else 'level'))
    # yard south of the tunnel: the surviving cutting floor along the axis, smoothed, tied to 26.0 at the tunnel
    pack = '/mnt/SANDIEGO/Projects/maldon-reborn/opensim/maldon-west'
    dtm = np.load(pack + '/dtm_1m.npy'); js_ = open(ROOT + '/maldon3d/mw_footprints.js').read(); ax = np.array(json.loads(js_[js_.index('=') + 1:].strip().rstrip(';'))['axis']) - [E0, N0]
    yard = []
    for y in range(2, 300, 6):
        x = np.interp(y, ax[:, 1], ax[:, 0]); seg_ = dtm[512 - y, int(x) - 3:int(x) + 4]; yard.append((y + N0, float(np.median(seg_)) - 0.3))
    ys = np.array(yard); k = 25
    zsm = np.convolve(np.pad(ys[:, 1], (k // 2, k // 2), mode='edge'), np.ones(k) / k, mode='valid')                # about 150 m moving average
    ky = [(float(n), float(z)) for n, z in zip(ys[::5, 0], zsm[::5])]
    ky = [p for p in ky if p[0] < 206300] + [(206326.0, 26.0)]
    yard_f = PchipInterpolator([p[0] for p in ky], [p[1] for p in ky])
    print('yard profile (N, z):', [(int(n), round(float(yard_f(n)), 2)) for n in (206030, 206100, 206200, 206300, 206326)])
    json.dump({'note': 'rail level, metres OD. link: knots (s metres from the Maldon West north portal, z); yard: knots (N, z). Built by tools/alignment/route_profile.py', 'link': [[round(x, 1), round(z, 2)] for x, z in zip(xs, zs)], 'yard': [[round(n, 1), round(z, 2)] for n, z in ky]},
              open(ROOT + '/data/alignments/mw_me_profile.json', 'w'), indent=1)


def load():
    """(link_f, yard_f): link_f(s) = rail level at s metres from the Maldon West north portal along the route; yard_f(N) = rail level south of the tunnel."""
    j = json.load(open(ROOT + '/data/alignments/mw_me_profile.json'))
    return PchipInterpolator([k[0] for k in j['link']], [k[1] for k in j['link']], extrapolate=True), PchipInterpolator([k[0] for k in j['yard']], [k[1] for k in j['yard']], extrapolate=True)


if __name__ == '__main__':
    build()
