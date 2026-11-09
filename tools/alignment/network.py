"""The traced Maldon railway network (data/alignments/mw_network.json) as BNG polylines, with heights.

main_route()   Maldon West north portal -> Maldon West Junction -> Maldon curve -> Maldon East Junction -> Maldon East station (the walk)
extras()       the other lines: the Langford curve, the Witham line from Langford Junction to Maldon East Junction, and the Witham line north-west of Langford Junction
Heights: main = the smooth profile (route_profile.py); extras = joined to it at the junctions and to the LIDAR-fitted centreline's heights towards Witham."""
import csv, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); E0, N0 = 583934, 206024

def _net():
    return {k: np.array(v, float) + [E0, N0] for k, v in json.load(open(ROOT + '/data/alignments/mw_network.json'))['lines'].items()}

def _resample(P, step=2.0):
    P = np.asarray(P, float); sg = np.hypot(*np.diff(P[:, :2], axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); s = np.arange(0, cc[-1], step)
    return np.stack([np.interp(s, cc, P[:, k]) for k in range(P.shape[1])], 1), s

def parts():
    n = _net(); link, mc, lc, wme, wnw = n['link'], n['maldon_curve'], n['langford_curve'], n['witham_me'], n['witham_nw']
    wnw = wnw if np.hypot(*(wnw[0] - lc[-1])) > np.hypot(*(wnw[-1] - lc[-1])) else wnw           # make it run from Langford Junction outward
    wnw = wnw[::-1] if np.hypot(*(wnw[0] - lc[-1])) > np.hypot(*(wnw[-1] - lc[-1])) else wnw
    iJ = int(np.argmin(np.hypot(*(wme - mc[-1]).T)))
    return dict(link=link, mc=mc, lc=lc, wme_a=wme[:iJ + 1], wme_b=wme[iJ:], wnw=wnw)

def main_route():
    p = parts(); P = np.vstack([p['link'], p['mc'][1:], p['wme_b'][1:]])
    R, s = _resample(P, 2.0); return R, s

def csv_z(E, N):
    rows = list(csv.DictReader(open(ROOT + '/data/alignments/wsw_centreline.csv')))
    C = np.array([[float(r['easting']), float(r['northing']), float(r['z_fit_m'])] for r in rows])
    i = int(np.argmin(np.hypot(C[:, 0] - E, C[:, 1] - N))); return float(C[i, 2])

def extras(R):
    """[(name, Nx3 array with z)] for the lines not on the main route. R = main route with z."""
    p = parts(); out = []
    zat = lambda E, N: float(R[int(np.argmin(np.hypot(R[:, 0] - E, R[:, 1] - N))), 2])
    def ramp(P, z0, z1):
        P, s = _resample(P, 2.0); t = s / max(s[-1], 1e-6); return np.column_stack([P, z0 + (z1 - z0) * t])
    lc = p['lc']; z_lj = csv_z(*lc[-1])
    out.append(('Langford curve', ramp(lc, zat(*lc[0]), z_lj)))
    wa = p['wme_a']; out.append(('Witham line, Langford Junction to Maldon East Junction', ramp(wa, z_lj, zat(*wa[-1]))))
    wn, s = _resample(p['wnw'], 2.0); zz = np.array([csv_z(x, y) for x, y in wn[::5]]); zi = np.interp(np.arange(len(wn)), np.arange(0, len(wn), 5)[:len(zz)], zz)
    zi[0] = z_lj; out.append(('Witham line, north-west of Langford Junction', np.column_stack([wn, zi])))
    return out

def junctions():
    p = parts(); return dict(west=p['link'][-1], langford=p['lc'][-1], east=p['mc'][-1])
