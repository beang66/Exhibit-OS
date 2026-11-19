---
type: architecture-decision-record
id: ADR-006
date: 2026-11-19
status: implemented-p0-needs-human-ut
source: https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45
project: Exhibit OS
---
# ADR-006 · Notion 11 디자인 워크벤치 IA 및 객체 수정·근거 계약

## 채택·구현한 방향

Notion **11_EXHIBIT OS · UI/UX/HCI 연구 및 UX/IA 설계 v0.1**의
**Design Workbench + Variant Gallery + Evidence-linked Critique**를 채택했다.
기존 HTML·FastAPI 구조를 재사용해 새로운 React/Konva·shadcn·독립 프레임워크를 설치하지 않았다.
화면은 일방향 Wizard가 아닌 **자유 이동 가능한 6개 탭**이다.

| 탭 | 실제 구현 기능 | 비구현·검증 필요 |
| --- | --- | --- |
| Overview | 입력 프로젝트 ID/원본 Revision/후보 수/작업 흐름 | 다중 프로젝트 생성·검색·복제 |
| 01 Brief | 브랜드·목표·관람객 정형 입력과 JSON 동기화, 출처·공간 요약 | 멀티미디어 무드보드·RFP LLM 파싱 |
| 02 Concept | 규칙 기반 스토리 컨셉 3안 선택/순서 비교·미승인 상태 | LLM 전략 생성 품질, 부분 재생성·분기 저장 |
| 03 Spatial | 기존 SVG 배치도, A/B/C 갤러리, 전시품 ID 핀, 미터 좌표 직접 수정·검증·Undo | 물체 드래그/자유 회전/고정밀 CAD/3D |
| 04 Critique | 동일 시퀀스 파레토/기하/근거/경고, 사람 BX 평가 Inspector 연결 | 실제 BX 2인·관람객 UT 미실시 |
| 05 Deliverables | 같은 후보의 HTML 기획서·발표·SVG·JSON 미리보기 | 구조화 HTML 문장 편집/권리·브랜드 승인 |

우측 Inspector는 **Properties / Evidence / BX Review / Revision**으로 분리한다.
1440px 데스크톱의 좌측 입력, 중앙 Workbench, 우측 Inspector 구조를 유지하면서
1300px 미만에서 우측 패널을 아래로 내리고 820px 미만에서 단일 컬럼으로 전환.
화면/탭 접근은 키보드(좌우 방향키)와 aria 속성을 포함한다.

## 후보 객체 수정 수직 흐름

```text
2D SVG 미리보기 (기존 1320x770 좌표)
→ 전시품 ID 핀 선택
→ 우측 Properties의 X/Y (m) 편집
→ POST /api/general/candidates/{id}/assets/move
→ 엔진 change_asset() + engine.validate()
→ hard 오류 있으면 HTTP 422 / 캐시 원본 불변
→ 통과한 경우 현재 미승인 후보에만 적용 + source Revision 불변
→ 해당 후보의 SVG/HTML/JSON 갱신 및 파레토 지표 재계산
→ POST .../undo 는 이전 후보 상태를 복구
```

- 브라우저 표시 좌표는 공간 모델의 미터 단위를 대체하지 않는다.
- 객체 이동은 기존 Shapely/JSON 검증을 통과해야 반영된다.
- 최대 10개의 임시 되돌리기 스냅샷. 프로젝트 원본 JSON과 CAD 도면 파일을 자동 저장·편집하지 않는다.
- 후보 수정 시 모델 내부 revision 증가, 관련 deliverables는 stale.
- 이전에 기록된 사람 BX 검토가 다른 revision을 가리키면 새 후보에 재사용하지 않고 `BX_REVIEW_PENDING` 경고를 유지.
- 사용자 명시적 `새 Revision으로 반영` 동작도 **미승인 컨셉의 저장**이며 현장·브랜드 최종 승인으로 표시하지 않는다.

## 경로망 개선과 평가 범위

`general_layout._routing`의 기존 base tree와 모든 존의 접근점을 보존한 상태에서,
**입력에 명시된 `visitor_sequence`가 있을 때만** 통행 가능한 전체 격자의 가중 최단 경로를 구하고,
기존 경로보다 최소 0.1m 짧은 연결만 안전한 동선망에 추가한다.
각 연결은 사이트/장애물/설치품 이격을 반영한 기존 free-grid에서 생성되며,
마지막에 `engine.validate()`의 길·폭·충돌 검증을 다시 통과해야 한다.

같은 격자·같은 입구·존 접근점의 P0 실측 비교:
- 120㎡ GEN-02 39.08m → 37.08m (−2.00m)
- 216㎡ GEN-02 67.08m → 65.08m (−2.00m)
- 420㎡ GEN-02 109.08m → 99.08m (−10.00m)
- 420㎡ GEN-03 93.08m → 91.08m (−2.00m)
- 나머지 8/12개 후보는 표시 소수 두 자리 정밀도에서 변화 없음.
- **한계:** 단절되지 않은 기하학적 최단 길이를 제안하는 것이지, 혼잡·접근성·피난·상호작용의 실제 성과를 보증하지 않는다. 원본 프로그램에 방문 순서가 없으면 shortcut도 추가하지 않으며 임의의 순서를 추정하지 않는다.

## 실제 검증 증거

- 회귀 전체 `pytest -q`: **121 passed / StarletteDeprecationWarning 1** (Windows Python venv)
- 전용 `tests/test_workbench_ux_v10.py`: 경로 420㎡ regression, 후보 move 422/hard fail, undo 복구·저장원본 불변, Workbench 정적 자산 서빙, Revision 기준 human review stale.
- **Chrome headless 실제 DOM·클릭 E2E:** 6개 탭, 브리프 필드, 컨셉 3안·배치 3안, 파레토 비교, 전시품 핀 선택·이동→후보 내부 revision 2, Undo→revision 1, HTML/SVG/JSON 링크 4개, JS 예외 0건.
- 로컬 이미지 검토 `workspace/workbench-spatial-review.png`, `workspace/workbench-critique-review.png`. 우측 Inspector 패널 위치 문제를 발견해 실제 화면 확인 후 수정했다.
- 사용자 실제 UX/UT, 고객 CAD, 피난·안전, 권리 검토, 성능 다중 PC 실험은 **미실시**.

## 판정·다음 단계

이번 단계의 P0 구현·Chrome 자동 상호작용 검증은 통과했지만,
Notion 11 원문의 **T1~T5를 실제 BX 기획자 2명 이상이 수행하는 UT는 남음**.
모든 단계가 완성됐다는 뜻이 아니며, 다음 제품화 게이트는 실제 사람이 대안을 비교하고 수정할 때의
불편/오해/상태 경고 이해도를 측정한 후 UI를 조정하는 것이다.
다른 라이브러리(React-Konva, OR-Tools, NetworkX)는 이 변경의 필요조건이 아니므로 설치하지 않았다.

## 근거

- [Notion 11 UX/IA](https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45)
- [Notion 10 공간 최적화 평가 계약](https://app.notion.com/p/41d95143816a8195a357c7f474431172)
- [ADR-005 후보 비교](ADR-005-explainable-candidate-comparison.md)
