"""PJT-011: drawings reproduce a validated candidate, never a live or approved plan."""
from copy import deepcopy
from math import sqrt
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import LineString, Polygon

import app
from drawing_sheet import spans
from engine import load
from scripts.benchmark_baseline_v09 import canonical_sha

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'examples' / 'compact_72_brief.json'
CUT = {'ax': 0, 'ay': 4, 'bx': 9, 'by': 4}
SVG = '{http://www.w3.org/2000/svg}'


@pytest.fixture
def studio(monkeypatch):
    monkeypatch.setattr(app, 'model', deepcopy(app.model))
    monkeypatch.setattr(app, '_general_cache', None)
    monkeypatch.setattr(app, '_cad_cache', None)
    with TestClient(app.app) as client:
        yield client


def generate(client, program=None):
    response = client.post('/api/general/generate', json={
        'program': load(FIXTURE) if program is None else program, 'count': 1,
    })
    assert response.status_code == 200, response.text
    result = response.json()
    url = '/api/general/candidates/' + result['candidates'][0]['id']
    return result['source_revision'], url, client.get(url + '/data.json')


def drawing(client, url, data, fmt='svg', cut=None):
    return client.get(f'{url}/drawing-sheet.{fmt}', params={
        'version': data.headers.get('x-drawing-version', '0' * 64),
        **(CUT if cut is None else cut),
    })


def test_known_fixture_dimensions_and_trace_are_shared_by_html_and_svg(studio):
    original = deepcopy(app.model)
    revision, url, data = generate(studio)
    result = drawing(studio, url, data)
    assert result.status_code == 200, result.text
    root = ET.fromstring(result.content)
    text = ' '.join(root.itertext())
    for label in ('9.00 m', '8.00 m', '3.40 m', '1.70 m', '0.60 m', '72.00 m²',
                  'COL-A', '높이 미확인', '합성', '미승인', '시공용 아님'):
        assert label in text
    assert root.attrib['data-source-revision'] == str(revision)
    assert root.attrib['data-candidate-revision'] == str(data.json()['revision'])
    assert root.attrib['data-candidate-id'] == url.rsplit('/', 1)[1]
    assert root.attrib['data-unit'] == 'm'
    assert root.attrib['data-unit-source'] == 'geometry_unit=m'
    assert '근거: geometry_unit=m' in text
    assert root.attrib['data-program-sha256'] == canonical_sha(load(FIXTURE))
    assert root.attrib['data-source-model-sha256'] == canonical_sha(original)
    assert root.attrib['data-sheet-id']
    assert [node.attrib['data-drawing-id'].rsplit('/', 1)[1]
            for node in root.iter(SVG + 'svg') if 'data-drawing-id' in node.attrib] == ['P01', 'E01', 'S01']
    section = next(node for node in root.iter(SVG + 'svg') if node.get('data-drawing-id', '').endswith('/S01'))
    obstacle = next(node for node in section.iter() if node.get('data-entity') == 'COL-A')
    assert float(obstacle.attrib['data-start-m']) == pytest.approx(4.4)
    assert float(obstacle.attrib['data-end-m']) == pytest.approx(5.0)
    assert obstacle.get('data-height-status') == 'unknown'
    html = drawing(studio, url, data, fmt='html')
    assert html.status_code == 200 and html.headers['cache-control'] == 'no-store'
    assert root.attrib['data-sheet-id'] in html.text and '근거: geometry_unit=m' in html.text
    for route, media in [('plan.svg', 'image/svg+xml'), ('proposal.html', 'text/html'),
                         ('presentation.html', 'text/html'), ('data.json', 'application/json')]:
        previous = studio.get(f'{url}/{route}')
        assert previous.status_code == 200 and media in previous.headers['content-type']
    assert studio.get(url + '/data.json').json() == data.json()
    assert app.model == original


@pytest.mark.parametrize('claimed_dxf', [False, True], ids=['missing', 'unverified-dxf-claim'])
def test_missing_unit_blocks_only_drawing_sheet_until_declared(studio, claimed_dxf):
    program = load(FIXTURE)
    program.pop('geometry_unit', None)
    # Free-form CAD labels on the input cannot stand in for an actual DXF review.
    if claimed_dxf:
        program['site'].update(source_format='dxf', evidence='CAD DXF $INSUNITS=4')
    _, url, data = generate(studio, program)
    assert studio.get(url + '/plan.svg').status_code == 200
    assert studio.get(url + '/proposal.html').status_code == 200
    assert data.json()['geometry_unit'] == 'm'  # legacy Spatial JSON contract
    for fmt in ('html', 'svg'):
        response = drawing(studio, url, data, fmt=fmt)
        assert response.status_code == 422
        assert '도면 단위 미확인' in response.text and 'geometry_unit' in response.text
        assert 'data-unit="m"' not in response.text
    assert data.headers['x-drawing-unit-status'] == 'unconfirmed'

    program['geometry_unit'] = 'm'
    _, url, declared = generate(studio, program)
    assert declared.headers['x-drawing-unit-status'] == 'confirmed'
    assert drawing(studio, url, data).status_code == 409
    assert drawing(studio, url, declared).status_code == 200


@pytest.mark.parametrize(('units', 'basis'), [('auto', 'DXF $INSUNITS=4'), ('mm', 'override mm')])
def test_reviewed_dxf_exports_normalized_metres_with_original_unit_basis(studio, units, basis):
    path = ROOT / 'examples' / 'synthetic_wall_door_v07.dxf'
    raw = path.read_bytes()
    preview = studio.post('/api/general/dxf/inspect', data={'units': units},
                          files={'file': (path.name, raw, 'application/dxf')})
    assert preview.status_code == 200, preview.text
    review = studio.post('/api/general/dxf/review', json={
        'token': preview.json()['token'], 'accepted_door_ids': ['OPEN-001'],
    })
    assert review.status_code == 200, review.text
    result = review.json()
    assert not result['approved'] and not result['project_modified']
    site = result['candidate']
    assert site['meters_per_dxf_unit'] == 0.001 and site['area_m2'] == 120
    program = load(ROOT / 'examples' / 'rectangle_120.json')
    assert 'geometry_unit' not in program
    program['site'].update({key: site[key] for key in (
        'boundary', 'obstacles', 'entrances', 'exits', 'cad_review',
    )}, source_format='dxf', evidence=f"CAD {site['filename']}, {site['source_units']}")
    _, url, data = generate(studio, program)
    cut = dict(ax=0, ay=3, bx=12, by=3)
    response = drawing(studio, url, data, cut=cut)
    assert response.status_code == 200, response.text
    assert data.headers['x-drawing-unit-status'] == 'confirmed'
    svg = ET.fromstring(response.content)
    assert svg.attrib['data-unit-source'] == basis
    assert '절단 길이 12.00 m' in ' '.join(svg.itertext())
    html = drawing(studio, url, data, fmt='html', cut=cut)
    assert html.status_code == 200 and f'근거: {basis}' in html.text

    # Even a feasible edit cannot silently reuse the original CAD unit proof.
    program['site']['obstacles'] = site['obstacles'][1:]
    _, url, modified = generate(studio, program)
    assert drawing(studio, url, data, cut=cut).status_code == 409
    assert drawing(studio, url, modified, cut=cut).status_code == 422

    # Inspection alone is not review. Identical input/model no longer confers the old proof.
    program['site']['obstacles'] = site['obstacles']
    assert studio.post('/api/general/dxf/inspect', data={'units': units},
                       files={'file': (path.name, raw, 'application/dxf')}).status_code == 200
    _, url, only_inspected = generate(studio, program)
    assert only_inspected.json() == data.json()
    assert drawing(studio, url, data, cut=cut).status_code == 409
    assert drawing(studio, url, only_inspected, cut=cut).status_code == 422
    assert path.read_bytes() == raw


@pytest.mark.parametrize('blank', [False, True], ids=['missing', 'explicit-null'])
def test_unknown_site_height_is_not_fabricated_in_spatial_json_or_drawing(studio, blank):
    program = load(FIXTURE)
    program['site'].pop('height_m')
    if blank:
        program['site']['height_m'] = None
    _, url, data = generate(studio, program)
    assert 'height_m' not in data.json()['site']
    assert any(row['code'] == 'SITE_HEIGHT_UNKNOWN' and row['severity'] == 'review'
               for row in app.validate(data.json())['issues'])
    response = drawing(studio, url, data)
    assert response.status_code == 200
    assert '층고 미확인' in response.text and '1.70 m' in response.text
    assert '4.50 m' not in response.text and 'class="dim ceiling"' not in response.text


@pytest.mark.parametrize(('value', 'code'), [('mm', 'GEOMETRY_UNIT'), (None, 'GEOMETRY_UNIT'),
                                            (True, 'GEOMETRY_UNIT')])
def test_explicit_non_metric_or_unknown_unit_is_not_relabelled(studio, value, code):
    program = load(FIXTURE)
    program['geometry_unit'] = value
    response = studio.post('/api/general/generate', json={'program': program, 'count': 1})
    assert response.status_code == 422
    assert response.json()['detail']['code'] == code


def test_asset_missing_height_is_explicitly_rejected_not_extruded(studio):
    program = load(FIXTURE)
    program['assets'][0]['dimensions_m'][2] = None
    response = studio.post('/api/general/generate', json={'program': program, 'count': 1})
    assert response.status_code == 422
    assert response.json()['detail']['code'] == 'ASSET_DIMENSIONS'


def test_drawing_links_track_move_undo_and_reused_candidate_id(studio):
    revision, url, original = generate(studio)
    first = drawing(studio, url, original)
    asset = original.json()['assets'][0]
    x, y = asset['position'][:2]
    version = original.headers['x-drawing-version']
    for dx, dy in ((.1, 0), (-.1, 0), (0, .1), (0, -.1)):
        response = studio.post(url + '/assets/move', json={
            'source_revision': revision, 'asset_id': asset['id'], 'x_m': x + dx, 'y_m': y + dy,
        })
        if response.status_code == 200:
            break
    assert response.status_code == 200, response.text
    assert drawing(studio, url, original).status_code == 409
    moved = studio.get(url + '/data.json')
    assert moved.headers['x-drawing-version'] != version
    second = drawing(studio, url, moved)
    assert second.status_code == 200
    assert ET.fromstring(second.content).attrib['data-sheet-id'] != ET.fromstring(first.content).attrib['data-sheet-id']

    assert studio.post(url + '/undo', json={'source_revision': revision}).status_code == 200
    assert drawing(studio, url, moved).status_code == 409
    assert drawing(studio, url, original).content == first.content  # exact restored snapshot

    updated_program = load(FIXTURE)
    updated_program['site']['height_m'] = 3.5
    reused_revision, reused_url, current = generate(studio, updated_program)
    assert (reused_revision, reused_url) == (revision, url)
    assert drawing(studio, url, original).status_code == 409
    assert '3.50 m' in drawing(studio, url, current).text


def test_equal_numeric_source_revision_does_not_resurrect_cached_drawing(studio, monkeypatch):
    revision, url, data = generate(studio)
    monkeypatch.setattr(app, 'model', deepcopy(app.model))
    assert app.model['revision'] == revision
    assert 'x-drawing-version' not in studio.get(url + '/data.json').headers
    assert drawing(studio, url, data).status_code == 409


def test_explicit_apply_remains_unapproved_and_invalidates_drawing(studio, monkeypatch, tmp_path):
    previous_project = deepcopy(app.model)
    save_path = tmp_path / 'current_model.json'
    monkeypatch.setattr(app, 'SAVEFILE', save_path)
    revision, url, data = generate(studio)
    assert not save_path.exists()
    assert drawing(studio, url, data).status_code == 200
    assert app.model == previous_project and not save_path.exists()
    applied = studio.post('/api/general/apply', json={
        'candidate_id': url.rsplit('/', 1)[1], 'source_revision': revision,
    })
    assert applied.status_code == 200, applied.text
    assert applied.json()['approved'] is False
    assert load(save_path)['revision'] == revision + 1
    assert drawing(studio, url, data).status_code == 409


@pytest.mark.parametrize('cut', [
    dict(ax=0, ay=0, bx=9, by=0),          # edge only
    dict(ax=-2, ay=0, bx=0, by=0),         # touches one corner
    dict(ax=2, ay=2, bx=2, by=2),          # no length
    dict(ax=-1, ay=11, bx=10, by=11),      # misses the site
    dict(ax='inf', ay=0, bx=9, by=0),      # not a finite coordinate
])
def test_invalid_cuts_are_rejected(studio, cut):
    _, url, data = generate(studio)
    assert drawing(studio, url, data, cut=cut).status_code == 422


def test_concave_cut_preserves_separate_floor_intervals_and_direction():
    site = Polygon([(0, 0), (8, 0), (8, 5), (6, 5), (6, 2), (3, 2), (3, 5), (0, 5)])
    assert spans(LineString([(-1, 4), (9, 4)]), site) == [(1, 4), (7, 9)]
    assert spans(LineString([(9, 4), (-1, 4)]), site) == [(1, 3), (6, 9)]


def test_diagonal_cut_measures_rotated_exhibit_footprint(studio):
    _, url, data = generate(studio)
    asset = data.json()['assets'][0]
    assert asset['dimensions_m'] == [0.8, 0.6, 1.7]
    x, y, _ = asset['position']
    cut = dict(ax=x-1, ay=y-1, bx=x+1, by=y+1)
    result = drawing(studio, url, data, cut=cut)
    assert result.status_code == 200, result.text
    root = ET.fromstring(result.content)
    section = next(node for node in root.iter(SVG + 'svg') if node.get('data-drawing-id', '').endswith('/S01'))
    exhibit = next(node for node in section.iter() if node.get('data-entity') == asset['id'])
    start, end = (float(exhibit.attrib[key]) for key in ('data-start-m', 'data-end-m'))
    assert end - start == pytest.approx(0.6 * sqrt(2))
    assert exhibit.attrib['data-height-status'] == 'assumed'


# ── readability: label layers, entity numbering, cut-line view direction ─────────────────────────

def reviewed_dxf_sheet(client, cut=None):
    """The reviewed synthetic-DXF candidate: walls, a column and two exhibits sit within 1.2 m of each other."""
    path = ROOT / 'examples' / 'synthetic_wall_door_v07.dxf'
    preview = client.post('/api/general/dxf/inspect', data={'units': 'auto'},
                          files={'file': (path.name, path.read_bytes(), 'application/dxf')})
    review = client.post('/api/general/dxf/review', json={
        'token': preview.json()['token'], 'accepted_door_ids': ['OPEN-001'],
    })
    site = review.json()['candidate']
    program = load(ROOT / 'examples' / 'rectangle_120.json')
    program['site'].update({key: site[key] for key in ('boundary', 'obstacles', 'entrances', 'exits', 'cad_review')},
                           source_format='dxf', evidence=f"CAD {site['filename']}, {site['source_units']}")
    _, url, data = generate(client, program)
    response = drawing(client, url, data, cut=cut or dict(ax=0, ay=3, bx=12, by=3))
    assert response.status_code == 200, response.text
    return ET.fromstring(response.content)


def view(root, suffix):
    return next(node for node in root.iter(SVG + 'svg') if node.get('data-drawing-id', '').endswith('/' + suffix))


def rect_of(node):
    if node.tag == SVG + 'line':
        xs = [float(node.get(k)) for k in ('x1', 'x2')]
        ys = [float(node.get(k)) for k in ('y1', 'y2')]
        pad = 2.5
    else:
        points = [tuple(map(float, pair.split(','))) for pair in node.get('points').split()]
        xs, ys, pad = [p[0] for p in points], [p[1] for p in points], 0
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def entity_shapes(svg):
    """entity -> drawn rect, for both profile views (<g data-entity>) and the plan (<polygon data-entity>)."""
    shapes = {}
    for node in svg.iter():
        if node.tag == SVG + 'g' and node.get('data-entity'):
            shape = next(child for child in node if child.tag in (SVG + 'polygon', SVG + 'line'))
        elif node.tag == SVG + 'polygon' and node.get('data-entity'):
            shape = node
        else:
            continue
        shapes[node.get('data-entity')] = (node.get('data-entity-number'), rect_of(shape))
    return shapes


def label_boxes(svg):
    from drawing_sheet import text_box
    boxes = []
    for group in svg.iter(SVG + 'g'):
        if group.get('data-label-for') is None:
            continue
        label = next(child for child in group if child.tag == SVG + 'text')
        boxes.append((group.get('data-label-for'), group.get('data-entity-number'),
                      text_box(float(label.get('x')), float(label.get('y')), label.text)))
    return boxes


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@pytest.fixture
def sheets(studio):
    dxf = reviewed_dxf_sheet(studio)
    _, url, data = generate(studio)
    return {'fixture': ET.fromstring(drawing(studio, url, data).content), 'dxf': dxf}


@pytest.mark.parametrize('name', ['fixture', 'dxf'])
def test_entity_labels_sit_on_top_without_colliding(sheets, name):
    root = sheets[name]
    for suffix in ('P01', 'E01', 'S01'):
        svg = view(root, suffix)
        kids = list(svg)
        labels = [i for i, node in enumerate(kids) if node.get('data-label-for') is not None]
        shapes = [i for i, node in enumerate(kids)
                  if node.get('data-entity') or node.tag in (SVG + 'polygon', SVG + 'line')]
        assert not labels or min(labels) > max(shapes), f'{suffix}: labels must be drawn after every shape'
        assert svg.find(f'.//*[@data-label-crowded]') is None, f'{suffix}: no label may fall back to a crowded slot'
        placed = label_boxes(svg)
        for i, (name_a, _, box_a) in enumerate(placed):
            assert all(not overlap(box_a, box_b) for _, _, box_b in placed[i + 1:]), f'{suffix}: {name_a} overlaps a label'
            for entity, (_, rect) in entity_shapes(svg).items():
                assert entity == name_a or not overlap(box_a, rect), f'{suffix}: label {name_a} covers {entity}'


def test_one_number_per_entity_across_plan_elevation_and_section(sheets):
    for name, expected in (('fixture', {'COL-A': '01', 'SCREEN': '02'}),
                           ('dxf', {'COL-001': '01', 'PLC-ROBOT': '02', 'PLC-SCREEN': '03',
                                    'WALL-001-P01': '04', 'WALL-001-P02': '05'})):
        root = sheets[name]
        for suffix in ('P01', 'E01', 'S01'):
            for entity, (number, _) in entity_shapes(view(root, suffix)).items():
                assert number == expected[entity], f'{name} {suffix} {entity}'
            labelled = {group.get('data-label-for'): group.get('data-entity-number')
                        for group in view(root, suffix).iter(SVG + 'g')
                        if group.get('data-entity-number') and group.get('data-label-for')}
            assert all(expected[entity] == number for entity, number in labelled.items())
        assert set(entity_shapes(view(root, 'P01'))) == set(expected), 'plan numbers every entity'
        assert '엔티티 번호(ID순) ' + ' · '.join(f'{n} {e}' for e, n in sorted(expected.items(), key=lambda r: r[1])) \
            in ' '.join(root.itertext())


def points_of(node):
    return [tuple(map(float, pair.split(','))) for pair in node.get('points').split()]


@pytest.mark.parametrize(('cut', 'up'), [(dict(ax=0, ay=4, bx=9, by=4), True), (dict(ax=9, ay=4, bx=0, by=4), False)])
def test_cut_line_shows_which_way_the_section_looks(studio, cut, up):
    _, url, data = generate(studio)
    root = ET.fromstring(drawing(studio, url, data, cut=cut).content)
    plan = view(root, 'P01')
    cut_line = next(node for node in plan.iter(SVG + 'line') if node.get('class') == 'cut')
    heads = [node for node in plan.iter(SVG + 'polygon') if node.get('class') == 'view']
    assert len(heads) == 2, 'one arrowhead at A and one at A′'
    for head in heads:
        tip = points_of(head)[0]
        assert (tip[1] < float(cut_line.get('y1'))) is up  # left of A→A′ on screen: up for +X, down for −X
        assert abs(tip[0] - float(cut_line.get('x1'))) < 1 or abs(tip[0] - float(cut_line.get('x2'))) < 1
    text = ' '.join(root.itertext())
    assert ('(+0.000, +1.000)' if up else '(+0.000, -1.000)') in text
    assert '시선: 평면도 화살표 방향 (A→A′ 왼쪽)' in ' '.join(view(root, 'S01').itertext())


def test_unconfirmed_height_marker_is_in_the_legend(sheets):
    for name in ('fixture', 'dxf'):
        text = ' '.join(sheets[name].itertext())
        assert text.count('굵은 갈색 점선: 높이 미확인(바닥 위치만 표기)') >= 2  # E01 and S01 legends
        for suffix in ('E01',):
            swatch = [node for node in view(sheets[name], suffix).iter(SVG + 'line') if node.get('class') == 'unknown']
            assert len(swatch) >= 2, 'the legend swatch draws the same bold dashed marker as the entity'
