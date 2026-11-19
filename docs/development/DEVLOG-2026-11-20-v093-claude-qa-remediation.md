---
type: qa-remediation-log
project: Exhibit OS
base_version: v0.9.3
date: 2026-11-20
source: https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45
status: remediation-implemented-independent-qa-pending
---

# Exhibit OS · Claude QA 10건 대응 / v0.9.3

## 입력 QA
- Notion 11번 문서 13절, Claude Spatial Studio QA: 미통과, P0 3건/P1 5건/P2 2건.
- 소스는 사용자 Windows의 로컬 Git. 별도 Claude QA 보고서 원문은 Notion 문서를 기준으로 추적한다.

## 구현
1. P0 비교: Spatial 내부 `3안 비교` 토글, 동일 브리프·source Revision의 GEN-01~03 수치표, 상대 우세 측정치만 강조. 단일 종합 점수나 자동 승인 없음.
2. P0 라벨: 존을 전부 그린 뒤 라벨을 가장 위에 그려 가림 현상 방지. 각 존 내 25x25 후보 탐색으로 최대 경계 여유 위치 선택, 좁은 존은 이름/면적 줄을 감춤. 정밀 polylabel 라이브러리 및 모든 비정형 실제 도면 충돌 없음 보증은 아님.
3. P0 버튼: 생성 중 disabled 색상을 별도로 고대비 지정, Compare 토글 배경 트랜지션 제거(중간 프레임 흰 글씨/흰 배경 문제).
4. P1 좌표: Inspector X/Y는 소수 둘째 자리 표기. 서버 모델 좌표 정밀도 보존.
5. P1 오류 수: 0건은 정상색, 1건 이상은 경고색.
6. P1 판독성: 설명/카드/Inspector/비교표의 글자 크기·색상 강화. 전체 WCAG 자동/수동 재평가는 아직 필요.
7. P1 휠: 일반 휠은 문서 스크롤, Ctrl/⌘+휠에서만 도면 확대; 버튼 확대·화면 맞춤 유지.
8. P1 썸네일: 후보의 검증된 JSON을 읽어 라이트 벡터 썸네일 생성. 기존 어두운 SVG는 요청 오류 시에만 폴백.
9. P2 Inspector: 선택 객체 편집기를 다른 공간 통계 앞에 배치.
10. P2 전시품: SVG 전시품 핀에 ID/이름 또는 존 ID/좌표를 포함한 기본 title 툴팁.
- 추가: 390px 실제 viewport에서 전체 페이지 폭 390px 및 하단 생성 CTA 접근을 검증하도록 그리드의 최소 콘텐츠 폭 제어.

## 실행 검증
- Windows `.venv\Scripts\python.exe -m pytest -q`: 123 passed, 1 Starlette 비차단 warning.
- `.venv\Scripts\python.exe scripts\check_ui_syntax.py`: HTML inline JS 3개 및 기존 Studio 1개 구문 통과.
- Chrome headless CDP: Project→Brief→생성 3안→Spatial Compare 전환→라이트 벡터 썸네일→Concept 3안→객체 선택→2자리 좌표→move/Undo→Critique→Deliverables HTML/SVG/JSON 링크. JS uncaught 0건.
- 별도 모바일 390×844 재로드: document.scrollWidth = innerWidth = 390, 공간 Canvas 360px, 하단 배치 생성 버튼 가시.
- 캡처: `workspace/workbench-compare-review.png`, `workspace/workbench-mobile-review.png`, `workspace/workbench-spatial-review.png`, `workspace/workbench-critique-review.png`.
- Git에 기존 `AGENTS.md` 미커밋 변경이 존재하여 작업 범위에서 제외.

## 남은 검증과 위험
- Claude의 재QA 미실시: 실제 GEN-02/03 비정형 라벨 가독성, 실기기 포커스/스크린리더, 전체 대비 4.5:1, 960/1280/1440px 화면.
- 급한 삼각형 존은 실무 공간 적합성 이슈. 임의의 각도 수치로 하드 룰을 추가하지 않았으며 형상비/내각/가구 배치 수용성의 BX 전문 검토 후 결정.
- 실제 BX 기획자 최소 2명 T1~T5, 허가받은 CAD 원본 비교, 저작권/법규/현장 안전 승인은 별도 필수.
- 수정은 검증 전인 UI 개선이며 전시 승인이나 제품 출시 완료를 뜻하지 않는다.
