#!/usr/bin/env python3
"""Maldon East pack in the shared PACK_FORMAT layout (one 256 m region). Only the station building so far: the OSM footprint
of the Grade II former station (now offices), extruded as a plain two-storey gabled block. Run after pack_region.py."""
import json, os, sys, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mw_scene as S

src = '/mnt/SANDIEGO/Projects/maldon-reborn/opensim/maldon-east'; dst = '/mnt/SANDIEGO/Projects/maldon-reborn/opensim/spec/maldon-east'
os.makedirs(dst + '/meshes', exist_ok=True)
fp = json.load(open(src + '/footprints.json'))['features'][0]
dtm = np.load(src + '/dtm_1m.npy'); size = 256; e0, n0 = 585199, 207342
g = lambda x, y: float(dtm[min(size - 1, max(0, int(size - y))), min(size - 1, max(0, int(x)))])
poly = fp['poly']; ob = S.Obb(poly); z = g(*ob.c)
m = S.Mesh('me_station'); S.prism(m, poly, z, z + 7.5, 'brick'); S.gable(m, ob, z + 7.5, 2.5)
lo, hi = m.bbox(); cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
sh = S.Mesh('me_station'); sh.tris = {k: [tuple((v[0] - cx, v[1] - cy, v[2] - lo[2]) for v in t) for t in v_] for k, v_ in m.tris.items()}
sh.dae(dst + '/meshes/me-0001.dae', centre=False)
for f in ('terrain.r32', 'hillshade.png', 'texture_1024.png', 'footprints.json', 'centreline.json'):
    open(f'{dst}/{f}', 'wb').write(open(f'{src}/{f}', 'rb').read())
json.dump([{'id': 'ME-0001', 'type': 'station', 'name': 'Maldon East and Heybridge station (now Vanguard Logistics, Grade II)', 'pos': [round(cx, 2), round(cy, 2), round(float(lo[2]) + 21, 2)], 'heading_deg': 0,
            'mesh': 'meshes/me-0001.dae', 'status': 'traced', 'era': '1848-present', 'sources': ['OSM building outline', 'Historic England listing'], 'confidence': 'outline from OSM (modern building); height, roof, arcade and gables inferred',
            'parent': None, 'bbox_m': [round(float(v), 1) for v in (hi - lo)], 'tris': m.count(),
            'notes': 'Plain extruded block. The real front has a nine-arch arcade between two Dutch-gabled pavilions with tall chimneys; see the Maldon Reborn page and the 1977 and 2016 photographs. The 1890s 25-inch map shows the original platform buildings, not yet traced.', 'corrections': []}], open(dst + '/infra.json', 'w'), indent=1)
open(dst + '/README.txt', 'w').write(f"""Maldon East tile: BNG (EPSG:27700) SW corner E {e0} N {n0}, 256 m square. PRIVATE USE ONLY.
terrain.r32 = 256x256 float32 LE, row 0 = north, metres OD (today's LIDAR: no earthworks removed). Add 21 for the grid. texture_1024.png = 1890s OS 25-inch map (NLS courtesy) warped to BNG.
centreline.json is EMPTY: the fitted line does not reach this end yet. Meshes: Collada, metres, Z up, origin at base centre; pos in infra.json is region metres with Z = OD + 21.
Contains Environment Agency information (c) Environment Agency and/or database right, OGL v3.0. Building outline (c) OpenStreetMap contributors, ODbL.
""")
print('ok', m.count(), 'tris')
