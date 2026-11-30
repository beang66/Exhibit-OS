# 03 · 시각 크리틱과 재검수 — EXO-UX-01

**판정: Designer 시안 게이트 충족.** 제품 구현·실무자 사용성·Master 인수는 별개다. 평가 대상은 로컬 HTML 시안. 현행 제품은 `/general`, `eb0782f` [진단](01-diagnosis.md)과 `before/`로 비교한다. `mockups/`는 구현 후 캡처가 아니다.

## 1. 비교 기준과 실제 과업

| 화면 | 현행 문제 → 시안에서 확인한 작업 중심 | 데스크톱 / 모바일 |
|---|---|---|
| 프로젝트 | 좌 입력·우 이력에 압축된 현황 → 단계와 다음 행동, 평면이 한 작업표에 보임. DXF·JSON·해상도 없음. | [1440](mockups/project-1440.png) / [390](mockups/project-390.png) |
| 브리프 | 상시 근거 패널 속 중복 컨셉 → 문서에서 브랜드·목표·관람객을 편집하고 근거만 사이드에 읽음. | [1440](mockups/brief-1440.png) / [390](mockups/brief-390.png) |
| 컨셉 | 양쪽 중복 텍스트 카드 → 3안의 순서도·메시지·근거를 한 보드에서 비교. 1·2안에 순서가 같음도 그대로 표현. | [1440](mockups/concept-1440.png) / [390](mockups/concept-390.png) |
| 공간 | 좁은 도면·상시 좌표 폼 → 큰 평면·대안 도크, 선택해야 속성이 열림. | [1440](mockups/spatial-1440.png) / [390](mockups/spatial-390.png) |
| 검토 | 중앙 비교표와 숨은 근거 → 확인 항목이 중심. 기계 검사·사람 평가·승인을 분리. | [1440](mockups/critique-1440.png) / [390](mockups/critique-390.png) |
| 산출물 | 누르면 처음 보이는 문서, 원본 반영과 열람 혼재 → 현재 후보 미리보기와 기준 버전, 원본 링크·내보내기 명시. | [1440](mockups/deliverables-1440.png) / [390](mockups/deliverables-390.png) |

- **동종 사용자 과업:** Ortelia Curator [공식 디자인 패널 문서](https://ortelia.com/docs-2/the-ortelia-curator-2020-design-panel-overview/)와 [전시품 배치](https://ortelia.com/docs-2/placing-and-manipulating-artwork/)에서 작품 목록의 선택·장면 찾기와 필요 시 패널 접기를 확인했다. Exhibit OS는 전시품 ID가 도면과 연결되는 점만 취하고, 3D 배치·사이즈 조작 대신 검증 가능한 X/Y 및 Undo를 유지한다.
- **상용 비교 과업:** Autodesk [Forma 비교 튜토리얼](https://www.autodesk.com/learn/ondemand/tutorial/compare-analysis-with-forma)의 Compare 진입→분석 나란히 보기→맥락 상세를 기준으로 삼았다. Exhibit OS는 공간 탭의 [동일 입력 도면+지표 3안](mockups/states/spatial-compare-1440.png)을 같은 위치에 비교하되, 환경 해석·3D·임의 품질 점수는 추가하지 않는다. Linear·Figma·Milanote·Vercel은 정보 밀도, 선택 뒤 상세, 근거 노트, 상태 일관성의 방향 참고에 한정. 공개 공식 문서의 과업·화면 설명을 참고했으며 상용 제품에 로그인해 직접 수행한 비교나 시간 실험은 **미실시**.

## 2. 필수 8개 게이트 — 최종 시안 자기 크리틱

기준: 8 = 핵심 과업 표현 충족, 일부 실제 상호작용 검증 필요 / 9 = 대표 폭과 상태에서 근거로 비교 확인 / 10 = 예외까지 재현하고 사용성 리스크 없음. 시안 범위에서만 매긴 점수이며 달성 목표에 맞춰 구현·UT의 미검증을 지우지 않는다.

| 게이트 | /10 | 확인한 근거 / 남은 한계 |
|---|---:|---|
| 정보구조·작업흐름 | 9 | 헤더의 실제 진행 단계와 보는 탭 분리. [프로젝트](mockups/project-390.png)에서 현재→다음 행동을 확인. 현행 엔진이 배치 최초 생성 후 컨셉을 제공한다는 순서를 인계에 명시. 현행→시안 작성 흐름은 정적 시안에서 일부만 조작 가능. |
| 시각 위계·밀도 | 9 | [현행 프로젝트](before/project-1440.png)의 큰 다음 카드·좌우 패널 제거, 평면과 단계 먼저. [검토](mockups/critique-1440.png)에서 기계 통과보다 사람 확인 목록이 중심. 산출물 모바일은 문서 범위와 버전이 세로로 이어져 스크롤 필요. |
| 타이포·정렬 | 9 | [브리프](mockups/brief-1440.png)의 문서 여백·목표 강조, 대안 숫자 정렬·좌표 단위·면적 구분. 390px Z2 라벨을 기하 변경 없이 전시품 위쪽으로 이동. HTML 출력 스냅샷의 작은 부분은 확대/원문에 의존. |
| 컴포넌트 일관성 | 9 | 제품 기존 토큰, 버튼·선택·유효성 칩·포커스 반복 구조. 토큰 대비 표본(흰색/강조 9.01:1, 보조/흰색 7.41:1, 경고 5.96:1, 위험 5.99:1). 전체 접근성 감사나 WCAG 적합 선언은 하지 않음. |
| 작업 영역 활용 | 9.5 | [현행 공간](before/spatial-1440.png)의 도면 영역 약 800×580 → [시안](mockups/spatial-1440.png) 1208×694 (Chrome에서 캔버스 컨테이너 실측). 6화면×5뷰포트에서 문서·본문 가로 넘침 0. 좁은 폭에서 산출물 작업을 없애지 않고 폭을 줄임. |
| 인터랙션 | 8.5 | 모바일의 객체 선택→시트→닫기, 데스크톱 비교 토글, 오류→설정, 토스트 닫기, 잘못된 입력 포커스 및 stale 액션 차단을 브라우저에서 점검. 모델 변경·실제 저장/Undo·스크린리더·실기기 입력은 구현 검수 대상. |
| 전문 BX 도구 적합성 | 9 | [컨셉](mockups/concept-1440.png)의 메시지와 방문 순서, [비교](mockups/states/spatial-compare-1440.png)의 대안·검증된 수치, [검토](mockups/critique-1440.png)의 근거·조치·관련 객체가 전시 판단을 지원. 동선 거리≠경험 품질, 가상/미승인/AI 아님 고지가 보임. 실제 BX 기획자 사용성 평가는 **미실시**. |
| 기능 보존·데이터 정확성 | 9 | [F-01–67](02-scenario-ia.md) 기존 HTML/JS ID·생성 패턴 108개와 대조해 미매핑 0. 예시의 3안·수치·출력 원본을 로컬 API에서 대조. 이동·DXF 검수·평가·다운로드의 제품 회귀는 후속 카드. |
| **평균** | **9.0** | **최저 8.5**. 점수와 별도로 화면·상태·매핑·API·재캡처 증거를 확인. |

## 3. 결함 → 수정 → 동일 경로 재캡처

| 결함 / 심각도 | 이전 → 최종 | 재검수 결과 |
|---|---|---|
| R1-01 · major: 1024/960/390에서 현재 단계가 안 보임 | [390 이전](mockups/review/project-390-r1.png) → [390 최종](mockups/project-390.png) | 화면/프로젝트, 현재 단계, 다음 행동, 미승인·Revision 동시 노출. 6개 기본 화면에 동일 적용. |
| R1-02 · blocker: 태블릿에 버전·내보내기 진입점 없음 | [1024 이전](mockups/review/deliverables-1024-r1.png) → [1024 최종](mockups/deliverables-1024.png) / [960 최종](mockups/deliverables-960.png) | 오른쪽 영역 복구, 원본 기획서와 후보를 분리. [stale](mockups/states/deliverables-stale-1024.png)는 원본 Rev 2/후보 Rev 1 구분, 후보 내보내기 비활성. |
| R1-03 · major: 모바일에서 Z2가 객체에 붙고 선택 뒤 저장을 즉시 누르기 어려움 | [기본 이전](mockups/review/spatial-390-r1.png) / [선택 이전](mockups/review/spatial-selected-390-r1.png) → [기본 최종](mockups/spatial-390.png) / [선택 최종](mockups/states/spatial-selected-390.png) | 라벨만 이동, 별도 선택 진입점, 시트의 편집 폼은 스크롤하고 저장·Undo는 하단 6탭 위에 고정. |
| R1-04 · major: 고정 픽셀 2 m 막대·무효 상태의 비교/반영·오류 복구 | [공간 1440](mockups/spatial-1440.png), [스켈레톤](mockups/states/spatial-loading-1440.png), [공간 오류](mockups/states/spatial-error-390.png), [공간 stale](mockups/states/spatial-stale-1440.png) | 2 m 막대를 SVG 실측 폭에 연동. 1440에서 막대 141.88px / 도면 환산 141.88px. 로딩·빈·오류·stale은 비교/반영 차단, 오류의 `고급 설정에서 조건 수정` 이동 확인. |
| R1-05 · major: 잘못된 입력·예시 진입·이전 후보 혼동 | [브리프 오류](mockups/states/brief-error-390.png), [저장 토스트](mockups/states/brief-saved-390.png), [시연 데이터](mockups/states/project-example-390.png), [산출물 stale](mockups/states/deliverables-stale-390.png) | 오류 필드에 레이블·aria 오류·포커스, 토스트 닫기. 모바일에서도 예시 팝오버가 열리고 기존 Studio로 이동 가능. stale 후보와 원본 표기/열기 권한 분리. |

상태 증거: [빈](mockups/states/concept-empty-1440.png), [선택](mockups/states/spatial-selected-1440.png), [로딩](mockups/states/spatial-loading-1440.png), [오류](mockups/states/spatial-error-1440.png), [포커스](mockups/states/spatial-focus-1440.png), [호버](mockups/states/concept-hover-1440.png)와 위 표. `?state=…`는 스냅샷용 UI 분기이며 실제 고객·CAD·AI 작업을 수행하지 않는다. 이 카드의 판정은 시안 자기 크리틱과 같은 경로 재검수이며, EXO-UX-02에서 구현의 독립 Designer 재검수가 필요하다.

## 4. 확인 범위

- **증거 파일:** 기준 12장 + 시안 뷰포트 85장(기본 30·상태 55), 이전 시안 비교용 4장, 재사용한 HTML 제안서 미리보기 이미지 1장. PNG IHDR 및 이름으로 쌍·가로/세로 검증. 현행 12장은 보존. 수정 대상만 재캡처.
- **로컬 Chrome:** 1440×900 / 1280×800 / 1024×768 / 960×768 / 390×844 5개 폭의 기본 30조합, 필수/복구 상태 22조합 확인. 시안 런타임 예외 0. 완료 기준의 레이아웃·상태 렌더 검증이지 제품 기능 회귀는 아님.
- **데이터:** `compact_72_brief`를 `/api/general/examples/compact_72_brief`에서 로드, 합성 입력 3안·0.5 m 설정으로 `/api/general/generate` → `/compare`와 후보 JSON 확인. 원본 입력 Revision 1, 면적 72㎡(가용 71.64㎡), `SCREEN` X/Y 3.00/5.50 m, 비교 이동거리 13.08/17.08/20.08 m, 기하 통과 3/3. 후보의 기획서 HTML·발표 HTML·모델 JSON·SVG 읽기 모두 HTTP 200. `lshape_216` 입력 읽기 확인, 해당 후보 생성/실측 도면/현장 안전 검증 아님.
- **미실시:** 실무 BX 기획자 UT, 실기기, 전체 접근성(스크린리더·고배율 포함), 새 제품의 저장·Undo·권한·CADCraft 실제 동작, Master 인수. 제품 파일·CAD 원본·원격 저장소·운영 변경 없음.
