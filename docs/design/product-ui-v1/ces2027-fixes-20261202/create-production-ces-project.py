"""Create the validated CES pilot as a NEW local project using existing application APIs.
Does not edit the catalog directly or overwrite an existing project record.
Run only after source validation and both app services load the final code.
"""
from pathlib import Path
import copy, hashlib, json, urllib.request
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
MARKER=OUT/'p2-08-production-project.json'
BASE='http://127.0.0.1:8765'
TITLE='현대자동차 CES 2027 · 움직임을 증명하다'
def sha(obj):return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def request(path,body=None,token=None,base=BASE):
    headers={'Accept':'application/json'}
    if token:headers['X-Exhibit-Workspace']=token
    if body is not None:headers['Content-Type']='application/json'
    req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),headers=headers)
    with urllib.request.urlopen(req,timeout=180) as response:return json.load(response)
if MARKER.exists():
    prior=json.loads(MARKER.read_text(encoding='utf-8'))
    print(json.dumps({'already_created':True,'project':prior['project'],'status':prior['status']},ensure_ascii=False))
    raise SystemExit(0)
qa=request('/api/general/workspace',base='http://127.0.0.1:8766')
program=copy.deepcopy(qa['program'])
assert program['brief']['title']=='움직임을 증명하다'
assert len(program['zones'])==7 and len(program['assets'])==10
assert program['concept_drafts']['selected_id']=='CON-FLOW'
assert program['route_selection']=={'entrance_id':'ENTRY-MAIN','exit_id':'EXIT-PUBLIC'}
assert qa.get('plan') and not qa.get('draft',{}).get('authoring')
before=request('/api/general/workspace')
catalog=json.loads((ROOT/'workspace/workbench_projects.json').read_text(encoding='utf-8'))
original_id=before['project']['id']
original_record=copy.deepcopy(catalog['projects'][original_id])
assert sha(original_record['model'])=='15e236277ab72c0201820fbdc2ec346ebf9f210b5599beb94a14911eca3c9b81'
projects=request('/api/general/projects')
assert not any(p['title']==TITLE for p in projects['projects']), 'A matching production project already exists; inspect it instead of duplicating.'
created=request('/api/general/projects/new',{'title':TITLE,'program':program,'expected_version':before['workspace_version']},before['workspace_token'])
checkpoint={'project':created['project'],'status':'created','original_project_id':original_id,'original_model_sha256':sha(original_record['model']),'original_record_sha256':sha(original_record),'program_sha256':sha(program)}
MARKER.write_text(json.dumps(checkpoint,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
plan=request('/api/general/generate',{'program':program,'count':3,'resolution':.5},created['workspace_token'])
assert plan['valid_count']>=1 and plan['candidates'][0]['errors']==0
current=request('/api/general/workspace')
accepted=request('/api/general/apply',{'candidate_id':current['selected'],'source_revision':current['source_revision'],'reason':'현대자동차 CES 2027 실무 검증 사례를 새 프로젝트의 미승인 개념안으로 보존'},current['workspace_token'])
assert accepted['accepted'] and accepted['approved'] is False and accepted['report']['valid']
current=request('/api/general/workspace')
saved=request('/api/general/workspace/save',{'draft':{'stage':'dashboard'},'expected_version':current['workspace_version']},current['workspace_token'])
after=json.loads((ROOT/'workspace/workbench_projects.json').read_text(encoding='utf-8'))
assert after['projects'][original_id]==original_record, 'Original project record changed'
model=accepted['model']
assert len(model['zones'])==7 and len(model['assets'])==10
assert model['selected_concept_id']=='CON-FLOW'
assert model['approvals']['status']!='approved' if isinstance(model.get('approvals'),dict) and 'status' in model['approvals'] else True
checkpoint.update(status='generated_and_saved',project=saved['project'],source_revision=saved['source_revision'],
    candidate=saved['selected'],snapshot=saved['plan']['snapshots'][saved['selected']],
    original_project_record_equal=True,zone_count=len(model['zones']),asset_count=len(model['assets']),
    selected_concept_id=model['selected_concept_id'],approved=accepted['approved'],
    valid_count=plan['valid_count'],requested_count=plan['requested_count'])
MARKER.write_text(json.dumps(checkpoint,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(checkpoint,ensure_ascii=False,indent=2))