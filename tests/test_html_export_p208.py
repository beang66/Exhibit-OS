"""Readable exports retain authored evidence and unapproved model truth."""
from copy import deepcopy
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path

import pytest

import html_export
from general_layout import generate_layouts


ROOT = Path(__file__).resolve().parents[1]
RENDERERS = (html_export.report_html, html_export.presentation_html)


class Tags(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


@pytest.fixture(scope='module')
def generated():
    program = json.loads((ROOT / 'examples' / 'compact_72_brief.json').read_text(encoding='utf-8'))
    result = generate_layouts(program, count=1)
    assert len(result['candidates']) == 1, result['rejected']
    model = result['candidates'][0]['model']
    model['selected_concept_id'] = model['concept_options'][0]['id']
    return model


@pytest.fixture
def model(generated):
    return deepcopy(generated)


@pytest.mark.parametrize('render', RENDERERS)
@pytest.mark.parametrize('as_list', [False, True])
def test_authored_title_concept_and_front_assumptions_are_complete_and_escaped(model, render, as_list):
    payload = '</p><img src=x onerror="alert(1)"> & "근거"'
    model['brief'].update(title='프로젝트 제목 ' + payload, brand='브랜드 입력',
                          goal='브리프 목표', audience='대상 관람객', experience='관람 경험 입력',
                          tone='표현 방향 입력', budget='예산 입력', schedule='일정 입력',
                          constraints='브리프 제약 ' + payload)
    model['site']['evidence'] = '현장 자료 ' + payload
    chosen = model['concept_options'][0]
    chosen.update(title='선택 컨셉 제목 ' + payload, spatial_thesis='공간 설명 ' + payload,
                  portal_note='출입 전제 ' + payload, production_caveat='제작 확인 ' + payload,
                  impact_hypothesis='성과 가설 ' + payload,
                  assumptions=['첫 번째 가정 ' + payload, '두 번째 가정\n다음 줄'] if as_list
                  else '컨셉 가정 ' + payload + '\n다음 줄')
    before = deepcopy(model)
    html = render(model)
    assert '<h1>' + escape(model['brief']['title'], quote=True) + '</h1>' in html
    assert 'class="concept-subtitle"' in html
    assert escape(chosen['title'], quote=True) in html
    for value in ['브랜드 입력', '브리프 목표', '대상 관람객', '관람 경험 입력', '표현 방향 입력',
                  '예산 입력', '일정 입력', model['brief']['constraints'], model['site']['evidence'],
                  chosen['spatial_thesis'], chosen['portal_note'], chosen['production_caveat'],
                  chosen['impact_hypothesis']]:
        assert escape(value, quote=True) in html
    assumptions = chosen['assumptions'] if as_list else [chosen['assumptions']]
    for value in assumptions:
        assert escape(value, quote=True) in html
    marker = 'id="assumptions"' if render is html_export.report_html else 'data-slide-kind="assumptions"'
    plan = 'id="plan"' if render is html_export.report_html else 'data-slide-kind="plan"'
    assert html.index(marker) < html.index(plan)
    assert '<img' not in html
    assert all('onerror' not in attrs and 'onload' not in attrs for _, attrs in Tags(html).tags)
    assert '미승인' in html and '독립 검증' in html
    assert model == before


@pytest.mark.parametrize('render', RENDERERS)
def test_legacy_title_fallback_and_absent_assumptions_are_honest(model, render):
    model['brief'].pop('title', None)
    chosen = model['concept_options'][0]
    chosen['title'] = '기존 컨셉 이름'
    for field in ('assumptions', 'portal_note', 'production_caveat'):
        chosen.pop(field, None)
    html = render(model)
    assert '<h1>기존 컨셉 이름</h1>' in html
    assert '<span>선택한 컨셉</span> ' + escape(chosen['id']) in html
    assert '미입력 · 확인 필요' in html
    assert '미승인' in html
    model['selected_concept_id'] = None
    html = render(model)
    assert '<h1>' + escape(model['brief']['goal'], quote=True) + '</h1>' in html
    assert '컨셉 선택 전' in html


def test_numeric_display_changes_no_model_bytes_or_geometry(model):
    model['assets'][0]['dimensions_m'] = [3.0000000000001, 2.2200000000003, 1]
    model['experience_review'] = {
        'status': 'computed_proxy', 'sequence': model['concept_options'][0]['sequence'],
        'itinerary_length_m': 136.123456789, 'repeated_segment_length_m': 24.00000000001,
        'repeated_travel_pct': 17.630000000001,
    }
    canonical = lambda: json.dumps(model, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    before = sha256(canonical()).hexdigest()
    html = html_export.report_html(model)
    assert '3.0 × 2.22 × 1.0' in html
    assert '136.12 m' in html and '24.0 m' in html and '(17.63%)' in html
    assert '72.0 ㎡' in html
    html_export.presentation_html(model)
    assert sha256(canonical()).hexdigest() == before


@pytest.mark.parametrize('value,expected', [
    (0, '0.0'), (-0.00001, '0.0'), (4.800000000000001, '4.8'),
    (1234.56789, '1,234.57'), (None, '미확인'), (float('nan'), '미확인'),
    (float('inf'), '미확인'), (True, '미확인'),
])
def test_display_numbers_are_finite_and_do_not_imply_missing_is_zero(value, expected):
    assert html_export._number(value) == expected


def test_all_zones_and_findings_remain_in_output(model, monkeypatch):
    # Output-only fixture: geometry validation remains covered by the P105 export contract.
    model['zones'] = [dict(deepcopy(model['zones'][0]), id=f'ZONE-{n:02d}', name=f'존 {n}')
                      for n in range(1, 18)]
    findings = [{'severity': 'error', 'entity': f'OBJECT-{n}', 'code': f'CHECK-{n:02d}',
                 'message': f'원문 검사 결과 {n}'} for n in range(1, 33)]
    monkeypatch.setattr(html_export, 'validate', lambda _: {'errors': 32, 'review_items': 0, 'issues': findings})
    monkeypatch.setattr(html_export, 'render_svg', lambda *_, standalone: '<svg xmlns="http://www.w3.org/2000/svg"></svg>')
    report = html_export.report_html(model)
    presentation = html_export.presentation_html(model)
    for zone in model['zones']:
        assert zone['id'] in report and zone['id'] in presentation
    for finding in findings:
        assert finding['code'] in report
    assert presentation.count('data-slide-kind="zones"') == 3
    assert '17–17 / 17' in presentation


@pytest.mark.parametrize('render', RENDERERS)
def test_reference_urls_and_human_claim_labels_do_not_grant_approval(model, render):
    model['reference_evidence'] = [
        {'id': 'REF-1', 'title': '<b>자료</b>', 'source': '사용자 출처',
         'source_url': 'https://example.test/" onmouseover="alert(1)',
         'observation': '<script>window.bad=true</script>', 'zone_id': 'Z1'},
        {'id': 'REF-2', 'title': '의심 링크', 'source': '직접 입력',
         'source_url': 'javascript:alert(1)', 'observation': '미검증 관찰', 'zone_id': 'Z2'},
    ]
    model['human_source_reviews'] = [{'reference_id': 'REF-1', 'source_fidelity': 'consistent_with_source',
                                    'rights_status': 'reviewer_reports_permission', 'reviewer': '검토자',
                                    'rationale': '이용권을 보유했다고 진술한 기록', 'source_revision': model['revision']}]
    html = render(model)
    tags = Tags(html).tags
    assert not any('onmouseover' in attrs for _, attrs in tags)
    assert not any(attrs.get('href', '').startswith('javascript:') for tag, attrs in tags if tag == 'a')
    assert '&lt;script&gt;window.bad=true&lt;/script&gt;' in html
    assert '미승인' in html
    if render is html_export.report_html:
        assert '검토자가 사용 허가를 보고' in html
        assert '독립적인 출처 사실 검증이나 저작권 허가증을 대체하지 않습니다.' in html
    else:
        assert '사람의 검토 기록' in html


def test_proposal_opens_with_selected_journey_and_escaped_hero(model):
    chosen = model['concept_options'][0]
    zones = {zone['id']: zone for zone in model['zones']}
    hero = zones[chosen['hero_zone_id']]
    hero['name'] = '실험 <&> 공간'
    cover = html_export.report_html(model).split('<section class="doc"', 1)[0]
    ledger = cover.split('<div class="visit-flow">', 1)[1]
    assert '<h2>' + escape(hero['name']) + '</h2>' in cover
    assert ledger.count('class="main-stop"') == 1
    names = [escape(zones[zid]['name']) for zid in chosen['sequence']]
    positions = [ledger.index('<strong>' + name + '</strong>') for name in names]
    assert positions == sorted(positions)
    model['selected_concept_id'] = None
    assert '<div class="visit-feature">' not in html_export.report_html(model)

def test_presentation_storyboard_maps_actual_sequence_without_inventing_scenes(model):
    chosen = model['concept_options'][0]
    zones = {zone['id']: zone for zone in model['zones']}
    hero = zones[chosen['hero_zone_id']]
    hero['name'] = '체험 <&> 존'
    html = html_export.presentation_html(model)
    story = html.split('<section class="slide" data-slide-kind="story">', 1)[1].split('</section>', 1)[0]
    assert story.count('<li') == len(chosen['sequence'])
    assert story.count('class="is-hero"') == 1
    assert escape(hero['name']) in story
    assert '<&>' not in story
    positions = [story.index('<h3>' + escape(zones[zid]['name']) + '</h3>') for zid in chosen['sequence']]
    assert positions == sorted(positions)
    assert '실제 관람객 행동이나 성과를 검증한 결과가 아닙니다.' in story
    model['selected_concept_id'] = None
    assert '<ol class="experience-storyboard"' not in html_export.presentation_html(model)
