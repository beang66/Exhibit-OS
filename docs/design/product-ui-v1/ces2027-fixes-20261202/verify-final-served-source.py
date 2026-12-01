from pathlib import Path
import json,subprocess,sys,urllib.request
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
def request(path):
    with urllib.request.urlopen('http://127.0.0.1:8765'+path) as r:return r.read()
files={'general_studio.html':'/general','workbench_ui.js':'/general/workbench.js','workbench_refinement.js':'/general/refinement.js','workbench_refinement.css':'/general/refinement.css','workbench_ui.css':'/general/workbench.css','workbench_authoring.js':'/general/authoring.js'}
import hashlib
checks=[]
for filename,url in files.items():
    disk=(ROOT/filename).read_bytes();served=request(url)
    checks.append({'file':filename,'same':disk==served,'disk_sha256':hashlib.sha256(disk).hexdigest(),'served_sha256':hashlib.sha256(served).hexdigest()})
data={'checks':checks,'passed':all(c['same'] for c in checks)}
(OUT/'p2-08-served-source-verification.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
print(json.dumps(data,indent=2))
assert data['passed']
