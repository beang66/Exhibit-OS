---
type: development-log
project: Exhibit OS
version: v0.9.4
date: 2026-11-20
status: implementation-tested-claude-independent-qa-pending
source: https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45
---

# Exhibit OS v0.9.4 — Taskelier Design Mode 적용·검증 기록

## 제품 목적과 변경 범위

- **전시 기획안 생성기** 유지: 브랜드 브리프 → 규칙 기반 컨셉 대안 3개 → 공간 도면 및 배치안 비교 → 기하·권리·BX 검토 → 사용자 판단 → 같은 Revision HTML/SVG/JSON 산출. CAD/BIM/시공·법규 승인 도구로 확대하지 않는다.
- **디자인 방향:** 일반 업무 대시보드 대신 공간 기획자의 설계 도면 시트를 중심으로 한 Workbench. 원본·수정 후보·상태를 구분하고 물리적 제약/기획 판단/전문 승인을 시각적으로 분리한다.
- **Taskelier 디자인 모드:** 새 프로젝트 `exhibit-os-design` 생성, `DESIGN.md` 적용, T1 디자인 시스템·셸과 T2 공간 도면/Inspector를 `designMode:on`으로 실행. 3개 태스크 계획이 Taskelier 계획 독립 리뷰 2차에서 승인됐다.
- **자동 실행 한계:** Taskelier Docker QA가 Windows venv 절대경로 및 컨테이너 git 명령 부재로 `exit 127`을 반환해 태스크 자체는 독립 승인 불가. 사용자 정보·CAD 원본 보호를 위해 반복 호출을 중단하고 파이프라인 중지. T3 Claude 시각 QA 및 Codex 최종 검수는 **Taskelier 파이프라인에서 수행되지 않음**. 따라서 Taskelier DONE 주장 금지.
- **안전한 코드 통합:** T1 작업 커밋 `126a0da`, T2 `4f8631a`를 별도 `taskelier/exhibit-ui-integrated-20261120` 브랜치에 체리픽하고 Windows 호스트에서 수동 검증. 원본 `master`의 이전 미커밋 `AGENTS.md`, `workbench_refinement.js`, CDP QA 스크립트 보존.

## 적용한 디자인 기능

1. 공통 시맨틱 토큰: 본문/배경/선/포커스/경고/성공/오류, 12~28px 타입 스케일, 8px 간격 체계. 기존 다크·라이트 중복 스타일을 단순화하고 전문 설계 시트형 헤더로 정리.
2. Project/Brief/Concept/Spatial/Critique/Deliverables 6개 Workspace: 공통 액션과 상태, 맥락별 Inspector, UX 헤더 숫자 중복 제거.
3. Spatial Studio: 실제 JSON에서 그린 벡터 캔버스·도면 테두리, 의미 기반 존 유형 및 범례, 프로젝트 ID·원본/후보 Revision·면적·미승인 표시·참고용 축척, 3개 대안 비교표.
4. 입력 원본 JSON 및 현장 DXF 입력을 기본 접힘 형태의 접근 가능한 고급 패널로 이동. 기본 화면의 도면 가독성을 확보하며 데이터·좌표 편집 기능 보존.
5. 버튼 라벨 및 Inspector overflow 수정, 1440/1280 화면 가로 넘침 제거, 1050px 중간 폭 전환 시 좌우 패널 상태 동기화, 390px 모바일 CTA 하단 도킹.
6. 컨셉 카드의 `undefined` 상태 문자열을 `규칙 기반 초안`/선택 상태로 수정. 실제 LLM 모델 생성으로 오인하지 않도록 유지.
7. 오류 상태: 잘못된 기하 좌표(예시 X 50m)를 거부하고 사용자에게 한국어 경계 범위·원래 좌표 복원 사유 표시. 수정/Undo 후 후보 내부 Revision 상태 추적.

## 확인된 로컬 증거

- Windows 원본 작업 폴더 `python -m pytest -q`: **123 passed / 1 비차단 StarletteDeprecationWarning, 실패 0** (최종 UI 코드·CSS 적용 후 원본에서 재확인, 약 54.70초).
- `scripts/check_ui_syntax.py`: 일반 화면 4 inline script와 기존 Studio 1 inline script 구문 검사 통과.
- `node --check workbench_ui.js`, `git diff --check`: 통과.
- 별도 로컬 FastAPI `http://127.0.0.1:8767/general`에서 실제 Chrome CDP E2E: 6개 탭, 브리프 자동 반영, 공간 3안 생성/비교, 실제 SVG, 전시품 선택, 좌표 X/Y, 허용되지 않는 이동 거부, 정상 이동 후보 Revision 2, Undo Revision 1, 산출물 링크 4개, JS 예외 0건. 시나리오 일부는 변경된 탭별 CTA/패널 초기 상태에 맞춰 시험용 복사본에서 갱신.
- 데스크톱 1440×900 및 모바일 390×844의 각 6개 Workspace 캡처 **12장**, 중간 1280×800·960×768, 비교/좌표 거부 장면. 위치: `workspace/design-<stage>-<width>.png`, `workspace/workbench-*.png` (Git에 포함하지 않는 로컬 QA 증거).
- 화면 측정: Chrome 1440px에서 `document.documentElement.scrollWidth === innerWidth`, 모바일 390px에서도 가로 overflow 없음. 1280px Inspector는 같은 행에 유지.
- 구현·개발 스크린샷 기반 검사와 실제 BX 전문가 2명의 사용성 시험/Claude 독립 시각 QA는 다른 게이트이며 혼동 금지.

## 시간

- Taskelier 작업 시작 관측 **2026-11-20 17:30:01 KST**; 18:06 KST까지 개발·검증 작업 계속. 2개 에이전트 T1/T2는 병렬 실행됨.
- **순수 개발시간:** 활동 기반 타이머 미설치로 독립 실측 불가(정확한 수치 임의 표기하지 않음). Taskelier assignment→report 시간은 AI 호출 대기·도구 호출·자동 검사 시간이 섞인 경과 시간이라 순수 코딩 시간 아님. Python 회귀 단일 실행 53.93초, 마지막 Chrome E2E 9.14초 등 자동 검사 시간은 순수 개발시간 산정에서 제외해야 함.
- 개발 시간 계측 개선: Taskelier 작업 이벤트 외에 사용자 편집·도구 호출 활성 구간/자동 테스트·대기 구간을 별도 기록하고 다음 UI 작업부터 active timer 활용.

## Claude 독립 QA 인계

- 1440×900, 1280×800, 960×768, 390×844에서 6개 화면의 미감/가독성/키보드·모바일 조작, CTA, 도면 시트/축척·범례, 좌표/Undo/Revision, 출처/권리, 미승인 HTML, 가로 넘침, 모달·오류 메시지 실사용 확인.
- 반려/실패 시 화면·뷰포트·재현 경로·스크린샷·심각도 P0/P1/P2 기록. 실제 BX 기획자 최소 2명의 T1~T5는 별도 수동 UX 게이트.
- 기존 고객 CAD 원본, `.env`, 자격 증명, 외부 배포·GitHub push·외부 메시지는 변경하지 않음.
