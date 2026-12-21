#!/usr/bin/env python3
"""Ground-level detail for the OpenSim packs: seamless material textures, UV-mapped Collada, window/door facades,
a double-track mesh with sleepers, and a ground-surface texture (what you see from eye level, as opposed to the 1890s map).

Used by mw_scene.py and make_link.py.  Everything is procedural (numpy/PIL): no third-party imagery.
"""
import math, os
import numpy as np
from PIL import Image, ImageFilter

RNG = np.random.default_rng(1889)
SIZE = 256


def _noise(n, scale, rng=RNG):
    a = rng.random((n // scale + 2, n // scale + 2))
    im = Image.fromarray((a * 255).astype('uint8')).resize((n, n), Image.BICUBIC)
    return np.asarray(im, dtype='float32') / 255


def _tile_seamless(img):
    """Blend a texture with a half-shifted copy so it tiles without a visible seam."""
    a = np.asarray(img, dtype='float32'); n = a.shape[0]
    w = np.minimum(np.arange(n), n - 1 - np.arange(n)) / (n / 2); w = np.clip(w * 2, 0, 1)
    m = np.outer(w, w)[..., None]
    sh = np.roll(np.roll(a, n // 2, 0), n // 2, 1)
    return Image.fromarray((a * m + sh * (1 - m)).clip(0, 255).astype('uint8'))


def make_materials(outdir):
    os.makedirs(outdir, exist_ok=True)
    n = SIZE; tex = {}
    # brick: 2 m square = 24 courses (75 mm + joint), stretcher bond
    rows = 24; bh = n // rows; bw = n // 8
    a = np.zeros((n, n, 3), 'float32'); a[:] = (170, 160, 145)                                  # mortar
    for r in range(rows):
        off = (bw // 2) if r % 2 else 0
        for c in range(-1, 9):
            x0 = c * bw + off; col = np.array((150, 62, 44)) * (0.82 + 0.3 * RNG.random()) + RNG.normal(0, 4, 3)
            a[r * bh + 1:(r + 1) * bh - 1, max(0, x0 + 1):max(0, min(n, x0 + bw - 1))] = col
    a *= (0.92 + 0.16 * _noise(n, 16))[..., None]; tex['brick'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # the house above the south portal: weathered red roof tiles, brown pebbledash, dark boundary brick
    for nm_, joint, base, nr, nc in (('redtile', (70, 40, 32), (134, 72, 52), 20, 14), ('darkbrick', (104, 96, 90), (66, 50, 50), 24, 8)):
        a = np.zeros((n, n, 3), 'float32'); a[:] = joint; bh_, bw_ = n // nr, n // nc
        for r in range(nr):
            off = (bw_ // 2) if r % 2 else 0
            for c in range(-1, nc + 1):
                x0 = c * bw_ + off
                a[r * bh_ + 1:(r + 1) * bh_ - 1, max(0, x0 + 1):max(0, min(n, x0 + bw_ - 1))] = np.array(base) * (0.8 + 0.34 * RNG.random())
        tex[nm_] = _tile_seamless(Image.fromarray(a.clip(0, 255).astype('uint8')))
    a = np.zeros((n, n, 3), 'float32') + np.array((134, 114, 86), 'float32') + RNG.normal(0, 16, (n, n, 1))
    tex['roughcast'] = _tile_seamless(Image.fromarray(a.clip(0, 255).astype('uint8')))
    # slate: overlapping courses
    a = np.zeros((n, n, 3), 'float32'); a[:] = (58, 64, 72)
    for r in range(16):
        y0 = r * (n // 16); off = (n // 12) if r % 2 else 0
        for c in range(-1, 13):
            x0 = c * (n // 6) + off; v = 0.8 + 0.35 * RNG.random()
            a[y0:y0 + n // 16 - 1, max(0, x0 + 1):max(0, min(n, x0 + n // 6 - 1))] = np.array((62, 68, 78)) * v
        a[y0 + n // 16 - 2:y0 + n // 16] = (28, 30, 34)
    tex['slate'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # timber (vertical boards, pale stone paint: GER pattern per Muse's brief, colour unverified because the photographs are black and white)
    a = np.zeros((n, n, 3), 'float32'); a[:] = (205, 196, 168)
    for c in range(0, n, n // 12):
        a[:, c:c + 2] = (120, 108, 84)
    a *= (0.88 + 0.2 * _noise(n, 8))[..., None]; tex['timber'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # weathered grey boarding (1953 overline corridor and stairs, MW-H10: unpainted, grey and dark)
    a = np.zeros((n, n, 3), 'float32'); a[:] = (112, 110, 102)
    for c in range(0, n, n // 12):
        a[:, c:c + 2] = (60, 58, 52)
    a *= (0.8 + 0.3 * _noise(n, 8))[..., None]; tex['weathered'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # concrete / platform paving
    a = np.zeros((n, n, 3), 'float32'); a[:] = (150, 150, 144); a *= (0.85 + 0.3 * _noise(n, 6))[..., None]
    for k in range(0, n, n // 4):
        a[k:k + 1] = (110, 110, 106); a[:, k:k + 1] = (110, 110, 106)
    tex['concrete'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # stone (copings, parapets)
    a = np.zeros((n, n, 3), 'float32'); a[:] = (190, 184, 168); a *= (0.88 + 0.22 * _noise(n, 10))[..., None]
    tex['stone'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # ballast / cinders
    a = (70 + 50 * _noise(n, 3))[..., None] * np.array((1.0, .96, .9), 'float32') + RNG.normal(0, 14, (n, n, 1))
    tex['ballast'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # road tarmac
    a = (62 + 24 * _noise(n, 4))[..., None] * np.ones(3, 'float32') + RNG.normal(0, 7, (n, n, 1)); tex['road'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # grass and earth for terrain
    g = (60 + 55 * _noise(n, 5)); a = np.stack([g * .72, g * 1.05, g * .45], 2) + RNG.normal(0, 6, (n, n, 1)); tex['grass'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    e = (90 + 50 * _noise(n, 4)); a = np.stack([e * 1.0, e * .78, e * .55], 2) + RNG.normal(0, 8, (n, n, 1)); tex['earth'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    # glass with glazing bars
    a = np.zeros((n, n, 3), 'float32'); a[:] = (95, 120, 135)
    for k in range(0, n, n // 3):
        a[k:k + 4] = (225, 225, 215); a[:, k:k + 4] = (225, 225, 215)
    tex['glass'] = Image.fromarray(a.astype('uint8'))
    a = np.zeros((n, n, 3), 'float32'); a[:] = (40, 50, 58); a *= (0.85 + 0.3 * _noise(n, 6))[..., None]; tex['dglass'] = Image.fromarray(a.clip(0, 255).astype('uint8'))      # dark sashes: the interior reads black in the old photographs
    a = np.zeros((n, n, 3), 'float32'); a[:] = (226, 218, 196); a *= (0.92 + 0.12 * _noise(n, 12))[..., None]; tex['plaster'] = Image.fromarray(a.clip(0, 255).astype('uint8'))
    a = np.zeros((n, n, 3), 'float32'); a[:] = (34, 28, 24)
    for k in range(0, n, n // 5):
        a[:, k:k + 3] = (20, 16, 12)
    tex['door'] = Image.fromarray(a.astype('uint8'))
    a = np.zeros((n, n, 3), 'float32'); a[:] = (70, 58, 44)
    a[:, :n // 8] = (40, 32, 24)
    tex['sleeper'] = Image.fromarray(a.astype('uint8'))
    a = np.zeros((n, n, 3), 'float32'); a[:] = (96, 82, 70); tex['rail'] = Image.fromarray(a.astype('uint8'))
    a = np.zeros((n, n, 3), 'float32'); a[:] = (60, 64, 68); tex['iron'] = Image.fromarray((a * (0.8 + 0.4 * _noise(n, 8))[..., None]).clip(0, 255).astype('uint8'))
    lum = (np.asarray(tex['brick'], 'float32').mean(-1) / 255.0)[..., None]; tex['bluebrick'] = Image.fromarray((lum * np.array((165, 185, 245), 'float32')).clip(0, 255).astype('uint8'))
    tex['steel'] = Image.fromarray((np.full((64, 64, 3), (176, 176, 182), 'float32') * (0.92 + 0.16 * _noise(64, 4))[..., None]).clip(0, 255).astype('uint8'))
    tex['sleeper'] = Image.fromarray((np.full((64, 64, 3), (52, 40, 30), 'float32') * (0.85 + 0.3 * _noise(64, 4))[..., None]).clip(0, 255).astype('uint8'))
    for nm_, col_ in (('foliage', (62, 112, 52)), ('flower_red', (205, 40, 52)), ('flower_white', (240, 240, 235)), ('flower_purple', (150, 76, 172)), ('hedge', (44, 96, 46)), ('whitepaint', (236, 236, 228)), ('cream', (230, 214, 168)), ('navy', (26, 40, 82)), ('bench', (84, 56, 36)), ('wire', (40, 42, 40))):
        tex[nm_] = Image.fromarray(np.full((64, 64, 3), col_, 'uint8'))
    from PIL import ImageDraw, ImageFont
    for nm_, txt in (('nameboard_mw', 'MALDON WEST'), ('nameboard_me', 'MALDON EAST & HEYBRIDGE'), ('nameboard_wj', 'MALDON WEST JUNCTION'), ('nameboard_lj', 'LANGFORD JUNCTION')):
        bd = Image.new('RGB', (512, 128), (24, 38, 80)); dr = ImageDraw.Draw(bd); dr.rectangle((10, 10, 501, 117), outline=(240, 240, 232), width=5)   # border inset so no crop
        def _fnt(sz):
            try: return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', sz)
            except Exception: return ImageFont.load_default(size=sz)
        sz_ = 64
        while sz_ > 16:                                                                                  # fit the lettering inside 78% of the width and 48% of the height, centred
            fnt = _fnt(sz_); bb_ = dr.textbbox((0, 0), txt, font=fnt)
            if bb_[2] - bb_[0] <= 512 * .68 and bb_[3] - bb_[1] <= 128 * .40: break
            sz_ -= 2
        bb_ = dr.textbbox((0, 0), txt, font=fnt); dr.text(((512 - (bb_[2] - bb_[0])) / 2 - bb_[0], (128 - (bb_[3] - bb_[1])) / 2 - bb_[1]), txt, fill=(244, 244, 236), font=fnt)
        tex[nm_] = bd
    for nm_, col_ in (('coat', (58, 58, 62)), ('skin', (217, 168, 140)), ('paint', (92, 56, 36)), ('loco', (20, 20, 22))):
        tex[nm_] = Image.fromarray(np.full((64, 64, 3), col_, 'uint8'))
    _b = np.asarray(tex['ballast'], 'float32'); _g = _b.mean(2, keepdims=True)                      # forecourt gravel: pale buff stones, the ballast's speckle warmed up
    tex['gravel'] = Image.fromarray(np.clip(_g * np.array([1.28, 1.17, .98]) + 6, 0, 255).astype('uint8'))
    for k, im in tex.items():
        if k in ('brick', 'bluebrick', 'slate', 'timber', 'weathered', 'concrete', 'stone', 'ballast', 'gravel', 'road', 'grass', 'earth'):
            im = _tile_seamless(im)
        im.save(f'{outdir}/{k}.png')
    return list(tex)


# ---------------------------------------------------------------- facade detail
def facade(mesh, poly, z0, z1, win=(1.1, 1.5), spacing=3.2, door_wall=None, sill=1.0, floors=None, skip=None):
    """Windows (and one door) on the street-facing walls of an extruded footprint: thin protruding quads on the outward faces."""
    P = [tuple(p) for p in poly]
    if P[0] == P[-1]:
        P = P[:-1]
    area = .5 * sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))
    if area < 0:
        P.reverse()
    H = z1 - z0
    floors = floors or (2 if H > 6 else 1)
    k_door = door_wall
    doors = []
    longest = max(range(len(P)), key=lambda i: math.hypot(P[(i + 1) % len(P)][0] - P[i][0], P[(i + 1) % len(P)][1] - P[i][1])) if k_door is None else k_door
    for i in range(len(P)):
        a = np.array(P[i]); b = np.array(P[(i + 1) % len(P)]); L = np.linalg.norm(b - a)
        if L < 2.4:
            continue
        d = (b - a) / L; n = np.array([d[1], -d[0]])                  # outward for a CCW polygon
        cnt = max(1, int(L // spacing)); step = L / cnt
        for f in range(floors):
            zb = z0 + sill + f * (H / floors)
            for c in range(cnt):
                u = (c + .5) * step
                if f == 0 and i == longest and c == cnt // 2:
                    w, h = 1.2, 2.3; p0 = a + d * (u - w / 2); p1 = a + d * (u + w / 2); zb0 = z0; mat = 'door'; doors.append((p0 + (p1 - p0) / 2, n.copy(), z0))
                else:
                    w, h = win; p0 = a + d * (u - w / 2); p1 = a + d * (u + w / 2); zb0 = zb; mat = 'glass'
                if skip is not None and skip(p0, p1, zb0, zb0 + h, mat):
                    if mat == 'door': doors.pop()
                    continue
                o = n * .05
                q = [(p0[0] + o[0], p0[1] + o[1], zb0), (p1[0] + o[0], p1[1] + o[1], zb0), (p1[0] + o[0], p1[1] + o[1], zb0 + h), (p0[0] + o[0], p0[1] + o[1], zb0 + h)]
                mesh.quad(mat, *q)
    return doors


# ---------------------------------------------------------------- track
def track(mesh_fn, pts, ox, oy, gauge=1.435, spacing=3.0, tracks=(0.0,), sleeper_every=1.0):
    """Double (or single) track along `pts` (x, y, z in the same frame as ox/oy shifts): ballast bed, sleepers, rails.
    mesh_fn(mat) returns the Mesh; pts is an (N,3) array resampled about every 2 m; tracks = lateral offsets of each track's centreline."""
    return None


def add_track(mesh, P, offsets=(0.0,), ox=0.0, oy=0.0, gauge=1.435, step=0.8, phase=0.0):
    """P: (N,3) polyline (x, y, z of rail level). Adds ballast, sleepers (one every 0.8 m, flat quads) and rails (bright steel head, darker webs)."""
    P = np.asarray(P, float)
    seg = np.hypot(*np.diff(P[:, :2], axis=0).T); ch = np.concatenate([[0], np.cumsum(seg)])
    s = np.arange(phase % step, ch[-1], step)                                                       # phase: where this piece starts along the whole line, so sleepers stay evenly spaced across tile seams and joins
    if len(s) < 6:
        return
    X = np.interp(s, ch, P[:, 0]); Y = np.interp(s, ch, P[:, 1]); Zz = np.interp(s, ch, P[:, 2])
    dx = np.gradient(X); dy = np.gradient(Y); L = np.hypot(dx, dy) + 1e-9; dx /= L; dy /= L
    nx, ny = -dy, dx
    def V(k, w, dz):
        return (X[k] + nx[k] * w - ox, Y[k] + ny[k] * w - oy, Zz[k] + dz)
    for off in offsets:
        for k in (range(0, len(s) - 4, 4) if not os.environ.get('MW_NOBED') else []):                  # ballast bed: a raised shoulder (flat top under the sleepers, sloping away at the edges)
            k2 = k + 4
            for sd in (-1, 1):
                mesh.quad('ballast', V(k, off + sd * 1.55, -.03), V(k2, off + sd * 1.55, -.03), V(k2, off + sd * 2.45, -.26), V(k, off + sd * 2.45, -.26))
                mesh.quad('ballast', V(k2, off + sd * 1.55, -.03), V(k, off + sd * 1.55, -.03), V(k, off + sd * 2.45, -.26), V(k2, off + sd * 2.45, -.26))
            mesh.quad('ballast', V(k, off - 1.55, -.03), V(k2, off - 1.55, -.03), V(k2, off + 1.55, -.03), V(k, off + 1.55, -.03))
            mesh.quad('ballast', V(k2, off - 1.55, -.03), V(k, off - 1.55, -.03), V(k, off + 1.55, -.03), V(k2, off + 1.55, -.03))
        for k in range(0, len(s) - 1, max(1, int(round(0.7 / step)))):                             # sleepers: solid timber blocks, 2.2 m x 0.26 m x 0.13 m, resting on the ballast with their tops 0.10 m above rail datum, the rails sitting on top
            a_ = V(k, off - 1.1, 0.10); b_ = V(k, off + 1.1, 0.10)
            c_ = (b_[0] + dx[k] * .26, b_[1] + dy[k] * .26, b_[2]); d_ = (a_[0] + dx[k] * .26, a_[1] + dy[k] * .26, a_[2])
            lo = lambda q: (q[0], q[1], q[2] - .15)
            mesh.quad('sleeper', a_, b_, c_, d_)                                                   # top
            mesh.quad('sleeper', d_, c_, b_, a_)
            mesh.quad('sleeper', lo(a_), lo(d_), lo(c_), lo(b_))                                   # underside
            mesh.quad('sleeper', a_, d_, lo(d_), lo(a_)); mesh.quad('sleeper', b_, lo(b_), lo(c_), c_)     # ends
            mesh.quad('sleeper', a_, lo(a_), lo(b_), b_); mesh.quad('sleeper', d_, c_, lo(c_), lo(d_))     # long faces
        for k in range(0, len(s) - 3, 3):                                                          # rails
            k2 = k + 3
            for sd in (-1, 1):
                w = off + sd * gauge / 2
                mesh.quad('steel', V(k, w - .035, .26), V(k2, w - .035, .26), V(k2, w + .035, .26), V(k, w + .035, .26))            # head
                mesh.quad('rail', V(k, w - .035, .10), V(k2, w - .035, .10), V(k2, w - .035, .26), V(k, w - .035, .26))           # side faces
                mesh.quad('rail', V(k2, w + .035, .10), V(k, w + .035, .10), V(k, w + .035, .26), V(k2, w + .035, .26))


# ---------------------------------------------------------------- ground texture
def ground_texture(H, e0, n0, tracks, platforms=None, size=1024, water_below=.9, bypass_mask=None, seed=1, roads=None, tidy=True, surfaces=None):
    """What the ground looks like from eye level: grass, earthy slopes, ballast along the lines, platform paving, water.
    H: (256,256) terrain (row 0 = north); tracks: list of (N,2) BNG polylines; platforms: list of (N,2) polygons in BNG."""
    T = H.shape[0]; rng = np.random.default_rng(seed)
    grass = np.asarray(Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '_mat', 'grass.png')).convert('RGB').resize((size, size)), 'float32') if False else None
    n = size
    yy, xx = np.mgrid[0:n, 0:n]
    E = e0 + (xx + .5) / n * T; N = n0 + T - (yy + .5) / n * T
    def _hv(i, j):                                    # lattice hash in world cells, so the grass pattern runs on across tile edges (no seams)
        v = (i * 73856093 ^ j * 19349663 ^ 83492791) & 0xffffffff
        v = (v * 1274126177) & 0xffffffff; v ^= v >> 13; v = (v * 2654435761) & 0xffffffff; v ^= v >> 16
        return (v & 0xffff) / 65535.0
    def _wn(Ew, Nw, cell):
        x_ = Ew / cell; y_ = Nw / cell; xi = np.floor(x_).astype('int64'); yi = np.floor(y_).astype('int64')
        fx = x_ - xi; fy = y_ - yi; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
        return (_hv(xi, yi) * (1 - fx) + _hv(xi + 1, yi) * fx) * (1 - fy) + (_hv(xi, yi + 1) * (1 - fx) + _hv(xi + 1, yi + 1) * fx) * fy
    g = 0.55 + 0.6 * (0.6 * _wn(E, N, 2.0) + 0.4 * _wn(E, N, 0.7)) 
    fine = rng.normal(0, 7, (n, n))
    stripe = (1 + .07 * np.sin(2 * np.pi * (E + N * .35) / 5.0)) if tidy else 1.0
    col = np.stack([60 * g * stripe, 100 * g * stripe, 42 * g * stripe], 2) + fine[..., None]
    # slopes -> earth
    Hs = np.asarray(Image.fromarray(H.astype('float32'), mode='F').resize((n, n), Image.BILINEAR))
    gy, gx = np.gradient(Hs, T / n); slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    t = (np.clip((slope - 22) / 25, 0, 1) * .55 if tidy else np.clip((slope - 12) / 18, 0, 1))[..., None]
    earth = np.stack([110 * g, 88 * g, 60 * g], 2)
    col = col * (1 - t) + earth * t
    # water (rivers / canal at tidal level)
    low = (Hs < water_below)[..., None]
    wat = np.stack([62 + 0 * g, 84 + 0 * g, 98 + 0 * g], 2)
    col = np.where(low, wat + fine[..., None] * .5, col)
    # lines: distance to nearest track point
    from scipy.spatial import cKDTree
    pts = []
    for pl in tracks:
        pl = np.asarray(pl, float)
        seg = np.hypot(*np.diff(pl[:, :2], axis=0).T); ch = np.concatenate([[0], np.cumsum(seg)])
        s = np.arange(0, ch[-1], 1.0)
        pts.append(np.stack([np.interp(s, ch, pl[:, 0]), np.interp(s, ch, pl[:, 1])], 1))
    if pts:
        pts = np.concatenate(pts); d, _ = cKDTree(pts).query(np.stack([E.ravel(), N.ravel()], 1)); d = d.reshape(n, n)
        bal = np.clip((3.6 - d) / 0.8, 0, 1)[..., None]                       # ballast bed about 7 m wide
        b = (74 + 40 * rng.random((n, n)))[..., None] * np.array((1, .97, .9))
        col = col * (1 - bal) + b * bal
        sl = np.clip((1.2 - np.abs((d % 0.85) - 0.42)) , 0, 1) if False else None
    if roads:
        for pl, wid in roads:
            pl = np.asarray(pl, float); sg = np.hypot(*np.diff(pl[:, :2], axis=0).T); cc = np.concatenate([[0], np.cumsum(sg)]); s_ = np.arange(0, cc[-1], .5)
            rp = np.stack([np.interp(s_, cc, pl[:, 0]), np.interp(s_, cc, pl[:, 1])], 1)
            dr, _ = cKDTree(rp).query(np.stack([E.ravel(), N.ravel()], 1)); dr = dr.reshape(n, n)
            tar = (62 + 26 * rng.random((n, n)))[..., None] * np.ones(3)
            edge = np.clip((wid / 2 - dr) / .5, 0, 1)[..., None]
            kerb = ((dr > wid / 2 - .6) & (dr < wid / 2)).astype('float32')[..., None]
            col = col * (1 - edge) + tar * edge
            # (no kerb band: Jon, there were no pavements)
    if surfaces:                                                              # traced areas, (polygon in BNG, colour), painted in order
        from PIL import ImageDraw
        for poly, rgb in surfaces:
            m = Image.new('L', (n, n), 0)
            ImageDraw.Draw(m).polygon([((p[0] - e0) / T * n, (1 - (p[1] - n0) / T) * n) for p in poly], fill=255)
            mm = (np.asarray(m, 'float32') / 255)[..., None]
            col = col * (1 - mm) + (np.array(rgb, 'float32') * (0.88 + 0.12 * g[..., None]) + fine[..., None] * .5) * mm
    if platforms:
        from PIL import ImageDraw
        m = Image.new('L', (n, n), 0); dr = ImageDraw.Draw(m)
        for poly in platforms:
            dr.polygon([((p[0] - e0) / T * n, (1 - (p[1] - n0) / T) * n) for p in poly], fill=255)
        ln_ = Image.new('L', (n, n), 0); dl = ImageDraw.Draw(ln_)
        for poly in platforms:
            dl.line([((p[0] - e0) / T * n, (1 - (p[1] - n0) / T) * n) for p in list(poly) + [poly[0]]], fill=255, width=2)
        pm = (np.asarray(m, 'float32') / 255)[..., None]; wl = (np.asarray(ln_, 'float32') / 255)[..., None]
        conc = (140 + 25 * rng.random((n, n)))[..., None] * np.array((1, 1, .96))
        col = col * (1 - pm) + conc * pm
        col = col * (1 - wl * .85) + np.array((238, 238, 228)) * wl * .85                                           # whitened platform edge
    return Image.fromarray(col.clip(0, 255).astype('uint8'))
