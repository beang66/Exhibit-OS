"""P0 project continuity: real candidate geometry, durable drafts, ownership and failed writes."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest

import app
from candidate_comparison import canonical_sha
from general_layout import generate_layouts
import project_store
from review_workflow import AXES

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def candidate_fixture():
    program=json.loads((ROOT/'examples'/'compact_72_brief.json').read_text(encoding='utf-8'))
    return program,generate_layouts(program,count=2)


@pytest.fixture
def workspace(monkeypatch,tmp_path,candidate_fixture):
    program,bundle=candidate_fixture
    original=deepcopy(bundle['candidates'][0]['model'])
    monkeypatch.setattr(app,'SAVEFILE',tmp_path/'workspace'/'current_model.json')
    monkeypatch.setattr(app,'STORE',app.SAVEFILE.parent)
    monkeypatch.setattr(app,'model',original)
    for name in ('_general_cache','_cad_cache','_layout_cache','_concept_cache','_workspace_state','_workspace_path'):
        monkeypatch.setattr(app,name,None)
    project_store.atomic_write_json(app.SAVEFILE,original)
    # Persistence tests reuse actual generated snapshots; they do not rerun the
    # geometry engine for every transaction or replace its validation functions.
    monkeypatch.setattr(app,'generate_layouts',lambda p,count,resolution:deepcopy(bundle))
    with TestClient(app.app) as client:
        yield client,deepcopy(program)


def get_workspace(client):
    response=client.get('/api/general/workspace')
    assert response.status_code==200,response.text
    return response.json()


def headers(state):
    return {'X-Exhibit-Workspace':state['workspace_token']}


def generate(client,program,state):
    if state['program'].get('input_provenance',{}).get('unknown_min_area_zone_ids'):
        # Recovered geometry has no historical minima. This fixture supplies the
        # original explicit input again, including deliberate zero declarations.
        confirmed=client.post('/api/general/workspace/save',headers=headers(state),json={
            'program':program,'expected_version':state['version'],
            'min_area_confirmations':{z['id']:z.get('min_area_m2',0) for z in program['zones']}})
        assert confirmed.status_code==200,confirmed.text
        state=confirmed.json()
        program.clear();program.update(deepcopy(state['program']))
    response=client.post('/api/general/generate',headers=headers(state),json={'program':program,'count':2})
    assert response.status_code==200,response.text
    return get_workspace(client)


def restart_runtime():
    app.model=json.loads(app.SAVEFILE.read_text(encoding='utf-8'))
    app._workspace_state=None;app._workspace_path=None
    app._general_cache=None;app._cad_cache=None


def test_bootstrap_restores_saved_model_without_regeneration_or_approval(workspace):
    client,_=workspace
    before=deepcopy(app.model)
    saved_bytes=app.SAVEFILE.read_bytes()
    state=get_workspace(client)
    assert state['program']['project_id']==before['project_id']
    assert state['plan']['valid_count']==1
    assert state['selected']=='GEN-01'
    assert state['restoration_notice']
    candidate=client.get('/api/general/candidates/GEN-01/data.json',headers=headers(state))
    assert candidate.json()==before
    assert app.SAVEFILE.read_bytes()==saved_bytes
    assert app._general_cache['source_model'] is app.model
    assert state['plan']['approved'] is False
    for zone in before['zones']:
        assert state['plan']['candidates'][0]['metrics'][zone['id']]['minimum_net_m2'] is None


def test_incomplete_draft_and_selection_survive_runtime_and_real_process_restart(workspace):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    selected=state['plan']['candidates'][1]['id']
    response=client.post('/api/general/workspace/save',headers=headers(state),json={
        'program':program,'selected':selected,'title':'CES 프로젝트 재개 검증',
        'expected_version':state['version'],'draft':{
            'program_text':'{"unfinished":','brief':{'goal':'아직 입력 중'},
            'stage':'concept','option_count':2,'resolution':.5}})
    assert response.status_code==200,response.text
    saved=response.json()
    assert saved['has_unapplied_input'] and saved['program']==program
    assert saved['plan']['valid_count']==2
    candidate=client.get(f'/api/general/candidates/{selected}/data.json',headers=headers(saved))
    drawing_version=candidate.headers['X-Drawing-Version']
    restart_runtime()
    restored=get_workspace(client)
    assert restored==saved
    after=client.get(f'/api/general/candidates/{selected}/data.json',headers=headers(restored))
    assert after.content==candidate.content
    assert after.headers['X-Drawing-Version']==drawing_version
    script='''import app,json,sys
from pathlib import Path
from fastapi.testclient import TestClient
app.SAVEFILE=Path(sys.argv[1]);app.STORE=app.SAVEFILE.parent
app.model=json.loads(app.SAVEFILE.read_text(encoding="utf-8"))
with TestClient(app.app) as client:
    state=client.get("/api/general/workspace").json()
    data=client.get("/api/general/candidates/"+state["selected"]+"/data.json",headers={"X-Exhibit-Workspace":state["workspace_token"]})
    print(json.dumps({"state":state,"candidate":data.json(),"drawing_version":data.headers.get("X-Drawing-Version")},ensure_ascii=True))
'''
    process=subprocess.run([sys.executable,'-c',script,str(app.SAVEFILE)],cwd=ROOT,
                           capture_output=True,text=True,encoding='utf-8',timeout=45)
    assert process.returncode==0,process.stderr
    recovered=json.loads(process.stdout)
    assert recovered['state']==saved
    assert recovered['candidate']==candidate.json()
    assert recovered['drawing_version']==drawing_version


def test_concept_review_asset_move_and_undo_are_durable(workspace):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    selected=state['plan']['candidates'][1]['id']
    api=f'/api/general/candidates/{selected}'
    saved=client.post('/api/general/workspace/save',headers=headers(state),json={
        'selected':selected,'expected_version':state['version']}).json()
    picked=client.post(api+'/concepts/select',headers=headers(saved),json={
        'source_revision':saved['source_revision'],'concept_id':'CON-FLOW'})
    assert picked.status_code==200,picked.text
    saved.update(picked.json())
    reviewed=client.post(api+'/source-review',headers=headers(saved),json={
        'source_revision':saved['source_revision'],'reference_id':'REF-INTRO',
        'verdict':'consistent_with_source','rights_status':'permission_required',
        'reviewer':'Persistence Test Reviewer','rationale':'Test evidence was compared with the supplied observation.'})
    assert reviewed.status_code==200,reviewed.text
    saved.update(reviewed.json())
    assessed=client.post(api+'/expert-review',headers=headers(saved),json={
        'source_revision':saved['source_revision'],'concept_id':'CON-FLOW',
        'reviewer':'Persistence Test Reviewer','scores':{key:3 for key in AXES},
        'rationales':{key:'Test reviewer explanation tied to this concept and review axis.' for key in AXES},
        'next_action':'Test preservation of this attributed qualitative review only.'})
    assert assessed.status_code==200,assessed.text
    saved.update(assessed.json())
    original=client.get(api+'/data.json',headers=headers(saved)).json()
    asset=original['assets'][0];x,y=asset['position'][:2]
    moved=None
    for dx,dy in ((.1,0),(-.1,0),(0,.1),(0,-.1),(.2,0),(-.2,0)):
        response=client.post(api+'/assets/move',headers=headers(saved),json={
            'source_revision':saved['source_revision'],'asset_id':asset['id'],'x_m':x+dx,'y_m':y+dy})
        if response.status_code==200:
            moved=response.json();break
    assert moved is not None,'No feasible local move in the checked fixture'
    moved_model=client.get(api+'/data.json',headers=headers(moved)).json()
    moved_back=client.post(api+'/assets/move',headers=headers(moved),json={
        'source_revision':saved['source_revision'],'asset_id':asset['id'],'x_m':x,'y_m':y})
    assert moved_back.status_code==200,moved_back.text
    edited=client.get(api+'/data.json',headers=headers(moved_back.json())).json()
    restart_runtime()
    reopened=get_workspace(client)
    assert reopened['selected']==selected
    assert selected in reopened['undo_available']
    assert reopened['undo_counts'][selected]==2
    assert client.get(api+'/data.json',headers=headers(reopened)).json()==edited
    assert edited['selected_concept_id']=='CON-FLOW'
    assert edited['human_source_reviews'][0]['rights_status']=='permission_required'
    assert edited['expert_reviews'][0]['status']=='human_qualitative_review_not_certification'
    undone=client.post(api+'/undo',headers=headers(reopened),json={'source_revision':reopened['source_revision']})
    assert undone.status_code==200,undone.text
    restart_runtime()
    restored=get_workspace(client)
    assert restored['undo_counts'][selected]==1
    assert client.get(api+'/data.json',headers=headers(restored)).json()==moved_model
    undone=client.post(api+'/undo',headers=headers(restored),json={'source_revision':restored['source_revision']})
    assert undone.status_code==200,undone.text
    restart_runtime()
    restored=get_workspace(client)
    assert selected not in restored['undo_available']
    assert restored['undo_counts'][selected]==0
    assert client.get(api+'/data.json',headers=headers(restored)).json()==original


def test_new_open_and_generation_tokens_reject_wrong_gen_even_at_same_revision(workspace):
    client,program=workspace
    initial=get_workspace(client)
    first=generate(client,program,initial)
    assert first['workspace_token']!=initial['workspace_token']
    cid=first['selected']
    old_tab=client.post('/api/general/apply',headers=headers(initial),json={
        'candidate_id':cid,'source_revision':first['source_revision']})
    assert old_tab.status_code==409
    created=client.post('/api/general/projects/new',headers=headers(first),json={
        'title':'../../title-is-only-metadata','expected_version':first['version']})
    assert created.status_code==200,created.text
    second=created.json()
    assert second['plan'] is None and second['selected'] is None
    assert second['program']['site']['boundary']==[] and second['program']['zones']==[]
    assert second['source_revision']==first['source_revision']
    second=generate(client,program,second)
    # Same source revision, input hash and GEN id: only ownership distinguishes the projects.
    assert second['plan']['source_sha256']==first['plan']['source_sha256']
    assert client.post('/api/general/apply',headers=headers(first),json={
        'candidate_id':cid,'source_revision':first['source_revision']}).status_code==409
    assert client.get(f'/api/general/candidates/{cid}/data.json',params={
        'workspace_token':first['workspace_token']}).status_code==409
    assert client.post('/api/general/workspace/save',headers=headers(first),json={
        'expected_version':second['version'],'program':program}).status_code==409
    assert client.get(f'/api/general/candidates/{cid}/data.json').status_code==200  # legacy compatibility
    opened=client.post(f'/api/general/projects/{first["project"]["id"]}/open',
        headers=headers(second),json={'expected_version':second['version']})
    assert opened.status_code==200,opened.text
    reopened=opened.json()
    assert reopened['program']==first['program'] and reopened['selected']==first['selected']
    assert reopened['workspace_token'] not in (first['workspace_token'],second['workspace_token'])
    recent=client.get('/api/general/projects').json()
    assert len(recent['projects'])==2 and recent['active_id']==first['project']['id']
    assert len(list(app.SAVEFILE.parent.glob('workbench_projects.json')))==1


def test_optimistic_save_conflict_and_changed_input_retains_previous_candidate(workspace):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    edited=deepcopy(program);edited['brief']['goal']='A revised draft objective'
    saved=client.post('/api/general/workspace/save',headers=headers(state),json={
        'program':edited,'expected_version':state['version']})
    assert saved.status_code==200,saved.text
    assert saved.json()['plan'] is None
    conflict=client.post('/api/general/workspace/save',headers=headers(state),json={
        'program':program,'expected_version':state['version']})
    assert conflict.status_code==409
    assert client.post('/api/general/apply',headers=headers(state),json={
        'candidate_id':state['selected'],'source_revision':state['source_revision']}).status_code==409
    restart_runtime()
    latest=get_workspace(client)
    assert latest['program']==edited and latest['plan'] is None
    reverted=client.post('/api/general/workspace/save',headers=headers(latest),json={
        'program':program,'expected_version':latest['version']})
    assert reverted.status_code==200,reverted.text
    assert reverted.json()['plan']['snapshots']==state['plan']['snapshots']


def test_catalog_write_failure_rolls_back_candidate_and_never_acknowledges_save(workspace,monkeypatch):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    cid=state['selected'];api=f'/api/general/candidates/{cid}'
    before=client.get(api+'/data.json',headers=headers(state)).json()
    disk=app._project_store_path().read_bytes()
    def denied(*args,**kwargs):raise OSError('injected disk failure')
    monkeypatch.setattr(project_store,'atomic_write_json',denied)
    for url,payload in [('/api/general/workspace/save',{'title':'must not save','expected_version':state['version']}),
                        ('/api/general/projects/new',{'title':'must not create','expected_version':state['version']}),
                        (api+'/concepts/select',{'concept_id':'CON-FLOW','source_revision':state['source_revision']})]:
        response=client.post(url,headers=headers(state),json=payload)
        assert response.status_code==500,response.text
    assert get_workspace(client)==state
    assert client.get(api+'/data.json',headers=headers(state)).json()==before
    assert app._general_cache['source_model'] is app.model
    assert app._project_store_path().read_bytes()==disk


def test_apply_commit_failure_restores_legacy_file_and_complete_runtime(workspace,monkeypatch):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    before_model=deepcopy(app.model)
    before_file=app.SAVEFILE.read_bytes()
    before_catalog=app._project_store_path().read_bytes()
    write=project_store.atomic_write_json
    def fail_catalog(path,value):
        if path==app._project_store_path():raise OSError('catalog commit failed')
        return write(path,value)
    monkeypatch.setattr(project_store,'atomic_write_json',fail_catalog)
    response=client.post('/api/general/apply',headers=headers(state),json={
        'candidate_id':state['selected'],'source_revision':state['source_revision']})
    assert response.status_code==500,response.text
    assert app.model==before_model and app.SAVEFILE.read_bytes()==before_file
    assert app._project_store_path().read_bytes()==before_catalog
    assert get_workspace(client)==state
    assert app._general_cache['source_model'] is app.model


def test_apply_and_restart_keep_candidates_without_regeneration(workspace):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    response=client.post('/api/general/apply',headers=headers(state),json={
        'candidate_id':state['selected'],'source_revision':state['source_revision']})
    assert response.status_code==200,response.text
    accepted=response.json()
    assert accepted['workspace']['plan']['valid_count']==2
    assert accepted['workspace']['source_revision']==state['source_revision']+1
    persisted=json.loads(app.SAVEFILE.read_text(encoding='utf-8'))
    restart_runtime()
    restored=get_workspace(client)
    assert restored==accepted['workspace']
    candidate=client.get(f'/api/general/candidates/{state["selected"]}/data.json',headers=headers(restored)).json()
    assert candidate==persisted==app.model
    assert restored['plan']['approved'] is False


def test_storage_keys_fail_closed_and_corruption_never_replaces_model(workspace):
    client,_=workspace
    state=get_workspace(client)
    for key in ('not-a-uuid','..%5C..%5Ccurrent_model','00000000-0000-0000-0000-000000000000'):
        assert client.post(f'/api/general/projects/{key}/open',headers=headers(state),json={}).status_code==404
    original=canonical_sha(app.model)
    path=app._project_store_path();path.write_text('{broken json',encoding='utf-8')
    restart_runtime()
    response=client.get('/api/general/workspace')
    assert response.status_code==500
    assert response.json()['detail']['code']=='WORKSPACE_RECOVERY_FAILED'
    assert path.read_text(encoding='utf-8')=='{broken json'
    assert canonical_sha(app.model)==original


@pytest.mark.parametrize('route',('/api/revision/message','/api/reset','/api/save'))
def test_legacy_model_mutation_persists_current_project_and_keeps_draft(workspace,route):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    draft='{"draft remains unfinished":'
    saved=client.post('/api/general/workspace/save',headers=headers(state),json={
        'draft':{'program_text':draft},'expected_version':state['version']}).json()
    payload={}
    if route=='/api/revision/message':
        payload={'zone_id':app.model['zones'][0]['id'],'message':'Changed through the legacy editor'}
    response=client.post(route,headers=headers(saved),json=payload)
    assert response.status_code==200,response.text
    current=deepcopy(app.model)
    updated=get_workspace(client)
    assert updated['project']['id']==saved['project']['id']
    assert updated['draft']['program_text']==draft
    assert updated['source_changed'] and updated['has_unapplied_input']
    assert updated['plan'] is None
    assert updated['workspace_token']!=saved['workspace_token']
    assert app._workspace_record()['cache']['result']['candidates']
    assert client.get(f'/api/general/candidates/{state["selected"]}/data.json',headers=headers(saved)).status_code==409
    restart_runtime()
    restored=get_workspace(client)
    assert restored==updated and app.model==current


def test_legacy_write_failure_restores_runtime_and_saved_file(workspace,monkeypatch):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    original=deepcopy(app.model);prior_file=app.SAVEFILE.read_bytes()
    def denied(*args,**kwargs):raise OSError('injected catalog failure')
    monkeypatch.setattr(project_store,'atomic_write_json',denied)
    response=client.post('/api/revision/message',headers=headers(state),json={
        'zone_id':app.model['zones'][0]['id'],'message':'This edit must roll back'})
    assert response.status_code==500,response.text
    assert app.model==original and get_workspace(client)==state
    response=client.post('/api/save',headers=headers(state))
    assert response.status_code==500,response.text
    assert app.model==original and app.SAVEFILE.read_bytes()==prior_file
    assert get_workspace(client)==state


def test_javascript_numeric_roundtrip_does_not_discard_restored_candidate(workspace):
    client,_=workspace
    state=get_workspace(client)
    def javascript_numbers(value):
        if isinstance(value,dict):return {key:javascript_numbers(item) for key,item in value.items()}
        if isinstance(value,list):return [javascript_numbers(item) for item in value]
        if isinstance(value,float) and value.is_integer():return int(value)
        return value
    roundtrip=javascript_numbers(state['program'])
    assert canonical_sha(roundtrip)!=canonical_sha(state['program'])
    draft_brief=deepcopy(roundtrip.get('brief',{}))
    draft_brief['goal']='A brief being edited, not applied to the candidate'
    response=client.post('/api/general/workspace/save',headers=headers(state),json={
        'program':roundtrip,'selected':state['selected'],'expected_version':state['version'],
        'draft':{'program_text':json.dumps(roundtrip,ensure_ascii=False),'brief':draft_brief}})
    assert response.status_code==200,response.text
    saved=response.json()
    assert saved['plan'] is not None and saved['has_unapplied_input']
    assert saved['plan']['snapshots']==state['plan']['snapshots']
    assert saved['plan']['source_sha256']==state['plan']['source_sha256']
    restart_runtime()
    assert get_workspace(client)==saved
    assert project_store.same_program({'x':[140,0]},{'x':[140.0,-0.0]})
    assert not project_store.same_program({'x':True},{'x':1})
    assert not project_store.same_program({'x':False},{'x':0.0})


def test_legacy_tab_and_headerless_restart_cannot_write_another_project(workspace):
    client,program=workspace
    first=generate(client,program,get_workspace(client))
    boot=client.get('/api/model').json()
    assert boot['workspace_token']==first['workspace_token']
    created=client.post('/api/general/projects/new',headers=headers(first),json={
        'title':'Second project','program':program,'expected_version':first['version']})
    assert created.status_code==200,created.text
    second=generate(client,program,created.json())
    source=deepcopy(app.model)
    disk=app._project_store_path().read_bytes();saved_file=app.SAVEFILE.read_bytes()
    for route,payload in (('/api/save',{}),('/api/reset',{}),('/api/revision/message',{
            'zone_id':program['zones'][0]['id'],'message':'A stale tab must not write this'})):
        assert client.post(route,headers=headers(first),json=payload).status_code==409
        assert client.post(route,json=payload).status_code==409
    assert client.get('/api/model',headers=headers(first)).status_code==409
    assert client.get('/api/export.json',params={'workspace_token':first['workspace_token']}).status_code==409
    assert app.model==source and app._project_store_path().read_bytes()==disk
    restart_runtime()
    # No workspace GET before this legacy write: the existing catalog must load first.
    blocked=client.post('/api/save')
    assert blocked.status_code==409
    assert blocked.json()['detail']['code']=='WORKSPACE_TOKEN_REQUIRED'
    assert app.model==source and app._project_store_path().read_bytes()==disk
    assert app.SAVEFILE.read_bytes()==saved_file
    fresh=client.get('/api/model')
    assert fresh.status_code==200,fresh.text
    assert fresh.json()['workspace_token']==second['workspace_token']


def test_candidate_edit_rotates_owner_so_another_tab_cannot_apply_stale_preview(workspace):
    client,program=workspace
    state=generate(client,program,get_workspace(client))
    selected=client.post(f'/api/general/candidates/{state["selected"]}/concepts/select',
        headers=headers(state),json={'source_revision':state['source_revision'],'concept_id':'CON-FLOW'})
    assert selected.status_code==200,selected.text
    assert selected.json()['workspace_token']!=state['workspace_token']
    assert client.post('/api/general/apply',headers=headers(state),json={
        'source_revision':state['source_revision'],'candidate_id':state['selected']}).status_code==409
