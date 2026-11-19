"""Transparent, deterministic draft proposal and pre-critique from the spatial source.

This is NOT an LLM-generated expert proposal or a completed legal/safety review.
"""
from __future__ import annotations
from collections import Counter

from engine import validate


def critique(model: dict) -> list[dict]:
    report = validate(model)
    items = []
    for x in report["issues"]:
        items.append({"axis":"space/geometry" if x["severity"]!="review" else "site/safety",
            "level":"blocker" if x["severity"]=="error" else "review",
            "entity":x["entity"],"title":x["code"],"evidence":x["message"],
            "source":"deterministic_validation" if x["severity"]!="review" else "unresolved_input",
            "action":"Revise geometry and rerun validation" if x["severity"]=="error" else "Confirm with a responsible professional/source"})
    required = [
        ("strategy","BRAND_UNCONFIRMED","PJT-011","Confirm who owns the Atlas/robotics brand promise and official claim permissions"),
        ("business","KPI_UNDEFINED","PJT-011","Define audience actions, conversion outcomes and measurement plan"),
        ("budget","COST_UNVERIFIED","PJT-011","Obtain budget envelope, supplier prices and schedule assumptions"),
        ("aesthetics","AESTHETIC_REVIEW_PENDING","PJT-011","Review visual hierarchy, proportions, light, materials and typography in scene mockups"),
        ("accessibility","ACCESSIBILITY_REVIEW_PENDING","SITE-001","Check actual circulation clear widths, ramps, signage and sensory access with applicable standards"),
        ("rights","ASSET_RIGHTS_UNCONFIRMED",next((a['id'] for a in model['assets']),model['project_id']),"Verify brand, product, image, equipment and media rights for the proposed exhibition"),
    ]
    for axis,title,entity,action in required:
        # No input in the v0.3 contract establishes approval, so always keep review flag.
        items.append({"axis":axis,"level":"review","entity":entity,"title":title,
                      "evidence":"No approved supporting evidence recorded in this prototype",
                      "source":"missing_approved_evidence","action":action})
    return items


def _md(s):
    return str(s).replace("|",r"\|").replace("\n"," ")


def proposal_markdown(model: dict) -> str:
    """Generate a revision-bound, explicitly unapproved proposal *draft* from the source model."""
    report=validate(model)
    warnings=critique(model)
    zone_by_id={z['id']:z for z in model['zones']}
    brief=model.get('brief') or {}
    selected=next((c for c in model.get('concept_options',[])
       if c['id']==model.get('selected_concept_id')),None)
    seq=selected['sequence'] if selected else [x['zone_id'] for x in sorted(model['scenes'],key=lambda s:s['order'])]
    # Explicitly distinguish proposed story sequencing from real walkable route geometry.
    lines=[f"# {model['case_id']} · 전시 공간 기획 초안", "",
       f"프로젝트: {model['project_id']} / Revision: {model['revision']} / 상태: {model['lifecycle']}", "",
       "> **미승인 개념 설계 초안입니다.** 실제 실측·피난·접근성·안전·법규·브랜드/영상 권리·장비 확보는 별도 확인이 필요합니다.", "",
       "## 1. 기획 브리프", "",
       f"- 브랜드/의뢰 주체: {_md(brief.get('brand','미확정'))}",
       f"- 전시 목표: {_md(brief.get('goal','미확정'))}",
       f"- 관람 대상: {_md(brief.get('audience','미확정'))}",
       f"- 예상 예산/일정: {_md(brief.get('budget','미확정'))} / {_md(brief.get('schedule','미확정'))}",
       f"- 제약/불확실성: {_md(brief.get('constraints','현장·장비·권리 미확정'))}", "",
       "## 2. 제안 컨셉 (기획자 선택, 현장 승인 전)", ""]
    if selected:
        lines.extend([f"- 컨셉: **{_md(selected['title'])}** / {_md(selected.get('tagline',''))}",
          f"- 중심 존: {_md(selected['hero_zone_id'])}",
          f"- 경험 설계 의도: {_md(selected['spatial_thesis'])}",
          f"- 제작·권리 전제: {_md(selected.get('production_caveat',''))}",
          f"- 효과 검증 가설: {_md(selected.get('impact_hypothesis',''))}",
          f"- 생성 방식: {_md(selected['generator'])}; 현재 컨셉 재검토: {'필요' if model.get('concept_review_required') else '미표시'}", ""])
    else:
        lines.extend(['- 컨셉: 아직 선택되지 않음. 브리프→컨셉 3안 비교 후 선택 필요.', ''])
    lines.extend(["## 3. 공간 가정 및 검증 범위", "",
        f"- 공간 면적: {model['site']['nominal_area_m2']}㎡ (자료 상태: {model['site']['status']})",
        f"- 존 {len(model['zones'])}개, 객체 {len(model['assets'])}개, 경로 간선 {len(model['circulation']['edges'])}개",
        f"- 코드 기반 기하 검증: 오류 {report['errors']}건, 현장·전문 검토 {report.get('review_items',0)}건",
        "- 기하 검증은 개념 공간의 수학적 관계만 검토한 것으로 실제 시공·안전 적합성이 아님.", "",
        "## 4. 관람 경험 시퀀스 (스토리 제안 순서)", "",
        "**주의:** 제안된 시퀀스 순서의 실제 이동 가능성·길이·혼잡도는 따로 검증되지 않았습니다.", "",
        "| 순서 | 존 | 메시지 | 가정 면적 |", "|---:|---|---|---:|"])
    for idx,id in enumerate(seq,1):
        z=zone_by_id.get(id)
        if not z:continue
        lines.append(f"| {idx} | {_md(z['id'])} · {_md(z['name'])} | {_md(z['message'])} | {z['intended_area_m2']}㎡ |")
    lines.extend(["", "## 5. 전시물·장비 구성 (가정)", "",
      "| 객체 | 적용 존 | 가정 치수(w×d×h) | 상태 |", "|---|---|---|---|"])
    for a in model['assets']:
        dims="×".join(f"{v:g}" for v in a['dimensions_m'])
        lines.append(f"| {_md(a['name'])} | {a['zone_id']} | {dims} m | {a['status']} |")
    lines.extend(["", "## 6. 다각도 사전 크리틱 — 규칙·누락 기반", "",
       "| 평가축 | 심각도 | 대상 | 확인할 사항 |", "|---|---|---|---|"])
    for item in warnings:
        lines.append(f"| {item['axis']} | {item['level']} | {item['entity']} | {_md(item['action'])} |")
    review=next((r for r in reversed(model.get('ai_reviews',[])) if r.get('source_revision')==model['revision']),None)
    if review:
        lines.extend(["", "## 7. AI 추가 의견 (비인증)", "",
           "> 이 항목은 AI의 제안·비판이며 확인된 설계 적합성 또는 전문 인증이 아닙니다.", ""])
        for i,f in enumerate(review['findings'],1):
            lines.append(f"{i}. **{_md(f['entity_id'])} · {_md(f['axis'])}** {_md(f['observation'])} / 근거: {_md(f['evidence'])} / 개선: {_md(f['action'])}")
    else:
        lines.extend(["", "## 7. AI 추가 의견", "",
             "- 현재 Revision에 대한 외부 AI 크리틱 미실행 또는 결과 갱신 필요."])
    lines.extend(["", "## 8. 책임·검증·제출 승인", "",
      "- 기획자: 컨셉·스토리·전시 메시지 및 대외 제출 승인",
      "- 기술/현장 담당자: 도면 실측·장비 치수·전원·설치·운영 검토",
      "- 유관 전문 자격자: 구조·전기·소방·접근성·로봇 안전 및 적용 법규 판정",
      "- 권리 담당: Atlas 브랜드·이미지·제품 및 영상 사용권 검토",
      "- 출력 자료: 반드시 동일 Revision을 표시하고, 갱신 필요(stale) 산출물 재생성 확인", "",
      "## 9. 결정 및 수정 이력", ""])
    for r in model['revisions']:
        lines.append(f"- Rev {r['revision']} · {r['kind']} · {_md(r.get('reason',''))} · 승인: {r['approval']}")
    return '\n'.join(lines)+'\n'
