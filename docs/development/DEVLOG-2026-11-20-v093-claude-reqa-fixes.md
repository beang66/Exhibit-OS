---
type: qa-remediation-log
project: Exhibit OS
version: v0.9.3
date: 2026-11-20
source: https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45
basis: Claude independent re-QA, section 15 (ada807f)
status: implemented-and-local-automated-QA-passed-independent-reQA-pending
---

# Exhibit OS · v0.9.3 Claude 재QA 대응

## 인입 판정

Notion 11번 문서 §15: Claude 조건부 통과. 최초 10건 중 8건 해소, 2건 부분 해소; 신규 6건(N1~N6). 이 문서는 해당 수정과 실측 확인 결과이며 Claude의 재검증 결과를 가장하지 않는다.

## 실제 수정

- **N1 차단:** 서버의 구조화된 기하 오류 코드를 한국어 문장으로 변환해 전시품 X/Y 입력 바로 아래에 노출한다. 거부된 위치는 현재 후보의 원래 값으로 복구하고 `aria-invalid`, `aria-describedby`, `role=alert`를 사용한다. 영어 JSON 및 서버 내부 코드가 상단 배너에 표시되지 않는다.
- **정밀도 보전:** 소수 2자리 표시된 X/Y 중 수정하지 않은 좌표는 원본 모델의 정밀값을 전송한다. 편집 가능한 표시값의 step은 0.01m로 변경했다.
- **라벨/동선:** 존 내부 25×25 위치 샘플링에 실제 동선 선분까지 고려하고, 동선 여유가 작으면 존명/면적 보조 행을 생략한다. GEN-01에서 라벨이 동선과 겹치던 기존 사례가 Chrome 캡처에서 해소됨. 정밀 polylabel이나 현장 도면 형상 검증과 동일하지 않다.
- **N2:** 비교 지표는 소수 2자리 표시, 미평가 거리·면적에는 단위를 덧붙이지 않는다.
- **N3:** 971~1300px에서 원본 데이터 접힘 상태인 도면과 Inspector의 2열을 유지한다. 1280px 실제 Chrome에서 Inspector가 오른쪽에 보인다.
- **N4:** Revision 상태를 상단 헤더로 이동해 960px에서 잘림 없이 보여 준다. 보조 상단 HTML 링크는 좁은 데스크톱에서 숨기며 Deliverables 링크는 유지한다.
- **N5:** 390px에서 도면의 viewBox를 현장 경계까지 자동 맞춤하고 존 ID 확대 표시·보조 라벨 생략. 가로 넘침 없이 전체 영역을 열람할 수 있다.
- **N6:** 일반 도면 화면에는 대안 비교표를 중복 노출하지 않고, `3안 비교` 토글에서만 보여 준다.
- **대비:** 지표 계산 근거 및 객체 ID `summary`의 색 대비를 올리고 Chrome E2E에서 4.5:1 이상을 검사한다.

## 검증 증거

- Windows Python 전체 회귀: `123 passed, 1 warning` (Starlette 비차단 경고).
- UI 구문 검사: `scripts/check_ui_syntax.py` 통과, 외부 JS `node --check` 통과.
- Chrome CDP E2E: 브리프→3안→비교 모드→정밀 표기→객체 이동 오류(50m)→한국어 설명/좌표 복원→정상 이동/Undo→HTML/SVG/JSON 링크. 신규 1280/960/390px 검사, 미평가m 문자열 방지, JS 오류 0건. `git diff --check` 통과.
- 이미지: `workspace/workbench-rejected-move-review.png`, `workbench-spatial-review.png`, `workbench-compare-review.png`, `workbench-1280-inspector.png`, `workbench-960-status.png`, `workbench-mobile-review.png`.
- 브라우저 자동 검증 스크립트: `scripts/workbench_e2e_cdp.mjs`.
- 원본 프로젝트·CAD/DXF와 승인 로직은 수정하지 않음. 기존 `AGENTS.md` 미커밋 수정도 보존.

## 남은 리스크

- 디자인 시스템 단일 토큰/브랜딩 재구성(노션 §14 별도 리뷰)은 기능 QA와 구분해 후속 작업 필요.
- 전체 UI WCAG 자동·수동 검사 및 스크린리더 실사용, 실제 BX 기획자 2인 T1~T5, GEN-02/03 실제 기하/운영 적합성 평가 미수행.
- 390px 검증은 Chrome의 디바이스 에뮬레이션이며 실제 iPhone 실기기 테스트 아님.
- 수정 후 **Claude 독립 재QA 판정은 아직 받지 않았음**. 현재 최종 출시 승인 상태 아님.
