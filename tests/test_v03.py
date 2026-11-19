import copy
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from engine import load, validate, impacted_outputs
from dxf_io import DXFImportError, make_example_dxf, parse_dxf_bytes, apply_site_candidate
from proposal import critique, proposal_markdown
import app as application

ROOT=Path(__file__).resolve().parents[1]
BASE=load(ROOT/'case001_spatial.json')


def codes(report): return {i['code'] for i in report['issues']}


def test_path_vs_asset_collision_detected():
    doc=copy.deepcopy(BASE)
    next(n for n in doc['circulation']['nodes'] if n['id']=='A05')['point']=[7,3]
    rep=validate(doc)
    assert 'PATH_ASSET_COLLISION' in codes(rep)
    assert not rep['valid']


def test_fixed_obstacle_route_collision_detected():
    doc=copy.deepcopy(BASE)
    doc['site']['obstacles']=[{'id':'OBS-TEST','polygon':[[5,7],[5.6,7],[5.6,8],[5,8]]}]
    rep=validate(doc)
    assert 'PATH_OBSTACLE_COLLISION' in codes(rep)
    assert not rep['valid']


def test_fixed_obstacle_asset_collision_detected():
    doc=copy.deepcopy(BASE)
    doc['site']['obstacles']=[{'id':'OBS-TEST','polygon':[[6,2],[7,2],[7,3],[6,3]]}]
    assert 'OBSTACLE_ASSET_COLLISION' in codes(validate(doc))


def test_dxf_parser_metric_and_origin(tmp_path):
    p=make_example_dxf(tmp_path/'fixture.dxf')
    c=parse_dxf_bytes(p.read_bytes(),filename=p.name)
    assert c['area_m2']==300
    assert c['cad_origin']==[130000,330000]
    assert c['source_units']=='DXF $INSUNITS=4'
    assert len(c['obstacles'])==len(c['entrances'])==len(c['exits'])==1
    assert c['boundary']==BASE['site']['boundary']


def test_dxf_import_does_not_autoapprove(tmp_path):
    p=make_example_dxf(tmp_path/'fixture.dxf')
    c=parse_dxf_bytes(p.read_bytes(),filename=p.name)
    doc,info=apply_site_candidate(BASE,c,'Client requests imported geometry check')
    assert doc['revision']==2
    assert doc['site']['status']=='drawing_imported_unverified'
    assert doc['lifecycle']=='concept_unapproved'
    assert set(info['stale_outputs'])=={d['id'] for d in BASE['deliverables']}
    assert doc['site']['obstacles'] and doc['revisions'][-1]['approval']=='unapproved'
    assert info['validation']['valid']


def test_bad_dxf_raises(tmp_path):
    with pytest.raises(DXFImportError):
        parse_dxf_bytes(b'not a drawing')


def test_proposal_is_from_source_and_not_approved():
    doc=proposal_markdown(BASE)
    assert 'Z05' in doc and 'NOT' not in doc[:90]
    assert '개념 설계 초안' in doc
    assert '미확정' in doc
    assert '다각도 사전 크리틱' in doc
    checks=critique(BASE)
    assert any(x['axis']=='aesthetics' and x['level']=='review' for x in checks)


def test_api_move_rejects_collision_and_preserves_revision():
    application.model=copy.deepcopy(BASE)
    client=TestClient(application.app)
    bad=client.post('/api/revision/move',json={'asset_id':'PLC-ATLAS','x':10,'y':7.5})
    assert bad.status_code==422
    assert application.model['revision']==1
    assert bad.json()['report']['errors']>0


def test_api_move_and_exports():
    application.model=copy.deepcopy(BASE)
    client=TestClient(application.app)
    res=client.post('/api/revision/move',json={'asset_id':'PLC-ATLAS','x':7,'y':2.7})
    assert res.status_code==200,res.text
    assert res.json()['model']['revision']==2
    assert res.json()['report']['errors']==0
    assert res.json()['delta']['stale_outputs']
    assert 'image/svg+xml' in client.get('/api/plan.svg').headers['content-type']
    assert 'text/plain' in client.get('/api/proposal.md').headers['content-type']
    assert 'application/json' in client.get('/api/export.json').headers['content-type']
    assert 'Exhibit OS' in client.get('/').text


def test_api_zone_edit_updates_linked_scene_and_revision():
    application.model=copy.deepcopy(BASE)
    client=TestClient(application.app)
    text='로봇의 물리적 기술을 산업 현장 문제 해결로 설명한다.'
    r=client.post('/api/revision/message',json={'zone_id':'Z05','message':text})
    assert r.status_code==200,r.text
    assert application.model['revision']==2
    assert next(z for z in application.model['zones'] if z['id']=='Z05')['message']==text
    assert next(s for s in application.model['scenes'] if s['zone_id']=='Z05')['purpose']==text
    assert 'OUT-SCENE-Z05' in r.json()['delta']['stale_outputs']
    assert 'OUT-SCENE-Z02' not in r.json()['delta']['stale_outputs']


def test_api_import_preview_not_applied(tmp_path):
    application.model=copy.deepcopy(BASE)
    application.site_candidate=None
    client=TestClient(application.app)
    p=make_example_dxf(tmp_path/'fixture.dxf')
    raw=p.read_bytes()
    result=client.post('/api/site/dxf/inspect',files={'file':('fixture.dxf',raw,'application/dxf')},data={'units':'auto'})
    assert result.status_code==200,result.text
    assert application.model['revision']==1
    assert result.json()['candidate']['area_m2']==300
    applied=client.post('/api/site/dxf/apply',json={'reason':'test'})
    assert applied.status_code==200,applied.text
    assert application.model['revision']==2
    assert application.model['site']['status']=='drawing_imported_unverified'


def test_z02_message_change_marks_main_proposal_stale():
    application.model=copy.deepcopy(BASE)
    client=TestClient(application.app)
    res=client.post('/api/revision/message',json={'zone_id':'Z02','message':'문제 정의부터 경험한다.'})
    assert res.status_code==200
    deps=res.json()['delta']['stale_outputs']
    assert 'OUT-SCENE-Z02' in deps
    assert 'OUT-PROPOSAL' in deps
    assert 'OUT-SCENE-Z05' not in deps
