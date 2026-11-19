"""General spatial planning regression, rejected inputs, vector DXF import and HTML workflow."""
import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import LineString, Polygon

import app
from dxf_io import parse_dxf_bytes
from engine import validate
from general_layout import FeasibilityError, generate_layouts, apply_generated_layout

DIR=Path(__file__).resolve().parents[1]

def program(name):return json.loads((DIR/'examples'/f'{name}.json').read_text(encoding='utf-8'))

@pytest.mark.parametrize('name,expected_area,expected_zones',[('rectangle_120',120,5),('lshape_216',216,6),('compact_72',72,3),('irregular_420',420,7)])
def test_diverse_site_programs(name,expected_area,expected_zones):
    spec=program(name)
    out=generate_layouts(spec,count=3)
    assert len(out['candidates'])==3,out['rejected']
    signatures=set()
    for cand in out['candidates']:
        m=cand['model'];r=validate(m)
        assert r['valid'],r
        assert len(m['zones'])==expected_zones
        assert m['site']['nominal_area_m2']==expected_area
        assert sum(Polygon(z['polygon']).area for z in m['zones'])==pytest.approx(expected_area,abs=.0001)
        assert m['schema_version']=='0.6.0'
        assert all(d['label'].endswith(('.svg','.html')) for d in m['deliverables'])
        assert len(m['assets'])==len(spec['assets'])
        assert all(z['access_node_id'] in {n['id'] for n in m['circulation']['nodes']} for z in m['zones'])
        assert cand['metrics']['net_site_area_m2']<=expected_area
        signatures.add(tuple(tuple(tuple(p) for p in z['polygon']) for z in m['zones']))
    assert len(signatures)==3


def test_obstacle_is_excluded_from_net_zone_area():
    out=generate_layouts(program('lshape_216'))
    for c in out['candidates']:
        d=c['metrics']
        assert d['obstacle_area_m2']==pytest.approx(1.28,abs=1e-4)
        net=sum(v['net_area_m2'] for v in d.values() if isinstance(v,dict) and 'net_area_m2' in v)
        assert net==pytest.approx(d['net_site_area_m2'],abs=.05)
        assert all(v['net_area_m2']>=v['minimum_net_m2']-.001 for v in d.values() if isinstance(v,dict) and 'net_area_m2' in v)


def test_fail_closed_minimum_usable_area_too_large():
    spec=program('compact_72')
    for z in spec['zones']:z['min_area_m2']=z['target_area_m2']
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='INSUFFICIENT_AREA'


def test_fail_closed_unusable_exhibit_not_silently_placed():
    spec=program('rectangle_120');spec['assets'][0]['dimensions_m']=[10,9,2]
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='NO_FEASIBLE_LAYOUT'
    assert any(i['code']=='ASSET_NOT_FIT' for i in e.value.details['rejected'])


def test_site_validation_rejects_crossed_polygon_and_bad_portal():
    spec=program('rectangle_120')
    spec['site']['boundary']=[[0,0],[12,10],[12,0],[0,10]]
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='GEOMETRY'
    spec=program('rectangle_120');spec['site']['exits'][0]['point']=[90,90]
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='PORTAL_OUTSIDE'


def test_missing_exit_is_not_approved():
    spec=program('rectangle_120');spec['site']['exits']=[]
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='NO_PORTAL'


def test_approval_transition_keeps_prior_revision_history():
    prev=json.loads((DIR/'case001_spatial.json').read_text(encoding='utf-8'))
    c=generate_layouts(program('compact_72'),1)['candidates'][0]
    out=apply_generated_layout(prev,c)
    assert out['revision']==prev['revision']+1
    assert len(out['revisions'])==len(prev['revisions'])+1
    assert out['revisions'][-1]['approval']=='unapproved'
    assert all(d['status']=='stale' for d in out['deliverables'])
    assert validate(out)['valid']
    assert prev['site']['nominal_area_m2']==300


def test_general_api_preview_apply_html_and_save(monkeypatch,tmp_path):
    monkeypatch.setattr(app,'model',json.loads((DIR/'case001_spatial.json').read_text(encoding='utf-8')))
    monkeypatch.setattr(app,'_general_cache',None)
    monkeypatch.setattr(app,'SAVEFILE',tmp_path/'workspace'/'current_model.json')
    client=TestClient(app.app)
    assert client.get('/general').status_code==200
    assert 'DXF' in client.get('/general').text
    assert client.get('/api/proposal.pptx').status_code==404
    spec=program('lshape_216')
    r=client.post('/api/general/generate',json={'program':spec,'count':3})
    assert r.status_code==200,r.text
    response=r.json();assert response['valid_count']==3
    assert app.model['site']['nominal_area_m2']==300  # previews are side-effect free
    cand=response['candidates'][0]['id']
    svg=client.get(f'/api/general/candidates/{cand}/plan.svg')
    assert svg.status_code==200 and '<svg' in svg.text
    assert 'COL-01' not in svg.text or 'polygon' in svg.text
    assert client.get(f'/api/general/candidates/{cand}/proposal.html').status_code==200
    assert client.get(f'/api/general/candidates/{cand}/data.json').json()['case_id']=='CASE-L-216'
    assert client.post('/api/general/apply',json={'candidate_id':cand,'source_revision':0}).status_code==409
    accept=client.post('/api/general/apply',json={'candidate_id':cand,'source_revision':response['source_revision']})
    assert accept.status_code==200,accept.text
    assert accept.json()['saved_path']=='workspace/current_model.json'
    assert app.model['revision']==2 and app.model['site']['nominal_area_m2']==216
    assert app.SAVEFILE.is_file()
    assert (app.SAVEFILE.parent/'backups'/'CASE-001_revision_1.json').is_file()
    assert json.loads(app.SAVEFILE.read_text())['case_id']=='CASE-L-216'
    assert client.get('/api/proposal.html').status_code==200
    assert client.get('/api/presentation.html').status_code==200
    assert client.post('/api/general/apply',json={'candidate_id':cand,'source_revision':2}).status_code==404


def test_general_dxf_import_nonrectangular(tmp_path):
    import ezdxf
    spec=program('lshape_216')
    doc=ezdxf.new('R2010');doc.header['$INSUNITS']=4
    for layer in ['SITE_BOUNDARY','OBSTACLE','ENTRANCE','EXIT']:doc.layers.new(layer)
    ms=doc.modelspace()
    transform=lambda pts:[(x*1000+230000,y*1000+670000) for x,y in pts]
    ms.add_lwpolyline(transform(spec['site']['boundary']),close=True,dxfattribs={'layer':'SITE_BOUNDARY'})
    for ob in spec['site']['obstacles']:
        ms.add_lwpolyline(transform(ob['polygon']),close=True,dxfattribs={'layer':'OBSTACLE'})
    for kind,layer in [('entrances','ENTRANCE'),('exits','EXIT')]:
        for x in spec['site'][kind]:
            a,b=transform([x['point']])[0];ms.add_point((a,b),dxfattribs={'layer':layer})
    p=tmp_path/'Lsite.dxf';doc.saveas(p)
    candidate=parse_dxf_bytes(p.read_bytes(),filename=p.name)
    assert candidate['area_m2']==216
    assert candidate['cad_origin']==[230000,670000]
    assert len(candidate['obstacles'])==2
    spec['site'].update(boundary=candidate['boundary'],obstacles=candidate['obstacles'],
                        entrances=candidate['entrances'],exits=candidate['exits'],
                        status='drawing_imported_unverified',source_format='dxf')
    generated=generate_layouts(spec,count=2)
    assert len(generated['candidates'])==2
    assert all(c['report']['valid'] for c in generated['candidates'])


def test_html_output_escaping():
    from html_export import report_html, presentation_html
    c=generate_layouts(program('compact_72'),1)['candidates'][0]
    m=c['model'];m['zones'][0]['message']='<script>alert(1)</script>'
    html=report_html(m)
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;' in html
    assert '<svg' in html and '@media print' in html
    assert 'ArrowRight' in presentation_html(m)


def test_generic_dxf_upload_api_and_unverified_state():
    client=TestClient(app.app)
    raw=(DIR/'examples'/'lshape_216_sample.dxf').read_bytes()
    response=client.post('/api/general/dxf/inspect',files={'file':('lshape_216_sample.dxf',raw,'application/dxf')},data={'units':'auto'})
    assert response.status_code==200,response.text
    c=response.json()['candidate']
    assert c['area_m2']==216.0
    assert c['verification_status']=='drawing_imported_unverified'
    assert response.json()['approved'] is False
    assert len(c['obstacles'])==2


def test_large_site_limit_and_invalid_route_width():
    spec=program('rectangle_120')
    spec['site']['boundary']=[[0,0],[110,0],[110,110],[0,110]]
    spec['site']['entrances'][0]['point']=[0,55]
    spec['site']['exits'][0]['point']=[110,55]
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='SITE_TOO_LARGE'
    spec=program('rectangle_120');spec['route_width_m']=7
    with pytest.raises(FeasibilityError) as e:generate_layouts(spec)
    assert e.value.code=='PATH_WIDTH'


def test_explicit_zone_adjacency_honored_and_traceable():
    spec=program('compact_72')
    spec['zones'][0]['adjacent_to']=['Z2']
    spec['zones'][0]['min_shared_boundary_m']=0.2
    result=generate_layouts(spec,count=2)
    assert len(result['candidates'])>=1
    for item in result['candidates']:
        polys={z['id']:Polygon(z['polygon']) for z in item['model']['zones']}
        assert polys['Z1'].boundary.intersection(polys['Z2'].boundary).length>=.2-1e-5


def test_invalid_adjacency_reference_is_rejected_before_search():
    spec=program('compact_72')
    spec['zones'][0]['adjacent_to']=['NO-SUCH-ZONE']
    with pytest.raises(FeasibilityError) as err:generate_layouts(spec)
    assert err.value.code=='ZONE_ADJACENCY_REFERENCE'


def test_impossible_required_shared_boundary_explains_failure():
    spec=program('compact_72')
    spec['zones'][0]['adjacent_to']=['Z2']
    spec['zones'][0]['min_shared_boundary_m']=49
    with pytest.raises(FeasibilityError) as err:generate_layouts(spec)
    assert err.value.code=='NO_FEASIBLE_LAYOUT'
    assert any(item['code']=='ZONE_ADJACENCY' for item in err.value.details['rejected'])
