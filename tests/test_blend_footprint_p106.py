"""Do not confuse float32 corner ordering with changed geometry; preserve failures."""
import hashlib
import json
import math
import subprocess
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

import blend_export
from blender_scripts.footprint_check import compare_corners

EPS = 1e-5
ROOT = Path(__file__).resolve().parents[1]
EXPECTED = [[4.7, 23.5], [4.7, 26.5], [6.3, 23.5], [6.3, 26.5]]
# Measured in Blender 5.2.5 from the frozen CES AI-EXPLAINER source.
ACTUAL = [[4.699999809, 26.5], [4.700000286, 23.5],
          [6.299999714, 26.5], [6.300000191, 23.5]]


def test_actual_ninety_degree_failure_is_order_only():
    old_error = max(abs(a[k] - b[k]) for a, b in zip(sorted(ACTUAL), sorted(EXPECTED)) for k in (0, 1))
    assert old_error == 3
    result = compare_corners(ACTUAL, EXPECTED, EPS)
    assert result['ok'] and result['reason'] == 'matched'
    assert result['max_error_m'] == pytest.approx(2.86e-7, abs=1e-12)
    assert len({tuple(point) for point in result['matched_corners']}) == 4


@pytest.mark.parametrize('angle', [45, 90])
def test_rotation_and_vertex_order_do_not_change_axis_tolerance(angle):
    radians = math.radians(angle)
    expected = [[5.5 + x * math.cos(radians) - y * math.sin(radians),
                 25 + x * math.sin(radians) + y * math.cos(radians)]
                for x in (-1.5, 1.5) for y in (-.8, .8)]
    actual = [[x + EPS / 4, y - EPS / 4] for x, y in reversed(expected)]
    assert compare_corners(actual, expected, EPS)['ok']


@pytest.mark.parametrize('factor,accepted', [(1, True), (2, False)])
def test_real_coordinate_error_keeps_the_existing_epsilon(factor, accepted):
    expected = [[0, 0], [0, 2], [2, 0], [2, 2]]
    actual = deepcopy(expected)
    actual[0][0] = EPS * factor
    result = compare_corners(actual, expected, EPS)
    assert result['ok'] is accepted
    assert result['max_error_m'] == EPS * factor


@pytest.mark.parametrize('actual', [ACTUAL[:3], ACTUAL + [[5, 24]], [ACTUAL[0]] * 4])
def test_missing_extra_or_duplicate_corners_are_not_matches(actual):
    result = compare_corners(actual, EXPECTED, EPS)
    assert result['ok'] is False
    assert result['max_error_m'] is None


def test_nearest_point_reuse_cannot_hide_an_unmatched_corner():
    actual = [[4.7 + i * EPS / 10, 23.5] for i in range(4)]
    result = compare_corners(actual, EXPECTED, EPS)
    assert not result['ok'] and result['max_error_m'] > 1


@pytest.mark.parametrize('value', [float('nan'), float('inf')])
@pytest.mark.parametrize('side', ['actual', 'expected'])
def test_nonfinite_or_invalid_coordinates_fail_with_json_safe_details(value, side):
    actual, expected = deepcopy(ACTUAL), deepcopy(EXPECTED)
    (actual if side == 'actual' else expected)[0][0] = value
    result = compare_corners(actual, expected, EPS)
    assert not result['ok'] and result['max_error_m'] is None
    assert result['reason'] == 'non_finite_or_invalid_coordinate'
    json.dumps(result, allow_nan=False)


def failed_report():
    comparison = compare_corners([[x + .01, y] for x, y in ACTUAL], EXPECTED, EPS)
    rows = [{'check': f'DISPLAY-{i} footprint', 'detail': 'actual vs expected',
             'object_id': f'DISPLAY-{i}', **comparison} for i in range(10)]
    return {'blender_version': '5.2.5 LTS', 'blend_sha256': 'b' * 64,
            'data_json_sha256': 'a' * 64, 'total': len(rows), 'failed': len(rows),
            'rows': rows, 'editability': 'not_run_source_mismatch'}


@pytest.mark.parametrize('name,stage', [('verify_blend', 'plain_verify'), ('_verify_styled', 'styled_verify')])
def test_plain_and_styled_errors_preserve_all_failed_rows_and_identity(monkeypatch, tmp_path, name, stage):
    report = failed_report()
    monkeypatch.setattr(blend_export, '_blender_or_raise', lambda: 'mock-blender')

    def run(argv, what):
        assert ('--ignore-prefix' in argv) is (name == '_verify_styled')
        Path(argv[argv.index('--report') + 1]).write_text(json.dumps(report), encoding='utf-8')
        return SimpleNamespace(returncode=1, stdout='VERIFY failed=10', stderr='')

    monkeypatch.setattr(blend_export, '_run', run)
    with pytest.raises(blend_export.BlendVerifyFailed) as failure:
        getattr(blend_export, name)(b'{}', tmp_path / 'test.blend', candidate_id='GEN-01', sheet_id='S', workdir=tmp_path)
    detail = failure.value.detail
    assert detail['code'] == 'BLEND_VERIFY_FAILED' and detail['stage'] == stage
    assert detail['exit_code'] == 1 and detail['failed_rows'] == report['rows']
    assert len(detail['failed_checks']) == 8 and len(detail['failed_rows']) == 10
    for key in ('total', 'failed', 'blender_version', 'blend_sha256', 'data_json_sha256', 'editability'):
        assert detail[key] == report[key]
    json.dumps(detail, allow_nan=False)


@pytest.mark.parametrize('name,stage', [('verify_blend', 'plain_verify'), ('_verify_styled', 'styled_verify')])
@pytest.mark.parametrize('output', [None, '{broken',
    '{"rows": [{"check": "x", "ok": false}], "total": 1, "failed": 0}'])
def test_missing_or_broken_report_does_not_reuse_previous_report(monkeypatch, tmp_path, name, stage, output):
    path = tmp_path / 'verify-report.json'
    path.write_text(json.dumps(failed_report()), encoding='utf-8')
    monkeypatch.setattr(blend_export, '_blender_or_raise', lambda: 'mock-blender')

    def run(argv, what):
        assert not path.exists()
        if output is not None:
            path.write_text(output, encoding='utf-8')
        return SimpleNamespace(returncode=7, stdout='', stderr='interrupted')

    monkeypatch.setattr(blend_export, '_run', run)
    with pytest.raises(blend_export.BlendVerifyFailed) as failure:
        getattr(blend_export, name)(b'{}', tmp_path / 'test.blend', candidate_id='GEN-01', sheet_id='S', workdir=tmp_path)
    assert failure.value.detail['stage'] == stage
    assert failure.value.detail['exit_code'] == 7
    assert failure.value.detail['stderr_tail'] == 'interrupted'


def test_empty_success_report_cannot_pass_without_running_checks(tmp_path):
    path = tmp_path / 'verify-report.json'
    path.write_text('{"rows": [], "total": 0, "failed": 0}', encoding='utf-8')
    done = SimpleNamespace(returncode=0, stdout='', stderr='')
    with pytest.raises(blend_export.BlendVerifyFailed):
        blend_export._read_verify_report(path, done, stage='plain_verify', label='test')


blender = pytest.mark.skipif(not blend_export.blender_status()['available'], reason='pinned Blender not installed')


@pytest.fixture(scope='module')
def real_blend(tmp_path_factory):
    work = tmp_path_factory.mktemp('p106-blend')
    source = (ROOT / 'tests/fixtures/pjt-011/GEN-01-R1-data.json').read_bytes()
    blend = work / 'original.blend'
    blend_export.build_blend(source, blend, candidate_id='GEN-01', sheet_id='P106-REGRESSION')
    report = blend_export.verify_blend(source, blend, candidate_id='GEN-01', sheet_id='P106-REGRESSION', workdir=work)
    assert report['failed'] == 0 and report['editability'] == 'checked'
    return source, blend, hashlib.sha256(blend.read_bytes()).hexdigest()


@blender
@pytest.mark.parametrize('mutation,check', [('position', 'world footprint corners'), ('missing', ' exists'),
    ('vertex_count', 'mesh vertex count == 8'), ('nonfinite', 'finite world vertex coords')])
def test_real_blender_tamper_is_rejected_with_structured_details(real_blend, tmp_path, mutation, check):
    source, original, original_sha = real_blend
    identifier = json.loads(source)['assets'][0]['id']
    modified = tmp_path / (mutation + '.blend')
    script = tmp_path / 'mutate.py'
    operations = {
        'position': 'obj.location.x += 0.01',
        'missing': 'bpy.data.objects.remove(obj, do_unlink=True)',
        'vertex_count': ('mesh = bmesh.new()\nmesh.from_mesh(obj.data)\nmesh.verts.ensure_lookup_table()\n'
                         'bmesh.ops.delete(mesh, geom=[mesh.verts[0]], context="VERTS")\n'
                         'mesh.to_mesh(obj.data)\nmesh.free()'),
        'nonfinite': 'obj.data.vertices[0].co.x = float("nan")',
    }
    script.write_text('import bpy, bmesh\nobj = bpy.data.objects[' + repr(identifier) + ']\n'
                      + operations[mutation] + '\nbpy.context.view_layer.update()\n'
                      + 'bpy.ops.wm.save_as_mainfile(filepath=' + repr(str(modified)) + ')\n', encoding='utf-8')
    done = subprocess.run([blend_export.blender_path()[0], '--background', '--factory-startup',
        '--python-exit-code', '1', str(original), '--python', str(script)],
        capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    assert done.returncode == 0 and modified.is_file(), done.stdout + done.stderr
    with pytest.raises(blend_export.BlendVerifyFailed) as failure:
        blend_export.verify_blend(source, modified, candidate_id='GEN-01', sheet_id='P106-REGRESSION', workdir=tmp_path)
    detail = failure.value.detail
    assert detail['stage'] == 'plain_verify' and detail['exit_code'] != 0
    assert detail['data_json_sha256'] == hashlib.sha256(source).hexdigest()
    assert detail['blend_sha256'] == hashlib.sha256(modified.read_bytes()).hexdigest()
    assert detail['blender_version'].startswith('5.2.5')
    assert detail['editability'] == 'not_run_source_mismatch'
    assert any(check in row['check'] and row.get('object_id') == identifier for row in detail['failed_rows'])
    if mutation == 'position':
        row = next(row for row in detail['failed_rows'] if 'world footprint corners' in row['check'])
        assert row['max_error_m'] > row['tolerance_m'] == EPS
        assert len(row['actual_corners']) == len(row['matched_corners']) == 4
    json.dumps(detail, allow_nan=False)
    assert hashlib.sha256(original.read_bytes()).hexdigest() == original_sha
