"""Single-pair routing is explicit, preserved and honest about unused portals."""
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import Polygon, box

import app
from drawing_sheet import make_sheet
from engine import load, render_svg, validate
from general_layout import FeasibilityError, _normalize_program, _routing, generate_layouts
from html_export import report_html, presentation_html
from project_store import program_from_model
from route_selection import route_usage

ROOT = Path(__file__).resolve().parents[1]
PAIR = {'entrance_id': 'IN-2', 'exit_id': 'OUT-2'}


def program():
    return {'project_id': 'P105-TEST', 'case_id': 'P105-TEST', 'geometry_unit': 'm',
        'site': {'boundary': [[0, 0], [12, 0], [12, 8], [0, 8]], 'obstacles': [],
            'entrances': [{'id': 'IN-1', 'point': [0, 2], 'status': 'source_unverified'},
                          {'id': 'IN-2', 'point': [0, 6], 'status': 'manual_input'}],
            'exits': [{'id': 'OUT-1', 'point': [12, 2], 'status': 'source_unverified'},
                      {'id': 'OUT-2', 'point': [12, 6], 'status': 'manual_input'}]},
        'zones': [{'id': 'Z1', 'name': 'Public', 'role': 'public', 'target_area_m2': 48, 'min_area_m2': 20},
                  {'id': 'Z2', 'name': 'Partner', 'role': 'partner', 'target_area_m2': 48, 'min_area_m2': 20}],
        'assets': [], 'route_width_m': 1, 'visitor_sequence': ['Z1', 'Z2'], 'route_selection': deepcopy(PAIR)}


@pytest.fixture(scope='module')
def selected():
    spec = program()
    before = deepcopy(spec)
    result = generate_layouts(spec, count=1)
    assert spec == before
    return result['candidates'][0]


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'model', load(ROOT / 'case001_spatial.json'))
    monkeypatch.setattr(app, 'STORE', tmp_path / 'workspace')
    monkeypatch.setattr(app, 'SAVEFILE', app.STORE / 'current_model.json')
    for name in ('_general_cache', '_cad_cache', '_layout_cache', '_concept_cache', '_workspace_state', '_workspace_path'):
        monkeypatch.setattr(app, name, None)
    with TestClient(app.app) as test_client:
        state = test_client.get('/api/general/workspace').json()
        yield test_client, {'X-Exhibit-Workspace': state['workspace_token']}


def test_second_pair_changes_real_graph_and_preserves_source_markers(selected):
    model = selected['model']
    graph = model['circulation']
    nodes = {n['id']: n['point'] for n in graph['nodes']}
    assert graph['route_selection'] == PAIR
    assert graph['route_selection_source'] == 'explicit'
    assert (graph['entrance_node_id'], graph['exit_node_id']) == ('ENT', 'EXIT')
    assert nodes['ENT'] == [0, 6] and nodes['EXIT'] == [12, 6]
    for kind in ('entrances', 'exits'):
        assert model['site'][kind] == program()['site'][kind]
    assert validate(model)['valid']
    assert selected['experience']['status'] == 'computed_proxy'
    assert selected['experience']['legs'][0]['from'] == 'ENT'
    assert selected['experience']['legs'][-1]['to'] == 'EXIT'
    assert {z['access_node_id'] for z in model['zones']} <= set(nodes)
    assert route_usage(model)['marker_status'] == {
        'IN-1': 'not_computed', 'IN-2': 'computed', 'OUT-1': 'not_computed', 'OUT-2': 'computed'}


def test_omitted_and_null_selection_keep_legacy_first_pair():
    spec = program()
    del spec['route_selection']
    first = generate_layouts(spec, count=1)['candidates'][0]['model']['circulation']
    spec['route_selection'] = None
    null = generate_layouts(spec, count=1)['candidates'][0]['model']['circulation']
    spec['route_selection'] = {'entrance_id': 'IN-1', 'exit_id': 'OUT-1'}
    explicit = generate_layouts(spec, count=1)['candidates'][0]['model']['circulation']
    assert first == null
    assert first['route_selection_source'] == 'legacy_first_pair'
    assert explicit['route_selection_source'] == 'explicit'
    assert {k: v for k, v in first.items() if k != 'route_selection_source'} == {
        k: v for k, v in explicit.items() if k != 'route_selection_source'}


def test_missing_ids_share_existing_model_defaults_without_mutation():
    spec = program()
    for kind in ('entrances', 'exits'):
        for marker in spec['site'][kind]:
            del marker['id']
    spec['route_selection'] = {'entrance_id': 'ENTRANCES-2', 'exit_id': 'EXITS-2'}
    before = deepcopy(spec)
    model = generate_layouts(spec, count=1)['candidates'][0]['model']
    assert spec == before
    assert model['circulation']['route_selection'] == spec['route_selection']
    assert model['site']['entrances'][1]['id'] == 'ENTRANCES-2'
    assert model['site']['exits'][1]['id'] == 'EXITS-2'


def test_selected_blocked_portal_fails_without_alternate_fallback():
    spec = program()
    site = Polygon(spec['site']['boundary'])
    obstacles = [box(0, 5, 2, 7)]  # IN-2 is blocked; IN-1 is open.
    zones = [{'id': 'Z1', 'polygon': [[0, 0], [6, 0], [6, 8], [0, 8]]},
             {'id': 'Z2', 'polygon': [[6, 0], [12, 0], [12, 8], [6, 8]]}]
    with pytest.raises(FeasibilityError) as failed:
        _routing(site, obstacles, zones, [], spec['site'], 1, .5, ['Z1', 'Z2'], PAIR)
    assert failed.value.code == 'PORTAL_BLOCKED'
    assert failed.value.details['entity'] == 'IN-2'
    # The same unused blocked marker is retained but never used in the first pair.
    first = {'entrance_id': 'IN-1', 'exit_id': 'OUT-1'}
    graph, _ = _routing(site, obstacles, zones, [], spec['site'], 1, .5, ['Z1', 'Z2'], first)
    assert graph['route_selection'] == first
    assert route_usage({'site': spec['site'], 'circulation': graph})['marker_status']['IN-2'] == 'not_computed'


@pytest.mark.parametrize('selection', [[], 'IN-2', {}, {'entrance_id': 'IN-2'},
    {'entrance_id': 2, 'exit_id': 'OUT-2'}, {'entrance_id': 'OUT-2', 'exit_id': 'IN-2'},
    {'entrance_id': 'UNKNOWN', 'exit_id': 'OUT-2'}, {**PAIR, 'audience': 'partner'}])
def test_invalid_selection_is_controlled_422(client, selection):
    test_client, headers = client
    spec = program()
    spec['route_selection'] = selection
    response = test_client.post('/api/general/generate', headers=headers, json={'program': spec, 'count': 1})
    assert response.status_code == 422, response.text
    assert 'ROUTE_SELECTION' in response.text
    assert app._general_cache is not None  # saved original was bootstrapped, not replaced
    assert app.model['case_id'] == 'CASE-001'


@pytest.mark.parametrize('kind,index,value', [('entrances', 1, 'IN-1'), ('exits', 0, 'IN-1'),
                                            ('entrances', 0, 7), ('entrances', 0, '')])
def test_duplicate_or_malformed_portal_ids_are_controlled_422(client, kind, index, value):
    test_client, headers = client
    spec = program()
    spec['site'][kind][index]['id'] = value
    response = test_client.post('/api/general/generate', headers=headers, json={'program': spec, 'count': 1})
    assert response.status_code == 422, response.text
    assert 'PORTAL_ID' in response.text


def test_synthesized_id_collision_and_invalid_coordinate_types():
    spec = program()
    del spec['site']['entrances'][0]['id']
    spec['site']['entrances'][1]['id'] = 'ENTRANCES-1'
    with pytest.raises(FeasibilityError) as failed:
        _normalize_program(spec)
    assert failed.value.code == 'PORTAL_ID'
    for point in ([True, 2], [float('nan'), 2], [0, 2, 0], ['0', 2], None):
        spec = program()
        spec['site']['entrances'][0]['point'] = point
        with pytest.raises(FeasibilityError) as failed:
            _normalize_program(spec)
        assert failed.value.code == 'PORTAL_INPUT'


def test_model_validator_rejects_pair_metadata_graph_mismatch(selected):
    model = deepcopy(selected['model'])
    model['circulation']['route_selection']['entrance_id'] = 'IN-1'
    assert any(i['code'] == 'ROUTE_SELECTION_ENDPOINT' for i in validate(model)['issues'])
    assert route_usage(model)['status'] == 'unknown'
    model = deepcopy(selected['model'])
    model['circulation']['route_selection']['exit_id'] = 'not-an-exit'
    assert any(i['code'] == 'ROUTE_SELECTION' for i in validate(model)['issues'])
    model = deepcopy(selected['model'])
    del model['circulation']['route_selection_source']
    assert any(i['code'] == 'SCHEMA' for i in validate(model)['issues'])


def test_restore_and_legacy_graph_matching_do_not_guess_first_pair(selected):
    model = deepcopy(selected['model'])
    restored = program_from_model(model)
    assert restored['route_selection'] == PAIR
    assert restored['site'] == model['site']
    model['circulation'].pop('route_selection')
    model['circulation'].pop('route_selection_source')
    assert validate(model)['valid']
    assert route_usage(model)['source'] == 'legacy_graph_match'
    assert program_from_model(model)['route_selection'] == PAIR
    model['site']['entrances'][0]['point'] = [0, 6]
    assert route_usage(model)['status'] == 'unknown'
    assert 'route_selection' not in program_from_model(model)
    assert '출입점 계산 범위 미확인' in render_svg(model, validate(model))
    model['site']['entrances'][0]['point'] = [0, 2]
    model['circulation']['edges'] = []
    assert route_usage(model)['status'] == 'unknown'


def test_svg_html_and_plan_sheet_share_selected_and_unused_scope(selected):
    model = deepcopy(selected['model'])
    # IDs are arbitrary user data; both output attributes and visible notes escape them.
    dangerous = 'IN-2<"&'
    model['site']['entrances'][1]['id'] = dangerous
    model['circulation']['route_selection']['entrance_id'] = dangerous
    sheet = make_sheet(model, 'GEN-01', ('SOURCE', 1, 'a' * 64), 'b' * 64, 'c' * 64,
                       [0, 4], [12, 4], unit_source='geometry_unit=m')
    for document in (render_svg(model, validate(model)), report_html(model), presentation_html(model), sheet.svg(), sheet.html()):
        assert '경로망 반영' in document
        assert '미계산 출입점' in document
        assert '물리적 분리는 계산하지 않았습니다' in document
        assert 'data-route-calculation="computed"' in document
        assert 'data-route-calculation="not_computed"' in document
        assert dangerous not in document
        assert 'IN-2&lt;' in document
    root = ET.fromstring(sheet.svg())
    markers = {node.get('data-portal-id'): node.get('data-route-calculation')
               for node in root.iter() if node.get('data-portal-id')}
    assert markers == {'IN-1': 'not_computed', dangerous: 'computed', 'OUT-1': 'not_computed', 'OUT-2': 'computed'}


def test_api_generation_exports_and_reopen_preserve_selected_pair(client):
    test_client, headers = client
    original = deepcopy(app.model)
    response = test_client.post('/api/general/generate', headers=headers, json={'program': program(), 'count': 1})
    assert response.status_code == 200, response.text
    state = test_client.get('/api/general/workspace').json()
    headers = {'X-Exhibit-Workspace': state['workspace_token']}
    url = '/api/general/candidates/' + state['selected']
    data = test_client.get(url + '/data.json', headers=headers)
    assert data.status_code == 200, data.text
    assert data.json()['circulation']['route_selection'] == PAIR
    version = data.headers['X-Drawing-Version']
    for suffix in ('plan.svg', 'proposal.html', 'presentation.html'):
        exported = test_client.get(url + '/' + suffix, headers=headers)
        assert exported.status_code == 200, exported.text
        assert 'IN-2' in exported.text and '미계산 출입점' in exported.text
    p01 = test_client.get(url + '/drawing-sheet.svg', headers=headers, params={
        'version': version, 'ax': 0, 'ay': 4, 'bx': 12, 'by': 4})
    assert p01.status_code == 200, p01.text
    assert '미계산 출입점' in p01.text
    app._workspace_state = None
    app._workspace_path = None
    app._general_cache = None
    reopened = test_client.get('/api/general/workspace').json()
    assert reopened['program']['route_selection'] == PAIR
    restored = test_client.get(url + '/data.json', headers={'X-Exhibit-Workspace': reopened['workspace_token']})
    assert restored.json() == data.json()
    assert restored.headers['X-Drawing-Version'] == version
    assert app.model == original
