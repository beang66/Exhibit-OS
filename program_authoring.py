"""Pure planning input checks; drafts are never geometry, approval or provider results."""
from __future__ import annotations

import copy
import hashlib
import json
import math

from ai_engine import BRIEF_FIELDS, normalize_brief, offline_planning_concepts
from planning_evidence import normalize_references
from visitor_scope import visitor_zone_sequence, validate_concept_scope, zone_role


class AuthoringError(ValueError):
    def __init__(self, code, message, issues=None):
        super().__init__(message)
        self.code, self.issues = code, issues or []

    def as_dict(self):
        return {'code': self.code, 'message': str(self), 'issues': self.issues}


def _fail(path, code, message, entity=None):
    issue = {'path': path, 'code': code, 'message': message}
    if entity is not None:
        issue['entity'] = entity
    raise AuthoringError(code, message, [issue])


def _number(value, path, minimum=None, maximum=None):
    try:
        finite = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        _fail(path, 'NUMBER_REQUIRED', '완성된 유한 숫자를 입력해 주세요.')
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        _fail(path, 'NUMBER_RANGE', '입력값이 허용 범위를 벗어났습니다.')
    return value


def _text(value, path, cap, required=False):
    if not isinstance(value, str) or len(value) > cap or required and not value.strip():
        _fail(path, 'TEXT_REQUIRED', f'텍스트를 확인해 주세요. 최대 {cap}자입니다.')
    return value


def _zones(program, require_any=False):
    zones = program.get('zones', [])
    if not isinstance(zones, list) or len(zones) > 25 or require_any and not zones:
        _fail('/zones', 'ZONE_COUNT', '컨셉을 작성하려면 경험 존을 입력해 주세요. 최대 25개입니다.')
    seen = set()
    for i, zone in enumerate(zones):
        path = f'/zones/{i}'
        if not isinstance(zone, dict):
            _fail(path, 'ZONE_INPUT', '존은 객체여야 합니다.')
        key = _text(zone.get('id'), path + '/id', 60, True)
        if key in seen:
            _fail(path + '/id', 'ZONE_IDS', '존 ID가 중복되었습니다.', key)
        seen.add(key)
        try:
            zone_role(zone)
        except ValueError as exc:
            _fail(path + '/role', 'ZONE_ROLE_INPUT', str(exc), key)
    return zones


def _references(program, zones):
    raw = program.get('references')
    if isinstance(raw, list):
        for i, item in enumerate(raw):
            if isinstance(item, dict) and item.get('zone_id') and item['zone_id'] not in zones:
                _fail(f'/references/{i}/zone_id', 'REFERENCE_ZONE', '레퍼런스가 참조하는 존을 찾을 수 없습니다.', item.get('id'))
    try:
        return normalize_references(raw, zones)
    except ValueError as exc:
        _fail('/references', 'REFERENCES', str(exc))


def planning_context(program):
    if not isinstance(program, dict):
        _fail('', 'INVALID_PROGRAM', '기획 입력은 객체여야 합니다.')
    try:
        brief = normalize_brief(program.get('brief', {}), {})
    except ValueError as exc:
        _fail('/brief', 'BRIEF', str(exc))
    zones = _zones(program, require_any=True)
    normalized = []
    for i, zone in enumerate(zones):
        item = {'id': zone['id'], 'role': zone_role(zone)}
        for field in ('name', 'message', 'code'):
            item[field] = _text(zone.get(field, ''), f'/zones/{i}/{field}', 1400)
        target = zone.get('target_area_m2')
        item['target_area_m2'] = None if target is None else float(_number(target, f'/zones/{i}/target_area_m2', 0, 10000))
        normalized.append(item)
    try:
        scope = visitor_zone_sequence(zones, program.get('visitor_sequence'))
    except ValueError as exc:
        _fail('/visitor_sequence', 'VISITOR_SEQUENCE', str(exc))
    refs = _references(program, {zone['id'] for zone in zones})
    context = {'brief': brief, 'zones': normalized,
               'visitor_sequence': copy.deepcopy(program.get('visitor_sequence')),
               'visitor_zone_ids': scope, 'references': refs}
    # Geometry, assets, constraints and derived drafts do not change the text brief.
    encoded = json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return context, hashlib.sha256(encoded.encode('utf-8')).hexdigest()


def validate_options(options, context):
    if not isinstance(options, list) or not 1 <= len(options) <= 12:
        _fail('/concept_drafts/options', 'CONCEPT_OPTIONS', '컨셉 초안은 1~12개여야 합니다.')
    output, seen = [], set()
    text_fields = {'id': 60, 'title': 160, 'tagline': 300, 'spatial_thesis': 4000,
                   'production_caveat': 2000, 'impact_hypothesis': 2000, 'portal_note': 2000}
    allowed = set(text_fields) | {'hero_zone_id', 'sequence', 'reference_ids', 'assumptions',
        'source_revision', 'generator', 'status', 'brand_context', 'brief_goal', 'audience'}
    refs = {r['id'] for r in context['references']}
    scope_model = {'zones': context['zones'], 'visitor_sequence': context['visitor_sequence']}
    for i, option in enumerate(options):
        path = f'/concept_drafts/options/{i}'
        if not isinstance(option, dict) or set(option) - allowed:
            _fail(path, 'CONCEPT_FIELDS', '지원되는 컨셉 항목으로 입력해 주세요.')
        item = {}
        for field, cap in text_fields.items():
            if field in option or field in ('id', 'title', 'spatial_thesis'):
                item[field] = _text(option.get(field), path + '/' + field, cap,
                                    field in ('id', 'title', 'spatial_thesis'))
        if item['id'] in seen:
            _fail(path + '/id', 'CONCEPT_ID', '컨셉 ID가 중복되었습니다.', item['id'])
        seen.add(item['id'])
        try:
            item['sequence'] = validate_concept_scope(scope_model, option)
        except ValueError as exc:
            field = 'hero_zone_id' if option.get('hero_zone_id') not in context['visitor_zone_ids'] else 'sequence'
            _fail(path + '/' + field, 'CONCEPT_SCOPE', str(exc), item['id'])
        item['hero_zone_id'] = option['hero_zone_id']
        reference_ids = option.get('reference_ids', [])
        if (not isinstance(reference_ids, list) or any(not isinstance(x, str) or x not in refs for x in reference_ids)
                or len(reference_ids) != len(set(reference_ids))):
            _fail(path + '/reference_ids', 'CONCEPT_REFERENCE', '컨셉이 참조하는 자료 ID를 확인해 주세요.', item['id'])
        item['reference_ids'] = list(reference_ids)
        if 'assumptions' in option:
            assumptions = option['assumptions']
            if isinstance(assumptions, str):
                _text(assumptions, path + '/assumptions', 4000)
            elif isinstance(assumptions, list) and len(assumptions) <= 20:
                for j, value in enumerate(assumptions):
                    _text(value, f'{path}/assumptions/{j}', 1000)
            else:
                _fail(path + '/assumptions', 'CONCEPT_ASSUMPTIONS', '가정은 텍스트 또는 최대 20개 텍스트 목록이어야 합니다.')
            item['assumptions'] = copy.deepcopy(assumptions)
        item.update(generator='user_authored_unapproved', status='creative_option_unapproved',
                    brand_context=context['brief'].get('brand', ''),
                    brief_goal=context['brief']['goal'], audience=context['brief']['audience'])
        output.append(item)
    return output


def preview_concepts(program, options=None, *, options_supplied=False):
    context, fingerprint = planning_context(program)
    result = (validate_options(options, context) if options_supplied else
              offline_planning_concepts(context['brief'], context['zones'], context['visitor_zone_ids'], context['references']))
    return {'input_fingerprint': fingerprint, 'options': result,
            'visitor_zone_ids': context['visitor_zone_ids'], 'geometry_evaluated': False,
            'approved': False, 'project_modified': False}


def concept_drafts_for_program(program, *, require_current=True):
    drafts = program.get('concept_drafts')
    if drafts is None:
        return None
    if not isinstance(drafts, dict) or set(drafts) - {'input_fingerprint', 'options', 'selected_id'}:
        _fail('/concept_drafts', 'CONCEPT_DRAFTS', '컨셉 초안 형식을 확인해 주세요.')
    context, fingerprint = planning_context(program)
    options = validate_options(drafts.get('options'), context)
    if require_current and drafts.get('input_fingerprint') != fingerprint:
        _fail('/concept_drafts/input_fingerprint', 'CONCEPT_DRAFTS_STALE',
              '브리프·존·관람 범위·레퍼런스가 변경되었습니다. 작성한 컨셉을 확인한 뒤 현재 입력에 반영해 주세요.')
    selected = drafts.get('selected_id')
    if selected is not None and selected not in {option['id'] for option in options}:
        _fail('/concept_drafts/selected_id', 'CONCEPT_SELECTION', '선택한 컨셉 초안을 찾을 수 없습니다.')
    return {'input_fingerprint': fingerprint, 'options': options, 'selected_id': selected}


def empty_provenance(value):
    return (value is None or value == {} or value == {'min_area_confirmations': {}}
            or value == {'unknown_min_area_zone_ids': [], 'min_area_confirmations': {}})


def _provenance(program):
    value = program.get('input_provenance') or {}
    if empty_provenance(value):
        return {}
    if not isinstance(value, dict):
        _fail('/input_provenance', 'INPUT_PROVENANCE', '복구 근거 형식을 확인해 주세요.')
    unknown = value.get('unknown_min_area_zone_ids', [])
    if not isinstance(unknown, list) or any(not isinstance(x, str) or not x for x in unknown):
        _fail('/input_provenance/unknown_min_area_zone_ids', 'INPUT_PROVENANCE', '미확인 최소면적 존 목록을 확인해 주세요.')
    return copy.deepcopy(value)


def protect_minimum_provenance(program, previous=None, confirmations=None):
    """Only an explicit action may resolve a saved requirement that was never recorded."""
    result = copy.deepcopy(program)
    supplied, prior = _provenance(result), _provenance(previous or {})
    if not supplied and not prior and not confirmations:
        result.pop('input_provenance', None)
        return result
    protected = copy.deepcopy(prior if prior.get('origin') == 'restored_model' else supplied)
    prior_unknown = prior.get('unknown_min_area_zone_ids', [])
    resolved = set(prior.get('min_area_confirmations', {})) - set(prior_unknown)
    incoming_unknown = [key for key in supplied.get('unknown_min_area_zone_ids', []) if key not in resolved]
    unknown = list(dict.fromkeys(prior_unknown + incoming_unknown))
    if protected:
        protected['unknown_min_area_zone_ids'] = unknown
    if unknown:
        protected.update(version=1, origin='restored_model', unknown_min_area_zone_ids=unknown)
    values = protected.get('min_area_confirmations', {})
    protected['min_area_confirmations'] = dict(values) if isinstance(values, dict) else {}
    rows = result.get('zones', [])
    zones = {z['id']: z for z in rows if isinstance(z, dict) and isinstance(z.get('id'), str)} if isinstance(rows, list) else {}
    if confirmations is not None:
        if not isinstance(confirmations, dict):
            _fail('/min_area_confirmations', 'MIN_AREA_CONFIRMATION', '확인한 최소면적 목록을 확인해 주세요.')
        for key, value in confirmations.items():
            path = '/min_area_confirmations/' + key.replace('~', '~0').replace('/', '~1')
            _number(value, path, 0, 10000)
            if key not in zones or type(zones[key].get('min_area_m2')) not in (int, float) or zones[key]['min_area_m2'] != value:
                _fail(path, 'MIN_AREA_CONFIRMATION', '명시 확인값과 현재 존의 최소면적이 일치해야 합니다.', key)
            protected['min_area_confirmations'][key] = value
            unknown = [zone_id for zone_id in unknown if zone_id != key]
        protected['unknown_min_area_zone_ids'] = unknown
    if supplied or prior or confirmations:
        result['input_provenance'] = protected
    return result


def unknown_minimum_ids(program):
    zones = program.get('zones', [])
    present = {z.get('id') for z in zones if isinstance(z, dict)} if isinstance(zones, list) else set()
    return [key for key in _provenance(program).get('unknown_min_area_zone_ids', []) if key in present]


def require_confirmed_minimums(program):
    unknown = set(unknown_minimum_ids(program))
    if unknown:
        issues = [{'path': f'/zones/{i}/min_area_m2', 'code': 'MIN_AREA_UNCONFIRMED', 'entity': zone['id'],
                   'message': '저장 모델에 원래 최소면적이 없습니다. 조건을 입력하거나 0을 명시 확인해 주세요.'}
                  for i, zone in enumerate(program.get('zones', [])) if zone.get('id') in unknown]
        raise AuthoringError('MIN_AREA_UNCONFIRMED', '복구한 최소면적 조건을 확인한 뒤 배치를 생성해 주세요.', issues)


def restoration_notice(program):
    if unknown_minimum_ids(program):
        return '저장된 배치·브리프를 복구했습니다. 원래 목표면적은 저장되지 않아 당시 배치면적을 사용했습니다. 최소면적은 미확인 상태이며 입력 또는 명시적인 0 확인 후 새 배치를 생성할 수 있습니다.'
    return None


def validate_authored_program(program):
    """Check completed input types/references, while allowing a project before geometry."""
    if not isinstance(program, dict):
        _fail('', 'INVALID_PROGRAM', '기획 입력은 객체여야 합니다.')
    zones = _zones(program)
    ids = {zone['id'] for zone in zones}
    brief = program.get('brief', {})
    if not isinstance(brief, dict) or set(brief) - set(BRIEF_FIELDS):
        _fail('/brief', 'BRIEF', '브리프 항목을 확인해 주세요.')
    for key, value in brief.items():
        _text(value, '/brief/' + key, 1400)
    site = program.get('site', {})
    if not isinstance(site, dict):
        _fail('/site', 'SITE_INPUT', '현장 입력은 객체여야 합니다.')

    def points(raw, path):
        if not isinstance(raw, list):
            _fail(path, 'COORDINATES', '좌표 목록을 입력해 주세요.')
        for i, point in enumerate(raw):
            if not isinstance(point, list) or len(point) != 2:
                _fail(f'{path}/{i}', 'COORDINATES', '각 좌표는 X, Y 두 값이어야 합니다.')
            for j, value in enumerate(point):
                _number(value, f'{path}/{i}/{j}', -100000, 100000)
    points(site.get('boundary', []), '/site/boundary')
    if site.get('height_m') is not None:
        _number(site['height_m'], '/site/height_m', 0.001)
    for kind in ('obstacles', 'entrances', 'exits'):
        items = site.get(kind, [])
        if not isinstance(items, list):
            _fail('/site/' + kind, 'SITE_INPUT', '현장 항목은 목록이어야 합니다.')
        seen = set()
        for i, item in enumerate(items):
            path = f'/site/{kind}/{i}'
            if not isinstance(item, dict):
                _fail(path, 'SITE_INPUT', '현장 항목 형식을 확인해 주세요.')
            if 'id' in item:
                key = _text(item['id'], path + '/id', 60, True)
                if key in seen:
                    _fail(path + '/id', 'SITE_ID', '현장 항목 ID가 중복되었습니다.', key)
                seen.add(key)
            if 'name' in item:
                _text(item['name'], path + '/name', 160)
            if kind == 'obstacles':
                points(item.get('polygon'), path + '/polygon')
            else:
                points([item.get('point')], path + '/point')
                if 'width_m' in item:
                    _number(item['width_m'], path + '/width_m', 0.001)
    selection = program.get('route_selection')
    if selection is not None:
        if not isinstance(selection, dict):
            _fail('/route_selection', 'ROUTE_SELECTION', '출입구 선택 형식을 확인해 주세요.')
        for field, kind in (('entrance_id', 'entrances'), ('exit_id', 'exits')):
            if selection.get(field) not in {item.get('id') for item in site.get(kind, [])}:
                _fail('/route_selection/' + field, 'ROUTE_SELECTION', '선택한 출입구가 없습니다. 출입구 선택을 함께 수정해 주세요.')
    for i, zone in enumerate(zones):
        path = f'/zones/{i}'
        target = _number(zone.get('target_area_m2'), path + '/target_area_m2', 0.001, 10000)
        _number(zone.get('min_area_m2', 0), path + '/min_area_m2', 0, target)
        for field in ('name', 'message', 'code'):
            if field in zone:
                _text(zone[field], path + '/' + field, 1400)
        adjacent = zone.get('adjacent_to', [])
        if not isinstance(adjacent, list) or any(not isinstance(x, str) or x not in ids or x == zone['id'] for x in adjacent):
            _fail(path + '/adjacent_to', 'ZONE_ADJACENCY_REFERENCE', '인접 조건이 참조하는 존을 확인해 주세요.', zone['id'])
        if 'min_shared_boundary_m' in zone:
            _number(zone['min_shared_boundary_m'], path + '/min_shared_boundary_m', 0.001, 50)
    if program.get('visitor_sequence') is not None and (zones or program['visitor_sequence']):
        try:
            visitor_zone_sequence(zones, program['visitor_sequence'])
        except ValueError as exc:
            _fail('/visitor_sequence', 'VISITOR_SEQUENCE', str(exc))
    _references(program, ids)
    assets = program.get('assets', [])
    if not isinstance(assets, list):
        _fail('/assets', 'ASSET_INPUT', '전시품은 목록이어야 합니다.')
    seen = set()
    for i, asset in enumerate(assets):
        path = f'/assets/{i}'
        if not isinstance(asset, dict):
            _fail(path, 'ASSET_INPUT', '전시품 형식을 확인해 주세요.')
        key = _text(asset.get('id'), path + '/id', 60, True)
        if key in seen:
            _fail(path + '/id', 'ASSET_ID', '전시품 ID가 중복되었습니다.', key)
        seen.add(key)
        for field in ('name', 'type', 'evidence_status', 'status', 'evidence'):
            if field in asset:
                _text(asset[field], path + '/' + field, 1400)
        if asset.get('zone_id') not in ids:
            _fail(path + '/zone_id', 'ASSET_ZONE', '전시품이 참조하는 존을 찾을 수 없습니다.', key)
        dims = asset.get('dimensions_m')
        if not isinstance(dims, list) or len(dims) != 3:
            _fail(path + '/dimensions_m', 'ASSET_DIMENSIONS', '가로·깊이·높이 세 값을 입력해 주세요.', key)
        for j, value in enumerate(dims):
            _number(value, f'{path}/dimensions_m/{j}', 0.001, 99.999)
        _number(asset.get('service_clearance_m', 0), path + '/service_clearance_m', 0)
        if 'z_m' in asset:
            _number(asset['z_m'], path + '/z_m', 0)
        if 'rotation_deg' in asset:
            _number(asset['rotation_deg'], path + '/rotation_deg')
    if 'route_width_m' in program:
        _number(program['route_width_m'], '/route_width_m', 0.4, 4)
    if program.get('concept_drafts') is not None:
        concept_drafts_for_program(program, require_current=False)
    return program
