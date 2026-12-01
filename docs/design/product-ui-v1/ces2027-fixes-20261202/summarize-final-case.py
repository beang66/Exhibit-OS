import json
from pathlib import Path
p=Path(__file__).resolve().parent;m=json.loads((p/'final-artifacts/data.json').read_text(encoding='utf-8'))
selected=next((c for c in m.get('concept_options',[]) if c.get('id')==m.get('selected_concept_id')),None)
r={'project_id':m['project_id'],'case_id':m['case_id'],'revision':m['revision'],'brief_title':m.get('brief',{}).get('title'),'selected_concept_id':m.get('selected_concept_id'),'selected_concept':selected,'experience_review':m.get('experience_review'),'planning_status':m.get('planning_review',{}).get('status'),'zone_ids':[z['id'] for z in m['zones']],'asset_ids':[a['id'] for a in m['assets']],'human_source_reviews':len(m.get('human_source_reviews',[])),'expert_reviews':len(m.get('expert_reviews',[]))}
(p/'p2-08-final-case-summary.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,ensure_ascii=False))
