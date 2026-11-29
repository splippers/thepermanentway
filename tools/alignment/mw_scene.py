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
LEDGE = D0 + 6.5             # floor of the companionway on the ledge above the north arch (Jon's ledge theory; level estimated from MW1957.jpg, about +-0.5 m)
BACK, OVER = 1.6, 0.4        # ledge: how far the upper wall is set back from the portal face, and how far the lip oversails it (both inferred)
TUNNEL_HALF = 11.0           # half width of the tunnel structure / road deck   # outer faces of the tunnel structure (hatched strips on the 25-inch map)

MATS = {'steel': (.7, .7, .72), 'foliage': (.25, .45, .2), 'flower_red': (.8, .15, .2), 'flower_white': (.94, .94, .92), 'flower_purple': (.6, .3, .68), 'hedge': (.18, .38, .18), 'whitepaint': (.92, .92, .89), 'cream': (.9, .84, .66), 'navy': (.1, .16, .32), 'bench': (.32, .22, .14), 'wire': (.15, .16, .15), 'nameboard_mw': (.1, .16, .32), 'nameboard_me': (.1, .16, .32), 'nameboard_wj': (.1, .16, .32), 'nameboard_lj': (.1, .16, .32), 'bluebrick': (.20, .24, .36), 'coat': (.22, .22, .24), 'skin': (.85, .66, .55), 'paint': (.36, .22, .14), 'loco': (.08, .08, .09), 'plaster': (.89, .85, .77), 'ballast': (.36, .34, .31), 'rail': (.18, .18, .19), 'iron': (.22, .24, .26), 'sleeper': (.27, .22, .17), 'grass': (.3, .4, .2), 'brick': (.55, .26, .20), 'slate': (.25, .27, .31), 'concrete': (.56, .56, .53), 'timber': (.30, .34, .27),
        'glass': (.62, .72, .76), 'road': (.23, .24, .25), 'stone': (.78, .75, .68), 'door': (.12, .10, .09), 'earth': (.35, .40, .25)}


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

    UVSCALE = {'brick': 2.0, 'slate': 2.0, 'timber': 2.0, 'concrete': 2.0, 'stone': 2.0, 'ballast': 2.0, 'road': 3.0, 'earth': 2.0, 'grass': 2.0, 'glass': 1.2, 'door': 1.2, 'sleeper': 1.0, 'rail': 1.0, 'iron': 2.0, 'plaster': 2.0, 'steel': 1.0, 'coat': 1.0, 'skin': 1.0, 'bluebrick': 2.0, 'nameboard_mw': 1.0, 'nameboard_me': 1.0, 'nameboard_wj': 1.0, 'nameboard_lj': 1.0, 'paint': 2.0, 'loco': 2.0}
    TEXDIR = '../../materials'

    def dae(self, path, centre=True):
        mats = [m for m in self.tris if self.tris[m]]
        lo, hi = self.bbox(); c = (lo + hi) / 2 if centre else np.zeros(3)
        e = ['<?xml version="1.0" encoding="utf-8"?>', '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
             '<asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>', '<library_images>']
        e += [f'<image id="{m}-img"><init_from>{self.TEXDIR}/{m}.png</init_from></image>' for m in mats]
        e.append('</library_images><library_effects>')
        for m in mats:
            tr = '<transparency><float>0.45</float></transparency>' if m == 'glass' else ''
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
    for sd in (-1, 1):                                                                                                    # side glazing
        box(m, 'glass', fr, sd * (L / 2 + .2) - .02 * sd, sd * (L / 2 + .2) + .02 * sd, -W / 2 + .2, W / 2 - .2, cz0 + 1.0, cz1 - .1) if False else None
    gable(m, fr, cz1, 1.5, over=.45)                                                                                      # deep-eaved slate roof, ridge along the box
    box(m, 'brick', fr, -L / 2 + .5, -L / 2 + 1.1, -W / 2 + .5, -W / 2 + 1.1, cz1, cz1 + 2.6)                              # chimney
    box(m, 'stone', fr, -L / 2 + .43, -L / 2 + 1.17, -W / 2 + .43, -W / 2 + 1.17, cz1 + 2.6, cz1 + 2.75)
    # nameboard on the gable end (explicit UVs 0..1)
    ue = L / 2 + .5 + .35; zc = cz1 + .55
    for sd in (1,):
        a, b = fr.pt(ue + .03, -.9), fr.pt(ue + .03, .9)
        q = [(a[0], a[1], zc - .2, 0, 0), (b[0], b[1], zc - .2, 1, 0), (b[0], b[1], zc + .25, 1, 1), (a[0], a[1], zc + .25, 0, 1)]
        nrm = np.cross(np.array(q[1][:3]) - np.array(q[0][:3]), np.array(q[2][:3]) - np.array(q[0][:3]))
        if np.dot(nrm[:2], fr.d) < 0:
            q = [q[1][:3] + (0, 0), q[0][:3] + (1, 0), q[3][:3] + (1, 1), q[2][:3] + (0, 1)]
        m.quad(board, *q)
    # external stair up the end wall to the cabin door, with a handrail
    sw0, sw1 = sorted((front * (W / 2 + .05), front * (W / 2 + 1.0)))
    for k in range(10):
        box(m, 'timber', fr, L / 2 + .05, L / 2 + .05 + (10 - k) * .3, sw0, sw1, z0, z0 + .25 * (k + 1)) if False else None
    for k in range(10):
        u0_ = L / 2 + .1 + k * .26
        box(m, 'timber', fr, u0_, u0_ + .26, sw0, sw1, z0 + k * .25, z0 + .25 * (k + 1))
    box(m, 'timber', fr, L / 2 + .1 + 10 * .26 - .1, L / 2 + .1 + 10 * .26 + .9, sw0, sw1, z0 + 2.5, z0 + 2.58)         # landing
    for k in range(0, 11, 2):
        u0_ = L / 2 + .1 + k * .26
        box(m, 'whitepaint', fr, u0_ - .02, u0_ + .02, front * (W / 2 + .98) - .02, front * (W / 2 + .98) + .02, z0 + k * .25 + .2, z0 + k * .25 + 1.1)
    box(m, 'whitepaint', fr, L / 2 + .1, L / 2 + .1 + 10 * .26 + .9, front * (W / 2 + .98) - .025, front * (W / 2 + .98) + .025, z0 + 1.1, z0 + 1.15)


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
        m.quad(roof, P(-L, s * W, 0), P(L, s * W, 0), P(L, 0, rise), P(-L, 0, rise)) if s > 0 else m.quad(roof, P(L, s * W, 0), P(-L, s * W, 0), P(-L, 0, rise), P(L, 0, rise))
    m.quad(roof, P(-L, -W, 0), P(-L, W, 0), P(L, W, 0), P(L, -W, 0))
    m.tri(end, P(-L, -W, 0), P(-L, 0, rise), P(-L, W, 0)); m.tri(end, P(L, W, 0), P(L, 0, rise), P(L, -W, 0))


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
    return pack, E0, N0, size, fp, mwfp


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
    # tunnel zone: today's ground there is road and bypass fill (34-36 m); bring it to the road deck over the arch (ROAD),
    # shoulders rising back to the ground over 24 m either side
    ax = np.array(mwfp['axis']) - [E0, N0]
    def ap(n):
        return np.array([np.interp(n - N0, ax[:, 1], ax[:, 0]), n - N0])
    aS, aN = ap(OUTER_S), ap(OUTER_N); dh = (aN - aS) / np.linalg.norm(aN - aS); nh = np.array([-dh[1], dh[0]])
    l = (X - aS[0]) * dh[0] + (Y - aS[1]) * dh[1]; u = (X - aS[0]) * nh[0] + (Y - aS[1]) * nh[1]
    band = (l >= 0) & (l <= np.linalg.norm(aN - aS))
    vt = ROAD - .02 + np.maximum(0, dtm - ROAD) * np.clip((np.abs(u) - TUNNEL_HALF) / 24, 0, 1)
    H = np.where(band & (vt < H), vt, H)
    notch = (l > np.linalg.norm(aN - aS) - BACK - .5) & (l <= np.linalg.norm(aN - aS) + OVER) & (np.abs(u) < TUNNEL_HALF)
    H = np.where(notch & (H > LEDGE - .5), LEDGE - .5, H)       # the road deck stops at the set-back wall, leaving the ledge open
    H = np.where(band & (np.abs(u) < 3.9), D0 - .25, H)          # a trench the width of the arch so the tunnel can be walked through (a heightmap cannot hold a hole)
    # yard formation: the line south of the tunnel sits in a shallow trench / on a low bank so the rails are visible
    from scipy.spatial import cKDTree
    ys = np.arange(0, OUTER_S - N0, 1.0); xs = np.interp(ys, ax[:, 1], ax[:, 0]); ypts = [np.stack([xs, ys], 1)]
    for pl in yard_tracks().values():
        sg = np.hypot(*np.diff(pl, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); t_ = np.arange(0, cc[-1], 1.0)
        ypts.append(np.stack([np.interp(t_, cc, pl[:, 0]), np.interp(t_, cc, pl[:, 1])], 1))
    dY, _ = cKDTree(np.concatenate(ypts)).query(np.stack([X.ravel(), Y.ravel()], 1)); dY = dY.reshape(X.shape)
    ry_ = RZ_N(NN) - .25; cutv = ry_ + np.maximum(0, dY - 3.6) / 2.0; fillv = ry_ - np.maximum(0, dY - 3.6) / 2.0
    H = np.where(cutv < H, cutv, H); H = np.where(fillv > H, fillv, H)
    return dtm, H, EE, NN


def rich_office(m, ob, poly, z_ground, z_wall):
    """Cottage-style booking office from the 1910 photograph: plinth, brick walls with windows, steep slate roof with deep eaves, two
    chimney stacks, a projecting entrance porch with a half-timbered gable, a timber bay window and notice boards.
    The porch is on the platform side (north), linking the two stairwells (Jon); the bay window and notice boards are on the road side."""
    prism(m, poly, z_ground, z_wall, 'brick')
    front = -1 if ob.n[1] > 0 else 1                    # sign of w towards lower northings
    Lh, Wh = ob.L / 2, ob.W / 2
    # plinth: stone course round the base, a little proud of the wall
    lo4, hi4 = sorted((front * Wh, front * (Wh + .16)))      # road side only: the platform side is the plain upper wall above the ledge
    box(m, 'stone', ob, -Lh - .08, Lh + .08, lo4, hi4, z_wall - 3.6, z_wall - 3.1)
    # steep slate roof (ridge along the long axis), deep eaves and barge boards
    rise = min(5.0, Wh * 1.15)
    gable(m, ob, z_wall, rise, over=.55)
    DT.facade(m, poly, z_wall - 3.2, z_wall, floors=1, win=(1.2, 1.5), sill=.9)
    # chimney stacks at both gable ends: shaft, cap, two pots
    for sgn in (-1, 1):
        u = sgn * (Lh - .9)
        box(m, 'brick', ob, u - .5, u + .5, -.5, .5, z_wall + 1.0, z_wall + rise + 1.8)
        box(m, 'stone', ob, u - .62, u + .62, -.62, .62, z_wall + rise + 1.8, z_wall + rise + 2.0)
        for pu in (-.2, .2):
            box(m, 'door', ob, u + pu - .13, u + pu + .13, -.13, .13, z_wall + rise + 2.0, z_wall + rise + 2.6)
    pf = -front                                          # the porch faces the platform side, linking the two stairwells (Jon)
    # entrance porch on the pf: brick sides, door, half-timbered gable
    pw, pd, ph = 1.7, 2.2, 3.0
    w0 = pf * Wh; w1 = pf * (Wh + pd)
    lo_, hi_ = min(w0, w1), max(w0, w1)
    box(m, 'brick', ob, -pw, -pw + .35, lo_, hi_, z_wall - 3.2, z_wall - 3.2 + ph)
    box(m, 'brick', ob, pw - .35, pw, lo_, hi_, z_wall - 3.2, z_wall - 3.2 + ph)
    box(m, 'door', ob, -pw + .35, pw - .35, w1 - pf * .05 - .05, w1 - pf * .05 + .05, z_wall - 3.2, z_wall - 3.2 + 2.3)
    # porch roof: gable facing the road, timber truss on a plaster infill
    prow = pw + .3
    for sd in (-1, 1):
        a0 = ob.pt(sd * prow, w0 - pf * 0.0); a1 = ob.pt(sd * prow, w1 + pf * .35); r0 = ob.pt(0, w0 - pf * 0.0); r1 = ob.pt(0, w1 + pf * .35)
        zb = z_wall - 3.2 + ph; zr = zb + 1.8
        m.quad('slate', (*a0, zb), (*a1, zb), (*r1, zr), (*r0, zr)) if sd * pf > 0 else m.quad('slate', (*a1, zb), (*a0, zb), (*r0, zr), (*r1, zr))
    zb = z_wall - 3.2 + ph; zr = zb + 1.8
    f0 = ob.pt(-prow, w1 + pf * .35); f1 = ob.pt(prow, w1 + pf * .35); fr = ob.pt(0, w1 + pf * .35)
    if pf > 0:
        m.tri('plaster', (*f0, zb), (*f1, zb), (*fr, zr))
    else:
        m.tri('plaster', (*f1, zb), (*f0, zb), (*fr, zr))
    def tb(u0, u1, z0_, z1_, t=.07):                  # thin timber member on the gable face
        box(m, 'timber', ob, u0, u1, w1 + pf * .36 - (0 if pf > 0 else .07), w1 + pf * .36 + (.07 if pf > 0 else 0), z0_, z1_)
    tb(-prow, prow, zb, zb + .1); tb(-.05, .05, zb, zr - .05)
    for sd in (-1, 1):
        tb(sd * .5, sd * .58, zb, zb + 1.0); tb(sd * 1.1, sd * 1.18, zb, zb + .6)
    # bay window with mullions on the front wall, left of the porch, and a notice board on the right
    bu = -(Lh * .5)
    box(m, 'timber', ob, bu - 1.4, bu + 1.4, front * (Wh) , front * (Wh + .7) if front > 0 else front * (Wh + .7), z_wall - 2.3, z_wall - .5) if False else None
    lo2, hi2 = (Wh, Wh + .7) if front > 0 else (-Wh - .7, -Wh)
    box(m, 'glass', ob, bu - 1.4, bu + 1.4, lo2, hi2, z_wall - 2.3, z_wall - .6)
    for mu in (-.7, 0, .7):
        box(m, 'timber', ob, bu + mu - .04, bu + mu + .04, lo2 - .02, hi2 + .02, z_wall - 2.3, z_wall - .6)
    box(m, 'timber', ob, bu - 1.5, bu + 1.5, lo2 - .03, hi2 + .03, z_wall - 2.4, z_wall - 2.3)
    box(m, 'timber', ob, bu - 1.5, bu + 1.5, lo2 - .03, hi2 + .03, z_wall - .6, z_wall - .5)
    nb = Lh * .55
    lo3, hi3 = (Wh, Wh + .05) if front > 0 else (-Wh - .05, -Wh)
    box(m, 'timber', ob, nb - .5, nb + .5, lo3, hi3, z_wall - 2.4, z_wall - 1.2)
    box(m, 'glass', ob, nb - .42, nb + .42, lo3 - .01, hi3 + .01, z_wall - 2.3, z_wall - 1.3)


def main():
    pack, E0, N0, size, fp, mwfp = load()
    out = pack + '/scene'; os.makedirs(out, exist_ok=True)
    dtm, H, EE, NN = carve(pack, E0, N0, size, mwfp)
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
    # canopies and their posts
    for n, nm in (('west_canopy', 'Maldon West west platform canopy'), ('east_canopy', 'Maldon West east platform canopy')):
        m = M(n, 'canopy', nm, 'footprint measured; height and post spacing inferred', FOOT + 'roof at 4.0 m above the platform, posts every 4 m (guessed).')
        prism(m, fp[n], PT + 4.0, PT + 4.18, 'slate', top='slate', bottom=True)
        ob = Obb(fp[n]); u = -ob.L / 2 + 1
        while u <= ob.L / 2:
            for s_ in (1, -1):
                box(m, 'timber', Obb([ob.pt(u - .09, s_ * (ob.W / 2 - .6) - .09), ob.pt(u + .09, s_ * (ob.W / 2 - .6) + .09), ob.pt(u + .09, s_ * (ob.W / 2 - .6) - .09), ob.pt(u - .09, s_ * (ob.W / 2 - .6) + .09)]), -.09, .09, -.09, .09, PT, PT + 4.0)
            u += 4
    # station buildings on the platforms
    for n, nm, wh, rise in (('east_building', 'Maldon West east platform building', 3.7, 1.5), ('west_building', 'Maldon West west platform building', 3.4, 1.3), ('east_annex', 'Maldon West east platform annex', 3.2, 1.2)):
        m = M(n, 'building', nm, 'footprint measured; height, roof and windows inferred', FOOT + 'plain gabled box, no windows or doors yet.')
        prism(m, fp[n], PT, PT + wh, 'brick'); gable(m, Obb(fp[n]), PT + wh, rise); DT.facade(m, fp[n], PT, PT + wh, floors=1)
    # booking office (road level), corridor over the bridge deck, tower, and the two stairs: one group
    bo = Obb(fp['booking_office'])
    m = M('booking_office', 'station', 'Maldon West booking office (road level)', 'footprint measured; height, roof and chimney inferred', FOOT + 'cottage-style block over the north portal modelled from the 1910 photograph: steep slate roof, two chimney stacks, half-timbered porch gable, bay window. The porch is on the platform side, linking the two stairwells (Jon); the bay window is on the road side (guessed); heights are inferred.')
    rich_office(m, bo, fp['booking_office'], LEDGE, ROAD + 3.2)
    bd = Obb(fp['bridge_deck'])
    _aS, _aN = axis_at(OUTER_S), axis_at(OUTER_N); _dh = (_aN - _aS) / np.linalg.norm(_aN - _aS); _nh = np.array([-_dh[1], _dh[0]])
    class Face:                                                   # portal-face frame: u along the face, w metres out from it (towards the platforms)
        def pt(self, u, w): return _aN + _nh * u + _dh * w
    fc = Face()
    ends = []
    for n_ in ('stairs_west', 'stairs_east'):
        o_ = Obb(fp[n_]); uc = float((o_.c - _aN) @ _nh); ends += [uc - o_.W / 2, uc + o_.W / 2]
    u0c, u1c = min(ends), max(ends)                               # the walkway runs from one stair to the other
    m = M('corridor', 'building', 'Maldon West glazed companionway on the ledge above the north arch', 'run from the stair footprints; width, level, set-back, overhang and glazing inferred (ledge: Jon, from the pre-1938 and 1957 photographs)',
          FOOT + 'A narrow glazed walkway resting on a ledge cut back into the structure above the tunnel arch, oversailing it slightly for a little more room, with no timber supports (Jon). Shallow lean-to roof against the upper wall; a stair joins each end. Gone by 1957.', parent='booking_office')
    box(m, 'timber', fc, u0c, u1c, -BACK, OVER, LEDGE, LEDGE + .08)                                      # floor boards on the ledge
    box(m, 'timber', fc, u0c, u1c, OVER - .1, OVER, LEDGE, LEDGE + 1.0)                                  # boarded lower wall
    box(m, 'glass', fc, u0c, u1c, OVER - .08, OVER - .02, LEDGE + 1.0, LEDGE + 2.35)                     # glazing
    nm_ = int((u1c - u0c) / 1.2)
    for k_ in range(nm_ + 1):
        uu = u0c + k_ * (u1c - u0c) / nm_
        box(m, 'whitepaint', fc, uu - .035, uu + .035, OVER - .12, OVER + .02, LEDGE + 1.0, LEDGE + 2.4)
    box(m, 'whitepaint', fc, u0c, u1c, OVER - .12, OVER + .02, LEDGE + 2.35, LEDGE + 2.5)
    top_q = [(*fc.pt(u0c, -BACK), LEDGE + 2.95), (*fc.pt(u0c, OVER + .15), LEDGE + 2.5), (*fc.pt(u1c, OVER + .15), LEDGE + 2.5), (*fc.pt(u1c, -BACK), LEDGE + 2.95)]
    m.quad('slate', *top_q); m.quad('slate', *top_q[::-1])                                              # both faces: seen from above and from inside
    cE = bd.pt(bd.L / 2 - 2.2, 0)
    tw = Obb([cE + bd.d * 2.0 + bd.n * 2.0, cE + bd.d * 2.0 - bd.n * 2.0, cE - bd.d * 2.0 - bd.n * 2.0, cE - bd.d * 2.0 + bd.n * 2.0])
    m = M('tower', 'building', 'Maldon West brick tower', 'inferred from the pre-1938 photograph', 'Position, 4 x 4 m size and about 7 m height read from maldon-west-25_o.jpg; no map footprint.', parent='booking_office')
    tpoly = [tuple(tw.pt(a, b)) for a, b in ((-2, -2), (2, -2), (2, 2), (-2, 2))]
    prism(m, tpoly, PT, ROAD + 6.5, 'brick'); gable(m, tw, ROAD + 6.5, 2.4)
    for n, nm in (('stairs_west', 'Maldon West west covered stairway'), ('stairs_east', 'Maldon West east covered stairway')):
        ob = Obb(fp[n]); dc = np.array(bd.c)
        if np.linalg.norm(ob.pt(-ob.L / 2, 0) - dc) > np.linalg.norm(ob.pt(ob.L / 2, 0) - dc):
            pass
        else:
            ob.d = -ob.d; ob.n = -ob.n
        low_z, high_z = PT, LEDGE
        sm = M(n, 'stairs', nm, 'footprint measured; rise and glazing inferred', FOOT + 'enclosed stair, timber panelling below, glass above, glazed roof; assumed to rise towards the corridor.', parent='booking_office')
        h = ob.W / 2
        sheared(sm, 'timber', ob, 0, ob.L, -h, h, low_z, high_z, -.25, 0)
        for s_ in (-1, 1):
            w0, w1 = (s_ * h - .06, s_ * h + .06)
            sheared(sm, 'timber', ob, 0, ob.L, w0, w1, low_z, high_z, 0, 1.0)
            sheared(sm, 'glass', ob, 0, ob.L, w0, w1, low_z, high_z, 1.0, 2.6)
        sheared(sm, 'glass', ob, 0, ob.L, -h - .15, h + .15, low_z, high_z, 2.6, 2.75)
        for k in range(10):
            u0 = ob.L * k / 10; u1 = ob.L * (k + 1) / 10; zf = low_z + (high_z - low_z) * (u0 + u1) / 2 / ob.L - .25
            g0 = ground(*ob.pt((u0 + u1) / 2 - ob.L / 2, 0))
            if zf > g0 + .1:
                box(sm, 'brick', ob, u0 - ob.L / 2, u1 - ob.L / 2, -h, h, g0, zf)
    # tunnel: arched passage, spandrels and road on top, parapets over both portals (span, crown and width inferred)
    tm = M('tunnel', 'tunnel', 'Maldon West tunnel under Spital Road', 'length measured (about 62 m outer to outer); span 6.2 m, crown 5.0 m and width inferred; road level about rail + 7.8 m from the 1957 photograph', 'It carries TWO tracks (Jon, from the 1960s photograph and the map: two sets of rails 3.3 m apart at the mouth), so there is no room for a footway. Hatched strips on the 25-inch map give the outer faces at N 206326 and N 206389; arch span 6.2 m inferred from the two tracks; road deck taken at 33.8 m OD (today\'s ground over it is 34-36 m, bypass fill).')
    aS, aN = axis_at(OUTER_S), axis_at(OUTER_N); dvec = aN - aS; Lt = np.linalg.norm(dvec); dh = dvec / Lt; nh = np.array([-dh[1], dh[0]])
    R = 3.1; spring = D0 + 1.9; Wt = TUNNEL_HALF                                                   # 6.2 m span for two tracks (rails 3.27 m apart), crown 5.0 m above the rails
    def T(l, u, z): p = aS + dh * l + nh * u; return (p[0], p[1], z)
    arc = [(R * math.cos(math.pi - k * math.pi / 16), spring + R * math.sin(math.pi - k * math.pi / 16)) for k in range(17)]
    Lb = Lt - BACK                                                                                    # upper wall line at the north end
    for la, lb, top in ((0, Lb, ROAD), (Lb, Lt, LEDGE)):
        for s0, s1 in ((-Wt, -R), (R, Wt)):
            quads = [(T(la, s0, D0), T(lb, s0, D0), T(lb, s0, top), T(la, s0, top)), (T(lb, s1, D0), T(la, s1, D0), T(la, s1, top), T(lb, s1, top))]
            if la == 0:
                quads.append((T(0, s1, D0), T(0, s0, D0), T(0, s0, ROAD), T(0, s1, ROAD)))
            if lb == Lt:
                quads += [(T(Lt, s0, D0), T(Lt, s1, D0), T(Lt, s1, LEDGE), T(Lt, s0, LEDGE)), (T(Lb, s0, LEDGE), T(Lt, s0, LEDGE), T(Lt, s1, LEDGE), T(Lb, s1, LEDGE))]
            for q in quads:                              # no top face at road level: the terrain is the cover (it carries the painted road)
                tm.quad('bluebrick', *q)
        for k in range(16):
            (u0, z0), (u1, z1) = arc[k], arc[k + 1]
            tm.quad('bluebrick', T(la, u0, z0), T(lb, u0, z0), T(lb, u1, z1), T(la, u1, z1))
            if la == 0:
                tm.quad('bluebrick', T(0, u0, z0), T(0, u1, z1), T(0, u1, ROAD), T(0, u0, ROAD))
            if lb == Lt:
                tm.quad('bluebrick', T(Lt, u1, z1), T(Lt, u0, z0), T(Lt, u0, LEDGE), T(Lt, u1, LEDGE))
    tm.quad('stone', T(Lb, -R, LEDGE), T(Lt, -R, LEDGE), T(Lt, R, LEDGE), T(Lb, R, LEDGE))             # ledge over the arch
    tm.quad('brick', T(Lb, -Wt, LEDGE), T(Lb, Wt, LEDGE), T(Lb, Wt, ROAD + 1.5), T(Lb, -Wt, ROAD + 1.5))  # set-back upper wall (replaces the north parapet)
    # the lip: a projecting course with small brackets under it (it outlives the companionway: it shows in the 1957 photograph)
    box(tm, 'stone', fc, u0c, u1c, 0, OVER, LEDGE - .22, LEDGE)
    nb_ = int((u1c - u0c) / 2.4)
    for k_ in range(nb_ + 1):
        uu = u0c + .15 + k_ * (u1c - u0c - .3) / nb_
        if abs(uu) < R and LEDGE - .6 < spring + math.sqrt(R * R - uu * uu):
            continue
        box(tm, 'stone', fc, uu - .1, uu + .1, 0, OVER * .75, LEDGE - .5, LEDGE - .22)
    # doorway (between two windows) and windows in the upper wall: they open off the companionway; the door is bricked up by 1957 (Jon)
    for x0, x1, z0, z1, mat in ((-5.9, -4.9, LEDGE + 1.2, LEDGE + 2.5, 'glass'), (4.9, 5.9, LEDGE + 1.2, LEDGE + 2.5, 'glass'), (-.55, .55, LEDGE, LEDGE + 2.35, 'brick' if ERA == '1957' else 'door')):
        box(tm, mat, fc, x0, x1, -BACK, -BACK + .06, z0, z1)
    for l in (0,):
        tm.quad('stone', T(l, -Wt, ROAD), T(l + .5, -Wt, ROAD), T(l + .5, Wt, ROAD), T(l, Wt, ROAD))
        tm.quad('stone', T(l, -Wt, ROAD + .9), T(l, Wt, ROAD + .9), T(l + .5, Wt, ROAD + .9), T(l + .5, -Wt, ROAD + .9))
        tm.quad('stone', T(l, -Wt, ROAD), T(l, Wt, ROAD), T(l, Wt, ROAD + .9), T(l, -Wt, ROAD + .9))
        tm.quad('stone', T(l + .5, Wt, ROAD), T(l + .5, -Wt, ROAD), T(l + .5, -Wt, ROAD + .9), T(l + .5, Wt, ROAD + .9))
    # archivolt: a stone ring round each portal arch (a header ring and voussoir band as in the 1960s photographs)
    for l_ in (0.0, Lt):
        sgn = -1 if l_ == 0.0 else 1
        for k in range(16):
            ang0, ang1 = math.pi - k * math.pi / 16, math.pi - (k + 1) * math.pi / 16
            r0, r1 = R, R + .55
            p = lambda r_, an: T(l_ + sgn * .06, r_ * math.cos(an), spring + r_ * math.sin(an))
            if l_ == 0.0:
                tm.quad('stone', p(r0, ang0), p(r1, ang0), p(r1, ang1), p(r0, ang1))
            else:
                tm.quad('stone', p(r0, ang1), p(r1, ang1), p(r1, ang0), p(r0, ang0))
        for sd in (-1, 1):                                                                           # stone springers
            tm.quad('stone', T(l_ + sgn * .06, sd * R, D0), T(l_ + sgn * .06, sd * (R + .55), D0), T(l_ + sgn * .06, sd * (R + .55), spring), T(l_ + sgn * .06, sd * R, spring)) if sd > 0 else tm.quad('stone', T(l_ + sgn * .06, sd * (R + .55), D0), T(l_ + sgn * .06, sd * R, D0), T(l_ + sgn * .06, sd * R, spring), T(l_ + sgn * .06, sd * (R + .55), spring))
    # goods shed (survives) and the other yard buildings on the carved ground
    gs = Obb(fp['goods_shed']); z = ground(*gs.c)
    m = M('goods_shed', 'goods_shed', 'Maldon West goods shed (Maldon Metals Ltd, survives)', 'footprint measured; height inferred', FOOT + '46 x 14 m; the surviving building has a round window in the gable (not yet modelled).', era='1890s-present')
    prism(m, fp['goods_shed'], z, z + 5.4, 'brick'); gable(m, gs, z + 5.4, 3.9); DT.facade(m, fp['goods_shed'], z, z + 5.4, win=(1.0, 1.4), spacing=5.0, sill=2.4, floors=1)
    for n, nm, typ, wh, rise in (('shed_office', 'Maldon West goods shed office', 'building', 3.0, 1.4), ('house_nw', 'House north-west of the yard', 'building', 5.0, 2.2), ('house_w2', 'House west of the yard', 'building', 5.0, 2.2),
                                 ('house_e', 'House east of the yard', 'building', 5.0, 2.2), ('cottage', 'Cottage by the road', 'building', 5.0, 2.2)):
        zz = ground(*Obb(fp[n]).c); m = M(n, typ, nm, 'footprint measured; height and roof inferred', FOOT + 'plain gabled box.')
        prism(m, fp[n], zz, zz + wh, 'brick'); gable(m, Obb(fp[n]), zz + wh, rise); DT.facade(m, fp[n], zz, zz + wh, floors=2 if wh >= 5 else 1)
    sbo = Obb(fp['signal_box']); zz = ground(*sbo.c); m = M('signal_box', 'signal_box', 'Maldon West signal box', 'footprint measured; form and height from the Maldon East signal box photograph', FOOT + 'ECC survey puts the box at the east entrance of the tunnel. Drawn after the Maldon East box photograph: brick base, glazed timber cabin, slate roof, chimney, external stair.')
    fr_sb = Fr(sbo.c, sbo.d); west_ = -1 if (sbo.c[0] > np.interp(sbo.c[1], np.array(mwfp['axis'])[:, 1] - N0, np.array(mwfp['axis'])[:, 0] - E0)) else 1
    signal_box(m, fr_sb, L=min(6.4, sbo.L), W=min(4.2, sbo.W), z0=zz, board='nameboard_mw', front=west_ * (1 if fr_sb.n[0] < 0 else -1) * -1)
    zz = ground(*Obb(fp['weighing_machine']).c); m = M('weighing_machine', 'building', 'Maldon West weighing machine', 'footprint measured', FOOT + 'low platform.')
    prism(m, fp['weighing_machine'], zz, zz + .5, 'door', top='door')
    zz = ground(*Obb(fp['end_side_dock']).c); m = M('end_side_dock', 'building', 'Maldon West end and side loading dock', 'footprint measured; height inferred', FOOT + '1.1 m dock.')
    prism(m, fp['end_side_dock'], zz - .2, zz + 1.1, 'concrete', top='concrete')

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
    NORTH_MERGE = (ERA == 'later')                                                                     # the double track ran north to Maldon East at its peak; the LNER singled it after 1923
    # the two roads sit centred in the gap between the platform faces (traced), not on the snapped axis, so neither is absorbed by a platform
    def _cross(P_, y):
        xs_ = []
        for i_ in range(len(P_)):
            a_, b_ = P_[i_], P_[(i_ + 1) % len(P_)]
            if (a_[1] - y) * (b_[1] - y) < 0:
                xs_.append(a_[0] + (y - a_[1]) / (b_[1] - a_[1]) * (b_[0] - a_[0]))
        return sorted(xs_)
    _ys = np.arange(OUT_N_ + 1, 492.0, 1.0); _sh = []
    for y_ in _ys:
        w_, e_ = _cross(fp['west_platform'], y_), _cross(fp['east_platform'], y_)
        _sh.append(((w_[-1] + e_[0]) / 2 - axx(y_)) if (w_ and e_) else np.nan)
    _sh = np.array(_sh); _ok = ~np.isnan(_sh)
    _sh = np.interp(_ys, _ys[_ok], _sh[_ok]); _sh = np.convolve(np.pad(_sh, 6, mode='edge'), np.ones(13) / 13, mode='valid')
    def centre_shift(n_):
        y_ = n_ - N0
        if y_ <= _ys[0] or y_ >= 492.0 + 8: return 0.0
        v_ = float(np.interp(y_, _ys, _sh)); return v_ * float(sm((y_ - _ys[0]) / 8.0)) * float(1 - sm((y_ - 492.0) / 8.0))
    SP_PLAT = 1.635
    def road_off(s_, n_): return centre_shift(n_) + s_ * SP_PLAT * ((1 - sm((n_ - (Y_MERGE + N0)) / RAMP)) if NORTH_MERGE else 1.0)
    def line(y0, y1, off_fn, step=1.0):
        pts = []
        for y in np.arange(y0, y1, step):
            nx_, ny_ = frame_at(y); o = off_fn(y + N0); pts.append((axx(y) + nx_ * o, y + ny_ * o, axz(y)))
        return np.array(pts)
    pieces = {'single': ([((lambda n_: 0.0), (Y_MERGE + RAMP, 540))] if NORTH_MERGE else []),
              'road_w': [((lambda n_: road_off(-1, n_)), (OUT_S_, (Y_MERGE + RAMP) if NORTH_MERGE else 540))], 'road_e': [((lambda n_: road_off(1, n_)), (OUT_S_, (Y_MERGE + RAMP) if NORTH_MERGE else 540))]}
    for tname, (ox, oy) in {'sw': (0, 0), 'se': (256, 0), 'nw': (0, 256), 'ne': (256, 256)}.items():
        def clip(P_):
            m_ = (P_[:, 0] >= ox - 2) & (P_[:, 0] < ox + 258) & (P_[:, 1] >= oy - 2) & (P_[:, 1] < oy + 258); return P_[m_]
        for pn, items in pieces.items():
            trk = Mesh('track_' + tname + '_' + pn); nsl = 0
            for fn, (y0, y1) in items:
                P_ = clip(line(max(0, y0), y1, fn))
                if len(P_) > 3:
                    DT.add_track(trk, P_); nsl += len(P_)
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
    for tname, (ox, oy) in {'sw': (0, 0), 'se': (256, 0)}.items():
        for k, pl in ytr.items():
            ytm = Mesh('yard_track_' + tname + '_' + k)
            sg = np.hypot(*np.diff(pl, axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); t_ = np.arange(0, cc[-1], 1.0)
            P_ = np.stack([np.interp(t_, cc, pl[:, 0]), np.interp(t_, cc, pl[:, 1]), RZ_N(np.interp(t_, cc, pl[:, 1]) + N0)], 1)
            P_ = P_[(P_[:, 0] >= ox - 2) & (P_[:, 0] < ox + 258) & (P_[:, 1] >= oy - 2) & (P_[:, 1] < oy + 258)]
            if len(P_) > 6:
                DT.add_track(ytm, P_)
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
    gs_ = Obb(fp['goods_shed']); zs = ground(*gs_.c); gm = REC['goods_shed']['mesh']; WH_ = 5.4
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
    top = gs_.pt(Lh_ + .42, 0); disc(gm, 'stone', (top[0], top[1], zs + WH_ + 2.2), (gs_.n[0], gs_.n[1]), 1, .98, face=+1)
    disc(gm, 'glass', (top[0] + gs_.d[0] * .03, top[1] + gs_.d[1] * .03, zs + WH_ + 2.2), (gs_.n[0], gs_.n[1]), 1, .72, face=+1)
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
    for nm in ('west_platform', 'east_platform'):                                                              # lamps along the platforms
        ob = Obb(fp[nm]); lm = Mesh('lamps_' + nm); u = -ob.L / 2 + 6
        while u < ob.L / 2 - 3:
            c0 = ob.pt(u, 0)
            box(lm, 'iron', Obb([c0 + (-.06, -.06), c0 + (.06, -.06), c0 + (.06, .06), c0 + (-.06, .06)]), -.06, .06, -.06, .06, PT, PT + 3.2)
            box(lm, 'glass', Obb([c0 + (-.2, -.2), c0 + (.2, -.2), c0 + (.2, .2), c0 + (-.2, .2)]), -.2, .2, -.2, .2, PT + 3.2, PT + 3.6)
            u += 18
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
        ob = Obb(fp[n_]); bm = Mesh('baskets'); u = -ob.L / 2 + 1; idx = 0; cnt = 0
        while u <= ob.L / 2:
            for s_ in (1, -1):
                if idx % 2 == 0:
                    post = ob.pt(u, s_ * (ob.W / 2 - .6)); inward = -s_ * ob.n
                    bc = post + inward * .55
                    box(bm, 'iron', Fr(post + inward * .27, inward), -.28, .28, -.02, .02, PT + 3.3, PT + 3.36)                                  # bracket arm
                    basket(bm, bc[0], bc[1], PT + 3.05, idx + cnt); cnt += 1
            u += 4; idx += 1
        REC['baskets_' + n_] = {'mesh': bm, 'type': 'planting', 'name': nm_, 'confidence': 'DRESSING: station-garden hanging baskets typical of the period; spacing guessed', 'status': 'hypothesis',
                                'notes': 'A basket on every second canopy post, on a bracket facing the platform: the line kept in peak condition (c.1910). Safe to hide.', 'parent': n_, 'era': '1889-1939'}
        cm_ = REC[n_]['mesh']                                                                         # cream-painted valance round the canopy edge
        P_ = fp[n_]
        for i_ in range(len(P_)):
            a, b = np.array(P_[i_]), np.array(P_[(i_ + 1) % len(P_)]); L_ = np.linalg.norm(b - a)
            if L_ > 1.2:
                box(cm_, 'cream', Fr((a + b) / 2, b - a), -L_ / 2, L_ / 2, -.04, .04, PT + 3.66, PT + 4.0)
    def nameboard(m, ob, u, mat):
        sd = 1 if np.linalg.norm(ob.pt(0, ob.W / 2) - np.array([np.interp(ob.c[1], ax2[:, 1], ax2[:, 0]), ob.c[1]])) < np.linalg.norm(ob.pt(0, -ob.W / 2) - np.array([np.interp(ob.c[1], ax2[:, 1], ax2[:, 0]), ob.c[1]])) else -1
        wb = -sd * (ob.W / 2 - .4)                                                                    # on the back of the platform, facing the track
        face = ob.n * sd                                                                              # toward the track
        p1, p2 = ob.pt(u - 1.3, wb), ob.pt(u + 1.3, wb)
        for pu in (-1.1, 1.1):
            p = ob.pt(u + pu, wb); box(m, 'whitepaint', Fr(p, (1, 0)), -.05, .05, -.05, .05, PT, PT + 1.75)
        rvec = np.array([-face[1], face[0]])                                                          # the viewer's right when looking at the board from the track
        a, b = (p1, p2) if np.dot(p2 - p1, rvec) > 0 else (p2, p1)
        off = face * .06; z0, z1 = PT + 1.05, PT + 1.7
        q = [(a[0] + off[0], a[1] + off[1], z0, 0, 0), (b[0] + off[0], b[1] + off[1], z0, 1, 0), (b[0] + off[0], b[1] + off[1], z1, 1, 1), (a[0] + off[0], a[1] + off[1], z1, 0, 1)]
        m.quad(mat, *q)
    nb_ = Mesh('nameboards')
    for pn in ('west_platform', 'east_platform'):
        ob = Obb(fp[pn])
        for uu in (-ob.L / 3, 0.0, ob.L / 3):
            nameboard(nb_, ob, uu, 'nameboard_mw')
    REC['nameboards'] = {'mesh': nb_, 'type': 'sign', 'name': 'MALDON WEST nameboards', 'confidence': 'DRESSING: three boards per platform, facing the track; lettering style and spacing guessed', 'status': 'hypothesis',
                         'notes': 'Navy boards with white lettering and border on white posts. The real GER board style is not yet checked against a photograph.', 'parent': None, 'era': '1889-1957'}
    bf = Mesh('benches')
    for pn in ('west_platform', 'east_platform'):
        ob = Obb(fp[pn])
        for uu in (-ob.L / 4, ob.L / 5):
            sd = -1 if pn == 'west_platform' else 1
            p = ob.pt(uu, sd * (ob.W / 2 - .45)); fr_ = Fr(p, ob.d)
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
                za, zb = ground(*a) + .0, ground(*b)
                box(fm, 'whitepaint', Fr(a, b - a), -.06, .06, -.06, .06, za, za + 1.1)
                L_ = np.linalg.norm(b - a); fr_ = Fr((a + b) / 2, b - a); zm = (za + zb) / 2
                box(fm, 'whitepaint', fr_, -L_ / 2, L_ / 2, -.025, .025, zm + .8, zm + .88); gotf += 1
        if gotf:
            REC['fence_' + tname] = {'mesh': fm, 'type': 'fence', 'name': f'White post-and-rail fence along the cutting tops ({tname.upper()} tile)', 'confidence': 'DRESSING: boundary fence along the traced cutting edges; style guessed', 'status': 'hypothesis',
                                     'notes': 'Posts every 2.4 m and a top rail, painted white: the line kept in peak condition.', 'parent': None, 'era': '1889-1957'}
    if ERA == '1957':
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
        spital = [((x_ + E0), (y_ + N0)) for x_, y_ in ((265.0, 311.7), (272.5, 345.0), (281.7, 370.0), (293.3, 400.0), (315.0, 433.3), (340.0, 456.7))]
        DT.ground_texture(sub, e0, n0, axis_bng, plat_bng, size=1024, seed=hash(tname) % 1000, roads=[(np.array(spital), 11.0)]).save(d + '/ground_1024.png')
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
    H, REC, size, E0, N0, out, mwfp = main()
    write_pack(out_root, H, REC, size, E0, N0, mwfp, fp, pack)


if __name__ == '__main__':
    run()
