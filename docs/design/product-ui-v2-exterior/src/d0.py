# -*- coding: utf-8 -*-
"""D0: three genuinely different shell/layout approaches, same palette, same CES data. Project + Spatial."""
from lib import *
import screens as S

EX = ":root{--insp-w:304px}"


def hdr_a():
    keys = ["project", "brief", "concept", "spatial", "review", "out"]
    return None


def nav_a(cur):
    keys = ["project", "brief", "concept", "spatial", "review", "out"]
    return "".join(f'<a href="#" {"aria-current=page" if k == cur else ""} style="letter-spacing:.02em">{n}</a>' for k, (_, n) in zip(keys, NAV))


def a_header(cur):
    return (f'<header class="hd" style="height:56px;padding:0 96px;gap:48px"><span class="mark">EXHIBIT.</span><nav style="margin:0 auto 0 24px">{nav_a(cur)}</nav>'
            f'<span class="chip">미승인 · 개념용 · Rev 2</span></header>')


def b_header(cur):
    keys = ["project", "brief", "concept", "spatial", "review", "out"]
    nav = "".join(f'<a href="#" {"aria-current=page" if k == cur else ""} style="padding:0 10px;font-size:13px">{n}</a>' for k, (_, n) in zip(keys, NAV))
    return (f'<header class="hd" style="height:44px;padding:0 16px;gap:16px"><span class="mark" style="font-size:16px">EXHIBIT.</span><span class="proj" style="font-size:13px"><b>현대자동차 CES 2027</b> · 움직임을 증명하다</span><nav style="height:44px">{nav}</nav><span class="grow"></span>'
            f'<span class="chip">미승인 · Rev 2</span><span class="step">단계 4 · 검토</span><button class="dark" style="min-height:28px;padding:0 10px;font-size:13px">BX 평가 기록</button></header>')


# ---------------------------------------------------------------- A · architectural editorial
def a_project():
    sheet = (f'<div style="background:#fff;border:1px solid #18181b;padding:20px 20px 0;width:760px;flex:none;align-self:flex-start"><div style="height:458px">{plan_svg(720, 458, names=False, ids=False, pin_px=9, zone_ids_only=True, vb=(-6,-2,52,36.5))}</div>'
             f'<div style="display:grid;grid-template-columns:1.6fr 1fr 1fr 1fr;border-top:1px solid #18181b;margin:20px -20px 0"><div style="padding:10px 20px"><small class="xs muted">SHEET A-01 · 배치 검토도</small><div class="b">움직임을 증명하다 · GEN-04</div></div>'
             f'<div style="padding:10px 12px;border-left:1px solid #18181b"><small class="xs muted">REVISION</small><div class="b">입력 2 · 후보 2</div></div><div style="padding:10px 12px;border-left:1px solid #18181b"><small class="xs muted">면적</small><div class="b">1200 ㎡</div></div><div style="padding:10px 12px;border-left:1px solid #18181b"><small class="xs muted">상태</small><div class="b" style="color:var(--color-warning)">미승인</div></div></div></div>')
    facts = "".join(f'<div style="border-top:1px solid #18181b;padding-top:8px"><div class="xs muted">{a}</div><div style="font-size:16px;font-weight:700">{b}</div></div>' for a, b in [("면적", "1200 ㎡"), ("존", "7개"), ("전시품", "10개"), ("동선(대용치)", "131.05 m")])
    steps = "".join(f'<div style="flex:1;border-top:{"3px solid #18181b" if i<3 else "1px solid #a1a1aa"};padding-top:8px"><div class="xs muted mono">0{i+1}</div><div class="b" style="{"color:var(--color-warning)" if i==3 else ""}">{n}</div><div class="xs muted">{s}</div></div>' for i, (n, s) in enumerate([("브리프", "입력됨"), ("컨셉", "선택됨"), ("공간 배치", "3안 생성"), ("검토", "평가 대기"), ("산출물", "미승인 출력")]))
    body = (f'<div class="app d" style="background:#e9e7e1">{a_header("project")}<main style="padding:48px 96px 0;display:flex;gap:56px;flex:1">'
            f'<section style="flex:1;min-width:0;display:flex;flex-direction:column"><div class="mono xs muted" style="letter-spacing:.06em">PJT-HYUNDAI-CES2027-PILOT · REV 2</div>'
            f'<h1 style="font-size:64px;line-height:1.1;letter-spacing:-.045em;margin:20px 0 16px">움직임을<br>증명하다</h1><p style="font-size:20px;color:var(--color-muted);line-height:1.5">현대자동차 · 가상 사례<br>현장 가정 · 실측 전</p>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px 24px;margin-top:40px">{facts}</div>'
            f'<div style="margin-top:auto;padding-bottom:20px"><a style="font-size:20px;font-weight:700;border-bottom:2px solid #18181b;padding-bottom:2px">BX 평가 기록 →</a><div class="xs muted" style="margin-top:8px">검토 단계 · 사람 평가가 필요합니다</div></div></section>{sheet}</main>'
            f'<div style="padding:0 96px 32px;display:flex;gap:24px">{steps}</div></div>')
    return page(body, 1440, 900, "D0-A Project", EX)


def a_spatial():
    notes = ('<div class="col" style="gap:20px;width:200px;flex:none;padding-top:8px"><div><div class="h4">범례</div>'
             + "".join(f'<div class="row xs" style="gap:8px;margin-bottom:6px"><i class="sw" style="{S.SW[r]}"></i>{l}</div>' for r, l in [("public", "공개 관람"), ("partner", "파트너 상담"), ("operational", "운영 전용")])
             + '<div class="row xs" style="gap:8px"><i style="width:12px;border-top:2px dashed #234f58"></i>계산한 동선</div></div>'
             '<div><div class="h4">선택</div><div class="b">2 · 이동 경험 모형</div><div class="xs muted" style="margin:2px 0 8px">Z2 · 나의 이동</div><div class="mono xs">X 29.92 · Y 7.44 m<br>5.2 × 2.2 × 1.8 m<br>여유 1.5 m</div></div>'
             '<div><div class="h4">상태</div><div class="xs">기하 오류 0건<br>미승인 · 개념용<br>화면용 · 실측 축척 아님</div></div></div>')
    controls = ('<div class="row" style="gap:20px;font-weight:600;border-bottom:1px solid #18181b;padding-bottom:10px"><span class="b" style="border-bottom:2px solid #18181b">A안</span><span>B안</span><span>C안</span><span style="color:var(--color-subtle)">|</span><span>대안 비교</span><span>공간 조건 편집</span><span>배치안 다시 생성</span><span>고급 설정</span><span style="color:var(--color-subtle)">되돌리기</span><span style="margin-left:auto;font-weight:700">프로젝트에 반영 →</span></div>')
    body = (f'<div class="app d">{a_header("spatial")}<main style="padding:28px 96px 0;flex:1;display:flex;flex-direction:column;gap:14px"><div class="row" style="align-items:baseline;gap:16px"><h1 style="font-size:40px;letter-spacing:-.04em">공간</h1><span class="muted">배치와 동선을 비교하고, 전시품을 선택해 위치를 조정합니다.</span></div>{controls}'
            f'<div style="display:flex;gap:32px;flex:1;min-height:0"><div class="sheet" style="flex:1;background:#fff;border:1px solid #18181b;height:640px">{plan_svg(920, 640, sel=S.SELECTED, vb=(-6,-2,52,36.5), fs=13)}</div>{notes}</div></main></div>')
    return page(body, 1440, 900, "D0-A Spatial", EX)


# ---------------------------------------------------------------- B · compact professional workbench
def b_project():
    zrows = "".join(f'<tr style="border-top:1px solid var(--color-line)"><td class="mono xs" style="padding:6px 8px;color:var(--color-muted)">{z}</td><td style="padding:6px 8px;font-weight:600">{n}</td><td style="padding:6px 8px" class="xs muted">{S.ROLE_KO[r]}</td><td style="padding:6px 8px;text-align:right" class="mono">{a}</td><td style="padding:6px 8px;text-align:right" class="mono xs">{sum(1 for x in ASSETS if x["zone_id"]==z)}</td></tr>' for z, n, a, r in S.ZLIST)
    left = (f'<aside style="width:232px;flex:none;border-right:1px solid var(--color-line);background:#fff;padding:12px;display:flex;flex-direction:column;gap:12px"><div class="h4" style="margin:0">프로젝트 진행</div>{S.stages()}<div class="h4" style="margin:12px 0 0">자료</div><div class="lrow">참고 자료</div><div class="lrow">현장 도면</div><div class="lrow">시연 데이터</div><div class="lrow muted" style="margin-top:auto"><u>기존 Studio</u></div></aside>')
    center = (f'<section style="flex:1;min-width:0;padding:12px;display:flex;flex-direction:column;gap:12px;min-height:0"><div class="sheet" style="height:420px">{plan_svg(700, 418, names=False, ids=False, pin_px=8, zone_ids_only=True, vb=(-6,-2,52,36.5))}</div>'
              f'<table style="width:100%;border-collapse:collapse;font-size:13px;background:#fff;border:1px solid var(--color-line-strong)"><thead><tr style="text-align:left;background:var(--color-soft)"><th class="xs muted" style="padding:6px 8px">ID</th><th class="xs muted" style="padding:6px 8px">존</th><th class="xs muted" style="padding:6px 8px">구분</th><th class="xs muted" style="padding:6px 8px;text-align:right">㎡</th><th class="xs muted" style="padding:6px 8px;text-align:right">전시품</th></tr></thead><tbody>{zrows}</tbody></table></section>')
    right = (f'<aside class="insp" style="width:320px"><div class="ih"><div class="h4" style="margin-bottom:4px">프로젝트</div><h3>움직임을 증명하다</h3><div class="xs muted mono" style="margin-top:4px">PJT-HYUNDAI-CES2027-PILOT</div></div>'
             f'<div class="is"><dl class="kv" style="margin:0"><dt>Revision</dt><dd>입력 2 · 후보 2</dd><dt>배치 대안</dt><dd>GEN-04 · A안</dd><dt>면적</dt><dd>1200 ㎡</dd><dt>상태</dt><dd style="color:var(--color-warning)">미승인 · 개념용</dd></dl></div>'
             f'<div class="is"><div class="h4">다음 행동</div><p class="xs muted" style="margin-bottom:8px">사람 평가가 필요합니다.</p><button class="pri" style="width:100%;justify-content:center">BX 평가 기록</button></div>'
             f'<div class="is" style="border:0"><div class="h4">최근 작업</div><div class="lrow">컨셉 · 질문에서 경험과 근거로</div><div class="lrow">배치 · GEN-04 3안 중 A안</div><div class="lrow">검토 · 확인 필요 6</div></div></aside>')
    body = f'<div class="app d">{b_header("project")}<div style="flex:1;min-height:0;display:flex">{left}{center}{right}</div><div class="status" style="height:28px"><span class="mono">PJT-HYUNDAI-CES2027-PILOT</span><span>Rev 2</span><span class="sp"></span><span>저장됨</span></div></div>'
    return page(body, 1440, 900, "D0-B Project", EX)


def b_spatial():
    tools = f'<div style="width:44px;flex:none;border-right:1px solid var(--color-line);background:#fff;display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px 0">' + "".join(f'<button class="{"on" if i==0 else "ghost"}" style="width:36px;min-height:36px;padding:0;justify-content:center">{ic(n,18)}</button>' for i, n in enumerate(["spatial", "pan", "plus", "minus", "fit", "undo"])) + '</div>'
    panel = ('<aside style="width:232px;flex:none;border-right:1px solid var(--color-line);background:#fff;padding:8px;overflow:hidden">' + f'<div class="h4" style="padding:0 8px">존 7</div>' + "".join(f'<div class="lrow" style="min-height:28px"><i class="sw" style="{S.SW[r]}"></i><span class="mono xs muted">{z}</span><span>{n}</span><span class="n">{a}</span></div>' for z, n, a, r in S.ZLIST)
             + '<div class="h4" style="padding:0 8px;margin-top:8px">전시품 10</div>' + "".join(f'<div class="lrow {"sel" if i==S.SEL_IDX else ""}" style="min-height:28px"><span class="pin" style="width:18px;height:18px;font-size:11px">{i}</span><span>{short(a)}</span></div>' for i, a in enumerate(ASSETS, 1)) + '</aside>')
    toolbar = ('<div class="tbar" style="height:40px;padding:0 12px"><span class="seg"><button aria-pressed="true" style="min-height:28px">A안</button><button style="min-height:28px">B안</button><button style="min-height:28px">C안</button></span><button style="min-height:28px">대안 비교</button><span class="sp"></span><button style="min-height:28px">공간 조건 편집</button><button style="min-height:28px">배치안 다시 생성</button><button style="min-height:28px">고급 설정</button><button disabled style="min-height:28px">되돌리기</button><button class="pri" style="min-height:28px">프로젝트에 반영</button></div>')
    canvas = f'<div style="flex:1;min-width:0;padding:8px;background:var(--color-paper)"><div class="sheet" style="height:100%">{plan_svg(700, 710, sel=S.SELECTED, vb=(-6,-2,52,36.5), fs=12, pin_px=10)}</div></div>'
    body = f'<div class="app d">{b_header("spatial")}{toolbar}<div style="flex:1;min-height:0;display:flex">{tools}{panel}{canvas}{S.sp_insp()}</div><div class="status" style="height:28px"><span class="mono">PJT-HYUNDAI-CES2027-PILOT</span><span>GEN-04 · 1200 ㎡</span><span style="color:var(--color-success)">기하 오류 0건</span><span class="sp"></span><span>화면용 · 실측 축척 아님</span></div></div>'
    return page(body, 1440, 900, "D0-B Spatial", EX)


def pages():
    return {"d0-A-editorial-project": a_project, "d0-A-editorial-spatial": a_spatial, "d0-B-workbench-project": b_project, "d0-B-workbench-spatial": b_spatial}
