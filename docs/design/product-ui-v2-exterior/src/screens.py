# -*- coding: utf-8 -*-
"""Six hybrid screens (desktop 1440x900, mobile 390x844) + D0 variants. Static HTML; data from lib.D."""
from lib import *

PROJ = "현대자동차 CES 2027 · 움직임을 증명하다"
PID = "PJT-HYUNDAI-CES2027-PILOT"
CID = "HYUNDAI-CES2027-CONCEPT-01"
SELECTED = "MOBILITY-MOCKUP"
SEL_IDX = [a["id"] for a in ASSETS].index(SELECTED) + 1
SEL = [a for a in ASSETS if a["id"] == SELECTED][0]
EXTRA = ":root{--insp-w:304px;--rail-w:224px}"
AREA_TOTAL = 1200

ZLIST = [(z["id"], z["name"], ZAREA[z["id"]], z["role"]) for z in ZONES]
SW = {"public": "background:#e9e7e3", "partner": "background:#ddd4c5", "operational": "background:repeating-linear-gradient(45deg,#e4e4e7 0 3px,#a1a1aa 3px 4px)"}
ROLE_KO = {"public": "공개 관람", "partner": "파트너 상담", "operational": "운영 전용"}


# ------------------------------------------------------------------ shells
def header(cur, cta="ghost", compact=False, h=56):
    keys = ["project", "brief", "concept", "spatial", "review", "out"]
    nav = "".join(f'<a href="#" {"aria-current=page" if k == cur else ""}>{n}</a>' for k, (_, n) in zip(keys, NAV))
    btn = {"ghost": '<button class="dark">BX 평가 기록</button>', "none": ""}[cta]
    return (f'<header class="hd" style="height:{h}px"><span class="mark">EXHIBIT.</span>'
            f'<span class="proj"><b>현대자동차 CES 2027</b> · 움직임을 증명하다</span><nav>{nav}</nav><span class="grow"></span>'
            f'<span class="chip">미승인 · 개념용 · Rev 2</span><span class="step">단계 4 · 검토</span>'
            f'<button class="dark" title="참고 자료 · 현장 도면 · 시연 데이터 · 기존 Studio">자료 {ic("chev",16)}</button>{btn}</header>')


def mheader():
    return f'<header class="mh"><span class="mark">EXHIBIT.</span><span class="proj"><b style="color:#fff;font-weight:600">CES 2027</b> · 움직임을 증명하다</span><span class="chip">미승인 · Rev 2</span></header>'


def mnav(cur):
    keys = ["project", "brief", "concept", "spatial", "review", "out"]
    return '<nav class="bn">' + "".join(f'<a href="#" {"aria-current=page" if k == cur else ""}>{ic(k)}<span>{n}</span></a>' for k, (_, n) in zip(keys, NAV)) + "</nav>"


def tb(cells, cols=None):
    cols = cols or len(cells)
    return f'<div class="tb" style="grid-template-columns:repeat({cols},1fr)">' + "".join(f'<div><small>{a}</small><b class="{c}">{b}</b></div>' for a, b, c in cells) + "</div>"


TB_CELLS = [("프로젝트 ID", PID, "sm mono"), ("Revision", "입력 2 · 후보 2", ""), ("배치 대안", "GEN-04 · A안", ""),
            ("면적", "1200 ㎡", ""), ("검토 상태", '<span style="color:var(--color-warning)">미승인 · 개념용</span>', ""), ("화면 축척", "화면용 · 실측 아님", "sm")]


def stages(compact=False):
    rows = [("브리프", "입력됨", "done"), ("컨셉", "선택됨", "done"), ("공간 배치", "3안 생성", "done"), ("검토", "평가 대기", "cur"), ("산출물", "미승인 출력", "todo")]
    o = []
    for n, s, st in rows:
        dot = {"done": '<span style="width:10px;height:10px;border-radius:50%;background:#18181b;flex:none"></span>',
               "cur": '<span style="width:10px;height:10px;border-radius:50%;border:2px solid #87521f;flex:none"></span>',
               "todo": '<span style="width:10px;height:10px;border-radius:50%;border:1.5px solid #a1a1aa;flex:none"></span>'}[st]
        col = "color:var(--color-warning);font-weight:600" if st == "cur" else "color:var(--color-muted)"
        o.append(f'<div class="row" style="min-height:38px;border-bottom:1px solid var(--color-line);gap:12px">{dot}<span class="{"b" if st=="cur" else "m6"}">{n}</span><span class="xs" style="margin-left:auto;{col}">{s}</span></div>')
    return "".join(o)


def legend_zones(sel_hl=None):
    o = ['<div class="col" style="gap:2px">']
    for zid, n, a, r in ZLIST:
        o.append(f'<div class="lrow" style="min-height:30px"><i class="sw" style="{SW[r]}"></i><span class="mono xs" style="color:var(--color-muted)">{zid}</span><span>{n}</span><span class="n">{a}</span></div>')
    o.append("</div>")
    return "".join(o)


# ------------------------------------------------------------------ D2 desktop
def d_project():
    sheet = f'<div class="sheet" style="height:476px;display:flex"><div style="flex:1;min-width:0">{plan_svg(640, 474, names=False, ids=False, pin_px=9, fs=12, assets=True, zone_ids_only=True, vb=(-6,-2,52,36.5))}</div>' \
            f'<div style="width:252px;border-left:1px solid var(--color-line-strong);padding:16px 12px 12px;background:var(--color-surface);display:flex;flex-direction:column;white-space:nowrap"><div class="h4">존 · 면적 (㎡)</div>{legend_zones()}<div class="row xs muted" style="margin-top:auto;gap:8px;padding:8px 8px 0"><span style="width:22px;border-top:2px dashed #234f58"></span>계산한 동선 · 현장 미검증</div></div></div>'
    recent = ('<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px">'
              '<div class="card"><small>컨셉 · 선택됨</small><b class="t">질문에서 경험과 근거로</b><div class="row" style="gap:4px">' + "".join(f'<span class="bdg {"sand" if z=="Z4" else ""} mono">{z}</span>' for z in SEQ) + '</div></div>'
              '<div class="card"><small>공간 배치 · 3안 중 A안</small><b class="t">GEN-04 · 7개 존 · 10개 전시품</b><div class="row" style="gap:8px"><span class="bdg ok"><i></i>기하 오류 0건</span><span class="bdg">동선 131.05 m</span></div></div>'
              '<div class="card"><small>검토 · 평가 대기</small><b class="t">확인 필요 6 · 참고 1</b><div class="row" style="gap:8px"><span class="bdg warn"><i></i>출처 4건 미검증</span><span class="bdg warn"><i></i>BX 평가 대기</span></div></div></div>')
    body = (f'<div class="app d">{header("project", cta="none")}<div class="page">'
            f'<div class="tbar" style="padding:0 48px"><span class="mono xs muted">{PID} · {CID}</span><span class="sp"></span><button>새 프로젝트</button><button>불러오기</button><button>저장</button><span class="xs muted" style="margin-left:8px">저장됨</span></div>'
            f'<main style="padding:28px 48px 0;display:grid;grid-template-columns:392px 1fr;gap:48px;flex:1;min-height:0">'
            f'<section class="col" style="gap:0"><div class="kicker">현대자동차 · 가상 사례 · 현장 가정</div>'
            f'<h1 style="font-size:36px;line-height:1.2;margin:8px 0 8px;letter-spacing:-.03em">움직임을 증명하다</h1>'
            f'<p class="muted" style="font-size:16px;line-height:1.55">1200㎡ · 40 × 30 m · 7개 존 · 실측 전</p>'
            f'<div style="margin:28px 0 20px;padding:16px;background:var(--color-hero-surface);border:1px solid var(--color-board-muted);border-radius:var(--radius-md)"><div class="h4" style="color:var(--color-ink)">다음 행동</div><p style="margin:0 0 12px;font-size:var(--text-sm)">검토 단계입니다. 사람(BX 기획자)의 평가가 있어야 후보를 다음 Revision으로 넘길 수 있습니다.</p><button class="pri btn-lg" style="width:100%;justify-content:center;min-height:44px;font-size:16px">BX 평가 기록</button></div>'
            f'<div class="h4">프로젝트 진행</div>{stages()}</section>'
            f'<section class="col" style="gap:12px;min-width:0">{sheet}{tb(TB_CELLS)}</section></main>'
            f'<div style="padding:20px 48px 24px"><div class="row" style="margin-bottom:8px"><h3>최근 작업</h3><span class="xs muted" style="margin-left:auto">각 항목을 누르면 해당 작업면으로 이동</span></div>{recent}</div>'
            f'</div></div>')
    return page(body, 1440, 900, "D2 Project 1440", EXTRA)


def sp_toolbar():
    return ('<div class="tbar"><span class="seg"><button aria-pressed="true">A안</button><button>B안</button><button>C안</button></span>'
            '<span class="vr"></span><button>대안 비교</button><span class="sp"></span><button>공간 조건 편집</button><button>배치안 다시 생성</button><button>고급 설정</button><button disabled>되돌리기</button><button class="pri">프로젝트에 반영</button></div>')


def sp_rail(sel_idx=SEL_IDX):
    zr = "".join(f'<div class="lrow"><i class="sw" style="{SW[r]}"></i><span class="mono xs muted">{z}</span><span style="white-space:nowrap">{n}</span><span class="n">{a}</span></div>' for z, n, a, r in ZLIST)
    ar = "".join(f'<div class="lrow {"sel" if i==sel_idx else ""}"><span class="pin">{i}</span><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{short(a)}</span></div>' for i, a in enumerate(ASSETS, 1))
    return (f'<aside style="width:var(--rail-w);flex:none;border-right:1px solid var(--color-line);background:var(--color-surface);padding:12px 8px;overflow:hidden;display:flex;flex-direction:column;gap:8px">'
            f'<div class="h4" style="padding:0 8px;margin:0">{ic("layers",14)} 존 7 · ㎡</div>{zr}<hr class="h" style="margin:4px 0"><div class="h4" style="padding:0 8px;margin:0">전시품 10</div>{ar}</aside>')


def sp_insp():
    a = SEL
    return (f'<aside class="insp"><div class="ih"><div class="row"><span class="pin" style="width:26px;height:26px;font-size:14px">{SEL_IDX}</span><h3>이동 경험 모형</h3></div>'
            f'<div class="xs muted" style="margin:6px 0 8px">실제 차종 미확정 · 전시품 선택됨</div><div class="row" style="gap:6px;flex-wrap:wrap"><span class="bdg sand">Z2 · 나의 이동</span><span class="bdg warn"><i></i>미승인 개념</span></div></div>'
            f'<div class="is"><div class="h4">위치 · 방향</div><div style="display:grid;grid-template-columns:1fr 1fr 80px;gap:8px">'
            f'<label class="fld">X (m)<span class="inp mono">{a["position"][0]:.2f}</span></label><label class="fld">Y (m)<span class="inp mono">{a["position"][1]:.2f}</span></label><label class="fld">회전<span class="inp mono">90°</span></label></div>'
            f'<div class="row" style="margin-top:10px"><button style="flex:1;justify-content:center">위치 적용</button></div></div>'
            f'<div class="is"><div class="h4">치수 · 여유</div><dl class="kv" style="margin:0"><dt>치수</dt><dd class="mono">5.2 × 2.2 × 1.8 m</dd><dt>서비스 여유</dt><dd class="mono">1.5 m <span class="xs muted" style="font-family:var(--font-ui);font-weight:400">· 도면의 점선</span></dd><dt>소속 존</dt><dd>Z2 · 300 ㎡ · 공개 관람</dd></dl></div>'
            f'<div class="is"><div class="h4">검증 상태</div><div class="col" style="gap:6px"><div class="row"><span class="bdg ok"><i></i>기하 오류 0건</span></div><div class="row xs"><span class="bdg warn"><i></i>미검증</span><span class="muted">공급사 규격 · 하중 · 안전</span></div></div></div>'
            f'<div class="is" style="border:0"><div class="h4">근거</div><p class="xs muted" style="line-height:1.6">자동 배치된 가상 footprint입니다. 실제 차종·규격은 확정되지 않았고 현장 확인 전까지 개념 배치로만 읽습니다.</p></div></aside>')


def d_spatial(sel=SELECTED):
    W, H = 912, 704
    ov_tools = (f'<div style="position:absolute;top:12px;right:12px;display:flex;gap:6px"><button style="width:36px;padding:0;justify-content:center" aria-label="축소">{ic("minus",18)}</button><button style="width:36px;padding:0;justify-content:center" aria-label="확대">{ic("plus",18)}</button><button>화면 맞춤</button><button>이동</button></div>')
    legend = ('<div style="position:absolute;left:12px;bottom:12px;display:flex;gap:6px"><span class="chip">7개 존</span><span class="chip">10개 전시품</span><span class="chip">미승인 배치안</span></div>'
              '<div style="position:absolute;right:12px;bottom:12px;display:flex;gap:12px;align-items:center;background:#fafafae6;border:1px solid var(--color-line);padding:6px 10px;border-radius:4px" class="xs muted">'
              '<span class="row" style="gap:4px"><i class="sw" style="background:#e9e7e3"></i>공개</span><span class="row" style="gap:4px"><i class="sw" style="background:#ddd4c5"></i>파트너</span><span class="row" style="gap:4px"><i class="sw" style="background:repeating-linear-gradient(45deg,#e4e4e7 0 3px,#a1a1aa 3px 4px)"></i>운영 전용</span><span class="row" style="gap:4px"><i style="width:18px;border-top:2px dashed #234f58"></i>동선</span><span class="row" style="gap:4px"><i style="width:18px;border-top:1.5px dashed #b45a36"></i>선택 여유</span></div>')
    canvas = f'<div style="flex:1;min-width:0;padding:12px;background:var(--color-paper)"><div class="sheet" style="height:100%;position:relative">{plan_svg(W, H, sel=sel, vb=(-6,-2,52,36.5), fs=13, pin_px=11)}{ov_tools}{legend}</div></div>'
    status = (f'<div class="status"><span class="mono">{PID}</span><span>입력 <b>Rev 2</b> · 후보 <b>Rev 2</b></span><span>배치 <b>GEN-04</b></span><span><b>1200 ㎡</b></span><span style="color:var(--color-success)">● <b style="color:var(--color-success)">기하 오류 0건</b></span><span class="sp"></span>'
              f'<span class="row" style="gap:6px"><i style="width:34px;border-top:2px solid #18181b;display:inline-block"></i>5 m · 화면용 · 실측 축척 아님</span></div>')
    body = f'<div class="app d">{header("spatial")}<div class="page">{sp_toolbar()}<div style="flex:1;min-height:0;display:flex">{sp_rail()}{canvas}{sp_insp()}</div>{status}</div></div>'
    return page(body, 1440, 900, "D2 Spatial 1440", EXTRA)


FIELDS = D["brief"]


def d_brief():
    br = D["brief"]
    tabs = "".join(f'<button class="ghost" style="border-radius:0;border-bottom:2px solid {"#18181b" if i==0 else "transparent"};padding:0 4px;margin-right:16px;{"font-weight:700" if i==0 else "color:var(--color-muted)"}">{t}</button>' for i, t in enumerate(["현장", "존·관람 순서", "전시품", "참고 자료"]))
    fld = lambda l, v, lines=1, mono=False: f'<label class="fld"><span>{l}</span><span class="inp {"ta" if lines>1 else ""}" style="{"min-height:%dpx"%(lines*24+16) if lines>1 else ""}">{v}</span></label>'
    refs = "".join(f'<div style="padding:10px 0;border-top:1px solid var(--color-line)"><div class="row" style="gap:6px"><span class="mono xs muted">{r["id"]}</span><span class="bdg warn" style="margin-left:auto"><i></i>미검증</span></div><div class="m6" style="margin:2px 0">{r["title"]}</div><div class="xs muted">{r["source"]}</div></div>' for r in D["reference_evidence"])
    side = (f'<aside style="width:392px;flex:none;border-left:1px solid var(--color-line);background:var(--color-surface);padding:20px 24px;overflow:hidden;display:flex;flex-direction:column;gap:20px">'
            f'<div><div class="h4">현장 가정</div><div class="sheet" style="height:230px">{plan_svg(344, 228, names=False, ids=False, assets=False, route=False, portal_labels=False, dims=False, zone_ids_only=True, fs=11, vb=(-3,-3,46,36))}</div>'
            f'<dl class="kv" style="margin:12px 0 0;grid-template-columns:80px 1fr"><dt>규모</dt><dd>40 × 30 m · 1,200 ㎡</dd><dt>출처</dt><dd>기획 가정 · 실측 전</dd><dt>출입점</dt><dd>입구 2 · 출구 2 <span class="xs muted" style="font-weight:400">(법정 출구 아님)</span></dd><dt>장애물</dt><dd>없음 입력 · 도면 미확인</dd></dl></div>'
            f'<div><div class="row"><div class="h4" style="margin:0">참고 자료 4건</div></div>{refs}</div></aside>')
    form = (f'<section style="flex:1;min-width:0;padding:24px 48px 0;display:flex;flex-direction:column;gap:16px;overflow:hidden">'
            f'<div><h1>브리프</h1><p class="muted" style="margin-top:4px">브랜드와 관람객에게 어떤 경험을 남길지 정의합니다.</p></div>'
            f'<div class="row" style="border-bottom:1px solid var(--color-line);height:40px">{tabs}</div>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">{fld("전시 제안 제목","움직임을 증명하다")}{fld("브랜드","현대자동차")}</div>'
            f'{fld("브랜드 경험 목표", br["goal"], 4)}{fld("관람객·타깃", br["audience"], 3)}{fld("핵심 경험·관람 후 행동", br["experience"], 2)}'
            f'<div style="display:grid;grid-template-columns:1fr 1.3fr;gap:16px">{fld("표현 톤", br["tone"], 3)}{fld("제약·미확인", br["constraints"][:150] + "…", 3)}</div>'
            f'<div class="row" style="gap:12px;padding:12px 0;margin-top:auto;border-top:1px solid var(--color-line)"><button class="pri">브리프 저장</button><span class="xs muted">저장됨 · 컨셉·공간에는 Revision 2 기준으로 반영</span><span style="flex:1"></span><a class="xs" style="color:var(--color-ink);font-weight:600">컨셉으로 이동 →</a></div></section>')
    body = f'<div class="app d">{header("brief")}<div class="page"><div style="flex:1;min-height:0;display:flex">{form}{side}</div></div></div>'
    return page(body, 1440, 900, "D2 Brief 1440", EXTRA)


STOP_MSG = {"Z1": "관람객의 문제와 관심사를 선택한다", "Z2": "AI가 바꾸는 이동 경험을 모형·화면으로 체험한다", "Z3": "인식·판단·작동 원리를 영상과 모형으로 해설. 실물 로봇 확보 전",
            "Z4": "이동의 에너지 가치사슬을 모형·콘텐츠로 연결. 실제 수소 사용 없음", "Z5": "공개 사실·계획·제안·미검증을 구분하고 후속 질문을 남긴다", "Z6": "관심 분야를 협업 대화와 다음 미팅으로 연결. 자동 수집·전송 없음"}
STOP_ASSETS = {s["zone_id"]: [short(next(a for a in ASSETS if a["id"] == i)) for i in s["asset_ids"]] for s in D["scenes"]}


def journey_stops(vertical=False):
    o = []
    leg = {LEGS[i]["to"]: LEGS[i + 1]["distance_m"] for i in range(len(LEGS) - 1)}
    for n, zid in enumerate(SEQ, 1):
        hero = zid == "Z4"
        dist = f'{LEGS[n]["distance_m"]:.1f} m' if n < 6 else ""
        chips = "".join(f'<span class="bdg" style="background:#fff">{x}</span>' for x in STOP_ASSETS[zid])
        o.append((n, zid, hero, dist, chips))
    return o


def d_concept():
    stops = journey_stops()
    parts = []
    for n, zid, hero, dist, chips in stops:
        bg = "background:var(--color-board-warm);border-color:var(--color-board-muted)" if hero else "background:var(--color-surface)"
        badge = '<span class="bdg ink" style="margin-left:auto">대표 존</span>' if hero else ""
        parts.append(f'<div style="flex:1;min-width:0;{bg};border:1px solid var(--color-line-strong);padding:14px 14px 12px;height:214px;display:flex;flex-direction:column;gap:8px">'
                     f'<div class="row"><span class="pin" style="width:24px;height:24px;font-size:13px">{n}</span><span class="mono xs muted">{zid}</span>{badge}</div>'
                     f'<h3 style="font-size:16px">{ZNAME[zid]}</h3><p class="xs muted" style="line-height:1.55">{STOP_MSG[zid]}</p><div class="row" style="flex-wrap:wrap;gap:4px;margin-top:auto">{chips}</div></div>')
        if dist:
            parts.append(f'<div class="col" style="width:52px;flex:none;align-items:center;justify-content:center;gap:4px"><span style="width:100%;border-top:2px solid #18181b;position:relative"></span><span class="mono xs" style="white-space:nowrap">{dist}</span></div>')
    jr = '<div class="row" style="gap:0;align-items:stretch">' + "".join(parts) + '</div>'
    alts = ""
    for o_ in D["concept_options"][1:]:
        seq = "".join(f'<span class="bdg {"sand" if z==o_["hero_zone_id"] else ""} mono">{z}</span>' for z in o_["sequence"])
        alts += (f'<div class="card" style="flex:1"><div class="row"><h3 style="font-size:16px">{o_["title"]}</h3><span class="bdg" style="margin-left:6px">규칙 기반 가설 · 기획자 검토 필요</span><button style="margin-left:auto;min-height:32px">이 컨셉 선택</button></div>'
                 f'<p class="xs muted" style="margin:6px 0 8px">{o_["spatial_thesis"]}</p><div class="row" style="gap:4px">{seq}</div></div>')
    mini = f'<div class="sheet" style="width:300px;height:230px;flex:none">{plan_svg(298, 228, names=False, ids=False, assets=False, route=False, portal_labels=False, dims=False, order=True, hero="Z4", fs=11, vb=(-2,-1.5,44,33), grid=False)}</div>'
    cd = D["concept_options"][0]
    facts = ('<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;max-width:720px">'
             '<div><div class="h4">성과 가설 · 미검증</div><p class="xs" style="line-height:1.6;color:var(--color-muted)">체험 후 기술이 해결하려는 일상 문제와 현재 개발 단계를 관람객이 자신의 말로 설명할 수 있다는 가설입니다. 목표 수치는 미정입니다.</p></div>'
             '<div><div class="h4">동선 계산 범위</div><p class="xs" style="line-height:1.6;color:var(--color-muted)">주 입구 → 공개 출구 한 쌍만 계산합니다. 파트너 출입점은 도면에 보존되며 경로 계산에는 포함하지 않습니다.</p></div></div>')
    body = (f'<div class="app d">{header("concept")}<div class="page"><main style="padding:24px 48px 0;display:flex;flex-direction:column;gap:18px;flex:1;min-height:0">'
            f'<div class="row" style="align-items:flex-start"><div><div class="row" style="gap:12px"><h1>컨셉</h1><span class="bdg">직접 편집 · 미승인</span></div><p class="muted" style="margin-top:4px">선택한 컨셉 · 6단계 관람 흐름이 공간 배치의 입력이 됩니다.</p></div><span style="flex:1"></span><button>컨셉 내용 편집</button></div>'
            f'<div class="row" style="gap:32px;align-items:flex-start"><div class="col" style="gap:12px;flex:1;min-width:0"><div class="row" style="gap:12px"><span class="bdg ink">선택됨</span><h2>질문에서 경험과 근거로</h2></div>'
            f'<p style="font-size:16px;line-height:1.65;max-width:720px">{cd["tagline"]} 관람객의 질문에서 출발해 이동 경험 → 보이지 않는 지능 → 에너지의 연결을 순서대로 체험하고, 각 체험 뒤에 공개 근거와 미확인 가정을 구분합니다.</p>'
            f'<div class="row" style="gap:8px;flex-wrap:wrap"><span class="bdg warn"><i></i>실차·로봇 확보 · 콘텐츠 권리 · 대기열 별도 확인</span><span class="bdg">동선 131.05 m (기하 대용치)</span><span class="bdg">우회비 1.18</span><span class="bdg">연결 근거 1건</span></div>{facts}</div>{mini}</div>'
            f'<div><div class="row" style="margin-bottom:10px"><h3>관람 흐름 · 6단계</h3><span class="xs muted" style="margin-left:auto">단계 사이 거리는 계산한 동선 길이이며 체험 품질 점수가 아닙니다</span></div>{jr}</div>'
            f'<div><h3 style="margin-bottom:10px">다른 컨셉 2안</h3><div class="row" style="gap:16px;align-items:stretch">{alts}</div></div>'
            f'</main></div></div>')
    return page(body, 1440, 900, "D2 Concept 1440", EXTRA)


def d_concept_old():
    stops = journey_stops()
    cols = []
    for n, zid, hero, dist, chips in stops:
        bg = "background:var(--color-board-warm);border-color:var(--color-board-muted)" if hero else "background:var(--color-surface)"
        cols.append(f'<div style="flex:1;min-width:0;position:relative"><div style="{bg};border:1px solid var(--color-line-strong);padding:14px 14px 12px;height:200px;display:flex;flex-direction:column;gap:8px">'
                    f'<div class="row"><span class="pin" style="width:24px;height:24px;font-size:13px">{n}</span><span class="mono xs muted">{zid}</span>{"<span class=\"bdg ink\" style=\"margin-left:auto\">대표 존</span>" if hero else ""}</div>'
                    f'<h3 style="font-size:16px">{ZNAME[zid]}</h3><p class="xs muted" style="line-height:1.55">{STOP_MSG[zid]}</p><div class="row" style="flex-wrap:wrap;gap:4px;margin-top:auto">{chips}</div></div>'
                    + (f'<div class="mono xs" style="position:absolute;right:-30px;top:92px;width:60px;text-align:center;z-index:2"><span style="background:var(--color-paper);padding:2px 4px;border:1px solid var(--color-line-strong);border-radius:4px">{dist}</span></div>' if dist else "") + '</div>')
    jr = '<div class="row" style="gap:12px;align-items:stretch">' + "".join(cols) + '</div>'
    alts = ""
    for o_ in D["concept_options"][1:]:
        seq = "".join(f'<span class="bdg {"sand" if z==o_["hero_zone_id"] else ""} mono">{z}</span>' for z in o_["sequence"])
        alts += (f'<div class="tb" style="display:block;padding:14px 16px;flex:1"><div class="row"><h3 style="font-size:16px">{o_["title"]}</h3><button style="margin-left:auto;min-height:32px">이 컨셉 선택</button></div>'
                 f'<p class="xs muted" style="margin:4px 0 10px">{o_["spatial_thesis"]}</p><div class="row" style="gap:4px">{seq}</div><div class="xs muted" style="margin-top:8px">규칙 기반 기획 가설 · 기획자 검토 필요</div></div>')
    mini = f'<div class="sheet" style="width:360px;height:292px">{plan_svg(358, 290, names=False, ids=False, assets=False, route=False, portal_labels=False, dims=False, order=True, hero="Z4", fs=11, vb=(-3,-3,46,36), grid=False)}</div>'
    body = (f'<div class="app d">{header("concept")}<div class="page"><main style="padding:24px 48px 0;display:flex;flex-direction:column;gap:20px;flex:1;min-height:0">'
            f'<div class="row" style="align-items:flex-start"><div><div class="row" style="gap:12px"><h1>컨셉</h1><span class="bdg">직접 편집 · 미승인</span></div><p class="muted" style="margin-top:4px">선택한 컨셉 · 6단계 관람 흐름이 공간 배치의 입력이 됩니다.</p></div><span style="flex:1"></span><button>컨셉 내용 편집</button></div>'
            f'<div style="display:grid;grid-template-columns:1fr 360px;gap:32px;align-items:start"><div class="col" style="gap:12px"><div class="row" style="gap:12px"><span class="bdg ink">선택됨</span><h2>질문에서 경험과 근거로</h2></div>'
            f'<p style="font-size:16px;line-height:1.65;max-width:700px">{D["concept_options"][0]["tagline"]} 관람객의 질문에서 출발해 이동 경험 → 보이지 않는 지능 → 에너지의 연결을 순서대로 체험하고, 각 체험 뒤에 공개 근거와 미확인 가정을 구분합니다.</p>'
            f'<div class="row" style="gap:8px;flex-wrap:wrap"><span class="bdg warn"><i></i>실차·로봇 확보 · 콘텐츠 권리 · 대기열 별도 확인</span><span class="bdg">동선 131.05 m (기하 대용치)</span><span class="bdg">우회비 1.18</span><span class="bdg">연결 근거 1건</span></div></div>{mini}</div>'
            f'<div><div class="row" style="margin-bottom:10px"><h3>관람 흐름 · 6단계</h3><span class="xs muted" style="margin-left:auto">단계 사이 거리는 계산한 동선 길이이며 체험 품질 점수가 아닙니다</span></div>{jr}</div>'
            f'<div><h3 style="margin-bottom:10px">다른 컨셉 2안</h3><div class="row" style="gap:16px;align-items:stretch">{alts}</div></div>'
            f'</main></div></div>')
    return page(body, 1440, 900, "D2 Concept 1440", EXTRA)


REVIEW_ITEMS = [("참고", "동선 계산 결과", "이동 거리는 기하 계산값이며 경험의 품질 점수가 아닙니다.", "ref"), ("확인 필요", "출처 검토 대기", "출처를 대조하고 판단 근거를 기록해야 합니다.", "warn"),
                ("확인 필요", "레퍼런스 독립 검증 전", "입력된 레퍼런스는 독립적으로 검증되지 않았습니다.", "warn"), ("확인 필요", "BX 평가 대기", "현재 컨셉과 후보 버전에 대한 BX 평가가 필요합니다.", "warn"),
                ("확인 필요", "현장 실측", "도면 단위·기둥·출입 위치는 검증되지 않았습니다.", "warn"), ("확인 필요", "피난·접근성", "계산한 동선은 피난 또는 접근성 승인이 아닙니다.", "warn"),
                ("확인 필요", "설치·운영 조건", "장비 치수·가동 반경·하중·전원과 자료 권리는 확인되지 않았습니다.", "warn")]


def legs_bar(w=720):
    total = sum(l["distance_m"] for l in LEGS)
    names = ["입구→Z1", "Z1→Z2", "Z2→Z3", "Z3→Z4", "Z4→Z5", "Z5→Z6", "Z6→출구"]
    segs = ""
    for i, l in enumerate(LEGS):
        pct = l["distance_m"] / total * 100
        longest = l["distance_m"] > 25
        segs += f'<div style="width:{pct:.2f}%;background:{"#18181b" if longest else "#c3b9a5"};height:28px;border-right:2px solid #fff;display:flex;align-items:center;justify-content:center;color:{"#fff" if longest else "#18181b"};font-size:12px;font-weight:600">{l["distance_m"]:.1f}</div>'
    labs = "".join(f'<div style="width:{l["distance_m"]/total*100:.2f}%;font-size:12px;color:var(--color-muted);text-align:center;white-space:nowrap;overflow:hidden">{n if l["distance_m"]/total*w > 60 else ""}</div>' for n, l in zip(names, LEGS))
    return f'<div class="row" style="gap:0;width:{w}px">{segs}</div><div class="row" style="gap:0;width:{w}px;margin-top:2px">{labs}</div>'


def d_review():
    rows = ""
    for i, (b, t, d, k) in enumerate(REVIEW_ITEMS):
        sel = i == 1
        bd = '<span class="bdg"><i></i>참고</span>' if k == "ref" else '<span class="bdg warn"><i></i>확인 필요</span>'
        rows += (f'<div style="display:flex;align-items:center;gap:16px;padding:10px 16px;border:{"2px solid #18181b" if sel else "1px solid var(--color-line-strong)"};background:#fff;border-radius:4px;margin-bottom:6px;min-height:52px">'
                 f'{bd}<div style="min-width:0"><div class="b">{t}</div><div class="xs muted">{d}</div></div><span style="margin-left:auto">{ic("chev",18)}</span></div>')
    refs = "".join(f'<div style="padding:10px 0;border-top:1px solid var(--color-line)"><div class="row" style="gap:6px"><span class="mono xs muted">{r["id"]}</span><span class="bdg warn" style="margin-left:auto"><i></i>미검증</span></div><div class="m6" style="margin:2px 0 0">{r["title"]}</div><div class="xs muted">{r["source"]}</div></div>' for r in D["reference_evidence"])
    insp = (f'<aside class="insp" style="width:380px"><div class="ih"><div class="h4" style="margin-bottom:4px">선택한 검토 항목</div><h3>출처 검토 대기</h3><p class="xs muted" style="margin-top:4px">인용 출처가 실제 관찰과 일치하는지 사람이 대조하고 근거를 남깁니다.</p></div>'
            f'<div class="is" style="padding:0 16px"><div class="h4" style="padding-top:12px;margin:0">대조할 출처 4건</div>{refs}</div>'
            f'<div class="is"><div class="h4">검토 이력</div><p class="xs muted" style="line-height:1.6">이 항목에 기록된 출처 검토가 아직 없습니다. 검토자와 판단 근거를 남기면 이곳에 표시됩니다.</p></div>'
            f'<div class="is" style="border:0;margin-top:auto"><div class="row"><button style="flex:1;justify-content:center">출처 검토 기록</button></div><p class="xs muted" style="margin-top:8px">기록자와 판단 근거가 Revision 2의 검토 이력으로 남습니다.</p></div></aside>')
    body = (f'<div class="app d">{header("review", cta="none")}<div class="page"><div style="flex:1;min-height:0;display:flex"><main style="flex:1;min-width:0;padding:24px 48px 0;display:flex;flex-direction:column;gap:16px;overflow:hidden">'
            f'<div class="row" style="align-items:flex-start"><div><h1>검토</h1><p class="muted" style="margin-top:4px">항목별 근거를 확인하고 다음 조치를 기록합니다.</p></div><span style="flex:1"></span><button class="pri" style="min-height:40px;font-size:16px">BX 평가 기록</button></div>'
            f'<div class="tb" style="grid-template-columns:repeat(4,auto) 1fr;border-color:var(--color-line-strong)"><div><small>기하 검사</small><b style="color:var(--color-success)">오류 0건</b></div><div><small>BX 평가</small><b style="color:var(--color-warning)">평가 대기</b></div><div><small>동선 길이(대용치)</small><b>131.05 m</b></div><div><small>우회비</small><b>1.18</b></div><div style="text-align:right"><small>후보</small><b class="sm">수직 분절형 · Rev 2</b></div></div>'
            f'<div><div class="h4" style="margin-bottom:6px">입구 → 출구 · 구간 길이 (m)</div>{legs_bar(964)}</div>'
            f'<div class="row" style="border-bottom:1px solid var(--color-line);height:40px"><button class="ghost" style="border-radius:0;border-bottom:2px solid #18181b;font-weight:700;padding:0 4px;margin-right:16px">검토 항목 7</button><button class="ghost" style="color:var(--color-muted);margin-right:16px;padding:0 4px">대안 비교</button><button class="ghost" style="color:var(--color-muted);padding:0 4px">사람 평가</button></div>'
            f'<div style="overflow:hidden;flex:1">{rows}</div>'
            f'<p class="xs muted" style="padding-bottom:12px">기하 검사는 현장·법규·권리 승인이 아닙니다. 검토 결과는 미승인 후보에만 기록합니다.</p></main>{insp}</div></div></div>')
    return page(body, 1440, 900, "D2 Review 1440", EXTRA)


def d_deliver():
    crop = lambda f, h, w=None, pos="top left": f'<div style="height:{h}px;overflow:hidden;position:relative;background:#fff"><img src="../assets/{f}" style="width:{w or 1440}px;max-width:none;display:block"></div>'
    cards = [("HTML 기획서", "proposal", '<div style="height:112px;overflow:hidden;background:#fff"><img src="../assets/final-proposal-1440.png" style="width:640px;max-width:none;display:block;margin:-32px 0 0 0"></div>', True),
             ("HTML 발표자료", "presentation", '<div style="height:112px;overflow:hidden;background:#fff"><img src="../assets/final-presentation-1440.png" style="width:640px;max-width:none;display:block;margin:-60px 0 0 -30px"></div>', False),
             ("SVG 배치도", "plan", f'<div style="height:112px;background:#f4f4f5;overflow:hidden;display:flex;justify-content:center"><div style="width:150px;height:112px">{plan_svg(150,112,names=False,ids=False,pin_px=5,portal_labels=False,dims=False,zone_ids_only=True,fs=10,vb=(-2,-1,44,32),assets=True,route=False,grid=False).replace('<svg class="plan"', '<svg style="width:150px;height:112px" class="plan"')}</div></div>', False)]
    cs = ""
    for t, k, pv, sel in cards:
        selbadge = '<span class="bdg ink" style="margin-left:auto">선택</span>' if sel else ""
        cs += (f'<div style="flex:1;min-width:0;border:{"2px solid #18181b" if sel else "1px solid var(--color-line-strong)"};background:#fff;border-radius:4px;overflow:hidden"><div style="padding:8px 14px" class="row"><b>{t}</b><span class="xs muted">GEN-04 · Rev 2</span>{selbadge}</div>{pv}</div>')
    # big preview (proposal crop, real capture)
    big = (f'<div style="border:1px solid var(--color-line-strong);background:#fff;flex:1;min-height:0;display:flex;flex-direction:column"><div class="row" style="padding:12px 16px;border-bottom:1px solid var(--color-line)"><h2 style="font-size:20px">HTML 기획서</h2><span class="bdg warn" style="margin-left:8px">미승인 · 개념용</span><span style="flex:1"></span><button class="pri">HTML 기획서 열기 {ic("ext",16)}</button></div>'
           f'<div style="flex:1;overflow:hidden;position:relative;background:var(--color-soft);padding:16px 16px 0"><div style="width:760px;margin:0 auto;overflow:hidden;height:100%;background:#fff;border:1px solid var(--color-line-strong)"><img src="../assets/final-proposal-1440.png" style="width:760px;display:block;margin-top:-38px"></div><div class="fade" style="background:linear-gradient(transparent,var(--color-soft))"></div></div></div>')
    def frow(name, kb, sub):
        return f'<div class="row" style="padding:10px 0;border-top:1px solid var(--color-line);gap:12px"><div style="min-width:0"><div class="b">{name}</div><div class="xs muted mono" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{sub}</div></div><span class="xs muted" style="margin-left:auto">{kb}</span><button style="min-width:36px;padding:0;justify-content:center" aria-label="{name} 다운로드">{ic("dl",18)}</button></div>'
    kb = lambda n: f'{fsize(n)/1024:.1f} KB'
    files = (frow("평면도 P01 · SVG", kb("DS-GEN-04-f8e8d44eb0d3_R2_plan_42a1443b3cd3.svg"), "…R2_plan_42a1443b3cd3.svg") + frow("입면도 E01 · SVG", kb("DS-GEN-04-f8e8d44eb0d3_R2_elevation_5917e7a94b09.svg"), "…R2_elevation_5917e7a94b09.svg")
             + frow("단면도 S01 (A–A′) · SVG", kb("DS-GEN-04-f8e8d44eb0d3_R2_section_72348d70e3bb.svg"), "…R2_section_72348d70e3bb.svg") + frow("Blender 모델 · .blend", kb("DS-GEN-04-f8e8d44eb0d3_R2_blend_5cc076dc5abb.blend"), "…R2_blend_5cc076dc5abb.blend")
             + frow("렌더 · 아이소 (ISO)", kb("DS-GEN-04-f8e8d44eb0d3_R2_render_iso_c13f22117236.png"), "…R2_render_iso_c13f22117236.png") + frow("공간 모델 JSON", kb("DS-GEN-04-f8e8d44eb0d3_R2_spatial_5131137ddec8.json"), "spatial_5131137ddec8.json") + frow("검토용 DXF", "복사본 전용", "원본 CAD 비수정 · 미리보기용"))
    right = (f'<aside class="insp" style="width:392px;padding:20px 24px;border-left:1px solid var(--color-line)"><div class="h4">생성 완료 · R2 · 시트 DS-GEN-04-f8e8d44eb0d3</div>'
             f'<dl class="kv" style="margin:0 0 12px;grid-template-columns:100px 1fr"><dt>Revision</dt><dd>프로젝트 원본 Rev 2 · 후보 Rev 2</dd><dt>승인 전문</dt><dd>승인 전</dd><dt>Spatial JSON</dt><dd class="mono xs">5131137ddec8…</dd></dl><div class="h4" style="margin-top:8px">파일 · 같은 Revision에서 파생</div>{files}</aside>')
    body = (f'<div class="app d">{header("out")}<div class="page"><div style="flex:1;min-height:0;display:flex"><main style="flex:1;min-width:0;padding:24px 40px 24px 48px;display:flex;flex-direction:column;gap:16px;overflow:hidden">'
            f'<div><h1>산출물</h1><p class="muted" style="margin-top:4px">선택한 후보의 문서와 모델을 같은 Revision으로 확인합니다. 읽기 전용 미리보기입니다.</p></div>'
            f'<div class="row" style="gap:16px;align-items:stretch">{cs}</div>{big}</main>{right}</div></div></div>')
    return page(body, 1440, 900, "D2 Deliverables 1440", EXTRA)


# ------------------------------------------------------------------ D2 mobile
_W = '<span style="color:var(--color-warning)">'
_S = '<span style="color:var(--color-success)">'
MTB = tb([("Revision", "입력 2 · 후보 2", ""), ("배치 대안", "GEN-04 · A안", ""), ("면적", "1200 ㎡", ""), ("상태", _W + "미승인 개념</span>", "")], 2)
MTB2 = tb([("기하 검사", _S + "오류 0건</span>", ""), ("BX 평가", _W + "평가 대기</span>", "")], 2)
def m_project():
    body = (f'<div class="app m">{mheader()}<div class="mbody"><div class="pad" style="display:flex;flex-direction:column;gap:14px">'
            f'<div><div class="kicker mono">{PID}</div><h1 style="font-size:28px;margin:4px 0 2px">움직임을 증명하다</h1><p class="muted">현대자동차 · 1200㎡ · 현장 가정 · 실측 전</p></div>'
            f'<button class="pri btn-lg" style="font-size:16px">BX 평가 기록</button><div class="xs muted" style="margin-top:-8px">검토 단계 · 사람 평가가 필요합니다</div>'
            f'<div class="sheet" style="height:262px">{plan_svg(356,260,names=False,ids=False,pin_px=8,fs=11,zone_ids_only=True,portal_labels=False,dims=False,vb=(-3,-2,46,34))}</div>'
            f'{MTB}'
            f'<div><div class="h4">프로젝트 진행</div>{stages()}</div></div><div class="fade"></div></div>{mnav("project")}</div>')
    return page(body, 390, 844, "D2 Project 390", EXTRA)


def m_spatial():
    sheetm = (f'<div class="sheetm" style="padding-bottom:8px"><div class="grab"></div><div style="padding:4px 16px 12px"><div class="row"><span class="pin" style="width:26px;height:26px;font-size:14px">{SEL_IDX}</span><div style="min-width:0"><h3 style="font-size:16px">이동 경험 모형</h3><div class="xs muted">Z2 · 나의 이동 · 실제 차종 미확정</div></div><button style="margin-left:auto;min-width:44px;min-height:44px;padding:0;justify-content:center" aria-label="닫기">{ic("chev",18)}</button></div>'
              f'<div style="display:grid;grid-template-columns:1fr 1fr 72px;gap:8px;margin-top:10px"><label class="fld">X (m)<span class="inp mono" style="min-height:44px">29.92</span></label><label class="fld">Y (m)<span class="inp mono" style="min-height:44px">7.44</span></label><label class="fld">회전<span class="inp mono" style="min-height:44px">90°</span></label></div>'
              f'<div class="row" style="margin-top:10px;gap:8px"><button class="btn-lg" style="flex:1;justify-content:center">위치 적용</button><span class="bdg warn"><i></i>미승인 개념</span></div></div></div>')
    body = (f'<div class="app m">{mheader()}<div class="mbody">'
            f'<div style="display:flex;gap:8px;padding:10px 16px;align-items:center"><span class="seg"><button aria-pressed="true" style="min-height:44px;min-width:48px">A안</button><button style="min-height:44px;min-width:48px">B안</button><button style="min-height:44px;min-width:48px">C안</button></span><span style="flex:1"></span><button style="min-height:44px;min-width:44px;padding:0;justify-content:center" aria-label="도구 더보기 · 대안 비교 · 조건 편집 · 다시 생성 · 고급 설정 · 되돌리기">{ic("more",20)}</button><button class="pri" style="min-height:44px">프로젝트에 반영</button></div>'
            f'<div style="padding:0 16px;position:relative"><div class="sheet" style="height:286px;position:relative">{plan_svg(356,284,sel=SELECTED,names=False,ids=False,pin_px=10,fs=11,zone_ids_only=True,portal_labels=False,dims=False,vb=(-3,-2,46,34))}'
            f'<div style="position:absolute;right:8px;top:8px;display:flex;flex-direction:column;gap:4px"><button style="width:44px;min-height:44px;padding:0;justify-content:center" aria-label="확대">{ic("plus",18)}</button><button style="width:44px;min-height:44px;padding:0;justify-content:center" aria-label="축소">{ic("minus",18)}</button><button style="width:44px;min-height:44px;padding:0;justify-content:center" aria-label="화면 맞춤">{ic("fit",18)}</button></div>'
            f'</div>'
            f'<div class="status" style="padding:0;border:0;background:none;height:28px"><span>GEN-04 · 1200 ㎡</span><span style="color:var(--color-success)">● <b style="color:var(--color-success)">기하 오류 0건</b></span><span class="sp"></span><span>화면용 축척</span></div>'
            f'<div class="row" style="gap:8px;margin-top:2px"><button aria-pressed="true" style="min-height:44px">존 7</button><button aria-pressed="true" style="min-height:44px">전시품 10</button><button aria-pressed="true" style="min-height:44px">동선</button><span class="chip" style="margin-left:auto">미승인</span></div></div>'
            f'{sheetm}</div>{mnav("spatial")}</div>')
    return page(body, 390, 844, "D2 Spatial 390", EXTRA)


def m_brief():
    br = D["brief"]
    tabs = "".join(f'<button class="ghost" style="border-radius:0;border-bottom:2px solid {"#18181b" if i==0 else "transparent"};padding:0 4px;margin-right:14px;min-height:44px;{"font-weight:700" if i==0 else "color:var(--color-muted)"}">{t}</button>' for i, t in enumerate(["현장", "존·관람 순서", "전시품", "참고 자료"]))
    fld = lambda l, v, h=None: f'<label class="fld"><span>{l}</span><span class="inp {"ta" if h else ""}" style="{"min-height:%dpx"%h if h else "min-height:44px"}">{v}</span></label>'
    body = (f'<div class="app m">{mheader()}<div class="mbody"><div class="pad" style="display:flex;flex-direction:column;gap:12px"><div><h1>브리프</h1><p class="muted xs" style="margin-top:2px">브랜드와 관람객에게 어떤 경험을 남길지 정의합니다.</p></div>'
            f'<div class="row" style="border-bottom:1px solid var(--color-line);overflow:hidden;white-space:nowrap">{tabs}</div>{fld("전시 제안 제목","움직임을 증명하다")}{fld("브랜드","현대자동차")}{fld("브랜드 경험 목표",br["goal"],150)}</div><div class="fade"></div></div>'
            f'<div style="padding:10px 16px;border-top:1px solid var(--color-line);background:#fff" class="row"><button class="pri btn-lg" style="flex:1">브리프 저장</button><span class="xs muted">저장됨</span></div>{mnav("brief")}</div>')
    return page(body, 390, 844, "D2 Brief 390", EXTRA)


def m_concept():
    o = []
    for n, zid, hero, dist, chips in journey_stops():
        bg = "background:var(--color-board-warm)" if hero else "background:#fff"
        o.append(f'<div class="row" style="align-items:stretch;gap:12px"><div class="col" style="align-items:center;width:26px"><span class="pin" style="width:26px;height:26px;font-size:13px">{n}</span><span style="flex:1;width:0;border-left:2px dashed #a1a1aa;margin:2px 0"></span></div>'
                 f'<div style="flex:1;{bg};border:1px solid {"var(--color-board-muted)" if hero else "var(--color-line-strong)"};border-radius:4px;padding:10px 12px;margin-bottom:6px"><div class="row"><b>{ZNAME[zid]}</b><span class="mono xs muted">{zid}</span>{"<span class=\"bdg ink\" style=\"margin-left:auto\">대표 존</span>" if hero else ""}</div><div class="xs muted" style="margin-top:2px">{STOP_MSG[zid].split(". ")[0]}</div></div></div>')
    body = (f'<div class="app m">{mheader()}<div class="mbody"><div class="pad" style="display:flex;flex-direction:column;gap:12px"><div class="row"><h1>컨셉</h1><span class="bdg" style="margin-left:6px">직접 편집 · 미승인</span></div>'
            f'<div style="border:2px solid #18181b;background:#fff;border-radius:4px;padding:12px"><div class="row"><span class="bdg ink">선택됨</span><b style="font-size:16px">질문에서 경험과 근거로</b></div><p class="xs muted" style="margin-top:6px">{D["concept_options"][0]["tagline"]}</p><div class="row" style="gap:6px;margin-top:8px;flex-wrap:wrap"><span class="bdg">131.05 m</span><span class="bdg">우회비 1.18</span><span class="bdg warn"><i></i>현장 미검증</span></div></div>'
            f'<div class="h4" style="margin:2px 0 0">관람 흐름 · 6단계</div><div>{"".join(o)}</div></div><div class="fade"></div></div>{mnav("concept")}</div>')
    return page(body, 390, 844, "D2 Concept 390", EXTRA)


def m_review():
    rows = ""
    for i, (b, t, d, k) in enumerate(REVIEW_ITEMS):
        bd = '<span class="bdg"><i></i>참고</span>' if k == "ref" else '<span class="bdg warn"><i></i>확인</span>'
        rows += f'<div class="row" style="padding:10px 12px;border:1px solid var(--color-line-strong);background:#fff;border-radius:4px;margin-bottom:6px;min-height:52px;gap:10px">{bd}<b style="font-size:14px">{t}</b><span style="margin-left:auto">{ic("chev",18)}</span></div>'
    body = (f'<div class="app m">{mheader()}<div class="mbody"><div class="pad" style="display:flex;flex-direction:column;gap:12px"><div><h1>검토</h1><p class="muted xs" style="margin-top:2px">항목별 근거를 확인하고 다음 조치를 기록합니다.</p></div>'
            f'{MTB2}'
            f'<div><div class="h4" style="margin-bottom:4px">입구 → 출구 · 구간 길이 (m)</div>{legs_bar(358)}</div>'
            f'<div class="h4" style="margin:4px 0 0">검토 항목 7</div><div>{rows}</div></div><div class="fade"></div></div>'
            f'<div style="padding:10px 16px;border-top:1px solid var(--color-line);background:#fff"><button class="pri btn-lg" style="width:100%">BX 평가 기록</button></div>{mnav("review")}</div>')
    return page(body, 390, 844, "D2 Review 390", EXTRA)


def m_deliver():
    kb = lambda n: f'{fsize(n)/1024:.1f} KB'
    def frow(n, s):
        return f'<div class="row" style="padding:8px 0;border-top:1px solid var(--color-line);min-height:52px"><div><div class="b">{n}</div><div class="xs muted">{s}</div></div><button style="margin-left:auto;min-width:44px;min-height:44px;padding:0;justify-content:center" aria-label="{n} 다운로드">{ic("dl",18)}</button></div>'
    body = (f'<div class="app m">{mheader()}<div class="mbody"><div class="pad" style="display:flex;flex-direction:column;gap:12px"><div><h1>산출물</h1><p class="muted xs" style="margin-top:2px">선택한 후보의 문서와 모델을 같은 Revision으로 확인합니다.</p></div>'
            f'<div class="seg" style="display:flex"><button aria-pressed="true" style="flex:1;justify-content:center;min-height:44px">기획서</button><button style="flex:1;justify-content:center;min-height:44px">발표자료</button><button style="flex:1;justify-content:center;min-height:44px">배치도</button></div>'
            f'<div style="border:1px solid var(--color-line-strong);background:#fff"><div style="height:176px;overflow:hidden;background:#fff"><img src="../assets/final-proposal-1440.png" style="width:700px;max-width:none;margin:-34px 0 0 -4px;display:block"></div><div class="row" style="padding:10px 12px;border-top:1px solid var(--color-line)"><div><b>HTML 기획서</b><div class="xs muted">GEN-04 · Rev 2 · 미승인</div></div><button class="pri" style="margin-left:auto;min-height:44px">열기 {ic("ext",16)}</button></div></div>'
            f'<div class="h4" style="margin-top:4px">파일 · Rev 2</div>{frow("평면도 P01 · SVG", kb("DS-GEN-04-f8e8d44eb0d3_R2_plan_42a1443b3cd3.svg"))}{frow("입면도 E01 · SVG", kb("DS-GEN-04-f8e8d44eb0d3_R2_elevation_5917e7a94b09.svg"))}{frow("공간 모델 JSON", kb("DS-GEN-04-f8e8d44eb0d3_R2_spatial_5131137ddec8.json"))}</div><div class="fade"></div></div>{mnav("out")}</div>')
    return page(body, 390, 844, "D2 Deliverables 390", EXTRA)
