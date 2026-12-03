"""Standalone, revision-bound HTML proposals and presentations.

Input statements and machine checks remain unapproved planning material.
"""
from __future__ import annotations
from html import escape
from math import isfinite

from exhibit_font import portable_font_css
from engine import render_svg, validate
from route_selection import route_notes


def _h(value):
    return escape(str(value), quote=True)


def _text(value, missing='미입력 · 확인 필요'):
    return _h(value if value is not None and str(value).strip() else missing)


def _number(value, places=2):
    """Format display values only; retain one or two decimals, never change JSON."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        return '미확인'
    value = round(value, places)
    value = 0 if value == 0 else value
    result = f'{value:,.{places}f}'
    if places > 1:
        result = result.rstrip('0')
        if result.endswith('.'):
            result += '0'
    return result


LABELS = {
    'assumed_not_surveyed': '가정 형상 · 미실측',
    'drawing_imported_unverified': '가져온 도면 · 미검증',
    'surveyed_unapproved': '실측 기록 · 미승인',
    'surveyed_approved': '실측 승인 기록 있음 · 기획·시공 승인과 별개',
    'concept_unapproved': '컨셉 초안 · 미승인',
    'concept_assumed': '컨셉 가정',
    'concept_computed_not_approved': '컨셉 계산값 · 미승인',
    'user_supplied_unverified': '사용자 제공 · 미검증',
    'source_unverified': '출처 미검증',
    'assumed': '가정값',
    'error': '오류', 'review': '검토 필요', 'warning': '주의', 'info': '참고',
    'blocker': '진행 차단', 'important': '중요', 'advice': '권고',
    'expert_review': '전문가 검토',
    'experience': '관람 경험', 'evidence': '기획 근거',
    'circulation': '관람 동선', 'delivery': '제작·실행',
    'message_clarity': '브랜드 메시지 명확성',
    'audience_fit': '관람객 적합성',
    'experience_sequence': '내러티브·경험 순서',
    'spatial_feasibility': '공간·운영 실현 가능성',
    'consistent_with_source': '출처와 일치한다고 보고',
    'conflicting': '출처와 상충한다고 보고',
    'insufficient_evidence': '근거 불충분',
    'unknown': '미확인', 'permission_required': '사용 허가 필요',
    'reviewer_reports_permission': '검토자가 사용 허가를 보고',
    'restricted': '사용 제한',
}


def _label(value):
    return _text(LABELS.get(value, value))


def _title(brief, chosen):
    return (brief.get('title') or (chosen or {}).get('title') or
            brief.get('goal') or '전시 공간 기획 제안')


def _concept_subtitle(chosen, title):
    if not chosen:
        return '<p class="concept-subtitle muted">컨셉 선택 전</p>'
    # A legacy document may already use the concept title as its main title.
    name = chosen.get('title')
    detail = name if name and name != title else chosen.get('id', '미승인 초안')
    return '<p class="concept-subtitle"><span>선택한 컨셉</span> ' + _h(detail) + '</p>'


def _prose(value, missing='미입력 · 확인 필요'):
    if isinstance(value, list):
        return ('<ul class="input-list">' + ''.join('<li>' + _text(item) + '</li>' for item in value) + '</ul>'
                if value else '<p class="preserve muted">' + _h(missing) + '</p>')
    return '<p class="preserve">' + _text(value, missing) + '</p>'


def _assumptions(site, brief, chosen):
    concept = chosen or {}
    items = [
        ('현장 자료·형상 근거', site.get('evidence')),
        ('공간·운영 제약', brief.get('constraints')),
        ('출입·동선 전제', concept.get('portal_note')),
        ('컨셉 가정', concept.get('assumptions')),
        ('제작 전 확인', concept.get('production_caveat')),
    ]
    return ('<p class="small">현장 자료 상태: ' + _label(site.get('status')) +
            '. 아래 내용은 입력된 근거와 기획 전제이며, 독립 검증이나 승인을 뜻하지 않습니다.</p>' +
            '<dl class="assumption-list">' + ''.join(
                '<div><dt>' + label + '</dt><dd>' + _prose(value) + '</dd></div>'
                for label, value in items) + '</dl>')


def _row(headers, cells):
    """Cells are escaped text or HTML assembled by this module, never raw input."""
    return '<tr>' + ''.join('<td data-label="' + _h(label) + '"><span class="cell-value">' + cell + '</span></td>'
                           for label, cell in zip(headers, cells)) + '</tr>'


def _table(headers, rows, empty):
    return ('<table><thead><tr>' + ''.join('<th scope="col">' + _h(h) + '</th>' for h in headers) +
            '</tr></thead><tbody>' + (''.join(rows) or '<tr><td colspan="' + str(len(headers)) +
            '">' + _h(empty) + '</td></tr>') + '</tbody></table>')


def _source(ref):
    value = _text(ref.get('source'))
    url = ref.get('source_url') or ''
    if url.startswith('https://'):
        value += ' · <a href="' + _h(url) + '" target="_blank" rel="noopener noreferrer">원문 링크</a>'
    return value


CSS = '''
:root{color-scheme:light;--paper:#f9f8f5;--ink:#201f1c;--muted:#54534d;--line:#ccc9c0;--accent:#302f2b;--mint:#5e5a4d}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);font:16px/1.65 ExhibitPretendard,'Pretendard','Apple SD Gothic Neo','Malgun Gothic','Segoe UI',sans-serif;color:var(--ink)}
body svg text{font-family:inherit}
h1,h2,h3,p,li,dt,dd,td,th,small,a{overflow-wrap:anywhere}h1,h2,h3,p,dd,li,td{word-break:keep-all}p{margin:8px 0 18px}a{color:#49463d;text-underline-offset:3px}button,a:focus-visible{outline-offset:4px}
header{padding:16px 4vw;background:#20201e;color:#f8f6f0;display:flex;align-items:center;justify-content:space-between;gap:16px;position:sticky;top:0;z-index:2}header .logo{font-size:13px;font-weight:750}nav{display:flex;flex-wrap:wrap;gap:16px}nav a{color:#dedbd2;text-decoration:none;font-size:13px}
.container{max-width:1180px;margin:auto;padding:32px 38px 64px}.hero{border-block:2px solid var(--ink);padding:40px 0 36px;background:var(--paper)}.kicker{color:var(--accent);font-weight:750;font-size:12px}.hero h1{font-size:clamp(32px,4.5vw,64px);font-weight:750;line-height:1.25;letter-spacing:-.04em;max-width:980px;margin:16px 0}.lede{font-size:18px;color:var(--muted);max-width:920px;white-space:pre-wrap}.concept-subtitle{font-size:20px;font-weight:650;line-height:1.45}.concept-subtitle span{font-size:12px;font-weight:500;color:var(--muted);display:block;margin-bottom:4px}.tag{display:inline-block;border:1px solid #bfb9a9;border-radius:2px;padding:6px 10px;font-size:12px;color:#514b3d}
section.doc{padding:36px 0;border-bottom:1px solid var(--line);scroll-margin-top:82px}h2{font-size:clamp(24px,3vw,32px);font-weight:700;line-height:1.3;margin:0 0 20px}h3{margin:0 0 8px;font-size:16px}.subtitle{font-size:12px;color:var(--muted);margin-bottom:8px}
.panel{min-width:0;border:1px solid var(--line);background:#fff;border-radius:2px;padding:20px}.spaced{margin-top:16px}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.cards .panel{margin:0;padding:16px 20px}.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.big{font-size:28px;font-weight:700;letter-spacing:-.03em;font-variant-numeric:tabular-nums}.small,small{font-size:13px;color:var(--muted)}.muted{color:var(--muted)}.preserve,.input-list li{white-space:pre-wrap}.input-list{margin:0;padding-left:20px}.input-list li+li{margin-top:8px}
.assumption-list{margin:16px 0 0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 28px}.assumption-list>div{min-width:0;padding:16px 0;border-top:1px solid var(--line)}dt{font-size:14px;font-weight:700}dd{margin:8px 0 0}dd p:last-child{margin-bottom:0}.plan{background:#292825;padding:6px;border-radius:2px}.plan svg{width:100%;height:auto;display:block}[data-route-scope]{display:block;margin:12px 0 20px}[data-route-scope] p{margin:4px 0}
table{border-collapse:collapse;width:100%;font-size:14px;table-layout:fixed}th{text-align:left;color:var(--muted);font-size:12px;font-weight:650;padding:10px 8px;border-bottom:1px solid var(--line)}td{padding:12px 8px;border-bottom:1px solid var(--line);vertical-align:top;white-space:pre-wrap;font-variant-numeric:tabular-nums}td:first-child{font-weight:650}tbody tr:last-child td{border-bottom:0}td:before{display:none}.warning{background:#ede8db;border-left:3px solid var(--accent);padding:14px 18px;margin:20px 0;border-radius:4px;color:#463f30}footer{padding:24px 4vw;color:var(--muted);font-size:12px;overflow-wrap:anywhere}
button{background:var(--accent);border:0;border-radius:2px;padding:10px 14px;color:white;font-family:inherit;font-size:14px;font-weight:650;line-height:1.4;cursor:pointer}button:disabled{opacity:.45;cursor:default}
@media screen and (max-width:760px){.container{padding:20px 17px 40px}.cards,.grid2,.assumption-list{grid-template-columns:1fr}header{position:static;padding:14px 17px;flex-wrap:wrap}header .logo{flex:1}nav{display:none}.hero{padding:12px 0 24px}.panel{padding:16px}.hero h1{font-size:30px}.concept-subtitle{font-size:18px}.cards{gap:8px}.cards .panel{padding:12px 16px}.big{font-size:24px}section.doc{padding:28px 0}
table,tbody,tr,td{display:block;width:100%}thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}tr{padding:10px 0;border-bottom:1px solid var(--line)}tr:last-child{border-bottom:0}td,tbody tr:last-child td{border:0;padding:5px 0;display:grid;grid-template-columns:76px minmax(0,1fr);gap:12px}td:before{content:attr(data-label);display:block;font-size:12px;font-weight:500;color:var(--muted)}td[colspan]{display:block}td[colspan]:before{display:none}.plan{padding:2px}}
.visit-feature{border-left:4px solid #a38b69;padding:0 18px;margin:24px 0 18px}.visit-feature small{font-weight:650;color:#564936}.visit-feature h2{margin:4px 0;font-size:clamp(24px,3vw,36px)}.visit-feature p{margin:0}.visit-flow h3{font-size:16px;margin:12px 0 8px}.visit-flow ol{list-style:none;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));padding:0;margin:0;border-block:1px solid var(--line)}.visit-flow li{padding:10px 8px;border-inline-end:1px solid var(--line);overflow-wrap:anywhere}.visit-flow li small,.visit-flow li strong{display:block}.visit-flow li small{font-size:11px;color:#564936}.visit-flow .main-stop{background:#ded0bc;border-bottom:3px solid #665540}.visit-flow,.visit-feature{break-inside:avoid}@media screen and (max-width:760px){.visit-flow ol{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media print{@page{size:A4;margin:14mm}html{scroll-behavior:auto}body{background:#fff;font-size:10pt}header{position:static;background:#fff;color:var(--ink);padding:0 0 6mm;border-bottom:1px solid var(--line)}nav,button{display:none}.container{max-width:none;padding:0}.hero{padding:8mm 0}.hero h1{font-size:28pt}h2{font-size:20pt}section.doc{padding:8mm 0;break-inside:auto}.panel{padding:4mm;background:#fff}h2,h3,dt{break-after:avoid}.plan{break-inside:avoid}table{font-size:9pt}thead{display:table-header-group}tr{break-inside:avoid}td,th{padding:3mm 2mm}.assumption-list{display:block}.assumption-list>div{padding:4mm 0}.warning{break-inside:avoid}.hero .lede{font-size:11pt}.hero p,.panel p{margin:2mm 0}.hero .visit-feature{margin:4mm 0}.hero .visit-feature h2{font-size:17pt}.hero .visit-flow ol{margin-bottom:1mm}.hero h1{margin:3mm 0}.cards .panel{padding:3mm}.assumption-list>div{padding:2mm 0}.plan svg{max-height:154mm}section.doc{padding:4mm 0}.doc td,.doc th{padding:2mm}.warning{margin:3mm 0;padding:3mm}.panel{padding:3mm}footer{padding:2mm 0}.tag{white-space:normal}}
'''


def _data(model):
    report = validate(model)
    brief = model.get('brief') or {}
    chosen = next((c for c in model.get('concept_options', [])
                   if c.get('id') == model.get('selected_concept_id')), None)
    return report, model['zones'], model['assets'], model['site'], brief, chosen


def report_html(model):
    """HTML is the source; printable PDF is an optional browser-derived artifact."""
    r, zones, assets, site, brief, chosen = _data(model)
    title = _title(brief, chosen)
    zheaders = ('존', '경험·핵심 메시지', '배치 면적', '분류 코드')
    zrows = [_row(zheaders, (_h(z['id']) + ' — ' + _h(z['name']), _text(z['message']),
                            _number(z['intended_area_m2'], 1) + ' ㎡', _h(z['code']))) for z in zones]
    aheaders = ('전시품', '관련 존', '폭 × 깊이 × 높이 (m)', '근거 상태')
    arows = [_row(aheaders, (_h(a['id']), _h(a['zone_id']),
                            ' × '.join(_number(d) for d in a['dimensions_m']),
                            _label(a['status']))) for a in assets]
    iheaders = ('심각도', '대상', '검사 코드', '검사 결과')
    issues = [_row(iheaders, (_label(i['severity']), _h(i['entity']), _h(i['code']),
                             _h(i['message']))) for i in r['issues']]
    plan = render_svg(model, r, standalone=False)
    scope_html = '<div class="small" data-route-scope>' + ''.join(
        '<p>' + _h(note) + '</p>' for note in route_notes(model)) + '</div>'
    cad_review = site.get('cad_review') or {}
    cad_html = ''
    if cad_review:
        accepted = ', '.join(cad_review.get('accepted_door_ids', [])) or '없음(모두 차단)'
        cad_html = (f'<div class="panel spaced"><h3>CAD 벽·개구부 검토 이력</h3>'
                    f'<p>도면 검토 상태: {_text(cad_review.get("state"))} · 채택 개구부: {_h(accepted)}</p>'
                    f'<p class="small">벽 기하 검토에 한정되며 실제 문 폭·피난·방화·구조·접근성 승인 아님. '
                    f'도면 근거: {_text(site.get("evidence"))}</p></div>')
    refs = model.get('reference_evidence') or []
    rheaders = ('자료 ID', '레퍼런스', '출처', '사용자 관찰', '관련 존')
    source_rows = [_row(rheaders, (_h(x['id']), _h(x['title']), _source(x),
                                  _h(x['observation']), _h(x.get('zone_id') or '전체'))) for x in refs]
    evidence_html = ('<div class="panel"><p class="small">다음 레퍼런스는 사용자가 입력한 자료입니다. '
                     '출처·권리·사실 관계는 독립 검증되지 않았으며, 기획 결정을 자동 승인하지 않습니다.</p>' +
                     _table(rheaders, source_rows, '입력된 레퍼런스가 없습니다.') + '</div>')
    check = model.get('planning_review') or {}
    cheaders = ('수준', '검토 축', '코드', '관찰', '다음 조치')
    check_rows = [_row(cheaders, (_label(f['severity']), _label(f['axis']), _h(f['code']),
                                 _h(f['observation']), _h(f['action']))) for f in check.get('findings', [])]
    review_html = ('<div class="panel spaced"><h3>기획 근거·스토리 일관성 점검</h3>'
                   '<p class="small">규칙 기반 검토 · 리비전 ' + _h(check.get('source_revision', '기록 없음')) +
                   ' · 승인 전 · 실제 브랜드·시장·UX 조사 아님</p>' +
                   _table(cheaders, check_rows, '기획 크리틱 미실행') + '</div>')
    hheaders = ('자료 ID', '대조 결과', '권리 보고', '검토자', '판단 근거')
    human_rows = [_row(hheaders, (_h(x['reference_id']), _label(x['source_fidelity']),
                                 _label(x['rights_status']), _h(x['reviewer']), _h(x['rationale'])))
                  for x in model.get('human_source_reviews') or []]
    human_html = ('<div class="panel spaced"><h3>출처 대조 및 이용권 검토 이력</h3>'
                  '<p class="small">사용자 또는 검토자의 수동 진술입니다. 독립적인 출처 사실 검증이나 '
                  '저작권 허가증을 대체하지 않습니다.</p>' +
                  _table(hheaders, human_rows, '수동 대조 기록 없음') + '</div>')
    expert_cards = []
    eheaders = ('평가 축', '점수 (1–5)', '판단 근거')
    for x in model.get('expert_reviews') or []:
        rows = [_row(eheaders, (_label(axis), _h(score), _h(x['axis_rationales'][axis])))
                for axis, score in x['axis_ratings'].items()]
        expert_cards.append('<div class="panel spaced"><h3>' + _h(x['concept_id']) + ' · ' +
                            _h(x['reviewer']) + '</h3><p class="small">인간의 주관적 BX 평가. '
                            '1=부족, 3=혼재, 5=검토자 기준 충분한 근거(객관적 인증 아님).</p>' +
                            _table(eheaders, rows, '평가 기록 없음') + '<p><b>수정 권고:</b> ' +
                            _h(x['recommended_revision']) + '</p></div>')
    expert_html = ''.join(expert_cards) or '<p class="small">전문 기획자/검토자의 평가가 아직 기록되지 않았습니다.</p>'
    story = '<p class="small">컨셉이 선택되지 않았습니다.</p>'
    if chosen:
        story = ('<p><b>선택한 스토리라인:</b> ' + _h(' → '.join(chosen['sequence'])) +
                 ' · <b>중심 존:</b> ' + _h(chosen['hero_zone_id']) + '</p>' +
                 '<h3>기대 효과에 대한 가설</h3>' + _prose(chosen.get('impact_hypothesis')) +
                 '<p class="small">기획 가설이며 실제 관람객 행동이나 성과를 검증한 결과가 아닙니다.</p>')
    journey = model.get('experience_review') or {}
    journey_html = ''
    if journey.get('status') == 'computed_proxy':
        journey_html = (f'<div class="panel spaced"><h3>관람 시퀀스 · 이동거리 계산</h3>'
                        f'<p>{"선택한 컨셉 기준" if chosen else "입력 관람 순서 기준"}: '
                        f'{_h(" → ".join(journey["sequence"]))}</p><p>예상 이동거리 '
                        f'<b>{_number(journey["itinerary_length_m"])} m</b> · 반복 이동 구간 '
                        f'<b>{_number(journey["repeated_segment_length_m"])} m</b> '
                        f'({_number(journey["repeated_travel_pct"])}%)</p>'
                        '<p class="small">존 접근 지점 간 최단 경로를 기준으로 계산한 개념 지표입니다. '
                        '실제 방문 순서·시야·체류·혼잡·피난·접근성은 검증되지 않았습니다.</p></div>')
    by_id = {z['id']: z for z in zones}
    sequence = (chosen or {}).get('sequence') or journey.get('sequence') or model.get('visitor_sequence') or []
    hero_id = (chosen or {}).get('hero_zone_id')
    hero_zone = by_id.get(hero_id)
    stops = ''.join('<li' + (' class="main-stop"' if zid == hero_id else '') + '><small>' +
                    f'{i:02d} · ' + _h(zid) + '</small><strong>' + _h(by_id[zid].get('name') or zid) +
                    '</strong></li>' for i, zid in enumerate(sequence, 1) if zid in by_id)
    feature = ('<div class="visit-feature"><small>대표 경험 · ' + _h(hero_id) + '</small><h2>' +
               _h(hero_zone['name']) + '</h2><p>' + _h(hero_zone.get('message') or '') + '</p></div>') if hero_zone else ''
    distance = (' · ' + _number(journey['itinerary_length_m']) + ' m 계산값') if journey.get('status') == 'computed_proxy' else ''
    visit = (feature + '<div class="visit-flow"><h3>관람 동선' + distance + '</h3><ol>' +
             stops + '</ol></div>') if stops else feature
    overview = (f'<div class="cards"><div class="panel"><div class="kicker">입력 현장 면적</div>'
                f'<div class="big">{_number(site["nominal_area_m2"], 1)} ㎡</div>'
                f'<div class="small">{_label(site["status"])}</div></div><div class="panel">'
                f'<div class="kicker">배치 존</div><div class="big">{len(zones)}개</div>'
                '<div class="small">제안 배치 · 미승인</div></div><div class="panel">'
                f'<div class="kicker">기하 검사</div><div class="big">오류 {_h(r["errors"])}건</div>'
                f'<div class="small">추가 검토 {_h(r.get("review_items", 0))}건 · 구현된 규칙에 한함</div></div></div>')
    return f'''<!doctype html><html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{_h(title)} · Exhibit OS</title><style>{portable_font_css()}{CSS}</style></head><body>
<header><div class="logo">EXHIBIT OS · 전시 기획 제안서</div><nav aria-label="문서 목차"><a href="#brief">브리프</a><a href="#assumptions">설계 전제</a><a href="#plan">공간</a><a href="#evidence">근거</a><a href="#review">검토</a></nav><button onclick="window.print()">인쇄 / PDF</button></header><main class="container">
<div class="hero"><div class="kicker">전시 공간 기획안 · {_h(model['case_id'])} · 리비전 {_h(model['revision'])}</div><h1>{_h(title)}</h1>{_concept_subtitle(chosen, title)}<p class="lede">{_text((chosen or {}).get('spatial_thesis'), '구조화된 공간 조건과 경험 메시지에서 생성된 미승인 기획 초안')}</p><span class="tag">미승인 컨셉 · 시공용 아님 · 기획자·전문가 확인 필요</span>{visit}</div>
<section class="doc" id="brief"><h2>프로젝트 목적과 검증 범위</h2><div class="grid2"><div class="panel"><h3>브랜드 / 의뢰인</h3>{_prose(brief.get('brand'))}<h3>목표</h3>{_prose(brief.get('goal'))}<h3>관람 경험</h3>{_prose(brief.get('experience'))}</div><div class="panel"><h3>관람객</h3>{_prose(brief.get('audience'))}<h3>표현 방향</h3>{_prose(brief.get('tone'))}<h3>예산</h3>{_prose(brief.get('budget'), '미확정')}<h3>일정</h3>{_prose(brief.get('schedule'), '미확정')}</div></div><p class="warning">배치 자동 생성은 기하 개념을 검토하는 도구입니다. 도면 실측, 규정 적용, 피난·접근성, 구조·전기 및 로봇 안전의 적합 판정을 제공하지 않습니다.</p>{overview}</section>
<section class="doc" id="assumptions"><h2>설계 전제와 확인할 조건</h2>{_assumptions(site, brief, chosen)}</section>
<section class="doc" id="plan"><h2>공간 구성과 관람 동선</h2><div class="plan">{plan}</div>{scope_html}<p class="small">존의 외곽·장비·제안 동선은 같은 구조화된 리비전 {_h(model['revision'])} 데이터에서 생성됩니다. 방향·인접·시야는 현장 적용 전 검증이 필요합니다.</p><div class="panel">{_table(zheaders, zrows, '배치 존 없음')}</div>{journey_html}{cad_html}</section>
<section class="doc" id="evidence"><h2>레퍼런스·스토리라인 근거</h2>{story}{evidence_html}{human_html}</section>
<section class="doc" id="assets"><h2>전시품 구성 및 크기 가정</h2><div class="panel">{_table(aheaders, arows, '배치 전시품 없음')}</div></section>
<section class="doc" id="review"><h2>크리틱과 후속 검증</h2><p>문제의 심각도와 원본 ID를 함께 기록합니다. 오류 0건은 현재 계산 범위에서만 유효합니다. 기록된 관찰과 판단의 원문은 그대로 보존합니다.</p><div class="panel">{_table(iheaders, issues, '현재 검사 범위에서 보고된 문제 없음')}</div>{review_html}<h3 class="spaced">기획자 컨셉별 평가 이력</h3>{expert_html}<p class="warning">대외 제출 전 기획자 승인 및 관련 분야 전문가 검토가 필요합니다. 자동 생성 결과를 승인된 시공도면으로 사용하지 마세요.</p></section>
</main><footer>EXHIBIT OS · 프로젝트 {_h(model['project_id'])} · {_h(model['case_id'])} · 리비전 {_h(model['revision'])} · 구조화된 공간 모델에서 생성한 HTML 원본</footer></body></html>'''


def presentation_html(model):
    """All slides are readable without scripts; JavaScript enhances slide navigation."""
    r, zones, assets, site, brief, chosen = _data(model)
    title = _title(brief, chosen)
    svg = render_svg(model, r, standalone=False)
    scope_html = '<div class="small" data-route-scope>' + ''.join(
        '<p>' + _h(note) + '</p>' for note in route_notes(model)) + '</div>'
    refs = model.get('reference_evidence') or []
    checks = (model.get('planning_review') or {}).get('findings', [])
    story = _h(' → '.join(chosen['sequence']) if chosen else '컨셉 선택 전')
    zone_by_id = {zone['id']: zone for zone in zones}
    hero_id = (chosen or {}).get('hero_zone_id')
    scenes = ''.join(
        '<li' + (' class="is-hero"' if zid == hero_id else '') + '>'
        + f'<span class="storyboard-index">{index:02d} · ' + _h(zid) + '</span>'
        + '<h3>' + _h(zone_by_id[zid].get('name') or zid) + '</h3>'
        + '<p>' + _h(zone_by_id[zid].get('message') or '경험 설명 미입력') + '</p>'
        + ('<small>대표 경험 장소 · 실제 관람 검증 전</small>' if zid == hero_id else '')
        + '</li>'
        for index, zid in enumerate((chosen or {}).get('sequence') or [], 1) if zid in zone_by_id
    )
    story_visual = ('<ol class="experience-storyboard" aria-label="계획된 관람 장면과 해당 존">' + scenes + '</ol>'
                    if scenes else '<p class="bigp">' + story + '</p>')
    review_summary = _h(' / '.join(x['code'] for x in checks) or '검토 미실행')
    reviewer_summary = _h(f'출처 수동 대조 {len(model.get("human_source_reviews") or [])}건 · '
                         f'기획자 평가 {len(model.get("expert_reviews") or [])}건')
    reference_list = '<ul class="reference-list">' + ''.join(
        '<li><b>' + _h(x['id']) + ' · ' + _h(x['title']) + '</b><p class="small">' + _source(x) +
        '</p>' + _prose(x['observation']) + '</li>' for x in refs) + '</ul>' if refs else '<p>입력된 레퍼런스가 없습니다.</p>'

    def slide(kind, heading, content):
        return '<section class="slide" data-slide-kind="' + kind + '"><h2>' + heading + '</h2>' + content + '</section>'

    slides = [
        '<section class="slide" data-slide-kind="cover"><div class="kicker">EXHIBIT OS · 전시 공간 기획안</div>'
        '<h1>' + _h(title) + '</h1>' + _concept_subtitle(chosen, title) +
        '<p class="lede">' + _text((chosen or {}).get('spatial_thesis'), '공간 조건과 관람 경험을 검토하는 기획 초안') +
        '</p><small>' + _h(model['case_id']) + ' · 리비전 ' + _h(model['revision']) +
        ' · 미승인 컨셉 · 시공용 아님</small></section>',
        slide('brief', '어떤 경험을 제안하는가', '<div class="brief-lead">' + _prose(brief.get('goal')) +
              '</div><dl class="assumption-list">' + ''.join('<div><dt>' + label + '</dt><dd>' + _prose(brief.get(key)) + '</dd></div>'
              for key, label in [('brand', '브랜드 / 의뢰인'), ('audience', '관람객'), ('experience', '관람 경험'),
                                 ('tone', '표현 방향'), ('budget', '예산'), ('schedule', '일정')]) + '</dl>'),
        slide('assumptions', '설계 전제와 확인할 조건', _assumptions(site, brief, chosen)),
        slide('plan', '공간 배치와 동선', '<div class="slideplan">' + svg + '</div><small>' +
              _number(site['nominal_area_m2'], 1) + f' ㎡ · {len(zones)}개 존 · {len(assets)}개 전시품</small>' + scope_html),
    ]
    # Pagination retains every zone and keeps the normal desktop slide readable.
    for start in range(0, len(zones), 8):
        tiles = ''.join('<article><b>' + _h(z['id']) + '</b><span>' + _h(z['name']) + '</span>' +
                        '<small>' + _number(z['intended_area_m2'], 1) + ' ㎡</small>' +
                        _prose(z.get('message')) + '</article>' for z in zones[start:start + 8])
        suffix = f' · {start + 1}–{min(start + 8, len(zones))} / {len(zones)}' if len(zones) > 8 else ''
        slides.append(slide('zones', '경험 존 구성' + suffix, '<div class="tilegrid">' + tiles + '</div>'))
    slides.extend([
        slide('story', '스토리 순서와 기획 가설', story_visual + '<h3>기대 효과에 대한 가설</h3>' +
              _prose((chosen or {}).get('impact_hypothesis')) + '<small>실제 관람객 행동이나 성과를 검증한 결과가 아닙니다.</small>'),
        slide('evidence', '레퍼런스와 근거 상태', '<p>' + _h(f'사용자 제공 레퍼런스 {len(refs)}건') +
              ' · 독립 검증되지 않음</p>' + reference_list + '<p>' + reviewer_summary +
              '</p><small>출처 대조와 기획자 평가는 사람의 검토 기록이며 사실·권리·안전의 인증이 아닙니다.</small>'),
        slide('review', '검사 결과와 남은 확인', '<p class="bigp">기하 오류 ' + _h(r['errors']) + '건 · 검토 ' +
              _h(r.get('review_items', 0)) + '건</p><p>기획 점검: ' + review_summary + '</p><p>' +
              reviewer_summary + '</p><p>도면 실측·피난·접근성·전기·안전·저작권·실기기 확보는 별도 확인 항목입니다.</p>'
              '<small>기하 검사 통과는 시공·법규 적합 판정이 아닙니다.</small>'),
        slide('next', '전문가 검증과 승인 후 확정', '<p class="bigp">관람 경험의 논리 · 공간의 실제 제약 · 제작·권리 조건을 함께 확인합니다.</p>'
              '<small>미승인 컨셉 · 시공용 아님 · 리비전 ' + _h(model['revision']) + '</small>'),
    ])
    return '''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>''' + _h(title) + ''' · Exhibit OS</title><style>''' + portable_font_css() + CSS + '''
body{background:#d7d4ca;color:#272622}.slide{display:flex;width:min(1280px,100%);min-height:calc(100svh - 76px);margin:auto;padding:clamp(24px,4.5vw,64px);flex-direction:column;justify-content:center;background:#f5f3ec}body.deck-ready{padding-bottom:76px}body.deck-ready .slide{display:none}body.deck-ready .slide.active{display:flex}.slide h1{font-size:clamp(32px,4.6vw,64px);font-weight:750;line-height:1.2;letter-spacing:-.04em;margin:20px 0}.slide h2{font-size:clamp(26px,3.2vw,44px)}.slide h3{margin-top:16px}.slide p{font-size:clamp(15px,1.5vw,20px);color:#3e3c35}.slide .small,.slide small,.slide .muted,.slide .concept-subtitle span{font-size:13px;color:#625e53}.slide a{color:#47443a}.slide .kicker{color:#605c4e}.slide .concept-subtitle{font-size:clamp(20px,2.2vw,28px);font-weight:650}.slide .bigp,.brief-lead p{font-size:clamp(22px,2.5vw,36px)}.slide .assumption-list>div{border-color:#bcb7a9}.slide .assumption-list p,.slide .input-list{font-size:16px}.slideplan{width:100%;margin:8px 0 16px}.slideplan svg{height:auto;width:100%;max-height:62vh;display:block}.tilegrid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.tilegrid article{padding:16px;border:1px solid #bcb7a9;border-radius:2px;display:flex;flex-direction:column;min-width:0}.tilegrid article small{margin-top:5px}.tilegrid article p{font-size:14px;margin:12px 0 0}.reference-list{padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.reference-list li{min-width:0;padding-top:16px;border-top:1px solid #bcb7a9}.reference-list p{font-size:16px}.reference-list b{font-size:16px}#controls{position:fixed;right:16px;bottom:12px;max-width:calc(100% - 32px);background:#f5f3ec;border:1px solid #bcb7a9;border-radius:2px;padding:6px;display:none;gap:6px;align-items:center;color:var(--ink);z-index:10}body.deck-ready #controls{display:flex}#controls button{background:#302f2c;min-width:40px;min-height:40px}#controls span{font-size:13px;min-width:44px;text-align:center}.navigation-hint{margin-right:8px;font-size:12px;color:#625e53}
.experience-storyboard{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));list-style:none;margin:18px 0 12px;padding:0;border-top:2px solid #413b33;border-left:1px solid #bcb7a9}
.experience-storyboard li{display:flex;min-width:0;min-height:155px;flex-direction:column;gap:8px;padding:15px 18px;border-right:1px solid #bcb7a9;border-bottom:1px solid #bcb7a9}
.experience-storyboard .is-hero{background:#ddd4c5}
.experience-storyboard .storyboard-index{font:650 13px var(--font-mono);color:#61594c}
.experience-storyboard h3{margin:0;font-size:19px;line-height:1.35}
.experience-storyboard li p{margin:0;font-size:13px;line-height:1.48;overflow-wrap:anywhere}
.experience-storyboard li small{margin-top:auto;font-size:11px;color:#564936}
@media print{.experience-storyboard li{min-height:0;padding:2.5mm 3mm;gap:1mm}.experience-storyboard li p{font-size:10pt}.experience-storyboard h3{font-size:13pt}.experience-storyboard{margin:3mm 0}}
@media screen{.slide[data-slide-kind=cover]{background:#242321;color:#faf8f2;border-left:12px solid #bcb298}.slide[data-slide-kind=cover] :is(p,small,.kicker,.concept-subtitle span){color:#ddd8c9}.slide[data-slide-kind=cover] h1{max-width:18ch;font-size:clamp(38px,6vw,88px)}.slide:not([data-slide-kind=cover]) h2{border-top:2px solid currentColor;padding-top:18px}}
@media screen and (max-width:760px){.slide{min-height:calc(100svh - 76px);padding:24px 20px;justify-content:flex-start}.slide h1{font-size:34px}.slide h2{font-size:28px}.tilegrid,.reference-list{grid-template-columns:1fr}.slideplan svg{max-height:none}.slide .assumption-list p,.slide .input-list{font-size:15px}.navigation-hint{display:none}#controls{left:50%;right:auto;transform:translateX(-50%);width:max-content}.slide .bigp{font-size:24px}}
@media print{@page{size:landscape;margin:12mm}body,body.deck-ready{background:#fff;color:var(--ink);padding:0}.slide,.slide.active,body.deck-ready .slide,body.deck-ready .slide.active{display:block;width:100%;min-height:0;height:auto;padding:0;overflow:visible;background:#fff;break-after:page}.slide:last-child{break-after:auto}.slide h1{font-size:32pt}.slide h2{font-size:24pt}.slide p,.slide .small,.slide small,.slide .muted,.slide .concept-subtitle span{color:var(--ink)}.slide p{font-size:12pt}.slide .bigp,.brief-lead p{font-size:22pt}.slide a{color:#49463d}.slide .kicker{color:var(--accent)}.slide .assumption-list{display:block}.slide .assumption-list>div,.tilegrid article,.reference-list li{border-color:var(--line)}.slide .assumption-list p,.slide .input-list{font-size:11pt}.slideplan{break-inside:avoid}.slideplan svg{max-height:145mm}.tilegrid{grid-template-columns:repeat(4,minmax(0,1fr))}.tilegrid article,.reference-list li{break-inside:avoid}.reference-list{display:block}.reference-list li{margin-bottom:5mm}.reference-list p{font-size:11pt}#controls,body.deck-ready #controls{display:none}}
@media print{
 .slide[data-slide-kind=brief] .assumption-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2mm 5mm}
 .slide[data-slide-kind=brief] .assumption-list>div{padding:1mm 0;break-inside:avoid}
 .slide[data-slide-kind=brief] .assumption-list p{font-size:10pt;line-height:1.25}
 .slide[data-slide-kind=brief] .brief-lead p{font-size:15pt;line-height:1.3}
 .slide[data-slide-kind=plan] .slideplan svg{max-height:118mm}
}
</style></head><body><main id="deck">''' + ''.join(slides) + '''</main><nav id="controls" aria-label="발표 장표 이동"><span class="navigation-hint">← → 장표 이동 · 긴 내용은 아래로 스크롤</span><button id="previous" onclick="go(-1)" aria-label="이전 장표">←</button><span id="idx" aria-live="polite">1</span><button id="next" onclick="go(1)" aria-label="다음 장표">→</button><button onclick="window.print()">인쇄</button></nav><script>
const slides=[...document.querySelectorAll('.slide')];let idx=0;function go(d){idx=Math.min(slides.length-1,Math.max(0,idx+d));slides.forEach((s,i)=>s.classList.toggle('active',i===idx));document.querySelector('#idx').textContent=(idx+1)+' / '+slides.length;document.querySelector('#previous').disabled=idx===0;document.querySelector('#next').disabled=idx===slides.length-1;location.hash='slide-'+(idx+1);window.scrollTo(0,0)}document.addEventListener('keydown',e=>{if(['ArrowRight','PageDown'].includes(e.key)){e.preventDefault();go(1)}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(-1)}});document.body.classList.add('deck-ready');go(0);
</script></body></html>'''
