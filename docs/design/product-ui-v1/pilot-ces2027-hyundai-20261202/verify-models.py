import json,urllib.request,hashlib
from pathlib import Path
base=Path(r'C:\myproject\Exhibit-OS-Spatial-Studio\docs\design\product-ui-v1\pilot-ces2027-hyundai-20261202')
out={}
for port in (8765,8766):
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/model',timeout=15) as r: raw=r.read()
    d=json.loads(raw)
    m=d.get('model',d)
    out[str(port)]={'sha256':hashlib.sha256(raw).hexdigest(),'project_id':m.get('project_id'),'case_id':m.get('case_id'),'revision':m.get('revision'),'selected_concept_id':m.get('selected_concept_id'),'zones':len(m.get('zones',[])),'assets':len(m.get('assets',[]))}
    if port==8766: (base/'hyundai-ces2027-persisted-model.json').write_bytes(raw)
out['original_8765_unchanged']=out['8765']['sha256']=='aa8415a4f69a5d1eb3b2b4c458526d7e50ed697884486d4c47212c1d9d618afd'
stored=Path(r'C:\myproject\Exhibit-OS-Spatial-Studio\workspace\ces2027-hyundai-pilot\current_model.json')
m=json.loads(stored.read_text(encoding='utf-8'))
out['persisted_file']={'exists':stored.exists(),'project_id':m.get('project_id'),'revision':m.get('revision'),'selected_concept_id':m.get('selected_concept_id'),'sha256':hashlib.sha256(stored.read_bytes()).hexdigest()}
(base/'persistence-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
