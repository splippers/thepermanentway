#!/usr/bin/env python3
"""Cut a square region out of the corridor data for a terrain/world import (e.g. the OpenSim test world).

    python3 -I pack_region.py E_CENTRE N_CENTRE SIZE_M OUTDIR

Writes into OUTDIR: dtm_1m.npy and terrain.r32 (EA 1 m DTM, row 0 = north edge), hillshade.png,
texture_1024.png (1890s OS 25-inch map, warped onto the BNG grid), centreline.json, footprints.json, README.txt.
The NLS texture and the tiles are private-use only until permission is cleared. No pyproj: lat/lon <-> BNG uses a local affine
fitted to the centreline CSV (sub-metre over a few hundred metres).
"""
import csv, json, math, os, subprocess, sys, urllib.parse, urllib.request
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
COV = '13787b9a-26a4-4775-8523-806d13af58fc__Lidar_Composite_Elevation_DTM_1m'
Z = 18
NT = 2 ** Z


def fit(ec, nc):
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'data/alignments/wsw_centreline.csv')))]
    P = [(float(r['easting']), float(r['northing']), float(r['lat']), float(r['lon'])) for r in rows
         if math.hypot(float(r['easting']) - ec, float(r['northing']) - nc) < 3000]
    if len(P) < 20:
        sys.exit('centreline too far from the requested centre to fit lat/lon')
    A = np.array([[p[0] - ec, p[1] - nc, 1] for p in P]); L = np.array([[p[2], p[3]] for p in P])
    f, *_ = np.linalg.lstsq(A, L, rcond=None)
    return lambda e, n: (f[0][0] * (e - ec) + f[1][0] * (n - nc) + f[2][0], f[0][1] * (e - ec) + f[1][1] * (n - nc) + f[2][1])


def merc(lat, lon):
    return ((lon + 180) / 360 * NT * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * NT * 256)


def merc_arr(lat, lon):
    return ((lon + 180) / 360 * NT * 256, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * NT * 256)


def main(ec, nc, size, out):
    os.makedirs(out + '/tiles', exist_ok=True)
    h = size // 2; e0, n0 = ec - h, nc - h; e1, n1 = e0 + size, n0 + size
    to_ll = fit(ec, nc)
    # --- DTM (EA WCS, 1 m) ---
    q = [('service', 'WCS'), ('version', '2.0.1'), ('request', 'GetCoverage'), ('coverageId', COV), ('format', 'image/tiff'),
         ('subset', 'E(%d,%d)' % (e0, e1)), ('subset', 'N(%d,%d)' % (n0, n1))]
    url = 'https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-1m-2022/wcs?' + urllib.parse.urlencode(q)
    tif = out + '/dtm_1m.tif'
    if not os.path.exists(tif):
        import time
        for attempt in range(8):
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'tpw-research/1.0 (jon@splippers.com)'}), timeout=120).read()
                if len(data) < 1000:
                    raise ValueError('empty or short response (%d bytes)' % len(data))
                open(tif, 'wb').write(data); break
            except Exception as ex:
                print('WCS retry', attempt, ex); time.sleep(6 * (attempt + 1))
        else:
            raise SystemExit('EA WCS failed for E %d N %d' % (e0, n0))
    a = np.array(Image.open(tif), dtype='float32'); a[a < -1e30] = np.nan; a[a == -9999] = np.nan
    if np.isnan(a).any():
        a[np.isnan(a)] = np.nanmin(a)
    print('DTM', a.shape, float(a.min()), float(a.max()))
    np.save(out + '/dtm_1m.npy', a)
    a[:size, :size].astype('<f4').tofile(out + '/terrain.r32')
    gy, gx = np.gradient(a); sh = np.clip(128 + 8 * (gx * -.7 + gy * .7) * 20, 0, 255)
    Image.fromarray(sh.astype('uint8')).resize((1024, 1024), Image.BICUBIC).save(out + '/hillshade.png')
    # --- texture: warp the 25-inch tiles onto the BNG grid ---
    T = 1024
    es = e0 + (np.arange(T) + .5) / T * size; ns = n1 - (np.arange(T) + .5) / T * size
    EE, NN = np.meshgrid(es, ns)
    lat, lon = to_ll(EE, NN); X, Y = merc_arr(lat, lon)
    tx0, tx1, ty0, ty1 = int(X.min() // 256), int(X.max() // 256), int(Y.min() // 256), int(Y.max() // 256)
    ox, oy = tx0 * 256, ty0 * 256
    W = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), 'white')
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            f = f'{out}/tiles/{Z}_{tx}_{ty}.png'
            if not os.path.exists(f):
                subprocess.run(['curl', '-s', '-m', '30', '-A', 'thepermanentway-research/0.1 (jon@splippers.com)', '-o', f,
                                f'https://mapseries-tilesets.s3.amazonaws.com/25_inch/essex/{Z}/{tx}/{ty}.png'])
            try:
                im = Image.open(f).convert('RGBA'); bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
                W.paste(bg.convert('RGB'), ((tx - tx0) * 256, (ty - ty0) * 256))
            except Exception:
                print('missing tile', tx, ty)
    A = np.array(W, dtype='float32'); ch = [map_coordinates(A[:, :, c], [Y - oy - .5, X - ox - .5], order=1, mode='nearest') for c in range(3)]
    Image.fromarray(np.stack(ch, -1).clip(0, 255).astype('uint8')).save(out + '/texture_1024.png')
    # --- overlays (metres from the SW corner, x east, y north) ---
    cl = [[float(r['easting']) - e0, float(r['northing']) - n0, float(r['z_fit_m'])] for r in csv.DictReader(open(ROOT + '/data/alignments/wsw_centreline.csv'))
          if e0 - 20 < float(r['easting']) < e1 + 20 and n0 - 20 < float(r['northing']) < n1 + 20]
    json.dump({'origin_bng': [e0, n0], 'size_m': size, 'note': 'x east, y north from the SW corner; z = fitted rail-bed height (m OD)', 'points': cl}, open(out + '/centreline.json', 'w'))
    feats = []
    fp = json.load(open(ROOT + '/data/alignments/me_osm_footprint.json'))
    feats.append((fp['tags'].get('old_name') or fp['tags'].get('name') or 'osm_building', fp['bng'], 'OSM'))
    for f in json.load(open(ROOT + '/data/alignments/mw_1890s_footprints.geojson'))['features']:
        b = f['properties'].get('bng')
        if b and f['geometry']['type'] == 'Polygon':
            feats.append((f['properties'].get('name') or f['properties'].get('id') or 'mw', b, 'OS25'))
    keep = []
    for name, poly, src in feats:
        ce = sum(p[0] for p in poly) / len(poly); cn = sum(p[1] for p in poly) / len(poly)
        if e0 <= ce <= e1 and n0 <= cn <= n1:
            keep.append({'name': name, 'source': src, 'poly': [[p[0] - e0, p[1] - n0] for p in poly]})
    json.dump({'origin_bng': [e0, n0], 'size_m': size, 'note': 'metres from the SW corner, x east, y north; OSM = modern building, OS25 = traced from the 1890s 25-inch map', 'features': keep}, open(out + '/footprints.json', 'w'))
    open(out + '/README.txt', 'w').write(f"""Region: BNG (EPSG:27700) SW corner E {e0} N {n0}, {size} m square, centre E {ec} N {nc}.
dtm_1m.npy / dtm_1m.tif / terrain.r32: Environment Agency 1 m LIDAR composite DTM (2022), bare earth, metres above OD.
  terrain.r32 = {size}x{size} float32 little-endian, row 0 = NORTH edge (flip rows if the importer wants south first).
texture_1024.png: Ordnance Survey 25-inch map of Essex (1890s), courtesy of the National Library of Scotland (maps.nls.uk), warped onto the BNG grid. Row 0 = north.
centreline.json / footprints.json: metres from the SW corner. Centreline (c) The Permanent Way; footprints: OSM (c) OpenStreetMap contributors, ODbL, and OS25 = traced by The Permanent Way from the 1890s map.
NOTE: the LIDAR is today's ground, so where a cutting was later filled or built over (Maldon West, under the bypass) it does not show the 1890s cutting; the 3D viewer rebuilds that cutting from the traced top edges (FPm.edges in maldon3d/mw_footprints.js).
Contains Environment Agency information (c) Environment Agency and/or database right, supplied under the Open Government Licence v3.0.
PRIVATE USE ONLY while The Permanent Way is private: the NLS imagery needs permission before any sale or public release.
""")
    print('done', out)


if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
