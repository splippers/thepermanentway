#!/usr/bin/env python3
"""The pair of houses above the south portal of the Spital Road tunnel, and the ground layout round them.

One source for both models: mw_scene.py (VR packs) imports build(); running this file writes maldon3d/mw_house.js
for the browser viewer.

PLAN (outline, plot, roads, boundary lines) is traced from the Ordnance Survey 25-inch map of Essex (1890s), courtesy of
the National Library of Scotland, about 1-2 m. HEIGHTS and APPEARANCE are estimated from the building as it looks today
(Google Street View, March 2009 and April 2024, viewed for measurement only; no imagery is used as a texture), about
+-0.5 m. Today's look is not evidence of how it looked when the railway was open. The back roof was glimpsed through
trees from the east (May 2024): a long plain tiled slope and the central chimney. The back walls, the back windows and
the east wing have not been seen clearly and are guesses. Modern solar panels are left out.

    python3 tools/alignment/mw_house.py
"""
import json, math, pathlib
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _bng(pts):
    """Trace pixels (12 px per metre, top left at E 584174, N 206390) to British National Grid."""
    return [[round(584174 + x / 12, 1), round(206390 - y / 12, 1)] for x, y in pts]


# ------------------------------------------------------------ plan, from the 1890s map
OUTLINE = _bng([(486, 397), (568, 433), (556, 462), (609, 483), (588, 539), (535, 519), (515, 556), (437, 522)])
MAIN = _bng([(437, 522), (486, 397), (568, 433), (515, 556)])                     # SW, NW, NE, SE
WING = _bng([(556, 462), (609, 483), (588, 539), (535, 519)])
SURFACES = {
    # Spital Road, including the open ground in front of the booking office
    'road': _bng([(95, 80), (130, 200), (180, 380), (198, 500), (197, 610), (170, 700), (80, 840), (232, 840), (283, 742), (415, 437),
                  (540, 120), (600, 0), (420, 0), (380, 55), (325, 70), (312, 120), (205, 165), (190, 95)]),
    # the lane on the east side of the plot
    'lane': _bng([(600, 0), (625, 0), (655, 150), (700, 500), (728, 665), (800, 800), (830, 840), (770, 840), (665, 700), (655, 655),
                  (590, 160), (578, 117), (558, 111), (540, 120)]),
    # the triangular plot the houses stand in
    'plot': _bng([(283, 742), (415, 437), (540, 120), (558, 111), (578, 117), (590, 160), (655, 655)]),
}
LINES = {
    'road_wall': _bng([(283, 742), (415, 437), (540, 120), (558, 111), (578, 117), (590, 160)]),
    'lane_side': _bng([(590, 160), (655, 655)]),
    'south_side': _bng([(655, 655), (283, 742)]),
    'south_outer': _bng([(665, 682), (270, 775)]),
    'party_west': _bng([(418, 437), (464, 456)]),                                  # the line across the plot and building
    'party_east': _bng([(598, 497), (640, 517)]),
}
# gate piers: rough, where sight lines from the April 2024 view meet the map's road boundary
GATE_PIERS = [[584209.6, 206356.2], [584207.2, 206350.4], [584205.4, 206346.4]]

# ------------------------------------------------------------ heights above the ground at the house, from today's views
EAVES, GUTTER, RIDGE = 3.65, 4.8, 7.1          # low eaves; flat gutter across each clipped end gable; main ridge
RIDGE_HALF = 2.9                               # half length of the ridge: the ends are half-hipped
CAP, POTS = 8.3, 8.9                           # chimney cap and pot tops
GABLE_U, GABLE_HALF, GABLE_FOOT, GABLE_APEX = 2.4, 1.5, 4.55, 5.75


class House:
    def __init__(self):
        self.g = {}                            # (material, draped) -> [triangle of (E, N, height)]
        sw, nw, ne, se = (np.array(p) for p in MAIN)
        self.c = (sw + nw + ne + se) / 4
        u = (nw - sw) + (ne - se); self.U = u / np.linalg.norm(u)           # along the front, towards the north-north-east
        self.W = np.array([-self.U[1], self.U[0]])                           # out of the front, towards Spital Road
        self.L = float((np.linalg.norm(nw - sw) + np.linalg.norm(ne - se)) / 2)
        self.D = float((np.linalg.norm(sw - se) + np.linalg.norm(nw - ne)) / 2)

    def P(self, u, w, h):
        p = self.c + self.U * u + self.W * w
        return (float(p[0]), float(p[1]), float(h))

    def tri(self, mat, a, b, c, drape=False):
        self.g.setdefault((mat, drape), []).append((a, b, c))

    def face(self, mat, pts, out):
        """Convex face given in local (u, w, h), wound so that it faces the local direction `out`."""
        q = np.array(pts, float); n = np.zeros(3)
        for i in range(len(q)):
            n += np.cross(q[i], q[(i + 1) % len(q)])
        if n @ np.array(out, float) < 0:
            pts = pts[::-1]
        w = [self.P(*p) for p in pts]
        for i in range(1, len(w) - 1):
            self.tri(mat, w[0], w[i], w[i + 1])

    def box(self, mat, u0, u1, w0, w1, h0, h1):
        c = lambda u, w, h: (u, w, h)
        self.face(mat, [c(u0, w0, h1), c(u1, w0, h1), c(u1, w1, h1), c(u0, w1, h1)], (0, 0, 1))
        self.face(mat, [c(u0, w0, h0), c(u1, w0, h0), c(u1, w1, h0), c(u0, w1, h0)], (0, 0, -1))
        for w, s in ((w0, -1), (w1, 1)):
            self.face(mat, [c(u0, w, h0), c(u1, w, h0), c(u1, w, h1), c(u0, w, h1)], (0, s, 0))
        for u, s in ((u0, -1), (u1, 1)):
            self.face(mat, [c(u, w0, h0), c(u, w1, h0), c(u, w1, h1), c(u, w0, h1)], (s, 0, 0))

    def strip(self, mat, a, b, thick, out):
        """A flat board of width `thick` (downwards) along the edge a-b: barge boards and gutters."""
        a2 = (a[0], a[1], a[2] - thick); b2 = (b[0], b[1], b[2] - thick)
        self.face(mat, [a, b, b2, a2], out)

    def window(self, face, along, h0, h1, width, lights=2):
        """face: 'front' | 'back' | 'south' | 'north'; along = u on front/back, w on the ends."""
        hl, hw = self.L / 2, self.D / 2
        def slab(mat, a0, a1, z0, z1, proud):
            if face in ('front', 'back'):
                s = 1 if face == 'front' else -1
                self.box(mat, a0, a1, *sorted((s * hw, s * (hw + proud))), z0, z1)
            else:
                s = 1 if face == 'north' else -1
                self.box(mat, *sorted((s * hl, s * (hl + proud))), a0, a1, z0, z1)
        a0, a1 = along - width / 2, along + width / 2
        slab('whitepaint', a0 - .08, a1 + .08, h0 - .08, h1 + .08, .05)
        slab('glass', a0, a1, h0, h1, .08)
        for k in range(1, lights):
            x = a0 + width * k / lights
            slab('whitepaint', x - .035, x + .035, h0, h1, .10)
        slab('whitepaint', a0, a1, h0 + (h1 - h0) * .66, h0 + (h1 - h0) * .66 + .06, .10)
        slab('stone', a0 - .15, a1 + .15, h0 - .17, h0 - .08, .14)

    # -------------------------------------------------------- the building
    def building(self):
        hl, hw = self.L / 2, self.D / 2
        BRICK_TOP = 2.55
        ov, vg = .38, .30                                       # eaves overhang and verge overhang
        slope = (RIDGE - EAVES) / (hw + .05)
        wg = (RIDGE - GUTTER) / slope                           # half width of the roof at gutter height
        roof_h = lambda w: RIDGE - slope * abs(w)
        # walls: red brick below, pebbledash above
        for s in (1, -1):
            self.face('brick', [(-hl, s * hw, -.4), (hl, s * hw, -.4), (hl, s * hw, BRICK_TOP), (-hl, s * hw, BRICK_TOP)], (0, s, 0))
            self.face('roughcast', [(-hl, s * hw, BRICK_TOP), (hl, s * hw, BRICK_TOP), (hl, s * hw, EAVES), (-hl, s * hw, EAVES)], (0, s, 0))
        for e in (1, -1):
            u = e * hl
            self.face('brick', [(u, -hw, -.4), (u, hw, -.4), (u, hw, BRICK_TOP), (u, -hw, BRICK_TOP)], (e, 0, 0))
            self.face('roughcast', [(u, -hw, BRICK_TOP), (u, hw, BRICK_TOP), (u, hw, roof_h(hw) - .02), (u, wg, GUTTER), (u, -wg, GUTTER), (u, -hw, roof_h(hw) - .02)], (e, 0, 0))
        # main roof: two long planes and a hip over each clipped gable
        we = hw + ov; he = roof_h(we)
        for s in (1, -1):
            self.face('slate', [(-hl - vg, s * we, he), (hl + vg, s * we, he), (hl + vg, s * wg, GUTTER), (RIDGE_HALF, 0, RIDGE), (-RIDGE_HALF, 0, RIDGE), (-hl - vg, s * wg, GUTTER)], (0, s, 1))
            self.strip('whitepaint', (-hl - vg, s * we, he), (hl + vg, s * we, he), .14, (0, s, 0))
        for e in (1, -1):
            u = e * (hl + vg)
            self.face('slate', [(u, -wg, GUTTER), (u, wg, GUTTER), (e * RIDGE_HALF, 0, RIDGE)], (e, 0, 1))
            self.strip('whitepaint', (u, -wg, GUTTER), (u, wg, GUTTER), .16, (e, 0, 0))
            for s in (1, -1):
                self.strip('whitepaint', (u, s * we, he), (u, s * wg, GUTTER), .22, (e, 0, 0))
                self.face('whitepaint', [(e * hl, s * we, he - .02), (u, s * we, he - .02), (u, s * wg, GUTTER - .02), (e * hl, s * wg, GUTTER - .02)], (0, 0, -1))
        # the two matching front gables
        fw = hw + .22
        back = (RIDGE - GABLE_APEX) / slope                     # where each gable's ridge runs into the main roof
        for g in (-GABLE_U, GABLE_U):
            a, b = g - GABLE_HALF, g + GABLE_HALF
            self.face('roughcast', [(g - 1.1, fw, 2.55), (g + 1.1, fw, 2.55), (g + 1.1, fw, GABLE_FOOT), (g - 1.1, fw, GABLE_FOOT)], (0, 1, 0))
            for x, s in ((g - 1.1, -1), (g + 1.1, 1)):
                self.face('roughcast', [(x, hw, 2.55), (x, fw, 2.55), (x, fw, GABLE_FOOT), (x, hw, GABLE_FOOT)], (s, 0, 0))
            self.face('redtile', [(a + .18, fw + .02, GABLE_FOOT), (b - .18, fw + .02, GABLE_FOOT), (g, fw + .02, GABLE_APEX - .12)], (0, 1, 0))
            self.strip('whitepaint', (a - .05, fw + .22, GABLE_FOOT), (g, fw + .22, GABLE_APEX + .03), .2, (0, 1, 0))
            self.strip('whitepaint', (g, fw + .22, GABLE_APEX + .03), (b + .05, fw + .22, GABLE_FOOT), .2, (0, 1, 0))
            for x, s in ((a, -1), (b, 1)):
                wi = (RIDGE - GABLE_FOOT) / slope
                self.face('redtile', [(x, fw + .22, GABLE_FOOT), (g, fw + .22, GABLE_APEX + .03), (g, back, GABLE_APEX + .03), (x, min(wi, hw), GABLE_FOOT)], (s, 0, 1))
            # first floor casement in the gable (head above the eaves)
            for mat, dx, z0, z1, pr in (('whitepaint', .70, 3.22, 4.52, .05), ('glass', .62, 3.30, 4.44, .08)):
                self.box(mat, g - dx, g + dx, fw, fw + pr, z0, z1)
            for x in (g - .21, g + .21):
                self.box('whitepaint', x - .035, x + .035, fw, fw + .1, 3.30, 4.44)
            self.box('whitepaint', g - .62, g + .62, fw, fw + .1, 4.02, 4.08)
            self.box('stone', g - .85, g + .85, fw, fw + .16, 3.12, 3.22)
            # ground floor: window with a brick arch
            self.window('front', g * .85, .85, 2.0, 1.25, lights=3)
            for k in range(7):
                x0 = g * .85 - .75 + k * 1.5 / 7; rise = .22 * math.sin(math.pi * (k + .5) / 7)
                self.box('brick', x0, x0 + 1.5 / 7, hw, hw + .11, 2.05 + rise, 2.27 + rise)
        # short tiled hood between the gables
        self.face('redtile', [(-GABLE_U + 1.1, hw + .55, 2.5), (GABLE_U - 1.1, hw + .55, 2.5), (GABLE_U - 1.1, hw, 2.95), (-GABLE_U + 1.1, hw, 2.95)], (0, 1, 1))
        # a tiled porch and door at each end of the front, one for each house
        for e in (1, -1):
            u0, u1 = sorted((e * (hl - 1.7), e * (hl + .05)))
            self.face('redtile', [(u0, hw + 1.0, 2.15), (u1, hw + 1.0, 2.15), (u1, hw, 2.75), (u0, hw, 2.75)], (0, 1, 1))
            self.box('door', (u0 + u1) / 2 - .48, (u0 + u1) / 2 + .48, hw, hw + .05, -.1, 2.05)
            for x in (u0 + .1, u1 - .1):
                self.box('whitepaint', x - .06, x + .06, hw + .85, hw + .97, -.1, 2.15)
        # south end as seen: three narrow upper windows (the middle one lower), white rendered ground floor
        for w, h0, h1 in ((2.15, 3.35, 4.55), (.37, 2.85, 4.0), (-1.7, 3.3, 4.45)):
            self.window('south', w, h0, h1, .75, lights=1)
        self.box('whitepaint', -hl - .12, -hl, -1.6, 3.0, -.2, 2.55)
        # north end: assumed to mirror the south (not seen)
        for w, h0, h1 in ((2.15, 3.35, 4.55), (-1.7, 3.3, 4.45)):
            self.window('north', w, h0, h1, .75, lights=1)
        # back windows: guesses
        for u in (-3.6, -1.4, 1.4, 3.6):
            self.window('back', u, 2.75, 3.45, .9)
            self.window('back', u, .85, 2.05, .9)
        # the central chimney on the party wall: brick shaft, oversailing cap, five pots
        self.box('brick', -.42, .42, -.8, .8, EAVES, CAP - .32)
        self.box('brick', -.52, .52, -.9, .9, CAP - .32, CAP - .14)
        self.box('brick', -.47, .47, -.85, .85, CAP - .14, CAP)
        for k in range(5):
            w = -.62 + k * .31
            self.box('redtile', -.13, .13, w - .11, w + .11, CAP, POTS - (.06 if k % 2 else 0))
        self.wing()

    def wing(self):
        """The narrower eastern part shown on the map. Not seen: low walls and a plain gabled roof are guesses."""
        loc = []
        for p in WING:
            d = np.array(p) - self.c
            loc.append((float(d @ self.U), float(d @ self.W)))
        u0, u1 = min(p[0] for p in loc), max(p[0] for p in loc)
        w0, w1 = min(p[1] for p in loc), -self.D / 2
        EH, RH, um = 2.8, 4.25, (u0 + u1) / 2
        self.box('roughcast', u0, u1, w0, w1, -.4, EH)
        for a, s in ((u0 - .2, -1), (u1 + .2, 1)):
            self.face('slate', [(a, w0 - .2, EH - .08), (um, w0 - .2, RH), (um, w1, RH), (a, w1, EH - .08)], (s, 0, 1))
        self.face('roughcast', [(u0, w0, EH), (u1, w0, EH), (um, w0, RH - .08)], (0, -1, 0))

    # -------------------------------------------------------- the ground layout
    def surface(self, mat, poly, lift, earcut, step=1.0):
        poly = [tuple(p) for p in poly]
        a = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
        if a < 0:
            poly = poly[::-1]
        def split(t):
            e = [math.dist(t[i], t[(i + 1) % 3]) for i in range(3)]; k = e.index(max(e))
            if e[k] <= step:
                yield t
                return
            p, q, r = t[k], t[(k + 1) % 3], t[(k + 2) % 3]; m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            yield from split((p, m, r)); yield from split((m, q, r))
        for i, j, k in earcut(poly):
            for t in split((poly[i], poly[j], poly[k])):
                self.tri(mat, *[(float(x), float(y), lift) for x, y in t], drape=True)

    def wall(self, mat, line, thick, height, base=-.3, step=1.5):
        """A wall or fence that follows the ground along a traced line."""
        for a, b in zip(line, line[1:]):
            a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); n = max(1, int(math.ceil(L / step)))
            t = (b - a) / L; s = np.array([-t[1], t[0]]) * thick / 2
            v = lambda x, h: (float(x[0]), float(x[1]), float(h))
            for c0, c1, c2, c3 in ((v(a + s, base), v(a - s, base), v(a - s, height), v(a + s, height)),          # end faces
                                   (v(b - s, base), v(b + s, base), v(b + s, height), v(b - s, height))):
                self.tri(mat, c0, c1, c2, True); self.tri(mat, c0, c2, c3, True)
            for i in range(n):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                for c0, c1, c2, c3 in ((v(p - s, base), v(q - s, base), v(q - s, height), v(p - s, height)),
                                       (v(q + s, base), v(p + s, base), v(p + s, height), v(q + s, height)),
                                       (v(p - s, height), v(q - s, height), v(q + s, height), v(p + s, height))):
                    self.tri(mat, c0, c1, c2, True); self.tri(mat, c0, c2, c3, True)

    def pier(self, at, size, height, mat='brick'):
        e, n = at; h = size / 2
        self.wall(mat, [[e - h, n], [e + h, n]], size, height, step=size)
        self.wall('stone', [[e - h - .06, n], [e + h + .06, n]], size + .12, height + .1, base=height, step=size + .12)

    def boundaries(self):
        piers = GATE_PIERS
        # the road wall, broken for the gate between the two southern piers (gate position approximate)
        sw, mid, apex = (np.array(p) for p in LINES['road_wall'][:3])
        on = lambda N: [float(np.interp(N, [sw[1], mid[1], apex[1]], [sw[0], mid[0], apex[0]])), float(N)]
        g0, g1 = piers[2][1], piers[1][1]
        south = [list(sw)] + ([list(mid)] if mid[1] < g0 else []) + [on(g0)]
        north = [on(g1)] + ([list(mid)] if mid[1] > g1 else []) + LINES['road_wall'][2:]
        for run in (south, north):
            self.wall('bluebrick', run, .34, 1.35)                               # Jon 2026-12-18: the front wall is the same blue engineering brick that runs down to the yard entrance
            self.wall('stone', run, .42, 1.45, base=1.35)
            for a, b in zip(run, run[1:]):
                a, b = np.array(a), np.array(b); L = np.linalg.norm(b - a)
                for k in range(int(L // 3) + 1):
                    self.pier(list(a + (b - a) * (k * 3 / max(L, 1e-6))), .5, 1.55, 'bluebrick')
        for p in piers:
            self.pier(on(p[1]), .65, 2.0, 'bluebrick')
        # the carriage gate between the two southern piers: a pair of black iron gates, shut (rails, bars, a stone-capped step is not drawn)
        ga, gb = np.array(on(g0)), np.array(on(g1)); gd = (gb - ga) / np.linalg.norm(gb - ga); gl = float(np.linalg.norm(gb - ga)) - .65
        g_s, g_e = ga + gd * .33, gb - gd * .33
        for leaf in ((g_s, g_s + (g_e - g_s) * .495), (g_s + (g_e - g_s) * .505, g_e)):
            for zb_, zt_ in ((.25, .35), (.75, .83), (1.38, 1.48)):
                self.wall('door', [list(leaf[0]), list(leaf[1])], .05, zt_, base=zb_, step=1.0)       # three rails
            nb = max(2, int(np.linalg.norm(leaf[1] - leaf[0]) / .14))
            for k in range(nb + 1):
                q0 = leaf[0] + (leaf[1] - leaf[0]) * k / nb
                self.wall('door', [list(q0), list(q0 + gd * .03)], .03, 1.5, base=.25, step=1.0)      # upright bars
        # other boundaries on the map; what they were made of is not known, drawn as low timber fences
        # Jon, 2026-12-19: the garden was split. One plot: no cross-fences through it (party lines) and no second parallel south fence.
        for key in ('lane_side', 'south_side'):
            self.wall('timber', LINES[key], .12, 1.1)


def build(earcut):
    """Returns the House with every triangle in (E, N, height): rigid ones relative to the ground at its centre, draped ones relative to the ground under each point."""
    h = House()
    h.building()
    h.surface('road', SURFACES['road'], .14, earcut)
    h.surface('ballast', SURFACES['lane'], .16, earcut)
    h.surface('grass', SURFACES['plot'], .11, earcut)
    h.boundaries()
    return h


def main():
    from mw_scene import MATS, earcut
    h = build(earcut)
    groups = [{'mat': m, 'drape': d, 'rgb': [round(c, 3) for c in MATS[m]],
               'v': [round(x, 2) for t in tris for p in t for x in p]} for (m, d), tris in h.g.items()]
    out = {'attrib': 'Plan traced from the Ordnance Survey 25-inch map of Essex (1890s), courtesy of the National Library of Scotland; heights and appearance estimated from the building as it stands today',
           'centre': [round(float(h.c[0]), 2), round(float(h.c[1]), 2)], 'groups': groups}
    (ROOT / 'maldon3d' / 'mw_house.js').write_text('window.MWHOUSE=' + json.dumps(out, separators=(',', ':')) + ';\n')
    print('front %.1f m, depth %.1f m, triangles %d' % (h.L, h.D, sum(len(t) for t in h.g.values())))


if __name__ == '__main__':
    main()
