"""v0.4 layout generation, concept workflow, mock AI boundary and export regression."""
from __future__ import annotations
import copy
import json
import io
from zipfile import ZipFile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from engine import load, validate
from layout_engine import generate_candidates, accept_candidate
from ai_engine import basic_brief, normalize_brief, offline_concepts, ai_concepts, ai_critique
from html_export import report_html, presentation_html
import ai_engine
import app as api

BASE=load(Path(__file__).resolve().parents[1]/'case001_spatial.json')


def fresh():
    api.model=copy.deepcopy(BASE)
    api._layout_cache=None
    api._concept_cache=None
    api.site_candidate=None
    return TestClient(api.app)


def test_four_valid_distinct_layout_variants():
    generated=generate_candidates(BASE)
    assert generated['source_revision']==1
    assert len(generated['candidates'])==4
    for c in generated['candidates']:
        assert c['report']['valid']
        assert c['metrics']['total_area_m2']==300
        assert any(c['diff'].values())
        assert c['model']['revision']==BASE['revision']
        assert c['model'] is not BASE


def test_layout_does_not_mutate_base_or_autoapprove():
    original=copy.deepcopy(BASE)
    options=generate_candidates(BASE)
    c=next(x for x in options['candidates'] if x['id']=='robotics_network')
    proposed,delta=accept_candidate(BASE,c)
    assert BASE==original
    assert proposed['revision']==2
    assert proposed['lifecycle']=='concept_unapproved'
    assert proposed['revisions'][-1]['approval']=='unapproved'
    assert len(delta['stale_outputs'])==len(BASE['deliverables'])
    assert validate(proposed)['errors']==0
    assert 'Z04' in delta['changes']['zones']


def test_layout_candidate_is_revision_bound():
    c=generate_candidates(BASE)['candidates'][0]
    newer=copy.deepcopy(BASE);newer['revision']=2
    with pytest.raises(ValueError,match='Stale candidate'):
        accept_candidate(newer,c)


def test_layout_is_suppressed_for_imported_cad_arbitrary_topology():
    doc=copy.deepcopy(BASE)
    doc['site']['status']='drawing_imported_unverified'
    r=generate_candidates(doc)
    assert all(c['id']=='atlas_focal' for c in r['candidates'])
    # An entirely new site should never receive seed-only transformations.
    doc['site']['boundary']=[[0,0],[21,0],[21,15],[0,15]]
    assert all(c['id']=='atlas_focal' for c in generate_candidates(doc)['candidates'])


def test_api_layout_preview_and_choose():
    client=fresh()
    options=client.get('/api/layouts')
    assert options.status_code==200
    data=options.json()
    assert len(data['candidates'])==4
    assert 'model' not in data['candidates'][0]
    item=data['candidates'][0]
    preview=client.get('/api/layouts/'+item['id']+'/plan.svg')
    assert preview.status_code==200 and '<svg ' in preview.text
    applied=client.post('/api/layouts/apply',json={'candidate_id':item['id'],'source_revision':data['source_revision']})
    assert applied.status_code==200,applied.text
    assert applied.json()['model']['revision']==2
    assert applied.json()['report']['valid']
    stale=client.post('/api/layouts/apply',json={'candidate_id':item['id'],'source_revision':1})
    assert stale.status_code==409


def test_offline_concepts_grounded_in_zone_ids():
    opts=offline_concepts(BASE)
    assert len(opts)==3
    ids={z['id'] for z in BASE['zones']} - {'Z00','BOH'}
    assert all(set(c['sequence'])==ids for c in opts)
    assert all(c['generator']=='offline_rule_templates' for c in opts)
    assert all(c['status']=='creative_option_unapproved' for c in opts)


def test_brief_changes_invalidate_selected_concept():
    client=fresh()
    existing=client.get('/api/brief').json()['brief']
    assert existing['goal']
    payload={**existing,'goal':'브랜드 기술의 산업 도입 이해도를 높인다'}
    saved=client.post('/api/brief',json={'brief':payload})
    assert saved.status_code==200
    assert api.model['revision']==2
    assert api.model['concept_review_required']
    assert any(d['id']=='OUT-PROPOSAL' and d['status']=='stale' for d in api.model['deliverables'])
    c=client.post('/api/concepts/generate',json={'mode':'offline'}).json()
    assert len(c['options'])==3
    selected=client.post('/api/concepts/accept',json={'concept_id':c['options'][0]['id'],'source_revision':c['source_revision']})
    assert selected.status_code==200
    assert api.model['revision']==3
    assert api.model['selected_concept_id']==c['options'][0]['id']
    assert not api.model['concept_review_required']
    payload['goal']='another goal'
    updated=client.post('/api/brief',json={'brief':payload})
    assert updated.status_code==200
    assert api.model['selected_concept_id'] is None


def test_invalid_brief_rejected_without_revision_change():
    client=fresh()
    invalid={**basic_brief(BASE),'goal':''}
    res=client.post('/api/brief',json={'brief':invalid})
    assert res.status_code==422
    assert api.model['revision']==1


def test_ai_not_run_without_explicit_key(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    client=fresh()
    assert client.get('/api/capabilities').json()['ai_api_configured'] is False
    assert client.post('/api/concepts/generate',json={'mode':'ai'}).status_code==503
    assert client.post('/api/ai/critique').status_code==503


def test_ai_concepts_mock_provider(monkeypatch):
    base=offline_concepts(BASE)
    monkeypatch.setattr(ai_engine,'call_openai_json',lambda *a,**k:{'concepts':base})
    output=ai_concepts(BASE)
    assert len(output)==3
    assert all(x['generator']=='external_openai_responses' for x in output)


def test_ai_critique_mock_provider_discards_unresolved_ids(monkeypatch):
    monkeypatch.setattr(ai_engine,'call_openai_json',lambda *a,**k:{'findings':[
        {'axis':'aesthetics','entity_id':'Z05','severity':'important','observation':'Visual focus unclear',
         'evidence':'Hypothesis from brief','confidence':'low','action':'Check contrast','verification':'Review the render'},
        {'axis':'laws','entity_id':'FAKE-ROOM','severity':'blocker','action':'Bad'}]})
    output=ai_critique(BASE)
    assert len(output['findings'])==1
    assert output['source_revision']==1
    assert output['type']=='ai_opinion_not_certification'


def test_html_proposal_and_presentation_are_self_contained():
    report=report_html(BASE)
    slides=presentation_html(BASE)
    assert '<!doctype html>' in report.lower() and '<svg' in report
    for document in (report,slides):
        assert '미승인 컨셉' in document
        assert '시공용 아님' in document
    assert 'Z05' in report
    assert 'window.print()' in slides
    assert 'ArrowRight' in slides


def test_html_api_is_only_presentation_format():
    client=fresh()
    assert client.get('/api/proposal.pptx').status_code==404
    html=client.get('/api/proposal.html')
    assert html.status_code==200
    assert '<svg' in html.text
    assert '미승인' in html.text
    assert client.get('/api/presentation.html').status_code==200


def test_end_to_end_layout_brief_concept_deck_revision():
    client=fresh()
    layout=client.get('/api/layouts').json()
    candidate=next(x for x in layout['candidates'] if x['id']=='robotics_network')
    r=client.post('/api/layouts/apply',json={'candidate_id':candidate['id'],'source_revision':layout['source_revision']})
    assert r.status_code==200
    assert r.json()['report']['errors']==0
    assert api.model['revision']==2
    brief=client.get('/api/brief').json()['brief']
    brief['goal']='기술 도입 판단을 위한 실증 경험'
    r=client.post('/api/brief',json={'brief':brief})
    assert r.status_code==200 and api.model['revision']==3
    choices=client.post('/api/concepts/generate',json={'mode':'offline'}).json()
    r=client.post('/api/concepts/accept',json={'concept_id':'CON-IMPACT','source_revision':choices['source_revision']})
    assert r.status_code==200 and api.model['revision']==4
    assert validate(api.model)['valid']
    md=client.get('/api/proposal.md').text
    assert '산업 문제에서 출발' in md
    assert '기술 도입 판단' in md
    html=client.get('/api/proposal.html')
    assert html.status_code==200
    # A later spatial edit must invalidate concept review and the proposal.
    a=next(x for x in api.model['assets'] if x['id']=='PLC-ATLAS')
    edited=client.post('/api/revision/move',json={'asset_id':a['id'],'x':7.0,'y':2.7})
    assert edited.status_code==200
    assert api.model['concept_review_required'] is True
    assert api.model['revision']==5
    assert validate(api.model)['valid']


def test_selected_concept_invalidated_by_story_edit():
    client=fresh()
    c=client.post('/api/concepts/generate',json={'mode':'offline'}).json()
    client.post('/api/concepts/accept',json={'concept_id':'CON-TECH','source_revision':c['source_revision']})
    res=client.post('/api/revision/message',json={'zone_id':'Z05','message':'물리 AI가 산업 현장의 업무를 지원한다.'})
    assert res.status_code==200
    assert api.model['concept_review_required'] is True
    assert validate(api.model)['valid']
