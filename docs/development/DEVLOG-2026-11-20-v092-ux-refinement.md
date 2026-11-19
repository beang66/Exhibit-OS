---
type: development-log
date: 2026-11-20
project: Exhibit OS
version: 0.9.2
status: implemented-automated-browser-verified-human-design-review-pending
based_on: https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45
---
# DEVLOG · Exhibit OS v0.9.2 — Canvas-first UI/UX 리파인먼트

## 문제 정의

사용자 피드백: 기존 화면이 전문 BX·공간 기획 도구로 보이지 않고 시각적으로 미흡함.
이전 v0.9.1 Chrome 실제 화면에서 다음 문제를 확인:
- JSON 코드 편집기가 상시 화면 왼쪽을 점유하고, 핵심 공간 배치도는 축소됨.
- 기존 리포트용 1320×770 SVG 이미지는 도면/우측 범례를 함께 담아 **작업 도면이 화면 일부만 차지**함.
- 글씨 다수 10–13px로 지나치게 작고 버튼/패널/정보 위계가 일관되지 않음.
- 패널을 접는 기능이 없고, 모든 작업 영역에서 입력·검토 항목이 동일한 시각적 비중을 가짐.
- 초기 리디자인은 Notion 11의 **정보구조**만 구현하고 **실제 제품 디자인 고도화**를 수행하지 않은 상태였음.

## 변경 (Notion 11 방향 유지)

- `workbench_refinement.css`: 밝은 중립 색상 시스템(화이트/웜 그레이/티얼), 글꼴 대비·입력·카드·검증 상태·대안 비교 스타일 일관화. 기본 좌측 데이터 패널 접힘, 우측 Inspector도 사용자 조작으로 숨길 수 있음. 1440px 데스크톱/960px 태블릿/650px 모바일 반응형 정의.
- `workbench_refinement.js`: **기존 실측/가상 공간 JSON을 그대로** 사용하여 도면·존·장애물·입출구·동선·전시품을 위한 독립적인 편집용 `<svg>` 배치 캔버스 렌더링. 확대/축소/화면 맞춤/마우스 휠·드래그 패닝, 전시품 핀 선택/좌표 수정/Undo의 기존 API 연동.
- 존 라벨은 단순 꼭짓점 평균 대신 폴리곤 내부 후보점 중 전시품과 겹치지 않는 지점을 선택하여 접근성과 가독성을 개선. **기하 계산·검증의 원본은 바꾸지 않음**.
- 상단 **배치안 생성** 액션을 항상 노출하고 생성 후 Spatial 탭으로 전환. 원본 JSON은 `데이터` 버튼으로 열 수 있음. Inspector 4개 탭은 속성/근거/BX 평가/이력으로 명료화.
- FastAPI 정적 API `/general/refinement.css`, `/general/refinement.js`. 새 런타임 패키지/외부 폰트 설치 없음. 기존 `workbench_ui.js/css`는 보존하고 되돌릴 수 있는 스타일·뷰 계층으로 추가.
- 서버 버전·HTML 제목은 **v0.9.2**로 동기화. 스키마 버전은 v0.8.2 유지하며 프로젝트/도면/기존 백업 원본 불변.

## 검증

- Windows `.venv\Scripts\python.exe -m pytest -q`: **123 passed, 1 warning** (Starlette/httpx Deprecation; 기존 비차단).
- `node --check workbench_refinement.js`, `node --check workbench_ui.js`, Python py_compile, 기존 HTML 인라인 JS syntax 검사 통과.
- 실제 Windows Chrome headless DevTools E2E: 기본 좌측 데이터 패널 접힘 → **고정 배치안 생성 버튼** → 3개 후보 생성·비교 → 3개 컨셉 → Spatial native SVG + 선택 가능한 객체 핀 → 확대 버튼에 따른 viewBox 변경/화면 맞춤 복귀 → 데이터 패널 표시·숨김 → 전시품 이동(미승인 후보 리비전 2)/Undo(리비전 1) → Critique·Deliverables 링크. **JavaScript 예외 0건.**
- 1440×900 스크린샷을 직접 검토: 기존 작은 어두운 SVG 이미지 대신 실제 배치 영역이 넓게 표현되고 오른쪽 Inspector의 탭 가로 스크롤 제거. 샘플 스크린샷(로컬 비공개): `workspace/workbench-spatial-review.png`, `workspace/workbench-critique-review.png`.
- 실제 전문 UX·BX 기획자 사용성 테스트, 사용자 미학 평가/색상 선호, 모바일 실기기 접근성 점검, 모든 비정형 CAD 시각화는 **미검증**. 자동 테스트 통과 = UI 디자인 최종 승인 아님.

## 후속 작업

1. 실제 사용자가 데이터 입력·컨셉·공간 객체 편집·크리틱에서 마찰을 겪는지 확인. 필요한 경우 정보구조/기능 수정.
2. 모바일/태블릿 실제 기기 확인 및 키보드 포커스·저시력 가독성·스크린리더 순회 검증.
3. CAD·로봇전시/대형 비정형 공간의 시각화 성능/지도 표현 검증.
4. 인증·외부 업로드·최적화 라이브러리 확장보다 실제 프로젝트 E2E와 기획 성과 평가를 우선.

## 구현 파일

`workbench_refinement.css`, `workbench_refinement.js`, `workbench_ui.js`, `general_studio.html`, `app.py`, `tests/test_workbench_refinement_v092.py`.

원본 CAD, 프로젝트 저장 데이터, 다른 사람이 수정 중인 `AGENTS.md`는 변경·커밋하지 않음.
