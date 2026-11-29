#!/usr/bin/env python3
"""The walk from Maldon West to Maldon East, as a strip of 256 m region packs (PACK_FORMAT.md layout).

    python3 make_link.py

Route = the viewer's Maldon West -> junction link, the Maldon curve, then the Witham line into Maldon East
(maldon3d/index.html dumps these to /tmp/route_dump.json via route_export, see below; a copy is kept in
data/alignments/mw_me_route.json). Tiles sit on the same grid as the Maldon West tiles
(SW corner E 583934 + 256 i, N 206024 + 256 j); j = 0 and 1 (i = 0, 1) are the Maldon West pack, so the strip starts at j = 2.
Per tile: EA 1 m terrain shaped to the rail bed (cuttings and embankments, none under the viaduct/navigation bridge spans),
the 1890s map texture, centreline, track ribbon, and the bridges that fall in it. Z positions are OD + 21 in infra.json only.
Private use only (NLS map texture).
"""
import json, math, os, shutil, sys
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import mw_scene as S
import pack_region as PR
import detail as DT
import route_profile as RP
import network as NW

S.MATS.update({'ballast': (.36, .34, .31), 'rail': (.18, .18, .19), 'iron': (.22, .24, .26)})
OUT = '/mnt/SANDIEGO/Projects/maldon-reborn/opensim/spec'
A0 = (583934, 206024); T = 256
LINK_DOUBLE = os.environ.get('MW_ERA', 'peak') != 'later'; Z = 21.0
TRACK_SP = 3.4                 # centre-to-centre of the two tracks (map-measured about 3.6, standard 3.27)
BEDW = 5.0                      # formation half-width (m)
SLOPE = 1.5                     # embankment / cutting side slope (horizontal : vertical)
# structures (BNG, from the 3D viewer's placements; extents inferred)
VIADUCT = (584545, 207568); NAVBR = (585046, 207762); LONDON = (584190, 207010); LOVERS = (584729, 207771); BEELEIGH = (584401, 207425)


class Frame:
    def __init__(self, c, d):
        self.c = np.array(c, float); self.d = np.array(d, float) / np.linalg.norm(d); self.n = np.array([-self.d[1], self.d[0]])
    def pt(self, u, w):
        return self.c + self.d * u + self.n * w


def route():
    R, s = NW.main_route()
    z = RP.load()[0](s)                                                            # the smooth gradient profile (route_profile.py)
    return np.column_stack([R, z]), s


def at(R, E, N):
    i = int(np.argmin(np.hypot(R[:, 0] - E, R[:, 1] - N))); a = R[max(0, i - 1)]; b = R[min(len(R) - 1, i + 1)]
    d = (b[:2] - a[:2]); return i, Frame(R[i, :2], d), float(R[i, 2])


def main():
    R, s = route()
    print('route %.0f m, %d samples' % (s[-1], len(R)))
    EX = NW.extras(R); RA = np.vstack([R] + [e for _, e in EX])                       # every line, main first
    print('extra lines:', [(n, len(e)) for n, e in EX])
    # spans: no embankment fill under them; vertical cutting walls in the road-bridge zones
    nofill = np.zeros(len(RA), bool)
    for (E, N), h in ((VIADUCT, 18.0), (NAVBR, 16.0)):
        nofill |= np.hypot(RA[:, 0] - E, RA[:, 1] - N) < h
    half = np.full(len(RA), BEDW + 1.7); slope = np.full(len(RA), SLOPE)         # formation half-width: 5 m plus the half-spacing of a double track
    for (E, N), h in ((LONDON, 8.0), (LOVERS, 4.0)):
        i, _, _ = at(R, E, N); mm = np.abs(s - s[i]) < h; half[:len(R)][mm] = 9.5; slope[:len(R)][mm] = .15
    # which tiles touch the corridor (150 m)
    tiles = set()
    for i in range(0, 8):
        for j in range(2, 11):
            e0, n0 = A0[0] + T * i, A0[1] + T * j
            dx = np.maximum(np.maximum(e0 - RA[:, 0], RA[:, 0] - (e0 + T)), 0); dy = np.maximum(np.maximum(n0 - RA[:, 1], RA[:, 1] - (n0 + T)), 0)
            if (np.hypot(dx, dy) < 150).any():
                tiles.add((i, j))
    tiles = sorted(tiles); print('tiles', tiles)
    tree_all = cKDTree(RA[:, :2]); tree_fill = cKDTree(RA[~nofill][:, :2]); Rf = RA[~nofill]; hf, sf = half[~nofill], slope[~nofill]
    recs = []; counter = [0]; FLAT = []
    def rec(typ, name, mesh, tile, conf, notes, era, parent=None):
        counter[0] += 1; lo, hi = mesh.bbox()
        recs.append({'id': 'LK-%04d' % counter[0], 'type': typ, 'name': name, 'mesh': mesh, 'tile': tile, 'conf': conf, 'notes': notes, 'era': era, 'parent': parent, 'lo': lo, 'hi': hi})
    # ---- structures (meshes in region-agnostic BNG-relative coordinates; shifted per tile later) ----
    def abut(m, f, u, w0, w1, z0, z1):
        S.box(m, 'brick', f, u - 1.3, u + 1.3, w0, w1, z0, z1)
    # Chelmer viaduct
    i, f, zr = at(R, *VIADUCT); gz = float(np.load('/tmp/link_dtm_probe.npy')) if False else 6.0
    m = S.Mesh('viaduct')
    for sd in (-1, 1):
        S.box(m, 'brick', f, sd * 11.45 - 1.3, sd * 11.45 + 1.3, -5.2, 5.2, zr - 9.0, zr - .3)            # piers/abutments down to the river bank (about 9 m, inferred)
        S.box(m, 'brick', f, sd * 13.9 - 1.1, sd * 13.9 + 1.1, -5.2, 5.2, zr - 8.0, zr - .3)
    S.box(m, 'iron', f, -11.45, 11.45, -4.6, 4.6, zr - 1.4, zr - .3)                                           # deck
    for sd in (-1, 1):
        S.box(m, 'iron', f, -11.45, 11.45, sd * 4.5 - .2, sd * 4.5 + .2, zr - .3, zr + 1.5)                    # girders (bowstring shape not modelled)
    rec('viaduct', 'River Chelmer viaduct (brick piers, 75 ft bowstring girder span)', m, None, 'position from the 3D viewer (about 25 m); span 75 ft from the survey; heights inferred',
        'Central span demolished 1965, piers 1989 (ECC survey); the 1990 bypass bridge sits 1.8 m lower. Pier depth to the river inferred.', '1889-1965 (piers to 1989)')
    recs[-1]['at'] = f.c
    i, f, zr = at(R, *NAVBR)
    m = S.Mesh('navbr')
    for sd in (-1, 1):
        S.box(m, 'brick', f, sd * 8.0 - 1.0, sd * 8.0 + 1.0, -5.0, 5.0, zr - 5.0, zr - .3)
    S.box(m, 'iron', f, -8.0, 8.0, -4.6, 4.6, zr - 1.2, zr - .3)
    for sd in (-1, 1):
        S.box(m, 'iron', f, -8.0, 8.0, sd * 4.5 - .2, sd * 4.5 + .2, zr - .3, zr + 1.2)
    rec('bridge', 'Chelmer & Blackwater Navigation bridge', m, None, 'position from the 3D viewer; span and form inferred', 'ECC survey: brick bridge on the double-track embankment, replaced by the bypass bridge. Canal channel under it is not in the terrain.', '1889-1965')
    recs[-1]['at'] = f.c
    # London Road overbridge (road over the line)
    i, f, zr = at(R, *LONDON); span = 15.5; Hh = 5.8
    m = S.Mesh('london')
    for sd in (-1, 1):
        S.box(m, 'brick', f, -4.5, 4.5, sd * (span / 2 + .8) - .8, sd * (span / 2 + .8) + .8, zr - .3, zr + Hh)
    S.box(m, 'road', f, -4.5, 4.5, -span / 2 - 6, span / 2 + 6, zr + Hh - .9, zr + Hh)
    for sd in (-1, 1):
        S.box(m, 'stone', f, sd * 4.25 - .25, sd * 4.25 + .25, -span / 2 - 6, span / 2 + 6, zr + Hh, zr + Hh + 1.0) if False else S.box(m, 'stone', f, sd * 4.25 - .25, sd * 4.25 + .25, -span / 2 - 6, span / 2 + 6, zr + Hh, zr + Hh + 1.0)
    rec('bridge', 'London Road bridge (Maldon Cemetery bridge)', m, None, 'position from the 3D viewer; span, height and width inferred', 'ECC survey: a modern bridge replaced it in 1990. Road deck taken 5.8 m above rail.', '1889-1990')
    recs[-1]['at'] = f.c
    # Lovers Lane footbridge and Beeleigh footbridge (iron deck on brick towers)
    for (E, N), nm, era, conf in ((LOVERS, 'Lovers Lane footbridge', '1889-1965 (span demolished 1965)', 'position from the 3D viewer; form inferred'), (BEELEIGH, 'Beeleigh footbridge (not extant)', '1889-?', 'position approximate (3D viewer); form inferred')):
        i, f, zr = at(R, E, N); m = S.Mesh('fb'); H = 5.3
        for sd in (-1, 1):
            S.box(m, 'brick', f, -.7, .7, sd * 7 - .7, sd * 7 + .7, zr - .3, zr + H)
        S.box(m, 'iron', f, -.9, .9, -7.7, 7.7, zr + H - .2, zr + H + .05)
        for sd in (-1, 1):
            S.box(m, 'iron', f, sd * .85 - .04, sd * .85 + .04, -7.7, 7.7, zr + H + .05, zr + H + 1.0)
        rec('bridge', nm, m, None, conf, 'Brick towers, iron deck and stairs from the 3D viewer, which drew them as simple blocks.', era)
        recs[-1]['at'] = f.c
    # Maldon East station (OSM outline of the Grade II former station, now offices), plain two-storey block
    fpme = json.load(open(ROOT + '/data/alignments/me_osm_footprint.json'))
    poly = [tuple(p) for p in fpme['bng']]; cE = sum(p[0] for p in poly) / len(poly); cN = sum(p[1] for p in poly) / len(poly)
    i, f, zr = at(R, cE, cN); mm = S.Mesh('me_station'); ob = S.Obb(poly); zg = zr + .9
    S.prism(mm, poly, zg, zg + 7.5, 'brick'); S.gable(mm, ob, zg + 7.5, 2.5); DT.facade(mm, poly, zg, zg + 7.5, floors=2)
    rec('station', 'Maldon East and Heybridge station (now Vanguard Logistics, Grade II)', mm, None, 'outline from OSM (modern building); height, roof, arcade and gables inferred',
        'Plain extruded block. The real front has a nine-arch arcade between two Dutch-gabled pavilions with tall chimneys (1977 and 2016 photographs). Base taken 0.9 m above the rail line.', '1848-present')
    recs[-1]['at'] = np.array([cE, cN])
    DOUBLE_UNTIL = int(np.argmin(np.hypot(R[:, 0] - 584756, R[:, 1] - 207767)))      # past the junction the Witham tail is single
    # ---- remove the 1990 A414 bypass works from the LIDAR on the mosaic of all tiles (so tile edges agree), before shaping the rail bed ----
    import re
    A414 = [(float(a), float(b)) for a, b in re.findall(r"\[(\d+),(\d+)\]", re.search(r"const A414=\[(.*?)\];", open(ROOT + '/maldon3d/index.html').read(), re.S).group(1))]
    DT0 = {}
    for (ti, tj) in tiles:
        e0, n0 = A0[0] + T * ti, A0[1] + T * tj; name = f'link-{ti}-{tj}'; tmp = f'{os.path.dirname(OUT)}/cache/{name}'; os.makedirs(tmp, exist_ok=True)
        PR.main(e0 + T // 2, n0 + T // 2, T, tmp)
        DT0[(ti, tj)] = np.load(tmp + '/dtm_1m.npy').astype('float64')[:T, :T]
    ti0, ti1 = min(t[0] for t in tiles), max(t[0] for t in tiles); tj0, tj1 = min(t[1] for t in tiles), max(t[1] for t in tiles)
    MW_, MH_ = (ti1 - ti0 + 1) * T, (tj1 - tj0 + 1) * T
    MOS = np.full((MH_, MW_), np.nan)
    for (ti, tj), a_ in DT0.items():
        r0 = (tj1 - tj) * T; c0 = (ti - ti0) * T; MOS[r0:r0 + T, c0:c0 + T] = a_
    gE0, gN1 = A0[0] + T * ti0, A0[1] + T * (tj1 + 1)
    jj, ii = np.meshgrid(np.arange(MW_), np.arange(MH_)); XE = gE0 + jj + .5; YN = gN1 - (ii + .5)
    ap = np.array(A414); sg_ = np.hypot(*np.diff(ap, axis=0).T); cc_ = np.concatenate([[0], np.cumsum(sg_)]); s_ = np.arange(0, cc_[-1], 1.0)
    densA = np.stack([np.interp(s_, cc_, ap[:, 0]), np.interp(s_, cc_, ap[:, 1])], 1)
    dA4, _ = cKDTree(densA).query(np.stack([XE.ravel(), YN.ravel()], 1)); dA4 = dA4.reshape(XE.shape)
    mask = (dA4 < 24) & ~np.isnan(MOS); ring = (dA4 >= 24) & (dA4 < 30) & ~np.isnan(MOS)
    FIL = MOS.copy(); FIL[mask] = np.nanmean(MOS[ring]) if ring.any() else FIL[mask]
    for _ in range(600):                                                       # harmonic fill: the surface the ground would have without the road
        up = np.roll(FIL, 1, 0); dn = np.roll(FIL, -1, 0); lf = np.roll(FIL, 1, 1); rt = np.roll(FIL, -1, 1)
        FIL[mask] = ((up + dn + lf + rt) / 4)[mask]
    removed = np.where(mask, MOS - FIL, 0)
    print('bypass removal: %.0f m3 of fill/cut undone, max change %.1f m' % (np.abs(removed).sum(), np.abs(removed).max()))
    ORIG = {k: v.copy() for k, v in DT0.items()}
    for (ti, tj) in tiles:
        r0 = (tj1 - tj) * T; c0 = (ti - ti0) * T; DT0[(ti, tj)] = FIL[r0:r0 + T, c0:c0 + T].copy()
    # signal boxes where the 1890s map marks "S.B.": the west junction (where the three lines meet), Langford Junction and the Maldon East throat; form after Maldon East SB.png
    def near_dir(E, N, rad=18.0):
        d_ = np.hypot(RA[:, 0] - E, RA[:, 1] - N); k_ = np.where(d_ < rad)[0]
        if len(k_) < 3: k_ = np.argsort(d_)[:6]
        Q = RA[k_, :2] - RA[k_, :2].mean(0); w_, v_ = np.linalg.eigh(Q.T @ Q); return v_[:, 1], float(RA[int(np.argmin(d_)), 2])
    for (sx, sy), nm_, board, era_note in (((800, 1770), 'Maldon West Junction signal box', 'nameboard_wj', 'where the Langford curve, the Maldon curve and the Woodham Ferrers line meet'),
                                           ((800, 2082), 'Langford Junction signal box', 'nameboard_lj', 'at the divergence of the Langford curve from the Witham line'),
                                           ((1255, 1622), 'Maldon East signal box', 'nameboard_me', 'beside the throat of the Maldon East yard')):
        sbE, sbN = sx + A0[0], sy + A0[1]; dvec, zsb = near_dir(sbE, sbN)
        sbm = S.Mesh('sb'); S.signal_box(sbm, S.Fr((sbE, sbN), dvec), L=5.4, W=3.6, z0=zsb - 1.0, board=board, front=1)
        rec('signal_box', nm_, sbm, None, 'position from the "S.B." mark on the 1890s 25-inch map (about 5 m); form from Maldon East SB.png', 'Brick base with three windows, glazed timber cabin under a deep-eaved slate roof, nameboard on the gable, external stair; ' + era_note + '. Which side faced the line is a guess; base height is set from the rail level, not the ground.', '1889-1964')
        recs[-1]['at'] = np.array([sbE, sbN])
    # ---- tiles ----
    for (ti, tj) in tiles:
        e0, n0 = A0[0] + T * ti, A0[1] + T * tj; name = f'link-{ti}-{tj}'; d = f'{OUT}/{name}'
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d + '/meshes', exist_ok=True)
        tmp = f'{os.path.dirname(OUT)}/cache/{name}'; os.makedirs(tmp, exist_ok=True)
        PR.main(e0 + T // 2, n0 + T // 2, T, tmp)
        dtm = DT0[(ti, tj)]
        jj, ii = np.meshgrid(np.arange(T), np.arange(T)); X = e0 + jj + .5; Y = n0 + T - (ii + .5)
        pts = np.stack([X.ravel(), Y.ravel()], 1)
        dA, kA = tree_all.query(pts); dA = dA.reshape(T, T); zA = RA[kA, 2].reshape(T, T); hA = half[kA].reshape(T, T); sA = slope[kA].reshape(T, T)
        cut = zA + np.maximum(0, dA - hA) / sA
        H = np.where(cut < dtm, cut, dtm)                                   # cuttings and the formation
        dF, kF = tree_fill.query(pts); dF = dF.reshape(T, T); zF = Rf[kF, 2].reshape(T, T); hF = hf[kF].reshape(T, T); sF = sf[kF].reshape(T, T)
        fill = zF - np.maximum(0, dF - hF) / sF
        H = np.where(fill > H, np.maximum(fill, H), H)                       # embankments (not under the spans)
        H = np.where((dA <= hA) & (dF > 1e8), H, H)
        inb = dF <= 4.5                                                          # cells inside the formation (outside the viaduct and navigation spans)
        FLAT.append(float(np.abs(H - zF)[inb].max()) if inb.any() else 0.0)
        H.astype('<f4').tofile(d + '/terrain.r32'); ORIG[(ti, tj)].astype('<f4').tofile(d + '/terrain_lidar.r32')
        gy, gx = np.gradient(H); Image.fromarray(np.clip(128 + 160 * (gx * -.7 + gy * .7), 0, 255).astype('uint8')).resize((512, 512)).save(d + '/hillshade.png')
        shutil.copy(tmp + '/texture_1024.png', d + '/texture_1024.png')
        DT.ground_texture(H, e0, n0, [R[:, :2]] + [e[:, :2] for _, e in EX], None, size=1024, water_below=.9, seed=ti * 31 + tj).save(d + '/ground_1024.png')
        # centreline in tile coordinates
        sel = (R[:, 0] > e0 - 5) & (R[:, 0] < e0 + T + 5) & (R[:, 1] > n0 - 5) & (R[:, 1] < n0 + T + 5)
        cl_extra = {nm_: [[round(p[0] - e0, 2), round(p[1] - n0, 2), round(p[2], 2)] for p in e[::5] if e0 - 5 < p[0] < e0 + T + 5 and n0 - 5 < p[1] < n0 + T + 5] for nm_, e in EX}
        json.dump({'origin_bng': [e0, n0], 'size_m': T, 'note': 'x east, y north from the SW corner; z = rail level, metres OD (add 21 for the grid)', 'points': [[round(p[0] - e0, 2), round(p[1] - n0, 2), round(p[2], 2)] for p in R[sel][::5]], 'other_lines': cl_extra, 'track_spacing_m': TRACK_SP}, open(d + '/centreline.json', 'w'))
        json.dump({'origin_bng': [e0, n0], 'size_m': T, 'features': []}, open(d + '/footprints.json', 'w'))
        # track for this tile, one mesh per line: ballast, sleepers and rails. Double track throughout the network (survey; two rail pairs measured on the map)
        track_meshes = []
        for lname, Lx in [('Maldon West to Maldon East (main route)', R)] + list(EX):
            idx = np.where((Lx[:, 0] > e0 - 3) & (Lx[:, 0] < e0 + T + 3) & (Lx[:, 1] > n0 - 3) & (Lx[:, 1] < n0 + T + 3))[0]
            if len(idx) <= 3:
                continue
            tm = S.Mesh('track')
            for run in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1):
                if len(run) >= 4:
                    DT.add_track(tm, Lx[run] - [e0, n0, 0], offsets=(-TRACK_SP / 2, TRACK_SP / 2) if LINK_DOUBLE else (0.0,))
            if tm.count():
                track_meshes.append((lname, tm))
        track_tris = sum(t.count() for _, t in track_meshes)
        infra = []
        def emit(r_id, typ, name, mesh_obj, conf, notes, era, parent, cx, cy, z0):
            infra.append({'id': r_id, 'type': typ, 'name': name, 'pos': [round(cx, 2), round(cy, 2), round(z0 + Z, 2)], 'heading_deg': 0, 'mesh': f'meshes/{r_id.lower()}.dae', 'status': 'traced', 'era': era,
                          'sources': ['OS 25-inch map 1890s (NLS), traced', 'EA LIDAR rail-bed profile'], 'confidence': conf, 'parent': parent, 'bbox_m': [round(float(v), 1) for v in (mesh_obj.bbox()[1] - mesh_obj.bbox()[0])], 'tris': mesh_obj.count(), 'notes': notes, 'corrections': []})
        for lname, tm in track_meshes:
            lo, hi = tm.bbox(); cx, cy, z0 = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
            sh = S.Mesh('track'); sh.tris = {mt: [tuple((v[0] - cx, v[1] - cy, v[2] - z0) for v in tr) for tr in trs] for mt, trs in tm.tris.items()}
            counter[0] += 1; rid = 'LK-%04d' % counter[0]; sh.dae(f'{d}/meshes/{rid.lower()}.dae', centre=False)
            emit(rid, 'track', f'Track and ballast: {lname}, tile {ti},{tj}', sh, 'alignment traced from the 1890s 25-inch map (about 2-4 m); heights from the LIDAR-fitted profile',
                 'Double track (two rail pairs measured on the map, 3.4 m apart); rails 1435 mm, ballast 4.4 m. Points and crossovers at the junctions are not modelled: where lines merge the meshes overlap.', '1889-1964', None, cx, cy, z0)
        for r in recs:
            cE, cN = r['at']
            if e0 <= cE < e0 + T and n0 <= cN < n0 + T:
                mm = r['mesh']; lo, hi = mm.bbox(); cx, cy, z0 = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
                sh = S.Mesh('s'); sh.tris = {mt: [tuple((v[0] - cx, v[1] - cy, v[2] - z0) for v in tr) for tr in trs] for mt, trs in mm.tris.items()}
                sh.dae(f"{d}/meshes/{r['id'].lower()}.dae", centre=False)
                emit(r['id'], r['type'], r['name'], sh, r['conf'], r['notes'], r['era'], r['parent'], cx - e0, cy - n0, z0)
        # structures were built in BNG coordinates, so convert pos (cx - e0, cy - n0) done above; track already in tile coordinates
        json.dump(infra, open(d + '/infra.json', 'w'), indent=1)
        open(d + '/README.txt', 'w').write(f"""Maldon West - Maldon East link, tile {ti},{tj}: BNG (EPSG:27700) SW corner E {e0} N {n0}, 256 m square. PRIVATE USE ONLY.
terrain.r32 = 256x256 float32 LE, row 0 = north, metres OD: today's LIDAR with the rail bed cut and filled back in along the old line (cuttings, embankments; not under the viaduct and navigation bridge spans). Add 21 for the grid.
ground_1024.png = eye-level ground (grass, earthy slopes, ballast bed along the line, water): use this for walking. texture_1024.png = the 1890s OS 25-inch map (NLS courtesy) warped to BNG, for reference. Route geometry: the 3D viewer's reading of the 1897 plan (+-25 m); rail heights follow the LIDAR profile. Meshes: Collada, metres, Z up, origin at base centre; pos in infra.json is region metres with Z = OD + 21.
Contains Environment Agency information (c) Environment Agency and/or database right, OGL v3.0.
""")
        print(name, len(infra), 'items', 'cut/fill range %.1f..%.1f m' % ((H - dtm).min(), (H - dtm).max()))
    # MANIFEST.json in route order: Maldon West tiles, then the link tiles by where the route first enters them
    import time
    def tile_of(p): return (int((p[0] - A0[0]) // T), int((p[1] - A0[1]) // T))
    order = []
    for p in R:
        t = tile_of(p)
        if t in tiles and t not in order:
            order.append(t)
    for t in tiles:
        if t not in order:
            order.append(t)
    now = time.strftime('%Y-%m-%dT%H:%M:%S')
    man = [{'tile': f'maldon-west-{n}', 'i': i, 'j': j, 'grid': [998 + i, 1000 + j], 'updated': now, 'note': 'Maldon West station, tunnel and yard; cutting dug out (terrain.r32); LIDAR in scene/ of opensim/maldon-west'} for n, (i, j) in (('sw', (0, 0)), ('se', (1, 0)), ('nw', (0, 1)), ('ne', (1, 1)))]
    man += [{'tile': f'link-{i}-{j}', 'i': i, 'j': j, 'grid': [998 + i, 1000 + j], 'updated': now, 'note': 'route order from Maldon West to Maldon East' + ('; contains the Maldon East station' if (i, j) == (5, 5) else '')} for (i, j) in order]
    json.dump(man, open(OUT + '/MANIFEST.json', 'w'), indent=1)
    print('route order', order)
    print('formation flatness: max deviation of the terrain from the rail level across the bed, over all tiles: %.3f m' % max(FLAT))


if __name__ == '__main__':
    main()
