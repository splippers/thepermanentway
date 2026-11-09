#!/usr/bin/env python3
"""Render eye-level preview shots of a spec pack. Picks a free port, serves the pack root, and stops only the server it started.
    python3 render_shots.py PACK_ROOT OUT_DIR NAME=x,y,z,tx,ty,tz:tile1+tile2[:fov] ..."""
import os, shutil, socket, subprocess, sys, time
root, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shots_preview.html'), root + '/_s.html')
s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
try:
    for a in sys.argv[3:]:
        name, rest = a.split('=', 1); parts = rest.split(':'); cam, tiles = parts[0], parts[1].replace('+', ','); fov = parts[2] if len(parts) > 2 else '70'
        subprocess.run(['timeout', '220', 'google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--window-size=1200,700',
                        '--virtual-time-budget=120000', f'--screenshot={out}/{name}.png', f'http://127.0.0.1:{port}/_s.html?cam={cam}&tiles={tiles}&fov={fov}'], capture_output=True)
        print(name, flush=True)
finally:
    srv.terminate()
    try: srv.wait(5)
    except Exception: srv.kill()
    try: os.remove(root + '/_s.html')
    except OSError: pass
