#!/usr/bin/env python3
"""Trace the Maldon railway network from the 1890s 25-inch map: the Woodham Ferrers / Maldon West link to the west junction, the Maldon curve,
the Langford curve and the Witham line (Witham side, Langford Junction, Maldon East Junction, Maldon East station).
Writes data/alignments/mw_network.json (region metres from E 583934 N 206024; every line oriented from Maldon West outward) and overlay images."""
import csv, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import map_snap as MS
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); E0, N0 = 583934, 206024
OUT = '/tmp/mwtest'

def join(*ps): return np.vstack(ps)
def cut(P, lo, hi, axis=1): P = np.asarray(P); m = (P[:, axis] >= lo) & (P[:, axis] <= hi); return P[m]

route = json.load(open(ROOT + '/data/alignments/mw_me_route.json'))
link_v = np.array([[p[0] - E0, p[1] - N0] for p in route['link']])
rows = list(csv.DictReader(open(ROOT + '/data/alignments/wsw_centreline.csv')))
C = np.array([[float(r['chainage_m']), float(r['easting']) - E0, float(r['northing']) - N0] for r in rows])
csvp = lambda a, b: C[(C[:, 0] >= a) & (C[:, 0] <= b)][:, 1:]
def snapped(G, rough, spacing, reach, lam=2.0):
    P, sc, sh = MS.follow(G, rough, spacing=spacing, reach=reach, lam=lam); return P, float(sc), float(np.abs(sh).mean())

lines = {}; log = {}
# --- A. the link from the Maldon West north portal to the viaduct: the viewer's line (the cutting under the bypass), snapped in 3 windows ---
G1 = MS.warp(100, 700, 330, 780, .5); G2 = MS.warp(100, 700, 760, 1180, .5); G3 = MS.warp(380, 800, 1140, 1760, .5)
a1 = cut(link_v, 380, 770); a2 = cut(link_v, 770, 1180); a3 = cut(link_v, 1180, 1470)
P1, s1, m1 = snapped(G1, a1, 3.6, 8); P2, s2, m2 = snapped(G2, a2, 3.6, 8)
# --- B. the straight embankment from the viaduct to the west junction ---
rough_b = np.array([[512, 1440], [545, 1475], [611, 1544], [700, 1640], [790, 1745]], float)
P3, s3, m3 = snapped(G3, join(cut(a3, 1180, 1440), rough_b), 3.6, 9)
link = join(P1[P1[:, 1] < 765], P2[(P2[:, 1] >= 765)], P3[P3[:, 1] >= 1180])
log['link'] = dict(scores=[s1, s2, s3], mean_shift=[m1, m2, m3])
# --- C/D/E. junction triangle: Langford curve, Witham line, Maldon curve ---
G4 = MS.warp(560, 1500, 1380, 2170, .5)
JW = link[-1]
langford_rough = join(JW[None, :], csvp(8330, 8100)[::1]) if False else join(JW[None, :], C[(C[:, 0] <= 8400) & (C[:, 0] >= 8090)][::-1][:, 1:])
langford, sl, ml = snapped(G4, langford_rough, 3.6, 8)
JL = langford[-1]
witham_nw_rough = C[(C[:, 0] >= 7550) & (C[:, 0] <= 8090)][::-1][:, 1:]                 # (north-west end first), will be reversed to run from Langford Jn outward
witham_nw, sn, mn = snapped(G4, witham_nw_rough, 3.6, 8); witham_nw = witham_nw[::-1][::-1]
w_me_rough = np.array([[JL[0], JL[1]], [900, 1968], [960, 1912], [1020, 1850], [1080, 1788], [1120, 1745], [1180, 1680], [1250, 1590], [1320, 1510], [1385, 1450]], float)
witham_me, sw, mw = snapped(G4, w_me_rough, 3.6, 9)
mc_rough = np.array([JW, [830, 1778], [880, 1800], [940, 1810], [1000, 1800], [1060, 1780], [1100, 1757], witham_me[np.argmin(np.abs(witham_me[:, 1] - 1740))]], float)
maldon_curve, sm, mm = snapped(G4, mc_rough, 3.6, 9)
log.update(langford=dict(score=sl, shift=ml), witham_nw=dict(score=sn, shift=mn), witham_me=dict(score=sw, shift=mw), maldon_curve=dict(score=sm, shift=mm))
lines = {'link': link, 'langford_curve': langford, 'witham_nw': witham_nw[::-1], 'witham_me': witham_me, 'maldon_curve': maldon_curve}
json.dump({'note': 'Traced from the 1890s OS 25-inch map (NLS) with map_snap.follow; region metres from E 583934 N 206024; accuracy about 2-4 m. link: Maldon West north portal -> west junction; langford_curve: west junction -> Langford Junction; witham_nw: from Langford Junction towards Witham; witham_me: Langford Junction -> Maldon East station; maldon_curve: west junction -> Maldon East Junction. All double track at the peak (two rail pairs 3.6 m apart measured on the map).',
           'origin_bng': [E0, N0], 'lines': {k: [[round(float(x), 1), round(float(y), 1)] for x, y in v] for k, v in lines.items()}, 'log': log},
          open(ROOT + '/data/alignments/mw_network.json', 'w'), indent=1)
print(json.dumps(log, indent=1)); print({k: len(v) for k, v in lines.items()}); print('west junction', np.round(JW, 1), 'Langford junction', np.round(JL, 1))
for nm, G, ks in (('net_a', G1, ('link',)), ('net_b', G2, ('link',)), ('net_c', G3, ('link',)), ('net_tri', G4, tuple(lines))):
    MS.overlay(G, {k: lines[k] for k in ks}, f'{OUT}/{nm}.png', grid=50)
