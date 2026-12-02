# 디렉터 리뷰 3 · 전시품 번호와 Project 작업 썸네일

격리된 1,200㎡ 프로젝트의 후보 A(GEN-04)와 B(GEN-01)에서 전시품 10개 각각의 실제 SVG 출력 번호를 Project 도면, Spatial 핀 및 목록과 대조했다. A/B/C 비교 썸네일도 같은 번호를 표시했다. 양 후보의 속성창에서 OPS-STORE는 **07**, EVIDENCE-WALL은 **03**이었다. 각 후보 JSON의 SHA-256은 화면 전환 전후 일치했다. [표시 경로별 실측값](numbers.json) · [독립 SVG](../plan.svg)

**화면 검수** · [Project](project.png) · [Spatial](spatial.png) · [07번 선택과 속성창](selected.png) · [A 선택 비교](comparison.png) · [B 선택 비교](comparison-b.png). 다섯 이미지를 1440×900에서 확인했다.

- `workbench_ui.js`와 `workbench_refinement.js`의 네 표시 경로에서 하나의 번호 계산 함수를 사용한다. 장애물과 전시품을 합친 참조 사본을 전체 ID의 유니코드 코드 포인트로 정렬하고 동률은 원래 순서로 구분한다. 원래 배열 순서와 ID 기반 편집 경로는 유지했다.
- 브라우저 함수를 실제 Python `svg_annotations.entity_numbers()`와 대조했다. 장애물·전시품 간 동일 ID, 한글, 보조 평면 문자, BMP 사적 영역 문자, 결합 악센트, 대소문자와 ID 접두사를 포함한 10개가 모두 일치했다. 입력 직렬화 결과도 그대로였다.
- 실제 작업 버튼의 장식 이미지는 후보 SVG로 디코딩됐고 버튼은 Spatial로 이동했다. 캐시를 끈 검증에서 `true` 또는 `false` 이미지 요청은 0건이었다.
- 격리 후보 A에서 OPS-STORE를 ID로 선택하고 X=999 거절, X=22.95 m 이동, Undo를 실행했다. 원래 모델 좌표 (22.93732658, 25.9205378)가 정확히 복구됐으며 선택 ID와 표시 번호 07이 유지됐다. [편집 기록](edit-check.json)
- `scripts/workbench_e2e_cdp.mjs`의 Project 검사에 유니코드·동률·입력 보존과 썸네일 주소 검사를 추가했다. 해당 브라우저 검사, UI 문법 검사, 변경 JS 문법 및 Git 공백 검사가 통과했다. 비교 화면 촬영 후 격리 프로젝트를 후보 A의 Project 화면으로 복귀시켰다.

브랜치는 `feat/product-ui-v1`, HEAD는 `319d0f845b0dc8882c2eeaac246278a0a2b2d1da`다. 운영 데이터 4개의 SHA-256을 기존 기준과 다시 대조했다. 이번 검증은 두 수정의 영향 경로에 한정했고 전체 회귀는 재실행하지 않았다. 최종 시각 승인은 디렉터 검토 대기다.
