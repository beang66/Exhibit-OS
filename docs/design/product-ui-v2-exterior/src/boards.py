# -*- coding: utf-8 -*-
"""D0 comparison board + D1 design-system sheet (HTML -> PNG)."""
from lib import *
import screens as S


def lum(h):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def cr(a, b):
    la, lb = lum(a), lum(b)
    if la < lb:
        la, lb = lb, la
    return (la + .05) / (lb + .05)


EXTRA = ":root{--insp-w:304px}"


def d0_board():
    cols = [
        ("A", "건축 에디토리얼", "도면 시트 + 큰 타이포", "Project: 64px 제목·베이지 면·도면 시트·타이틀 블록이 한 장의 포스터처럼 읽힌다. Spatial: 캔버스가 시트로 중앙 배치, 컨트롤은 텍스트 링크.",
         [("+", "브랜드·위계가 가장 강하고 도면 관습이 분명하다"), ("−", "Spatial에서 캔버스 폭이 ~920px로 줄고 도구가 버튼이 아니라 링크라 발견성·터치 대응이 약하다"), ("−", "인스펙터가 없어 선택·편집 문맥이 본문 아래 글줄로 밀린다")],
         "d0-A-editorial-project.png", "d0-A-editorial-spatial.png"),
        ("B", "컴팩트 프로페셔널 워크벤치", "3분할 고밀도 도구", "Project: 진행·존 표·속성 패널이 모두 같은 강도로 나란히 선다. Spatial: 도구 레일·레이어 패널·캔버스·인스펙터·상태줄.",
         [("+", "Spatial 작업 효율과 정보 밀도가 가장 높다"), ("−", "Project가 표·패널 모음이 되어 첫인상과 다음 행동이 약하다(대시보드 틀)"), ("−", "브랜드·도면 시트의 개성이 거의 없고 6개 화면이 모두 같은 틀이라 Concept·Deliverables에 부적합")],
         "d0-B-workbench-project.png", "d0-B-workbench-spatial.png"),
        ("C", "하이브리드 (선정)", "에디토리얼 입구 + 워크벤치 작업면", "Project: 36px 제목·다음 행동·도면 시트·타이틀 블록. Spatial: 224 레이어 · 캔버스 · 304 인스펙터. 헤더는 56px 한 줄에 내비 포함.",
         [("+", "읽는 화면(Project·Concept·Deliverables)은 에디토리얼, 작업 화면(Spatial·Review)은 워크벤치로 밀도를 화면 과업에 맞춘다"), ("+", "Spatial 캔버스 912×704 유지, 문맥 인스펙터·상태줄·범례 포함"), ("−", "두 밀도 규칙을 문서화해 지키지 않으면 화면 간 이질감이 생긴다")],
         "d0-C-hybrid-project.png", "d0-C-hybrid-spatial.png"),
    ]
    out = []
    for k, name, tag, desc, pts, p1, p2 in cols:
        pl = "".join(f'<li style="margin:4px 0;list-style:none;padding-left:18px;position:relative"><b style="position:absolute;left:0;color:{"#17664a" if s=="+" else "#a23d33"}">{s}</b>{t}</li>' for s, t in pts)
        sel = k == "C"
        out.append(f'<section style="width:600px;flex:none;border:{"3px solid #18181b" if sel else "1px solid #d4d4d8"};background:#fff;padding:16px;display:flex;flex-direction:column;gap:10px">'
                   f'<div class="row" style="gap:10px"><span class="pin" style="width:28px;height:28px;font-size:14px;{"" if sel else "background:#52525b"}">{k}</span><h2 style="font-size:20px">{name}</h2>{"<span class=\"bdg ink\" style=\"margin-left:auto\">디자인 리드 선정</span>" if sel else ""}</div>'
                   f'<div class="xs muted" style="margin-top:-6px">{tag}</div>'
                   f'<img src="../png/{p1}" style="width:568px;border:1px solid #d4d4d8;display:block"><img src="../png/{p2}" style="width:568px;border:1px solid #d4d4d8;display:block">'
                   f'<p class="xs" style="line-height:1.6;color:#52525b">{desc}</p><ul style="margin:0;padding:0;font-size:13px;line-height:1.5">{pl}</ul></section>')
    body = (f'<div style="width:1920px;background:#fafafa;padding:32px 40px 40px;box-sizing:border-box"><div class="row" style="align-items:baseline;gap:16px;margin-bottom:6px"><h1>D0 · 셸·레이아웃 3안 비교</h1><span class="muted">동일 팔레트(기존 BLACK / GRAY / BEIGE / BLACK)·동일 CES 데이터·동일 1440×900 · Project + Spatial 대표 2화면</span></div>'
            f'<p class="xs muted" style="margin:0 0 16px">색 변형 비교 아님. 모든 화면은 data.json(PJT-HYUNDAI-CES2027-PILOT, GEN-04, Rev 2)의 실제 존 7·전시품 10·동선에서 그렸다. 디자인 리드 판단이며 사용자 시각 승인이 아니다.</p>'
            f'<div class="row" style="gap:24px;align-items:flex-start">{"".join(out)}</div></div>')
    return page(body, 1920, 1500, "D0 comparison", EXTRA)


def sw(name, hexv, note="", dark=False, w=150):
    fg = "#fff" if lum(hexv) < .25 else "#18181b"
    return (f'<div style="width:{w}px"><div style="height:52px;background:{hexv};border:1px solid #d4d4d8;color:{fg};padding:6px 8px;font-size:12px;font-weight:600;display:flex;align-items:flex-end;justify-content:space-between"><span>{hexv}</span></div>'
            f'<div class="xs" style="margin-top:4px;font-weight:600">{name}</div><div class="xs muted">{note}</div></div>')


def d1_sheet():
    pal = [
        ("BLACK · ink / action / header", [("--color-ink · action · header", "#18181b", "본문·헤더·주 행동"), ("--color-action-hover", "#3f3f46", "hover · 선"), ("--color-header-line", "#3f3f46", "헤더 구분선")]),
        ("GRAY · text / surface / line", [("--color-muted", "#52525b", "보조 본문(4.5:1↑)"), ("--color-subtle", "#71717a", "아이콘·비활성"), ("--color-line-strong", "#d4d4d8", "컨트롤 테두리"), ("--color-line", "#e4e4e7", "구분선·선택 면"), ("--color-soft", "#f4f4f5", "시트·표 머리"), ("--color-paper", "#fafafa", "페이지"), ("--color-surface", "#ffffff", "카드·패널")]),
        ("BEIGE · board / emphasis", [("--color-board-sand", "#e9e7e3", "공개 존 면"), ("--color-board-warm", "#ddd4c5", "파트너 존 · 대표 존"), ("--color-board-muted", "#c3b9a5", "헤더 활성선 · 구간 막대"), ("--color-hero-surface", "#e9e7e1", "다음 행동 면")]),
        ("SEMANTIC · 유지(변경 없음)", [("success", "#17664a", "bg #e5f2eb"), ("warning", "#87521f", "bg #f8f6ee"), ("danger", "#a23d33", "bg #fff4f1"), ("focus / selected", "#b45a36", "선택 링·포커스 3px"), ("route (plan data)", "#234f58", "동선 전용 · UI 비사용")]),
    ]
    prow = "".join(f'<div style="margin-bottom:20px"><div class="h4">{t}</div><div class="row" style="gap:16px;flex-wrap:wrap;align-items:flex-start">{"".join(sw(n,h,nt) for n,h,nt in items)}</div></div>' for t, items in pal)
    pairs = [("#18181b", "#fafafa", "ink / paper"), ("#52525b", "#fafafa", "muted / paper"), ("#52525b", "#f4f4f5", "muted / soft"), ("#71717a", "#ffffff", "subtle / white (아이콘만)"), ("#d4d4d8", "#18181b", "header text / header"), ("#87521f", "#f8f6ee", "warning"), ("#17664a", "#e5f2eb", "success"), ("#a23d33", "#fff4f1", "danger"), ("#ffffff", "#18181b", "on-action"), ("#18181b", "#ddd4c5", "ink / beige warm")]
    crow = "".join(f'<tr><td style="padding:3px 8px">{n}</td><td class="mono" style="padding:3px 8px">{a} on {b}</td><td style="padding:3px 8px;font-weight:700;color:{"#17664a" if cr(a,b)>=4.5 else "#a23d33"}">{cr(a,b):.2f}:1</td></tr>' for a, b, n in pairs)
    ty = [("display", 36, 700, "1.2", "-.03em", "움직임을 증명하다", "Project 제목에만"), ("xl", 28, 700, "1.25", "-.02em", "공간 · 컨셉 · 검토", "화면 제목"), ("lg", 20, 700, "1.3", "-.02em", "질문에서 경험과 근거로", "섹션·컨셉 제목"), ("md", 16, 700, "1.4", "-.01em", "에너지의 순환", "카드·단계 제목, 주 버튼"), ("sm", 14, 400, "1.55", "-.01em", "기하 검사는 현장·법규·권리 승인이 아닙니다.", "본문·컨트롤·목록(기본)"), ("xs", 12, 500, "1.5", "0", "Z2 · 300 ㎡ · 입력 2 · 후보 2", "메타·배지·지도 라벨 (최소)")]
    trow = "".join(f'<div class="row" style="padding:8px 0;border-top:1px solid #e4e4e7;gap:16px"><div style="width:120px" class="xs muted mono">--text-{n}<br>{s}px / {lh}</div><div style="flex:1;font-size:{s}px;font-weight:{w};letter-spacing:{ls};line-height:{lh}">{sm}</div><div style="width:150px" class="xs muted">{u}</div></div>' for n, s, w, lh, ls, sm, u in ty)
    comp = ('<div class="row" style="gap:12px;flex-wrap:wrap;align-items:center"><button>기본</button><button class="pri">주 행동</button><button class="dark" style="background:#18181b">헤더 보조</button><button class="ghost">고스트</button><button style="background:#f4f4f5;border-color:#d4d4d8">hover</button><button style="outline:3px solid #b45a36;outline-offset:2px">focus-visible</button><button disabled>disabled</button><button aria-pressed="true">선택(2px)</button><button>진행 중…</button></div>'
            '<div class="row" style="gap:8px;margin-top:12px;flex-wrap:wrap"><span class="bdg"><i></i>참고</span><span class="bdg warn"><i></i>확인 필요</span><span class="bdg ok"><i></i>기하 오류 0건</span><span class="bdg err"><i></i>오류</span><span class="bdg sand">Z2 · 나의 이동</span><span class="bdg ink">선택됨</span><span class="chip">미승인 · 개념용 · Rev 2</span><span class="pin">2</span></div>'
            '<div class="row" style="gap:16px;margin-top:12px;align-items:flex-start"><label class="fld" style="width:160px">X (m)<span class="inp mono">29.92</span></label><label class="fld" style="width:160px">오류 상태<span class="inp" style="border:2px solid #a23d33">Y 범위 밖</span><span style="color:#a23d33;font-weight:400">0–30 m 안의 값을 입력하세요 (입력값 보존)</span></label><span class="seg"><button aria-pressed="true">A안</button><button>B안</button><button>C안</button></span></div>')
    icons = "".join(f'<div class="col" style="align-items:center;width:84px;gap:4px">{ic(k,24)}<span class="xs muted">{k}</span></div>' for k in ["project", "brief", "concept", "spatial", "review", "out", "layers", "plus", "minus", "fit", "pan", "undo", "more", "check", "ext", "dl", "chev"])
    sp = "".join(f'<div class="col" style="align-items:flex-start;gap:4px"><div style="width:{v}px;height:16px;background:#c3b9a5"></div><span class="xs mono">{k}</span></div>' for k, v in [("4", 4), ("8", 8), ("12", 12), ("16", 16), ("24", 24), ("32", 32), ("48", 48)])
    # shell wireframes
    wf = lambda cap, inner, w, h: f'<div><div style="width:{w}px;height:{h}px;border:1px solid #18181b;background:#fafafa;position:relative;overflow:hidden">{inner}</div><div class="xs muted" style="margin-top:6px;width:{w}px">{cap}</div></div>'
    bx = lambda l, t, w, h, txt, bg="#fff", fg="#52525b": f'<div style="position:absolute;left:{l}px;top:{t}px;width:{w}px;height:{h}px;background:{bg};border:1px solid #a1a1aa;font-size:11px;color:{fg};display:flex;align-items:center;justify-content:center;text-align:center;line-height:1.3">{txt}</div>'
    desk = wf("Desktop 1440×900 · 작업면(Spatial/Review): 헤더 56 → 툴바 52 → [레일 224 | 캔버스 flex | 인스펙터 304–380] → 상태줄 36", bx(0, 0, 480, 19, "헤더 56 · 내비 포함", "#18181b", "#fff") + bx(0, 19, 480, 17, "툴바 52 · 단일 주 행동") + bx(0, 36, 74, 118, "레일 224") + bx(74, 36, 246, 118, "캔버스 (남는 폭 전부)", "#f4f4f5") + bx(320, 36, 160, 118, "인스펙터 304", "#fff") + bx(0, 154, 480, 12, "상태줄 36"), 480, 166)
    desk2 = wf("Desktop 읽기 화면(Project/Brief/Concept/Deliverables): 헤더 56 → 본문 좌우 패딩 48 · 2열(본문 + 보조 열) · 보조 열 392 이하", bx(0, 0, 480, 19, "헤더 56", "#18181b", "#fff") + bx(16, 30, 150, 110, "제목 · 다음 행동 · 진행") + bx(176, 30, 288, 110, "도면 시트 + 타이틀 블록", "#f4f4f5") + bx(16, 146, 448, 14, "최근 작업 3열"), 480, 166)
    mob = wf("Mobile 390×844 · 헤더 52 · 본문 · 하단 내비 64(6칸) · 캔버스 358 폭 · 인스펙터는 하단 시트", bx(0, 0, 130, 14, "헤더 52", "#18181b", "#fff") + bx(0, 14, 130, 6, "") + bx(6, 22, 118, 62, "캔버스 358×(≈270)", "#f4f4f5") + bx(0, 90, 130, 40, "하단 시트: 선택 대상 · X/Y/회전 · 적용", "#fff") + bx(0, 134, 130, 16, "내비 64 · 6칸"), 130, 154)
    anat = ('<div class="row" style="gap:24px;align-items:flex-start"><dl class="kv" style="grid-template-columns:140px 1fr;font-size:13px;flex:1"><dt>캔버스</dt><dd>1m=1 단위 SVG, 존 7·전시품 10·동선, 입구·출구 라벨(경로 반영/미계산), 40 m·30 m 치수, 격자 5 m</dd>'
            '<dt>존 채움</dt><dd>공개=board-sand · 파트너=board-warm · 운영 전용=45° 빗금(#a1a1aa) · 대표 존=board-muted</dd><dt>전시품</dt><dd>#3f3f46 사각 + 번호 핀(r 11) · 선택 시 #18181b + #b45a36 3px 링 + 서비스 여유 점선</dd>'
            '<dt>동선</dt><dd>#234f58 점선 2px (계산한 동선, 현장 미검증) · UI 요소에는 사용 금지</dd><dt>인스펙터</dt><dd>선택 문맥별 섹션: 위치·방향 / 치수·여유 / 검증 상태 / 근거. 미선택 시 후보 요약</dd><dt>축척 표기</dt><dd>“화면용 · 실측 축척 아님”을 상태줄에 항상 표시</dd></dl></div>')
    body = (f'<div style="width:1440px;padding:32px 48px 48px;background:#fafafa;box-sizing:border-box"><h1>D1 · 디자인 시스템 계약 (기존 팔레트 유지)</h1>'
            f'<p class="muted" style="margin:4px 0 20px">원본: workbench_refinement.css :root + body:has(.product-header) @ b9578e3. 새 색·새 브랜드 악센트 없음. 코발트 방향 취소. 추가·변경은 아래 “정리” 항목뿐.</p>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:40px"><div><h2 style="margin-bottom:12px">1. 색 (기존 토큰)</h2>{prow}<div class="h4">대비 (WCAG 1.4.3, 계산값)</div><table style="border-collapse:collapse;font-size:12px"><tbody>{crow}</tbody></table></div>'
            f'<div><h2 style="margin-bottom:12px">2. 타이포 · 한글 스케일</h2><div class="xs muted" style="margin-bottom:8px">Pretendard Variable → Apple SD Gothic Neo → Malgun Gothic. 굵기 400/600/700, 숫자 tabular, 한글 word-break: keep-all, 영문·ID·좌표는 mono. 최소 12px.</div>{trow}'
            f'<h2 style="margin:24px 0 12px">3. 간격 · 모서리 · 아이콘</h2><div class="row" style="gap:20px;align-items:flex-end">{sp}</div><div class="xs muted" style="margin:8px 0 12px">간격 4·8·12·16·24·32·48 (기존 --space-*). 모서리 4(컨트롤·카드) / 8(패널) / 12(시트). 터치 모바일 컨트롤 min 44 · 데스크톱 36.</div><div class="row" style="flex-wrap:wrap;gap:4px">{icons}</div><div class="xs muted" style="margin-top:6px">획 1.5 · 24 격자 · 기존 내비 아이콘과 같은 계열. 이모지 금지.</div></div></div>'
            f'<h2 style="margin:28px 0 12px">4. 컴포넌트 · 상태</h2>{comp}'
            f'<h2 style="margin:28px 0 12px">5. 셸 (데스크톱·모바일) · 6. 캔버스/인스펙터</h2><div class="row" style="gap:32px;align-items:flex-start">{desk}{desk2}{mob}</div><div style="margin-top:20px">{anat}</div>'
            f'<h2 style="margin:28px 0 8px">7. 정리 (consolidate)</h2><ul style="font-size:13px;line-height:1.7;margin:0;padding-left:18px"><li>중복 선언 정리: <code>:root</code>에 청록·녹회색 값(action #234f58, ink #17292d, paper #f3f4f1, line #d2dad6 …)과 <code>body:has(.product-header)</code>의 중립 덮어쓰기가 함께 있다. 후자가 현행 유효값이므로 v2는 이 값 하나만 남긴다. 덮어쓰지 않아 남아 있는 녹회색 --color-sheet #e8ede9 / --color-grid #bdc9c3 / header-chip·btn(청록)은 지도 바탕과 헤더에 새어 나오므로 중립 토큰으로 대체한다. #234f58은 동선 데이터 색으로만 유지.</li><li>--color-sheet/--color-grid(녹회색) → --color-soft + 5 m 격자 rgba(113,113,122,.16). 지도 바탕이 중립 회색으로 통일된다.</li><li>--color-header-accent #e7b188(주황)·header-btn/chip(청록)은 폐기 → 헤더는 #18181b, 활성선 #c3b9a5, 보조 버튼 투명+#d4d4d8 테두리.</li><li>유일한 추가 토큰: --text-display 36px(Project 제목 전용), --hd-h 56 / --rail-w 224 / --insp-w 304 레이아웃 변수.</li><li>산출물(기획서·발표자료·ISO 렌더)은 자체 팔레트(남색·적갈·보라)를 쓰므로 앱 팔레트와 충돌 → D3 이후 결정 사항으로 이월(이번 범위에서 변경 안 함).</li></ul></div>')
    return page(body, 1440, 2400, "D1 design system", EXTRA)


def pages():
    return {"d0-comparison": d0_board, "d1-design-system": d1_sheet}
