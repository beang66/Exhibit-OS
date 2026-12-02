"""run_func.py <label> <port> [script] [args...] — fresh copy of the seeded isolated CES store -> server (repo code) -> node script."""
import os, subprocess, sys, time, shutil, pathlib, urllib.request
S = pathlib.Path(__file__).resolve().parent
label, port = sys.argv[1], sys.argv[2]
script = sys.argv[3] if len(sys.argv) > 3 else 'func.mjs'
rest = sys.argv[4:]
store = S / f'store-func-{label}'
if store.exists(): shutil.rmtree(store)
shutil.copytree(S / 'store-seeded', store)
srv = subprocess.Popen(['' + os.environ.get('REPO','C:/myproject/Exhibit-OS-Spatial-Studio') + '/.venv/Scripts/python.exe', str(S / 'serve_any.py'), os.environ.get('CODE','C:/myproject/Exhibit-OS-Spatial-Studio'), str(store), port],
                       stdout=subprocess.DEVNULL, stderr=open(S / f'server-func-{label}.log', 'w'))
try:
    for _ in range(60):
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/general', timeout=2); break
        except Exception: time.sleep(.5)
    r = subprocess.run(['node', script, *rest], env=dict(os.environ, BASE=f'http://127.0.0.1:{port}', CDP='http://127.0.0.1:9333'), capture_output=True, text=True, timeout=500, cwd=str(S))
    print(r.stdout[-6000:]); print(r.stderr[-1500:])
finally:
    srv.terminate()
    try: srv.wait(10)
    except Exception: srv.kill()
