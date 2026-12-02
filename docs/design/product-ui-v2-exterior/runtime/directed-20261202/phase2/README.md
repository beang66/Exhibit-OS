# 디렉터 체크포인트 2 · 후속 수정 및 디렉터 검토 완료

[리뷰 3 · 전시품 번호와 작업 썸네일 최종 검수](consistency/README.md) · [리뷰 2 · 글꼴과 산출물 작업 검수](final/README.md)

2026-12-02 · Work 세션 `01a236ac-533e-7cf3-bb29-81688a052427` · `feat/product-ui-v1` · HEAD `319d0f845b0dc8882c2eeaac246278a0a2b2d1da`

‘움직임을 증명하다’ 가상 프로젝트의 1단계 격리 저장소를 복사해 localhost:8898에서 실행했다. 입력 Rev 3, A GEN-04 / B GEN-01 / C GEN-02, 40 × 30 m, 존 7개, 전시품 10개, 레퍼런스 4건이다. 출력물은 좌표 편집 검사 전 A의 후보 Rev 1에서 받았다.

## 실제 화면 검수

| 화면 | 1440 × 900에서 확인한 결과 |
|---|---|
| [Project](consistency/project.png) | 제목 아래 실제 배치도와 오른쪽 BX 평가 버튼·진행 순서를 유지했다. 도면의 전시품 03번이 좁은 실물 외곽보다 넓은 번호 표식에 표시된다. |
| [Brief](brief.png) | 목표·관람객·핵심 경험의 긴 원문을 읽으며 편집할 수 있다. 현장·존·전시품·출처는 오른쪽 각 항목에서 편집한다. |
| [Concept](concept.png) · [나머지 두 대안](concept-alternatives.png) | 선택된 컨셉의 여섯 장면을 먼저 보여 준다. 세 안 모두 기존 메시지, 순서, 대표 경험, 영향 가설과 연결 근거가 표시된다. B·C의 일부 가설과 근거는 원자료에서도 동일하다. |
| [Spatial](consistency/spatial.png) · [객체 선택](consistency/selected.png) | 왼쪽 30,000 mm 치수선과 미계산 입구 표기가 떨어져 있다. ‘파트너 / 라운지’ 두 줄과 전시품 03번을 읽을 수 있다. 좌표 아래 편집 안내를 한 번 표시한다. |
| [A 선택 비교](consistency/comparison.png) · [B 선택 비교](consistency/comparison-b.png) | 같은 입력의 3개 도면과 지표를 비교한다. 실제 A→B 전환 시 선택 표식과 테두리가 제목과 함께 이동한다. |
| [Critique](critique.png) | 확인할 항목, 펼친 출처, 후속 조치가 계산 요약보다 먼저 나온다. 기하 검사와 사람 BX 평가는 각각 확인할 수 있다. |
| [Deliverables](final/deliver.png) | 다섯 형식, 원본·후보 버전, 열기·받기 동작을 실제 문서 미리보기 위에 배치했다. |

## 실제 내보내기와 서체

| 독립 파일 | 검수한 렌더 |
|---|---|
| [HTML 기획서](proposal.html) | [표지](proposal-first.png) · [프로젝트 목적과 검증 범위](proposal-content.png) |
| [HTML 발표자료](presentation.html) | [1/9 표지](presentation-first.png) · [다음 버튼으로 연 2/9 본문](presentation-content.png) |
| [SVG 배치도](plan.svg) | [존·전시품 범례와 표기](plan-first.png) |

Pretendard Variable v1.3.9의 원본 WOFF2는 2,057,688바이트이며 SHA-256은 `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4`다. 워크벤치와 인라인 도면은 같은 서버 요청 1회를 공유한다. 독립 문서는 글꼴과 라이선스를 파일당 한 번 포함하며 이 예시의 출력 크기는 약 2.8 MB다. [업스트림 원본](https://github.com/orioncactus/pretendard/tree/v1.3.9/packages/pretendard/dist/web/variable/woff2) · [배포 라이선스](https://github.com/orioncactus/pretendard/blob/v1.3.9/LICENSE)

로컬 폰트 소스를 비활성화한 Edge에서 제목·객체 목록·Project 썸네일·Spatial SVG의 한국어 글리프에 실제 웹폰트 사용을 확인했다. 저장한 HTML 2개와 SVG는 네트워크까지 차단한 뒤 파일로 열었다. 세 파일 모두 Pretendard Variable의 `isCustomFont=true` 기록이 있다. [화면 실측](checks.json) · [선택 전환과 글꼴 요청](selection-font.json) · [독립 파일 검증](exports.json)

## 기능과 데이터 검증

- 전체 pytest 357개 통과. 기존 Starlette 사용 중단 경고 1건. 출력 호출 형식에 맞춰 테스트 대역을 수정한 뒤 전체를 재실행했다. 최종 출력·도면 대상 검사 30개, UI 스크립트 문법, 변경 JS 3개 문법과 Git 공백 검사도 통과했다.
- 실제 편집 화면에서 X=999 거절 후 입력 초안과 기존 모델 좌표를 확인했다. 유효한 이동 22.94→22.95 m를 적용하고 Undo로 22.94 m를 복구했다. Y는 25.92 m다. [입력값과 모델값](edit-check.json)
- 390 × 844 Edge 터치 에뮬레이션 9/9 통과. 하단 내비에서 공간 이동, 전시품 선택, 시트 열기·닫기, 도구 열기, Project 복귀를 수행했다. [선택 화면](mobile.png) · [터치로 연 시트](mobile-sheet-390.png) · [닫은 뒤 도구](mobile-tools-390.png) · [검사별 결과](mobile-results.json)
- 운영 저장소 두 곳의 `workbench_projects.json`과 `current_model.json` 총 4개는 작업 전후 SHA-256이 일치했다. 검수 시점의 HEAD는 동일했고 변경은 미커밋 상태였다. [파일별 해시](integrity.json)

## 변경 파일과 남은 검토

화면은 `workbench_ui.js`, `workbench_ui.css`, `workbench_refinement.js`, `workbench_refinement.css`에서 변경했다. 서체와 출력은 `app.py`, `exhibit_font.py`, `assets/fonts/pretendard/{PretendardVariable.woff2,LICENSE}`, `html_export.py`, `engine.py`의 SVG 표시 부분, `drawing_sheet.py`에서 변경했다. `DESIGN.md`의 폰트 공급 기준, `scripts/workbench_e2e_cdp.mjs`의 인라인 도면 선택자, `tests/test_html_export_p208.py`, `tests/test_svg_annotations_p208.py`를 현재 출력에 맞췄다.

이 체크포인트의 기능 검사에서 남은 차단 결함은 발견되지 않았다. 가독성을 위해 작은 존은 도면에 ID만 표시하며 전체 이름은 범례에 있다. 독립 SVG와 앱 도면·목록·속성창·썸네일은 같은 전시품 번호를 표시한다. 실기기·다른 브라우저·인쇄 결과와 전체 브라우저 회귀 시나리오는 이번 검증 범위 밖이다. 후속 수정과 디렉터 검토는 완료됐으며, [최종 검수 판단](../../../art-direction-20261202.md#director-closeout--reviewed-implementation)에 기록했다. 사용자 시각 승인과 출시 검증은 별도다.
