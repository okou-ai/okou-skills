"""Verify an HTML deck built by html_apply.py.
usage: python html_verify.py OUTPUT_DIR ORIGINAL_DIR motion-plan.json REPORT_DIR
1. With motion off (?motion=off) every slide must look exactly like the original.
2. With motion on, every slide must have the planned number of beats, and after the last beat nothing stays hidden.
3. The runtime must start without errors. Needs agent-browser and the okou CLI."""
import sys, json, glob, os, socket, subprocess, time, functools, http.server, threading
import numpy as np
from PIL import Image
out_dir, orig_dir, plan_path, rep = sys.argv[1:5]; os.makedirs(rep, exist_ok=True)
plan = json.load(open(plan_path)); slide_sel = plan.get('html', {}).get('slide', '.deck > .slide')
def serve(path):
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args): pass
    h = functools.partial(Quiet, directory=path)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{port}/index.html'
out_url, orig_url = serve(out_dir), serve(orig_dir)
problems = []
# 1. static equality with motion off
for name, url in (('original', orig_url), ('motion-off', out_url + '?motion=off')):
    subprocess.run(['okou', 'presentation', 'screenshot', '--input', url, '--out', f'{rep}/{name}', '--slides', slide_sel], check=True, capture_output=True)
pages = sorted(glob.glob(f'{rep}/original/page-*.png'))
for p in pages:
    q = p.replace('/original/', '/motion-off/')
    a = np.asarray(Image.open(p).convert('L'), dtype=np.int16); b = np.asarray(Image.open(q).convert('L'), dtype=np.int16)
    diff = int((np.abs(a - b) > 24).sum()) if a.shape == b.shape else -1
    if diff != 0 and (diff < 0 or diff > 50): problems.append(f'{os.path.basename(p)}: motion-off differs from the original ({diff} px)')
# 2. + 3. step through every beat in a real browser
S = ['agent-browser', '--session', 'slides-motion-verify']
def ev(js):
    r = subprocess.run(S + ['eval', js], capture_output=True, text=True, timeout=60).stdout.strip()
    try: return json.loads(json.loads(r)) if r.startswith('"') else json.loads(r)
    except Exception: return r
subprocess.run(S + ['set', 'viewport', '1600', '900'], capture_output=True)
subprocess.run(S + ['open', out_url], capture_output=True, timeout=90)
for _ in range(40):
    ready = ev("JSON.stringify({ready: document.documentElement.dataset.hsmReady || null, error: document.documentElement.dataset.hsmError || null})")
    if isinstance(ready, dict) and (ready.get('ready') or ready.get('error')): break
    time.sleep(0.5)
if not isinstance(ready, dict) or not ready.get('ready'): problems.append(f'runtime did not start: {ready}')
else:
    visual = lambda b: b.get('show') or b.get('highlight') or b.get('pulse')
    planned = {s['slide']: sum(1 for b in s.get('beats', []) if visual(b)) for s in plan.get('slides', [])}   # narration-only beats need no click
    total = ev('JSON.stringify(HTMLSlidesMotion.state)')['totalPages']
    for page in range(1, total + 1):
        st = ev(f'HTMLSlidesMotion.goTo({page}); JSON.stringify(HTMLSlidesMotion.state)')
        if st['beats'] != planned.get(page, 0): problems.append(f'slide {page}: {st["beats"]} beats, plan has {planned.get(page, 0)}')
        for k in range(1, st['beats'] + 1):
            st = ev('HTMLSlidesMotion.next(); JSON.stringify(HTMLSlidesMotion.state)')
            if st['page'] != page or st['step'] != k: problems.append(f'slide {page}: expected beat {k}, got page {st["page"]} step {st["step"]}')
            if st['enabled'] and not st['running']: problems.append(f'slide {page} beat {k}: no animation started')
        if st['hidden']: problems.append(f'slide {page}: {st["hidden"]} element(s) still hidden after the last beat')
        if st['beats']:
            for _ in range(30):   # let every animation finish before capturing the final state
                if ev('JSON.stringify(HTMLSlidesMotion.state)').get('running', 0) == 0: break
                time.sleep(0.1)
            time.sleep(0.2)
            subprocess.run(S + ['screenshot', f'{rep}/final-{page:03d}.png'], capture_output=True)
    err = ev('JSON.stringify(document.documentElement.dataset.hsmError || null)')
    if err: problems.append(f'runtime error: {err}')
subprocess.run(S + ['close'], capture_output=True)
print(f'{len(pages)} slides checked; motion-off screenshots in {rep}/motion-off, final states with motion in {rep}/final-*.png')
print('OK' if not problems else 'PROBLEMS:\n - ' + '\n - '.join(problems))
sys.exit(1 if problems else 0)
