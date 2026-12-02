"""Export labels stay readable without rewriting source geometry or identity."""
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from drawing_sheet import make_sheet, measure
from engine import load, render_svg, validate
from general_layout import generate_layout
from scripts.benchmark_baseline_v09 import canonical_sha
from svg_annotations import Labels, display_number, overlaps, text_box, zone_display_ids

SVG = '{http://www.w3.org/2000/svg}'


@pytest.fixture(scope='module')
def candidate():
    return generate_layout(load(Path(__file__).resolve().parents[1] / 'examples' / 'compact_72_brief.json'))


@pytest.mark.parametrize(('number', 'shown'), [
    (139.99999996, '140'), (1.23456789, '1.23'), (-0.0, '0'),
    (0.004, '4e-3'), (0.0000123456, '1.23e-5'), (72, '72'),
])
def test_short_numbers_retain_small_nonzero_values(number, shown):
    assert display_number(number) == shown
    assert measure(9) == '9.00 m'


def test_export_keeps_model_and_known_geometry_exact(candidate):
    model = deepcopy(candidate['model'])
    original = deepcopy(model)
    raw_sha = canonical_sha(model)
    root = ET.fromstring(render_svg(model, candidate['report']))
    # The 9 x 8 m fixture keeps its original origin, scale and axis direction.
    boundary = next(node for node in root.iter(SVG + 'polygon')
                    if node.get('data-kind') == 'boundary')
    assert boundary.get('points') == '60.0,402.0 433.5,402.0 433.5,70.0 60.0,70.0'
    assert root.get('role') == 'img' and root.find(SVG + 'title') is not None
    sheet = make_sheet(model, 'GEN-01', ('original', 7, 'a' * 64), 'b' * 64,
                       raw_sha, [0, 4], [9, 4], unit_source='geometry_unit=m')
    drawing = ET.fromstring(sheet.view_svg('P01', raw_sha))
    assert drawing.get('data-spatial-json-sha256') == raw_sha
    assert drawing.get('data-source-model-sha256') == 'a' * 64
    assert drawing.get('data-source-revision') == '7'
    assert model == original and canonical_sha(model) == raw_sha
    assert validate(model)['errors'] == 0


def test_labels_follow_geometry_and_never_overlap_each_other(candidate):
    root = ET.fromstring(render_svg(candidate['model'], candidate['report']))
    layers = {node.get('data-layer'): node for node in root if node.get('data-layer')}
    assert list(layers) == ['geometry', 'labels', 'legend']
    labels = []
    for group in layers['labels'].iter(SVG + 'g'):
        if group.get('data-label-for') is None:
            continue
        node = group.find(SVG + 'text')
        labels.append((group.get('data-label-for'), text_box(
            float(node.get('x')), float(node.get('y')), node.text, size=16)))
        assert not group.get('data-label-crowded')
        assert group.find(SVG + 'title') is not None and group.get('aria-label')
    assert len(labels) >= len(candidate['model']['assets'])
    for (first, a), (second, b) in combinations(labels, 2):
        assert not overlaps(a, b), f'{first} overlaps {second}'
    expected = {row['id'] for row in candidate['model']['zones'] + candidate['model']['assets']
                + candidate['model']['site']['obstacles']}
    assert {node.get('data-legend-for') for node in layers['legend'].iter()
            if node.get('data-legend-for')} == expected


def test_long_korean_labels_escape_once_and_keep_full_source_ids(candidate):
    model = deepcopy(candidate['model'])
    zone = model['zones'][0]
    zone['id'] = '현대자동차-미래모빌리티-브랜드경험-장문존-<&"'
    zone['name'] = '브랜드 & 미래 <경험> ' * 12
    zone['intended_area_m2'] = 139.99999996
    model['assets'][0]['name'] = '전시품 & 안전 <검토> ' * 15
    original = deepcopy(model)
    root = ET.fromstring(render_svg(model, candidate['report']))
    entity = next(node for node in root.iter() if node.get('data-entity') == zone['id'])
    assert zone['id'] in entity.get('aria-label')
    legend = next(node for node in root.iter() if node.get('data-legend-for') == zone['id'])
    assert zone['name'] in legend.find(SVG + 'title').text
    shown = [node.text or '' for node in root.iter(SVG + 'text')]
    assert any('…' in value and '브랜드 & 미래 <경험>' in value for value in shown)
    assert all('139.99999996' not in value for value in shown)
    assert any('140㎡' in value for value in shown)
    label = next(node for node in root.iter() if node.get('data-label-for') == zone['id'])
    assert len(label.find(SVG + 'text').text) < len(zone['id'])
    assert model == original


def test_zone_aliases_cannot_collide_with_existing_short_ids():
    zones = [{'id': 'A-very-long-zone-identifier'}, {'id': 'Z01'}, {'id': 'Z02'}]
    aliases = zone_display_ids(zones)
    assert aliases['Z01'] == 'Z01' and aliases['Z02'] == 'Z02'
    assert len(set(aliases.values())) == len(zones)


def test_numbering_matches_all_existing_drawing_views(candidate):
    model = candidate['model']
    root = ET.fromstring(render_svg(model, candidate['report']))
    sheet = make_sheet(model, 'GEN-01', ('original', 1, 'a' * 64), 'b' * 64,
                       canonical_sha(model), [0, 4], [9, 4], unit_source='geometry_unit=m')
    expected = {'COL-A': '01', 'SCREEN': '02'}
    mapping = {node.get('data-entity'): node.get('data-entity-number') for node in root.iter()
               if node.get('data-entity-number') and node.get('data-entity')}
    assert mapping == expected
    for view in sheet.views:
        document = ET.fromstring(view.svg())
        for node in document.iter():
            if node.get('data-entity'):
                assert node.get('data-entity-number') == expected[node.get('data-entity')]


def test_no_room_does_not_silently_draw_a_crowded_label():
    labels = Labels((0, 0, 5, 5), size=16)
    assert not labels.place('01', [(2, 2, None)], name='full-source-ID', allow_crowded=False)
    assert not labels.parts and not labels.taken
