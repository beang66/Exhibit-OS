"""One explicit entrance/exit pair; other markers are retained, not calculated.

This is a geometric route scope, never an audience separation or egress claim.
"""
from __future__ import annotations

import copy
import math
from collections import defaultdict, deque


class RouteSelectionError(ValueError):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


def _point(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return False
    try:
        return all(type(v) in (int, float) and math.isfinite(v) for v in value)
    except (OverflowError, TypeError):
        return False


def normalized_portals(site):
    """Copy source markers, using the existing generated-model ID defaults."""
    portals = {}
    seen = set()
    for kind in ('entrances', 'exits'):
        rows = site.get(kind, [])
        if not isinstance(rows, list):
            raise RouteSelectionError('PORTAL_INPUT', f'site.{kind} must be an array')
        if not rows:
            raise RouteSelectionError('NO_PORTAL', f'Site needs at least one {kind} marker')
        portals[kind] = []
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or not _point(row.get('point')):
                raise RouteSelectionError('PORTAL_INPUT', f'{kind}[{index}] requires a finite 2D point')
            marker = copy.deepcopy(row)
            marker.setdefault('id', f'{kind.upper()}-{index + 1}')
            marker_id = marker['id']
            if not isinstance(marker_id, str) or not marker_id.strip():
                raise RouteSelectionError('PORTAL_ID', f'{kind}[{index}] requires a nonempty string ID')
            if marker_id in seen:
                raise RouteSelectionError('PORTAL_ID', f'Duplicate entrance/exit ID: {marker_id}', {'entity': marker_id})
            seen.add(marker_id)
            portals[kind].append(marker)
    return portals


def resolve_route_selection(site, requested=None):
    """Resolve exactly one pair without changing input or substituting a marker."""
    portals = normalized_portals(site)
    if requested is None:
        return portals['entrances'][0], portals['exits'][0], 'legacy_first_pair'
    if (not isinstance(requested, dict) or set(requested) != {'entrance_id', 'exit_id'}
            or any(not isinstance(v, str) or not v.strip() for v in requested.values())):
        raise RouteSelectionError('ROUTE_SELECTION',
            'route_selection requires only entrance_id and exit_id as nonempty strings')
    selected = []
    for kind, field in (('entrances', 'entrance_id'), ('exits', 'exit_id')):
        marker = next((row for row in portals[kind] if row['id'] == requested[field]), None)
        if marker is None:
            raise RouteSelectionError('ROUTE_SELECTION', f'{field} must reference a site.{kind} ID',
                                      {'entity': requested[field], 'field': field})
        selected.append(marker)
    return *selected, 'explicit'


def route_usage(model):
    """Read computed scope; old graphs must unambiguously match their source markers.

    Missing metadata is not evidence that the first pair was used. A pair is only
    reported as reflected in the graph when both endpoints match and are connected.
    """
    unknown = {'status': 'unknown', 'route_selection': None, 'source': 'unknown',
               'marker_status': {}, 'unused_ids': []}
    try:
        portals = normalized_portals(model['site'])
        unknown['marker_status'] = {p['id']: 'unknown' for rows in portals.values() for p in rows}
        graph = model['circulation']
        nodes = {row['id']: row['point'] for row in graph['nodes']}
        if len(nodes) != len(graph['nodes']):
            return unknown
        start, end = graph['entrance_node_id'], graph['exit_node_id']
        if start == end or not _point(nodes.get(start)) or not _point(nodes.get(end)):
            return unknown
        if 'route_selection' in graph:
            if graph['route_selection'] is None:
                return unknown
            entrance, exit_, _ = resolve_route_selection(model['site'], graph['route_selection'])
            source = graph.get('route_selection_source', 'unknown')
            if source not in ('explicit', 'legacy_first_pair'):
                return unknown
            if (math.dist(nodes[start], entrance['point']) > 1e-5
                    or math.dist(nodes[end], exit_['point']) > 1e-5):
                return unknown
        else:
            matches = [[p for p in portals[kind] if math.dist(p['point'], nodes[node]) <= 1e-5]
                       for kind, node in (('entrances', start), ('exits', end))]
            if any(len(rows) != 1 for rows in matches):
                return unknown
            entrance, exit_ = matches[0][0], matches[1][0]
            source = 'legacy_graph_match'
        pair = {'entrance_id': entrance['id'], 'exit_id': exit_['id']}
        unknown['route_selection'] = pair
        adjacency = defaultdict(set)
        for edge in graph['edges']:
            if edge['from'] not in nodes or edge['to'] not in nodes:
                return unknown
            adjacency[edge['from']].add(edge['to'])
            adjacency[edge['to']].add(edge['from'])
        reached, queue = {start}, deque([start])
        while queue:
            for neighbor in adjacency[queue.popleft()]:
                if neighbor not in reached:
                    reached.add(neighbor)
                    queue.append(neighbor)
        if end not in reached:
            return unknown
        marker_status = {key: ('computed' if key in pair.values() else 'not_computed')
                         for key in unknown['marker_status']}
        return {'status': 'computed_pair', 'route_selection': pair, 'source': source,
                'marker_status': marker_status,
                'unused_ids': [key for key, state in marker_status.items() if state == 'not_computed']}
    except (KeyError, TypeError, ValueError, OverflowError):
        return unknown


def route_notes(model):
    usage = route_usage(model)
    if usage['status'] == 'computed_pair':
        pair = usage['route_selection']
        source = {'explicit': '선택한 출발·도착 1쌍', 'legacy_first_pair': '선택 미지정 · 첫 입출구 기준',
                  'legacy_graph_match': '기존 그래프의 끝점 좌표로 확인'}[usage['source']]
        notes = [f'경로망 반영: {pair["entrance_id"]} → {pair["exit_id"]} · {source}',
                 '미계산 출입점: ' + (', '.join(usage['unused_ids']) or '없음')]
    else:
        notes = ['출입점 계산 범위 미확인 · 경로망과 입출구 쌍의 연결을 확인할 수 없습니다.']
    return tuple(notes + ['공개·파트너·운영 동선의 물리적 분리는 계산하지 않았습니다.'])
