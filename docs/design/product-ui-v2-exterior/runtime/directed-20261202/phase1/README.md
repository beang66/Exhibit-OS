# 디렉터 체크포인트 1 · 2026-12-02

검수 대상은 기존 `feat/product-ui-v1`의 미커밋 구현이다. 기준 HEAD는 `319d0f8`이며 Work 스레드는 `01a236ac-533e-7cf3-bb29-81688a052427`이다. 1–3절 구현 및 제작자 시각 검수를 완료했다. 디렉터 시각 승인 대기.

## 실제 화면

| 상태 | 화면 | 확인 내용 |
|---|---|---|
| Project | [1440×900](project.png) | 109px 제목 영역 아래 실제 선택안 도면 1017px, 우측 312px 열에 BX 평가·진행·작업 이어가기 |
| Spatial | [미선택](spatial.png) | 레이어 212px, 모델 도면, 288px 후보 요약. 치수선을 입구 주석 바깥으로 옮김 |
| Spatial 선택 | [객체 속성](selected.png) | 도면의 1번 OPS-STORE와 Z7 운영·지원 문맥, 좌표·검증·반영 순서 |
| A/B/C | [동일 입력 비교](comparison.png) | GEN-04 / GEN-01 / GEN-02. 같은 현장 외곽과 축척, 존 ID·전시품 번호. 현재 안은 상단 검정선과 선택 문구로 표시 |
| 좁은 화면 | [390×844 선택](mobile.png) | B안의 같은 객체가 하단 속성창에서 열림. 터치로 목록·속성·도구 열기 및 닫기 검증 |

## 데이터와 실행

실행 주소는 [격리된 CES 프로젝트](http://127.0.0.1:8897/general)다. 코드 경로는 `C:/myproject/Exhibit-OS-Spatial-Studio`, 검수 저장소는 `%TEMP%/exo-directed-pilot-f772c0f5d60f49748555bddca15532c2`다. 기존 `workspace/ces2027-fixes`의 카탈로그와 모델을 복사했다. 프로젝트는 PJT-HYUNDAI-CES2027-PILOT, 케이스는 HYUNDAI-CES2027-CONCEPT-01, 제목은 ‘움직임을 증명하다’다. 40×30m 가정 외곽, 7존, 전시품 10개, 6단계 방문 순서, 선택된 컨셉, 참고 자료 4건, 한국어 목표·관람객·경험·제약·예산·일정이 있는 예시다. 미승인 개념이며 현장 실측 전이다.

복원 시 후보 한 개였으므로 같은 입력 Rev 3으로 격리 사본에서 세 후보를 생성했다. 3/3 기하 검사를 통과했고 A안 캡처의 후보 Rev는 1이다. 120㎡ 초기 예시는 별도로 확인했다.

## 변경 파일

- `workbench_refinement.css`의 공통 크기·서체 토큰을 정리하고 PC 화면 배치를 `workbench_ui.css`로 옮겼다. 여섯 PC 화면의 헤더·내비·마크·상태줄을 통일했다. 모바일의 52px 헤더와 하단 내비는 유지했다.
- `workbench_ui.js`, `workbench_refinement.js`에서 기존 조작 요소를 재사용해 제목·도면·작업 순서를 정리했다. 선택 인스펙터의 입력 뒤에 검증 상태가 오고, 비교도는 모델의 실제 출입구·역할·객체를 렌더한다. 좁은 존에는 ID를 사용한다.
- `html_export.py`의 기획서·발표자료 공통 서체를 정렬했다. `DESIGN.md`의 이전 셸 치수·디자인 기준과 `scripts/workbench_e2e_cdp.mjs`의 이전 배치 검사를 갱신했다.

## 검증과 범위

- 브라우저 실측에서 여섯 화면 모두 헤더 62px, 상태줄 34px, 가로 넘침 없음. 브라우저의 실제 글리프 사용 기록에서 제목·SVG 존 이름은 Pretendard Bold, 레이어 이름은 Regular였다. 새로 생성한 기획서·발표자료 제목은 Pretendard ExtraBold였다. [실측 기록](checks.json) · [문서 서체와 120㎡ 예시](font-and-small.json)
- 객체의 X=999 입력을 거절하면서 초안을 보존했다. 유효 이동 22.94→22.95m 후 되돌리기로 22.94m를 복구했다. Y=25.92m 유지. [편집 기록](edit-check.json)
- 좁은 화면 터치 9/9 통과. [검사별 결과](mobile-results.json)
- workbench UX·refinement·HTML 출력·후보 비교 대상 pytest 31개 통과, 기존 Starlette 사용 중단 경고 1개. 마지막 HTML 스타일 수정 뒤 출력 검사 18개 재통과. 소형 예제의 기존 PROJECT_FIDELITY 브라우저 검사, UI 문법 검사, 두 JS의 node --check, git diff --check 통과.
- 시각 검수에서 비교도는 후보 간 위치를 빠르게 대조하도록 ID를 표시한다. 긴 존 이름 전체와 개별 객체 설명은 상세 도면·레이어에서 확인한다. 외부 PC 폰트와 실기기·보조기술, 전체 테스트는 이번 검수 범위 밖이다.

다음 디렉터 검토 후 진행할 범위는 Brief·Concept·Critique·Deliverables의 본문 위계와 출력 HTML의 팔레트·문서 구성이다. 커밋·푸시·배포·외부 게시 없음.
