"""PJT-011 E4: materials / light rig / cameras / render automation on top of the verified .blend.

Synthetic example input only; renders are concept visuals, not survey, permit, construction or legal approval.
Tests marked ``blender`` run the pinned Blender 5.2.5 (``--background --factory-startup``); the rest never start it.
"""
import hashlib
import importlib.util
import json
import struct
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

import blend_export
from test_drawing_set import CUT, GEN01, blender, generate, is_blend, make_set, sha, studio  # noqa: F401  (fixtures)

PRESETS = json.loads((Path(blend_export.SCRIPTS) / 'render_presets.json').read_text(encoding='utf-8'))
PNG_MAGIC = b'\x89PNG\r\n\x1a\n'
VIEWS = ['iso', 'top', 'front', 'entrance']


def png_size(blob):
    assert blob[:8] == PNG_MAGIC
    return struct.unpack('>II', blob[16:24])


def render_set(client, preset='draft', **extra):
    url, data = generate(client)
    response = client.post(url + '/drawing-set', json={'version': data.headers['x-drawing-version'], **CUT,
                                                      'include_render': True, 'render_preset': preset, **extra})
    return url, data, response


# ---------------------------------------------------------------- data checks (no Blender)
def test_every_material_rule_and_marker_points_at_a_defined_material():
    mats = set(PRESETS['materials'])
    assert {r['material'] for r in PRESETS['material_rules']} <= mats
    assert {m['material'] for m in PRESETS['markers'].values()} <= mats
    assert PRESETS['ground']['material'] in mats and PRESETS['site_edge']['material'] in mats
    assert {'label_text', 'label_plate', 'label_outline', 'label_leader', 'caption_band', 'caption_text'} <= mats
    # annotation materials are unlit emission so the light rig can never wash them out (the first EEVEE labels were white-on-white)
    assert all(PRESETS['materials'][k].get('emissive') for k in ('label_text', 'label_plate', 'label_outline', 'caption_band', 'caption_text'))


def test_presets_hold_no_height_or_geometry_values_for_source_objects():
    """A preset may colour and light things; it must not carry a per-object height/size that would fill an unconfirmed value."""
    blob = json.dumps({k: PRESETS[k] for k in ('materials', 'material_rules', 'markers')})
    assert 'height' not in blob and 'dimensions' not in blob and 'position' not in blob
    for rule in PRESETS['material_rules']:
        assert set(rule['match']) <= {'src_kind', 'src_type', 'src_code'}


def test_presets_declare_engine_resolution_and_the_four_views():
    assert PRESETS['default_preset'] in PRESETS['presets']
    for p in PRESETS['presets'].values():
        assert p['engine'] in ('BLENDER_WORKBENCH', 'BLENDER_EEVEE') and len(p['resolution']) == 2
    assert list(PRESETS['cameras']) == VIEWS
    assert PRESETS['cameras']['entrance']['anchor'] == 'calculated_route_pair'
    assert {x['name'] for x in PRESETS['lights']} == {'KEY', 'FILL', 'RIM'}


def test_p2_entrance_anchor_follows_confirmed_pair_not_first_or_alphabetic_marker():
    doc = json.loads(GEN01.read_bytes())
    original_entrance = doc['site']['entrances'][0]
    original_entrance['id'] = 'ENTRY-A'
    doc['site']['entrances'].append({'id': 'ENTRY-Z', 'point': [2, 0], 'status': 'unverified'})
    graph = doc['circulation']
    next(row for row in graph['nodes'] if row['id'] == graph['entrance_node_id'])['point'] = [2, 0]
    graph['route_selection'] = {'entrance_id': 'ENTRY-Z', 'exit_id': doc['site']['exits'][0]['id']}
    graph['route_selection_source'] = 'explicit'
    raw = json.dumps(doc).encode()
    assert blend_export.render_entrance_anchor(raw) == {'entrance_id': 'ENTRY-Z', 'entrance_basis': 'explicit'}
    assert json.loads(raw) == doc
    graph['edges'] = []
    assert blend_export.render_entrance_anchor(json.dumps(doc).encode()) == {}
    graph['route_selection']['entrance_id'] = 'NOT-IN-SOURCE'
    assert blend_export.render_entrance_anchor(json.dumps(doc).encode()) == {}


def test_p2_legacy_graph_must_uniquely_match_before_entrance_is_used():
    raw = GEN01.read_bytes()
    assert blend_export.render_entrance_anchor(raw) == {
        'entrance_id': 'ENT-DXF-001', 'entrance_basis': 'legacy_graph_match'}
    doc = json.loads(raw)
    doc['site']['entrances'].append({**doc['site']['entrances'][0], 'id': 'ALSO-AT-THIS-POINT'})
    assert blend_export.render_entrance_anchor(json.dumps(doc).encode()) == {}
    doc['site']['entrances'] = []
    assert blend_export.render_entrance_anchor(json.dumps(doc).encode()) == {}


def test_p2_confirmed_entrance_and_basis_reach_the_render_command(tmp_path, monkeypatch):
    captured = []
    monkeypatch.setattr(blend_export, '_blender_or_raise', lambda: 'test-blender')
    def completed(argv, **kwargs):
        captured.append(argv)
        Path(argv[argv.index('--report') + 1]).write_text('{"views": {}}', encoding='utf-8')
        return SimpleNamespace(returncode=0, stdout='', stderr='')
    monkeypatch.setattr(blend_export.subprocess, 'run', completed)
    blend_export.render_blend(tmp_path/'source.blend', workdir=tmp_path, stem='t', preset='draft',
        spatial_sha256='a'*64, save_styled=False, entrance_id='ENTRY-Z', entrance_basis='explicit')
    argv = captured[0]
    assert argv[argv.index('--entrance-id') + 1] == 'ENTRY-Z'
    assert argv[argv.index('--entrance-basis') + 1] == 'explicit'
    assert argv[argv.index('--sha256') + 1] == 'a'*64


@pytest.fixture
def annotation_rules(monkeypatch):
    # These layout/alias functions are pure; no Blender scene is created or simulated.
    monkeypatch.setitem(sys.modules, 'bpy', SimpleNamespace())
    monkeypatch.setitem(sys.modules, 'mathutils', SimpleNamespace(Vector=None))
    spec = importlib.util.spec_from_file_location('p2_annotation_rules', Path(blend_export.SCRIPTS)/'render_layout.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_p2_short_aliases_preserve_full_ids_names_and_shared_entity_numbering(annotation_rules):
    rows = [{'source_id': 'SCREEN-VERY-LONG-IDENTIFIER', 'kind': 'asset', 'name': '관람객 체험 화면'},
            {'source_id': 'COL-A', 'kind': 'obstacle', 'name': '기존 기둥'},
            {'source_id': 'ZZ-LONG-ZONE-IDENTIFIER', 'kind': 'zone', 'name': '미래 이동 경험'},
            {'source_id': 'Z1', 'kind': 'zone', 'name': '도입'},
            {'source_id': 'ENTRY-MAIN', 'kind': 'entrance', 'name': ''},
            {'source_id': 'EXIT-PUBLIC', 'kind': 'exit', 'name': ''}]
    before = deepcopy(rows)
    legend = annotation_rules.compact_label_rows(rows)
    assert legend == annotation_rules.compact_label_rows(list(reversed(rows))) and rows == before
    aliases = {row['source_id']: row['display_text'] for row in legend}
    assert aliases == {'Z1': 'Z01', 'ZZ-LONG-ZONE-IDENTIFIER': 'Z02', 'SCREEN-VERY-LONG-IDENTIFIER': 'E02',
                       'COL-A': 'O01', 'ENTRY-MAIN': 'IN01', 'EXIT-PUBLIC': 'OUT01'}
    assert len(set(aliases.values())) == len(rows)
    assert {row['source_id'] for row in legend} == {row['source_id'] for row in rows}
    assert next(row['name'] for row in legend if row['display_text'] == 'E02') == '관람객 체험 화면'


@pytest.mark.parametrize('width', [1280, 1920, 3840])
def test_p2_annotation_text_has_a_readable_bounded_size(annotation_rules, width):
    assert 18 <= annotation_rules.label_text_pixels(PRESETS['labels'], width) <= 22
    assert {'site', 'derived_reference'} <= set(PRESETS['labels']['skip_kinds'])


def test_p2_dense_labels_are_omitted_instead_of_overlapping(annotation_rules):
    place = annotation_rules._place_rect
    first = place(0, 0, .5, .25, 5, 3, .05, .1, [])
    second = place(0, 0, .5, .25, 5, 3, .05, .1, [first])
    assert first is not None and second is not None and not annotation_rules._overlap(first, second, .05)
    assert place(0, 0, .5, .25, 5, 3, .05, .1, [(0, 0, 5, 3)]) is None
    assert place(0, 0, 5, 3, 5, 3, .05, .1, []) is None
    edge = place(100, 100, .5, .25, 5, 3, .05, .1, [])
    assert abs(edge[0]) + edge[2] <= 5 and abs(edge[1]) + edge[3] <= 3


def test_public_presets_endpoint_lists_presets_and_views_without_paths(studio):
    body = studio.get('/api/general/render/presets').json()
    assert [p['id'] for p in body['presets']] == list(PRESETS['presets']) and body['default'] == 'draft'
    assert [v['id'] for v in body['views']] == VIEWS
    assert 'blender_scripts' not in json.dumps(body) and ':\\' not in json.dumps(body) and ':/' not in json.dumps(body)


def test_render_without_blend_and_unknown_preset_are_refused_before_any_work(studio, monkeypatch):
    monkeypatch.setattr(blend_export, 'make_blend', lambda *a, **k: pytest.fail('Blender must not start'))
    monkeypatch.setattr(blend_export, 'make_blend_with_render', lambda *a, **k: pytest.fail('Blender must not start'))
    _, _, r = render_set(studio, include_blend=False)
    assert r.status_code == 422 and r.json()['detail']['code'] == 'RENDER_NEEDS_BLEND'
    _, _, r = render_set(studio, preset='nope')
    assert r.status_code == 422 and r.json()['detail']['code'] == 'RENDER_PRESET_UNKNOWN' and 'draft' in r.json()['detail']['available']
    _, _, r = render_set(studio, preset='../../x')
    assert r.status_code == 422  # pattern guard on the id


def test_default_request_keeps_the_existing_four_files_plus_json_and_no_render(studio, monkeypatch):
    monkeypatch.setattr(blend_export, 'make_blend', lambda *a, **k: (b'BLENDER-stub', {}, {'failed': 0, 'total': 1, 'object_count': 0, 'blender_version': 'x'}))
    url, data = generate(studio)
    manifest = make_set(studio, url, data).json()
    assert [f['kind'] for f in manifest['files']] == ['plan', 'elevation', 'section', 'blend', 'spatial_json']
    assert manifest['includes_render'] is False and manifest['render'] is None


def test_render_error_from_blender_is_reported_with_its_code(studio, monkeypatch):
    def boom(*a, **k):
        raise blend_export.RenderFailed('Blender 렌더가 실패했습니다 (종료 코드 5): test', exit_code=5)
    monkeypatch.setattr(blend_export, 'make_blend_with_render', boom)
    _, _, r = render_set(studio)
    assert r.status_code == 502 and r.json()['detail']['code'] == 'BLEND_RENDER_FAILED' and r.json()['detail']['exit_code'] == 5


# ---------------------------------------------------------------- real Blender
@blender
def test_api_makes_four_pngs_and_a_styled_blend_next_to_the_unchanged_set(studio, tmp_path):
    url, data, response = render_set(studio)
    assert response.status_code == 200, response.text
    m = response.json()
    kinds = [f['kind'] for f in m['files']]
    assert kinds == ['plan', 'elevation', 'section', 'blend', 'render_iso', 'render_top', 'render_front', 'render_entrance',
                     'blend_styled', 'spatial_json']
    assert m['same_spatial_json'] is True and m['approved'] is False and '시공용' in m['notice']
    assert m['blend_check']['failed'] == 0
    r = m['render']
    assert r['engine'] == 'BLENDER_WORKBENCH' and r['resolution'] == [1280, 720]
    assert sorted(v['id'] for v in r['views']) == sorted(VIEWS) and r['views_skipped'] == {}
    assert r['source_unchanged'] is True and r['source_objects_checked'] == m['blend_check']['object_count']
    assert r['styled_check']['failed'] == 0 and r['styled_check']['total'] >= 30  # same verifier, RIG_* ignored
    for v in r['views']:  # exposure sanity: not washed out, not black, more than flat colour
        assert v['stats']['saturated_fraction'] < 0.05 and 0.3 < v['stats']['mean_luma'] < 0.95 and v['stats']['distinct_colours'] > 500, v
    assert 'RIG_LIGHT_KEY' in r['lights'] and r['height_note'] == '%.2f m declared_unverified' % data.json()['site']['height_m']
    for row in m['files']:
        got = studio.get(row['url'])
        assert got.status_code == 200 and sha(got.content) == row['sha256'] and len(got.content) == row['bytes']
        if row['kind'].startswith('render_'):
            assert row['role'] == 'render' and row['media_type'] == 'image/png' and png_size(got.content) == (1280, 720)
            assert row['filename'].endswith('.png')
        if row['kind'] == 'blend_styled':
            assert is_blend(got.content) and row['role'] == 'model'
    # the plain .blend is still the converter's output: no RIG objects, no materials, no lights, no cameras
    plain = tmp_path / 'plain.blend'
    plain.write_bytes(studio.get(next(f['url'] for f in m['files'] if f['kind'] == 'blend')).content)
    inspect = tmp_path / 'inspect.json'
    probe = tmp_path / 'probe.py'
    probe.write_text("import bpy,json,sys\n"
                     "out={'objects':sorted(o.name for o in bpy.data.objects),'materials':len(bpy.data.materials),"
                     "'lights':len(bpy.data.lights),'cameras':len(bpy.data.cameras)}\n"
                     "json.dump(out,open(sys.argv[sys.argv.index('--')+1],'w'))\n", encoding='utf-8')
    import subprocess
    subprocess.run([blend_export.blender_path()[0], '--background', '--factory-startup', '--python-exit-code', '1', str(plain),
                    '--python', str(probe), '--', str(inspect)], check=True, capture_output=True, timeout=120)
    got = json.loads(inspect.read_text())
    assert got['materials'] == 0 and got['lights'] == 0 and got['cameras'] == 0 and not any(n.startswith('RIG_') for n in got['objects'])


@blender
def test_styled_blend_keeps_ids_coordinates_dimensions_revision_and_flat_unconfirmed_heights(studio, tmp_path):
    url, data, response = render_set(studio)
    m = response.json()
    styled = tmp_path / 'styled.blend'
    styled.write_bytes(studio.get(next(f['url'] for f in m['files'] if f['kind'] == 'blend_styled')).content)
    work = tmp_path / 'verify'
    work.mkdir()
    # Independent re-open of the *downloaded* bytes with the existing verifier (+ RIG_ ignore): ids, coords, dims, unit,
    # Revision, SHA-256 and "obstacle height not invented (flat, no src_height_m)" are all part of its checks.
    report = blend_export._verify_styled(data.content, styled, candidate_id=m['candidate_id'], sheet_id=m['sheet_id'], workdir=work)
    assert report['failed'] == 0
    names = {r['check'] for r in report['rows']}
    assert any('height unconfirmed, not invented' in n for n in names) and any('world vertex coords' in n for n in names)
    # Without the RIG_ ignore the strict verifier must refuse the same file: the rig really is extra objects, nothing hides in it.
    with pytest.raises(blend_export.BlendVerifyFailed) as err:
        blend_export.verify_blend(data.content, styled, candidate_id=m['candidate_id'], sheet_id=m['sheet_id'], workdir=work)
    assert 'object set == source ids (+ derived height ref)' in err.value.detail['failed_checks']
    assert data.json()['revision'] == m['revision']


@blender
def test_render_is_reproducible_byte_for_byte_and_never_modifies_the_source_blend(tmp_path):
    spatial = GEN01.read_bytes()
    assert hashlib.sha256(spatial).hexdigest() == '1ded397dcfe7f2fef757ea2f946b3216aec636d92d9b30aa3c5a66673c7e51ac'
    src = tmp_path / 'src.blend'
    blend_export.build_blend(spatial, src, candidate_id='GEN-01', sheet_id='DS-GEN-01-test')
    before = src.read_bytes()
    runs = []
    for i in (1, 2):
        work = tmp_path / f'run{i}'
        work.mkdir()
        job = blend_export.render_blend(src, workdir=work, stem='t', preset='draft', spatial_sha256=hashlib.sha256(spatial).hexdigest(),
                                       **blend_export.render_entrance_anchor(spatial))
        runs.append({v: row['sha256'] for v, row in job['views'].items()})
        assert job['source_unchanged'] is True and job['source_objects_checked'] == 14
        for v, row in job['views'].items():
            assert hashlib.sha256((work / 'render' / row['file']).read_bytes()).hexdigest() == row['sha256']
    assert runs[0] == runs[1] and sorted(runs[0]) == sorted(VIEWS)
    assert src.read_bytes() == before


def _layout_job(tmp_path, preset):
    spatial = GEN01.read_bytes()
    src = tmp_path / f'{preset}.blend'
    blend_export.build_blend(spatial, src, candidate_id='GEN-01', sheet_id='DS-GEN-01-layout')
    work = tmp_path / f'w-{preset}'
    work.mkdir()
    return blend_export.render_blend(src, workdir=work, stem='t', preset=preset, spatial_sha256=hashlib.sha256(spatial).hexdigest(),
                                    **blend_export.render_entrance_anchor(spatial))


@blender
@pytest.mark.parametrize('preset', ['draft', 'standard'])
def test_id_labels_and_caption_stay_readable_separate_and_inside_the_frame(tmp_path, preset):
    """Designer E4 fail (standard/EEVEE): labels white on a light floor, ghost shadows, overlapping IDs, ENT/EXIT cut at the
    frame edge, light-grey caption band under white text. Measured on the written PNGs (WCAG contrast of linear luminance)."""
    try:
        job = _layout_job(tmp_path, preset)
    except blend_export.RenderFailed as exc:
        if preset == 'standard':
            pytest.skip(f'EEVEE unavailable here: {exc}')
        raise
    assert sorted(job['views']) == sorted(VIEWS)
    for view, row in job['views'].items():
        lay = row['layout']
        shown = {k: v for k, v in lay['labels'].items() if not v.get('hidden')}
        assert len(shown) >= 8, (view, lay['labels_hidden'])
        assert lay['label_overlaps'] == 0, (preset, view)  # no two ID plates touch
        assert lay['labels_inside_frame'] is True, (preset, view)  # ENT-DXF-001 / EXIT-DXF-001 are no longer cut by the frame
        assert 18 <= lay['label_text_px'] <= 22 and lay['label_coverage_fraction'] < .12
        legend = {entry['source_id']: entry for entry in job['label_legend']}
        assert all(name in legend and row['display_text'] == legend[name]['display_text'] for name, row in lay['labels'].items())
        assert all(row.get('hidden_reason') for row in lay['labels'].values() if row.get('hidden'))
        for name, rect in shown.items():  # rectangles are inside the picture area (above the caption band) and inside the image
            x0, y0, x1, y1 = rect['rect_px']
            assert 0 <= x0 < x1 <= job['resolution'][0] and 0 <= y0 < y1 <= lay['caption']['band_px'][1], (view, name, rect)
        assert lay['label_contrast_min'] >= 7.0, (preset, view, lay['label_contrast_min'])  # dark text on a light plate, any floor
        cap = lay['caption']
        assert cap['fits_width'] is True and cap['text_size_px'] >= 26 and len(cap['lines']) == 3
        assert cap['band_median_luminance'] < 0.05 and cap['contrast'] >= 4.5, (preset, view, cap)  # dark band, light text (WCAG AA)
        assert row['stats']['saturated_fraction'] < 0.05
    # the unconfirmed-height statement survives on the dark band, on every view
    assert all('declared_unverified' in ' '.join(r['layout']['caption']['lines']) and '평면' in ' '.join(r['layout']['caption']['lines'])
               for r in job['views'].values())
    # entrance view: objects behind the camera get no label instead of a clipped one, and the report says which
    assert 'ENT-DXF-001' in job['views']['entrance']['layout']['labels_hidden']
    # Z02 is just outside the camera frame: a short edge callout must survive both render resolutions.
    assert not job['views']['entrance']['layout']['labels']['Z02']['hidden']


@blender
def test_annotation_objects_cast_no_shadow_in_the_styled_blend(tmp_path):
    """Ghost text on the floor came from label shadows: every RIG label/leader/plate/caption object must have shadows off."""
    job = _layout_job(tmp_path, 'draft')
    styled = Path(job['styled_blend'])
    probe, out = tmp_path / 'probe.py', tmp_path / 'probe.json'
    probe.write_text("import bpy,json,sys\n"
                     "rows=[(o.name,bool(getattr(o,'visible_shadow',False))) for o in bpy.data.objects if o.name.startswith('RIG_LABEL_') or o.name.startswith('RIG_CAPTION')]\n"
                     "json.dump(rows,open(sys.argv[sys.argv.index('--')+1],'w'))\n", encoding='utf-8')
    import subprocess
    subprocess.run([blend_export.blender_path()[0], '--background', '--factory-startup', '--python-exit-code', '1', str(styled),
                    '--python', str(probe), '--', str(out)], check=True, capture_output=True, timeout=120)
    rows = json.loads(out.read_text())
    assert len(rows) >= 10 and not [n for n, shadow in rows if shadow]


@blender
def test_p2_entrance_label_does_not_identify_an_occluded_asset_as_the_foreground_box(tmp_path):
    """An aligned small rear box is completely hidden by a larger foreground box; its label must not draw through it."""
    import math
    doc = json.loads(GEN01.read_bytes())
    entrance = doc['site']['entrances'][0]['point']
    boundary = doc['site']['boundary']
    center = [sum(p[i] for p in boundary) / len(boundary) for i in (0, 1)]
    delta = [center[i] - entrance[i] for i in (0, 1)]
    length = math.hypot(*delta)
    direction = [v / length for v in delta]
    for asset_id, distance, dimensions in [('PLC-SCREEN', 4, [3, 3, 4]), ('PLC-ROBOT', 8, [1, 1, 1])]:
        asset = next(a for a in doc['assets'] if a['id'] == asset_id)
        asset['position'] = [entrance[i] + direction[i] * distance for i in (0, 1)] + [0]
        asset['dimensions_m'], asset['rotation_deg'] = dimensions, 0
    raw = json.dumps(doc, ensure_ascii=False, indent=2).encode()
    src = tmp_path / 'occlusion.blend'
    blend_export.build_blend(raw, src, candidate_id='GEN-01', sheet_id='DS-OCCLUSION')
    job = blend_export.render_blend(src, workdir=tmp_path, stem='occlusion', preset='draft', views=['entrance'],
                                   spatial_sha256=hashlib.sha256(raw).hexdigest(), **blend_export.render_entrance_anchor(raw))
    labels = job['views']['entrance']['layout']['labels']
    assert not labels['PLC-SCREEN']['hidden']
    assert labels['PLC-SCREEN']['anchor_visibility'] == 'raycast_visible_source'
    rear = labels['PLC-ROBOT']
    assert rear['hidden'] and rear['hidden_reason'] == 'occluded_by_source'
    assert 'PLC-SCREEN' in rear['occluded_by']
    assert any(r['source_id'] == 'PLC-ROBOT' for r in job['label_legend'])
    assert job['source_unchanged'] is True


@blender
def test_entrance_view_is_skipped_not_invented_when_the_document_has_no_entrance(tmp_path):
    doc = json.loads(GEN01.read_text(encoding='utf-8'))
    doc['site']['entrances'] = []
    raw = json.dumps(doc, ensure_ascii=False, indent=2).encode('utf-8')
    src = tmp_path / 'noent.blend'
    blend_export.build_blend(raw, src, candidate_id='GEN-01', sheet_id='DS-GEN-01-noent')
    job = blend_export.render_blend(src, workdir=tmp_path, stem='t', preset='draft', spatial_sha256=hashlib.sha256(raw).hexdigest())
    assert sorted(job['views']) == ['front', 'iso', 'top'] and 'entrance' in job['views_skipped']
    assert 'no entrance' in job['views_skipped']['entrance']


@blender
def test_unknown_preset_and_non_blend_input_fail_closed(tmp_path):
    spatial = GEN01.read_bytes()
    src = tmp_path / 'src.blend'
    blend_export.build_blend(spatial, src, candidate_id='GEN-01', sheet_id='S')
    with pytest.raises(blend_export.RenderPresetUnknown):
        blend_export.render_blend(src, workdir=tmp_path, stem='t', preset='nope', spatial_sha256='0' * 64)
    with pytest.raises(blend_export.RenderFailed) as err:
        blend_export.render_blend(src, workdir=tmp_path, stem='t', preset='draft', spatial_sha256='0' * 64, views=['bogus'])
    assert 'unknown views' in err.value.detail['message']


@blender
def test_eevee_standard_preset_renders_when_a_gpu_context_exists(studio):
    url, data, response = render_set(studio, preset='standard')
    if response.status_code != 200:
        pytest.skip(f'EEVEE unavailable here: {response.text[:200]}')
    r = response.json()['render']
    assert r['engine'] == 'BLENDER_EEVEE' and r['resolution'] == [1920, 1080] and r['source_unchanged'] is True
    for v in r['views']:  # the first EEVEE rig was 53% blown-out white; keep it from coming back
        assert v['stats']['saturated_fraction'] < 0.05 and 0.3 < v['stats']['mean_luma'] < 0.95 and v['stats']['distinct_colours'] > 500, v
    png = studio.get(next(f['url'] for f in response.json()['files'] if f['kind'] == 'render_iso')).content
    assert png_size(png) == (1920, 1080)
