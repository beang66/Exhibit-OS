"""PJT-011: one request -> plan / elevation / section / .blend of one candidate Revision, one Spatial JSON hash.

Real Blender (pinned 5.2.5, or EXHIBIT_OS_BLENDER) runs in the tests marked ``blender``; the rest never start it.
"""
import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

import app
import blend_export
from engine import load

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'examples' / 'compact_72_brief.json'
GEN01 = ROOT / 'tests' / 'fixtures' / 'pjt-011' / 'GEN-01-R1-data.json'
GEN01_SHA = '1ded397dcfe7f2fef757ea2f946b3216aec636d92d9b30aa3c5a66673c7e51ac'
CUT = {'ax': 0, 'ay': 4, 'bx': 9, 'by': 4}
SVG = '{http://www.w3.org/2000/svg}'
blender = pytest.mark.skipif(not blend_export.blender_status()['available'], reason='pinned Blender not installed')


@pytest.fixture
def studio(monkeypatch):
    monkeypatch.setattr(app, 'model', deepcopy(app.model))
    monkeypatch.setattr(app, '_general_cache', None)
    monkeypatch.setattr(app, '_cad_cache', None)
    monkeypatch.setattr(app, '_drawing_sets', {})
    with TestClient(app.app) as client:
        yield client


def generate(client, program=None):
    response = client.post('/api/general/generate', json={
        'program': load(FIXTURE) if program is None else program, 'count': 1})
    assert response.status_code == 200, response.text
    url = '/api/general/candidates/' + response.json()['candidates'][0]['id']
    return url, client.get(url + '/data.json')


def make_set(client, url, data, cut=None, version=None):
    return client.post(url + '/drawing-set', json={
        'version': version or data.headers['x-drawing-version'], **(CUT if cut is None else cut)})


def sha(data):
    return hashlib.sha256(data).hexdigest()


def is_blend(blob):
    """Blender 5.x writes zstd-compressed .blend by default (frame magic 28 B5 2F FD); older/raw files start 'BLENDER'."""
    return blob[:7] == b'BLENDER' or blob[:4] == b'\x28\xb5\x2f\xfd'


@pytest.fixture
def built(studio):
    url, data = generate(studio)
    response = make_set(studio, url, data)
    assert response.status_code == 200, response.text
    return studio, url, data, response.json()


@blender
def test_one_request_makes_four_files_from_one_spatial_json_hash(built):
    studio, url, data, manifest = built
    spatial = data.content
    assert manifest['spatial_json']['sha256'] == sha(spatial) and manifest['same_spatial_json'] is True
    assert studio.get(manifest['spatial_json']['url']).content == spatial  # the very bytes converted + hashed
    assert manifest['approved'] is False and '시공용' in manifest['notice']
    assert manifest['revision'] == data.json()['revision']
    assert [f['kind'] for f in manifest['files']] == ['plan', 'elevation', 'section', 'blend', 'spatial_json']
    stem = f"{manifest['sheet_id']}_R{manifest['revision']}"
    for row in manifest['files']:
        assert row['derived_from_spatial_json_sha256'] == sha(spatial)
        assert row['sheet_id'] == manifest['sheet_id'] and row['revision'] == manifest['revision']
        token = 'spatial' if row['kind'] == 'spatial_json' else row['kind']
        assert row['filename'].startswith(f"{stem}_{token}_{row['sha256'][:12]}.")
        got = studio.get(row['url'])
        assert got.status_code == 200 and sha(got.content) == row['sha256'] and len(got.content) == row['bytes']
        assert got.headers['x-content-sha256'] == row['sha256']
        assert got.headers['x-spatial-json-sha256'] == sha(spatial)
        assert got.headers['content-disposition'] == f'attachment; filename="{row["filename"]}"'
    assert studio.get('/api/general/drawing-sets/' + manifest['set_id']).json() == manifest


@blender
def test_each_drawing_is_a_single_view_of_the_same_sheet(built):
    studio, url, data, manifest = built
    full = ET.fromstring(studio.get(url + '/drawing-sheet.svg', params={
        'version': data.headers['x-drawing-version'], **CUT}).content)
    assert full.attrib['data-sheet-id'] == manifest['sheet_id']
    for kind, suffix in (('plan', 'P01'), ('elevation', 'E01'), ('section', 'S01')):
        row = next(f for f in manifest['files'] if f['kind'] == kind)
        root = ET.fromstring(studio.get(row['url']).content)
        assert root.attrib['data-sheet-id'] == manifest['sheet_id']
        assert root.attrib['data-view-id'] == suffix
        assert root.attrib['data-spatial-json-sha256'] == sha(data.content)
        assert root.attrib['data-source-revision'] == str(manifest['source_revision'])
        assert root.attrib['data-candidate-revision'] == str(manifest['revision'])
        assert root.attrib['data-program-sha256'] == manifest['program_sha256']
        assert root.attrib['data-source-model-sha256'] == manifest['source_model_sha256']
        drawings = [e.attrib['data-drawing-id'] for e in root.iter(SVG + 'svg') if 'data-drawing-id' in e.attrib]
        assert drawings == [f"{manifest['sheet_id']}/{suffix}"]
        text = ' '.join(root.itertext())
        assert manifest['sheet_id'] in text and '미승인' in text
        full_view = next(e for e in full.iter(SVG + 'svg') if e.attrib.get('data-drawing-id', '').endswith('/' + suffix))
        assert ET.tostring(next(e for e in root.iter(SVG + 'svg') if 'data-drawing-id' in e.attrib).find(SVG + 'title')) \
            == ET.tostring(full_view.find(SVG + 'title'))


@blender
def test_downloaded_blend_reopens_with_ids_coordinates_units_revision_and_unconfirmed_heights(built, tmp_path):
    studio, url, data, manifest = built
    row = next(f for f in manifest['files'] if f['kind'] == 'blend')
    blob = studio.get(row['url']).content
    assert is_blend(blob) and sha(blob) == row['sha256']
    check = manifest['blend_check']
    assert check['failed'] == 0 and check['total'] >= 30 and check['blender_version'].startswith('5.2.5')
    doc = data.json()
    expected = {doc['site']['id'], doc['site']['id'] + '__HEIGHT_REF', *(o['id'] for o in doc['site']['obstacles']),
                *(o['id'] for o in doc['site']['entrances']), *(o['id'] for o in doc['site']['exits']),
                *(z['id'] for z in doc['zones']), *(a['id'] for a in doc['assets'])}
    assert set(check['object_ids']) == expected
    blend = tmp_path / 'downloaded.blend'
    blend.write_bytes(blob)
    # Independent re-open of the *downloaded* bytes with the verifier (ID / coordinates / dimensions / unit / Revision).
    report = blend_export.verify_blend(data.content, blend, candidate_id=manifest['candidate_id'],
                                       sheet_id=manifest['sheet_id'], workdir=tmp_path)
    assert report['failed'] == 0 and report['blend_sha256'] == row['sha256']
    names = {r['check'] for r in report['rows']}
    assert any('height unconfirmed, not invented' in n for n in names)
    assert any('world vertex coords == source polygon' in n for n in names)
    assert any('dimensions == dimensions_m' in n for n in names)
    assert 'scene unit system METRIC / METERS / scale 1.0' in names


@blender
def test_blend_verify_detects_a_different_spatial_json(built, tmp_path):
    studio, url, data, manifest = built
    blend = tmp_path / 'x.blend'
    blend.write_bytes(studio.get(next(f for f in manifest['files'] if f['kind'] == 'blend')['url']).content)
    other = json.loads(data.content)
    other['assets'][0]['position'][0] += 0.5
    with pytest.raises(blend_export.BlendVerifyFailed) as err:
        blend_export.verify_blend(json.dumps(other, ensure_ascii=False, indent=2).encode(), blend,
                                  candidate_id=manifest['candidate_id'], sheet_id=manifest['sheet_id'], workdir=tmp_path)
    assert err.value.detail['code'] == 'BLEND_VERIFY_FAILED' and err.value.detail['failed_checks']


@blender
def test_gen01_r1_reference_data_converts_to_the_verified_14_objects(tmp_path):
    raw = GEN01.read_bytes()
    assert sha(raw) == GEN01_SHA
    blob, summary, check = blend_export.make_blend(raw, candidate_id='GEN-01', sheet_id='DS-GEN-01-895f8bd8fe48', stem='gen01')
    assert summary['data_sha256'] == GEN01_SHA and summary['revision'] == 1
    assert sorted(check['object_ids']) == ['COL-001', 'ENT-DXF-001', 'EXIT-DXF-001', 'PLC-ROBOT', 'PLC-SCREEN', 'SITE-001',
                                           'SITE-001__HEIGHT_REF', 'WALL-001-P01', 'WALL-001-P02',
                                           'Z01', 'Z02', 'Z03', 'Z04', 'Z05']
    assert check['failed'] == 0 and is_blend(blob)


@blender
def test_converter_refuses_unit_it_cannot_trust_and_leaves_no_file(tmp_path):
    doc = json.loads(GEN01.read_bytes())
    doc['geometry_unit'] = 'mm'
    out = tmp_path / 'm.blend'
    with pytest.raises(blend_export.SpatialRejected) as err:
        blend_export.build_blend(json.dumps(doc).encode(), out, candidate_id='GEN-01', sheet_id='S')
    assert err.value.status == 422 and err.value.detail['reason_type'] == 'SpatialUnitError'
    assert not out.exists()


@blender
def test_converter_unit_checks_inside_blender():
    done = subprocess.run([blend_export.blender_path()[0], '--background', '--factory-startup', '--python-exit-code', '1',
                           '--python', str(ROOT / 'tests' / 'blender' / 'test_spatial_to_blend.py'), '--', '--json', str(GEN01)],
                          capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    assert done.returncode == 0, done.stdout[-1500:]
    assert 'UNIT_SUMMARY total=9 failed=0' in done.stdout


def test_blender_missing_is_a_clear_503_and_leaves_no_set(studio, monkeypatch, tmp_path):
    monkeypatch.setenv(blend_export.ENV_BLENDER, str(tmp_path / 'no-such' / 'blender.exe'))
    status = studio.get('/api/general/blender/status').json()
    assert status['available'] is False and status['source'] == 'env:' + blend_export.ENV_BLENDER
    url, data = generate(studio)
    response = make_set(studio, url, data)
    assert response.status_code == 503
    detail = response.json()['detail']
    assert detail['code'] == 'BLENDER_UNAVAILABLE' and 'no-such' in detail['message'] and blend_export.ENV_BLENDER in detail['message']
    assert app._drawing_sets == {}


def test_blender_crash_is_a_502_with_exit_code_and_leaves_no_set(studio, monkeypatch):
    monkeypatch.setenv(blend_export.ENV_BLENDER, sys.executable)  # exists, but is not Blender: rejects the arguments
    url, data = generate(studio)
    response = make_set(studio, url, data)
    assert response.status_code == 502
    detail = response.json()['detail']
    assert detail['code'] == 'BLEND_BUILD_FAILED' and detail['exit_code'] != 0
    assert app._drawing_sets == {}


def test_default_blender_is_the_pinned_install_unless_overridden(monkeypatch):
    monkeypatch.delenv(blend_export.ENV_BLENDER, raising=False)
    assert blend_export.blender_path() == (blend_export.DEFAULT_BLENDER, 'default')
    assert 'blender-5.2.5-windows-x64' in blend_export.DEFAULT_BLENDER
    monkeypatch.setenv(blend_export.ENV_BLENDER, 'D:/x/blender.exe')
    assert blend_export.blender_path() == ('D:/x/blender.exe', 'env:' + blend_export.ENV_BLENDER)


def test_stale_version_unconfirmed_unit_and_bad_cut_are_refused_before_blender(studio, monkeypatch):
    monkeypatch.setenv(blend_export.ENV_BLENDER, str(ROOT / 'no-blender.exe'))  # would be a 503 if reached
    url, data = generate(studio)
    assert make_set(studio, url, data, version='0' * 64).status_code == 409
    assert make_set(studio, url, data, version='zz').status_code == 422
    assert make_set(studio, url, data, cut={'ax': 100, 'ay': 100, 'bx': 101, 'by': 100}).json()['detail']['code'] == 'DRAWING_CUT'
    assert studio.post('/api/general/candidates/GEN-99/drawing-set', json={'version': '0' * 64, **CUT}).status_code == 409
    program = load(FIXTURE)
    program.pop('geometry_unit', None)
    url, data = generate(studio, program)
    response = make_set(studio, url, data)
    assert response.status_code == 422 and response.json()['detail']['code'] == 'DRAWING_UNIT_REQUIRED'


def test_unknown_set_and_kind_are_rejected(studio):
    assert studio.get('/api/general/drawing-sets/' + 'a' * 16).status_code == 404
    assert studio.get('/api/general/drawing-sets/' + 'a' * 16 + '/files/blend').json()['detail']['code'] == 'DRAWING_SET_UNKNOWN'
    assert studio.get('/api/general/drawing-sets/' + 'a' * 16 + '/files/../x').status_code in (404, 422)
    assert studio.get('/api/general/drawing-sets/' + 'a' * 16 + '/files/exe').status_code == 422


def test_set_store_is_bounded_and_data_json_still_matches_bytes(studio, monkeypatch):
    monkeypatch.setattr(app, '_DRAWING_SET_LIMIT', 2)
    monkeypatch.setattr(blend_export, 'make_blend',
                        lambda spatial, **kw: (b'BLENDER-stub-' + spatial[:8], {}, {'failed': 0, 'total': 1, 'object_ids': []}))
    url, data = generate(studio)
    assert data.content == app._candidate_json_bytes(app._general_candidate(url.rsplit('/', 1)[1]))
    ids = []
    for ax in (0, 1, 2):
        response = make_set(studio, url, data, cut={**CUT, 'ax': ax})
        assert response.status_code == 200
        ids.append(response.json()['set_id'])
    assert len(set(ids)) == 3 and list(app._drawing_sets) == ids[1:]
    assert studio.get(f'/api/general/drawing-sets/{ids[0]}').status_code == 404


def test_svg_only_set_needs_no_blender_and_keeps_revision_names_and_hashes(studio, monkeypatch, tmp_path):
    """P2-1: with Blender missing the user can still get plan/elevation/section (Revision filenames + SHA-256)."""
    monkeypatch.setenv(blend_export.ENV_BLENDER, str(tmp_path / 'no-such' / 'blender.exe'))
    real, started = blend_export.make_blend, []
    monkeypatch.setattr(blend_export, 'make_blend', lambda *a, **k: (started.append(1), real(*a, **k))[1])
    assert studio.get('/api/general/blender/status').json()['available'] is False
    url, data = generate(studio)
    response = studio.post(url + '/drawing-set', json={'version': data.headers['x-drawing-version'], **CUT, 'include_blend': False})
    assert response.status_code == 200, response.text
    manifest = response.json()
    assert manifest['includes_blend'] is False and manifest['blend_check'] is None
    assert [f['kind'] for f in manifest['files']] == ['plan', 'elevation', 'section', 'spatial_json']
    assert manifest['same_spatial_json'] is True and manifest['spatial_json']['sha256'] == sha(data.content)
    stem = f"{manifest['sheet_id']}_R{manifest['revision']}"
    for row in manifest['files']:
        token = 'spatial' if row['kind'] == 'spatial_json' else row['kind']
        assert row['filename'].startswith(f"{stem}_{token}_{row['sha256'][:12]}.")
        got = studio.get(row['url'])
        assert got.status_code == 200 and sha(got.content) == row['sha256']
        assert got.headers['x-spatial-json-sha256'] == sha(data.content) and got.headers['x-revision'] == str(manifest['revision'])
    absent = studio.get(f"/api/general/drawing-sets/{manifest['set_id']}/files/blend")
    assert absent.status_code == 404 and absent.json()['detail']['code'] == 'DRAWING_SET_FILE_ABSENT'
    assert started == []  # Blender was never started for the SVG-only set
    # the same request that asks for BLEND still fails clearly (503) rather than silently dropping it
    assert make_set(studio, url, data).status_code == 503


def test_svg_set_bytes_do_not_depend_on_whether_blend_was_requested(studio, monkeypatch):
    """SVG and Spatial JSON hashes are the stable part; only the .blend hash may differ between runs."""
    monkeypatch.setattr(blend_export, 'make_blend',
                        lambda spatial, **kw: (b'BLENDER-stub-' + spatial[:8], {}, {'failed': 0, 'total': 1, 'object_ids': [], 'blender_version': 'stub', 'object_count': 0}))
    url, data = generate(studio)
    version = data.headers['x-drawing-version']
    full = studio.post(url + '/drawing-set', json={'version': version, **CUT}).json()
    svg_only = studio.post(url + '/drawing-set', json={'version': version, **CUT, 'include_blend': False}).json()
    assert full['includes_blend'] is True and full['blend_check']['total'] == 1
    pick = lambda m: {f['kind']: f['sha256'] for f in m['files'] if f['kind'] != 'blend'}
    assert pick(full) == pick(svg_only)


def test_drawing_set_ui_contract_keeps_focus_and_explains_disabled_blend():
    """P2-2/P2-3 source-level guard (the real-browser check is the Designer re-review)."""
    js = (ROOT / 'workbench_ui.js').read_text(encoding='utf-8')
    css = (ROOT / 'workbench_ui.css').read_text(encoding='utf-8')
    assert 'data-drawing-set-run="svg"' in js and 'include_blend:withBlend' in js
    assert 'aria-describedby="drawingBlenderNote"' in js and 'id="drawingBlenderNote" role="status"' in js
    assert 'run.disabled' not in js and 'aria-disabled' in js  # focus must not fall to <body> while busy
    assert 'data-drawing-set-heading' in js and 'tabindex="-1"' in js and 'landing.focus()' in js
    assert 'aria-hidden="true">⚠' in js
    assert 'button[aria-disabled=true]' in css and 'dashed' in css and 'drawing-set-icon' in css
    assert '실행마다 달라질 수 있으며 Revision 차이가 아닙니다' in js
