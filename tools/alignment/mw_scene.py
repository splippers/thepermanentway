#!/usr/bin/env python3
"""Maldon West scene for the OpenSim/Second Life test world.

    python3 mw_scene.py PACK_DIR

PACK_DIR is a pack_region.py output for Maldon West (512 m square, SW corner E 583934 N 206024).
Writes into PACK_DIR/scene: terrain_carved.r32/.npy (the 1890s cutting dug back out of today's LIDAR),
hillshade_carved.png, Collada meshes (metres, Z up, absolute OD heights, positions in region
coordinates: x east, y north from the SW corner) and placements.json (bbox centre of each mesh, since
a mesh upload recentres on its bounding box).  Everything is built from data/alignments/mw_1890s_footprints.geojson
plus inferred heights; see docs/research/maldon_west_corrections.md for which dimensions are measured and which guessed.
"""
import json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw
import detail as DT
import mw_house
import route_profile as RP
LINK_F, YARD_F = RP.load()

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
D0 = 26.0                    # rail level at the station (m OD)
PT = D0 + .92                # platform top
ROAD = D0 + 7.8              # road level over the tunnel / booking office: read from the 1957 photograph (arch crown about 4.5 m above the rails, upper windows about 4 m higher); today's ground there is 34.5-36 m OD
ERA = os.environ.get('MW_ERA', '1889')
def RZ_N(N):
    """Rail level (m OD) at northing N: the yard profile south of the tunnel, 26.0 through the tunnel and station, then the link profile."""
    N = np.asarray(N, float)
    return np.where(N < OUTER_S, YARD_F(np.minimum(N, OUTER_S)), np.where(N <= 206520, D0, LINK_F(np.maximum(N - 206386, 0.0))))

PORTAL_S, PORTAL_N = 206331., 206386.
OUTER_S, OUTER_N = 206326., 206389.
LEDGE = D0 + float(os.environ.get('MW_LEDGE_UP', 6.6))             # floor of the companionway on the ledge above the north arch (Jon's ledge theory; level estimated from MW1957.jpg, about +-0.5 m)
TOWER_WEST = True
TOWER_IN = float(os.environ.get('MW_TOWER_IN', '0.0' if os.environ.get('MW_ERA') != '1910' else '0.0'))   # metres the tower is tucked back over the walkway end            # the brick tower stands at the WEST end of the corridor: read from maldon-west-25_o.jpg (camera on the west bank, bank bottom right, tower at the right); set False to mirror
BACK, OVER = float(os.environ.get('MW_BACK', 1.5)), float(os.environ.get('MW_OVER', 0.5))        # ledge: how far the upper wall is set back from the portal face, and how far the lip oversails it (both inferred)
LIPZ = LEDGE - 0.5           # underside of the boarded fascia that hangs under the walkway floor (photograph: about 1.1 m deep)
TUNNEL_HALF = 11.0           # half width of the tunnel structure / road deck   # outer faces of the tunnel structure (hatched strips on the 25-inch map)

MATS = {'gravel': (.66, .60, .48), 'redtile': (.46, .24, .18), 'roughcast': (.52, .44, .33), 'darkbrick': (.24, .19, .19), 'steel': (.7, .7, .72), 'foliage': (.25, .45, .2), 'flower_red': (.8, .15, .2), 'flower_white': (.94, .94, .92), 'flower_purple': (.6, .3, .68), 'hedge': (.14, .25, .08), 'whitepaint': (.92, .92, .89), 'cream': (.9, .84, .66), 'navy': (.1, .16, .32), 'bench': (.32, .22, .14), 'wire': (.15, .16, .15), 'nameboard_mw': (.1, .16, .32), 'nameboard_me': (.1, .16, .32), 'nameboard_wj': (.1, .16, .32), 'nameboard_lj': (.1, .16, .32), 'bluebrick': (.20, .24, .36), 'coat': (.22, .22, .24), 'skin': (.85, .66, .55), 'paint': (.36, .22, .14), 'loco': (.08, .08, .09), 'plaster': (.89, .85, .77), 'ballast': (.36, .34, .31), 'rail': (.18, .18, .19), 'iron': (.22, .24, .26), 'sleeper': (.27, .22, .17), 'grass': (.3, .4, .2), 'turf': (.2, .36, .12), 'brick': (.55, .26, .20), 'slate': (.33, .36, .42), 'concrete': (.56, .56, .53), 'timber': (.80, .77, .66), 'weathered': (.40, .39, .36),
        'glass': (.62, .72, .76), 'dglass': (.17, .20, .23), 'road': (.23, .24, .25), 'roadcap': (.205, .205, .215), 'stone': (.78, .75, .68), 'door': (.12, .10, .09), 'earth': (.35, .40, .25)}


# ---------------------------------------------------------------- geometry
class Mesh:
    def __init__(self, name):
        self.name = name; self.tris = {}          # material -> list of ((x,y,z)*3)

    def tri(self, mat, a, b, c):
        self.tris.setdefault(mat, []).append((tuple(map(float, a)), tuple(map(float, b)), tuple(map(float, c))))

    def quad(self, mat, a, b, c, d):
        self.tri(mat, a, b, c); self.tri(mat, a, c, d)

    def bbox(self):
        p = np.array([v[:3] for t in self.tris.values() for tr in t for v in tr])
        return p.min(0), p.max(0)

    def count(self):
        return sum(len(t) for t in self.tris.values())

    UVSCALE = {'redtile': 2.0, 'roughcast': 2.0, 'darkbrick': 2.0, 'brick': 2.0, 'slate': 2.0, 'timber': 2.0, 'weathered': 2.0, 'concrete': 2.0, 'stone': 2.0, 'ballast': 2.0, 'gravel': 2.0, 'road': 3.0, 'earth': 2.0, 'grass': 2.0, 'glass': 1.2, 'door': 1.2, 'sleeper': 1.0, 'rail': 1.0, 'iron': 2.0, 'plaster': 2.0, 'steel': 1.0, 'coat': 1.0, 'skin': 1.0, 'bluebrick': 2.0, 'nameboard_mw': 1.0, 'nameboard_me': 1.0, 'nameboard_wj': 1.0, 'nameboard_lj': 1.0, 'paint': 2.0, 'loco': 2.0}
    TEXDIR = '../../materials'

    def dae(self, path, centre=True):
        mats = [m for m in self.tris if self.tris[m]]
        lo, hi = self.bbox(); c = (lo + hi) / 2 if centre else np.zeros(3)
        e = ['<?xml version="1.0" encoding="utf-8"?>', '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
             '<asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>', '<library_images>']
        e += [f'<image id="{m}-img"><init_from>{self.TEXDIR}/{m}.png</init_from></image>' for m in mats]
        e.append('</library_images><library_effects>')
        for m in mats:
            tr = '<transparency><float>0.45</float></transparency>' if m == 'glass' else ('<transparency><float>0.85</float></transparency>' if m == 'dglass' else '')
            e.append(f'<effect id="{m}-fx"><profile_COMMON><newparam sid="s-{m}"><surface type="2D"><init_from>{m}-img</init_from></surface></newparam><newparam sid="m-{m}"><sampler2D><source>s-{m}</source></sampler2D></newparam>'
                     f'<technique sid="t"><phong><diffuse><texture texture="m-{m}" texcoord="UV"/></diffuse>{tr}</phong></technique></profile_COMMON></effect>')
        e.append('</library_effects><library_materials>')
        e += [f'<material id="{m}" name="{m}"><instance_effect url="#{m}-fx"/></material>' for m in mats]
        e.append(f'</library_materials><library_geometries><geometry id="g" name="{self.name}"><mesh>')
        pos, nor, uvs, tri_blocks = [], [], [], []
        for m in mats:
            idx = []; sc = self.UVSCALE.get(m, 2.0)
            for a, b, cc in self.tris[m]:
                A, B, C = (np.array(v[:3]) - c for v in (a, b, cc)); n = np.cross(B - A, C - A); ln = np.linalg.norm(n)
                n = n / ln if ln > 1e-12 else np.array([0, 0, 1.])
                for v, orig in zip((A, B, C), (a, b, cc)):
                    pos.append(v); nor.append(n)
                    if len(orig) == 5: uvs.append((orig[3], orig[4]))
                    elif m in ('slate', 'redtile') and .08 < abs(n[2]) < .9995:           # roof face: courses run along the eaves, v follows the slope
                        _d = np.array([0, 0, 1.]) - n[2] * n; _d /= np.linalg.norm(_d); _x = np.cross(n, _d)
                        uvs.append((float(v @ _x) / sc, float(v @ _d) / sc))
                    elif abs(n[2]) > .7: uvs.append((v[0] / sc, v[1] / sc))
                    elif abs(n[0]) > abs(n[1]): uvs.append((v[1] / sc, v[2] / sc))
                    else: uvs.append((v[0] / sc, v[2] / sc))
                    idx.append(len(pos) - 1)
            tri_blocks.append((m, idx))
        def src(sid, arr, stride, names):
            return (f'<source id="{sid}"><float_array id="{sid}a" count="{len(arr) * stride}">' + ' '.join(' '.join('%.4f' % x for x in v) for v in arr) + '</float_array>'
                    f'<technique_common><accessor source="#{sid}a" count="{len(arr)}" stride="{stride}">' + ''.join(f'<param name="{n_}" type="float"/>' for n_ in names) + '</accessor></technique_common></source>')
        e.append(src('p', pos, 3, 'XYZ')); e.append(src('n', nor, 3, 'XYZ')); e.append(src('t', uvs, 2, 'ST'))
        e.append('<vertices id="v"><input semantic="POSITION" source="#p"/></vertices>')
        for m, idx in tri_blocks:
            e.append(f'<triangles material="{m}" count="{len(idx) // 3}"><input semantic="VERTEX" source="#v" offset="0"/><input semantic="NORMAL" source="#n" offset="0"/><input semantic="TEXCOORD" source="#t" offset="0" set="0"/><p>' +
                     ' '.join(str(i) for i in idx) + '</p></triangles>')
        e.append('</mesh></geometry></library_geometries><library_visual_scenes><visual_scene id="s"><node id="n0" name="' + self.name + '"><instance_geometry url="#g"><bind_material><technique_common>')
        e += [f'<instance_material symbol="{m}" target="#{m}"><bind_vertex_input semantic="UV" input_semantic="TEXCOORD" input_set="0"/></instance_material>' for m in mats]
        e.append('</technique_common></bind_material></instance_geometry></node></visual_scene></library_visual_scenes><scene><instance_visual_scene url="#s"/></scene></COLLADA>')
        open(path, 'w').write('\n'.join(e))
        return [float(v) for v in c], [float(v) for v in (hi - lo)]


def signal_box(m, fr, L=6.0, W=3.8, z0=0.0, board='nameboard_mw', front=+1):
    """A Great Eastern style signal box after the Maldon East photograph: brick base with three windows, a timber cabin glazed on the front
    under a deep-eaved slate roof, chimney, a nameboard on the gable and an external stair with a handrail. `front` = side (w sign) facing the line."""
    fr.L, fr.W = L + .5, W + .5
    box(m, 'brick', fr, -L / 2 - .05, L / 2 + .05, -W / 2 - .05, W / 2 + .05, z0 - 2.0, z0 + .05)                        # footing: carried down so the box does not hover over a slope
    box(m, 'brick', fr, -L / 2, L / 2, -W / 2, W / 2, z0, z0 + 2.5)
    box(m, 'stone', fr, -L / 2 - .05, L / 2 + .05, -W / 2 - .05, W / 2 + .05, z0 + 2.45, z0 + 2.55)                       # string course under the cabin
    for u_ in (-1.7, 0.0, 1.7):                                                                                           # base windows, front
        lo, hi = sorted((front * W / 2, front * (W / 2 + .05)))
        box(m, 'glass', fr, u_ - .4, u_ + .4, lo, hi, z0 + .8, z0 + 1.9)
    lo, hi = sorted((-front * W / 2, -front * (W / 2 + .05)))
    box(m, 'door', fr, -.5 + L / 2 - 1.2, .5 + L / 2 - 1.2, lo, hi, z0, z0 + 2.1)                                           # door at the back
    cz0, cz1 = z0 + 2.55, z0 + 4.75
    box(m, 'cream', fr, -L / 2 - .2, L / 2 + .2, -W / 2 - .2, W / 2 + .2, cz0, cz0 + 1.0)                                  # painted boarding round the cabin
    fl, fh = sorted((front * (W / 2 + .2), front * (W / 2 + .26)))
    box(m, 'glass', fr, -L / 2 + .1, L / 2 - .1, fl, fh, cz0 + 1.0, cz1 - .05)                                              # glazed front
    nm = int((L - .2) / .75)
    for k in range(nm + 1):
        u_ = -L / 2 + .1 + k * (L - .2) / nm
        box(m, 'whitepaint', fr, u_ - .03, u_ + .03, fl - .01, fh + .01, cz0 + 1.0, cz1)                                    # mullions
    # Jon: the box needs work. GER cabins were glazed on the front and both ends, boarded at the back; the stair end has the cabin door
    nw_ = 5
    for sd in (-1, 1):
        ue0, ue1 = sorted((sd * (L / 2 + .2), sd * (L / 2 + .27)))
        if sd == 1:                                                                                                       # stair end: boarded door on the stair side, glass beside it
            dlo, dhi = sorted((front * (W / 2 - 1.15), front * (W / 2 - .15)))
            box(m, 'door', fr, ue0, ue1, dlo, dhi, cz0 + .0, cz0 + 1.95)
            glo, ghi = sorted((-front * (W / 2 - .15), front * (W / 2 - 1.25)))
            box(m, 'glass', fr, ue0, ue1, glo, ghi, cz0 + 1.0, cz1 - .1)
        else:
            box(m, 'glass', fr, ue0, ue1, -W / 2 + .15, W / 2 - .15, cz0 + 1.0, cz1 - .1)
            for k_ in range(1, nw_):
                wv = -W / 2 + .15 + k_ * (W - .3) / nw_
                box(m, 'whitepaint', fr, ue0 - .01, ue1 + .01 * sd, wv - .03, wv + .03, cz0 + 1.0, cz1 - .05)
    bl, bh = sorted((-front * (W / 2 + .2), -front * (W / 2 + .26)))                                                      # back wall: two small windows in the boarding
    for u_ in (-L / 4, L / 4):
        box(m, 'glass', fr, u_ - .5, u_ + .5, bl, bh, cz0 + 1.2, cz1 - .5)
    for u_ in (-1.7, 0.0, 1.7):                                                                                           # stone sills and brick-arch heads to the base windows
        slo, shi = sorted((front * (W / 2 + .02), front * (W / 2 + .12)))
        box(m, 'stone', fr, u_ - .48, u_ + .48, slo, shi, z0 + .72, z0 + .8)
        box(m, 'stone', fr, u_ - .46, u_ + .46, slo, shi, z0 + 1.9, z0 + 2.0)
    gable(m, fr, cz1, 1.5, over=.45, end='cream')                                                                         # deep-eaved slate roof, ridge along the box; boarded gables (not brick)
    box(m, 'brick', fr, -L / 2 + .5, -L / 2 + 1.1, -W / 2 + .5, -W / 2 + 1.1, cz1, cz1 + 2.6)                              # chimney
    box(m, 'stone', fr, -L / 2 + .43, -L / 2 + 1.17, -W / 2 + .43, -W / 2 + 1.17, cz1 + 2.6, cz1 + 2.75)
    # nameboard on the gable end (explicit UVs 0..1)
    ue = fr.L / 2 + .35; zc = cz1 + .42                                                                                   # flush on the boarded gable
    for sd in (1,):
        a, b = fr.pt(ue + .03, -.8), fr.pt(ue + .03, .8)
        q = [(a[0], a[1], zc - .2, 0, 0), (b[0], b[1], zc - .2, 1, 0), (b[0], b[1], zc + .2, 1, 1), (a[0], a[1], zc + .2, 0, 1)]
        nrm = np.cross(np.array(q[1][:3]) - np.array(q[0][:3]), np.array(q[2][:3]) - np.array(q[0][:3]))
        if np.dot(nrm[:2], fr.d) < 0:
            q = [q[1][:3] + (0, 0), q[0][:3] + (1, 0), q[3][:3] + (1, 1), q[2][:3] + (0, 1)]
        m.quad(board, *q)
    # external stair up the end wall to the cabin door, with a handrail
    sw0, sw1 = sorted((front * (W / 2 + .05), front * (W / 2 + 1.0)))
    for k in range(10):
        box(m, 'timber', fr, L / 2 + .05, L / 2 + .05 + (10 - k) * .3, sw0, sw1, z0, z0 + .25 * (k + 1)) if False else None
    LAND0 = L / 2 + .05; LAND1 = LAND0 + .9                                                                              # landing against the cabin end, at the cabin door (Jon: the stair was reversed)
    for k in range(10):                                                                                                  # step k rises towards the cabin: the lowest step is furthest out
        u0_ = LAND1 + (9 - k) * .26
        box(m, 'timber', fr, u0_, u0_ + .26, sw0, sw1, z0 + k * .25, z0 + .25 * (k + 1))
    box(m, 'timber', fr, LAND0, LAND1, sw0, sw1, z0 + 2.5 - .08, z0 + 2.5)                                                # landing
    for k in range(0, 11, 2):
        u0_ = LAND1 + (9 - k) * .26 + .13
        box(m, 'whitepaint', fr, u0_ - .02, u0_ + .02, front * (W / 2 + .98) - .02, front * (W / 2 + .98) + .02, z0 + k * .25 + .2, z0 + k * .25 + 1.1)
    box(m, 'whitepaint', fr, LAND0, LAND1 + 9 * .26 + .26, front * (W / 2 + .98) - .025, front * (W / 2 + .98) + .025, z0 + 1.1, z0 + 1.15)


def area(p):
    return .5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


def earcut(poly):
    """Ear clipping for a simple polygon (list of (x,y)); returns index triples."""
    P = list(range(len(poly)))
    if area(poly) < 0:
        P.reverse()
    out = []
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    def inside(p, a, b, c): return cross(a, b, p) >= -1e-9 and cross(b, c, p) >= -1e-9 and cross(c, a, p) >= -1e-9
    guard = 0
    while len(P) > 3 and guard < 10000:
        guard += 1
        for k in range(len(P)):
            i0, i1, i2 = P[k - 1], P[k], P[(k + 1) % len(P)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if cross(a, b, c) <= 1e-9:
                continue
            if any(inside(poly[j], a, b, c) for j in P if j not in (i0, i1, i2)):
                continue
            out.append((i0, i1, i2)); P.pop(k); break
        else:
            P.pop(0)
    if len(P) == 3:
        out.append(tuple(P))
    return out


def prism(m, poly, z0, z1, wall, top=None, bottom=False):
    """Vertical extrusion of a footprint polygon."""
    poly = [tuple(p) for p in poly]
    if len(poly) > 2 and poly[0] == poly[-1]:
        poly = poly[:-1]
    if area(poly) < 0:
        poly.reverse()
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
            continue
        m.quad(wall, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1))
    for i, j, k in earcut(poly):
        if top:
            m.tri(top, (*poly[i], z1), (*poly[j], z1), (*poly[k], z1))
        if bottom:
            m.tri(wall, (*poly[i], z0), (*poly[k], z0), (*poly[j], z0))


class Obb:
    def __init__(self, poly):
        P = np.array(poly); c = P.mean(0); w, v = np.linalg.eigh(np.cov((P - c).T))
        d = v[:, 1]
        if d[1] < 0 or (abs(d[1]) < 1e-9 and d[0] < 0):
            d = -d
        self.d = d; self.n = np.array([-d[1], d[0]])
        u = (P - c) @ d; w_ = (P - c) @ self.n
        self.L = u.max() - u.min(); self.W = w_.max() - w_.min()
        self.c = c + d * (u.max() + u.min()) / 2 + self.n * (w_.max() + w_.min()) / 2

    def pt(self, u, w):
        return self.c + self.d * u + self.n * w


def gable(m, ob, z, rise, over=.25, roof='slate', end='brick'):
    """Closed gabled roof over an oriented box, ridge along the long axis."""
    L = ob.L / 2 + .35; W = ob.W / 2 + over
    def P(u, w, h): p = ob.pt(u, w); return (p[0], p[1], z + h)
    for s in (1, -1):
        q = (P(-L, s * W, 0), P(L, s * W, 0), P(L, 0, rise), P(-L, 0, rise)) if s > 0 else (P(L, s * W, 0), P(-L, s * W, 0), P(-L, 0, rise), P(L, 0, rise))
        m.quad(roof, *q); m.quad(roof, *q[::-1])                    # both faces: the renderers cull back faces and one slope used to vanish (Jon: "rubbish roofs")
    m.quad(roof, P(-L, -W, 0), P(-L, W, 0), P(L, W, 0), P(L, -W, 0))
    for t_ in ((P(-L, -W, 0), P(-L, 0, rise), P(-L, W, 0)), (P(L, W, 0), P(L, 0, rise), P(L, -W, 0))):
        m.tri(end, *t_); m.tri(end, *t_[::-1])
    for sg in (-1, 1):                                                # ridge capping: a thin tile line along the top
        rq = (P(-L, 0, rise), P(L, 0, rise), P(L, sg * .18, rise - .1), P(-L, sg * .18, rise - .1))
        m.quad('redtile', *rq); m.quad('redtile', *rq[::-1])


def sheared(m, mat, ob, u0, u1, w0, w1, zlow, zhigh, h0, h1, along='u'):
    """Box whose bottom and top follow a ramp: z = zlow + (zhigh-zlow)*(u-u_start)/(L) + h; u measured from the low end."""
    Lr = ob.L
    def z(u, h): return zlow + (zhigh - zlow) * u / Lr + h
    def V(u, w, h): p = ob.pt(u - Lr / 2, w); return (p[0], p[1], z(u, h))
    c = {(i, j, k): V((u0, u1)[i], (w0, w1)[j], (h0, h1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
    m.quad(mat, c[0, 0, 1], c[1, 0, 1], c[1, 1, 1], c[0, 1, 1]); m.quad(mat, c[0, 0, 0], c[0, 1, 0], c[1, 1, 0], c[1, 0, 0])
    m.quad(mat, c[0, 0, 0], c[1, 0, 0], c[1, 0, 1], c[0, 0, 1]); m.quad(mat, c[1, 1, 0], c[0, 1, 0], c[0, 1, 1], c[1, 1, 1])
    m.quad(mat, c[0, 1, 0], c[0, 0, 0], c[0, 0, 1], c[0, 1, 1]); m.quad(mat, c[1, 0, 0], c[1, 1, 0], c[1, 1, 1], c[1, 0, 1])


def box(m, mat, ob, u0, u1, w0, w1, z0, z1):
    def V(u, w, z): p = ob.pt(u, w); return (p[0], p[1], z)
    a, b, c, d = V(u0, w0, z0), V(u1, w0, z0), V(u1, w1, z0), V(u0, w1, z0)
    e, f, g, h = V(u0, w0, z1), V(u1, w0, z1), V(u1, w1, z1), V(u0, w1, z1)
    for q in ((e, f, g, h), (a, d, c, b), (a, b, f, e), (c, d, h, g), (d, a, e, h), (b, c, g, f)):
        m.quad(mat, *q)



class Frame:
    """Oriented frame with an explicit direction d (unit), centred on the bounding box of poly in that frame."""
    def __init__(self, poly, d):
        d = np.asarray(d, float); d = d / np.linalg.norm(d); P = np.array(poly, float)
        n = np.array([-d[1], d[0]]); u = P @ d; w = P @ n
        self.d, self.n = d, n; self.L = u.max() - u.min(); self.W = w.max() - w.min()
        self.c = d * (u.max() + u.min()) / 2 + n * (w.max() + w.min()) / 2
    def pt(self, u, w):
        return self.c + self.d * u + self.n * w


def rbox(m, mat, ob, u0, u1, w0, w1, z0, z1, h0, h1):
    """Prism over u0..u1 whose bottom (h0) and top (h1) follow a straight ramp from z0 at u0 to z1 at u1. u is measured from the stair's low end."""
    def V(u, w, h): p = ob.pt(u - ob.L / 2, w); return (p[0], p[1], z0 + (z1 - z0) * (u - u0) / (u1 - u0) + h)
    c = {(i, j, k): V((u0, u1)[i], (w0, w1)[j], (h0, h1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
    m.quad(mat, c[0, 0, 1], c[1, 0, 1], c[1, 1, 1], c[0, 1, 1]); m.quad(mat, c[0, 0, 0], c[0, 1, 0], c[1, 1, 0], c[1, 0, 0])
    m.quad(mat, c[0, 0, 0], c[1, 0, 0], c[1, 0, 1], c[0, 0, 1]); m.quad(mat, c[1, 1, 0], c[0, 1, 0], c[0, 1, 1], c[1, 1, 1])
    m.quad(mat, c[0, 1, 0], c[0, 0, 0], c[0, 0, 1], c[0, 1, 1]); m.quad(mat, c[1, 0, 0], c[1, 1, 0], c[1, 1, 1], c[1, 0, 1])


def loft(m, mat, ob, r0, r1):
    """Brick-like loft between two horizontal rectangles r=(u0,u1,w0,w1,z) in the stair frame (u from the stair's low end)."""
    def V(u, w, z): p = ob.pt(u - ob.L / 2, w); return (p[0], p[1], z)
    A = [V(r0[0], r0[2], r0[4]), V(r0[1], r0[2], r0[4]), V(r0[1], r0[3], r0[4]), V(r0[0], r0[3], r0[4])]
    B = [V(r1[0], r1[2], r1[4]), V(r1[1], r1[2], r1[4]), V(r1[1], r1[3], r1[4]), V(r1[0], r1[3], r1[4])]
    for i in range(4):
        j = (i + 1) % 4
        m.quad(mat, A[i], A[j], B[j], B[i]); m.quad(mat, A[j], A[i], B[i], B[j])
    m.quad(mat, *B); m.quad(mat, *A[::-1])


def covered_stair(sm, ob, low_z, high_z, ground, join=0):
    """The covered stairway of the pre-1938 photograph (maldon-west-25_o.jpg): three diagonal flights joined by two short level landings.
    Lower half weatherboarded, upper half a continuous band of tall glazed sashes with a mid-rail, a hopper ventilator at each landing, a
    glazed roof with long glazing bars that steps up at each landing, and a deep timber fascia. Under it: a brick foot with an arched opening,
    a brick pier at the first landing, a second arch under the middle flight, and a raking brick column carrying the second landing. The top flight
    is suspended from the corridor and tower on an iron girder with nothing under it (Jon). `ob` has u=0 at the platform end."""
    L = ob.L; h = ob.W / 2 - .1
    SK = ERA == '1953'                                       # MW-H10: in 1953 the stairs are a bare tread skeleton
    cuts = [0, .28, .36, .64, .72, 1.0]                      # flight, landing, flight, landing, flight (fractions of the run)
    kinds = ['f', 'l', 'f', 'l', 'f']
    rise = (high_z - low_z) / 3.0
    NST = max(3, int(round(rise / .18)))
    if os.environ.get('MW_STAIRDBG'): print('STAIR AUDIT riser %.4f m x %d per flight, top tread z %.3f = walkway floor %.3f, foot riser from %.3f' % (rise / NST, NST, high_z, LEDGE + .06, low_z))                      # Jon: even steps, no trip hazards: every flight has the same number of equal risers (and equal treads), and the top tread is flush with the walkway floor
    zs = [low_z, low_z + rise, low_z + rise, low_z + 2 * rise, low_z + 2 * rise, high_z]
    def fz(u):
        return float(np.interp(u, [c * L for c in cuts], zs))
    def V(u, w, z): p = ob.pt(u - L / 2, w); return (p[0], p[1], z)
    SILL, MID, WTOP = 1.1, 1.75, 2.45
    ROOF = WTOP + .06                                         # Jon 2026-12-19: the glazed roof sits ON the wall head rail (it used to float 0.1-0.6 m above the walls)
    lift = -.24                                               # roof and wall heads step up .12 m at each landing; the top flight is at the gangway roof level (pre-1938 photograph)
    for i, kd in enumerate(kinds):
        ua, ub = cuts[i] * L, cuts[i + 1] * L; za, zb = zs[i], zs[i + 1]
        slope = (zb - za) / max(ub - ua, 1e-6)
        lf = lift if kd == 'f' else lift + .12                                              # wall head and roof lift for this flight or landing
        if kd == 'l': lift = lf
        WT = WTOP + lf
        if SK:                                                                                 # c.1953 (MW-H10): bare skeleton: two stringers, loose treads, no boarding
            for _s in (-1, 1):
                _w0, _w1 = sorted((_s * h, _s * (h - .14))); rbox(sm, 'timber', ob, ua, ub, _w0, _w1, za, zb, -.36, 0.0)
        else:
            rbox(sm, 'timber', ob, ua, ub, -h, h, za, zb, -.28, 0.0)                              # floor and its boarded underside
        if kd == 'f' and zb - za > .3:                                                         # Jon: there must be steps on the stairs: risers and treads up the flight
            nst = NST; run_ = ub - ua
            for k_ in range(nst):
                s0_, s1_ = ua + run_ * k_ / nst, ua + run_ * (k_ + 1) / nst
                zt_ = za + (zb - za) * (k_ + 1) / nst
                box(sm, 'timber', ob, s0_ - L / 2, s1_ - L / 2, -h, h, (zt_ - .07) if SK else (zt_ - (zb - za) / nst - .06), zt_ - .004)      # SK: open risers
                box(sm, 'cream', ob, s0_ - L / 2 - .02, s1_ - L / 2, -h, h, zt_ - .03, zt_)       # Jon 2026-12-19: no trip hazards: the nosing is flush with the tread (it used to stand 5 mm proud)
        for s_ in (-1, 1):
            if SK:                                                                                 # handrail on posts only: the weatherboarded and glazed sides are gone
                _w0, _w1 = sorted((s_ * h, s_ * (h + .1)))
                for _k in range(max(2, int(round((ub - ua) / 1.0))) + 1):
                    _uu = ua + (ub - ua) * _k / max(2, int(round((ub - ua) / 1.0)))
                    rbox(sm, 'whitepaint', ob, max(ua, _uu - .04), min(ub, _uu + .04), _w0, _w1, za + slope * (max(ua, _uu - .04) - ua), za + slope * (min(ub, _uu + .04) - ua), 0.0, 1.0)
                rbox(sm, 'whitepaint', ob, ua, ub, _w0, _w1, za, zb, .96, 1.05)
                continue
            ub0, zb0 = ub, zb
            if i == 4 and s_ == join:                                                          # the walkway joins here: the inner wall of the top flight is open for its last 2.6 m
                ub = ub0 - 2.6; zb = za + slope * (ub - ua)
            w0, w1 = sorted((s_ * h, s_ * (h + .1)))
            rbox(sm, 'timber', ob, ua, ub, w0, w1, za, zb, -.28, SILL)                        # weatherboarded side down to the floor underside
            rbox(sm, 'dglass', ob, ua, ub, w0 + s_ * .02, w1 - s_ * .02, za, zb, SILL, WT)  # glazed band
            nmul = max(2, int(round((ub - ua) / .8)))
            for k in range(nmul + 1):                                                         # tall mullions every ~0.8 m (sashes)
                uu = ua + (ub - ua) * k / nmul
                rbox(sm, 'whitepaint', ob, uu - .03, uu + .03, w0 - .015, w1 + .015, za + slope * (uu - ua), za + slope * (uu - ua) + .06, SILL - .02, WT + .02) if False else \
                    rbox(sm, 'whitepaint', ob, max(ua, uu - .03), min(ub, uu + .03), w0 - .015, w1 + .015, za + slope * (max(ua, uu - .03) - ua), za + slope * (min(ub, uu + .03) - ua), SILL - .02, WT + .02)
            rbox(sm, 'whitepaint', ob, ua, ub, w0 - .015, w1 + .015, za, zb, MID - .03, MID + .03)    # mid-rail across the sashes
            rbox(sm, 'whitepaint', ob, ua, ub, w0 - .015, w1 + .015, za, zb, WT - .06, WT + .06)  # head rail
            rbox(sm, 'whitepaint', ob, ua, ub, w0 - .015, w1 + .015, za, zb, SILL - .05, SILL + .05)  # sill rail
            rbox(sm, 'timber', ob, ua, ub, w0 - .02, w1 + .02, za, zb, SILL - .38, SILL - .33)       # weatherboard lap (shadow line)
            if i == 4 and s_ == join:                                                          # the inner wall is open for the last 2.6 m: a deep timber header carries the roof edge across the gap, on a post at each end
                fz_ = lambda u_: za + slope * (u_ - ua)
                rbox(sm, 'timber', ob, ub, ub0, w0 - .03, w1 + .03, fz_(ub), fz_(ub0), WT - .18, WT + .06)
                for up_ in (ub - .06, ub0 - .1):
                    rbox(sm, 'timber', ob, up_, up_ + .1 if up_ < ub0 - .1 else ub0, w0 - .03, w1 + .03, fz_(up_), fz_(up_ + .1), 0.0, WT - .18)
            if i == 0 and kd == 'f' and s_ == -1:                                              # foot of the stair: a header across the entrance carries the roof between the two walls
                rbox(sm, 'timber', ob, 0, .14, -h - .12, h + .12, za, za + slope * .14, WT - .22, WT + .06)
            ub, zb = ub0, zb0
        # glazed roof, one lift higher at each landing; long glazing bars run down the slope
        if SK: continue                                                                        # c.1953 (MW-H10): the roof is gone, so no bars, fascia or risers (they used to run on into the corridor end)
        ex = .05; za_, zb_ = za - ex * slope, zb + ex * slope
        rbox(sm, 'glass', ob, ua - ex, ub + ex, -h - .22, h + .22, za_, zb_, ROOF + lf, ROOF + lf + .06)
        for wb in np.linspace(-h - .22, h + .22 - .05, 6):
            rbox(sm, 'whitepaint', ob, ua - ex, ub + ex, wb, wb + .05, za_, zb_, ROOF + lf + .06, ROOF + lf + .14)
        for s_ in (-1, 1):                                                                    # eaves fascia
            w0, w1 = sorted((s_ * (h + .22), s_ * (h + .3)))
            rbox(sm, 'timber', ob, ua - ex, ub + ex, w0, w1, za_, zb_, ROOF + lf - .12, ROOF + lf + .14)
        if kd == 'l':
            uc = (ua + ub) / 2
            for s_ in ((-1, 1) if (ERA in ('1889', '1910') or os.environ.get('MW_GANGWAY_OLD')) else ()):                  # hopper ventilator hanging open at the landing (Jon 2026-12-20: the unit is sealed, so none in the new layout; the 1920s photograph does show them hanging open)
                zl = za
                for dz in (0, 0):
                    sm.quad('glass', V(uc - .4, s_ * h, zl + 2.35), V(uc + .4, s_ * h, zl + 2.35), V(uc + .4, s_ * (h + .6), zl + 1.6), V(uc - .4, s_ * (h + .6), zl + 1.6))
                    sm.quad('glass', V(uc - .4, s_ * (h + .6), zl + 1.6), V(uc + .4, s_ * (h + .6), zl + 1.6), V(uc + .4, s_ * h, zl + 2.35), V(uc - .4, s_ * h, zl + 2.35))
                for ue in (uc - .4, uc + .4):                                                 # frame of the hopper
                    sm.quad('whitepaint', V(ue, s_ * h, zl + 2.35), V(ue + .03, s_ * h, zl + 2.35), V(ue + .03, s_ * (h + .6), zl + 1.6), V(ue, s_ * (h + .6), zl + 1.6))
                sm.quad('whitepaint', V(uc - .4, s_ * (h + .6), zl + 1.6), V(uc + .4, s_ * (h + .6), zl + 1.6), V(uc + .4, s_ * (h + .6), zl + 1.67), V(uc - .4, s_ * (h + .6), zl + 1.67))
            rbox(sm, 'glass', ob, ua - .03, ua + .03, -h - .2, h + .2, za, za, ROOF + lf - .12, ROOF + lf)     # riser at the step
    # ---- supports -------------------------------------------------------------------------------------------------------
    # top flight (u > .72 L): suspended. An iron girder runs under it from the landing into the corridor/tower, no brick below.
    for s_ in (-1, 1):
        w0, w1 = sorted((s_ * (h - .25), s_ * (h - .05)))
        rbox(sm, 'iron', ob, cuts[4] * L, L, w0, w1, zs[4], high_z, -.62, -.3)
    rbox(sm, 'iron', ob, cuts[4] * L, L, -h, h, zs[4], high_z, -.34, -.28)
    # lower flights: brick walling under the foot and middle flight, with arched openings, pier at the first landing
    NS = 56
    ropen = {0: (.14 * L, .1, 1.9), 2: (.45 * L, .08, 2.0)}                    # opening centre, half span fraction, spring height; per flight index
    def opening_top(u, g0, zf):
        for fi, (uc_, hs_, sp_) in ropen.items():
            half = hs_ * L * 1.15
            if abs(u - uc_) < half:
                zt = g0 + sp_ + math.sqrt(max(0.0, half * half - (u - uc_) ** 2)) * 0.9
                return min(zt, zf - .5)
        return None
    ring = []
    for k in range(NS):
        u0 = .72 * L * k / NS; u1 = .72 * L * (k + 1) / NS; um = (u0 + u1) / 2
        zf = fz(um) - .28
        g0 = ground(*ob.pt(um - L / 2, 0))
        if zf <= g0 + .1:
            continue
        zo = opening_top(um, g0, zf)
        if SK:                                                                     # 1953: open skeleton stair, no solid brick under the flights (it showed as a stepped chunk between the stringers); only a narrow pier under each stringer at the landings
            if cuts[1] * L <= um <= cuts[2] * L or cuts[3] * L <= um <= cuts[4] * L:
                for s_ in (-1, 1):
                    w0, w1 = sorted((s_ * (h - .25), s_ * (h + .1)))
                    box(sm, 'brick', ob, u0 - L / 2, u1 - L / 2, w0, w1, g0, zf)
            continue
        if zo is not None and zo > g0 + .6:
            box(sm, 'brick', ob, u0 - L / 2, u1 - L / 2, -h - .1, h + .1, zo, zf)
            for s_ in (-1, 1):                                                     # stone ring on both faces
                w0, w1 = sorted((s_ * (h + .09), s_ * (h + .14)))
                box(sm, 'stone', ob, u0 - L / 2, u1 - L / 2, w0, w1, zo - .02, min(zo + .22, zf))
        else:
            box(sm, 'brick', ob, u0 - L / 2, u1 - L / 2, -h - .1, h + .1, g0, zf)
    for s_ in (() if SK else (-1, 1)):                                              # stone string course along the top of the brickwork, both sides
        for k in range(NS):
            u0 = .72 * L * k / NS; u1 = .72 * L * (k + 1) / NS; zf = fz((u0 + u1) / 2) - .28
            g0 = ground(*ob.pt((u0 + u1) / 2 - L / 2, 0))
            if zf > g0 + .1:
                w0, w1 = sorted((s_ * (h + .1), s_ * (h + .16)))
                box(sm, 'stone', ob, u0 - L / 2, u1 - L / 2, w0, w1, zf - .16, zf)
    # the raking column: leans from a wide base under the middle flight up to the second landing
    ub0, ub1 = .53 * L, .62 * L; ut0, ut1 = .62 * L, .73 * L
    gb = ground(*ob.pt((ub0 + ub1) / 2 - L / 2, 0)); zt = zs[3] - .28
    loft(sm, 'brick', ob, (ub0, ub1, -h - .25, h + .25, gb - .5), (ut0, ut1, -h - .1, h + .1, zt))
    box(sm, 'stone', ob, ut0 - L / 2 - .05, ut1 - L / 2 + .05, -h - .16, h + .16, zt - .22, zt)                  # stone cap under the landing

# Yard sidings read by eye from the 1890s 25-inch map (yard_lines.py crop: 0.25 m/px, window x 215..345, y 315..20 region metres, v down).
# INFERRED: the map draws each track as a pair of thin lines among the cutting hachures, so counts and spacings are uncertain.
YARD_PX = {
    # at the tunnel mouth the map shows TWO sets of rails 3.3 m apart (centres at crop x 231 and 242): the east one curves away as the main line to Woodham Ferrers, the west one runs straight on as the yard siding (Jon, from the 1960s photograph and the map)
    'main': [(242, 56), (262, 150), (290, 260), (318, 380), (340, 500), (355, 620), (366, 760), (376, 900), (384, 1060), (388, 1180)],
    'siding_west': [(231, 56), (238, 200), (246, 330), (253, 480), (259, 640), (264, 800), (269, 1000), (276, 1180)],
    'shed_siding': [(240, 290), (216, 380), (197, 470), (185, 560), (184, 640), (188, 800), (190, 1000), (200, 1180)],
    'dock_spur': [(185, 560), (178, 600), (176, 640)],
}
def yard_tracks():
    out = {}
    for k, pl in YARD_PX.items():
        P = np.array([(215 + u * .25, 315 - v * .25) for u, v in pl])
        if P[-1][1] > 1:                                              # run off the south edge of the pack in the same direction
            d = P[-1] - P[-2]; d = d / abs(d[1]) if abs(d[1]) > 1e-6 else d
            P = np.vstack([P, P[-1] + d * (P[-1][1] + 1)])
        out[k] = P
    return out


class Fr:
    """Lightweight frame (centre + direction) with the same pt(u, w) interface as Obb, so box() can build on it."""
    def __init__(self, c, d):
        self.c = np.array(c, float); self.d = np.array(d, float) / np.linalg.norm(d); self.n = np.array([-self.d[1], self.d[0]])
    def pt(self, u, w):
        return self.c + self.d * u + self.n * w


def disc(m, mat, c3, along, up, r, n=16, face=+1):
    """A flat disc in the plane spanned by `along` (unit, horizontal) and vertical, facing +/- the horizontal normal."""
    cx, cy, cz = c3
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (cx + along[0] * r * math.cos(a0), cy + along[1] * r * math.cos(a0), cz + r * math.sin(a0))
        p1 = (cx + along[0] * r * math.cos(a1), cy + along[1] * r * math.cos(a1), cz + r * math.sin(a1))
        (m.tri(mat, c3, p0, p1) if face > 0 else m.tri(mat, c3, p1, p0))


# ---------------------------------------------------------------- data
def load():
    pack = sys.argv[1]
    meta = json.load(open(pack + '/footprints.json'))
    E0, N0 = meta['origin_bng']; size = meta['size_m']
    fp = {f['name']: f['poly'] for f in meta['features'] if f['source'] == 'OS25'}
    js = open(ROOT + '/maldon3d/mw_footprints.js').read()
    mwfp = json.loads(js[js.index('=') + 1:].strip().rstrip(';'))
    fp['house_e'] = [[e - E0, n - N0] for e, n in mw_house.OUTLINE]   # re-traced since the pack's footprints.json was cut
    if not os.environ.get('MW_WOBBLY_PLATFORMS'):
        straighten_platforms(fp, np.array(mwfp['axis']) - [E0, N0])
    butt_platforms_to_portal(fp, np.array(mwfp['axis']) - [E0, N0])
    return pack, E0, N0, size, fp, mwfp

def butt_platforms_to_portal(fp, ax):
    """Jon 2026-12-19 (MW1953.png): both platforms run right up to the tunnel portal face, their track-side faces straight to it. The traced west platform stopped about 10 m short
    (y 372, the portal face is at y 361-363 there) and the east platform's last traced vertices bend about 3 m away from the track. In both, the north end is carried on along the
    straightened track-side face to the portal face; the end cap is square to the track (along the face)."""
    ya = float(np.interp(365.0, ax[:, 1], ax[:, 1])); xa = float(np.interp(365.0, ax[:, 1], ax[:, 0]))
    dax = (ax[-1] - ax[0]); dax = dax / np.linalg.norm(dax); fd = np.array([dax[1], -dax[0]])        # unit vector along the portal face (square to the axis), east positive
    if fd[0] < 0: fd = -fd
    face = lambda x: ya + (x - xa) * fd[1] / fd[0]
    for k, n_ in (('west_platform', 30), ('east_platform', 31)):
        if k not in fp or len(fp[k]) != n_: continue
        P = [list(p) for p in fp[k]]
        ia = [i for i, p in enumerate(P) if p[1] < 374.0]
        if len(ia) != 2: continue
        west = k == 'west_platform'
        ib = min(ia, key=lambda i: P[i][0]) if west else max(ia, key=lambda i: P[i][0])           # back corner
        ifr = max(ia, key=lambda i: P[i][0]) if west else min(ia, key=lambda i: P[i][0])          # front (track-side) corner
        p1, p2 = np.array(P[(ifr + 1) % len(P)]), np.array(P[(ifr + 2) % len(P)])                  # the next two vertices run down the track-side face
        s = (p2[0] - p1[0]) / (p2[1] - p1[1])
        y = float(p1[1])
        for _ in range(30):
            x = p1[0] + (y - p1[1]) * s; y = face(x)
        F = np.array([x, y]); wdt = float(np.hypot(P[ifr][0] - P[ib][0], P[ifr][1] - P[ib][1]))
        B = F - fd * wdt if west else F + fd * wdt
        P[ifr] = [float(F[0]), float(F[1])]; P[ib] = [float(B[0]), float(B[1])]
        fp[k] = [tuple(p) for p in P]


PLAT_STRAIGHT = {}
# vertex layout of the traced outlines (OS25 pack): which vertices lie on the track-side face and which on the back edge (the rest is the wide section by the stairs)
_PLAT_FACE = {'west_platform': (range(17, 30), range(0, 10)), 'east_platform': (list(range(17, 31)) + [0], range(1, 17))}
def straighten_platforms(fp, ax, y0=372.0, ythin=408.0, y1=490.0):
    """Jon: the tracks were straight, so both platform faces must follow one straight track line. The traced outlines wobble by up to a metre; fit a straight
    line to the mid-line between the two faces (thin section), hold each face at its median distance from it, and keep the back edges at their local width."""
    if not all(k in fp and len(fp[k]) == (30 if k == 'west_platform' else 31) for k in _PLAT_FACE): return
    FY = {}
    for k, (face, back) in _PLAT_FACE.items():
        P = np.array(fp[k], float); f = np.array([(P[i][1], P[i][0]) for i in face]); FY[k] = f[np.argsort(f[:, 0])]
    ys = np.arange(ythin, y1, 2.0)
    fw = np.interp(ys, *FY['west_platform'].T); fe = np.interp(ys, *FY['east_platform'].T)
    b, a = np.polyfit(ys, (fw + fe) / 2, 1)
    if not os.environ.get('MW_PLAT_MIDLINE'):                                                                                      # Jon 2026-12-19: still a kink in the track. The traced platform mid-line sat 0.7-1.0 m west of the snapped bore axis, so the rails
        _s = (ax[:, 1] > 330) & (ax[:, 1] < 520)                                                                                   # blended from the axis (tunnel) to that line, and back again south of the platforms. Put the platforms on the one straight bore axis instead
        b, a = np.polyfit(ax[_s, 1], ax[_s, 0], 1)                                                                                 # (a 0.8 m move, inside the map's 1-2 m tolerance) so the track is a single straight line from the tunnel to the yard.
    Hw = float(np.median((a + b * ys) - fw)); He = float(np.median(fe - (a + b * ys))); Hw = He = (Hw + He) / 2        # equal clearance either side of the track
    PLAT_STRAIGHT.update({'a': a, 'b': b, 'Hw': Hw, 'He': He})
    for k, (face, back) in _PLAT_FACE.items():
        sgn = -1 if k == 'west_platform' else 1; H = Hw if sgn < 0 else He; P = np.array(fp[k], float); fy = FY[k]
        xf1 = lambda y: a + b * y + sgn * H
        wid = {i: abs(P[i][0] - float(np.interp(P[i][1], *fy.T))) for i in back if P[i][1] >= ythin}
        wmed = float(np.median(list(wid.values()))) if wid else 2.0
        Q = []
        for i, p in enumerate(P):
            y = p[1]; xf0 = float(np.interp(y, *fy.T))
            if y < y0 - 1: Q.append([p[0], y])
            elif i in face: Q.append([xf1(y), y])
            elif i in back and y >= ythin:
                w = wid[i]; w = wmed if abs(w - wmed) < 1.0 else w
                Q.append([xf1(y) + sgn * w, y])
            else: Q.append([p[0] + (xf1(y) - xf0), y])
        fp[k] = Q


SPITAL = {}
FORECOURT = []      # booking office forecourt polygon in pack metres, set by rich_office
# Jon 2026-12-20: centreline fixed, width varies with era (common sense, not measured): narrow macadam road in 1889/1910, widened for motor traffic after the war and again by 1973
ROAD_HALF = {'1910': 2.4, '1953': 2.9, '1957': 3.0, '1973': 3.4}.get(ERA, 2.4)
SPITAL_CTRL = [(66.0, 0.0), (68.8, 10.0), (88.7, 45.0), (110.0, 81.0), (136.0, 121.0), (153.2, 139.7), (170.7, 161.2), (193.2, 186.2), (205.6, 206.0), (222.0, 232.0), (236.3, 255.0), (254.0, 300.0), (273.8, 347.0), (291.0, 385.0), (296.8, 395.0), (307.0, 409.0), (318.0, 420.0), (336.5, 441.0), (349.0, 459.5), (373.8, 484.0), (400.0, 513.0)]   # re-read 2026-12-18 from the gridded 25-inch map as the MIDDLE of the road band between its outer boundary lines (the old points ran along the band's east edge, up to 9 m out near the tunnel); before that: south of the tunnel: read off the 1897 25-inch map (Essex survey Map 38) registered on the goods shed: the road runs straight SW to the Maldon Wick fork; the old DTM ridge is West Station Road
def spital_line():
    """Spital Road's centreline in pack metres, 1 m spacing, edge to edge. Between y 188 and the NE end it follows the old road ridge in the LIDAR and the
    traced 25-inch line; the stretch south of y 188 and north-east of (340, 457) is carried on in a straight line: INFERRED."""
    from scipy.interpolate import splprep, splev
    P = np.array(SPITAL_CTRL); tck, _ = splprep([P[:, 0], P[:, 1]], s=0, k=3)
    u = np.linspace(0, 1, 4000); x, y = splev(u, tck); L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    t = np.arange(0, L[-1], 1.0); return np.stack([np.interp(t, L, x), np.interp(t, L, y)], 1)


def carve(pack, E0, N0, size, mwfp):
    dtm = np.load(pack + '/dtm_1m.npy').astype('float64'); H = dtm.copy()
    ii, jj = np.mgrid[0:size, 0:size]
    EE = E0 + jj + .5; NN = N0 + size - (ii + .5)
    A = np.array(mwfp['edges']['cut_west_top']) - [E0, N0]; B = np.array(mwfp['edges']['cut_east_top']) - [E0, N0]
    B = np.vstack([B, [B[-1][0], OUTER_N - N0]])          # the traced edges run north to south: carry the east edge on to the tunnel's north face so the cutting meets the portal
    X = jj + .5; Y = size - (ii + .5)
    def dist(L):
        d = np.full(X.shape, 1e9)
        for k in range(len(L) - 1):
            a, b = L[k], L[k + 1]; ab = b - a; t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / (ab @ ab), 0, 1)
            d = np.minimum(d, np.hypot(X - a[0] - t * ab[0], Y - a[1] - t * ab[1]))
        return d
    poly = [tuple(p) for p in A] + [tuple(p) for p in B[::-1]]
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).polygon([(x, size - y) for x, y in poly], fill=255)
    inside = np.array(mask) > 0
    d = np.minimum(dist(A), dist(B[:-1]))
    rail = RZ_N(NN)
    v = rail + np.maximum(0, dtm - rail) * np.maximum(0, 1 - d / 24)
    H = np.where(inside & (v < dtm), v, dtm)
    _ax0 = np.array(mwfp['axis']) - [E0, N0]                                                          # Jon: sleepers sat buried - the ground was cut exactly to rail level, so it poked through them; the bed under the tracks is dropped 0.30 m so the sleepers sit on the ballast with the rails on top
    _lat = np.abs(X - np.interp(Y, _ax0[:, 1], _ax0[:, 0]))
    H = np.where(inside & (np.abs(H - rail) < .35), H - .30 * np.clip((8.0 - _lat) / 3.0, 0, 1), H)
    # tunnel zone: today's ground there is road and bypass fill (34-36 m); bring it to the road deck over the arch (ROAD),
    # shoulders rising back to the ground over 24 m either side
    ax = np.array(mwfp['axis']) - [E0, N0]
    def ap(n):
        return np.array([np.interp(n - N0, ax[:, 1], ax[:, 0]), n - N0])
    aS, aN = ap(OUTER_S), ap(OUTER_N); dh = (aN - aS) / np.linalg.norm(aN - aS); nh = np.array([-dh[1], dh[0]])
    l = (X - aS[0]) * dh[0] + (Y - aS[1]) * dh[1]; u = (X - aS[0]) * nh[0] + (Y - aS[1]) * nh[1]
    band = (l >= 0) & (l <= np.linalg.norm(aN - aS))
    vt = ROAD - .02 + np.maximum(0, dtm - ROAD) * np.clip((np.abs(u) - TUNNEL_HALF - 4.0) / 5.0, 0, 1)      # a level deck the width of the road, then a short earth shoulder (was a 24 m ramp that read as a roof)
    _H_nat = H.copy()
    H = np.where(band & (np.abs(u) <= TUNNEL_HALF), vt, np.where(band & (vt < H), vt, H))      # level deck over the whole tunnel width, raised where today's ground is lower as well as cut where higher
    H = np.where(band & (np.abs(u) <= TUNNEL_HALF) & (l < 48), np.maximum(_H_nat, vt), H)           # over the tunnel's south end the ground is filled up to the natural surface (a garden), not cut to a level plateau: no outline of the structure shows (Jon)
    # Spital Road as traced from the 1890s map (mw_house.SURFACES['road']): one level deck at ROAD; today's bypass fill beside it is cut back to
    # a short earth bank so the road does not sit in a trough or read as a roof
    from scipy import ndimage
    rp = [((e - E0), size - (n - N0)) for e, n in mw_house.SURFACES['road']]
    rm = Image.new('L', (size, size), 0); ImageDraw.Draw(rm).polygon(rp, fill=255); rmask = np.array(rm) > 0
    dr = ndimage.distance_transform_edt(~rmask)
    bank = ROAD + .3 + dr * 0.55
    H = np.where(rmask, ROAD - .02, np.where((dr < 14) & (bank < dtm) & (np.abs(u) > TUNNEL_HALF + 2), np.minimum(H, bank), H))
    notch = (l > np.linalg.norm(aN - aS) - BACK - .5) & (l <= np.linalg.norm(aN - aS) + OVER) & (np.abs(u) < TUNNEL_HALF)
    H = np.where(notch & (H > LEDGE - .5), LEDGE - .5, H)       # the road deck stops at the set-back wall, leaving the ledge open
    # the road deck used to end in a sheer face at the portal's north side: slope it away as an earth bank (1 in 1.6) beside the stairs
    Lt_ = np.linalg.norm(aN - aS); ext = (l > Lt_ - .5) & (l <= Lt_ + 22) & (np.abs(u) > 13.0)
    wing = np.minimum(np.minimum(vt, dtm), ROAD - np.maximum(0, l - Lt_) * 0.62)
    H = np.where(ext & (wing > H), wing, H)
    H = np.where(band & (np.abs(u) < 3.9) & (l >= 48), D0 - .25, H)          # a trench the width of the arch so the tunnel can be walked through (a heightmap cannot hold a hole)
    # yard formation: the line south of the tunnel sits in a shallow trench / on a low bank so the rails are visible
    from scipy.spatial import cKDTree
    ys = np.arange(0, OUTER_S - N0, 1.0); xs = np.interp(ys, ax[:, 1], ax[:, 0]); ypts = [np.stack([xs, ys], 1)]
    for pl in yard_tracks().values():
        sg = np.hypot(*np.diff(pl, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); t_ = np.arange(0, cc[-1], 1.0)
        ypts.append(np.stack([np.interp(t_, cc, pl[:, 0]), np.interp(t_, cc, pl[:, 1])], 1))
    dY, _ = cKDTree(np.concatenate(ypts)).query(np.stack([X.ravel(), Y.ravel()], 1)); dY = dY.reshape(X.shape)
    ry_ = RZ_N(NN) - .25; cutv = ry_ + np.maximum(0, dY - 3.6) / 2.0; fillv = ry_ - np.maximum(0, dY - 3.6) / 2.0
    H = np.where(cutv < H, cutv, H); H = np.where(fillv > H, fillv, H)
    # the yard trench and cut slopes above must not gouge Spital Road: the road is level over the whole tunnel length (walk-through trench excepted, it is capped by the deck mesh)
    over_t = rmask & (Y >= OUTER_S - N0 - .3) & (Y <= OUTER_N - N0 + .3)
    H = np.where(over_t & (np.abs(u) > 3.9), np.maximum(H, ROAD - .02), H)
    # Jon 2026-12-20: "bring the ground up to fully support the booking office and gangway": the ground behind the set-back wall is raised to road level (the office floor) and the strip
    # beside the gangway and tower to the ledge level, each with a 1 in 1.6 earth bank falling away from the edge; ground is only ever raised here, never cut. MW_NO_PAD=1 disables it.
    if not os.environ.get('MW_NO_PAD'):
        _pe, _pw = float(os.environ.get('MW_PAD_E', 16.0)), float(os.environ.get('MW_PAD_W', 16.0))         # extent east / west along the face from the arch centre (u is west-positive)
        def _padv(l0, l1, z, sl=0.62):
            dl = np.maximum(np.maximum(l0 - l, l - l1), 0); du = np.maximum(np.maximum(-_pe - u, u - _pw), 0)
            return z - np.hypot(dl, du) * sl
        _v1 = _padv(Lt_ - 16.0, Lt_ - BACK - .5, ROAD - .02)
        _v1 = np.where(l <= Lt_ - BACK - .5 + 1e-6, _v1, -1e9)
        _v2 = _padv(Lt_ - BACK - .5, Lt_ + .4, LEDGE - .3, float(os.environ.get('MW_PAD_SLOPE2', 1.4)))   # steeper beside the gangway and tower: maldon-west-25_o shows the tower's brick and arched foot standing clear of the bank
        _v2 = np.where((l <= Lt_ + .4) & (l > Lt_ - BACK - .5) & (np.abs(u) > TUNNEL_HALF), _v2, -1e9)
        H = np.maximum(H, np.maximum(_v1, _v2))
    # Spital Road runs level and unbroken the whole way: a continuous deck along its centreline, level over the tunnel zone (y 292-372), easing to the old
    # road ridge at no more than 1 in 25 either side, ground held to it for 5.4 m each side of the centreline (Jon: "level, and complete")
    from scipy.spatial import cKDTree as _KD
    cl = spital_line(); rr_ = size - 1 - np.clip(cl[:, 1].astype(int), 0, size - 1); cc_ = np.clip(cl[:, 0].astype(int), 0, size - 1)
    zs_ = ndimage.gaussian_filter1d(dtm[rr_, cc_], 12, mode='nearest')
    deckz = (cl[:, 1] >= 292) & (cl[:, 1] <= 372); dd_ = ndimage.distance_transform_edt(~deckz)
    zr_ = np.clip(zs_, ROAD - .02 - dd_ / 25.0, ROAD - .02 + dd_ / 25.0); zr_[deckz] = ROAD - .02
    SPITAL['cl'] = cl; SPITAL['z'] = zr_
    dK, iK = _KD(cl).query(np.stack([X.ravel(), Y.ravel()], 1)); dK = dK.reshape(X.shape); iK = iK.reshape(X.shape)
    roadcell = (dK < 5.4) & ~(band & (np.abs(u) < 3.95))
    H = np.where(roadcell, zr_[iK], H)
    # access road to West Station Yard (the goods shed): leaves Spital Road at about y 172 and runs down beside the yard to the shed's west door.
    # INFERRED line: the 25-inch map was not traced for it; it follows the slope edge between the old road and the yard trench.
    from scipy.interpolate import splprep as _spl, splev as _spv
    LP = np.array([(199.2, 203.0), (203.0, 196.5), (206.5, 189.0), (210.0, 177.0), (216.0, 162.5), (222.5, 150.5), (230.5, 141.0), (237.0, 133.5), (240.0, 123.0), (240.6, 108.0), (241.0, 97.0), (243.0, 90.5), (246.0, 87.5)])   # re-read 2026-12-14 from the warped 25-inch map (yard_lines.run crop x150-300 y60-230): leaves Spital Road's junction at y~186, runs down outside the embankment loop, round its foot at (235,132) and straight down the west side of the shed to its door   # West Station Road from the Maldon Wick fork, read off the 1897 map; ends at the goods shed's west door
    _tk, _ = _spl([LP[:, 0], LP[:, 1]], s=0, k=2); _x, _y = _spv(np.linspace(0, 1, 800), _tk)
    _L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(_x), np.diff(_y)))]); _t = np.arange(0, _L[-1], 1.0)
    lane_cl = np.stack([np.interp(_t, _L, _x), np.interp(_t, _L, _y)], 1)
    from scipy.ndimage import gaussian_filter1d as _g1
    lane_cl = np.stack([_g1(lane_cl[:, 0], 2.5, mode='nearest'), _g1(lane_cl[:, 1], 2.5, mode='nearest')], 1)     # smooth: no kinks to fold the flared mouth
    z_a = float(zr_[np.argmin(np.hypot(cl[:, 0] - lane_cl[0, 0], cl[:, 1] - lane_cl[0, 1]))])
    z_b = float(H[size - 1 - 88, 246]) + .15
    lane_z = z_a + (z_b - z_a) * np.linspace(0, 1, len(lane_cl)) ** 1.0
    SPITAL['lane'] = lane_cl; SPITAL['lane_z'] = lane_z
    dL, iL = _KD(lane_cl).query(np.stack([X.ravel(), Y.ravel()], 1)); dL = dL.reshape(X.shape); iL = iL.reshape(X.shape)
    _flr = 1 + 2.2 * np.clip(1 - np.arange(len(lane_cl)) / 22.0, 0, 1) ** 1.3                   # same flare as the laid lane (mouth about 13 m wide)
    lanecell = (dL < 3.4 * _flr[iL]) & ~roadcell
    H = np.where(lanecell, lane_z[iL], H)
    roadcell = roadcell | lanecell
    # hairpin spur: leaves the yard lane at about (231,143) and loops round the east side of the embankment up to the W.M yard (25-inch map, read 2026-12-18)
    SP = np.array([(231.0, 143.5), (237.0, 146.0), (243.5, 150.0), (247.5, 155.0), (248.5, 161.0), (247.8, 168.0), (248.6, 175.0), (249.5, 180.0)])
    _tk2, _ = _spl([SP[:, 0], SP[:, 1]], s=0, k=2); _x2, _y2 = _spv(np.linspace(0, 1, 400), _tk2)
    _L2 = np.concatenate([[0], np.cumsum(np.hypot(np.diff(_x2), np.diff(_y2)))]); _t2 = np.arange(0, _L2[-1], 1.0)
    spur_cl = np.stack([_g1(np.interp(_t2, _L2, _x2), 1.5, mode='nearest'), _g1(np.interp(_t2, _L2, _y2), 1.5, mode='nearest')], 1)
    _jz = float(lane_z[np.argmin(np.hypot(lane_cl[:, 0] - SP[0, 0], lane_cl[:, 1] - SP[0, 1]))])
    _ez = float(H[size - 1 - int(SP[-1, 1]), int(SP[-1, 0])]) + .15
    spur_z = _jz + (_ez - _jz) * np.linspace(0, 1, len(spur_cl))
    SPITAL['spur'] = spur_cl; SPITAL['spur_z'] = spur_z
    dS, iS = _KD(spur_cl).query(np.stack([X.ravel(), Y.ravel()], 1)); dS = dS.reshape(X.shape); iS = iS.reshape(X.shape)
    spurcell = (dS < 2.4) & ~roadcell
    H = np.where(spurcell, spur_z[iS], H)
    roadcell = roadcell | spurcell
    if os.environ.get('MW_DBG_LANE'):
        for q_ in ((201.5, 196.5), (203.5, 195.5), (205.5, 194.0), (209.0, 185.0)): print('LANEDBG', q_, 'H', round(float(H[int(size - 1 - q_[1]), int(q_[0])]), 2), 'road', bool(roadcell[int(size - 1 - q_[1]), int(q_[0])]), 'lane_z0', round(float(lane_z[0]), 2), 'row/col check', size)
    print('SPITAL max |dtm - deck| along line %.1f m; deck z %.1f..%.1f' % (np.max(np.abs(dtm[rr_, cc_] - zr_)), zr_.min(), zr_.max()))
    # no sheer steps anywhere: ground beside the road deck, the rail formation and the tunnel trench is limited to a 1-in-1.6 earth slope from them
    # (Jon, 2026-12-13: "fill in all glitchy gaps"). Structure edges keep their own walls; free ground is clipped into the envelope the structures allow.
    H = np.where(band & (np.abs(u) <= TUNNEL_HALF) & (l < 48), np.maximum(H, vt), H)               # re-assert the garden fill over the south end after the yard formation has had its say
    prot = rmask | roadcell | (band & (np.abs(u) < TUNNEL_HALF + .01)) | notch | (H <= RZ_N(NN) + .6)
    Rr, sl = 18, 0.62
    up = np.where(prot, H, np.inf); dn = np.where(prot, H, -np.inf)
    P_up = np.pad(up, Rr, constant_values=np.inf); P_dn = np.pad(dn, Rr, constant_values=-np.inf)
    env_up = np.full(H.shape, np.inf); env_dn = np.full(H.shape, -np.inf)
    for dy in range(-Rr, Rr + 1):
        for dx in range(-Rr, Rr + 1):
            dd = math.hypot(dx, dy)
            if dd > Rr: continue
            env_up = np.minimum(env_up, P_up[Rr + dy:Rr + dy + size, Rr + dx:Rr + dx + size] + sl * dd)
            env_dn = np.maximum(env_dn, P_dn[Rr + dy:Rr + dy + size, Rr + dx:Rr + dx + size] - sl * dd)
    H = np.where(prot, H, np.maximum(np.minimum(H, env_up), env_dn))
    return dtm, H, EE, NN


def rich_office(m, ob, poly, z_ground, z_wall, face=None, zlow=None, gfun=None):
    """Cottage-style booking office from the 1910 photograph: plinth, brick walls with windows, steep slate roof with deep eaves, two
    chimney stacks, a projecting entrance porch with a half-timbered gable, a timber bay window and notice boards.
    The porch is on the platform side (north), linking the two stairwells (Jon); the bay window and notice boards are on the road side."""
    if face is not None:
        ob = Frame(poly, face)                           # long edge parallel to the portal face, +u towards the east
    zlow = z_ground if zlow is None else min(zlow, z_ground)
    pass                                                  # Jon: the whole office sits on the ground (solid below the floor, a hollow shell above it, see below)
    if gfun is not None:                                  # skirts: on the road-side and flank edges the brickwork follows the real ground down (a dip never leaves it floating); the platform edge stays on the ledge over the arch
        _fr = -1 if ob.n[1] > 0 else 1
        _Lh, _Wh = ob.L / 2, ob.W / 2
        for (ua_, wa_), (ub_, wb_) in (((-_Lh, _fr * _Wh), (_Lh, _fr * _Wh)), ((-_Lh, -_fr * _Wh), (-_Lh, _fr * _Wh)), ((_Lh, -_fr * _Wh), (_Lh, _fr * _Wh))):
            _n = 10
            for k_ in range(_n):
                t0_, t1_ = k_ / _n, (k_ + 1) / _n
                p0_ = ob.pt(ua_ + (ub_ - ua_) * t0_, wa_ + (wb_ - wa_) * t0_); p1_ = ob.pt(ua_ + (ub_ - ua_) * t1_, wa_ + (wb_ - wa_) * t1_)
                zg_ = min(gfun(*p0_), gfun(*p1_)) - .4
                zg_ = max(zg_, zlow - 2.5)                      # never longer than 2.5 m: at the platform end the ground drops into the tunnel-face trench and the skirt became a wedge down to the track (Jon, 2026-12-18)
                if zg_ < zlow - .01:
                    m.quad('brick', (p0_[0], p0_[1], zg_), (p1_[0], p1_[1], zg_), (p1_[0], p1_[1], zlow), (p0_[0], p0_[1], zlow))
                    m.quad('brick', (p1_[0], p1_[1], zg_), (p0_[0], p0_[1], zg_), (p0_[0], p0_[1], zlow), (p1_[0], p1_[1], zlow))
    front = -1 if ob.n[1] > 0 else 1                    # sign of w towards lower northings
    Lh, Wh = ob.L / 2, ob.W / 2
    # ---- hollow shell (Jon: walk up the stairs and through the booking office): floor at road level, 0.35 m walls, a doorway from the walkway (north wall, with six steps up
    # inside) and a doorway to the forecourt at the west end of the road front
    _t = .35; _zf0 = z_ground + .06; _zf1 = ROAD - .04; _lo, _hi = -Lh + .9, -Lh + 2.1; _sn = -front; _du = 1.1
    prism(m, poly, zlow, _zf0, 'brick')
    def _wb(sg, u0, u1, z0, z1, mat='brick'): box(m, mat, ob, u0, u1, *sorted((sg * Wh, sg * (Wh - _t))), z0, z1)
    _wb(_sn, -Lh, -_du, _zf0, z_wall); _wb(_sn, _du, Lh, _zf0, z_wall); _wb(_sn, -_du, _du, _zf0 + 2.45, z_wall)                      # north wall with the walkway doorway
    _wb(front, -Lh, _lo, _zf0, z_wall); _wb(front, _hi, Lh, _zf0, z_wall); _wb(front, _lo, _hi, _zf1 + 2.2, z_wall)                      # road wall with the forecourt doorway
    box(m, 'brick', ob, -Lh, -Lh + _t, -Wh, Wh, _zf0, z_wall); box(m, 'brick', ob, Lh - _t, Lh, -Wh, Wh, _zf0, z_wall)                  # flank walls
    _wi = Wh - _t                                                                                                                      # inner face (|w|)
    _ns2 = max(1, int(round((_zf1 - _zf0) / .2)))
    for _i in range(_ns2):                                                                                                             # steps up from the gangway into the office (one or two now the gangway floor is near road level)
        _d0, _d1 = _i * .27, (_i + 1) * .27
        box(m, 'timber', ob, -_du, _du, *sorted((_sn * (_wi - _d0), _sn * (_wi - _d1))), _zf0, _zf0 + (_zf1 - _zf0) * (_i + 1) / _ns2)
    _dS = .27 * _ns2 + .1
    box(m, 'timber', ob, -Lh + _t, -_du, -_wi, _wi, _zf0, _zf1); box(m, 'timber', ob, _du, Lh - _t, -_wi, _wi, _zf0, _zf1)            # floor either side of the steps
    box(m, 'timber', ob, -_du, _du, *sorted((_sn * (_wi - _dS), front * _wi)), _zf0, _zf1)                                             # and beyond them
    # plinth: stone course round the base, a little proud of the wall
    lo4, hi4 = sorted((front * Wh, front * (Wh + .16)))      # road side only: the platform side is the plain upper wall above the ledge
    box(m, 'stone', ob, -Lh - .08, _lo - .1, lo4, hi4, z_wall - 2.9, z_wall - 2.4); box(m, 'stone', ob, _hi + .1, Lh + .08, lo4, hi4, z_wall - 2.9, z_wall - 2.4)     # plinth stops at the doorway
    _gz = min(gfun(*ob.pt((_lo + _hi) / 2, front * (Wh + .9))), z_wall - 2.9) - .3 if gfun is not None else z_wall - 3.2                                           # Jon: every doorway reaches the ground
    box(m, 'stone', ob, _lo - .1, _hi + .1, *sorted((front * (Wh + .02), front * (Wh + .9))), _gz, z_wall - 2.9 + .02)                                              # threshold step from the ground up to the sill
    box(m, 'stone', ob, _lo, _hi, *sorted((front * Wh, front * (Wh - _t))), _zf0, _zf1)                                                                          # sill through the wall
    _dw0, _dw1 = -Lh + .9, -Lh + 2.1                                                                    # small doorway in the shadow at the west (left) end of the road front (1910 photograph)
    for _ju in (_dw0 - .1, _dw1):                                                                        # open doorway: jambs and a lintel board, no door leaf (Jon: walk through)
        box(m, 'timber', ob, _ju, _ju + .1, *sorted((front * (Wh + .02), front * (Wh + .1))), z_wall - 2.9, z_wall - .75)
    box(m, 'timber', ob, _dw0 - .1, _dw1 + .1, *sorted((front * (Wh + .02), front * (Wh + .1))), z_wall - 2.9 + 2.2, z_wall - .75)
    # slate roof as in the pre-1938 photograph: ridge parallel to the corridor, moderate pitch, small eaves, hipped at the east end, gable wall abutting the tower at the west end, one plain tall stack near the east end
    def _skipwin(p0, p1, zb, zt, mat):                                                                       # Jon: no window may overlap the road-front doorway
        if mat == 'door':                                                                                    # no side door where the ground falls away into the cutting: its steps became a 15 m wedge down to the track (Jon, 2026-12-18)
            if gfun is None: return False
            _mid = (np.array(p0) + np.array(p1)) / 2; _dv = np.array(p1) - np.array(p0); _dv = _dv / (np.linalg.norm(_dv) + 1e-9); _nn = np.array([-_dv[1], _dv[0]])
            return min(gfun(*(_mid + _nn * 1.5)), gfun(*(_mid - _nn * 1.5))) < z_wall - 2.6 - 2.5
        for pp in (p0, (p0 + p1) / 2, p1):
            q_ = np.array(pp) - np.array(ob.c); uu_ = float(q_ @ np.array(ob.d)); ww_ = float(q_ @ np.array(ob.n))
            if _lo - .5 <= uu_ <= _hi + .5 and abs(ww_ * front) > Wh - .5 and ww_ * front > 0: return True
        return False
    _dpl = DT.facade(m, poly, z_wall - 2.6, z_wall, floors=1, win=(1.2, 1.5), sill=.9, skip=_skipwin)
    for _pc, _pn, _pz in _dpl:                                                                                # Jon: the side door must not float - a stone landing and steps run down to the real ground, with a stone cheek either side
        _t2 = np.array([-_pn[1], _pn[0]])
        _gg = [gfun(*(_pc + _pn * _dd + _t2 * _ss)) for _dd in (.2, .9, 1.7, 2.5) for _ss in (-.9, 0, .9)] if gfun is not None else [_pz - 3.0]
        _gz = min(_gg) - .4; _n = max(1, int(math.ceil((_pz - min(_gg)) / .22)))
        for _k in range(_n):                                                                                  # steps from the sill down towards the ground, each 0.45 m deeper
            _zt = _pz - .02 - _k * (_pz - min(_gg)) / _n
            _d0, _d1 = .0 + _k * .4, .4 + _k * .4
            pq = [_pc + _pn * _d0 + _t2 * -.9, _pc + _pn * _d1 + _t2 * -.9, _pc + _pn * _d1 + _t2 * .9, _pc + _pn * _d0 + _t2 * .9]
            prism(m, [tuple(q_) for q_ in pq], _gz, _zt, 'stone')
    ro = .25; U0, U1, W0, W1 = -Lh - ro, Lh + ro, -Wh - ro, Wh + ro
    rise = min(4.4, (Wh + ro) * .92)                                                                    # Jon 2026-12-19: steep roof in every era (ES-5649 and the pre-1938 platform photograph both show it; the old .52 pitch was far too flat)
    hipu = min(1.5, (Wh + ro) * .30) if ERA == '1910' else 0.0                                       # shorter hip, stack nearer the end: ES-5649 landmarks
    hip_east = TOWER_WEST
    Rr0, Rr1 = (U0, U1 - hipu) if hip_east else (U0 + hipu, U1)
    def RP(u, w, h): p_ = ob.pt(u, w); return (p_[0], p_[1], z_wall + h)
    for Wx in (W0, W1):
        q_ = (RP(U0, Wx, 0), RP(U1, Wx, 0), RP(Rr1, 0, rise), RP(Rr0, 0, rise))
        m.quad('slate', *q_); m.quad('slate', *q_[::-1])
    he_ = (RP(U1, W0, 0), RP(U1, W1, 0), RP(Rr1, 0, rise)) if hip_east else (RP(U0, W1, 0), RP(U0, W0, 0), RP(Rr0, 0, rise))
    m.tri('slate', *he_); m.tri('slate', *he_[::-1])
    def _gab(Ug, mat):                                                                              # gable end: sits ON the wall plane, its slanted edges touching the roof planes; the roof just overhangs it (no floating plate)
        hw = rise * ro / (Wh + ro); A, B, C, D, E_ = RP(Ug, -Wh, 0), RP(Ug, Wh, 0), RP(Ug, Wh, hw), RP(Ug, 0, rise), RP(Ug, -Wh, hw)
        for t_ in ((A, B, C), (A, C, E_), (E_, C, D)): m.tri(mat, *t_); m.tri(mat, *t_[::-1])
        for _Wx in (W0, W1):                                                                        # bargeboard along the rake of the verge
            _bq = (RP(Ug + (-ro if Ug < 0 else ro), _Wx, 0), RP(Ug + (-ro if Ug < 0 else ro), 0, rise), RP(Ug + (-ro if Ug < 0 else ro), 0, rise - .2), RP(Ug + (-ro if Ug < 0 else ro), _Wx, -.2))
            m.quad('timber', *_bq); m.quad('timber', *_bq[::-1])
    if hip_east: _gab(-Lh, 'redtile')                                                               # west gable: tile-hung, dark in the photographs
    else: _gab(Lh, 'brick')
    if hipu == 0.0: _gab(Lh if hip_east else -Lh, 'brick' if hip_east else 'redtile')               # default era: gabled both ends
    sq_ = (RP(U0, W0, 0), RP(U1, W0, 0), RP(U1, W1, 0), RP(U0, W1, 0)); m.quad('slate', *sq_); m.quad('slate', *sq_[::-1])      # soffit seals the gap over the walls
    _off = -.85 if hipu else -.1                                                                         # ES-5649: the stack stands on the hip, not at the ridge end
    cu = (Rr1 + _off) if hip_east else (Rr0 - _off)   # Jon: looking north the stack is on the right (east) side, hard over at the end of the ridge (pre-1938 platform photograph and ES-5649)
    _cu_old = (Lh - 3.3) if hip_east else (3.3 - Lh)                                                                                # the one tall plain stack
    box(m, 'brick', ob, cu - .3, cu + .3, -.45, .45, z_wall + rise - 3.4, z_wall + rise + (1.9 if ERA == '1910' else 1.35))
    box(m, 'stone', ob, cu - .55, cu + .55, -.55, .55, z_wall + rise + (1.9 if ERA == '1910' else 1.35), z_wall + rise + (2.1 if ERA == '1910' else 1.55))
    # (no entrance porch: the platform side shows the plain upper wall above the ledge in the pre-1938 photograph)
    # bay window with mullions on the front wall, left of the porch, and a notice board on the right
    bu = Lh - (5.4 if ERA == '1910' else 3.0)                                                                                         # the gabled bay sits towards the hipped (east) end, as in the 1910 photograph
    box(m, 'timber', ob, bu - 1.4, bu + 1.4, front * (Wh) , front * (Wh + .7) if front > 0 else front * (Wh + .7), z_wall - 2.3, z_wall - .5) if False else None
    lo2, hi2 = (Wh, Wh + .7) if front > 0 else (-Wh - .7, -Wh)
    box(m, 'dglass', ob, bu - 1.4, bu + 1.4, lo2, hi2, z_wall - 2.3, z_wall - .6)
    box(m, 'timber', ob, bu - 1.4, bu + 1.4, lo2 - .02, hi2 + .02, z_wall - 1.18, z_wall - 1.1)          # transom across the window (1910 photograph: the upper lights are a separate row)
    for mu2 in (-.35, .35):
        box(m, 'timber', ob, bu + mu2 - .015, bu + mu2 + .015, lo2 - .01, hi2 + .01, z_wall - 2.3, z_wall - 1.18)   # sash bars in the centre pair
    for mu in (-.7, 0, .7):
        box(m, 'timber', ob, bu + mu - .04, bu + mu + .04, lo2 - .02, hi2 + .02, z_wall - 2.3, z_wall - .6)
    box(m, 'timber', ob, bu - 1.5, bu + 1.5, lo2 - .03, hi2 + .03, z_wall - 2.4, z_wall - 2.3)
    box(m, 'timber', ob, bu - 1.5, bu + 1.5, lo2 - .03, hi2 + .03, z_wall - .6, z_wall - .5)
    # projecting gabled bay on the road side (1910 photograph): brick cheeks, half-timbered gable with vertical studs, slate roof pitched like the main roof
    PW, PD = 2.8, 1.4                                                                                 # half-width: solved from ES-5649 landmarks (was 3.2 / 2.6, about 13% too wide)                                                                     # half-width, projection
    def PP(u, d, h): p_ = ob.pt(u, front * (Wh + d)); return (p_[0], p_[1], z_wall + h)
    ez, az = -.5, 2.2                                                                                  # gable apex 2.7 m over its eaves: ES-5649 landmarks showed 1.8 / 2.4 were too low                                                                     # eaves and apex heights of the bay relative to the main eaves
    for sd in (-1, 1):
        # cross-gable: a level ridge at height az runs back from the gable front until it meets the main roof slope; each bay slope is the plane through that ridge and its eave
        # line, trimmed by the valley where it meets the main slope (so the gable is joined to the roof, not floating in front of it)
        s_main = rise / (Wh + ro); x_star = az / s_main - ro; a0 = (az - s_main * ro) * PW / (az - ez)
        E1, E2 = PP(bu + sd * PW, PD, ez), PP(bu + sd * PW, 0, ez)
        V0, V1, R1 = PP(bu + sd * a0, 0, s_main * ro), PP(bu, -x_star, az), PP(bu, PD, az)
        for tri_ in ((E1, E2, V0), (E1, V0, V1), (E1, V1, R1)):
            m.tri('slate', *tri_); m.tri('slate', *tri_[::-1])
        ck = (PP(bu + sd * (PW - .1), 0, zlow - z_wall), PP(bu + sd * (PW - .1), PD - .1, zlow - z_wall), PP(bu + sd * (PW - .1), PD - .1, ez), PP(bu + sd * (PW - .1), 0, ez))
        m.quad('brick', *ck); m.quad('brick', *ck[::-1])                                  # brick cheek wall under each slope
    gt = (PP(bu - PW, PD, ez), PP(bu + PW, PD, ez), PP(bu, PD, az))
    m.tri('plaster', *gt); m.tri('plaster', *gt[::-1])    # gable infill
    for k_ in range(-4, 5):                                                              # vertical timber studs, with a rail across the foot
        uu = bu + k_ * PW / 4.6; hh = az - abs(uu - bu) * (az - ez) / PW
        box(m, 'paint', ob, uu - .04, uu + .04, *sorted((front * (Wh + PD - .02), front * (Wh + PD + .06))), z_wall + ez + .25, z_wall + hh - .12)
    box(m, 'paint', ob, bu - PW, bu + PW, *sorted((front * (Wh + PD - .02), front * (Wh + PD + .08))), z_wall + ez, z_wall + ez + .2)
    for sd in (-1, 1):                                                                   # bargeboards
        bq = (PP(bu + sd * PW, PD + .05, ez), PP(bu, PD + .05, az), PP(bu, PD + .05, az + .22), PP(bu + sd * PW, PD + .05, ez + .22))
        m.quad('paint', *bq); m.quad('paint', *bq[::-1])
    box(m, 'brick', ob, bu - PW + .1, bu + PW - .1, *sorted((front * (Wh), front * (Wh + PD))), zlow, z_wall - 2.4)     # solid brick base under the bay, down to the ground
    for _sd in (-1, 1):                                                                  # two timber posts carry the gable's front corners down to the base (it was hanging on nothing)
        box(m, 'paint', ob, bu + _sd * (PW - .06) - .09, bu + _sd * (PW - .06) + .09, *sorted((front * (Wh + PD - .2), front * (Wh + PD - .02))), z_wall - 1.9, z_wall + ez)
    box(m, 'brick', ob, bu - PW + .1, bu + PW - .1, *sorted((front * (Wh + PD - .1), front * (Wh + PD))), z_wall - 2.4, z_wall - 1.9)     # low brick apron under the bay window
    box(m, 'stone', ob, bu - PW + .05, bu + PW - .05, *sorted((front * (Wh + PD - .1), front * (Wh + PD + .06))), z_wall - 2.0, z_wall - 1.9)
    if os.environ.get('MW_DEBUG_PTS'):
        import json as _jj
        _pt = lambda u, d, h: [round(float(v), 3) for v in (*ob.pt(u, front * (Wh + d)), z_wall + h)]
        _jj.dump({'west_corner_base': _pt(-Lh, 0, -2.9), 'west_eaves_front': _pt(-Lh, 0, 0), 'west_ridge_end': _pt(-Lh, -Wh * 0 - Wh, 0), 'ridge_west_top': [round(float(v), 3) for v in (*ob.pt(U0 if False else -Lh, 0), z_wall + rise)],
                   'bay_apex': _pt(bu, PD, az), 'bay_left_eave': _pt(bu - PW, PD, ez), 'bay_right_eave': _pt(bu + PW, PD, ez), 'bay_left_base': _pt(bu - PW, PD, -2.9), 'bay_right_base': _pt(bu + PW, PD, -2.9),
                   'east_eaves_front': _pt(Lh, 0, 0), 'east_corner_base': _pt(Lh, 0, -2.9), 'chimney_top': [round(float(v), 3) for v in (*ob.pt(cu, 0), z_wall + rise + 1.6)]}, open(os.environ['MW_DEBUG_PTS'], 'w'))
    FORECOURT[:] = [tuple(ob.pt(-Lh - .5, front * Wh)), tuple(ob.pt(Lh + .5, front * Wh)), tuple(ob.pt(Lh + 2.0, front * (Wh + PD + 11.0))), tuple(ob.pt(-Lh - 2.0, front * (Wh + PD + 11.0)))]   # Jon 2026-12-19: a modest apron, not a wide fan (ES-5649)   # open gravel in front of the bay, as in the 1910 photograph, running out to Spital Road
    if gfun is not None:                                                                       # Jon: a gravel forecourt in front of the booking office, draped on the ground
        from shapely.geometry import LineString as _LS, Point as _Pt2
        _sl = _LS(spital_line()); _fq = [np.array(q_, float) for q_ in FORECOURT]; _N = 28
        def _fp(a_, b_): return (_fq[0] * (1 - a_) + _fq[1] * a_) * (1 - b_) + (_fq[3] * (1 - a_) + _fq[2] * a_) * b_
        for _i in range(_N):
            for _j in range(_N):
                _c = [_fp(_i / _N, _j / _N), _fp((_i + 1) / _N, _j / _N), _fp((_i + 1) / _N, (_j + 1) / _N), _fp(_i / _N, (_j + 1) / _N)]
                if _sl.distance(_Pt2(*np.mean(_c, 0))) < float(os.environ.get("MW_APRON_CLEAR", 2.4)): continue                         # leave Spital Road clear
                _v = [(c_[0], c_[1], gfun(c_[0], c_[1]) + .07) for c_ in _c]
                _fm = 'gravel' if os.environ.get('MW_FORECOURT_GRAVEL') else 'road'
                m.quad(_fm, *_v); m.quad(_fm, *_v[::-1])                                            # Jon 2026-12-20: the forecourt is the same surface as Spital Road (was 'gravel'); MW_FORECOURT_GRAVEL=1 restores it
    # ---- road front as in ES-5649 (1906/1910): notice boards, bracket lanterns, the west gable end ----
    def _fr(d0, d1): return sorted((front * (Wh + d0), front * (Wh + d1)))
    def poster(u, d, wd=.62, h0=-2.05, h1=-.95, big=False):
        box(m, 'paint', ob, u - wd / 2 - .04, u + wd / 2 + .04, *_fr(d, d + .045), z_wall + h0 - .04, z_wall + h1 + .04)
        box(m, 'whitepaint', ob, u - wd / 2, u + wd / 2, *_fr(d + .045, d + .06), z_wall + h0, z_wall + h1)
        if big: box(m, 'paint', ob, u - .02, u + .02, *_fr(d + .045, d + .065), z_wall + h0, z_wall + h1)
    for _pu in (-Lh + 2.7 + .35,):                                                            # between the doorway and the bay, as in the photograph
        if _pu + .3 < bu - PW: poster(_pu, 0.0)
    poster(bu - PW + .6, PD); poster(bu + PW - .6, PD)                                       # either side of the bay window
    poster(Lh - .6, 0.0, wd=.9, big=True)                                                    # two-panel board towards the east end
    def lantern(u, d, z):                                                                     # iron bracket and glazed lamp, hanging off the wall (photograph: west corner and right of the bay)
        box(m, 'iron', ob, u - .025, u + .025, *_fr(d, d + .5), z + .22, z + .26)
        box(m, 'iron', ob, u - .02, u + .02, *_fr(d, d + .04), z - .15, z + .26)
        box(m, 'iron', ob, u - .16, u + .16, *_fr(d + .34, d + .66), z + .30, z + .36)      # cap
        box(m, 'glass', ob, u - .12, u + .12, *_fr(d + .38, d + .62), z - .08, z + .30)
        box(m, 'iron', ob, u - .13, u + .13, *_fr(d + .37, d + .63), z - .12, z - .08)
    lantern(-Lh - .02, 0.0, z_wall - 1.45)                                                    # west corner
    lantern(bu + PW + .12, 0.0, z_wall - 1.55)                                                # right of the bay
    # west gable end (photograph): the upper gable is boarded and lighter than the brick, with a tall narrow window under the ridge, and a tall narrow window in the end wall below
    _wu = U0 if hip_east else U1
    for _k, _hh in ((0, (RP(_wu, 0, 0)[2] + rise * .5)),):
        pass
    _gw = -Lh - .02 if hip_east else Lh + .02
    gwin = (-Lh - .04, -Lh - .01)                                                           # the west end wall
    box(m, 'stone', ob, *gwin, -.34, .34, z_wall + rise * .30 - .06, z_wall + rise * .30 + .95)
    box(m, 'dglass', ob, gwin[0] + .005, gwin[1], -.25, .25, z_wall + rise * .30, z_wall + rise * .30 + .86)
    box(m, 'timber', ob, *gwin, -.015, .015, z_wall + rise * .30, z_wall + rise * .30 + .86)
    _wf = front * (Wh - 1.0)
    box(m, 'stone', ob, *gwin, *sorted((_wf - .26, _wf + .26)), z_wall - 2.1, z_wall - .45)
    box(m, 'dglass', ob, gwin[0] + .005, gwin[1], *sorted((_wf - .2, _wf + .2)), z_wall - 2.0, z_wall - .55)
    box(m, 'timber', ob, *gwin, *sorted((_wf - .012, _wf + .012)), z_wall - 2.0, z_wall - .55)
    # chimney stack stays tall and plain; a wall lantern beside the entrance
    box(m, 'iron', ob, bu - PW - .5, bu - PW - .4, *sorted((front * (Wh + .05), front * (Wh + .35))), z_wall - 1.2, z_wall - .7)
    nb = Lh * .55
    lo3, hi3 = (Wh, Wh + .05) if front > 0 else (-Wh - .05, -Wh)
    box(m, 'timber', ob, nb - .5, nb + .5, lo3, hi3, z_wall - 2.4, z_wall - 1.2)
    box(m, 'glass', ob, nb - .42, nb + .42, lo3 - .01, hi3 + .01, z_wall - 2.3, z_wall - 1.3)


def main():
    pack, E0, N0, size, fp, mwfp = load()
    out = pack + '/scene'; os.makedirs(out, exist_ok=True)
    dtm, H, EE, NN = carve(pack, E0, N0, size, mwfp)
    # booking-office forecourt: the 1910 photograph shows flat open gravel in front of the office at road level; blend the ground to ROAD over a polygon in front of it
    from scipy.ndimage import distance_transform_edt as _edt
    from matplotlib.path import Path as _Pth
    _fcp = _Pth([(238, 328), (262, 328), (268, 354), (240, 354)])
    _yy, _xx = np.mgrid[0:size, 0:size]; _in = _fcp.contains_points(np.c_[_xx.ravel() + .5, (size - 1 - _yy).ravel() + .5]).reshape(size, size)
    _w = np.clip(1 - _edt(~_in) / 7.0, 0, 1)
    H = np.where(_w > 0, H * (1 - _w) + (D0 + 7.7) * _w, H)
    _ed = os.environ.get('MW_EDITS')                                                       # god-mode terrain edits (edits.json from the Surface editor): per-cell height deltas in pack frame
    if _ed and os.path.exists(_ed):
        import json as _js
        _t = _js.load(open(_ed)).get('terrain', {})
        for _k, _dz in _t.items():
            _x, _y = (int(v) for v in _k.split(','))
            if 0 <= _x < size and 0 <= _y < size: H[size - 1 - _y, _x] += _dz
        print('god-mode terrain edits applied:', len(_t))
    np.save(out + '/terrain_carved.npy', H.astype('float32')); H.astype('<f4').tofile(out + '/terrain_carved.r32')
    diff = dtm - H
    gy, gx = np.gradient(H); sh = np.clip(128 + 8 * (gx * -.7 + gy * .7) * 20, 0, 255)
    Image.fromarray(sh.astype('uint8')).resize((1024, 1024), Image.BICUBIC).save(out + '/hillshade_carved.png')
    print('carved: max cut %.1f m, %.0f m3 removed' % (diff.max(), diff.clip(0).sum()))
    ground = lambda x, y: float(H[min(size - 1, max(0, int(size - y))), min(size - 1, max(0, int(x)))])
    ax = np.array(mwfp['axis']) - [E0, N0]
    def axis_at(n):
        for a, b in zip(ax[:-1], ax[1:]):
            if a[1] <= n - N0 <= b[1]:
                t = (n - N0 - a[1]) / (b[1] - a[1]); return a + t * (b - a)
        return ax[-1]
    # smooth the ground over and around the tunnel (Jon: it was gappy); feathered gaussian blend inside a box around the structure
    from scipy.ndimage import gaussian_filter as _gf
    _yy0, _xx0 = np.mgrid[0:size, 0:size]; _px0 = _xx0 + .5; _py0 = (size - 1 - _yy0) + .5
    _a0s, _a0n = axis_at(OUTER_S), axis_at(OUTER_N); _d0 = (_a0n - _a0s) / np.linalg.norm(_a0n - _a0s); _n0 = np.array([-_d0[1], _d0[0]]); _L0 = float(np.linalg.norm(_a0n - _a0s))
    _r0x, _r0y = _px0 - _a0s[0], _py0 - _a0s[1]; _u0 = np.abs(_r0x * _n0[0] + _r0y * _n0[1]); _s0 = _r0x * _d0[0] + _r0y * _d0[1]
    _wt = np.clip((20.0 - _u0) / 8.0, 0, 1) * np.clip((_s0 + 6.0) / 6.0, 0, 1) * np.clip((_L0 + 6.0 - _s0) / 6.0, 0, 1)
    H = H * (1 - _wt) + _gf(H, 2.2) * _wt
    _H0 = H.copy()
    # clear the arch: the heightmap banks poke through both portal mouths; hold a trough through each so the tunnel can be seen through (and flown through)
    _yy, _xx = np.mgrid[0:size, 0:size]; _px = _xx + .5; _py = (size - 1 - _yy) + .5
    _aSo_, _aNo_ = axis_at(OUTER_S), axis_at(OUTER_N); _dd = (_aNo_ - _aSo_) / np.linalg.norm(_aNo_ - _aSo_); _nn = np.array([-_dd[1], _dd[0]])
    for _ax, _sg in ((_aSo_, -1.0), (_aNo_, 1.0)):
        _rx, _ry = _px - _ax[0], _py - _ax[1]
        _u = np.abs(_rx * _nn[0] + _ry * _nn[1]); _wout = _sg * (_rx * _dd[0] + _ry * _dd[1])
        _lim = D0 - .15 + np.clip(_u - 8.6, 0, None) * 0.9                     # trough floor at rail level, widening banks beyond 4.4 m from the axis
        _msk = (_wout > -1.0) & (_wout < 40.0)
        _fade = np.clip((40.0 - _wout) / 10.0, 0, 1)                           # let the trough ease back into the real ground far out
        H = np.where(_msk, np.minimum(H, _lim * _fade + H * (1 - _fade)), H)
        _bore = (_u < 5.0) & (_wout > -75.0) & (_wout <= -1.0)                  # the bore itself, end to end, so the tunnel is open (the tunnel mesh carries the road and roof)
        H = np.where(_bore, np.minimum(H, D0 - .15), H)                       # terrain is the tunnel cover: leave it just over the vault crown (5.0 m) so there is a roof but no earth curtain
    ground = lambda x, y: float(_H0[min(size - 1, max(0, int(size - y))), min(size - 1, max(0, int(x)))])   # objects sit on the ORIGINAL ground, not the carved tunnel bore
    REC = {}
    def M(key, typ, name, conf, notes, parent=None, era='1890s'):
        REC[key] = {'mesh': Mesh(key), 'type': typ, 'name': name, 'confidence': conf, 'notes': notes, 'parent': parent, 'era': era}
        return REC[key]['mesh']
    FOOT = 'Footprint traced from the 1890s OS 25-inch map (about 1-2 m); '
    # platforms: solid blocks from 2.4 m below the top (earth fill, concrete face)
    for n, nm, note in (('west_platform', 'Maldon West west platform', 'drawn thin on the map (about 2 m for 75-85 m), working width likely 3-4.5 m; see corrections doc item 5'),
                        ('east_platform', 'Maldon West east platform', '9 m at the road end then 4-5 m; the 1957 group photo supports the 9 m')):
        m = M(n, 'platform', nm, 'footprint measured; height inferred', FOOT + note + '; top at rail level +0.92 m.')
        prism(m, fp[n], PT - 2.4, PT, 'concrete', top='concrete', bottom=True)
    # canopies and their posts: a sloping slate lean-to along the platform's track-side edge, 3.0 m deep, its eaves 0.45 m back from the platform face so it never
    # overhangs the rails; the front edge is carried on posts every 4 m and the back edge rests on the platform building / back wall
    CAN_POSTS = {}
    def _xs(P_, y):
        xs_ = []
        for i_ in range(len(P_)):
            a_, b_ = P_[i_], P_[(i_ + 1) % len(P_)]
            if (a_[1] - y) * (b_[1] - y) < 0:
                xs_.append(a_[0] + (y - a_[1]) / (b_[1] - a_[1]) * (b_[0] - a_[0]))
        return sorted(xs_)
    CAN_D, CAN_SET = 3.0, .45
    for n, nm in (('west_canopy', 'Maldon West west platform canopy'), ('east_canopy', 'Maldon West east platform canopy')):
        m = M(n, 'canopy', nm, 'extent along the platform from the map; depth, height and post spacing inferred', FOOT + 'lean-to roof 3.0 m deep along the platform edge, eaves 3.55 m above the platform falling to the track side, posts every 4 m (guessed).')
        west = (n == 'west_canopy'); orig = fp[n]; plat = fp['west_platform' if west else 'east_platform']
        ys_ = [q[1] for q in orig]; y0_, y1_ = min(ys_), max(ys_); sgn = -1 if west else 1
        y1_ = min(y1_, y0_ + (28.0 if west else 63.0))                     # map: east building/canopy block ~63 m at the south end; west platform mostly open (Muse); west length is a guess                       # sgn: direction from the track face to the platform back
        rows = []
        for y_ in np.arange(y0_, y1_ + .01, 1.0):
            oc_, pc_ = _xs(orig, y_), _xs(plat, y_)
            if len(oc_) < 2 or not pc_: continue
            face = pc_[-1] if west else pc_[0]
            xf = face - CAN_SET if west else face + CAN_SET
            rows.append((y_, xf, xf + sgn * CAN_D))
        ZF, ZB = PT + 3.55, PT + 4.05
        for (ya, xfa, xba), (yb, xfb, xbb) in zip(rows[:-1], rows[1:]):
            q = [(xfa, ya, ZF), (xfb, yb, ZF), (xbb, yb, ZB), (xba, ya, ZB)]
            m.quad('slate', *q); m.quad('slate', *q[::-1])
            fq = [(xfa, ya, ZF - .12), (xfb, yb, ZF - .12), (xfb, yb, ZF), (xfa, ya, ZF)]
            m.quad('cream', *fq); m.quad('cream', *fq[::-1])                                                    # painted valance board on the track-side edge
            dg = [(xfa, ya, ZF - .12), (xfb, yb, ZF - .12), ((xfa + xfb) / 2, (ya + yb) / 2, ZF - .5)]          # dagger-board point (GER pattern, per Muse's brief; unverified here)
            m.tri('cream', *dg); m.tri('cream', *dg[::-1])
        strip = [(r[1], r[0]) for r in rows] + [(r[2], r[0]) for r in rows[::-1]]
        if len(strip) >= 4:
            prism(m, strip, PT - 2.4, PT - .006, 'concrete', top='concrete', bottom=True)                       # platform slab under the whole roof
            fp[n] = strip
        posts = []; dist = 2.0
        for (ya, xfa, xba), (yb, xfb, xbb) in zip(rows[:-1], rows[1:]):
            seg = math.hypot(xfb - xfa, yb - ya); t_ = 0.0
            while t_ < seg:
                if dist >= 4.0:
                    f_ = t_ / seg; px, py = xfa + (xfb - xfa) * f_, ya + (yb - ya) * f_
                    dist = 0.0; posts.append((px + sgn * .3, py))
                step = min(seg - t_, 4.0 - dist) if seg - t_ > 0 else 0
                if step <= 1e-6: break
                t_ += step; dist += step
        for px, py in posts:
            box(m, 'timber', Fr(np.array([px, py]), (0, 1)), -.09, .09, -.09, .09, PT, PT + ZF - PT - .02)
        CAN_POSTS[n] = [(px, py, np.array([sgn, 0.0])) for px, py in posts]
    # station buildings on the platforms
    for n, nm, wh, rise in (('east_building', 'Maldon West east platform building', 3.7, 1.5), ('west_building', 'Maldon West west platform building', 3.4, 1.3), ('east_annex', 'Maldon West east platform annex', 3.2, 1.2)):
        m = M(n, 'building', nm, 'footprint measured; height, roof and windows inferred', FOOT + 'plain gabled box, no windows or doors yet.')
        prism(m, fp[n], PT, PT + wh, 'brick'); gable(m, Obb(fp[n]), PT + wh, rise)
        if n in ('east_building', 'west_building') and ERA in ('1889', '1910'):
            # MW-H10 (1953): the ruined walls show the original fabric: a row of tall arched window bays on the track side, tall brick stacks, and (east) a dark retaining wall behind.
            # Stack positions and bay spacing are read by eye from that photograph and applied to the building as first built.
            _ob = Obb(fp[n]); _dl = (axis_at(OUTER_N) - axis_at(OUTER_S)); _dl = _dl / np.linalg.norm(_dl); _nl = np.array([-_dl[1], _dl[0]]); _aS0 = axis_at(OUTER_S)
            _side = 1 if abs(float((_ob.pt(0, _ob.W / 2) - _aS0) @ _nl)) < abs(float((_ob.pt(0, -_ob.W / 2) - _aS0) @ _nl)) else -1
            _uh, _wh = _ob.L / 2, _ob.W / 2
            _flip = 1 if float((_ob.pt(_uh, 0) - _ob.pt(-_uh, 0)) @ _dl) < 0 else -1
            _nb = max(3, int((2 * _uh) / 2.3)); _bw = (2 * _uh) / _nb; _fw0, _fw1 = sorted((_side * _wh, _side * _wh + _side * .06))
            for _i in range(_nb):
                _uc = -_uh + (_i + .5) * _bw
                box(m, 'glass', _ob, _uc - .7, _uc + .7, _fw0, _fw1, PT + .9, PT + 2.2)
                _c3 = _ob.pt(_uc, _side * _wh + _side * .06); disc(m, 'glass', (_c3[0], _c3[1], PT + 2.2), (_ob.d[0], _ob.d[1]), 1, .7, n=12, face=+1); disc(m, 'glass', (_c3[0], _c3[1], PT + 2.2), (_ob.d[0], _ob.d[1]), 1, .7, n=12, face=-1)
                box(m, 'stone', _ob, _uc - .8, _uc + .8, *sorted((_side * _wh, _side * _wh + _side * .1)), PT + .82, PT + .9)
            _sg = [_side * _wh - _side * .1, _side * _wh - _side * 1.1]; _s0, _s1 = sorted((-_side * _wh + _side * .1, -_side * _wh + _side * 1.1))
            for _du in (2.4, 5.2):                                   # MW-H12 (1953): both buildings carry two stacks, set back from the track-side wall near the portal end
                _uc = _uh - _du if _flip > 0 else -_uh + _du
                box(m, 'brick', _ob, _uc - .55, _uc + .55, _s0, _s1, PT, PT + wh + rise + .9); box(m, 'stone', _ob, _uc - .65, _uc + .65, _s0 - .1, _s1 + .1, PT + wh + rise + .9, PT + wh + rise + 1.1)
        else:
            DT.facade(m, fp[n], PT, PT + wh, floors=1)
    # booking office (road level), corridor over the bridge deck, tower, and the two stairs: one group
    _aSo, _aNo = axis_at(OUTER_S), axis_at(OUTER_N); _dho = (_aNo - _aSo) / np.linalg.norm(_aNo - _aSo); _nho = np.array([-_dho[1], _dho[0]])
    PHOTO_SHIFT = float(os.environ.get('MW_PHOTO_SHIFT', '0'))   # metres: slide the stairs, walkway, office and tower east along the portal face so the arch sits where it does in maldon-west-25_o.jpg (arch centre to tower is ~245 px = ~6 m there; the map footprints gave ~10.5 m)
    print('PHOTO_SHIFT', PHOTO_SHIFT)
    for n_ in ('stairs_west', 'stairs_east'):
        fp[n_] = [tuple(np.array(q_) - _nho * PHOTO_SHIFT) for q_ in fp[n_]]
    _eo = []
    for n_ in ('stairs_west', 'stairs_east'):
        o_ = Obb(fp[n_]); uc_ = float((o_.c - _aNo) @ _nho); _eo += [uc_ - o_.W / 2, uc_ + o_.W / 2]
    print('stair outer edges (u along face, 0 = tunnel axis, west +):', [round(x, 2) for x in _eo])
    _uU = max(_eo); _uB = _uU - TOWER_IN + (2.2 if ERA == '1910' else 0.0); _uA = _uB - 13.2
    if ERA != '1910':
        _uB, _uA = 4.6, -4.6
        _ou = os.environ.get('MW_OFFICE_U', '-3.7,2.9')
        if _ou: _o0 = float((np.array([258.6, 364.4]) - _aNo) @ _nho); _uA, _uB = sorted(-float(t) + _o0 for t in _ou.split(','))   # photo-fit: office eave ends, metres along the portal face from the arch centre (east +)
        # 25-inch map footprint is 9.2 m across the face (= tunnel opening) and 10.7 m deep; Jon: centre it on the tunnel (the map put it ~1 m east)
        _BO_DEPTH = 10.7
        # (old) Jon: about as wide as the tunnel opening (1957 photo), centred on it
        # (old note) centred on the tunnel axis (1957 photo: the building spans the arch); the roof runs on behind the tower (25_o photo)                                     # Jon: the office is centred over the middle of the tunnel, full 13.5 m long
      # photo: the slate roof ends in a hip about 4 m east of the tower and runs on behind it;                                                           # roof from the tower to a hip a little short of the far stair (maldon-west-25_o.jpg: it runs nearly the whole length of the walkway)
    if os.environ.get('MW_PORTALS'):
        print('PORTALS', 'S', [round(float(v), 1) for v in axis_at(OUTER_S)], 'N', [round(float(v), 1) for v in axis_at(OUTER_N)], 'dir', [round(float(v), 3) for v in _dho])
    if os.environ.get('MW_MAPFRAME'):
        for _n in ('booking_office', 'bridge_deck', 'stairs_west', 'stairs_east'):
            print('MAPFRAME', _n, [(round(float((np.array(q_) - _aNo) @ _nho), 1), round(float((np.array(q_) - _aNo) @ _dho), 1)) for q_ in fp[_n]])
    _BO_BACK = 0.0       # the 25-inch map's office hatch starts about 5.4 m behind the face: the first ~4 m of the old footprint was the tunnel-face wall band (Jon, 2026-12-18: 'way too deep'); depth now about 6.8 m
    fp['booking_office'] = [tuple(_aNo + _nho * u_ + _dho * w_) for u_, w_ in ((_uA, -BACK - (5.2 if ERA != '1910' else 9.0)), (_uB, -BACK - (5.2 if ERA != '1910' else 9.0)), (_uB, -BACK - _BO_BACK), (_uA, -BACK - _BO_BACK))]
    bo = Obb(fp['booking_office'])
    if os.environ.get('MW_MAPFRAME'): print('BOFP', [(round(float(q_[0]), 1), round(float(q_[1]), 1)) for q_ in fp['booking_office']], 'OLDFP', [(round(float(q_[0]), 1), round(float(q_[1]), 1)) for q_ in (_aNo + _nho * u_ + _dho * w_ for u_, w_ in ((-4.6, -BACK), (4.6, -BACK)))])
    m = M('booking_office', 'station', 'Maldon West booking office (road level)', 'footprint measured; height, roof and chimney inferred', FOOT + 'cottage-style block over the north portal modelled from the 1910 photograph: steep slate roof, two chimney stacks, half-timbered porch gable, bay window. The porch is on the platform side, linking the two stairwells (Jon); the bay window is on the road side (guessed); heights are inferred.')
    _fd = axis_at(OUTER_N) - axis_at(OUTER_S); _fd = _fd / np.linalg.norm(_fd)
    _zlow = D0 + 5.0                                                                  # never below the arch crown: the platform edge stands on the ledge over the bore
    rich_office(m, bo, fp['booking_office'], LEDGE, LEDGE + (2.7 if ERA != '1910' else 3.5), face=np.array([_fd[1], -_fd[0]]), zlow=_zlow, gfun=lambda x_, y_: max(ground(x_, y_), D0 + 5.4))   # never below the earth cover over the bore: doorway steps and skirts must not hang into the tunnel
    bd = Obb(fp['bridge_deck'])
    _aS, _aN = axis_at(OUTER_S), axis_at(OUTER_N); _dh = (_aN - _aS) / np.linalg.norm(_aN - _aS); _nh = np.array([-_dh[1], _dh[0]])
    class Face:                                                   # portal-face frame: u along the face, w metres out from it (towards the platforms)
        def pt(self, u, w): return _aN + _nh * u + _dh * w
    fc = Face()
    def _SQraw(n_):                                               # centre, length, width and head point of the traced footprint, squared to the portal face as SQ always did
        o_ = Obb(fp[n_]); dc_ = np.array(bd.c)
        if np.linalg.norm(o_.pt(-o_.L / 2, 0) - dc_) > np.linalg.norm(o_.pt(o_.L / 2, 0) - dc_): pass
        else: o_.d = -o_.d; o_.n = -o_.n
        top_ = o_.pt(o_.L / 2, 0); d2 = -_dh; return (top_ - d2 * o_.L / 2, o_.L, o_.W, top_)
    def SQ(n_):                                                   # Jon: the stairs must meet the walkway exactly - each stair is squared up to run at right angles to the portal face (top end kept where it was), so its inner side is a straight line in the plane the walkway ends on
        o_ = Obb(fp[n_]); dc_ = np.array(bd.c)
        if np.linalg.norm(o_.pt(-o_.L / 2, 0) - dc_) > np.linalg.norm(o_.pt(o_.L / 2, 0) - dc_): pass
        else: o_.d = -o_.d; o_.n = -o_.n
        top_ = o_.pt(o_.L / 2, 0); o_.d = -_dh; o_.n = np.array([-o_.d[1], o_.d[0]]); o_.c = top_ - o_.d * o_.L / 2
        # Jon, 2026-12-19: the two stairwells were identical mirror images of each other. The traced footprints differ (2.7 x 11.9 m and 3.7 x 12.8 m), so both
        # take the mean width and length and the west stair's head position along the face; the east stair is the west one reflected about the line midway between them.
        _p = {k_: _SQraw(k_) for k_ in ('stairs_west', 'stairs_east')}
        _uc = {k_: float((_p[k_][0] - _aN) @ _nh) for k_ in _p}; _umid = (_uc['stairs_west'] + _uc['stairs_east']) / 2
        _Lm = (_p['stairs_west'][1] + _p['stairs_east'][1]) / 2; _Wm = (_p['stairs_west'][2] + _p['stairs_east'][2]) / 2
        _dt = float((_p['stairs_west'][3] - _aN) @ _dh)
        _ucn = _uc['stairs_west'] if n_ == 'stairs_west' else 2 * _umid - _uc['stairs_west']
        _su = os.environ.get('MW_STAIR_UC', '-6.2,5.5')
        if _su: _o0 = float((np.array([258.6, 364.4]) - _aN) @ _nh); _ucn = -float(_su.split(',')[0 if n_ == 'stairs_west' else 1]) + _o0   # photo-fit stair centres along the portal face from the arch centre
        _Wm = float(os.environ.get('MW_STAIR_W', '2.6'))   # photo (MW1953): each stair frame is about 2.6 m wide; the old 4.2 m mean ran into the tower
        o_.L, o_.W = _Lm, _Wm; _top = _aN + _nh * _ucn + _dh * _dt; o_.c = _top - o_.d * o_.L / 2
        return o_
    ends = []
    for n_ in ('stairs_west', 'stairs_east'):
        o_ = SQ(n_); uc = float((o_.c - _aN) @ _nh); ends += [uc - o_.W / 2, uc + o_.W / 2]
    u0o, u1o = min(ends), max(ends)
    u0c, u1c = sorted(ends)[1], sorted(ends)[2]                   # Jon: the walkway runs only BETWEEN the two stairs and joins them; it neither overlies nor is obstructed by a stairwell
    m = M('corridor', 'building', 'Maldon West glazed companionway on the ledge above the north arch', 'run from the stair footprints; width, level, set-back, overhang and glazing inferred (ledge: Jon, from the pre-1938 and 1957 photographs)',
          FOOT + 'A narrow glazed walkway resting on a ledge cut back into the structure above the tunnel arch, oversailing it slightly for a little more room, with no timber supports (Jon). Shallow lean-to roof against the upper wall; a stair joins each end. Gone by 1957.', parent='booking_office')
    # dimensions read from maldon-west-25_o.jpg at the tower plane (scale from the tower face, 3.8 m = 182 px): glazing from the floor up 1.35 m, a deep timber
    # fascia above it to the roof edge at +1.9 m, and a boarded fascia 1.1 m deep under the floor, with the brackets hanging below that
    box(m, 'timber', fc, u0c, u1c, -BACK, OVER, LEDGE, LEDGE + .06)                                      # floor boards on the ledge
    box(m, 'timber', fc, u0c, u1c, OVER - .1, OVER, LIPZ, LEDGE)                                          # boarded fascia under the floor
    box(m, 'whitepaint', fc, u0c, u1c, OVER - .12, OVER + .02, LEDGE + .06, LEDGE + .14)                  # cill
    _es = sorted(ends); ui0, ui1 = _es[1], _es[2]; ui0_g, ui1_g = ui0, ui1                     # Jon: the stairs break through the corridor roof: roof, glazing and rear wall run only BETWEEN the two stairs; each stair's own glazed roof rises through to the walkway floor
    box(m, 'dglass', fc, ui0, ui1, OVER - .08, OVER - .02, LEDGE + .14, LEDGE + 1.7)                       # glazing
    nm_ = int((ui1 - ui0) / 1.0)
    for k_ in range(nm_ + 1):
        uu = ui0 + k_ * (ui1 - ui0) / nm_
        box(m, 'whitepaint', fc, uu - .03, uu + .03, OVER - .12, OVER + .02, LEDGE + .14, LEDGE + 1.75)
    box(m, 'whitepaint', fc, ui0, ui1, OVER - .12, OVER + .02, LEDGE + .78, LEDGE + .83)                  # transom
    box(m, 'timber', fc, ui0, ui1, OVER - .12, OVER + .04, LEDGE + 1.7, LEDGE + 2.62)                      # deep timber fascia under the roof edge
    # Jon 2026-12-20 (his reading, NOT measured): the unit is SEALED (no hopper vents hanging open); the rear wall has three doors and two windows: a larger central door with a window
    # either side, and one door at each end facing a stairway; the square brick ends carry a door (west into the tower, east towards Spital Road). Set MW_GANGWAY_OLD=1 to get the old layout.
    _NEWG = ERA != '1910' and not os.environ.get('MW_GANGWAY_OLD')   # 1910 keeps the old layout: its ends sit between the stairs, so end-door steps would run into them (tried 2026-12-20)
    if not _NEWG or ERA == '1889':                                                                       # maldon-west-25_o (pre-1938) shows two hoppers open on the walkway band: Jon 2026-12-20 'match the photos'
        for uh in (ui0 + (ui1 - ui0) * .2, ui0 + (ui1 - ui0) * .8):                                           # two hopper vents hanging open (photograph)
            q = [(*fc.pt(uh - .6, OVER - .08), LEDGE + 1.68), (*fc.pt(uh + .6, OVER - .08), LEDGE + 1.68), (*fc.pt(uh + .6, OVER + .45), LEDGE + .8), (*fc.pt(uh - .6, OVER + .45), LEDGE + .8)]
            m.quad('glass', *q); m.quad('glass', *q[::-1])
    _dc0 = (ui0 + ui1) / 2 - 1.1 if False else -1.1; _dc1 = 1.1                                                          # the doorway into the booking office, on the centre line of the tunnel
    if _NEWG:
        _zb, _zt = LEDGE + .06, LEDGE + 2.85; _wa, _wb2 = -BACK, -BACK + .16
        _ww = [(-2.9, -1.9), (1.9, 2.9)]                                                                  # the two windows either side of the central door (u, builder frame)
        _pcs = [(ui0, _ww[0][0]), (_ww[0][1], _dc0), (_dc1, _ww[1][0]), (_ww[1][1], ui1)]
        for _pa, _pb in _pcs: box(m, 'brick', fc, min(_pa, _pb), max(_pa, _pb), _wa, _wb2, _zb, _zt)
        for _wa_, _wb_ in _ww:
            box(m, 'brick', fc, _wa_, _wb_, _wa, _wb2, _zb, LEDGE + 1.0); box(m, 'brick', fc, _wa_, _wb_, _wa, _wb2, LEDGE + 2.25, _zt)
            box(m, 'dglass', fc, _wa_, _wb_, _wa + .05, _wa + .1, LEDGE + 1.0, LEDGE + 2.25)
            for _ux in (_wa_, _wb_, (_wa_ + _wb_) / 2): box(m, 'whitepaint', fc, _ux - .03, _ux + .03, _wa + .02, _wb2 + .02, LEDGE + 1.0, LEDGE + 2.25)
            box(m, 'stone', fc, _wa_ - .06, _wb_ + .06, _wa - .02, _wb2 + .04, LEDGE + .94, LEDGE + 1.0); box(m, 'stone', fc, _wa_ - .06, _wb_ + .06, _wa - .02, _wb2 + .04, LEDGE + 2.25, LEDGE + 2.31)
        box(m, 'brick', fc, _dc0, _dc1, _wa, _wb2, LEDGE + .06 + 2.45, _zt)                                  # over the larger central door
        box(m, 'door', fc, _dc0, _dc1, _wb2 - .02, _wb2 + .04, _zb, LEDGE + 2.45)                                    # its leaf, shut, standing on the floor boards
        for _dcx in ([(_es[0] + _es[1]) / 2, (_es[2] + _es[3]) / 2] if ERA != '1910' else []):                                           # the end doors facing the stairways: the plank doors in the upper wall (tunnel code) sit on the floor; here a frame on this side
            box(m, 'whitepaint', fc, _dcx - .62, _dcx - .56, _wb2, _wb2 + .06, _zb, LEDGE + 2.0); box(m, 'whitepaint', fc, _dcx + .56, _dcx + .62, _wb2, _wb2 + .06, _zb, LEDGE + 2.0)
            box(m, 'whitepaint', fc, _dcx - .62, _dcx + .62, _wb2, _wb2 + .06, LEDGE + 2.0, LEDGE + 2.08)
    else:
        box(m, 'brick', fc, ui0, _dc0, -BACK, -BACK + .16, LEDGE + .06, LEDGE + 2.85); box(m, 'brick', fc, _dc1, ui1, -BACK, -BACK + .16, LEDGE + .06, LEDGE + 2.85)
        box(m, 'brick', fc, _dc0, _dc1, -BACK, -BACK + .16, LEDGE + .06 + 2.45, LEDGE + 2.85)                  # solid brick rear to the walkway (1910 photograph), with the office doorway
    _wm = (OVER - BACK) / 2; _dh_ = .6                                                                                       # Jon: each end of the corridor is a square brick wall with an open doorway opposite the head of its stairway
    for _ue, _sg in ((ui0, -1), (ui1, 1)):
        if _NEWG: break                                                                                    # new layout: no inner partitions; the stair landings are part of one sealed unit
        _a0, _a1 = sorted((_ue, _ue + _sg * .3))
        box(m, 'brick', fc, _a0, _a1, -BACK, _wm - _dh_, LEDGE + .06, LEDGE + 2.8); box(m, 'brick', fc, _a0, _a1, _wm + _dh_, OVER, LEDGE + .06, LEDGE + 2.6)
        box(m, 'brick', fc, _a0, _a1, _wm - _dh_, _wm + _dh_, LEDGE + .06 + 2.2, LEDGE + 2.6)
    if ERA != '1910':                                                  # landing under the roof ends, in front of each stair-head doorway; the stair itself starts at the roof's front edge
        _ES = sorted(ends)
        for _a_, _b_ in ((_ES[0], _ES[1]), (_ES[2], _ES[3])):
            box(m, 'timber', fc, _a_, _b_, -BACK, OVER + .2, LEDGE, LEDGE + .06)
            for _uu in (_a_ + .08, _b_ - .08): box(m, 'whitepaint', fc, _uu - .05, _uu + .05, OVER + .1, OVER + .2, LEDGE + .06, LEDGE + 2.65)
        for _ue0, _ue1 in (() if _NEWG else ((_ES[0], _ES[0] + .1), (_ES[3] - .1, _ES[3]))):                            # Jon 2026-12-19: the outer end of each landing was open to the weather: close it like the stair walls (boarding below, glazing above, a frieze up to the roof)
            _wA, _wB = -BACK, OVER + .2; _zf = LEDGE + .06
            box(m, 'timber', fc, _ue0, _ue1, _wA, _wB, _zf, _zf + 1.1)
            box(m, 'dglass', fc, _ue0 + .02, _ue1 - .02, _wA, _wB, _zf + 1.1, _zf + 2.35)
            for _zr in (_zf + 1.1, _zf + 1.7, _zf + 2.35): box(m, 'whitepaint', fc, _ue0 - .01, _ue1 + .01, _wA, _wB, _zr - .04, _zr + .04)
            for _wp in (_wA, _wB - .06, (_wA + _wB) / 2): box(m, 'whitepaint', fc, _ue0 - .01, _ue1 + .01, _wp, _wp + .06, _zf + 1.1, _zf + 2.4)
            _fq = [(*fc.pt(_ue0 + .05, _wA), _zf + 2.35), (*fc.pt(_ue0 + .05, _wB), _zf + 2.35), (*fc.pt(_ue0 + .05, _wB), LEDGE + 2.65), (*fc.pt(_ue0 + .05, _wA), LEDGE + 2.85)]
            m.quad('timber', *_fq); m.quad('timber', *_fq[::-1])
    _ES = sorted(ends) if ERA != '1910' else [ui0, ui0, ui1, ui1]
    _HAS_TW = not (os.environ.get('MW_NO_TOWER') or ERA == '1910')
    if _NEWG:                                                                                           # square brick ends, each with a door (Jon's reading): west into the tower, east towards Spital Road
        _wA, _wB = -BACK, OVER + .2; _zf = LEDGE + .06; _wm2 = (_wA + _wB) / 2; _dhw = .5; _tk = .3
        for _ue, _sg in ((_ES[0], 1), (_ES[3], -1)):                                                    # _sg points into the unit; east = _ES[0]
            if _ue == _ES[3] and _HAS_TW: continue                                                      # the tower's own wall is the west end (its door is lined up with the walkway below)
            _a0, _a1 = sorted((_ue, _ue + _sg * _tk))
            box(m, 'brick', fc, _a0, _a1, _wA, _wm2 - _dhw, _zf, LEDGE + 2.85); box(m, 'brick', fc, _a0, _a1, _wm2 + _dhw, _wB, _zf, LEDGE + 2.65)
            box(m, 'brick', fc, _a0, _a1, _wm2 - _dhw, _wm2 + _dhw, _zf + 2.2, LEDGE + 2.75)           # brick over the door
            box(m, 'door', fc, *sorted((_ue + _sg * .04, _ue + _sg * .1)), _wm2 - _dhw + .04, _wm2 + _dhw - .04, _zf, _zf + 2.2)   # the door leaf, shut
            _od = -_sg                                                                                  # outwards along u
            _pt = fc.pt(_ue + _od * 1.4, _wm2); _gz = float(ground(float(_pt[0]), float(_pt[1])))
            _top = _zf - .03
            box(m, 'stone', fc, *sorted((_ue + _od * .02, _ue + _od * .9)), _wm2 - _dhw - .15, _wm2 + _dhw + .15, min(_gz, _top - .2) - .3, _top)            # landing outside the door, down to the ground
            _nst = max(0, int(math.ceil((_top - _gz) / .2)) - 1)
            if os.environ.get('MW_STAIRDBG'): print('GANGWAY END DOOR', 'east' if _sg == 1 else 'west', 'ground at 1.4 m out', round(_gz, 2), 'floor', round(_top, 2), 'steps', _nst)
            for _i in range(min(_nst, 40)):                                                             # steps down to the ground, 0.2 m risers
                _uu0 = _ue + _od * (.9 + .3 * _i); _uu1 = _ue + _od * (.9 + .3 * (_i + 1))
                _ztop = _top - .2 * (_i + 1)
                _gp = fc.pt(_uu1, _wm2); _gg = float(ground(float(_gp[0]), float(_gp[1])))
                box(m, 'stone', fc, *sorted((_uu0, _uu1)), _wm2 - _dhw - .15, _wm2 + _dhw + .15, _ztop - .2, _ztop)                          # open flight: a thin tread ...
                for _cw in (_wm2 - _dhw - .15, _wm2 + _dhw + .07):                                                                          # ... on two stepped cheek walls (was a solid block down to the ground)
                    box(m, 'stone', fc, *sorted((_uu0, _uu1)), _cw, _cw + .08, min(_gg, _ztop - .2) - .3, _ztop + .02)
    ur0, ur1 = (_es[0], _es[3]) if ERA != '1910' else (ui0, ui1)                                     # Jon, 2026-12-18: the roof runs the whole length of the brick wall, from the tower to the far end of the far stair
    top_q = [(*fc.pt(ur0, -BACK), LEDGE + 2.85), (*fc.pt(ur0, OVER + .15), LEDGE + 2.65), (*fc.pt(ur1, OVER + .15), LEDGE + 2.65), (*fc.pt(ur1, -BACK), LEDGE + 2.85)]
    if False:                                                  # (dropped: Jon chose a full-width stem, 2026-12-18) the 25-inch map hatches the gangway and the office as one block (Jon, 2026-12-18): a brick lobby joins the gangway's rear wall to the office back wall
        box(m, 'brick', fc, -2.2, 2.2, -BACK - _BO_BACK - .02, -BACK, LEDGE, LEDGE + 2.9)
        box(m, 'slate', fc, -2.4, 2.4, -BACK - _BO_BACK - .15, -BACK + .1, LEDGE + 2.9, LEDGE + 3.0)
    m.quad('slate', *top_q); m.quad('slate', *top_q[::-1])                                              # gangway roof: solid low-pitch, INFERRED (no photograph shows its top; Jon 2026-12-18: glass stays on the stair roofs only)
    if not (os.environ.get('MW_NO_TOWER') or ERA == '1910'):                        # the 1910 photograph shows no tower beside the booking office: it is a later addition (date unknown)
        TWD = 3.8; TH = TWD / 2; TE = LEDGE + (3.3 if ERA == '1953' else 4.6)                    # tower width (182 px at the photograph's tower face) and eaves height (photograph: 3.6 m above the walkway floor)
        class _TW:                                                    # tower frame aligned with the portal face: d along the face (west positive), n outwards (north, towards the platforms)
            L = W = TWD
            d = _nh; n = _dh
            c = _aN + _nh * (u1o + TH - TOWER_IN) + _dh * (.4 - TH)
            def pt(self, u, w): return self.c + self.d * u + self.n * w
        tw = _TW()
        m = M('tower', 'building', 'Maldon West brick tower', 'width and heights scaled from maldon-west-25_o.jpg (photo-rigid); no map footprint', 'Position beside the west stair head; 3.8 m square, eaves 3.6 m above the walkway floor; windows, courses and gable read from the photograph.', parent='booking_office')
        tpoly = [tuple(tw.pt(a, b)) for a, b in ((-TH, -TH), (TH, -TH), (TH, TH), (-TH, TH))]
        zb = min([ground(float(q_[0]), float(q_[1])) for q_ in tpoly] + [ground(*tw.c)] + [ground(*(tw.c + d_ * 2.4)) for d_ in (tw.d, -tw.d, tw.n, -tw.n)]) - .4    # founded on the lowest ground round it: nothing hangs
        zb = min(zb, PT - .4)
        prism(m, tpoly, zb, TE, 'brick')
        class _NS:                                                    # tower roof: steep gable facing the platforms, ridge running away from them (photograph)
            L, W = TWD, TWD; c = tw.c; d = tw.n; n = np.array([-tw.n[1], tw.n[0]])
            def pt(self, u, w): return self.c + self.d * u + self.n * w
        gable(m, _NS(), TE, 2.2, over=.28)
        class _EW:                                                    # second gable across the first: the photograph shows gables on both outer faces
            L, W = TWD, TWD; c = tw.c; d = tw.d; n = np.array([-tw.d[1], tw.d[0]])
            def pt(self, u, w): return self.c + self.d * u + self.n * w
        gable(m, _EW(), TE, 2.2, over=.28)
        class _TM:                                                    # platform-face frame: w=-TH is the face towards the platforms
            d = tw.d; n = -tw.n; c = tw.c
            def pt(self, u, w): return self.c + self.d * u + self.n * w
        twm = _TM()
        sfn = lambda u0, u1, w0, w1, z0, z1, mat='stone': box(m, mat, twm, u0, u1, w0, w1, z0, z1)
        sfn(-TH - .08, TH + .08, -TH - .08, TH + .08, zb, PT + .6)                                  # plinth
        for zc, hh in ((TE - 2.65, .12), (TE - .35, .12)):                                    # stone string courses at sill and head level, all round
            sfn(-TH - .04, TH + .04, -TH - .04, TH + .04, zc, zc + hh)
        sfn(-TH - .1, TH + .1, -TH - .1, TH + .1, TE - .3, TE, 'darkbrick')                          # corbelled eaves course
        FACE = -TH
        for xc, ww in ((-.72, .7), (.72, .7)):                                                      # two sashes on the platform face (photograph: left 30 px wide, right 35 px)
            x0, x1 = xc - ww / 2, xc + ww / 2
            box(m, 'glass', twm, x0, x1, FACE - .01, FACE + .0, TE - 2.4, TE - 1.5)
            for (a_, b_) in ((x0 - .04, x0), (x1, x1 + .04), (xc - .015, xc + .015)):
                sfn(a_, b_, FACE - .05, FACE + .02, TE - 2.5, TE - 1.4, 'whitepaint')
            sfn(x0 - .04, x1 + .04, FACE - .05, FACE + .02, TE - 2.5, TE - 2.43, 'whitepaint'); sfn(x0 - .04, x1 + .04, FACE - .05, FACE + .02, TE - 1.5, TE - 1.4, 'whitepaint')
            sfn(xc - .015, xc + .015, FACE - .05, FACE + .02, TE - 1.95, TE - 1.85, 'whitepaint')
            rr = (x1 - x0) / 2 + .04; zc_ = TE - 1.5
            def Vw(u, z): p_ = twm.pt(u, FACE - .02); return (p_[0], p_[1], z)
            for kk in range(10):                                                         # semicircular glazed head with a stone ring
                a0, a1 = math.pi * kk / 10, math.pi * (kk + 1) / 10
                m.tri('glass', Vw(xc, zc_), Vw(xc + (rr - .06) * math.cos(a0), zc_ + (rr - .06) * math.sin(a0)), Vw(xc + (rr - .06) * math.cos(a1), zc_ + (rr - .06) * math.sin(a1)))
                ra, rb = rr - .06, rr + .1
                qd = (Vw(xc + ra * math.cos(a0), zc_ + ra * math.sin(a0)), Vw(xc + rb * math.cos(a0), zc_ + rb * math.sin(a0)), Vw(xc + rb * math.cos(a1), zc_ + rb * math.sin(a1)), Vw(xc + ra * math.cos(a1), zc_ + ra * math.sin(a1)))
                m.quad('stone', *qd); m.quad('stone', *qd[::-1])
            sfn(x0 - .12, x1 + .12, FACE - .1, FACE + .02, TE - 2.6, TE - 2.4)                  # stone sill
        _ar = .62; _az0 = PT + .05; _azc = _az0 + 1.35                                                       # maldon-west-25_o: a round-headed doorway at the foot of the platform face (dark, with a stone ring)
        sfn(-_ar, _ar, FACE - .03, FACE + .02, _az0, _azc, 'door')
        def _Va(u, z): p_ = twm.pt(u, FACE - .03); return (p_[0], p_[1], z)
        for _k in range(10):
            _a0, _a1 = math.pi * _k / 10, math.pi * (_k + 1) / 10
            m.tri('door', _Va(0, _azc), _Va(_ar * math.cos(_a0), _azc + _ar * math.sin(_a0)), _Va(_ar * math.cos(_a1), _azc + _ar * math.sin(_a1)))
            _qd = (_Va((_ar) * math.cos(_a0), _azc + _ar * math.sin(_a0)), _Va((_ar + .14) * math.cos(_a0), _azc + (_ar + .14) * math.sin(_a0)), _Va((_ar + .14) * math.cos(_a1), _azc + (_ar + .14) * math.sin(_a1)), _Va(_ar * math.cos(_a1), _azc + _ar * math.sin(_a1)))
            m.quad('stone', *_qd); m.quad('stone', *_qd[::-1])
        _dz0 = LEDGE + .06                                                                                    # Jon: where the walkway meets the tower there is a door (on the tower's walkway-facing wall, at walkway floor level)
        _dwc = -1.0 if not os.environ.get('MW_GANGWAY_OLD') else 0.0                                          # door centred on the walkway's depth (the tower's w runs back-to-front)
        for _jw in (_dwc - .55, _dwc + .45):
            sfn(-TH - .09, -TH + .02, _jw, _jw + .1, _dz0, _dz0 + 2.3, 'timber')
        sfn(-TH - .09, -TH + .02, _dwc - .55, _dwc + .55, _dz0 + 2.2, _dz0 + 2.3, 'timber'); sfn(-TH - .1, -TH + .03, _dwc - .7, _dwc + .7, _dz0 + 2.3, _dz0 + 2.45, 'stone')
        sfn(-TH - .06, -TH + .0, _dwc - .45, _dwc + .45, _dz0, _dz0 + 2.2, 'door')
        for wc in (-1.0, -.15):                                                                       # two narrow windows on the west flank (photograph)
            box(m, 'glass', twm, TH - .01, TH + .0, wc - .13, wc + .13, LEDGE + 1.25, LEDGE + 3.0) if False else sfn(TH - .02, TH + .03, wc - .14, wc + .14, TE - 2.4, TE - 1.5, 'door')
        for sd in (-1, 1):                                                                            # bargeboards along the raking edges of the front gable
            for k in range(8):
                ua_, ub_ = sd * (TH + .28) * (1 - k / 8), sd * (TH + .28) * (1 - (k + 1) / 8)
                za_, zb_ = TE + 1.9 * (k / 8), TE + 1.9 * ((k + 1) / 8)
                def Vt(u, w, z): p = twm.pt(u, w); return (p[0], p[1], z)
                m.quad('timber', Vt(ua_, -TH - .3, za_), Vt(ub_, -TH - .3, zb_), Vt(ub_, -TH - .3, zb_ + .3), Vt(ua_, -TH - .3, za_ + .3))
                m.quad('timber', Vt(ub_, -TH - .3, zb_), Vt(ua_, -TH - .3, za_), Vt(ua_, -TH - .3, za_ + .3), Vt(ub_, -TH - .3, zb_ + .3))
    for n, nm in (('stairs_west', 'Maldon West west covered stairway'), ('stairs_east', 'Maldon West east covered stairway')):
        ob = SQ(n)
        low_z, high_z = PT, LEDGE + .06                                # the top tread is flush with the walkway floor boards (LEDGE + .06)
        sm = M(n, 'stairs', nm, 'footprint measured; flights, landings, boarding, glazing and roof steps read from the pre-1938 photograph (maldon-west-25_o.jpg); rise and widths inferred', FOOT + 'Covered stairway: three diagonal flights joined by two short landings, weatherboarded below and glazed above, with a hopper ventilator at each landing, a glazed roof that steps up at each landing, and brick walling and piers under it. Rises towards the corridor (the ledge).', parent='booking_office')
        _oc = np.array(Obb(fp['stairs_east' if n == 'stairs_west' else 'stairs_west']).c)
        if os.environ.get('MW_STAIRDBG'):
            print('STAIR', n, 'L,W', round(ob.L, 2), round(ob.W, 2), 'ends(u,w) top corners:', [(round(float((ob.pt(ob.L / 2, sw_) - _aN) @ _nh), 2), round(float((ob.pt(ob.L / 2, sw_) - _aN) @ _dh), 2)) for sw_ in (-ob.W / 2, ob.W / 2)], 'bottom:', [(round(float((ob.pt(-ob.L / 2, sw_) - _aN) @ _nh), 2), round(float((ob.pt(-ob.L / 2, sw_) - _aN) @ _dh), 2)) for sw_ in (-ob.W / 2, ob.W / 2)], 'ends', [round(e_, 2) for e_ in sorted(ends)])
        covered_stair(sm, ob, low_z, high_z, ground, join=(1 if float((_oc - np.array(ob.c)) @ np.array(ob.n)) > 0 else -1))
    # tunnel: arched passage, spandrels and road on top, parapets over both portals (span, crown and width inferred)
    tm = M('tunnel', 'tunnel', 'Maldon West tunnel under Spital Road', 'length measured (about 62 m outer to outer); span 6.2 m, crown 5.0 m and width inferred; road level about rail + 7.8 m from the 1957 photograph', 'It carries TWO tracks (Jon, from the 1960s photograph and the map: two sets of rails 3.3 m apart at the mouth), so there is no room for a footway. Hatched strips on the 25-inch map give the outer faces at N 206326 and N 206389; arch span 6.2 m inferred from the two tracks; road deck taken at 33.8 m OD (today\'s ground over it is 34-36 m, bypass fill).')
    _WTOP = ROAD + 1.5 if ERA != '1973' else ROAD - .5        # 1973 (MW1973.jpg): nothing stands above the arch, the wall stops about 1.5 m over the crown

    # earth cover over the carved bore: a grass skin at the original ground level so the tunnel does not read as an open trench from the air
    _dc = (axis_at(OUTER_N) - axis_at(OUTER_S)); _Lc = float(np.linalg.norm(_dc)); _dc = _dc / _Lc; _nc = np.array([-_dc[1], _dc[0]]); _a0 = axis_at(OUTER_S)
    _g0 = lambda xy: float(_H0[min(size - 1, max(0, int(size - xy[1]))), min(size - 1, max(0, int(xy[0])))])
    _us = tuple(np.linspace(-6.6, 6.6, 9)); _ss = np.arange(0.2, _Lc - 0.19, 1.0)
    from shapely.geometry import Polygon as _PgT, LineString as _LsT, Point as _PtT
    _noturf = _PgT([(e_ - E0, n_ - N0) for e_, n_ in mw_house.SURFACES['road']]).buffer(0).union(_LsT(spital_line()).buffer(ROAD_HALF + 1.0))
    if FORECOURT: _noturf = _noturf.union(_PgT(FORECOURT).buffer(0))              # Jon 2026-12-20: no turf skin where the road, forecourt or apron lie (it showed as a dark-green wedge across them)
    for _s0, _s1 in zip(_ss[:-1], _ss[1:]):
        for _ua, _ub in zip(_us[:-1], _us[1:]):
            _P = [(_a0 + _dc * _sv + _nc * _uv) for _sv, _uv in ((_s0, _ua), (_s1, _ua), (_s1, _ub), (_s0, _ub))]
            _skin = 'road' if _noturf.contains(_PtT(*(sum(_P) / 4))) else 'turf'                 # road surface (not turf) where the road, forecourt or apron lie
            _q = [(float(_p[0]), float(_p[1]), max(_g0(_p) + .06, D0 + 5.4)) for _p in _P]
            if _skin == 'road': _q = [(x_, y_, max(z_, ROAD - .05)) for x_, y_, z_ in _q]        # road cells sit at deck level so the structure below cannot poke through
            tm.quad(_skin, *_q); tm.quad(_skin, *_q[::-1])
    aS, aN = axis_at(OUTER_S), axis_at(OUTER_N); dvec = aN - aS; Lt = np.linalg.norm(dvec); dh = dvec / Lt; nh = np.array([-dh[1], dh[0]])
    R = 3.1; spring = D0 + 1.9; Wt = TUNNEL_HALF                                                   # 6.2 m span for two tracks (rails 3.27 m apart), crown 5.0 m above the rails
    def T(l, u, z): p = aS + dh * l + nh * u; return (p[0], p[1], z)
    arc = [(R * math.cos(math.pi - k * math.pi / 16), spring + R * math.sin(math.pi - k * math.pi / 16)) for k in range(17)]
    Lb = Lt - BACK                                                                                    # upper wall line at the north end
    capq = (T(48, -3.9, ROAD + .03), T(Lb, -3.9, ROAD + .03), T(Lb, 3.9, ROAD + .03), T(48, 3.9, ROAD + .03))        # the road over the tunnel: the walk-through trench in the ground leaves no cover, so close it
    tm.quad('road', *capq); tm.quad('road', *capq[::-1])
    flq = (T(0, -3.9, D0 - .25), T(48, -3.9, D0 - .25), T(48, 3.9, D0 - .25), T(0, 3.9, D0 - .25)); tm.quad('ballast', *flq); tm.quad('ballast', *flq[::-1])      # tunnel floor under the filled south end (the ground there is solid garden; Jon)                                   # garden over the tunnel's south end; Spital Road's own ribbon is laid on top
    for la, lb, top in ((0, Lb, ROAD), (Lb, Lt, LEDGE)):
        for s0, s1 in ((-Wt, -R), (R, Wt)):
            lo_ = max(la, 48.0) if la == 0 else la                                                            # the outer side walls are buried under the garden fill over the first 48 m: never shown
            if abs(s0) > R + .1: quads = [(T(lo_, s0, D0), T(lb, s0, D0), T(lb, s0, top), T(lo_, s0, top)), (T(lb, s1, D0), T(la, s1, D0), T(la, s1, top), T(lb, s1, top))]
            else: quads = [(T(la, s0, D0), T(lb, s0, D0), T(lb, s0, top), T(la, s0, top)), (T(lb, s1, D0), T(lo_, s1, D0), T(lo_, s1, top), T(lb, s1, top))]
            if la == 0:
                quads.append((T(0, s1, D0), T(0, s0, D0), T(0, s0, ROAD), T(0, s1, ROAD)))
            if lb == Lt:
                quads += [(T(Lt, s0, D0), T(Lt, s1, D0), T(Lt, s1, LEDGE), T(Lt, s0, LEDGE)), (T(Lb, s0, LEDGE), T(Lt, s0, LEDGE), T(Lt, s1, LEDGE), T(Lb, s1, LEDGE))]
            for q in quads:                              # no top face at road level: the terrain is the cover (it carries the painted road)
                tm.quad('bluebrick', *q)
        for k in range(16):
            (u0, z0), (u1, z1) = arc[k], arc[k + 1]
            tm.quad('bluebrick', T(la, u0, z0), T(lb, u0, z0), T(lb, u1, z1), T(la, u1, z1))
            tm.quad('bluebrick', T(la, u1, z1), T(lb, u1, z1), T(lb, u0, z0), T(la, u0, z0))            # and seen from underneath
            if la == 0:
                tm.quad('bluebrick', T(0, u0, z0), T(0, u1, z1), T(0, u1, ROAD), T(0, u0, ROAD))
            if lb == Lt:
                tm.quad('bluebrick', T(Lt, u1, z1), T(Lt, u0, z0), T(Lt, u0, LEDGE), T(Lt, u1, LEDGE))
    tm.quad('stone', T(Lb, -R, LEDGE), T(Lt, -R, LEDGE), T(Lt, R, LEDGE), T(Lb, R, LEDGE))             # ledge over the arch
    tm.quad('brick', T(Lb, -Wt, LEDGE), T(Lb, Wt, LEDGE), T(Lb, Wt, _WTOP), T(Lb, -Wt, _WTOP))  # set-back upper wall (replaces the north parapet)
    # Jon: the booking office sits between the two diagonal stairs and the stair tops face a brick wall that runs on either side of it. Give that wall thickness, a stone coping and a plinth course
    _ou0, _ou1 = (-4.6, 4.6) if ERA != '1910' else (-99, -99)          # office span along the face (map footprint); the wall continues each side of it
    _sh = [(_e1 + _e2) / 2 for _e1, _e2 in ((ends[0], ends[1]), (ends[2], ends[3]))] if False else None
    _es4 = sorted(ends); _dcs = [(_es4[0] + _es4[1]) / 2, (_es4[2] + _es4[3]) / 2]             # Jon: each stair head faces a doorway in the brick wall: centre of each stair's width
    for _a_, _b_ in (() if ERA == '1910' else ((max(-Wt, _es4[0]), _ou0), (_ou1, min(Wt, _es4[3])))):      # Jon 2026-12-21: the stair head coincides with the furthest reach of the gangway: no wall block beyond it
        if _b_ - _a_ > .5:
            _dd = [d_ for d_ in _dcs if _a_ + .8 < d_ < _b_ - .8]
            if _dd:
                _dc_ = _dd[0]; _hw = .6; _dz1 = LEDGE + 1.85
                if os.environ.get('MW_STAIRDBG'): print('END DOOR behind', round(_dc_, 2), 'ground at 1,2,3 m behind wall:', [round(float(ground(*[float(c) for c in fc.pt(_dc_, -BACK - d)])), 2) for d in (.5, 1.5, 3.0)], 'LEDGE', round(LEDGE, 2), 'ROAD', round(ROAD, 2))
                box(tm, 'brick', fc, _a_, _dc_ - _hw, -BACK - .5, -BACK, LEDGE, _WTOP); box(tm, 'brick', fc, _dc_ + _hw, _b_, -BACK - .5, -BACK, LEDGE, _WTOP)
                box(tm, 'brick', fc, _dc_ - _hw, _dc_ + _hw, -BACK - .5, -BACK, _dz1 + .15, _WTOP)                          # brick over the lintel
                box(tm, 'stone', fc, _dc_ - _hw - .12, _dc_ - _hw, -BACK - .56, -BACK + .04, LEDGE, _dz1 + .15); box(tm, 'stone', fc, _dc_ + _hw, _dc_ + _hw + .12, -BACK - .56, -BACK + .04, LEDGE, _dz1 + .15)   # stone jambs
                box(tm, 'stone', fc, _dc_ - _hw - .14, _dc_ + _hw + .14, -BACK - .58, -BACK + .06, _dz1, _dz1 + .15)             # stone lintel
                box(tm, 'stone', fc, _dc_ - _hw, _dc_ + _hw, -BACK - .6, -BACK + .1, LEDGE, LEDGE + .05)                         # threshold
                if not _NEWG: box(tm, 'brick', fc, _dc_ - _hw, _dc_ + _hw, -BACK - .5, -BACK - .4, LEDGE, _dz1 + .15)                              # closed on the road side: the doorway is a recess seen from the stairs only
                else:                                                                                         # Jon 2026-12-20: every door reaches the ground: the passage goes through the wall and stone steps lead down to the ground behind it
                    _tp = LEDGE - .01; box(tm, 'stone', fc, _dc_ - _hw - .1, _dc_ + _hw + .1, -BACK - .9, -BACK - .5, min(_tp - .2, float(ground(*[float(c_) for c_ in fc.pt(_dc_, -BACK - .9)])) - .3), _tp)
                    for _i in range(40):
                        _w1 = -BACK - .9 - .3 * (_i + 1); _zt2 = _tp - .2 * (_i + 1)
                        _g2 = float(ground(*[float(c_) for c_ in fc.pt(_dc_, _w1)]))
                        if _zt2 < _g2 - .05 and _i > 0: break
                        box(tm, 'stone', fc, _dc_ - _hw - .1, _dc_ + _hw + .1, _w1, _w1 + .3, _zt2 - .2, _zt2)                                  # open flight: thin tread on two cheeks, not a solid block
                        for _cw in (_dc_ - _hw - .1, _dc_ + _hw + .02):
                            box(tm, 'stone', fc, _cw, _cw + .08, _w1, _w1 + .3, min(_g2, _zt2 - .2) - .3, _zt2 + .02)
                    box(tm, 'stone', fc, _dc_ - _hw - .1, _dc_ - _hw - .02, -BACK - .9 - .3 * (_i + 1), -BACK - .51, LEDGE - .6, LEDGE + .5)   # low cheek wall each side
                    box(tm, 'stone', fc, _dc_ + _hw + .02, _dc_ + _hw + .1, -BACK - .9 - .3 * (_i + 1), -BACK - .51, LEDGE - .6, LEDGE + .5)
                box(tm, 'door', fc, _dc_ - _hw, _dc_ + _hw, -BACK - .36, -BACK - .28, LEDGE + .05, _dz1)                          # a plank door, shut, set back in the reveal
                for _pk in (-.3, 0, .3):
                    box(tm, 'timber', fc, _dc_ + _pk - .02, _dc_ + _pk + .02, -BACK - .39, -BACK - .35, LEDGE + .05, _dz1)
                box(tm, 'iron', fc, _dc_ + .35, _dc_ + .45, -BACK - .42, -BACK - .36, LEDGE + .95, LEDGE + 1.0)
                for _ra, _rb in ((_a_, _dc_ - _hw - .12), (_dc_ + _hw + .12, _b_)):
                    box(tm, 'stone', fc, _ra - .05 if _ra == _a_ else _ra, _rb + .05 if _rb == _b_ else _rb, -BACK - .6, -BACK + .05, _WTOP, _WTOP + .15)
                    box(tm, 'stone', fc, _ra, _rb, -BACK - .55, -BACK + .04, LEDGE, LEDGE + .35)
                box(tm, 'stone', fc, _dc_ - _hw - .14, _dc_ + _hw + .14, -BACK - .6, -BACK + .05, _WTOP, _WTOP + .15)
                continue
            box(tm, 'brick', fc, _a_, _b_, -BACK - .5, -BACK, LEDGE, _WTOP)
            box(tm, 'stone', fc, _a_ - .05, _b_ + .05, -BACK - .6, -BACK + .05, _WTOP, _WTOP + .15)
            box(tm, 'stone', fc, _a_, _b_, -BACK - .55, -BACK + .04, LEDGE, LEDGE + .35)
    # the lip: a projecting stone course under the boarded fascia, with iron brackets beneath it (photograph)
    box(tm, 'stone', fc, u0c, u1c, 0, OVER, LIPZ - .2, LIPZ)
    nb_ = max(1, int((u1c - u0c) / 1.8))
    for k_ in range(nb_ + 1):
        uu = u0c + .2 + k_ * (u1c - u0c - .4) / nb_
        if abs(uu) < 3.1 + .65 + .3: continue                                                                        # Jon: the brackets must not interfere with the tunnel - none over the arch opening or its ring
        box(tm, 'iron', fc, uu - .03, uu + .03, 0, .05, LIPZ - .5, LIPZ - .2)                                      # plate against the wall
        _ns = 7                                                                                                      # Jon: half the walkway depth overhangs the tunnel mouth, carried on curved iron brackets
        for w0_, w1_, z0_, z1_ in [(.05 + (OVER * .95 - .05) * q_ / _ns, .05 + (OVER * .95 - .05) * (q_ + 1) / _ns + .04, -.5 + .3 * q_ / _ns, -.5 + .3 * (q_ + 1) / _ns + .1) for q_ in range(_ns)]:
            box(tm, 'iron', fc, uu - .03, uu + .03, w0_, w1_, LIPZ + z0_, LIPZ + z1_)                              # curved arm in steps up to the lip
    # doorway (between two windows) and windows in the upper wall: they open off the companionway; the door is bricked up by 1957 (Jon)
    # Jon, after the post-closure north-portal photograph: the back wall has one round-headed window left of centre (looking south) and a small square window right of it; no doorway
    if ERA != '1973': box(tm, 'door', fc, -2.4, -1.6, -BACK + .14, -BACK + .22, LEDGE + .8, LEDGE + 1.65)                                   # arched window: rectangle ...
    for _k in range(8 if ERA != '1973' else 0):                                                                      # ... and a half-round head
        _a0, _a1 = math.pi * _k / 8, math.pi * (_k + 1) / 8
        tm.tri('door', (*fc.pt(-2.0, -BACK + .22), LEDGE + 1.65), (*fc.pt(-2.0 + .4 * math.cos(_a0), -BACK + .22), LEDGE + 1.65 + .4 * math.sin(_a0)), (*fc.pt(-2.0 + .4 * math.cos(_a1), -BACK + .22), LEDGE + 1.65 + .4 * math.sin(_a1)))
        tm.tri('door', (*fc.pt(-2.0, -BACK + .22), LEDGE + 1.65), (*fc.pt(-2.0 + .4 * math.cos(_a1), -BACK + .22), LEDGE + 1.65 + .4 * math.sin(_a1)), (*fc.pt(-2.0 + .4 * math.cos(_a0), -BACK + .22), LEDGE + 1.65 + .4 * math.sin(_a0)))
    if ERA != '1973': box(tm, 'door', fc, 1.05, 1.85, -BACK + .14, -BACK + .22, LEDGE + 1.1, LEDGE + 1.9)                                    # small square window
    for l in (0,):
        tm.quad('stone', T(l, -Wt, ROAD), T(l + .5, -Wt, ROAD), T(l + .5, Wt, ROAD), T(l, Wt, ROAD))
        tm.quad('stone', T(l, -Wt, ROAD + .9), T(l, Wt, ROAD + .9), T(l + .5, Wt, ROAD + .9), T(l + .5, -Wt, ROAD + .9))
        tm.quad('stone', T(l, -Wt, ROAD), T(l, Wt, ROAD), T(l, Wt, ROAD + .9), T(l, -Wt, ROAD + .9))
        tm.quad('stone', T(l + .5, Wt, ROAD), T(l + .5, -Wt, ROAD), T(l + .5, -Wt, ROAD + .9), T(l + .5, Wt, ROAD + .9))
    # archivolt and dressings, each portal (1960s photographs + the pre-1938 photograph): projecting red-brick ring with stone voussoirs every
    # third course and a deep stone keystone, stone impost blocks, a stone plinth, brick pilasters with stone caps either side of the arch, quoins
    def tbox(mat, l0, l1, u0, u1, z0, z1):
        c = {(i, j, k): T((l0, l1)[i], (u0, u1)[j], (z0, z1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        tm.quad(mat, c[0, 0, 1], c[1, 0, 1], c[1, 1, 1], c[0, 1, 1]); tm.quad(mat, c[0, 0, 0], c[0, 1, 0], c[1, 1, 0], c[1, 0, 0])
        tm.quad(mat, c[0, 0, 0], c[1, 0, 0], c[1, 0, 1], c[0, 0, 1]); tm.quad(mat, c[1, 1, 0], c[0, 1, 0], c[0, 1, 1], c[1, 1, 1])
        tm.quad(mat, c[0, 1, 0], c[0, 0, 0], c[0, 0, 1], c[0, 1, 1]); tm.quad(mat, c[1, 0, 0], c[1, 1, 0], c[1, 1, 1], c[1, 0, 1])
    for sd_ in (-1, 1):                                                                              # Jon, after the north-portal photograph: a vertical strip of stone quoins at each end of the portal wall
        for _q, _z in enumerate(np.arange(D0 + .3, LEDGE - .2, .36)):
            _w = .6 if _q % 2 == 0 else .4
            tbox('stone', Lt - .1, Lt + .05, min(sd_ * (Wt - _w), sd_ * Wt), max(sd_ * (Wt - _w), sd_ * Wt), _z, _z + .33)
    for sd_ in ():                                                                                   # REMOVED (Jon 2026-12-20, 'looks stupid'): invented hedge/flower blocks over the south portal, in no photograph; garden over the south portal: a low hedge along the top edge and a flower bed behind it (DRESSING, invented)
        for (ua_, ub_) in ((4.6, 10.0),):
            pc_ = T(3.0, sd_ * (ua_ + ub_) / 2, 0); g_ = ground(pc_[0], pc_[1]) - .1
            tbox('hedge', 2.4, 3.2, min(sd_ * ua_, sd_ * ub_), max(sd_ * ua_, sd_ * ub_), g_, g_ + .9)
            tbox('foliage', 3.4, 5.4, min(sd_ * ua_, sd_ * ub_), max(sd_ * ua_, sd_ * ub_), g_, g_ + .25)
    if ERA == '1973':                                                                                  # diamond-mesh grille across the north arch (MW1973.jpg): flat ribbons, both sides
        _lg = Lt - .35
        for _u in np.arange(-R + .12, R - .05, .22):
            _top = spring + math.sqrt(max(R * R - _u * _u, 0)) - .05
            for _d in (-1, 1):
                _q = (T(_lg, _u, D0), T(_lg, _u + .03, D0), T(_lg, _u + .03, _top), T(_lg, _u, _top)); tm.quad('iron', *_q); tm.quad('iron', *_q[::-1])
        for _z in np.arange(D0 + .3, spring + R, .3):
            _h = math.sqrt(max(R * R - max(_z - spring, 0) ** 2, 0)) - .05
            _q = (T(_lg, -_h, _z), T(_lg, _h, _z), T(_lg, _h, _z + .03), T(_lg, -_h, _z + .03)); tm.quad('iron', *_q); tm.quad('iron', *_q[::-1])
    # south portal face: close the arch mouth with a dark tunnel void and a blue-brick wall either side up to garden level, so the portal reads as a clean tunnel mouth instead of a smeared earth bank
    _ztop = ROAD + .25; _lf = -.02
    _arcp = [(R * math.cos(math.pi - k * math.pi / 24), spring + R * math.sin(math.pi - k * math.pi / 24)) for k in range(25)]
    # (the dark 'door' void that used to close the arch is gone: the tunnel is open so it can be seen and flown through)
    for sd_ in (-1, 1):
        q_ = (T(_lf, sd_ * R, D0 - .25), T(_lf, sd_ * Wt, D0 - .25), T(_lf, sd_ * Wt, _ztop), T(_lf, sd_ * R, _ztop))
        tm.quad('bluebrick', *q_); tm.quad('bluebrick', *q_[::-1])
    for (u0_, z0_), (u1_, z1_) in zip(_arcp[:-1], _arcp[1:]):                                   # spandrel above the arch up to garden level
        q_ = (T(_lf, u0_, z0_), T(_lf, u1_, z1_), T(_lf, u1_, _ztop), T(_lf, u0_, _ztop))
        tm.quad('bluebrick', *q_); tm.quad('bluebrick', *q_[::-1])
    RW = .65                                                                                     # ring width (brick .4 + stone extrados .25)
    for l_ in (0.0, Lt):
        sgn = -1 if l_ == 0.0 else 1
        PRJ = .14
        NV = 25
        for k in range(NV):
            ang0, ang1 = math.pi - k * math.pi / NV, math.pi - (k + 1) * math.pi / NV
            keystone = (k == NV // 2)
            mat = 'stone' if keystone and False else 'bluebrick'          # plain dark arch ring: the 1957 photograph shows no red or stone banding
            r1 = R + RW + (.25 if keystone else 0)
            P = lambda r_, an, lo: T(l_ + sgn * lo, r_ * math.cos(an), spring + r_ * math.sin(an))
            quads = [(P(R, ang0, PRJ), P(r1, ang0, PRJ), P(r1, ang1, PRJ), P(R, ang1, PRJ)),     # face
                     (P(R, ang0, 0), P(R, ang0, PRJ), P(R, ang1, PRJ), P(R, ang1, 0)),             # intrados (soffit)
                     (P(r1, ang1, 0), P(r1, ang1, PRJ), P(r1, ang0, PRJ), P(r1, ang0, 0)),         # extrados
                     (P(R, ang0, 0), P(r1, ang0, 0), P(r1, ang0, PRJ), P(R, ang0, PRJ)),           # side joints
                     (P(r1, ang1, 0), P(R, ang1, 0), P(R, ang1, PRJ), P(r1, ang1, PRJ))]
            for qd in quads:
                tm.quad(mat, *qd); tm.quad(mat, *qd[::-1])
        for sd in (-1, 1):
            ua, ub = sorted((sd * R, sd * (R + RW)))
            lo, hi = (0, sgn * PRJ) if sgn > 0 else (sgn * PRJ, 0)
            tbox('stone', *( (l_, l_ + sgn * PRJ) ), ua - sd * .04, ub + sd * .04, D0, D0 + .45) if False else None
            tbox('stone', min(l_, l_ + sgn * (PRJ + .06)), max(l_, l_ + sgn * (PRJ + .06)), min(sd * R, sd * (R + RW + .2)), max(sd * R, sd * (R + RW + .2)), spring - .16, spring + .1)  # impost block
            if l_ == 0.0: continue                                                                           # south portal: plain blue-brick face, no red pilasters or quoins (Muse)
            pa, pb = (R + RW + .15), (R + RW + 1.05)                                                       # pilaster
            tbox('brick', min(l_, l_ + sgn * .22), max(l_, l_ + sgn * .22), min(sd * pa, sd * pb), max(sd * pa, sd * pb), D0 + .45, LEDGE - .3)
            tbox('stone', min(l_, l_ + sgn * .3), max(l_, l_ + sgn * .3), min(sd * (pa - .06), sd * (pb + .06)), max(sd * (pa - .06), sd * (pb + .06)), LEDGE - .3, LEDGE - .12)   # cap
            tbox('stone', min(l_, l_ + sgn * .3), max(l_, l_ + sgn * .3), min(sd * (pa - .06), sd * (pb + .06)), max(sd * (pa - .06), sd * (pb + .06)), D0, D0 + .45)               # base
            for zq in np.arange(D0 + .45, LEDGE - .3, .6):                                                  # quoins on the outer edge of the face
                ln = 1.0 if int((zq - D0) / .6) % 2 else .6
                uo = sd * Wt
                tbox('stone', min(l_, l_ + sgn * .1), max(l_, l_ + sgn * .1), min(uo, uo - sd * ln), max(uo, uo - sd * ln), zq, zq + .3)
        tbox('stone', min(l_, l_ + sgn * .1), max(l_, l_ + sgn * .1), -Wt, -(R + RW + 1.05) if False else -Wt, D0, D0)  if False else None
        tbox('stone', min(l_, l_ + sgn * .1), max(l_, l_ + sgn * .1), -Wt, -(R + RW + 1.2), D0, D0 + .45)           # plinth outboard of the pilasters
        tbox('stone', min(l_, l_ + sgn * .1), max(l_, l_ + sgn * .1), R + RW + 1.2, Wt, D0, D0 + .45)
    # Jon: fill the gaps round the north portal - the blue-brick face runs down below the plinth into the ground, and each side return runs back along the cutting edge
    for sd_ in (-1, 1):
        for (_x0, _x1) in ((R, Wt + .4),):
            q_ = (T(Lt - .03, sd_ * _x0, D0 - 4.0), T(Lt - .03, sd_ * _x1, D0 - 4.0), T(Lt - .03, sd_ * _x1, LEDGE - .2), T(Lt - .03, sd_ * _x0, LEDGE - .2))
            tm.quad('bluebrick', *q_); tm.quad('bluebrick', *q_[::-1])
        q_ = (T(Lt - 7.0, sd_ * (Wt + .4), D0 - 4.0), T(Lt, sd_ * (Wt + .4), D0 - 4.0), T(Lt, sd_ * (Wt + .4), LEDGE - .2), T(Lt - 7.0, sd_ * (Wt + .4), LEDGE - .2))
        tm.quad('bluebrick', *q_); tm.quad('bluebrick', *q_[::-1])
    for (u0_, z0_), (u1_, z1_) in zip(_arcp[:-1], _arcp[1:]):                                   # north spandrel above the arch up to the ledge
        q_ = (T(Lt - .03, u0_, z0_), T(Lt - .03, u1_, z1_), T(Lt - .03, u1_, LEDGE - .2), T(Lt - .03, u0_, LEDGE - .2))
        tm.quad('bluebrick', *q_); tm.quad('bluebrick', *q_[::-1])
    # post-WW2 photograph: the north arch has a distinct pale ring of voussoirs about 0.55 m wide (material not certain in black and white: stone assumed)
    _rr1 = R + .55
    _arc2 = [(_rr1 * math.cos(math.pi - k * math.pi / 24), spring + _rr1 * math.sin(math.pi - k * math.pi / 24)) for k in range(25)]
    for (ua_, za_), (ub_, zb_), (uc_, zc_), (ud_, zd_) in zip(_arcp[:-1], _arcp[1:], _arc2[1:], _arc2[:-1]):
        q_ = (T(Lt + .09, ua_, za_), T(Lt + .09, ub_, zb_), T(Lt + .09, uc_, zc_), T(Lt + .09, ud_, zd_))
        tm.quad('stone', *q_); tm.quad('stone', *q_[::-1])
    if os.environ.get('MW_LM'):                                                  # landmark dump for camera fitting against the photograph
        LM = {'tower_c': list(map(float, tw.c)), 'tower_d': list(map(float, tw.d)), 'tower_n': list(map(float, tw.n)), 'aN': list(map(float, aN)), 'nh': list(map(float, nh)), 'dh': list(map(float, dh)),
              'Lt': float(Lt), 'R': R, 'spring': spring, 'Wt': Wt, 'u0c': float(u0c), 'u1c': float(u1c), 'LEDGE': LEDGE, 'ROAD': ROAD, 'PT': PT, 'D0': D0, 'ground_tower': ground(*tw.c)}
        json.dump(LM, open(os.environ['MW_LM'], 'w'))
    # goods shed (survives) and the other yard buildings on the carved ground
    gs = Obb(fp['goods_shed']); z = ground(*gs.c)
    m = M('goods_shed', 'goods_shed', 'Maldon West goods shed (Maldon Metals Ltd, survives)', 'footprint measured; height inferred', FOOT + '46 x 14 m; the surviving building has a round window in the gable (not yet modelled).', era='1890s-present')
    prism(m, fp['goods_shed'], z, z + 4.2, 'brick'); gable(m, gs, z + 4.2, 2.5); DT.facade(m, fp['goods_shed'], z, z + 4.2, win=(.9, 1.2), spacing=5.0, sill=2.0, floors=1)   # long single-storey shed (Muse's evidence set); the footprint is the traced one
    for n, nm, typ, wh, rise in (('shed_office', 'Maldon West goods shed office', 'building', 3.0, 1.4), ('house_nw', 'House north-west of the yard', 'building', 5.0, 2.2), ('house_w2', 'House west of the yard', 'building', 5.0, 2.2),
                                 ('cottage', 'Railway cottages, Nos 105/107 Spital Road (pair)', 'building', 5.2, 2.3)):
        zz = min([ground(*Obb(fp[n]).c)] + [ground(float(q_[0]), float(q_[1])) for q_ in fp[n]]); m = M(n, typ, nm, 'footprint measured; height and roof inferred', FOOT + 'plain gabled box.')   # lowest ground under the footprint so none floats over cut ground
        prism(m, fp[n], zz, zz + wh, 'brick'); gable(m, Obb(fp[n]), zz + wh, rise); DT.facade(m, fp[n], zz, zz + wh, floors=2 if wh >= 5 else 1)
    # the pair of houses above the south portal, and the 1890s ground layout round them (mw_house.py)
    hs = mw_house.build(earcut)
    zh = min(ground(e - E0, n - N0) for e, n in list(mw_house.OUTLINE) + [tuple(hs.c)])    # base at the lowest ground under the outline so no corner floats on the cut ground
    hm = M('house_e', 'building', 'Pair of houses above the south portal', 'footprint from the 1890s map; heights and appearance photo-informed (today\'s views), inferred', FOOT + 'half-hipped tiled roof, two front gables, central chimney. East wing and back walls not seen clearly.', era='1890s-present')
    ym = M('house_e_boundaries', 'building', 'Boundaries of the house plot above the south portal', 'lines from the 1890s map; materials and heights inferred, road wall photo-informed (today\'s views)', FOOT + 'brick road wall and gate piers; other boundaries drawn as timber fences.', era='1890s-present')
    for (mat, drape), tris in hs.g.items():
        if drape and mat in ('road', 'ballast', 'grass'):
            continue                                                          # surfaces are painted into the ground texture
        for t in tris:
            (ym if drape else hm).tri(mat, *[(e - E0, n - N0, (ground(e - E0, n - N0) if drape else zh) + h) for e, n, h in t])
    sbo = Obb(fp['signal_box']); zz = ground(*sbo.c); m = M('signal_box', 'signal_box', 'Maldon West signal box', 'footprint measured; form and height from the Maldon East signal box photograph', FOOT + 'ECC survey puts the box at the east entrance of the tunnel. Drawn after the Maldon East box photograph: brick base, glazed timber cabin, slate roof, chimney, external stair.')
    fr_sb = Fr(sbo.c, sbo.d); west_ = -1 if (sbo.c[0] > np.interp(sbo.c[1], np.array(mwfp['axis'])[:, 1] - N0, np.array(mwfp['axis'])[:, 0] - E0)) else 1
    signal_box(m, fr_sb, L=min(6.4, sbo.L), W=min(4.2, sbo.W), z0=zz, board='nameboard_mw', front=west_ * (1 if fr_sb.n[0] < 0 else -1) * -1)
    zz = ground(*Obb(fp['weighing_machine']).c); m = M('weighing_machine', 'building', 'Maldon West weighing machine', 'footprint measured', FOOT + 'low platform.')
    prism(m, fp['weighing_machine'], zz, zz + .5, 'door', top='door')
    zz = ground(*Obb(fp['end_side_dock']).c); m = M('end_side_dock', 'building', 'Maldon West end and side loading dock', 'footprint measured; height inferred', FOOT + '1.1 m dock.')
    prism(m, fp['end_side_dock'], zz - .2, zz + 1.1, 'concrete', top='concrete')

    # ---- brick walls round every drop (Jon, 2026-12-13): parapets along the Spital Road deck edge, retaining walls along the platform backs ----
    from shapely.geometry import Polygon as _Poly, Point as _Pt, LineString as _Ls
    wm_ = M('drop_walls', 'building', 'Brick walls along the road edge and the platform backs', 'positions from the traced road edge and platform polygons; height 1.1 m, blue engineering brick over the tunnel (survey), red elsewhere, all estimated', FOOT + 'the Essex survey records a blue-brick wall on the east side of Spital Road above the south cutting; walls elsewhere are inferred from Jon\'s reading of the photographs, not measured.')
    def _wall(m, p0, p1, z0, z1, mat, th=.45):
        d_ = np.array(p1) - np.array(p0); Ln = np.hypot(*d_)
        if Ln < 1e-6: return
        d_ = d_ / Ln; n_ = np.array([-d_[1], d_[0]]) * th / 2
        def V(pp, sgn, z): return (pp[0] + sgn * n_[0], pp[1] + sgn * n_[1], z)
        a_, b_ = np.array(p0), np.array(p1)
        for q_ in ((V(a_, -1, z1), V(b_, -1, z1), V(b_, 1, z1), V(a_, 1, z1)),                       # top
                   (V(a_, -1, z0), V(b_, -1, z0), V(b_, -1, z1), V(a_, -1, z1)), (V(b_, 1, z0), V(a_, 1, z0), V(a_, 1, z1), V(b_, 1, z1)),
                   (V(a_, 1, z0), V(a_, -1, z0), V(a_, -1, z1), V(a_, 1, z1)), (V(b_, -1, z0), V(b_, 1, z0), V(b_, 1, z1), V(b_, -1, z1))):
            m.quad(mat, *q_); m.quad(mat, *q_[::-1])
    def _wall_run(m, pts, zfn, h, mat, outward, skip=None, minstep=1.0):
        """pts: dense polyline; zfn(x, y) -> (base, top); skip(x, y) -> True to leave a gap."""
        for a_, b_ in zip(pts[:-1], pts[1:]):
            mid = (np.array(a_) + np.array(b_)) / 2
            if skip and skip(*mid): continue
            z0, z1 = zfn(*mid)
            if z1 is None: continue
            _wall(m, a_, b_, z0, z1, mat)
            _wall(m, a_, b_, z1, z1 + .09, 'stone', th=.6)                                         # coping
    def _dense(poly, step=1.0, closed=True):
        out = []
        P_ = list(poly) + ([poly[0]] if closed else [])
        for a_, b_ in zip(P_[:-1], P_[1:]):
            L_ = math.hypot(b_[0] - a_[0], b_[1] - a_[1]); k_ = max(1, int(L_ / step))
            out.extend([(a_[0] + (b_[0] - a_[0]) * i / k_, a_[1] + (b_[1] - a_[1]) * i / k_) for i in range(k_)])
        if closed: out.append(out[0])
        return out
    _bld = [_Poly(fp[k]).buffer(2.5) for k in ('booking_office', 'stairs_west', 'stairs_east', 'house_e', 'house_nw', 'house_w2', 'cottage', 'signal_box', 'goods_shed', 'shed_office', 'weighing_machine') if k in fp and len(fp[k]) > 2]
    _tow = _Poly(fp['booking_office']).buffer(4.0) if 'booking_office' in fp else None
    rpoly = [(e - E0, n - N0) for e, n in mw_house.SURFACES['road']]
    rP = _Poly(rpoly); ccw_ = rP.exterior.is_ccw
    def _out_n(a_, b_):
        d_ = np.array(b_) - np.array(a_); d_ = d_ / (np.hypot(*d_) + 1e-9); n_ = np.array([d_[1], -d_[0]])
        return n_ if ccw_ else -n_
    def _road_z(x, y):
        pt_ = np.array([x, y]); nn_ = None
        # nearest polygon edge for the outward direction
        best = None
        for a_, b_ in zip(rpoly, rpoly[1:] + rpoly[:1]):
            dd = _Ls([a_, b_]).distance(_Pt(x, y))
            if best is None or dd < best[0]: best = (dd, a_, b_)
        n_ = _out_n(best[1], best[2]); outz = ground(*(pt_ + n_ * 2.2)); deck = ROAD - .02
        if any(b.contains(_Pt(x, y)) for b in _bld): return None, None
        if outz > deck - .5: return None, None                                                     # no drop here, no wall
        return min(outz, deck) - .6, deck + 1.1
    _tun_l, _tun_r = np.array(mwfp['axis']) - [E0, N0], None
    def _road_mat(x, y): return 'bluebrick' if OUTER_S - N0 - 4 <= y <= OUTER_N - N0 + 40 else 'brick'
    for kk in ('west_platform', 'east_platform'):
        if kk not in fp: continue
        pl = fp[kk]; PP = _Poly(pl); ccw2 = PP.exterior.is_ccw
        for a_, b_ in zip(pl, list(pl[1:]) + [pl[0]]):
            e_ = np.array(b_) - np.array(a_); Lq = np.hypot(*e_)
            if Lq < 6: continue
            mid = (np.array(a_) + np.array(b_)) / 2; _ax = lambda y_: float(np.interp(y_, ax[:, 1], ax[:, 0])); ax_x = _ax(mid[1]); dxd = (_ax(mid[1] + 2) - _ax(mid[1] - 2)) / 4.0
            tdir = np.array([dxd, 1.0]); tdir = tdir / np.hypot(*tdir); cosang = abs((e_ / Lq) @ tdir)
            if cosang < .92 or abs(mid[0] - ax_x) < 3.6: continue                                  # only the long back edges, not the track face or the ends
            nrm = np.array([e_[1], -e_[0]]) / Lq; nrm = nrm if ccw2 else -nrm
            for q_ in _dense([a_, b_], 1.0, closed=False)[:-1]:
                pass
            seg = _dense([a_, b_], 1.0, closed=False)
            for s0, s1 in zip(seg[:-1], seg[1:]):
                m_ = (np.array(s0) + np.array(s1)) / 2; gz = ground(*(m_ + nrm * 1.2))
                if gz < PT - .3: continue
                _wall(wm_, s0 + nrm * .2, s1 + nrm * .2, PT - 1.2, PT + 1.1, 'bluebrick'); _wall(wm_, s0 + nrm * .2, s1 + nrm * .2, PT + 1.1, PT + 1.19, 'stone', th=.6)
    # ---- Spital Road itself and the West Station Yard access road: continuous ribbons laid over the level decks (one mesh per tile) ----
    _bo = _Poly(fp['booking_office']).centroid if 'booking_office' in fp else None
    def lay_road(cl_, zr_m, tag, name, half, pave, walls=True, mat0='road', flare=None):
        tg_ = np.gradient(cl_, axis=0); tg_ = tg_ / np.hypot(tg_[:, 0], tg_[:, 1])[:, None]; nm_ = np.stack([-tg_[:, 1], tg_[:, 0]], 1)
        road_m = {t_: M(tag + '_' + t_, 'road', name + ' (%s tile)' % t_, 'line from the 25-inch map and the old road ridge in the LIDAR where mapped, else INFERRED; widths estimated', FOOT + 'continuous and level over the deck.') for t_ in ('sw', 'se', 'nw', 'ne')}
        _fl = np.ones(len(cl_)) if flare is None else np.asarray(flare, float)          # per-point width scale: the junction mouth flares out
        def _rp(i, off, dz): return (cl_[i, 0] + nm_[i, 0] * off * _fl[i], cl_[i, 1] + nm_[i, 1] * off * _fl[i], zr_m[i] + dz)
        for i in range(len(cl_) - 1):
            mx, my = (cl_[i] + cl_[i + 1]) / 2; mm = road_m[('n' if my >= 256 else 's') + ('e' if mx >= 256 else 'w')]; j = i + 1
            bands = [(-half, half, .05, mat0)] + ([(half, half + pave, .13, 'ballast'), (-half - pave, -half, .13, 'ballast')] if pave else [])
            for o0, o1, dz, mat in bands:
                q = (_rp(i, o0, dz), _rp(j, o0, dz), _rp(j, o1, dz), _rp(i, o1, dz)); mm.quad(mat, *q); mm.quad(mat, *q[::-1])
            if pave:
                for o in (half, -half):
                    q = (_rp(i, o, .05), _rp(j, o, .05), _rp(j, o, .13), _rp(i, o, .13)); mm.quad('stone', *q); mm.quad('stone', *q[::-1])
        if not walls: return
        edge = half + pave + .6
        for sd_ in (-1, 1):                                                                                 # brick walls where the ground falls away outside the road
            segs_ = []
            for i in range(0, len(cl_) - 1):
                x0_, y0_ = cl_[i] + nm_[i] * sd_ * edge; x1_, y1_ = cl_[i + 1] + nm_[i + 1] * sd_ * edge
                mid_ = np.array([(x0_ + x1_) / 2, (y0_ + y1_) / 2]); ok_ = True
                if any(b.contains(_Pt(*mid_)) for b in _bld) or not (3 < mid_[0] < 509 and 3 < mid_[1] < 509): ok_ = False
                elif _bo is not None and _bo.distance(_Pt(*mid_)) < 17: ok_ = False                          # the booking office forecourt stays open to the road
                elif tag == 'spital_road' and math.hypot(mid_[0] - 205.5, mid_[1] - 195) < 9: ok_ = False      # the yard access road joins here
                outz = ground(*(mid_ + nm_[i] * sd_ * 2.0))
                if ok_ and outz > zr_m[i] - .5: ok_ = False
                segs_.append([ok_, (x0_, y0_), (x1_, y1_), outz, i])
            # Jon: consistent brickwork - one unbroken wall, not bits: close short gaps (ground flicker) and drop stubs shorter than 6 segments
            k_ = 0
            while k_ < len(segs_):
                if not segs_[k_][0]:
                    j_ = k_
                    while j_ < len(segs_) and not segs_[j_][0]: j_ += 1
                    if 0 < k_ and j_ < len(segs_) and j_ - k_ <= 6 and not any(not (3 < c_[1][0] < 509 and 3 < c_[1][1] < 509) for c_ in segs_[k_:j_]):
                        for c_ in segs_[k_:j_]:
                            c_[0] = True; c_[3] = min(segs_[k_ - 1][3], segs_[j_][3])
                    k_ = j_
                else: k_ += 1
            k_ = 0
            while k_ < len(segs_):
                if segs_[k_][0]:
                    j_ = k_
                    while j_ < len(segs_) and segs_[j_][0]: j_ += 1
                    if j_ - k_ < 6:
                        for c_ in segs_[k_:j_]: c_[0] = False
                    k_ = j_
                else: k_ += 1
            for ok_, p0_, p1_, outz, i in segs_:
                if not ok_: continue
                _wall(wm_, p0_, p1_, min(outz, zr_m[i]) - .6, zr_m[i] + .13 + .95, 'bluebrick'); _wall(wm_, p0_, p1_, zr_m[i] + 1.08, zr_m[i] + 1.17, 'stone', th=.6)
    lay_road(SPITAL['cl'], SPITAL['z'], 'spital_road', 'Spital Road', ROAD_HALF, 0.0)       # Jon: no pavements (none there)
    try:
        from shapely.geometry import Polygon as _SP, LineString as _SL
        _ov = _SL(SPITAL['cl']).buffer(2.8).intersection(_SP(fp['booking_office']).buffer(1.5))
        print('ROAD/OFFICE overlap area (office+1.5 m):', round(_ov.area, 2), 'dist', round(_SL(SPITAL['cl']).distance(_SP(fp['booking_office'])), 2))
    except Exception as e_: print('overlap check failed', e_)
    _ls = np.arange(len(SPITAL['lane']), dtype=float); _fl_lane = 1 + 2.2 * np.clip(1 - _ls / 22.0, 0, 1) ** 1.3      # the map shows a mouth about 13 m wide where the lane leaves Spital Road, narrowing to about 4 m within 22 m
    _dr = np.min(np.hypot(SPITAL['lane'][:, None, 0] - SPITAL['cl'][None, :, 0], SPITAL['lane'][:, None, 1] - SPITAL['cl'][None, :, 1]), axis=1)
    _im = int(np.argmin(_dr)); _i0 = _im + int(np.argmax(_dr[_im:] > 2.4))                                                                     # start laying at the road edge, not across the carriageway
    _lz = SPITAL['lane_z'] + .3 * np.sin(np.pi * np.clip(_ls / 14.0, 0, 1))
    lay_road(SPITAL['lane'][_i0:], _lz[_i0:], 'yard_access_road', 'West Station Yard access road', 1.8, 0.0, walls=False, mat0='earth', flare=_fl_lane[_i0:])
    lay_road(SPITAL['spur'], SPITAL['spur_z'] + .02, 'yard_spur_road', 'Hairpin spur to the W.M yard', 1.4, 0.0, walls=False, mat0='earth')
    # cottages 101-107 Spital Road: two pairs fronting the road on its west side (Muse's brief: red brick, rendered upper storeys, tile-hung gables,
    # engineering-brick front walls). Positions along the road and depths are INVENTED; the old single 'cottage' footprint is replaced by these.
    cl_s = SPITAL['cl']; cm_ = M('cottages_spital', 'building', 'Cottages 101-107 Spital Road (two pairs)', 'INVENTED positions along the road; form from Muse\'s evidence notes', FOOT + 'two semi-detached pairs, 5.2 m high, slate roof, rendered upper storey (tile-hung gables not modelled), blue-brick front walls.', era='1889-1957')
    for yc_ in (205.0, 222.0):
        k_ = int(np.argmin(np.abs(cl_s[:, 1] - yc_))); c_ = cl_s[k_]; t_ = cl_s[min(k_ + 3, len(cl_s) - 1)] - cl_s[max(k_ - 3, 0)]; t_ = t_ / np.hypot(*t_); n_ = np.array([-t_[1], t_[0]])
        if n_[0] > 0: n_ = -n_                                                                       # west side of the road
        f0, f1 = 5.9, 5.9 + 7.0; L2 = 6.0
        poly_c = [tuple(c_ + n_ * f0 - t_ * L2), tuple(c_ + n_ * f0 + t_ * L2), tuple(c_ + n_ * f1 + t_ * L2), tuple(c_ + n_ * f1 - t_ * L2)]
        zz = min(ground(*q_) for q_ in poly_c + [tuple(c_ + n_ * (f0 - 1.0))]); zz = max(zz, min(SPITAL['z'][k_] - 2.5, zz + 1.5))
        zb_ = min(ground(*q_) for q_ in poly_c) - 3.0
        prism(cm_, poly_c, zb_, zz + 5.2, 'brick'); gable(cm_, Obb(poly_c), zz + 5.2, 2.3)
        fr_c = Fr(c_ + n_ * f0, t_)                                                                  # frontage frame: render band on the upper storey, door and windows
        box(cm_, 'roughcast', fr_c, -L2, L2, -.04, .0, zz + 2.7, zz + 5.2) if False else None
        for sd_ in (-1, 1):
            for uu_ in (sd_ * 1.0, sd_ * 3.9):
                box(cm_, 'glass', fr_c, uu_ - .5, uu_ + .5, -.06, .02, zz + 3.3, zz + 4.5); box(cm_, 'glass', fr_c, uu_ - .5, uu_ + .5, -.06, .02, zz + 1.0, zz + 2.2)
            box(cm_, 'door', fr_c, sd_ * 2.5 - .5, sd_ * 2.5 + .5, -.06, .02, zz, zz + 2.1)
        for k2_ in (0,):
            fr_r = Fr(c_ + n_ * (f0 + .01), t_)
            for lo_, hi_ in ((-L2, 0), (0, L2)):
                box(cm_, 'plaster', fr_r, lo_ + .05, hi_ - .05, -.04, .0, zz + 2.9, zz + 5.0)           # rendered upper storey
        fw_ = Fr(c_ + n_ * (f0 - 1.2), t_)
        box(cm_, 'bluebrick', fw_, -L2 - .5, L2 + .5, -.2, .2, zz - .3, zz + 1.0); box(cm_, 'stone', fw_, -L2 - .55, L2 + .55, -.26, .26, zz + 1.0, zz + 1.1)   # engineering-brick front wall with coping
    # ---- track: single through the yard and tunnel, two roads through the station, single again north of the platforms (Jon), with points at both throats ----
    ax2 = np.array(mwfp['axis']) - [E0, N0]
    def axz(y):
        return float(RZ_N(y + N0))
    def axx(y): return float(np.interp(y, ax2[:, 1], ax2[:, 0]))
    def frame_at(y):
        dxdy = np.interp(y + .5, ax2[:, 1], ax2[:, 0]) - np.interp(y - .5, ax2[:, 1], ax2[:, 0]); nn = math.hypot(dxdy, 1.0)
        return 1.0 / nn, -dxdy / nn                                                                  # unit normal pointing east
    OUT_S_, OUT_N_ = OUTER_S - N0, OUTER_N - N0
    RAMP, SPACING = 20.0, 2.3
    Y_MERGE = 490.0                                                                                    # the platforms end near y 491; the roads are single again by Y_MERGE + RAMP (y 510, inside the West tiles)
    sm = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    NORTH_MERGE = (ERA in ('1953', '1957', '1973', 'later'))                                           # the double track ran north to Maldon East at its peak; singled by 1953 (Jon 2026-12-21; MW-H11 shows the two roads merging just past the platform ends)
    # the two roads sit centred in the gap between the platform faces (traced), not on the snapped axis, so neither is absorbed by a platform
    def _cross(P_, y):
        xs_ = []
        for i_ in range(len(P_)):
            a_, b_ = P_[i_], P_[(i_ + 1) % len(P_)]
            if (a_[1] - y) * (b_[1] - y) < 0:
                xs_.append(a_[0] + (y - a_[1]) / (b_[1] - a_[1]) * (b_[0] - a_[0]))
        return sorted(xs_)
    _ys = np.arange(OUT_N_ - 40, 492.0, 1.0); _sh = []; _fw = []; _fe = []
    for y_ in _ys:
        w_, e_ = _cross(fp['west_platform'], y_), _cross(fp['east_platform'], y_)
        _sh.append(((w_[-1] + e_[0]) / 2 - axx(y_)) if (w_ and e_) else np.nan); _fw.append(w_[-1] if w_ else np.nan); _fe.append(e_[0] if e_ else np.nan)
    _sh = np.array(_sh); _ok = ~np.isnan(_sh)
    _sh = np.interp(_ys, _ys[_ok], _sh[_ok]); _sh = np.convolve(np.pad(_sh, 6, mode='edge'), np.ones(13) / 13, mode='valid')
    SP_PLAT = 1.635
    _fwA = np.nan_to_num(np.array(_fw), nan=-1e9); _feA = np.nan_to_num(np.array(_fe), nan=1e9)
    _axA = np.array([axx(y_) for y_ in _ys]); _loA = _fwA + SP_PLAT + 1.3 + .3; _hiA = _feA - SP_PLAT - 1.3 - .3     # Jon: a platform must never overlie the sleepers: sleeper ends keep 0.3 m clear of both platform faces
    _okA = (np.abs(_fwA) < 1e8) & (np.abs(_feA) < 1e8) & (_loA <= _hiA)
    _cv = _sh * sm((_ys - _ys[0]) / 60.0)
    for _it in range(4):                                                                              # clamp, then smooth, so the rails keep clear without wobbling
        _c = np.where(_okA, np.clip(_axA + _cv, _loA, _hiA), _axA + _cv) - _axA
        _cv = np.convolve(np.pad(_c, 20, mode="edge"), np.ones(41) / 41, mode='valid')
    _cv = np.where(_okA, np.clip(_axA + _cv, _loA, _hiA) - _axA, _cv)
    if PLAT_STRAIGHT:                                                                                 # Jon: the tracks were straight - the platform mid-line is one straight line, so the track runs on it
        _cv = np.where(_ys <= 495.0, PLAT_STRAIGHT['a'] + PLAT_STRAIGHT['b'] * _ys - _axA, _cv)
    _cv = _cv * sm((_ys - OUT_N_) / 25.0)                                                            # Jon: sleepers clashed with the tunnel wall - the track stays on the bore axis inside the tunnel and only starts to shift once it is out of the north mouth
    _cv = np.where(_okA, np.clip(_axA + _cv, _loA, _hiA) - _axA, _cv)
    def centre_shift(n_):
        y_ = n_ - N0
        if y_ <= _ys[0] or y_ >= 492.0 + 45: return 0.0
        return float(np.interp(y_, _ys, _cv)) * float(1 - sm((y_ - 492.0) / 45.0))      # eases back onto the map axis over 45 m beyond the platform ends, no kink
    def road_off(s_, n_): return centre_shift(n_) + s_ * SP_PLAT * ((1 - sm((n_ - (Y_MERGE + N0)) / RAMP)) if NORTH_MERGE else 1.0)
    def line(y0, y1, off_fn, step=1.0):
        pts = []
        for y in np.arange(y0, y1, step):
            nx_, ny_ = frame_at(y); o = off_fn(y + N0); pts.append((axx(y) + nx_ * o, y + ny_ * o, axz(y)))
        return np.array(pts)
    pieces = {'single': ([((lambda n_: 0.0), (Y_MERGE + RAMP, 540))] if NORTH_MERGE else []),
              'road_w': [((lambda n_: road_off(-1, n_)), (OUT_S_, (Y_MERGE + RAMP) if NORTH_MERGE else 540))], 'road_e': [((lambda n_: road_off(1, n_)), (OUT_S_, (Y_MERGE + RAMP) if NORTH_MERGE else 540))]}
    if os.environ.get('MW_TRACKDBG'):
        for _nm, _fn in (('road_w', lambda n_: road_off(-1, n_)), ('road_e', lambda n_: road_off(1, n_))):
            _l = line(OUT_S_ - 3, OUT_S_ + 12, _fn, 3.0); print('ROAD', _nm, [tuple(np.round(q[:2], 2)) for q in _l], 'z', np.round(_l[:, 2], 2))
    for tname, (ox, oy) in {'sw': (0, 0), 'se': (256, 0), 'nw': (0, 256), 'ne': (256, 256)}.items():
        def clip(P_):
            m_ = (P_[:, 0] >= ox - 2) & (P_[:, 0] < ox + 258) & (P_[:, 1] >= oy - 2) & (P_[:, 1] < oy + 258); return P_[m_]
        for pn, items in pieces.items():
            trk = Mesh('track_' + tname + '_' + pn); nsl = 0
            for fn, (y0, y1) in items:
                P_full = line(max(0, y0), y1, fn); _chf = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P_full[:, :2], axis=0).T))])
                _mk = (P_full[:, 0] >= ox - 2) & (P_full[:, 0] < ox + 258) & (P_full[:, 1] >= oy - 2) & (P_full[:, 1] < oy + 258); P_ = P_full[_mk]
                if len(P_) > 3:
                    DT.add_track(trk, P_, phase=(-float(_chf[np.argmax(_mk)])) % 0.8); nsl += len(P_)
            if nsl:
                REC['track_' + tname + '_' + pn] = {'mesh': trk, 'type': 'track', 'name': {'single': 'Maldon West single line north of the platforms (later era)', 'road_w': 'Maldon West station west road', 'road_e': 'Maldon West station east road'}[pn] + f' ({tname.upper()} tile)',
                                                    'confidence': 'line from the 1890s map (about 1-2 m); two tracks through the tunnel and the station (Jon, from the 1960s photograph and the map: two sets of rails 3.3 m apart at the mouth), double on to Maldon East at the peak (ECC survey)', 'notes': 'Two tracks through the tunnel (3.27 m centres) and the platforms (flaring to 4.6 m) and on north to Maldon East. South of the tunnel mouth the east track curves away as the main line and the west track runs on as the yard siding. After the LNER singled the line (1923-24) the roads merged north of the platforms (build with MW_ERA=later). The yard sidings are separate.', 'parent': None, 'era': '1889-1957'}
    # points at both throats: switch blades, stretcher bars, frog, check rails, a lever stand and rodding
    def tfrac(v):                                                                                      # inverse of the smoothstep ramp
        lo_, hi_ = 0.0, 1.0
        for _ in range(40):
            mid = (lo_ + hi_) / 2
            if mid * mid * (3 - 2 * mid) < v: lo_ = mid
            else: hi_ = mid
        return (lo_ + hi_) / 2
    l_frog = RAMP * tfrac((gauge_h := .7175) / SPACING)
    for tname, (ox, oy) in {'sw': (0, 0), 'se': (256, 0), 'nw': (0, 256), 'ne': (256, 256)}.items():
        pm = Mesh('points_' + tname); got_ = 0
        for ya, dirn in (((Y_MERGE + RAMP, -1.0),) if NORTH_MERGE else ()):                  # points only where the roads merge north of the platforms (later era); at the peak the line is double throughout
            if not (oy <= ya < oy + 256 and ox <= axx(ya) < ox + 256):
                continue
            def P(l, lat):
                y = ya + dirn * l; nx_, ny_ = frame_at(y); return (axx(y) + nx_ * lat, y + ny_ * lat)
            def ofs(l): return SPACING * float(sm(l / RAMP))
            zz = axz(ya) + .16
            for s_ in (-1, 1):                                                                         # switch blades: inner rail of each road, tapering over 5.5 m
                for l in np.arange(0, 5.5, .55):
                    a0, b0 = P(l, s_ * (ofs(l) - gauge_h)), P(l + .55, s_ * (ofs(l + .55) - gauge_h)); w0, w1 = .035 + .03 * (l / 5.5), .035 + .03 * ((l + .55) / 5.5)
                    nxa = np.array(frame_at(ya + dirn * l)); 
                    pm.quad('steel', (a0[0] - w0 * nxa[0], a0[1] - w0 * nxa[1], zz + .01), (b0[0] - w1 * nxa[0], b0[1] - w1 * nxa[1], zz + .01), (b0[0] + w1 * nxa[0], b0[1] + w1 * nxa[1], zz + .01), (a0[0] + w0 * nxa[0], a0[1] + w0 * nxa[1], zz + .01))
            for l in (1.2, 3.6):                                                                       # stretcher bars between the blades
                nxa = frame_at(ya + dirn * l); fr_ = Fr(P(l, 0.0), (nxa[0], nxa[1])); wdt = max(.45, ofs(l) - gauge_h + .1)
                box(pm, 'iron', fr_, -wdt, wdt, -.05, .05, zz - .05, zz)
            nxa = frame_at(ya + dirn * l_frog); fr_ = Fr(P(l_frog + .4, 0.0), (nxa[0], nxa[1]))
            box(pm, 'steel', fr_, -.15, .15, -.8, .8, zz - .08, zz + .01)                                  # frog (the vee block)
            for s_ in (-1, 1):                                                                         # check rails opposite the frog
                for l in np.arange(l_frog - 1.5, l_frog + 2.0, .5):
                    nxa2 = np.array(frame_at(ya + dirn * l)); a0 = P(l, s_ * (ofs(l) + gauge_h - .09)); b0 = P(l + .5, s_ * (ofs(l + .5) + gauge_h - .09))
                    pm.quad('steel', (a0[0] - .03 * nxa2[0], a0[1] - .03 * nxa2[1], zz), (b0[0] - .03 * nxa2[0], b0[1] - .03 * nxa2[1], zz), (b0[0] + .03 * nxa2[0], b0[1] + .03 * nxa2[1], zz), (a0[0] + .03 * nxa2[0], a0[1] + .03 * nxa2[1], zz))
            nxa = frame_at(ya + dirn * 7.5); frl = Fr(P(7.5, 0.0), (nxa[0], nxa[1]))
            box(pm, 'iron', frl, -.18, .18, -.18, .18, zz - .16, zz + .75); box(pm, 'timber', frl, -.25, .25, -.25, .25, zz - .16, zz - .05)                      # lever stand
            nxa = frame_at(ya + dirn * 4.0); frr = Fr(P(4.0, 0.0), (nxa[0], nxa[1]))
            box(pm, 'iron', frr, -.03, .03, min(0.0, 3.5 * dirn), max(0.0, 3.5 * dirn), zz - .13, zz - .08)                                                       # rodding from the stand to the blades
            got_ += 1
        if got_:
            REC['points_' + tname] = {'mesh': pm, 'type': 'points', 'name': f'Maldon West station throat points ({tname.upper()} tile)', 'confidence': 'INFERRED: standard symmetrical points where the two roads meet the single line; exact positions and the signalling are not known',
                                      'status': 'hypothesis', 'notes': 'Switch blades, stretcher bars, frog, check rails, a lever stand and rodding at each end of the double-track section. The merge geometry is a smooth 22 m ramp.', 'parent': None, 'era': '1889-1957'}
    # ---- the yard: the main line and sidings read from the 1890s map, a few wagons for scale, and the goods shed detailed from the photograph ----
    ytr = yard_tracks()
    for _yk, _fn in (('siding_west', lambda n_: road_off(-1, n_)), ('main', lambda n_: road_off(1, n_))):         # Jon: the track out of the south portal must join up: the two yard tracks start exactly where the tunnel tracks end, on the same line and heading, and ease into the map line over 45 m
        rl_ = line(OUT_S_, OUT_S_ + 6.0, _fn, 3.0); sr_ = (rl_[1][0] - rl_[0][0]) / (rl_[1][1] - rl_[0][1])
        pl_ = ytr[_yk]; sgm = np.hypot(*np.diff(pl_, axis=0).T); ccm = np.concatenate([[0], np.cumsum(sgm)]); tm_ = np.arange(0, ccm[-1], 1.0)
        D_ = np.stack([np.interp(tm_, ccm, pl_[:, 0]), np.interp(tm_, ccm, pl_[:, 1])], 1)
        sy_ = (D_[3][0] - D_[0][0]) / (D_[3][1] - D_[0][1]); xr_ = rl_[0][0] + sr_ * (D_[0][1] - rl_[0][1]); dx0_ = xr_ - D_[0][0]; LH_ = 45.0
        for q_ in range(len(D_)):
            t_ = OUT_S_ - D_[q_][1]; s_ = t_ / LH_
            if t_ < 0 or s_ >= 1: continue
            D_[q_][0] += dx0_ * (2 * s_ ** 3 - 3 * s_ ** 2 + 1) - (sr_ - sy_) * LH_ * (s_ ** 3 - 2 * s_ ** 2 + s_)
        ytr[_yk] = np.vstack([[rl_[0][0], float(OUT_S_)], D_[D_[:, 1] < OUT_S_ - .5]])
    for tname, (ox, oy) in {'sw': (0, 0), 'se': (256, 0), 'nw': (0, 256), 'ne': (256, 256)}.items():          # all four tiles: the yard tracks start at the south portal (y~301), which is in the northern tiles
        for k, pl in ytr.items():
            ytm = Mesh('yard_track_' + tname + '_' + k)
            sg = np.hypot(*np.diff(pl, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); t_ = np.arange(0, cc[-1], 1.0)
            P_ = np.stack([np.interp(t_, cc, pl[:, 0]), np.interp(t_, cc, pl[:, 1]), RZ_N(np.interp(t_, cc, pl[:, 1]) + N0)], 1)
            _mk = (P_[:, 0] >= ox - 2) & (P_[:, 0] < ox + 258) & (P_[:, 1] >= oy - 2) & (P_[:, 1] < oy + 258); _i0 = int(np.argmax(_mk)); P_ = P_[_mk]
            if len(P_) > 6:
                DT.add_track(ytm, P_, phase=-float(_i0) % 0.8)
            if ytm.count():
                REC['yard_track_' + tname + '_' + k] = {'mesh': ytm, 'type': 'track', 'name': f'Maldon West yard: {k.replace("_", " ")} ({tname.upper()} tile)', 'confidence': 'INFERRED from the 1890s map: number, spacing and points of the sidings uncertain',
                                                        'status': 'hypothesis', 'notes': 'Read by eye from the 25-inch map; at the tunnel mouth two sets of rails 3.3 m apart, the east one curving away as the main line to Woodham Ferrers and the west one running on as the yard siding (Jon). Points are not modelled. The BR-era sketch gives two 1080 ft sidings, a 486 ft shed road and a 105 ft dock road (see refmaterial/Maldon/MWSketch.jpg).', 'parent': None, 'era': '1889-1959'}
    # open wagons on the west siding (dressing, to give scale; positions invented)
    pl = ytr['siding_west']; sg = np.hypot(*np.diff(pl, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)])
    wg = {'sw': Mesh('wagons_sw'), 'se': Mesh('wagons_se')}
    for sv in (190, 150, 112):
        i_ = int(np.argmin(np.abs(pl[:, 1] - sv))); i2 = min(len(pl) - 1, i_ + 1); i1 = max(0, i_ - 1)
        c0 = np.array([np.interp(sv, pl[::-1, 1], pl[::-1, 0]), sv]); dv = pl[i1] - pl[i2]; fr = Fr(c0, dv)
        tn = 'se' if c0[0] >= 256 else 'sw'; w_ = wg[tn]
        z0 = float(RZ_N(sv + N0)) + .05
        box(w_, 'iron', fr, -3.4, 3.4, -1.15, 1.15, z0 + .55, z0 + .85)                                 # underframe
        for sd in (-1, 1):
            box(w_, 'timber', fr, -3.4, 3.4, sd * 1.2 - .05, sd * 1.2 + .05, z0 + .85, z0 + 1.95)         # sides
        for sd in (-1, 1):
            box(w_, 'timber', fr, sd * 3.4 - .05, sd * 3.4 + .05, -1.2, 1.2, z0 + .85, z0 + 1.95)         # ends
        for u_ in (-2.0, 2.0):
            for sd in (-1, 1):
                box(w_, 'iron', fr, u_ - .45, u_ + .45, sd * .72 - .06, sd * .72 + .06, z0 + .0, z0 + .9)  # wheels (blocks)
    for tn, w_ in wg.items():
        if w_.count():
            REC['wagons_' + tn] = {'mesh': w_, 'type': 'rolling_stock', 'name': 'Open goods wagons on the west siding', 'confidence': 'DRESSING: typical period wagons placed for scale; not from a source', 'status': 'hypothesis',
                                   'notes': 'Three plain open wagons, invented positions. Safe to delete.', 'parent': None, 'era': '1889-1959'}
    # goods shed, detailed from weststationgoodsshed1.jpg (the surviving building): brick pilasters, arched bays, stone string course, round window in a stone ring
    gs_ = Obb(fp['goods_shed']); zs = ground(*gs_.c); gm = REC['goods_shed']['mesh']; WH_ = 4.2
    esd = 1 if gs_.pt(0, gs_.W / 2)[0] > gs_.pt(0, -gs_.W / 2)[0] else -1
    def arch_head(mesh, mat, w_c, u_face, z_spring, r, face_sign):
        c0 = gs_.pt(u_face, w_c); disc(mesh, mat, (c0[0], c0[1], z_spring), (gs_.n[0], gs_.n[1]), 1, r, n=12, face=face_sign)
    Lh_, Wh_ = gs_.L / 2, gs_.W / 2
    for sd in (-1, 1):
        box(gm, 'brick', gs_, Lh_, Lh_ + .22, sd * (Wh_ - .45) - .45, sd * (Wh_ - .45) + .45, zs, zs + WH_ + .6)
    box(gm, 'stone', gs_, Lh_, Lh_ + .12, -Wh_, Wh_, zs + WH_ - .15, zs + WH_ + .05)
    wl = -Wh_ + 2.6
    box(gm, 'door', gs_, Lh_, Lh_ + .1, wl - 1.7, wl + 1.7, zs, zs + 3.6); arch_head(gm, 'door', wl, Lh_ + .1, zs + 3.6, 1.7, +1)
    box(gm, 'stone', gs_, Lh_, Lh_ + .14, wl - 1.85, wl - 1.7, zs, zs + 3.6); box(gm, 'stone', gs_, Lh_, Lh_ + .14, wl + 1.7, wl + 1.85, zs, zs + 3.6)
    wr = Wh_ - 2.6
    box(gm, 'stone', gs_, Lh_, Lh_ + .08, wr - 1.5, wr + 1.5, zs + .6, zs + .75)
    box(gm, 'glass', gs_, Lh_, Lh_ + .1, wr - .7, wr + .7, zs + 1.5, zs + 3.0); arch_head(gm, 'glass', wr, Lh_ + .1, zs + 3.0, .7, +1)
    top = gs_.pt(Lh_ + .42, 0); disc(gm, 'stone', (top[0], top[1], zs + WH_ + 1.4), (gs_.n[0], gs_.n[1]), 1, .8, face=+1)
    disc(gm, 'glass', (top[0] + gs_.d[0] * .03, top[1] + gs_.d[1] * .03, zs + WH_ + 1.4), (gs_.n[0], gs_.n[1]), 1, .58, face=+1)
    nb = 6; step = gs_.L / nb
    for k in range(nb + 1):
        u_ = -Lh_ + k * step
        box(gm, 'brick', gs_, u_ - .3, u_ + .3, esd * Wh_, esd * (Wh_ + .2), zs, zs + WH_ + .3) if esd > 0 else box(gm, 'brick', gs_, u_ - .3, u_ + .3, -Wh_ - .2, -Wh_, zs, zs + WH_ + .3)
    for k in range(nb):
        uc = -Lh_ + (k + .5) * step
        lo_, hi_ = (Wh_, Wh_ + .1) if esd > 0 else (-Wh_ - .1, -Wh_)
        if k % 2 == 1:
            box(gm, 'door', gs_, uc - 1.3, uc + 1.3, lo_, hi_, zs, zs + 3.4)
        else:
            box(gm, 'glass', gs_, uc - .6, uc + .6, lo_, hi_, zs + 1.4, zs + 3.7)
            box(gm, 'stone', gs_, uc - .8, uc + .8, lo_, hi_ + .04, zs + 1.25, zs + 1.4)
    REC['goods_shed']['notes'] += ' Detailed from weststationgoodsshed1.jpg (the surviving building, Maldon Metals): corner and bay pilasters, stone string course, a wide arched opening and a blind arch with a window in the gable, round window in a stone ring, six bays along the siding side. Bay widths and the number of bays are estimates; the photograph is of a modern view.'
    def _plat_back(nm_, y_):                                                                                  # Jon: lamps and boards stand on the platform itself - found from the platform's own cross-section, not its tilted bounding box
        xs_ = _xs(fp[nm_], y_)
        return (xs_[0], xs_[-1]) if len(xs_) >= 2 else None
    for nm in ('west_platform', 'east_platform'):                                                              # lamps along the platforms
        lm = Mesh('lamps_' + nm); wst = nm == 'west_platform'
        for y_l in (484.0, 466.0, 448.0, 430.0, 412.0):
            pb = _plat_back(nm, y_l)
            if pb is None: continue
            c0 = np.array([pb[0] + .55 if wst else pb[1] - .55, y_l])
            box(lm, 'iron', Obb([c0 + (-.06, -.06), c0 + (.06, -.06), c0 + (.06, .06), c0 + (-.06, .06)]), -.06, .06, -.06, .06, PT, PT + 3.2)
            box(lm, 'glass', Obb([c0 + (-.2, -.2), c0 + (.2, -.2), c0 + (.2, .2), c0 + (-.2, .2)]), -.2, .2, -.2, .2, PT + 3.2, PT + 3.6)
        REC['lamps_' + nm] = {'mesh': lm, 'type': 'lamp', 'name': 'Maldon West ' + nm.replace('_', ' ') + ' lamps', 'confidence': 'inferred', 'notes': 'Platform lamps every 18 m (guessed spacing and type).', 'parent': nm, 'era': '1889-1957'}


    # ---- the line at its peak (about 1910): hanging baskets, nameboards, benches, platform props, painted valances and fences ----
    def ngon(cx, cy, r, n=8):
        return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    def basket(m, x, y, z, k):
        prism(m, ngon(x, y, .2), z - .2, z, 'wire', top='foliage')                                   # wire bowl, planted
        for j in range(3):                                                                           # flowers
            a_ = 2 * math.pi * j / 3 + k
            fx, fy = x + .12 * math.cos(a_), y + .12 * math.sin(a_)
            box(m, ('flower_red', 'flower_white', 'flower_purple')[(j + k) % 3], Fr((fx, fy), (1, 0)), -.07, .07, -.07, .07, z, z + .16)
    for n_, nm_ in (('west_canopy', 'Maldon West west platform hanging baskets'), ('east_canopy', 'Maldon West east platform hanging baskets')):
        bm = Mesh('baskets'); cnt = 0
        for idx, (px, py, inward) in enumerate(CAN_POSTS.get(n_, [])):
            if idx % 2: continue
            post = np.array([px, py]); bc = post + inward * .5
            box(bm, 'iron', Fr(post + inward * .25, inward), -.25, .25, -.02, .02, PT + 3.1, PT + 3.16)                                  # bracket arm
            basket(bm, bc[0], bc[1], PT + 2.85, idx + cnt); cnt += 1
        REC['baskets_' + n_] = {'mesh': bm, 'type': 'planting', 'name': nm_, 'confidence': 'DRESSING: station-garden hanging baskets typical of the period; spacing guessed', 'status': 'hypothesis',
                                'notes': 'A basket on every second canopy post, on a bracket facing the platform: the line kept in peak condition (c.1910). Safe to hide.', 'parent': n_, 'era': '1889-1939'}
    def nameboard(m, nm_, y_, mat):                                                                   # on the back of the platform, facing the track, between two white posts
        pb = _plat_back(nm_, y_)
        if pb is None: return
        f_ = 1.0 if nm_ == 'west_platform' else -1.0                                                  # direction from the back of the platform towards the track
        xb = pb[0] + .3 if f_ > 0 else pb[1] - .3
        for pu in (-1.4, 1.4):
            box(m, 'whitepaint', Fr(np.array([xb, y_ + pu]), (1, 0)), -.05, .05, -.05, .05, PT, PT + 1.8)
        ya, yb = (y_ - 1.3, y_ + 1.3) if f_ > 0 else (y_ + 1.3, y_ - 1.3)                              # left to right as the passenger sees it
        z0, z1 = PT + 1.1, PT + 1.75; xf = xb + f_ * .06
        m.quad(mat, (xf, ya, z0, 0, 0), (xf, yb, z0, 1, 0), (xf, yb, z1, 1, 1), (xf, ya, z1, 0, 1))
        xr = xb + f_ * .045                                                                          # painted back so the lettering is never seen mirrored
        m.quad('navy', (xr, yb, z0), (xr, ya, z0), (xr, ya, z1), (xr, yb, z1))
    nb_ = Mesh('nameboards')
    for pn in ('west_platform', 'east_platform'):
        for yy_ in (468.0, 432.0):
            nameboard(nb_, pn, yy_, 'nameboard_mw')
    REC['nameboards'] = {'mesh': nb_, 'type': 'sign', 'name': 'MALDON WEST nameboards', 'confidence': 'DRESSING: three boards per platform, facing the track; lettering style and spacing guessed', 'status': 'hypothesis',
                         'notes': 'Navy boards with white lettering and border on white posts. The real GER board style is not yet checked against a photograph.', 'parent': None, 'era': '1889-1957'}
    bf = Mesh('benches')
    for pn in ('west_platform', 'east_platform'):
        ob = Obb(fp[pn])
        for uu in (-ob.L / 4, ob.L / 5):
            sd = -1 if pn == 'west_platform' else 1
            from shapely.geometry import Polygon as _PB, Point as _Pt
            _in = _PB(fp[pn]).buffer(-.35)                                        # Jon: no seating overhanging the platform edge: a bench is only placed where its whole footprint is on the platform
            p = None
            for _off in (.45, .8, 1.2, 1.6):
                _p = ob.pt(uu, sd * (ob.W / 2 - _off))
                _c = [_p + ob.d * a_ + np.array([-ob.d[1], ob.d[0]]) * b_ for a_ in (-.9, .9) for b_ in (-.4, .4)]
                if all(_in.contains(_Pt(*c_)) for c_ in _c): p = _p; break
            if p is None: continue
            fr_ = Fr(p, ob.d)
            box(bf, 'bench', fr_, -.8, .8, -.22, .22, PT + .42, PT + .48); box(bf, 'bench', fr_, -.8, .8, -.24 * sd - .02, -.24 * sd + .02, PT + .48, PT + .95)
            for lx in (-.65, .65):
                box(bf, 'iron', fr_, lx - .04, lx + .04, -.2, .2, PT, PT + .42)
    REC['benches'] = {'mesh': bf, 'type': 'furniture', 'name': 'Platform benches', 'confidence': 'DRESSING: wooden benches, positions invented', 'status': 'hypothesis', 'notes': 'Two benches per platform.', 'parent': None, 'era': '1889-1957'}
    pr_ = Mesh('props'); ob = Obb(fp['east_platform'])
    for k_ in range(4):                                                                               # milk churns by the east platform building
        p = ob.pt(-ob.L * .12 + k_ * .45, ob.W * .22); prism(pr_, ngon(p[0], p[1], .17, 8), PT, PT + .62, 'iron', top='iron'); prism(pr_, ngon(p[0], p[1], .11, 8), PT + .62, PT + .72, 'iron', top='iron')
    p = ob.pt(ob.L * .1, ob.W * .2); fr_ = Fr(p, ob.d)
    box(pr_, 'timber', fr_, -.9, .9, -.3, .3, PT + .38, PT + .44); box(pr_, 'iron', fr_, -.9, -.84, -.3, .3, PT + .44, PT + 1.2)
    for lx in (-.6, .6):
        box(pr_, 'iron', fr_, lx - .04, lx + .04, -.3, -.26, PT, PT + .38); box(pr_, 'iron', fr_, lx - .04, lx + .04, .26, .3, PT, PT + .38)
    REC['platform_props'] = {'mesh': pr_, 'type': 'furniture', 'name': 'Milk churns and luggage trolley', 'confidence': 'DRESSING: typical platform props, positions invented', 'status': 'hypothesis', 'notes': 'Four churns and a barrow on the east platform.', 'parent': None, 'era': '1889-1957'}
    # white post-and-rail fence along both cutting tops, north of the portal
    for tname, (ox, oy) in {'sw': (0, 0), 'se': (256, 0), 'nw': (0, 256), 'ne': (256, 256)}.items():
        fm = Mesh('fence_' + tname); gotf = 0
        for key_ in ('cut_west_top', 'cut_east_top'):
            Ed = np.array(mwfp['edges'][key_]) - [E0, N0]
            sg = np.hypot(*np.diff(Ed, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); ss = np.arange(0, cc[-1], 2.4)
            pts_ = np.stack([np.interp(ss, cc, Ed[:, 0]), np.interp(ss, cc, Ed[:, 1])], 1)
            for k_ in range(len(pts_) - 1):
                a, b = pts_[k_], pts_[k_ + 1]
                if not (a[1] > OUT_N_ + 12 and ox <= a[0] < ox + 256 and oy <= a[1] < oy + 256):
                    continue
                if np.min(np.hypot(SPITAL['cl'][:, 0] - a[0], SPITAL['cl'][:, 1] - a[1])) < 9 or np.min(np.hypot(SPITAL['cl'][:, 0] - b[0], SPITAL['cl'][:, 1] - b[1])) < 9: continue                # no fence across Spital Road
                za, zb = ground(*a) + .0, ground(*b)
                box(fm, 'whitepaint', Fr(a, b - a), -.06, .06, -.06, .06, za, za + 1.1)
                L_ = np.linalg.norm(b - a); fr_ = Fr((a + b) / 2, b - a); zm = (za + zb) / 2
                box(fm, 'whitepaint', fr_, -L_ / 2, L_ / 2, -.025, .025, zm + .8, zm + .88); gotf += 1
        if gotf:
            REC['fence_' + tname] = {'mesh': fm, 'type': 'fence', 'name': f'White post-and-rail fence along the cutting tops ({tname.upper()} tile)', 'confidence': 'DRESSING: boundary fence along the traced cutting edges; style guessed', 'status': 'hypothesis',
                                     'notes': 'Posts every 2.4 m and a top rail, painted white: the line kept in peak condition.', 'parent': None, 'era': '1889-1957'}
    if ERA == '1910':
        REC.pop('stairs_east', None)       # ES-5649 shows open sky where the covered east stair would stand: not visible from the road in 1910, so left out until its true position is known
    if os.environ.get('MW_KEYS'): print('KEYS', sorted(REC))
    if os.environ.get('MW_LOW'):
        for _kk in os.environ['MW_LOW'].split(','):
            _agg = {}
            for _mt, _tl in REC[_kk]['mesh'].tris.items():
                for _t in _tl:
                    if min(v[2] for v in _t) < 27.5:
                        _a = _agg.setdefault(_mt, [1e9, -1e9, 1e9, -1e9, 1e9, 0]); _a[0] = min(_a[0], *[v[0] for v in _t]); _a[1] = max(_a[1], *[v[0] for v in _t]); _a[2] = min(_a[2], *[v[1] for v in _t]); _a[3] = max(_a[3], *[v[1] for v in _t]); _a[4] = min(_a[4], *[v[2] for v in _t]); _a[5] += 1
            print('LOW', _kk, {k_: [round(float(x), 1) for x in v_] for k_, v_ in _agg.items()})
    if os.environ.get('MW_BIG'):
        for _kk in os.environ['MW_BIG'].split(','):
            for _mt, _tl in REC[_kk]['mesh'].tris.items():
                for _t in _tl:
                    _zs = [v[2] for v in _t]; _xs = [v[0] for v in _t]; _ys = [v[1] for v in _t]
                    if max(_zs) - min(_zs) > 5 and (max(_xs) - min(_xs) > 4 or max(_ys) - min(_ys) > 4): print('BIG', _kk, _mt, [tuple(round(float(c), 1) for c in v[:3]) for v in _t])
    for _k in [x for x in os.environ.get('MW_HIDE', '').split(',') if x]:                                 # experiment switch: drop records by key (e.g. stairs_east)
        REC.pop(_k, None)
    for _k in ('stairs_west', 'stairs_east'):                                                       # Jon, 2026-12-18: the stair blocks ABUT the front edge of the gangway roof and never overlap it: each stair is slid out so its head meets the roof edge
        if _k not in REC or ERA == '1910': continue
        _sh = (OVER + .15 + .05) - (-1.15); _mm = REC[_k]['mesh']
        for _mt in list(_mm.tris):
            _mm.tris[_mt] = [tuple((v_[0] + _dho[0] * _sh, v_[1] + _dho[1] * _sh) + tuple(v_[2:]) for v_ in t_) for t_ in _mm.tris[_mt]]
    if ERA == '1953':
        # c.1953 (MW-H09, Transport Library, private study; Jon's dating): decayed but still double-tracked. West platform building roofless walls; east building keeps a patchy roof and its
        # chimney; stair glazing gone (open treads and bare roof framing); the glazed band of the overline corridor partly broken. Tower, corridor, canopies untouched. Which panes are broken is INFERRED.
        _r53 = np.random.default_rng(1953)
        for _k in ('stairs_west', 'stairs_east'):
            if _k in REC:
                for _m in ('glass', 'dglass'): REC[_k]['mesh'].tris.pop(_m, None)
                REC[_k]['name'] += ' (c.1953: glazing gone)'
        if 'corridor' in REC:
            for _m in ('glass', 'dglass'):
                _t = REC['corridor']['mesh'].tris.get(_m, [])
                REC['corridor']['mesh'].tris[_m] = [q for i, q in enumerate(_t) if i % 2 or _r53.random() > .35] if False else [x for pair in [_t[i:i + 2] for i in range(0, len(_t), 2)] if _r53.random() > .35 for x in pair]
            REC['corridor']['name'] += ' (c.1953: some panes broken)'
        for _k in ('corridor', 'stairs_west', 'stairs_east'):                                                    # MW-H10: the boarding is weathered grey, not cream
            if _k in REC and 'timber' in REC[_k]['mesh'].tris: REC[_k]['mesh'].tris['weathered'] = REC[_k]['mesh'].tris.pop('timber')
        for _k in ('west_canopy', 'east_canopy', 'baskets_west_canopy', 'baskets_east_canopy', 'lamps_west_platform', 'lamps_east_platform'): REC.pop(_k, None)      # MW1953.png: no platform canopies or lamps stand
        for _k, _h in (('west_building', 2.6), ('east_building', 2.4), ('east_annex', 1.6)):      # MW1953.png (Transport Library, post-war north-portal view): the platform buildings are demolished down to broken brick walls about window-sill height
            if _k in REC:
                _mr = Mesh(_k); _pl = list(fp[_k]); _pl = _pl + [_pl[0]]                              # roofless rubble walls: a ring of broken brick, open inside, uneven height (was a solid block)
                for _p0, _p1 in zip(_pl[:-1], _pl[1:]):
                    _Ln = math.hypot(_p1[0] - _p0[0], _p1[1] - _p0[1]); _nk = max(1, int(_Ln / 1.2))
                    for _i in range(_nk):
                        _a = (_p0[0] + (_p1[0] - _p0[0]) * _i / _nk, _p0[1] + (_p1[1] - _p0[1]) * _i / _nk); _b = (_p0[0] + (_p1[0] - _p0[0]) * (_i + 1) / _nk, _p0[1] + (_p1[1] - _p0[1]) * (_i + 1) / _nk)
                        _wall(_mr, _a, _b, PT, PT + _h * (0.45 + 0.55 * _r53.random()), 'brick', th=.5)
                if _k in ('east_building', 'west_building'):
                    # MW-H10 (Transport Treasury, 1953, Jon 2026-12-21): the east building is roofless but its walls stand to about 3.2 m with a row of tall arched window openings on the track side
                    # and two tall brick chimney stacks; the west building is broken down with one tall stack beside the portal. Chimney positions are read by eye from the photograph.
                    _ob = Obb(fp[_k]); _dl = np.array(aN) - np.array(aS); _dl = _dl / np.linalg.norm(_dl); _nl = np.array([-_dl[1], _dl[0]])
                    _side = 1 if abs(float((_ob.pt(0, _ob.W / 2) - np.array(aS)) @ _nl)) < abs(float((_ob.pt(0, -_ob.W / 2) - np.array(aS)) @ _nl)) else -1      # the long side facing the track
                    _uh, _wh = _ob.L / 2, _ob.W / 2; _tk = .45
                    _flip = 1 if float((_ob.pt(_uh, 0) - _ob.pt(-_uh, 0)) @ _dl) < 0 else -1           # +1 when +u runs toward the portal (smaller along-axis position)
                    if _k == 'east_building':
                        _mr = Mesh(_k); _H = 3.2
                        box(_mr, 'brick', _ob, -_uh, -_uh + _tk, -_wh, _wh, PT, PT + _H); box(_mr, 'brick', _ob, _uh - _tk, _uh, -_wh, _wh, PT, PT + _H)       # end walls
                        _wb0, _wb1 = sorted((-_side * _wh, -_side * (_wh - _tk))); box(_mr, 'brick', _ob, -_uh, _uh, _wb0, _wb1, PT, PT + _H)                       # back wall (against the bank)
                        _wf0, _wf1 = sorted((_side * _wh, _side * (_wh - _tk)))                                                                                      # track-side wall with window bays
                        _nb = max(3, int((2 * _uh) / 2.3)); _bw = (2 * _uh) / _nb
                        box(_mr, 'brick', _ob, -_uh, _uh, _wf0, _wf1, PT, PT + .9)
                        box(_mr, 'brick', _ob, -_uh, _uh, _wf0, _wf1, PT + 2.5, PT + _H)
                        for _i in range(_nb + 1):
                            _uc = -_uh + _i * _bw; box(_mr, 'brick', _ob, max(-_uh, _uc - .45), min(_uh, _uc + .45), _wf0, _wf1, PT + .9, PT + 2.5)
                        for _i in range(_nb):
                            _uc = -_uh + (_i + .5) * _bw; box(_mr, 'stone', _ob, _uc - _bw / 2 + .45, _uc + _bw / 2 - .45, _wf0 - .03, _wf1 + .03, PT + .85, PT + .93)
                        box(_mr, 'stone', _ob, -_uh - .05, _uh + .05, _wf0 - .05, _wf1 + .05, PT + _H, PT + _H + .08)
                        # MW-H12 (Transport Treasury, 1953, clearer): the far (north) part of the east building still has a low slate roof sloping down to the track-side wall, closed at the portal end by a brick gable
                        # wall carrying a tall chimney stack. The tall 'retaining wall' read from MW-H10 was this roofed rear part seen against the bank: removed.
                        _far = -_flip * _uh; _crs = _far + _flip * (_uh * 0.95)                        # roofed part: the far ~48 % of the length
                        _lo_u, _hi_u = sorted((_far, _crs)); _RZ = PT + 5.0
                        box(_mr, 'brick', _ob, _lo_u, _hi_u, _wb0, _wb1, PT + _H, _RZ)                 # rear wall raised under the roof
                        _cw0, _cw1 = sorted((_crs - .25, _crs + .25)); box(_mr, 'brick', _ob, _cw0, _cw1, -_wh, _wh, PT + _H, _RZ + .6)   # cross (gable) wall at the portal end of the roofed part
                        _rb = -_side * (_wh - _tk); _rf = _side * _wh + _side * .45                      # rear (high) and front (low) eaves lines
                        _q = [_ob.pt(_lo_u, _rb), _ob.pt(_hi_u, _rb), _ob.pt(_hi_u, _rf), _ob.pt(_lo_u, _rf)]
                        _z = [_RZ, _RZ, PT + 3.4, PT + 3.4]; _qq = [(float(p[0]), float(p[1]), zz) for p, zz in zip(_q, _z)]
                        _mr.quad('slate', *_qq); _mr.quad('slate', *_qq[::-1])
                        _uc = _crs - _flip * .9; _s0, _s1 = sorted((-_side * _wh + _side * .1, -_side * _wh + _side * 1.1))
                        box(_mr, 'brick', _ob, _uc - .55, _uc + .55, _s0, _s1, _RZ, PT + 7.4); box(_mr, 'stone', _ob, _uc - .65, _uc + .65, _s0 - .1, _s1 + .1, PT + 7.4, PT + 7.6)
                    else:
                        # MW-H12: two chimney stacks stand up behind the low front wall near the portal end (the nearer broad, the farther taller), tops about level with the corridor floor
                        _s0, _s1 = sorted((-_side * _wh + _side * .1, -_side * _wh + _side * 1.1))
                        for _du, _zt in ((2.4, 5.0), (5.2, 5.7)):
                            _uc = (_uh - _du) if _flip > 0 else (-_uh + _du)
                            box(_mr, 'brick', _ob, _uc - .55, _uc + .55, _s0, _s1, PT, PT + _zt); box(_mr, 'stone', _ob, _uc - .65, _uc + .65, _s0 - .1, _s1 + .1, PT + _zt, PT + _zt + .2)
                REC[_k]['mesh'] = _mr
                REC[_k]['name'] += ' (c.1953: demolished to rubble walls)'
    if ERA in ('1957', '1973'):
        # April 1957: the glazed corridor and both covered stairways are gone, the tower is a stub, and the windows and the bricked-up door
        # that the corridor used to hide are exposed (Jon's reading and Office Claude's reading of MW1957.jpg); a steam special stands at the platform.
        for k in ('corridor', 'stairs_west', 'stairs_east', 'west_canopy', 'east_canopy', 'west_building', 'east_building', 'east_annex', 'lamps_west_platform', 'lamps_east_platform', 'baskets_west_canopy', 'baskets_east_canopy', 'nameboards', 'benches', 'platform_props', 'fence_sw', 'fence_se', 'fence_nw', 'fence_ne'):
            REC.pop(k, None)             # canopies, platform buildings and lamps are taken as stripped by 1957 (open sky above the crowd in the photograph; the 1978 photograph shows bare platforms): a hypothesis
        tm_ = Mesh('tower'); twp = [tuple(tw.pt(a, b)) for a, b in ((-2, -2), (2, -2), (2, 2), (-2, 2))]
        prism(tm_, twp, PT, ROAD + 2.2, 'brick', top='brick')
        REC['tower'] = {'mesh': tm_, 'type': 'building', 'name': 'Maldon West tower stump (1957)', 'confidence': 'inferred from the 1957 photograph and Office Claude\'s reading', 'notes': 'Reduced to a low stub by 1957.', 'parent': 'booking_office', 'era': '1957'}
        REC['tunnel']['notes'] += ' 1957: the companionway is gone, leaving the ledge and the upper wall with the doorway bricked up between two windows (Jon).'
        # a Great Eastern coach and a J67 tank engine on the east road, with their noses at the portal; and a crowd on the platform
        ay = lambda y: np.interp(y, ax2[:, 1], ax2[:, 0])
        def stock(name, y0, y1, w, h, mat):
            cm = Mesh(name); pts = [(ay(y) + 2.3 + (np.interp(y, ax2[:, 1], ax2[:, 0]) - ay(y)), y) for y in (y0, y1)]
            c0 = np.array([(pts[0][0] + pts[1][0]) / 2, (y0 + y1) / 2]); fr = Fr(c0, (pts[1][0] - pts[0][0], y1 - y0))
            L_ = math.hypot(pts[1][0] - pts[0][0], y1 - y0)
            box(cm, 'iron', fr, -L_ / 2, L_ / 2, -w / 2, w / 2, D0 + .55, D0 + 1.0)
            box(cm, mat, fr, -L_ / 2, L_ / 2, -w / 2, w / 2, D0 + 1.0, D0 + h)
            box(cm, 'slate', fr, -L_ / 2, L_ / 2, -w / 2 + .3, w / 2 - .3, D0 + h, D0 + h + .35)
            for u_ in np.arange(-L_ / 2 + 1.2, L_ / 2 - 1.0, 1.1):
                for sd in (-1, 1):
                    box(cm, 'glass', fr, u_ - .35, u_ + .35, sd * (w / 2 + .03) - .02, sd * (w / 2 + .03) + .02, D0 + 1.7, D0 + 2.7)
            return cm, fr
        cm, fr = stock('coach', OUT_N_ + 1.0, OUT_N_ + 20.0, 2.7, 3.6, 'paint')
        REC['coach_1957'] = {'mesh': cm, 'type': 'rolling_stock', 'name': 'Steam special coach, April 1957', 'confidence': 'DRESSING: plain coach shape for the recreated photograph', 'status': 'hypothesis', 'notes': 'Compartment coach, brown, 19 m; invented dimensions.', 'parent': None, 'era': '1957'}
        lm_, fl = stock('loco', OUT_N_ + 21.0, OUT_N_ + 29.0, 2.5, 3.2, 'loco')
        box(lm_, 'loco', fl, 1.2, 3.8, -.5, .5, D0 + 3.2, D0 + 4.6)                                               # chimney and dome (blocks)
        REC['loco_1957'] = {'mesh': lm_, 'type': 'rolling_stock', 'name': 'J67 tank engine 68628 (blocks)', 'confidence': 'DRESSING: block model of the locomotive named in the project notes', 'status': 'hypothesis', 'notes': 'J67 No. 68628, April 1957 steam special; blocks only.', 'parent': None, 'era': '1957'}
        rng_ = np.random.default_rng(1957); cr = Mesh('crowd')
        for row, (yy, n_) in enumerate(((OUT_N_ + 11.0, 9), (OUT_N_ + 12.4, 10), (OUT_N_ + 13.8, 9))):
            for k in range(n_):
                px_ = ay(yy + k * .0) + 4.9 + row * .0 + 0.6 * row; py_ = yy
                px_ = px_ + (k - n_ / 2) * 0.0
                fp_ = Fr((ay(OUT_N_ + 5 + k * 1.1 + row * .4) + 4.9 + row * .7, OUT_N_ + 5 + k * 1.1 + row * .4), (0, 1))
                h_ = 1.62 + rng_.random() * .2
                box(cr, 'coat', fp_, -.17, .17, -.25, .25, PT + .85, PT + h_ - .26)
                box(cr, 'coat', fp_, -.15, -.02, -.12, .12, PT, PT + .85); box(cr, 'coat', fp_, .02, .15, -.12, .12, PT, PT + .85)
                box(cr, 'skin', fp_, -.1, .1, -.1, .1, PT + h_ - .26, PT + h_)
        REC['crowd_1957'] = {'mesh': cr, 'type': 'people', 'name': 'Enthusiasts on the platform, April 1957 (blocks)', 'confidence': 'DRESSING: blocks standing where the photograph shows a crowd', 'status': 'hypothesis', 'notes': '28 figures, invented positions.', 'parent': None, 'era': '1957'}
    if ERA == '1973':
        # 1970s (MW1973.jpg and MWWeeds.jpg in the pack): rails and sleepers lifted, platforms bare and overgrown (scrub is added in the viewer), the north arch closed by a diamond-mesh grille.
        # The photographs still show the overline building roof and chimney. Everything else follows the 1957 reductions above. Dating INFERRED from the file names.
        for _k in [k for k, v in REC.items() if v['type'] in ('track', 'rolling_stock')]: REC.pop(_k, None)
        for _k in ('booking_office', 'tower', 'corridor', 'stairs_west', 'stairs_east', 'bridge_deck'): REC.pop(_k, None)      # MW1973.jpg: only bare masonry above the arch, no building on the ledge
    if os.environ.get('MW_NO_PLATFORM_BUILDINGS'):                        # plain brick boxes with no drawing behind them (Jon, 2026-12-13); the 1939 photo shows one low building at the west platform, to be rebuilt from it later. MW_PLATFORM_BUILDINGS=1 restores them
        for k_ in ('west_building', 'east_building', 'east_annex'):
            REC.pop(k_, None)
    if os.environ.get('MW_NO_CANOPIES'):                                  # no photograph or drawing shows the platform canopies (Jon, 2026-12-13): leave the platforms open; MW_CANOPIES=1 MW_NO_CANOPIES=1 removes the inferred ones (Jon asked for them back 2026-12-13, with dagger-board valances)
        for k_ in ('west_canopy', 'east_canopy', 'baskets_west_canopy', 'baskets_east_canopy'):
            REC.pop(k_, None)
    for k_ in ('house_e', 'house_nw', 'house_w2', 'cottage', 'signal_box', 'goods_shed', 'shed_office', 'east_building', 'west_building', 'end_side_dock', 'east_annex'):
        if k_ not in REC or k_ not in fp: continue                   # foundations: carry every wall down to the lowest ground under its footprint
        poly_ = [tuple(map(float, q_[:2])) for q_ in fp[k_]]
        zs_ = [z_ for tl_ in REC[k_]['mesh'].tris.values() for tr_ in tl_ for (x_, y_, z_, *_r) in tr_ if abs(x_ - poly_[0][0]) < 1e9]
        if not zs_: continue
        gl_ = min([ground(*q_) for q_ in poly_] + [ground(*Obb(fp[k_]).c)]); zl_ = min(zs_)
        prism(REC[k_]['mesh'], poly_, min(gl_ - .4, zl_ - 3.0), zl_ + .05, 'brick')       # always a 3 m skirt: the drawn terrain can fall away faster than the sampled ground
    if os.environ.get('MW_AUDIT'):                                       # floating-geometry audit: lowest mesh point per 1 m cell against the carved ground
        cells = {}
        for k_, v_ in REC.items():
            for tl_ in v_['mesh'].tris.values():
                for tr_ in tl_:
                    tr3_ = [tuple(q_[:3]) for q_ in tr_]; pts_ = tr3_ + [tuple((np.array(tr3_[i]) + np.array(tr3_[(i + 1) % 3])) / 2) for i in range(3)]
                    for x_, y_, z_ in pts_:
                        c_ = (int(x_), int(y_)); cur = cells.get(c_)
                        if cur is None or z_ < cur[0]: cells[c_] = (z_, k_)
        sup_ = {}
        for (cx_, cy_), (zl_, k_) in cells.items():
            if zl_ - min(ground(cx_ + dx, cy_ + dy) for dx in (0, 1) for dy in (0, 1)) <= 1.0: sup_.setdefault(k_, []).append((cx_, cy_))
        bad = {}
        for (cx_, cy_), (zl_, k_) in cells.items():
            if any(abs(cx_ - a_) <= 2 and abs(cy_ - b_) <= 2 for a_, b_ in sup_.get(k_, ())): continue                 # an eaves or lip within 2 m of its own support is fine
            gmin = min(ground(cx_ + dx, cy_ + dy) for dx in (0, 1) for dy in (0, 1))
            if zl_ - gmin > 0.6 and not k_.startswith(('track', 'rail', 'ballast', 'canopy', 'tunnel')):
                bad.setdefault(k_, []).append((cx_, cy_, round(zl_ - gmin, 1)))
        for k_, v_ in sorted(bad.items()):
            print('AUDIT hovering %-26s %3d cells, e.g. %s' % (k_, len(v_), v_[:3]))
        if not bad: print('AUDIT: nothing hovers')
        for k_, v_ in sorted(REC.items()):
            if v_['type'] in ('building', 'station', 'canopy', 'goods') or k_ in ('goods_shed',):
                lo_, hi_ = v_['mesh'].bbox(); print('BOX %-22s x %.0f..%.0f y %.0f..%.0f z %.1f..%.1f  ground@c %.1f' % (k_, lo_[0], hi_[0], lo_[1], hi_[1], lo_[2], hi_[2], ground((lo_[0]+hi_[0])/2, (lo_[1]+hi_[1])/2)))
    for k_ in ('coach_1957', 'loco_1957', 'crowd_1957'):
        if not os.environ.get('MW_STEAM_SPECIAL'):
            REC.pop(k_, None)            # no trains or crowd on the line unless asked for (Jon, 2026-12-13): set MW_STEAM_SPECIAL=1 to recreate the April 1957 photograph
    return H, REC, size, E0, N0, out, mwfp


def write_pack(root, H, REC, size, E0, N0, mwfp, fp, pack):
    """Cut the 512 m scene into four 256 m tiles in the shared PACK_FORMAT layout (Z = OD+21 applied to positions only)."""
    for k_ in [k_ for k_, v_ in REC.items() if v_['mesh'].count() == 0]:
        REC.pop(k_)                                                                                   # drop empty meshes (e.g. a track piece shorter than 5 m in a tile)
    Z = 21.0; T = 256
    tiles = {'sw': (0, 0), 'se': (T, 0), 'nw': (0, T), 'ne': (T, T)}
    tex = np.array(Image.open(pack + '/texture_1024.png'))
    th = tex.shape[0] // 2
    allrec = {}
    n = 0
    for key, r in REC.items():
        n += 1; mesh = r['mesh']; lo, hi = mesh.bbox(); cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        tile = ('n' if cy >= T else 's') + ('e' if cx >= T else 'w')
        tile = {'sw': 'sw', 'se': 'se', 'nw': 'nw', 'ne': 'ne', 'ne_': 'ne'}.get(('n' if cy >= T else 's') + ('e' if cx >= T else 'w'))
        r['id'] = 'MW-%04d' % n; r['tile'] = tile; r['centre'] = (cx, cy, lo[2]); r['bbox'] = (hi - lo)
    ids = {k: r['id'] for k, r in REC.items()}
    for tname, (ox, oy) in tiles.items():
        d = f'{root}/maldon-west-{tname}'; os.makedirs(d + '/meshes', exist_ok=True)
        e0, n0 = E0 + ox, N0 + oy
        sub = H[size - oy - T:size - oy, ox:ox + T]
        sub.astype('<f4').tofile(d + '/terrain.r32')
        gy, gx = np.gradient(sub); Image.fromarray(np.clip(128 + 160 * (gx * -.7 + gy * .7), 0, 255).astype('uint8')).resize((512, 512)).save(d + '/hillshade.png')
        axis_bng = [np.array(mwfp['axis'])]
        plat_bng = [[(p[0] + E0, p[1] + N0) for p in fp[k]] for k in ('west_platform', 'east_platform')]
        spital = [((x_ + E0), (y_ + N0)) for x_, y_ in spital_line()[::5]]
        from shapely.geometry import Polygon as _P2, box as _bx
        _g = _P2(mw_house.SURFACES['road']).intersection(_bx(0, N0 + (349 if os.environ.get('MW_WEDGE_GARDEN') else 0), 1e9, 1e9))   # Jon 2026-12-20: the whole traced road/forecourt polygon is road surface (south of y 349 was painted garden-green and read as a dark wedge)                                       # only the forecourt in front of the booking office stays painted road; the strip over the tunnel's south end is garden
        _road_fore = list(_g.exterior.coords) if _g.geom_type == 'Polygon' and not _g.is_empty else mw_house.SURFACES['road']
        from shapely.geometry import Polygon as _P3
        _offb = _P3([(x_ + E0, y_ + N0) for x_, y_ in fp['booking_office']]).buffer(1.2)                        # Jon: Spital Road must not clip the office corner: the painted road keeps clear of the footprint
        _rf = (_P2((np.array(FORECOURT) + [E0, N0]) if FORECOURT else _road_fore).union(_P2(_road_fore).buffer(0))).difference(_offb)
        _rfs = [list(g_.exterior.coords) for g_ in (_rf.geoms if _rf.geom_type == 'MultiPolygon' else [_rf]) if g_.area > 1.0]       # every piece, not just the largest (the dropped pieces left a green wedge)
        _road_fore = max(_rfs, key=lambda c_: _P2(c_).area)
        if os.environ.get('MW_TRACKDBG'): print('FORECOURT', [tuple(round(v,1) for v in p) for p in FORECOURT], 'office', [tuple(round(v,1) for v in p) for p in fp['booking_office']])
        DT.ground_texture(sub, e0, n0, axis_bng, plat_bng, size=1024, seed=hash(tname) % 1000, roads=[(np.array(spital), 2 * ROAD_HALF)],
                          surfaces=[(np.array(_road_fore) if k == 'road' else mw_house.SURFACES[k], c) for k, c in (('road', (150, 138, 116)), ('lane', (132, 120, 98)), ('plot', (72, 104, 48)))] + [(np.array(c_), (186, 170, 136) if os.environ.get('MW_FORECOURT_GRAVEL') else (66, 68, 72)) for c_ in _rfs]).save(d + '/ground_1024.png')
        t = Image.fromarray(tex).crop((ox * 2, (512 - oy - T) * 2, ox * 2 + T * 2, (512 - oy) * 2)); t.resize((1024, 1024), Image.LANCZOS).save(d + '/texture_1024.png')
        feats = []
        for name, poly in fp.items():
            ce = sum(p[0] for p in poly) / len(poly); cn = sum(p[1] for p in poly) / len(poly)
            if ox <= ce < ox + T and oy <= cn < oy + T:
                feats.append({'name': name, 'source': 'OS25', 'poly': [[p[0] - ox, p[1] - oy] for p in poly]})
        json.dump({'origin_bng': [e0, n0], 'size_m': T, 'features': feats}, open(d + '/footprints.json', 'w'))
        axp = np.array(mwfp['axis']) - [E0, N0]; ys = np.arange(axp[0][1], axp[-1][1], 5.0)
        cl = [[float(np.interp(y, axp[:, 1], axp[:, 0])) - ox, y - oy, round(float(RZ_N(y + N0)), 2)] for y in ys
              if ox - 5 <= np.interp(y, axp[:, 1], axp[:, 0]) < ox + T + 5 and oy - 5 <= y < oy + T + 5]
        json.dump({'origin_bng': [e0, n0], 'size_m': T, 'note': 'from the 1890s map-snapped axis (about 1-2 m), NOT the LIDAR-fitted line, which follows today\'s road here; z = rail level, metres OD (add 21 for the grid)', 'points': cl}, open(d + '/centreline.json', 'w'))
        infra = []
        for key, r in REC.items():
            if r['tile'] != tname:
                continue
            m = r['mesh']; cx, cy, z0 = r['centre']
            shifted = Mesh(key); shifted.tris = {mt: [tuple((v[0] - cx, v[1] - cy, v[2] - z0) + tuple(v[3:]) for v in tr) for tr in trs] for mt, trs in m.tris.items()}
            shifted.dae(f"{d}/meshes/{r['id'].lower()}.dae", centre=False)
            infra.append({'id': r['id'], 'type': r['type'], 'name': r['name'], 'pos': [round(cx - ox, 2), round(cy - oy, 2), round(z0 + Z, 2)], 'heading_deg': 0,
                          'mesh': f"meshes/{r['id'].lower()}.dae", 'status': r.get('status', 'traced'), 'era': r['era'], 'sources': ['OS25 1890s map (NLS)'] + (['photo-informed'] if r['confidence'].find('photo') >= 0 or 'photo' in r['notes'] else []),
                          'confidence': r['confidence'], 'parent': ids.get(r['parent']) if r['parent'] else None, 'bbox_m': [round(float(v), 1) for v in r['bbox']], 'tris': m.count(),
                          'notes': r['notes'], 'corrections': []})
        json.dump(infra, open(d + '/infra.json', 'w'), indent=1)
        open(d + '/README.txt', 'w').write(f"""Maldon West tile {tname.upper()}: BNG (EPSG:27700) SW corner E {e0} N {n0}, 256 m square. PRIVATE USE ONLY.
terrain.r32 = 256x256 float32 LE, row 0 = north, metres OD, with the 1890s cutting dug back out of today's LIDAR (the bypass buried it) and the tunnel zone brought to the road deck. Add 21 for the grid.
ground_1024.png = what the ground looks like at eye level (grass, earthy slopes, ballast bed along the line, platform paving, water): USE THIS as the terrain texture for walking. texture_1024.png = the 1890s OS 25-inch map (NLS courtesy) warped to BNG, row 0 = north, for reference or a faint overlay. Meshes carry UVs and reference ../../materials/*.png (seamless 256 px tiles; glass, door, rail and sleeper are flat-ish). Meshes: Collada, metres, Z up, origin at each structure's base centre; pos in infra.json is region metres with Z = OD + 21.
Ground data: Contains Environment Agency information (c) Environment Agency and/or database right, Open Government Licence v3.0. Footprints traced by The Permanent Way from the OS 25-inch map of Essex (1890s), courtesy of the National Library of Scotland. OSM (c) OpenStreetMap contributors, ODbL.
Sizes and heights are partly inferred: see confidence and notes on each infra.json record, and docs/research/maldon_west_corrections.md in the TPW repo.
""")
        print(tname, len(infra), 'structures')


def run():
    pack, E0, N0, size, fp, mwfp = load()
    out_root = os.path.join(os.path.dirname(pack), 'spec' if ERA == '1889' else 'spec_' + ERA); DT.make_materials(out_root + '/materials')
    try:                                                                        # turf: the grass tile darkened to match the terrain texture (tunnel cover skin)
        from PIL import Image as _Im, ImageEnhance as _En
        _En.Brightness(_Im.open(out_root + '/materials/grass.png').convert('RGB')).enhance(.88).save(out_root + '/materials/turf.png')
    except Exception as _e:
        print('turf texture failed', _e)
    H, REC, size, E0, N0, out, mwfp = main()
    if os.environ.get('MW_TRACKDBG'):
        for _nm, _pl in yard_tracks().items():
            if _nm in ('main', 'siding_west'): print('YARD', _nm, [tuple(np.round(q, 2)) for q in _pl[:6]])
        for _k, _r in REC.items():
            if 'track' not in _k: continue
            _pts = np.array([v for tl in _r['mesh'].tris.get('steel', []) for tr in tl for v in tr]) if False else np.array([v for tr in _r['mesh'].tris.get('steel', []) for v in tr])
            if len(_pts) == 0: continue
            _m = (_pts[:, 1] > 292) & (_pts[:, 1] < 312)
            print('TRK', _k, 'y-range', round(_pts[:, 1].min(), 1), round(_pts[:, 1].max(), 1), 'near south mouth (y 292-312) x:', sorted(set(np.round(_pts[_m][::1, 0] / 0.5) * 0.5))[:12] if _m.any() else None)
    # Jon: sleepers clashed with the tunnel wall. Inside the bore nothing of the track bed may reach past 2.95 m from the tunnel axis (the walls stand at 3.1 m)
    _axc = np.array(mwfp['axis']) - [E0, N0]
    def _atc(n):
        for a_, b_ in zip(_axc[:-1], _axc[1:]):
            if a_[1] <= n - N0 <= b_[1]:
                t_ = (n - N0 - a_[1]) / (b_[1] - a_[1]); return a_ + t_ * (b_ - a_)
        return _axc[-1]
    _cS, _cN = _atc(OUTER_S), _atc(OUTER_N); _cd = (_cN - _cS) / np.linalg.norm(_cN - _cS); _cn = np.array([-_cd[1], _cd[0]]); _cL = float(np.linalg.norm(_cN - _cS)); _ncl = 0
    for _k, _r in REC.items():
        if not _k.startswith('track_'): continue
        for _mt, _tl in _r['mesh'].tris.items():
            for _ti, _tr in enumerate(_tl):
                _new = []
                for _v in _tr:
                    _rr = np.array(_v[:2]) - _cS; _ss = float(_rr @ _cd); _uu = float(_rr @ _cn)
                    if -1.0 < _ss < _cL + 1.0 and abs(_uu) > 2.95 and abs(_uu) < 6.0:
                        _x2 = _cS + _cd * _ss + _cn * (2.95 * np.sign(_uu)); _v = (float(_x2[0]), float(_x2[1]), _v[2]); _ncl += 1
                    _new.append(_v)
                _tl[_ti] = type(_tr)(_new) if not isinstance(_tr, tuple) else tuple(_new)
    print('track vertices pulled in from the tunnel wall:', _ncl)
    if os.environ.get('MW_BORECHK'):
        _ax_ = np.array(mwfp['axis']) - [E0, N0]
        def _at_(n):
            for a_, b_ in zip(_ax_[:-1], _ax_[1:]):
                if a_[1] <= n - N0 <= b_[1]:
                    t_ = (n - N0 - a_[1]) / (b_[1] - a_[1]); return a_ + t_ * (b_ - a_)
            return _ax_[-1]
        _aS_, _aN_ = _at_(OUTER_S), _at_(OUTER_N); _d_ = (_aN_ - _aS_) / np.linalg.norm(_aN_ - _aS_); _n_ = np.array([-_d_[1], _d_[0]]); _L_ = float(np.linalg.norm(_aN_ - _aS_))
        for _k, _r in REC.items():
            _mm = _r['mesh']; _hit = {}
            for _mat, _tl in _mm.tris.items():
                for _tr in _tl:
                    for _v in _tr:
                        _rr = np.array(_v[:2]) - _aS_; _uu = abs(float(_rr @ _n_)); _ss_ = float(_rr @ _d_)
                        if _uu < 2.9 and 1.0 < _ss_ < _L_ - 1.0 and D0 + .12 < _v[2] < D0 + 4.4:
                            _hit[_mat] = _hit.get(_mat, 0) + 1
            if _hit and _k not in ('tunnel',): print('BORECHK', _k, _hit)
            if _k.startswith('track_'):
                _mx = 0.0; _sm = 0.0
                for _tl in _mm.tris.values():
                    for _tr in _tl:
                        for _v in _tr:
                            _rr = np.array(_v[:2]) - _aS_; _ss_ = float(_rr @ _d_)
                            if 1.0 < _ss_ < _L_ - 1.0 and abs(float(_rr @ _n_)) > _mx: _mx = abs(float(_rr @ _n_)); _sm = _ss_
                _pm = {}
                for _mt, _tl in _mm.tris.items():
                    for _tr in _tl:
                        for _v in _tr:
                            _rr = np.array(_v[:2]) - _aS_; _ss_ = float(_rr @ _d_)
                            if 3 < _ss_ < _L_ - 3: _pm[_mt] = max(_pm.get(_mt, 0), round(abs(float(_rr @ _n_)), 2))
                print('MATU', _k, _pm)
                _prof = {}
                for _tl in _mm.tris.values():
                    for _tr in _tl:
                        for _v in _tr:
                            _rr = np.array(_v[:2]) - _aS_; _ss_ = float(_rr @ _d_)
                            if -5 < _ss_ < _L_ + 5: _b = int(_ss_ // 8); _prof[_b] = max(_prof.get(_b, 0), abs(float(_rr @ _n_)))
                print('PROF', _k, {k_ * 8: round(v_, 1) for k_, v_ in sorted(_prof.items())})
                print('TRACKMAXU', _k, round(_mx, 2), 'at s=', round(_sm, 1), 'of', round(_L_, 1))
    write_pack(out_root, H, REC, size, E0, N0, mwfp, fp, pack)


if __name__ == '__main__':
    run()
