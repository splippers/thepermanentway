#!/usr/bin/env python3
"""Turn Jon's tracing-page saves into network lines.

    python3 import_traces.py [annotations_dir]

Reads <dir>/NET-*-trace.json (shapes drawn on the registered map crops in tools/annotate/images, each with a .geo.json giving x0, y1, res),
converts every shape to region metres (from E 583934 N 206024) and writes data/alignments/mw_network_user.json:
  {part: [{'image':..., 'kind':'line'|'poly', 'pts': [[x,y],...]}]}.
Track pair centrelines ('Track pair centreline') are the authority for the network; build scripts should prefer them over mw_network.json (the automatic trace)."""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
ann = sys.argv[1] if len(sys.argv) > 1 else '/mnt/SANDIEGO/Projects/maldon-reborn/tracer/annotations'
img = '/mnt/SANDIEGO/Projects/maldon-reborn/tracer/images'
out = {}
for f in sorted(glob.glob(ann + '/NET-*-trace.json')):
    t = json.load(open(f)); name = os.path.splitext(t['image'])[0]; g = json.load(open(f'{img}/{name}.geo.json'))
    for s in t.get('shapes') or []:
        pts = [[round(g['x0'] + u * g['res'], 2), round(g['y1'] - v * g['res'], 2)] for u, v in s['pts']]
        out.setdefault(s['part'], []).append({'image': name, 'kind': s['kind'], 'pts': pts})
    print(f, len(t.get('shapes') or []), 'shapes;', 'note:', (t.get('note') or '')[:100])
json.dump({'note': 'Traced by Jon on the 1890s 25-inch map; region metres from E 583934 N 206024', 'shapes': out}, open(ROOT + '/data/alignments/mw_network_user.json', 'w'), indent=1)
print({k: len(v) for k, v in out.items()})
