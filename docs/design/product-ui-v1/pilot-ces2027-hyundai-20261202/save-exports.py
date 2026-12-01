import json, urllib.request, hashlib
from pathlib import Path
base=Path(r'C:\myproject\Exhibit-OS-Spatial-Studio\docs\design\product-ui-v1\pilot-ces2027-hyundai-20261202')
links=json.loads((base/'export-links.json').read_text(encoding='utf-8'))
out=[]
for link in links:
    with urllib.request.urlopen(link['url'],timeout=30) as r:
        data=r.read()
        content_type=r.headers.get('Content-Type')
    (base/link['filename']).write_bytes(data)
    out.append(dict(link,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),content_type=content_type))
(base/'export-manifest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
