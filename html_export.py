"""Versioned, fully standalone HTML proposal and HTML presentation exports.
Always concept-only; never substitutes PDF/PPT authoring or professional site validation.
"""
from __future__ import annotations
from html import escape
from engine import render_svg,validate
from route_selection import route_notes


def _h(s):return escape(str(s),quote=True)

CSS='''
:root{color-scheme:light;--paper:#f5f4f0;--ink:#182332;--muted:#647383;--line:#d9dedf;--accent:#c3522f;--mint:#336d69;--serif:Georgia,'Noto Serif KR',serif}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);font:15px/1.65 'Segoe UI','Malgun Gothic',sans-serif;color:var(--ink)}
header{padding:20px 6vw;background:#152638;color:#eef4f4;display:flex;align-items:center;justify-content:space-between;gap:20px;position:sticky;top:0;z-index:2}header .logo{letter-spacing:.2em;font-size:12px;font-weight:850}nav a,header a{color:#d6e7e7;text-decoration:none;margin-left:16px;font-size:12px}
.container{max-width:1220px;margin:auto;padding:45px 38px 90px}.hero{border-bottom:1px solid var(--line);padding:40px 0 50px}.kicker{color:var(--accent);font-weight:800;letter-spacing:.17em;font-size:12px;text-transform:uppercase}.hero h1{font:650 clamp(38px,5vw,66px)/1.1 var(--serif);letter-spacing:-.05em;max-width:920px;margin:18px 0}.lede{font-size:18px;color:var(--muted);max-width:850px}.tag{display:inline-flex;border:1px solid #d7b3a5;border-radius:50px;padding:4px 12px;font-size:12px;color:#b55033;white-space:nowrap}
section.doc{padding:52px 0;border-bottom:1px solid var(--line)}h2{font:550 clamp(26px,3.5vw,39px)/1.15 var(--serif);margin:0 0 22px}h3{margin:0 0 6px;font-size:16px}.subtitle{font-size:12px;text-transform:uppercase;letter-spacing:.12em;color:var(--accent);font-weight:800;margin-bottom:12px}
.panel{border:1px solid var(--line);background:#fff;border-radius:14px;padding:25px}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}.big{font-size:36px;font-weight:760;letter-spacing:-.04em}.small{font-size:12px;color:var(--muted)}.muted{color:var(--muted)}
.plan{background:#0d1520;padding:6px;border-radius:14px;overflow:hidden}.plan svg{width:100%;height:auto;display:block}
table{border-collapse:collapse;width:100%;font-size:13px}th{text-align:left;color:var(--muted);letter-spacing:.08em;text-transform:uppercase;font-size:10px;padding:11px;border-bottom:1px solid var(--line)}td{padding:14px 11px;border-bottom:1px solid var(--line);vertical-align:top}td:first-child{font-weight:750}.warning{background:#fff2e6;border-left:4px solid var(--accent);padding:17px 20px;margin:20px 0;border-radius:8px;color:#65351b}footer{padding:35px 6vw;color:var(--muted);font-size:12px}
button{background:#c3522f;border:0;border-radius:7px;padding:10px 16px;color:white;font-weight:800;cursor:pointer}
@media(max-width:760px){.container{padding:25px 17px}.cards,.grid2{grid-template-columns:1fr}header{position:static}nav{display:none}table{display:block;overflow-x:auto}.hero{padding-top:20px}}
@media print{header{position:static}button{display:none}.container{max-width:none;padding:8mm}section.doc{page-break-inside:avoid}.plan{page-break-inside:avoid}body{background:#fff}section.doc{page-break-before:auto}}
'''


def _data(model):
    r=validate(model)
    zones=model['zones'];assets=model['assets'];site=model['site'];scenes=model.get('scenes',[])
    brief=model.get('brief') or {}
    chosen=next((c for c in model.get('concept_options',[]) if c.get('id')==model.get('selected_concept_id')),None)
    return r,zones,assets,site,scenes,brief,chosen


def report_html(model):
    """HTML is the source; printable PDF is an optional browser-derived artifact."""
    r,zs,assets,site,scenes,brief,chosen=_data(model)
    title=_h(brief.get('title') or (chosen['title'] if chosen else brief.get('goal','전시 공간 기획 제안')))
    zrows=''.join(f'<tr><td>{_h(z["id"])} — {_h(z["name"])}</td><td>{_h(z["message"])}</td><td>{z["intended_area_m2"]:.1f}㎡</td><td>{_h(z["code"])}</td></tr>' for z in zs)
    arows=''.join(f'<tr><td>{_h(a["id"])}</td><td>{_h(a["zone_id"])}</td><td>{_h(" × ".join(map(str,a["dimensions_m"])))}</td><td>{_h(a["status"])}</td></tr>' for a in assets)
    issues=''.join(f'<tr><td>{_h(i["severity"])}</td><td>{_h(i["entity"])}</td><td>{_h(i["code"])}</td><td>{_h(i["message"])}</td></tr>' for i in r['issues'][:30])
    plan=render_svg(model,r)
    scope_html='<div class="small" data-route-scope>'+''.join('<p>'+_h(note)+'</p>' for note in route_notes(model))+'</div>'
    cad_review=site.get('cad_review') or {}
    cad_html=''
    if cad_review:
        accepted=', '.join(cad_review.get('accepted_door_ids',[])) or '없음(모두 차단)'
        cad_html=(f'<div class="panel" style="margin-top:18px"><h3>CAD 벽·개구부 검토 이력</h3>'
          f'<p>도면 검토 상태: {_h(cad_review.get("state","미확인"))} · 채택 개구부: {_h(accepted)}</p>'
          f'<p class="small">벽 기하 검토에 한정되며 실제 문 폭·피난·방화·구조·접근성 승인 아님. 도면 근거: {_h(site.get("evidence","출처 미확인"))}</p></div>')
    refs=model.get('reference_evidence') or []
    source_rows=''.join(
        '<tr><td>'+_h(x['id'])+'</td><td>'+_h(x['title'])+
        '</td><td>'+_h(x['source'])+
        ((' · <a href="'+_h(x['source_url'])+'" target="_blank" rel="noopener noreferrer">원문 링크</a>')
         if x.get('source_url','').startswith('https://') else '')+
        '</td><td>'+_h(x['observation'])+'</td><td>'+_h(x.get('zone_id') or '전체')+'</td></tr>'
        for x in refs)
    evidence_html=('<div class="panel"><p class="small">다음 레퍼런스는 사용자가 입력한 자료입니다. '
        '출처·권리·사실 관계는 독립 검증되지 않았으며, 기획 결정을 자동 승인하지 않습니다.</p>'
        '<table><thead><tr><th>ID</th><th>레퍼런스</th><th>출처</th><th>사용자 관찰</th><th>관련 존</th></tr></thead><tbody>'+
        (source_rows or '<tr><td colspan="5">입력된 레퍼런스가 없습니다.</td></tr>')+
        '</tbody></table></div>')
    check=model.get('planning_review') or {}
    review_rows=''.join('<tr><td>'+_h(f['severity'])+'</td><td>'+_h(f['axis'])+
        '</td><td>'+_h(f['code'])+'</td><td>'+_h(f['observation'])+
        '</td><td>'+_h(f['action'])+'</td></tr>' for f in check.get('findings',[]))
    review_html=('<div class="panel" style="margin-top:18px"><h3>기획 근거·스토리 일관성 점검</h3>'
        '<p class="small">규칙 기반 검토 · Revision '+_h(check.get('source_revision','기록 없음'))+' · 승인 전 · 실제 브랜드·시장·UX 조사 아님</p>'
        '<table><thead><tr><th>수준</th><th>축</th><th>코드</th><th>관찰</th><th>다음 조치</th></tr></thead><tbody>'+
        (review_rows or '<tr><td colspan="5">기획 크리틱 미실행</td></tr>')+
        '</tbody></table></div>')
    human_checks=model.get('human_source_reviews') or []
    check_rows=''.join(
        '<tr><td>'+_h(x['reference_id'])+'</td><td>'+_h(x['source_fidelity'])+
        '</td><td>'+_h(x['rights_status'])+'</td><td>'+_h(x['reviewer'])+
        '</td><td>'+_h(x['rationale'])+'</td></tr>'
        for x in human_checks)
    human_html=(
        '<div class="panel" style="margin-top:16px"><h3>출처 대조 및 이용권 검토 이력</h3>'
        '<p class="small">사용자 또는 검토자의 수동 진술입니다. 독립적인 출처 사실 검증이나 저작권 허가증을 대체하지 않습니다.</p>'
        '<table><thead><tr><th>자료 ID</th><th>대조 결과</th><th>권리 보고</th><th>검토자</th><th>판단 근거</th></tr></thead><tbody>'+
        (check_rows or '<tr><td colspan="5">수동 대조 기록 없음</td></tr>')+
        '</tbody></table></div>')
    assessed=model.get('expert_reviews') or []
    expert_cards=''.join(
        '<div class="panel" style="margin-top:12px"><h3>'+_h(x['concept_id'])+
        ' · '+_h(x['reviewer'])+'</h3><p class="small">인간의 주관적 BX 평가. '
        '1=부족, 3=혼재, 5=검토자 기준 충분한 근거(객관적 인증 아님).</p>'+
        '<table><thead><tr><th>평가 축</th><th>1–5</th><th>판단 근거</th></tr></thead><tbody>'+
        ''.join('<tr><td>'+_h(axis)+'</td><td>'+_h(score)+
                '</td><td>'+_h(x['axis_rationales'][axis])+'</td></tr>'
                for axis,score in x['axis_ratings'].items())+
        '</tbody></table><p><b>수정 권고:</b> '+_h(x['recommended_revision'])+'</p></div>'
        for x in assessed)
    expert_html=expert_cards or '<p class="small">전문 기획자/검토자의 평가가 아직 기록되지 않았습니다.</p>'
    story=('<p><b>선택한 스토리라인:</b> '+_h(' → '.join(chosen['sequence']))+
           ' · <b>중심 존:</b> '+_h(chosen['hero_zone_id'])+'</p>'
           if chosen else '<p class="small">컨셉이 선택되지 않았습니다.</p>')
    journey=model.get("experience_review") or {}
    journey_html=""
    if journey.get("status")=="computed_proxy":
        route_label=_h(" → ".join(journey["sequence"]))
        journey_html=(f'<div class="panel" style="margin-top:18px"><h3>관람 시퀀스 · 이동거리 계산</h3>'
          f'<p>{"선택한 컨셉 기준" if chosen else "입력 관람 순서 기준"}: {route_label}</p><p>예상 이동거리 <b>{journey["itinerary_length_m"]}m</b> · '
          f'반복 이동 구간 <b>{journey["repeated_segment_length_m"]}m</b> ({journey["repeated_travel_pct"]}%)</p>'
          f'<p class="small">존 접근 지점 간 최단 경로를 기준으로 계산한 개념 지표입니다. 실제 방문 순서·시야·체류·혼잡·피난·접근성은 검증되지 않았습니다.</p></div>')
    overview=f'<div class="cards"><div class="panel"><div class="kicker">Site area</div><div class="big">{site["nominal_area_m2"]:,.1f}㎡</div><div class="small">도면·자료 상태: {_h(site["status"])}</div></div><div class="panel"><div class="kicker">Zones</div><div class="big">{len(zs)}</div><div class="small">제안 배치, 미승인</div></div><div class="panel"><div class="kicker">Geometry</div><div class="big">{r["errors"]} 오류</div><div class="small">추가 검토 {r.get("review_items",0)}건 · 구현된 규칙에 한함</div></div></div>'
    return f'''<!doctype html><html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · Exhibit OS</title><style>{CSS}</style></head><body>
<header><div class="logo">EXHIBIT OS / CONCEPT REPORT</div><nav><a href="#brief">브리프</a><a href="#plan">조닝</a><a href="#assets">전시품</a><a href="#review">검토</a></nav><button onclick="window.print()">인쇄 / PDF</button></header><main class="container">
<div class="hero"><div class="kicker">Concept proposal · {_h(model['case_id'])} · Revision {model['revision']}</div><h1>{title}</h1><p class="lede">{_h(chosen.get('spatial_thesis','구조화된 공간 조건과 경험 메시지에서 생성된 미승인 기획 초안') if chosen else '구조화된 공간 조건과 경험 메시지에서 생성된 미승인 기획 초안')}</p><span class="tag">NOT FOR CONSTRUCTION · HUMAN APPROVAL REQUIRED</span></div>
<section class="doc" id="brief"><div class="subtitle">01 — Brief & Metrics</div><h2>프로젝트 목적과 검증 범위</h2><div class="grid2"><div class="panel"><h3>브랜드 / 의뢰인</h3><p>{_h(brief.get('brand','확정되지 않음'))}</p><h3>목표</h3><p>{_h(brief.get('goal','브리프 미입력'))}</p></div><div class="panel"><h3>관람객</h3><p>{_h(brief.get('audience','정의 필요'))}</p><h3>예산·일정</h3><p>{_h(brief.get('budget','미확정'))} / {_h(brief.get('schedule','미확정'))}</p></div></div><p class="warning">배치 자동 생성은 기하 개념을 검토하는 도구입니다. 도면 실측, 규정 적용, 피난·접근성, 구조·전기 및 로봇 안전의 적합 판정을 제공하지 않습니다.</p>{overview}</section>
<section class="doc" id="plan"><div class="subtitle">02 — Spatial world model</div><h2>공간 구성과 관람 동선</h2><div class="plan">{plan}</div>{scope_html}<p class="small">존의 외곽·장비·제안 동선은 같은 구조화된 Revision {model['revision']} 데이터에서 생성됩니다. 방향·인접·시야는 현장 적용 전 검증이 필요합니다.</p><div class="panel"><table><thead><tr><th>Zone</th><th>Experience & Key message</th><th>Area</th><th>Code</th></tr></thead><tbody>{zrows}</tbody></table></div>{journey_html}{cad_html}</section>
<section class="doc" id="evidence"><div class="subtitle">03 — Evidence & Story</div><h2>레퍼런스·스토리라인 근거</h2>{story}{evidence_html}{human_html}</section>
<section class="doc" id="assets"><div class="subtitle">04 — Exhibit footprint</div><h2>전시품 구성 및 크기 가정</h2><div class="panel"><table><thead><tr><th>Asset</th><th>Zone</th><th>Dimensions m</th><th>Evidence status</th></tr></thead><tbody>{arows or '<tr><td colspan="4">배치 전시품 없음</td></tr>'}</tbody></table></div></section>
<section class="doc" id="review"><div class="subtitle">05 — Critique & Decision</div><h2>크리틱과 후속 검증</h2><p>문제의 심각도와 원본 ID를 함께 기록합니다. 오류 0건은 현재 계산 범위에서만 유효합니다.</p><div class="panel"><table><thead><tr><th>Level</th><th>Entity</th><th>Check</th><th>Finding</th></tr></thead><tbody>{issues}</tbody></table></div>{review_html}<h3 style="margin-top:25px">기획자 컨셉별 평가 이력</h3>{expert_html}<p class="warning">대외 제출 전 기획자 승인 및 관련 분야 전문가 검토가 필요합니다. 자동 생성 결과를 승인된 시공도면으로 사용하지 마세요.</p></section>
</main><footer>EXHIBIT OS / {_h(model['project_id'])} · {_h(model['case_id'])} · Revision {model['revision']} · HTML master · generated from structured spatial model</footer></body></html>'''


def presentation_html(model):
    r,zs,assets,site,_,brief,chosen=_data(model)
    name=_h(brief.get('title') or (chosen['title'] if chosen else brief.get('goal','Exhibition Experience')))
    svg=render_svg(model,r)
    scope_html='<small data-route-scope>'+'<br>'.join(_h(note) for note in route_notes(model))+'</small>'
    tiles=''.join(f'<article><b>{_h(z["id"])}</b><span>{_h(z["name"])}</span><small>{z["intended_area_m2"]:.1f}㎡</small></article>' for z in zs[:15])
    refs=model.get('reference_evidence') or []
    checks=(model.get('planning_review') or {}).get('findings',[])
    story=_h(' → '.join(chosen['sequence']) if chosen else '컨셉 선택 전')
    ref_summary=_h(f'사용자 제공 레퍼런스 {len(refs)}건 · 독립 검증 0건')
    review_summary=_h(' / '.join(x['code'] for x in checks[:4]) or '검토 미실행')
    reviewer_summary=_h(f'출처 수동 대조 {len(model.get("human_source_reviews") or [])}건 · BX 사람 평가 {len(model.get("expert_reviews") or [])}건')
    slides=[
     f'<section class="slide"><div class="kicker">EXHIBIT OS · CONCEPT PROPOSAL</div><h1>{name}</h1><p>브리프 · 공간 제약 · 경험 설계 · 검증</p><small>{_h(model["case_id"])} · Revision {model["revision"]} · 미승인</small></section>',
     f'<section class="slide"><div class="kicker">01 / BRIEF</div><h2>어떤 경험을 제안하는가</h2><p class="bigp">{_h(brief.get("goal","브랜드 목표는 기획자 확정 필요"))}</p><p>브랜드: {_h(brief.get("brand","미확정"))}　·　관람객: {_h(brief.get("audience","미확정"))}</p></section>',
     f'<section class="slide"><div class="kicker">02 / SPACE</div><h2>공간 배치와 동선</h2><div class="slideplan">{svg}</div><small>{site["nominal_area_m2"]:.1f}㎡ · {len(zs)} zones · {len(assets)} exhibit objects</small>{scope_html}</section>',
     f'<section class="slide"><div class="kicker">03 / ZONES</div><h2>경험 존 구성</h2><div class="tilegrid">{tiles}</div></section>',
     f'<section class="slide"><div class="kicker">04 / STORY & EVIDENCE</div><h2>스토리 순서와 근거 상태</h2><p class="bigp">{story}</p><p>{ref_summary}</p><p>{reviewer_summary}</p><small>기획자 제공 자료는 추가 사실 검증·사용권 확인이 필요합니다.</small></section>',
     f'<section class="slide"><div class="kicker">05 / CRITIQUE</div><h2>검증된 것과 아직 확인할 것</h2><div class="bigp">기하 오류 {r["errors"]}건 · 검토 {r.get("review_items",0)}건</div><p>기획 점검: {review_summary}</p><p>{reviewer_summary}</p><p>도면 실측·피난·접근성·전기·안전·저작권·실기기 확보는 별도 승인 항목</p><small>기하 검사 통과 ≠ 시공·법규 적합</small></section>',
     f'<section class="slide"><div class="kicker">06 / NEXT STEP</div><h2>전문가 검증과 승인 후 확정</h2><p class="bigp">관람 경험의 논리 · 공간의 실제 제약 · 제작·권리 조건을 함께 확인합니다.</p><small>NOT FOR CONSTRUCTION · Revision {model["revision"]}</small></section>'
    ]
    return '''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'''+name+''' · Exhibit OS</title><style>'''+CSS+'''
body{background:#091621;color:#eaf0f2}.slide{display:none;aspect-ratio:16/9;width:min(100vw,160vh);max-height:100vh;overflow:hidden;margin:auto;padding:5.4%;background:linear-gradient(120deg,#111f2c,#1f3a42);flex-direction:column;justify-content:center}
.slide.active{display:flex}.slide h1{font:600 clamp(38px,5vw,77px)/1.13 var(--serif);max-width:1000px}.slide h2{font:600 clamp(29px,4vw,58px)/1.13 var(--serif)}.slide p{font-size:clamp(16px,1.7vw,26px);color:#c3d1d4}.slide small{color:#9cbfc6}.slide .kicker{color:#d6ae7a}.slide .bigp{font-size:clamp(22px,3vw,46px)}.slideplan{width:100%;max-height:67vh;overflow:hidden}.slideplan svg{height:auto;width:100%;max-height:60vh}.tilegrid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.tilegrid article{padding:15px;background:#ffffff16;border:1px solid #ffffff24;border-radius:8px;display:flex;flex-direction:column}.tilegrid article small{margin-top:5px}#controls{position:fixed;right:22px;bottom:16px;background:#07111acc;border-radius:10px;padding:6px 10px;display:flex;gap:6px;align-items:center;color:white;z-index:10}#controls button{background:#326360}#controls span{font:12px sans-serif;min-width:35px;text-align:center}
@media print{.slide,.slide.active{display:flex;page-break-after:always;width:100%;height:100vh;max-height:none}#controls{display:none}@page{size:landscape;margin:0}}
</style></head><body><main id="deck">'''+''.join(slides)+'''</main><div id="controls"><button onclick="go(-1)" aria-label="이전 장표">←</button><span id="idx">1</span><button onclick="go(1)" aria-label="다음 장표">→</button><button onclick="window.print()">인쇄</button></div><script>
const slides=[...document.querySelectorAll('.slide')];let idx=0;function go(d){idx=Math.min(slides.length-1,Math.max(0,idx+d));slides.forEach((s,i)=>s.classList.toggle('active',i===idx));document.querySelector('#idx').textContent=(idx+1)+'/'+slides.length;location.hash='slide-'+(idx+1)}document.addEventListener('keydown',e=>{if(['ArrowRight','ArrowDown','PageDown',' '].includes(e.key))go(1);if(['ArrowLeft','ArrowUp','PageUp'].includes(e.key))go(-1)});go(0);
</script></body></html>'''
