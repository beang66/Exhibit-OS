import json,hashlib,struct,subprocess
from pathlib import Path
base=Path(r'C:\myproject\Exhibit-OS-Spatial-Studio\docs\design\product-ui-v1\pilot-ces2027-hyundai-20261202')
png=[]
for p in sorted(base.glob('*.png')):
    b=p.read_bytes()
    w,h=struct.unpack('>II',b[16:24])
    png.append({'file':p.name,'width':w,'height':h,'bytes':len(b)})
export=[]
for manifest in ('export-manifest.json','drawing-export-manifest.json'):
    for x in json.loads((base/manifest).read_text(encoding='utf-8')):
        p=base/x['filename'];sha=hashlib.sha256(p.read_bytes()).hexdigest()
        export.append({'file':p.name,'bytes':p.stat().st_size,'sha256':sha,'matches_manifest':sha==x['sha256']})
repo=base.parents[3]
out={'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'png':png,'exports':export,'total_files':sum(1 for p in base.iterdir() if p.is_file()),'total_bytes':sum(p.stat().st_size for p in base.iterdir() if p.is_file()),'application_diff':subprocess.check_output(['git','diff','--name-only'],cwd=repo,text=True).strip()}
(base/'artifact-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
