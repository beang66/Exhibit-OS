"""P1-07 authored inputs before geometry, durable drafts, and honest recovery constraints."""
from copy import deepcopy
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

import app
from ai_engine import normalize_brief
from candidate_comparison import canonical_sha
from engine import validate
from general_layout import FeasibilityError, generate_layouts
from html_export import presentation_html, report_html
from program_authoring import (AuthoringError, concept_drafts_for_program, preview_concepts,
    protect_minimum_provenance, require_confirmed_minimums, validate_authored_program)
import project_store

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def example():
    return json.loads((ROOT/'examples'/'compact_72_brief.json').read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def candidate(example):
    return generate_layouts(example, count=1)['candidates'][0]


@pytest.fixture
def workspace(monkeypatch, tmp_path, candidate):
    monkeypatch.setattr(app, 'SAVEFILE', tmp_path/'workspace'/'current_model.json')
    monkeypatch.setattr(app, 'STORE', app.SAVEFILE.parent)
    monkeypatch.setattr(app, 'model', deepcopy(candidate['model']))
    for field in ('_workspace_state', '_workspace_path', '_general_cache', '_cad_cache', '_layout_cache', '_concept_cache'):
        monkeypatch.setattr(app, field, None)
    project_store.atomic_write_json(app.SAVEFILE, app.model)
    with TestClient(app.app) as client:
        yield client


def state(client):
    response = client.get('/api/general/workspace')
    assert response.status_code == 200, response.text
    return response.json()


def post(client, path, current, payload):
    return client.post(path, headers={'X-Exhibit-Workspace': current['workspace_token']}, json=payload)


def save(client, current, **payload):
    return post(client, '/api/general/workspace/save', current, {'expected_version': current['version'], **payload})


def restart():
    app.model = json.loads(app.SAVEFILE.read_text(encoding='utf-8'))
    app._workspace_state = app._workspace_path = app._general_cache = app._cad_cache = None


def authored(example):
    program = deepcopy(example)
    program['brief']['title'] = '움직임을 증명하다 <CES>'
    preview = preview_concepts(program)
    options = deepcopy(preview['options'])
    options[1].update(title='기획자가 쓴 대표 체험', spatial_thesis='설명·체험·검증을 연결하는 직접 작성한 문장',
                      portal_note='기록된 출구 선택 이유', assumptions=['가상 현장', '권리 미확인'])
    program['concept_drafts'] = {'input_fingerprint': preview['input_fingerprint'],
                                 'options': options, 'selected_id': options[1]['id']}
    return program


def test_preview_before_geometry_never_touches_workspace_or_legacy_state(workspace, monkeypatch, example):
    client = workspace
    program = deepcopy(example)
    program['site'] = {'boundary': []}
    program['assets'] = [{'dimensions_m': ['-', '', None]}]
    program['input_provenance'] = {'origin': 'restored_model', 'unknown_min_area_zone_ids': ['Z1']}
    before = deepcopy(app.model)
    model_file = app.SAVEFILE.read_bytes()
    def forbidden(*args, **kwargs):
        raise AssertionError('A text preview must not initialize or read a workspace')
    monkeypatch.setattr(app, '_initialize_workspace', forbidden)
    monkeypatch.setattr(app, '_check_workspace_token', forbidden)
    response = client.post('/api/general/concepts/preview', json={'program': program})
    assert response.status_code == 200, response.text
    out = response.json()
    assert len(out['options']) == 3 and out['visitor_zone_ids'] == program['visitor_sequence']
    assert out['geometry_evaluated'] is out['approved'] is out['project_modified'] is False
    assert 'workspace_token' not in out and 'version' not in out
    assert all('source_revision' not in option for option in out['options'])
    assert app.model == before and app.SAVEFILE.read_bytes() == model_file
    assert app._workspace_state is app._general_cache is None
    assert not app._project_store_path().exists()


def test_fingerprint_tracks_planning_context_not_geometry_or_minima(example):
    source = deepcopy(example)
    fingerprint = preview_concepts(source)['input_fingerprint']
    geometric = deepcopy(source)
    geometric['site']['boundary'] = []
    geometric['assets'] = []
    geometric['zones'][0]['min_area_m2'] = None
    geometric['input_provenance'] = {'unknown_min_area_zone_ids': ['Z1']}
    geometric['zones'][0]['target_area_m2'] = float(geometric['zones'][0]['target_area_m2'])
    assert preview_concepts(geometric)['input_fingerprint'] == fingerprint
    for key in ('title', 'goal', 'audience', 'constraints', 'budget', 'schedule'):
        changed = deepcopy(source)
        changed['brief'][key] = '명시적으로 변경한 기획 입력'
        assert preview_concepts(changed)['input_fingerprint'] != fingerprint
    changed = deepcopy(source)
    changed['zones'][0]['target_area_m2'] += 1
    assert preview_concepts(changed)['input_fingerprint'] != fingerprint
    changed = deepcopy(source)
    changed['references'][0]['observation'] += ' 변경'
    assert preview_concepts(changed)['input_fingerprint'] != fingerprint


@pytest.mark.parametrize('options', [[], None])
def test_explicit_empty_options_never_regenerate_templates(workspace, example, options):
    response = workspace.post('/api/general/concepts/preview', json={'program': example, 'options': options})
    assert response.status_code == 422
    assert response.json()['detail']['code'] == 'CONCEPT_OPTIONS'


def test_preview_validates_existing_scope_references_and_preserves_authored_text(example):
    program = authored(example)
    options = program['concept_drafts']['options']
    output = preview_concepts(program, options, options_supplied=True)
    assert output['options'][1]['title'] == options[1]['title']
    assert output['options'][1]['spatial_thesis'] == options[1]['spatial_thesis']
    assert output['options'][1]['assumptions'] == options[1]['assumptions']
    assert output['options'][1]['portal_note'] == options[1]['portal_note']
    invalid = deepcopy(options)
    invalid[0]['sequence'] = invalid[0]['sequence'][:-1]
    with pytest.raises(AuthoringError) as error:
        preview_concepts(program, invalid, options_supplied=True)
    assert error.value.code == 'CONCEPT_SCOPE'
    invalid = deepcopy(options)
    invalid[0]['reference_ids'] = ['MISSING']
    with pytest.raises(AuthoringError) as error:
        preview_concepts(program, invalid, options_supplied=True)
    assert error.value.code == 'CONCEPT_REFERENCE'
    invalid = deepcopy(program)
    invalid['zones'][0]['role'] = 'operational'
    with pytest.raises(AuthoringError) as error:
        preview_concepts(invalid)
    assert error.value.code == 'VISITOR_SEQUENCE'


def test_draft_raw_numbers_form_state_and_pending_confirmations_survive_reopen(workspace):
    client = workspace
    initial = state(client)
    raw = deepcopy(initial['program'])
    raw['zones'][0]['target_area_m2'] = '12.'
    raw['assets'][0]['dimensions_m'][0] = '-'
    draft = {'base_program_text': json.dumps(initial['program']), 'program': raw, 'section': 'site',
             'min_area_confirmations': {'Z1': '-'},
             'form_state': {'geometry_mode': 'rectangle', 'rectangle': {'width': '-', 'depth': '12.'},
                            'polygon_text': '0,0\n12,'}}
    response = save(client, initial, draft={'authoring': draft})
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved['draft']['authoring'] == draft and saved['program'] == initial['program']
    assert saved['plan']['snapshots'] == initial['plan']['snapshots']
    assert saved['has_unapplied_input']
    restart()
    recovered = state(client)
    assert recovered['draft']['authoring'] == draft and recovered['program'] == initial['program']
    kept = save(client, recovered, draft={'stage': 'brief'}).json()
    assert kept['draft']['authoring'] == draft
    cleared = save(client, kept, draft={'authoring': None}).json()
    assert 'authoring' not in cleared['draft'] and not cleared['has_unapplied_input']


def test_authoring_base_and_version_conflicts_preserve_draft_and_bytes(workspace):
    client = workspace
    initial = state(client)
    base = json.dumps(initial['program'])
    draft = {'base_program_text': base, 'program': initial['program'], 'section': 'zones'}
    saved = save(client, initial, draft={'authoring': draft}).json()
    latest_program = deepcopy(initial['program'])
    latest_program['brief']['budget'] = '확인 중'
    changed = save(client, saved, program=latest_program).json()
    before = app._project_store_path().read_bytes()
    conflict = save(client, changed, program=initial['program'], authoring_base_program_text=base,
                    draft={'authoring': None})
    assert conflict.status_code == 409 and conflict.json()['detail']['code'] == 'AUTHORING_BASE_CHANGED'
    assert app._project_store_path().read_bytes() == before
    conflict = save(client, saved, program=latest_program, authoring_base_program_text=json.dumps(latest_program))
    assert conflict.status_code == 409 and conflict.json()['detail']['code'] == 'WORKSPACE_VERSION_CONFLICT'
    assert state(client)['draft']['authoring'] == draft


def test_atomic_authoring_apply_preserves_full_brief_and_never_mutates_model(workspace):
    client = workspace
    initial = state(client)
    changed = deepcopy(initial['program'])
    changed['brief'].update(title='새 전시 제목', constraints='장소 협의 중', budget='예산 협의 중', schedule='일정 확인 중')
    source = deepcopy(app.model)
    saved_file = app.SAVEFILE.read_bytes()
    response = save(client, initial, program=changed, authoring_base_program_text=json.dumps(initial['program']),
                    draft={'authoring': None})
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved['program']['brief'] == changed['brief']
    assert saved['program']['input_provenance']['unknown_min_area_zone_ids']
    assert app.model == source and app.SAVEFILE.read_bytes() == saved_file
    assert json.loads(saved['draft']['program_text']) == saved['program']


@pytest.mark.parametrize('kind', ['asset', 'reference', 'visitor', 'adjacency'])
def test_deleted_zone_references_are_rejected_without_cascade(example, kind):
    program = deepcopy(example)
    program.pop('visitor_sequence', None)
    program['assets'] = []
    program['references'] = []
    program['zones'] = [z for z in program['zones'] if z['id'] != 'Z1']
    if kind == 'asset':
        program['assets'] = [deepcopy(example['assets'][0])]
        program['assets'][0]['zone_id'] = 'Z1'
    elif kind == 'reference':
        program['references'] = [deepcopy(example['references'][0])]
        program['references'][0]['zone_id'] = 'Z1'
    elif kind == 'visitor':
        program['visitor_sequence'] = ['Z1', 'Z2']
    else:
        program['zones'][0]['adjacent_to'] = ['Z1']
    with pytest.raises(AuthoringError) as error:
        validate_authored_program(program)
    assert error.value.issues[0]['path'].startswith('/' + {'asset': 'assets', 'reference': 'references',
                                                         'visitor': 'visitor_sequence', 'adjacency': 'zones'}[kind])


def test_recovered_unknown_minimum_cannot_be_silently_confirmed_by_roundtrip(workspace, monkeypatch):
    client = workspace
    initial = state(client)
    supplied = deepcopy(initial['program'])
    supplied.pop('input_provenance')
    supplied['zones'][0]['min_area_m2'] = 1
    saved = save(client, initial, program=supplied, draft={'program_text': json.dumps(supplied)}).json()
    assert saved['program']['input_provenance']['unknown_min_area_zone_ids'] == initial['program']['input_provenance']['unknown_min_area_zone_ids']
    restart()
    recovered = state(client)
    before = app._project_store_path().read_bytes()
    def forbidden(*args, **kwargs):
        raise AssertionError('Unknown original minima must stop before any geometry computation')
    monkeypatch.setattr(app, 'generate_layouts', forbidden)
    response = post(client, '/api/general/generate', recovered, {'program': supplied, 'count': 1})
    assert response.status_code == 422 and response.json()['detail']['code'] == 'MIN_AREA_UNCONFIRMED'
    assert response.json()['detail']['issues'][0]['entity'] in {'Z1', 'Z2', 'Z3'}
    assert app._project_store_path().read_bytes() == before


@pytest.mark.parametrize('value', [False, '0', -1, 1])
def test_invalid_or_mismatching_confirmation_is_rejected(workspace, value):
    initial = state(workspace)
    response = save(workspace, initial, program=initial['program'], min_area_confirmations={'Z1': value})
    assert response.status_code == 422
    assert state(workspace) == initial


def test_explicit_zero_confirmation_and_new_user_zero_are_distinct(workspace, example):
    client = workspace
    initial = state(client)
    first = save(client, initial, program=initial['program'], min_area_confirmations={'Z1': 0}).json()
    assert 'Z1' not in first['program']['input_provenance']['unknown_min_area_zone_ids']
    response = post(client, '/api/general/generate', first, {'program': first['program'], 'count': 1})
    assert response.status_code == 422
    rest = {zone['id']: 0 for zone in first['program']['zones']}
    confirmed = save(client, first, program=first['program'], min_area_confirmations=rest).json()
    assert not confirmed['program']['input_provenance']['unknown_min_area_zone_ids']
    assert confirmed['restoration_notice'] is None
    response = post(client, '/api/general/generate', confirmed, {'program': confirmed['program'], 'count': 1})
    assert response.status_code == 200, response.text
    reopened = state(client)
    assert reopened['restoration_notice'] is None and reopened['plan']['valid_count'] == 1
    fresh = deepcopy(example)
    for zone in fresh['zones']:
        zone['min_area_m2'] = 0
    created = post(client, '/api/general/projects/new', reopened, {'program': fresh, 'expected_version': reopened['version']}).json()
    assert 'input_provenance' not in created['program']
    response = post(client, '/api/general/generate', created, {'program': fresh, 'count': 1})
    assert response.status_code == 200, response.text


def test_ui_apply_raw_payload_cannot_reintroduce_confirmed_unknown_minima(workspace):
    client = workspace
    initial = state(client)
    old_input = deepcopy(initial['program'])
    response = save(client, initial, program=old_input,
        authoring_base_program_text=json.dumps(old_input),
        min_area_confirmations={zone['id']: 0 for zone in old_input['zones']},
        draft={'program_text': json.dumps(old_input), 'brief': {'goal': '별도 작성 중'}, 'authoring': None})
    assert response.status_code == 200, response.text
    confirmed = response.json()
    assert confirmed['program']['input_provenance']['unknown_min_area_zone_ids'] == []
    assert json.loads(confirmed['draft']['program_text']) == confirmed['program']
    assert confirmed['draft']['brief'] == {'goal': '별도 작성 중'}
    # A pending autosave may still contain the old metadata after the explicit action.
    saved = save(client, confirmed, program=old_input, draft={'program_text': json.dumps(old_input)}).json()
    assert saved['program']['input_provenance']['unknown_min_area_zone_ids'] == []
    assert json.loads(saved['draft']['program_text']) == saved['program']
    restart()
    restored = state(client)
    assert restored['program']['input_provenance']['unknown_min_area_zone_ids'] == []
    assert restored['restoration_notice'] is None


@pytest.mark.parametrize('raw', ['canonical', '{"unfinished":'])
def test_old_catalog_migration_is_evidenced_idempotent_and_snapshot_safe(workspace, raw):
    client = workspace
    initial = state(client)
    catalog = deepcopy(app._workspace_state)
    record = catalog['projects'][catalog['active_id']]
    for program in (record['program'], record['cache']['program']):
        program.pop('input_provenance')
        program.pop('concept_drafts', None)
    record['cache']['program_sha'] = canonical_sha(record['cache']['program'])
    record['draft']['program_text'] = json.dumps(record['program']) if raw == 'canonical' else raw
    record['draft']['authoring'] = {'base_program_text': '{', 'program': {'unfinished': '-'},
                                  'section': 'site', 'form_state': {'polygon_text': '0,'}}
    before_model = deepcopy(record['model'])
    before_candidates = deepcopy(record['cache']['result']['candidates'])
    project_store.atomic_write_json(app._project_store_path(), catalog)
    restart()
    restored = state(client)
    current = app._workspace_record()
    assert current['model'] == before_model and current['cache']['result']['candidates'] == before_candidates
    assert restored['plan']['valid_count'] == 1 and restored['selected'] == initial['selected']
    assert current['program'] == current['cache']['program']
    assert current['cache']['program_sha'] == canonical_sha(current['program'])
    assert current['program']['input_provenance']['target_area_source'] == 'saved_geometry'
    assert current['draft']['authoring'] == record['draft']['authoring']
    if raw == 'canonical':
        assert json.loads(current['draft']['program_text']) == current['program']
    else:
        assert current['draft']['program_text'] == raw
    again, changed = project_store.migrate_restored_inputs(app._workspace_state, canonical_sha)
    assert not changed and again == app._workspace_state
    ordinary = deepcopy(catalog)
    c = ordinary['projects'][ordinary['active_id']]['cache']['result']['candidates'][0]
    c['generator'] = 'deterministic partition + grid route search'
    unchanged, changed = project_store.migrate_restored_inputs(ordinary, canonical_sha)
    assert not changed and unchanged == ordinary
    documented_zero = deepcopy(catalog)
    c = documented_zero['projects'][documented_zero['active_id']]['cache']['result']['candidates'][0]
    for zone in c['model']['zones']:
        c['metrics'][zone['id']]['minimum_net_m2'] = 0
    unchanged, changed = project_store.migrate_restored_inputs(documented_zero, canonical_sha)
    assert not changed and unchanged == documented_zero
    nullable = deepcopy(catalog)
    nullable['projects'][nullable['active_id']]['program']['input_provenance'] = None
    migrated, changed = project_store.migrate_restored_inputs(nullable, canonical_sha)
    assert changed and migrated['projects'][migrated['active_id']]['program']['input_provenance']['unknown_min_area_zone_ids']


def test_authored_concepts_survive_regeneration_with_correct_scene_and_review(example):
    program = authored(example)
    before = deepcopy(program)
    candidate = generate_layouts(program, count=1)['candidates'][0]
    model = candidate['model']
    selected = next(option for option in model['concept_options'] if option['id'] == model['selected_concept_id'])
    assert selected['title'] == program['concept_drafts']['options'][1]['title']
    assert selected['spatial_thesis'] == program['concept_drafts']['options'][1]['spatial_thesis']
    assert selected['portal_note'] == '기록된 출구 선택 이유' and selected['assumptions'] == ['가상 현장', '권리 미확인']
    assert [scene['zone_id'] for scene in model['scenes']] == selected['sequence']
    assert candidate['experience']['sequence'] == selected['sequence']
    assert model['planning_review']['selected_concept_id'] == selected['id']
    assert validate(model)['valid'] and model['lifecycle'] == 'concept_unapproved'
    assert program == before
    assert model['brief'] == normalize_brief(program['brief'], {})
    for html in (report_html(model), presentation_html(model)):
        assert '<h1>움직임을 증명하다 &lt;CES&gt;</h1>' in html
        assert '<title>움직임을 증명하다 &lt;CES&gt; · Exhibit OS</title>' in html
        assert '<h1>기획자가 쓴 대표 체험</h1>' not in html
    recovered = project_store.program_from_model(model)
    assert recovered['concept_drafts']['selected_id'] == selected['id']
    assert recovered['concept_drafts']['options'] == model['concept_options']


def test_stale_drafts_block_generation_but_explicit_preview_preserves_text(example):
    program = authored(example)
    program['brief']['goal'] = '수정된 전시 목적'
    with pytest.raises(FeasibilityError) as error:
        generate_layouts(program, 1)
    assert error.value.code == 'CONCEPT_DRAFTS_STALE'
    preview = preview_concepts(program, program['concept_drafts']['options'], options_supplied=True)
    program['concept_drafts']['input_fingerprint'] = preview['input_fingerprint']
    assert concept_drafts_for_program(program)['options'][1]['title'] == '기획자가 쓴 대표 체험'


def test_failed_authoring_disk_commit_leaves_current_program_and_draft_intact(workspace, monkeypatch):
    client = workspace
    initial = state(client)
    program = deepcopy(initial['program'])
    program['brief']['title'] = '저장 실패 검증'
    before = app._project_store_path().read_bytes()
    runtime = app.model
    def fail(*args, **kwargs):
        raise OSError('simulated full disk')
    monkeypatch.setattr(project_store, 'atomic_write_json', fail)
    response = save(client, initial, program=program, authoring_base_program_text=json.dumps(initial['program']),
                    draft={'authoring': None})
    assert response.status_code == 500 and response.json()['detail']['code'] == 'WORKSPACE_SAVE_FAILED'
    assert app._project_store_path().read_bytes() == before and app.model is runtime
    assert state(client) == initial


def test_post_geometry_choice_persists_selection_without_losing_unfinished_inputs(workspace, example):
    client = workspace
    restored = state(client)
    created = post(client, '/api/general/projects/new', restored,
                   {'program': example, 'expected_version': restored['version']}).json()
    generated = post(client, '/api/general/generate', created, {'program': example, 'count': 1})
    assert generated.status_code == 200, generated.text
    current = state(client)
    raw = '{"unfinished":'
    editor = {'base_program_text': json.dumps(current['program']), 'program': {'draft': '-'}, 'section': 'site'}
    current = save(client, current, draft={'program_text': raw, 'brief': {'goal': '작성 중'}, 'authoring': editor}).json()
    source = deepcopy(app.model)
    response = post(client, '/api/general/candidates/GEN-01/concepts/select', current,
                    {'source_revision': current['source_revision'], 'concept_id': 'CON-RECALL'})
    assert response.status_code == 200, response.text
    saved = response.json()['workspace']
    assert saved['program']['concept_drafts']['selected_id'] == 'CON-RECALL'
    assert saved['plan']['source_sha256'] != current['plan']['source_sha256']
    assert saved['draft']['program_text'] == raw and saved['draft']['brief'] == {'goal': '작성 중'}
    assert saved['draft']['authoring'] == editor and app.model == source
    restart()
    recovered = state(client)
    assert recovered['program'] == saved['program'] and recovered['plan']['candidates'][0]['selected_concept_id'] == 'CON-RECALL'
    response = post(client, '/api/general/generate', recovered, {'program': recovered['program'], 'count': 1})
    assert response.status_code == 200, response.text
    assert response.json()['candidates'][0]['selected_concept_id'] == 'CON-RECALL'


def test_noop_autosave_does_not_add_provenance_or_hide_existing_candidate(workspace, example):
    client = workspace
    assert protect_minimum_provenance(example, example, {}) == example
    restored = state(client)
    created = post(client, '/api/general/projects/new', restored,
                   {'program': example, 'expected_version': restored['version']}).json()
    generated = post(client, '/api/general/generate', created, {'program': example, 'count': 1})
    assert generated.status_code == 200, generated.text
    initial = state(client)
    assert 'input_provenance' not in initial['program']
    source, candidate = deepcopy(app.model), deepcopy(app._general_cache['result'])
    response = save(client, initial, program=initial['program'],
                    draft={'program_text': json.dumps(initial['program']), 'stage': 'concept'})
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved['program'] == initial['program'] and not saved['has_unapplied_input']
    assert saved['plan']['source_sha256'] == initial['plan']['source_sha256']
    assert saved['plan']['snapshots'] == initial['plan']['snapshots']
    # Recover a catalog already affected by the empty-metadata autosave bug.
    catalog = deepcopy(app._workspace_state)
    record = catalog['projects'][catalog['active_id']]
    record['program']['input_provenance'] = {'min_area_confirmations': {}}
    record['draft']['program_text'] = json.dumps(record['program'])
    project_store.atomic_write_json(app._project_store_path(), catalog)
    restart()
    recovered = state(client)
    assert recovered['program'] == initial['program'] and not recovered['has_unapplied_input']
    assert recovered['plan']['source_sha256'] == initial['plan']['source_sha256']
    assert recovered['plan']['snapshots'] == initial['plan']['snapshots']
    assert app.model == source and app._general_cache['result'] == candidate
    assert json.loads(recovered['draft']['program_text']) == recovered['program']
    _, changed = project_store.migrate_restored_inputs(app._workspace_state, canonical_sha)
    assert not changed


def test_blank_project_uses_implicit_public_scope_until_explicitly_declared(workspace):
    client = workspace
    initial = state(client)
    response = post(client, '/api/general/projects/new', initial, {'expected_version': initial['version']})
    assert response.status_code == 200, response.text
    created = response.json()
    assert created['program']['visitor_sequence'] is None
    program = deepcopy(created['program'])
    program['brief'] = {'title': '배치 전 새 기획', 'goal': '기술의 작동을 이해한다', 'audience': '첫 방문 관람객'}
    program['zones'] = [
        {'id': 'WELCOME', 'name': '환영', 'role': 'public', 'target_area_m2': 20, 'min_area_m2': 0},
        {'id': 'EXPERIENCE', 'name': '체험', 'role': 'public', 'target_area_m2': 40, 'min_area_m2': 0}]
    program['references'] = [{'id': 'R1', 'title': '기획자 메모', 'source': '사용자 입력',
                               'observation': '설명 다음에 체험을 연결한다', 'zone_id': 'EXPERIENCE'}]
    response = save(client, created, program=program,
                    authoring_base_program_text=json.dumps(created['program']), draft={'authoring': None})
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved['program']['visitor_sequence'] is None and saved['plan'] is None
    preview = client.post('/api/general/concepts/preview', json={'program': saved['program']})
    assert preview.status_code == 200, preview.text
    assert preview.json()['visitor_zone_ids'] == ['WELCOME', 'EXPERIENCE']
    assert preview.json()['geometry_evaluated'] is False
    explicit_empty = deepcopy(program)
    explicit_empty['visitor_sequence'] = []
    rejected = save(client, saved, program=explicit_empty,
                    authoring_base_program_text=json.dumps(saved['program']))
    assert rejected.status_code == 422 and rejected.json()['detail']['code'] == 'VISITOR_SEQUENCE'
    assert state(client) == saved


def test_optional_asset_base_height_is_preserved_and_requires_a_nonnegative_number(example):
    program = deepcopy(example)
    assert 'z_m' not in program['assets'][0]
    validate_authored_program(program)
    assert 'z_m' not in program['assets'][0]
    for height in (0, 1.25):
        program['assets'][0]['z_m'] = height
        before = deepcopy(program)
        validate_authored_program(program)
        assert program == before
    for height in (-0.1, float('inf'), '-', False):
        program['assets'][0]['z_m'] = height
        with pytest.raises(AuthoringError) as error:
            validate_authored_program(program)
        assert error.value.issues[0]['path'] == '/assets/0/z_m'
