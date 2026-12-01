"""Spatial JSON -> editable .blend through a pinned local Blender (background process, no add-ons).

Host side only (no ``bpy``). The conversion rules live, unchanged, in ``blender_scripts/spatial_to_blend.py``:
metres as-is, one object per source entity (name == source id), ID / Revision / SHA-256 provenance as custom
properties, and no invented heights. The plain .blend has no materials, lights, cameras or render settings; the
optional styled/render set (``make_blend_with_render``: presets in ``blender_scripts/render_presets.json``) is built
from a read-only copy of it by ``render_job.py`` and adds only ``RIG_*`` objects and materials.

Blender path: ``EXHIBIT_OS_BLENDER`` if set, otherwise the pinned 5.2.5 install. Missing or failing Blender raises
a typed error that carries a code/message the API and UI show as-is; nothing is installed or downloaded here.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from route_selection import route_usage

DEFAULT_BLENDER = ('C:/Users/JB/AppData/Local/Programs/Blender Foundation/'
                   'blender-5.2.5-windows-x64/blender.exe')
ENV_BLENDER = 'EXHIBIT_OS_BLENDER'
ENV_TIMEOUT = 'EXHIBIT_OS_BLENDER_TIMEOUT_S'
SCRIPTS = Path(__file__).resolve().parent / 'blender_scripts'
BUILD_JOB = SCRIPTS / 'build_blend_job.py'
VERIFY_JOB = SCRIPTS / 'verify_blend.py'
REJECTED_EXIT = 3


class BlendExportError(Exception):
    status = 500
    code = 'BLEND_EXPORT'

    def __init__(self, message, **detail):
        super().__init__(message)
        self.detail = {'code': self.code, 'message': message, **detail}


class BlenderUnavailable(BlendExportError):
    status = 503
    code = 'BLENDER_UNAVAILABLE'


class SpatialRejected(BlendExportError):
    status = 422
    code = 'BLEND_INPUT_REJECTED'


class BlendBuildFailed(BlendExportError):
    status = 502
    code = 'BLEND_BUILD_FAILED'


class BlendVerifyFailed(BlendExportError):
    status = 502
    code = 'BLEND_VERIFY_FAILED'


def blender_path():
    """(path, source) — environment override first, pinned default otherwise."""
    override = os.environ.get(ENV_BLENDER, '').strip()
    return (override, 'env:' + ENV_BLENDER) if override else (DEFAULT_BLENDER, 'default')


def blender_status():
    path, source = blender_path()
    available = Path(path).is_file()
    status = {'available': available, 'path': path, 'source': source}
    if not available:
        status['message'] = (f'Blender 실행 파일을 찾을 수 없습니다: {path}. 고정 경로의 Blender 5.2.5를 설치하거나 '
                             f'{ENV_BLENDER} 환경변수로 blender.exe 경로를 지정하세요. BLEND 없이 도면 3종(SVG)만 만들려면 include_blend=false로 요청하세요.')
    return status


def _blender_or_raise():
    status = blender_status()
    if not status['available']:
        raise BlenderUnavailable(status['message'], blender_path=status['path'], path_source=status['source'])
    return status['path']


def _timeout():
    try:
        return max(5.0, float(os.environ.get(ENV_TIMEOUT, '120')))
    except ValueError:
        return 120.0


def _run(argv, what):
    try:
        return subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=_timeout(), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as exc:
        raise BlendBuildFailed(f'Blender {what} 시간이 {int(_timeout())}초를 넘어 중단했습니다.',
                               stage=what) from exc
    except OSError as exc:
        raise BlenderUnavailable(f'Blender를 실행할 수 없습니다: {exc.__class__.__name__}: {exc}',
                                 blender_path=argv[0]) from exc


def _tail(text, limit=1200):
    text = (text or '').strip()
    return text[-limit:]


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_blend(spatial_json: bytes, out_blend, *, candidate_id, sheet_id):
    """Write ``spatial_json`` (exact bytes: their SHA-256 is stamped into the scene) and build ``out_blend``.

    Returns the converter summary. Raises SpatialRejected when the converter refuses the document (unit /
    schema / id rules), BlenderUnavailable when Blender is missing, BlendBuildFailed on any other failure.
    """
    blender = _blender_or_raise()
    out_blend = Path(out_blend)
    json_path = out_blend.with_suffix('.spatial.json')
    json_path.write_bytes(spatial_json)
    argv = [blender, '--background', '--factory-startup', '--python-exit-code', '1',
            '--python', str(BUILD_JOB), '--',
            '--json', str(json_path), '--out', str(out_blend),
            '--candidate-id', candidate_id, '--sheet-id', sheet_id]
    done = _run(argv, 'BLEND 생성')
    if done.returncode == REJECTED_EXIT:
        line = next((x for x in done.stdout.splitlines() if x.startswith('BLEND_REJECTED ')), '')
        try:
            reason = json.loads(line.split(' ', 1)[1])
        except (IndexError, ValueError):
            reason = {'type': 'SpatialError', 'message': _tail(done.stdout)}
        raise SpatialRejected('BLEND 변환이 입력을 거부했습니다: ' + reason['message'], reason_type=reason['type'])
    line = next((x for x in done.stdout.splitlines() if x.startswith('BLEND_RESULT ')), '')
    if done.returncode != 0 or not line or not out_blend.is_file():
        raise BlendBuildFailed(f'Blender가 BLEND 파일을 만들지 못했습니다 (종료 코드 {done.returncode}).',
                               exit_code=done.returncode, stdout_tail=_tail(done.stdout), stderr_tail=_tail(done.stderr))
    return json.loads(line.split(' ', 1)[1])


def _read_verify_report(report_path, done, *, stage, label):
    process = {'stage': stage, 'exit_code': done.returncode,
               'stdout_tail': _tail(done.stdout), 'stderr_tail': _tail(done.stderr)}
    if not report_path.is_file():
        raise BlendVerifyFailed(f'{label}이 보고서를 만들지 못했습니다 (종료 코드 {done.returncode}).', **process)
    try:
        report = json.loads(report_path.read_text(encoding='utf-8'))
        if (not isinstance(report, dict) or not isinstance(report.get('rows'), list)
                or type(report.get('failed')) is not int or type(report.get('total')) is not int
                or any(not isinstance(row, dict) or not isinstance(row.get('check'), str)
                       or type(row.get('ok')) is not bool for row in report['rows'])):
            raise ValueError('Invalid verification report structure')
        if (report['total'] < 1 or report['total'] != len(report['rows'])
                or report['failed'] != sum(not row['ok'] for row in report['rows'])):
            raise ValueError('Verification report counts do not match rows')
    except (ValueError, OSError) as exc:
        raise BlendVerifyFailed(f'{label} 보고서를 읽을 수 없습니다.', **process) from exc
    failed_rows = [row for row in report['rows'] if not row['ok']]
    if done.returncode != 0 or report['failed'] or failed_rows:
        message = (f'{label}에서 {len(failed_rows)}건이 일치하지 않습니다.' if failed_rows else
                   f'{label} 프로세스가 정상 종료되지 않았습니다 (종료 코드 {done.returncode}).')
        raise BlendVerifyFailed(message,
            **process, failed_checks=[row['check'] for row in failed_rows][:8], failed_rows=failed_rows,
            total=report['total'], failed=report['failed'],
            data_json_sha256=report.get('data_json_sha256'), blend_sha256=report.get('blend_sha256'),
            blender_version=report.get('blender_version'), editability=report.get('editability'))
    return report


def verify_blend(spatial_json: bytes, blend, *, candidate_id, sheet_id, workdir):
    """Re-open ``blend`` in a NEW Blender process and compare it with the Spatial JSON (ID, coordinates,
    dimensions, unit, Revision, SHA-256, unconfirmed heights). Returns the report; raises BlendVerifyFailed."""
    blender = _blender_or_raise()
    workdir = Path(workdir)
    json_path = workdir / 'verify.spatial.json'
    report_path = workdir / 'verify-report.json'
    json_path.write_bytes(spatial_json)
    report_path.unlink(missing_ok=True)
    argv = [blender, '--background', '--factory-startup', '--python-exit-code', '1', str(blend),
            '--python', str(VERIFY_JOB), '--',
            '--json', str(json_path), '--candidate-id', candidate_id, '--sheet-id', sheet_id,
            '--report', str(report_path)]
    done = _run(argv, 'BLEND 재오픈 검증')
    return _read_verify_report(report_path, done, stage='plain_verify', label='BLEND 재오픈 검증')


def _check_summary(report, summary):
    return {'blender_version': report['blender_version'], 'total': report['total'], 'failed': report['failed'],
            'blend_sha256_on_disk': report['blend_sha256'], 'object_count': len(summary['objects']),
            'object_ids': summary['objects']}


def make_blend(spatial_json: bytes, *, candidate_id, sheet_id, stem):
    """Build + re-open verify inside a temporary directory; return (blend bytes, converter summary, check summary)."""
    with tempfile.TemporaryDirectory(prefix='exhibit-os-blend-') as tmp:
        out = Path(tmp) / (stem + '.blend')
        summary = build_blend(spatial_json, out, candidate_id=candidate_id, sheet_id=sheet_id)
        report = verify_blend(spatial_json, out, candidate_id=candidate_id, sheet_id=sheet_id, workdir=tmp)
        data = out.read_bytes()
    return data, summary, _check_summary(report, summary)


# ---------------------------------------------------------------------------------------------------------------
# Materials / lights / cameras / render automation (PJT-011 E4). Presets are data: blender_scripts/render_presets.json.
# ---------------------------------------------------------------------------------------------------------------
RENDER_JOB = SCRIPTS / 'render_job.py'
RENDER_PRESETS = SCRIPTS / 'render_presets.json'
ENV_RENDER_TMP = 'EXHIBIT_OS_RENDER_TMP'
ENV_RENDER_TIMEOUT = 'EXHIBIT_OS_RENDER_TIMEOUT_S'


class RenderPresetUnknown(BlendExportError):
    status = 422
    code = 'RENDER_PRESET_UNKNOWN'


class RenderFailed(BlendExportError):
    status = 502
    code = 'BLEND_RENDER_FAILED'


def load_render_presets():
    return json.loads(RENDER_PRESETS.read_text(encoding='utf-8'))


def render_presets_public():
    """What the UI/API may show: ids, labels, engine, resolution, samples; no filesystem paths."""
    data = load_render_presets()
    rows = [{'id': k, 'label': v['label'], 'engine': v['engine'], 'resolution': v['resolution'], 'note': v.get('note', ''),
             'default': k == data['default_preset']} for k, v in data['presets'].items()]
    return {'presets': rows, 'default': data['default_preset'],
            'views': [{'id': k, 'label': v['label']} for k, v in data['cameras'].items()]}


def render_tmp_root():
    """Optional scratch root for Blender work files (``EXHIBIT_OS_RENDER_TMP``, e.g. the D: scratch/Render folder from the
    storage policy). Unset -> the system temp dir. Final files are returned in memory and never written here for good."""
    root = os.environ.get(ENV_RENDER_TMP, '').strip()
    if not root:
        return None
    Path(root).mkdir(parents=True, exist_ok=True)
    return root


def _render_timeout():
    try:
        return max(30.0, float(os.environ.get(ENV_RENDER_TIMEOUT, '300')))
    except ValueError:
        return 300.0


def render_entrance_anchor(spatial_json):
    """Camera anchor from the connected, identified pair in these exact source bytes."""
    usage = route_usage(json.loads(spatial_json))
    if usage['status'] != 'computed_pair':
        return {}
    return {'entrance_id': usage['route_selection']['entrance_id'], 'entrance_basis': usage['source']}


def render_blend(source_blend, *, workdir, stem, preset, spatial_sha256, views=None, save_styled=True,
                 entrance_id=None, entrance_basis=None):
    """Run ``render_job.py`` on ``source_blend`` (read only) in a fresh Blender: materials, lights, cameras, PNGs.

    Reproducible command: ``blender --background --factory-startup --python-exit-code 1 SOURCE.blend --python
    render_job.py -- --presets render_presets.json --preset NAME --out-dir DIR --stem STEM --report R.json ...``.
    ``entrance_id`` / ``entrance_basis`` must come from :func:`render_entrance_anchor`.
    Without a confirmed pair the entrance view is skipped; other views still render.
    Returns the job report (dict). Raises RenderPresetUnknown / RenderFailed.
    """
    if preset not in load_render_presets()['presets']:
        raise RenderPresetUnknown(f'알 수 없는 렌더 프리셋입니다: {preset}', preset=preset,
                                  available=sorted(load_render_presets()['presets']))
    blender = _blender_or_raise()
    workdir = Path(workdir)
    out_dir = workdir / 'render'
    report_path = workdir / 'render-report.json'
    argv = [blender, '--background', '--factory-startup', '--python-exit-code', '1', str(source_blend),
            '--python', str(RENDER_JOB), '--',
            '--presets', str(RENDER_PRESETS), '--preset', preset, '--out-dir', str(out_dir), '--stem', stem,
            '--report', str(report_path), '--sha256', spatial_sha256]
    if views:
        argv += ['--views', ','.join(views)]
    if entrance_id is not None:
        argv += ['--entrance-id', entrance_id, '--entrance-basis', entrance_basis or 'unknown']
    if save_styled:
        argv += ['--save-styled', str(workdir / (stem + '_styled.blend'))]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=_render_timeout(), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as exc:
        raise RenderFailed(f'Blender 렌더가 {int(_render_timeout())}초를 넘어 중단했습니다.', stage='render') from exc
    except OSError as exc:
        raise BlenderUnavailable(f'Blender를 실행할 수 없습니다: {exc.__class__.__name__}: {exc}', blender_path=blender) from exc
    if done.returncode != 0 or not report_path.is_file():
        line = next((x for x in done.stdout.splitlines() if x.startswith('RENDER_FAILED ')), '')
        try:
            reason = json.loads(line.split(' ', 1)[1])['message']
        except (IndexError, ValueError, KeyError):
            reason = _tail(done.stdout)
        raise RenderFailed(f'Blender 렌더가 실패했습니다 (종료 코드 {done.returncode}): {reason}',
                           exit_code=done.returncode, stdout_tail=_tail(done.stdout), stderr_tail=_tail(done.stderr))
    return json.loads(report_path.read_text(encoding='utf-8'))


def make_blend_with_render(spatial_json: bytes, *, candidate_id, sheet_id, stem, preset, views=None):
    """Same as :func:`make_blend` (unchanged BLEND + re-open check) plus the styled render set.

    Returns ``(blend bytes, converter summary, check summary, render)`` where ``render`` carries the PNGs
    (``view -> bytes``), the styled BLEND bytes, the render report and the re-open check of the styled copy
    (``verify_blend.py --ignore-prefix RIG_``: every source id/coordinate/dimension/Revision/SHA is compared again).
    """
    with tempfile.TemporaryDirectory(prefix='exhibit-os-render-', dir=render_tmp_root()) as tmp:
        tmp = Path(tmp)
        out = tmp / (stem + '.blend')
        summary = build_blend(spatial_json, out, candidate_id=candidate_id, sheet_id=sheet_id)
        report = verify_blend(spatial_json, out, candidate_id=candidate_id, sheet_id=sheet_id, workdir=tmp)
        data = out.read_bytes()
        spatial_sha = hashlib.sha256(spatial_json).hexdigest()
        job = render_blend(out, workdir=tmp, stem=stem, preset=preset, spatial_sha256=spatial_sha, views=views,
                           **render_entrance_anchor(spatial_json))
        if out.read_bytes() != data:  # the source .blend must be byte-identical after the job (it is only ever read)
            raise RenderFailed('렌더 작업이 원본 BLEND를 변경했습니다. 결과를 폐기합니다.', stage='source-immutability')
        styled = tmp / (stem + '_styled.blend')
        styled_dir = tmp / 'styled-verify'
        styled_dir.mkdir()
        styled_report = _verify_styled(spatial_json, styled, candidate_id=candidate_id, sheet_id=sheet_id, workdir=styled_dir)
        pngs = {v: (tmp / 'render' / row['file']).read_bytes() for v, row in job['views'].items()}
        styled_bytes = styled.read_bytes()
    render = {'pngs': pngs, 'styled_blend': styled_bytes, 'job': job,
              'styled_check': {'total': styled_report['total'], 'failed': styled_report['failed'],
                               'blender_version': styled_report['blender_version']}}
    return data, summary, _check_summary(report, summary), render


def _verify_styled(spatial_json, styled, *, candidate_id, sheet_id, workdir):
    blender = _blender_or_raise()
    json_path = Path(workdir) / 'verify.spatial.json'
    report_path = Path(workdir) / 'verify-report.json'
    json_path.write_bytes(spatial_json)
    report_path.unlink(missing_ok=True)
    argv = [blender, '--background', '--factory-startup', '--python-exit-code', '1', str(styled),
            '--python', str(VERIFY_JOB), '--',
            '--json', str(json_path), '--candidate-id', candidate_id, '--sheet-id', sheet_id,
            '--report', str(report_path), '--ignore-prefix', 'RIG_']
    done = _run(argv, '스타일 BLEND 재오픈 검증')
    return _read_verify_report(report_path, done, stage='styled_verify', label='스타일 BLEND 재오픈 검증')
