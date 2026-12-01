# 05 · Product UI v1 구현 차이표

EXO-UX-02 `t_c57e13b5` · 제품 `/general` · JB 2026-12-01 14:54 KST 승인. 시각 기준은 [종합 SVG 0](reference/jb-approved-0.svg)과 [SVG 1–6](reference/)이며, 앞서 불합격한 설계 인수판 `b35bafe`는 시각 기준에서 제외한다. 기능 계약은 [F-01–67](02-scenario-ia.md#4-기능-인벤토리--새-위치-매핑)과 `1b92468`의 Revision 회귀를 유지했다.

## JB 승인 SVG → 실제 제품

| 기준 | 실제 제품 구조 | 차이와 근거 | 실화면 1440×900 · 1024×768 · 390×844 |
|---|---|---|---|
| 0 · 공통 | 레일과 본문을 가로지르는 검은 상단 바, 6개 탐색 항목, 현재 단계·다음 행동 | `Share project` 대신 이미 있는 다음 행동을 사용. 공유·별도 프로젝트 관리 기능 추가 없음. 태블릿은 라벨 레일, 폰은 키보드 접근 가능한 한 벌의 하단 탭. | 아래 6화면 공통 |
| [0/1 · 프로젝트](reference/jb-approved-1.svg) | 넓은 배치 개요 + 세로 진행표, 아래 최근 작업 3칸. 입력·속성 상시 패널 없음 | 현재 후보 JSON에서 개요를 그린다. 후보가 없거나 stale이면 미검증 입력 외곽만 보여 주고 이전 썸네일을 제거한다. 입력 외곽·존 프로그램·사람 확인은 별도 읽기 섹션. | [1440](after/jb-approved/project-1440.png) · [1024](after/jb-approved/project-1024.png) · [390](after/jb-approved/project-390.png) |
| [2 · 브리프](reference/jb-approved-2.svg) | 중앙의 문서 한 장: 반영 가능한 브리프 → 현장 조건 → 존 요구 표 → 출처 | 별도 목차/근거 레일 없음. 현장과 JSON 링크는 공간 고급 설정을 열며, 표는 현재 프로그램의 목표/최소 면적만 표시한다. | [1440](after/jb-approved/brief-1440.png) · [1024](after/jb-approved/brief-1024.png) · [390](after/jb-approved/brief-390.png) |
| [3 · 컨셉](reference/jb-approved-3.svg) | 좌측 브리프·출처 메모, 우측 넓은 초안 하나와 하단 두 안의 비대칭 보드 | 실제 규칙 초안의 논지·대표 존·방문 순서. 임의 이미지나 가상 KPI 없음. 큰 카드는 보드의 배치이자 읽기 시작점이며 우수 순위가 아니다. 상세는 선택 시에만 열림. | [1440](after/jb-approved/concept-1440.png) · [1024](after/jb-approved/concept-1024.png) · [390](after/jb-approved/concept-390.png) |
| [4 · 공간](reference/jb-approved-4.svg) | 제도면 중심, 상단 전용 조작 줄과 대안·하단 도크 | 실모델 도면·축척/표제란 유지. 시안의 우측 열은 선택 시에만 열리는 속성으로 해석한다. 기본은 전폭이고, 폰 선택 시 하단 시트. DXF·JSON·해상도는 고급 설정만. | [1440](after/jb-approved/spatial-1440.png) · [1024](after/jb-approved/spatial-1024.png) · [390](after/jb-approved/spatial-390.png) |
| [5 · 검토](reference/jb-approved-5.svg) | 심각도·근거가 붙은 전폭 목록, 선택 행 안에서 조치·출처 펼침 | 기계 검사/사람 평가/승인을 독립된 압축 상태줄로 보존. 확인 근거와 편집 폼을 별도 우측 패널로 보내지 않는다. 접기·Esc가 해당 행으로 복귀한다. | [1440](after/jb-approved/critique-1440.png) · [1024](after/jb-approved/critique-1024.png) · [390](after/jb-approved/critique-390.png) |
| [6 · 산출물](reference/jb-approved-6.svg) | 기획서·발표자료·SVG의 세 표지 아래에 선택 파일의 버전·내보내기와 실제 본문 미리보기 | 표지에는 현재 후보 데이터만 표시. 기존 실제 HTML을 격리 프레임으로, SVG/JSON도 같은 Revision으로 미리 본다. JSON/DXF 제어와 원본 HTML은 구분한다. | [1440](after/jb-approved/deliverables-1440.png) · [1024](after/jb-approved/deliverables-1024.png) · [390](after/jb-approved/deliverables-390.png) |

- 같은 Chrome 경로의 집중 증거: [프로젝트 stale 복귀](after/jb-approved/project-cross-tab-stale-return-390.png) · [모바일 브리프 반영 포커스](after/jb-approved/brief-draft-apply-focus-390.png) · [선택 속성](after/jb-approved/spatial-selected-1280.png) · [모바일 저장 토스트](after/jb-approved/spatial-saved-toast-390.png) · [검토 인라인 상세](after/jb-approved/critique-inline-1440.png) · [격리 발표자료](after/jb-approved/deliverables-presentation-1024.png) · [stale 산출물](after/jb-approved/deliverables-stale-390.png) · [216㎡ 예시](after/jb-approved/spatial-lshape-390.png).
- 승인 SVG 7개는 Aside에서 직접 렌더했다. 제품은 실제 Chrome의 배치·포커스·터치 및 캡처로 대조했고 PNG 픽셀의 육안 판정은 별도다. 기본 캡처 데이터는 가상 `compact_72_brief`이며 실무 BX 사용성 증거가 아니다. Designer는 같은 `/general`과 `after/jb-approved/`를 8게이트로 새로 판정한다.

### JB 승인판 재검수 · 검토 포커스와 모바일 공통 바 (F-01/07/11/37/38/64)

승인 SVG와 6개 화면의 구성은 그대로다. **최신 캡처**는 [`after/jb-approved/keyboard-r1/`](after/jb-approved/keyboard-r1/)의 기본 18장(6화면 × 3폭)과 아래 8장이다. 위 표의 PNG는 최초 승인판 구현 이력이다.

| 지적 | 변경 및 Chrome 확인 | 집중 캡처 |
|---|---|---|
| P1 · 검토 상세 진입/복귀 | 가상 `compact_72_brief` 생성 → 검토. 390×844 `현장 실측`, 1024×768 `설치·운영 조건`을 하단 가장자리에 두고 Enter. `닫기`에 초점이 오면 상단 바와 하단 한계 사이로 필요한 만큼 즉시 스크롤한다. `닫기`의 y 범위는 각각 613.97–650.56(하단 탭 시작 784), 718.92–755.52(화면 끝 768)이고 중앙 히트도 실제 버튼이다. Esc·닫기 Enter·Shift+Tab 뒤 같은 행 Enter 모두 보이는 원래 행으로 복원한다. 모바일 출처 기록은 Tab으로 펼친 폼의 모든 필드와 기록 버튼까지 이동하며 Esc로 진입 버튼에 복귀한다. | [열기 390](after/jb-approved/keyboard-r1/critique-edge-open-390.png) · [Esc 390](after/jb-approved/keyboard-r1/critique-edge-escape-390.png) · [열기 1024](after/jb-approved/keyboard-r1/critique-edge-open-1024.png) · [Esc 1024](after/jb-approved/keyboard-r1/critique-edge-escape-1024.png) · [출처 폼](after/jb-approved/keyboard-r1/critique-source-keyboard-390.png) |
| P2 · 390px 스크롤 중 프로젝트·현재 단계·다음 행동 | 검토의 PageDown과 브리프 근거까지 End 이후에도 상단 바 하단 y=89.88 유지. 프로젝트명·진행·다음 행동의 실제 히트와 다음 행동을 터치해 컨셉으로 이동하는 것을 확인했다. 두 탭 stale 복구 경로에서는 `브리프 반영으로 이동` 뒤 실제 반영 버튼이 두 고정 바 사이에 표시되고 터치/Enter로 반영된다. 자동 저장·생성은 없다. | [스크롤한 검토](after/jb-approved/keyboard-r1/critique-scrolled-header-390.png) · [브리프 근거](after/jb-approved/keyboard-r1/brief-evidence-header-390.png) · [브리프 반영 초점](after/jb-approved/keyboard-r1/brief-draft-apply-focus-390.png) |

`EXO_QA_EDGE_ONLY=1 node scripts/workbench_e2e_cdp.mjs`는 합성 예제로 두 가지 지적을 집중 재현한다. 전체 E2E도 같은 경로를 실행한다. 독립 육안 검수는 Designer 레인에서 별도로 진행한다.

## 이전 인계판 이력 (현행 시각 기준 아님)

아래는 앞선 구현의 기능 보존·Designer 지적 이력이다. `after/` 최상위 PNG는 그 당시의 실제 제품 Chrome 렌더다.

| 화면 | 인계 시안 → 구현 | 시안과 달라진 부분 / 검토 포인트 | 1440×900 · 1024×768 · 390×844 |
|---|---|---|---|
| 프로젝트 | 한 본문에 프로젝트 이름·미승인, 상태 스텝퍼, 가정 평면, 존 프로그램·사람 확인, 작업/산출물 | 입력·속성 패널 없음. 평면은 검증된 배치와 혼동하지 않도록 **입력 외곽**을 그리고, 시연 데이터 5종은 공통 대화상자에 둔다. | [1440](after/project-1440.png) · [1024](after/project-1024.png) · [390](after/project-390.png) |
| 브리프 | 브랜드·목표·관람객을 편집하는 문서와 별도 근거/현장 레일 | 저장은 작성 중인 프로그램에만 반영한다. 이전 후보가 있으면 무효화한다. 현장·JSON은 공간 설정으로 이동; 태블릿·폰에서는 근거를 문서 아래로 보낸다. | [1440](after/brief-1440.png) · [1024](after/brief-1024.png) · [390](after/brief-390.png) |
| 컨셉 | 브리프 요약, 실제 후보의 3개 규칙 템플릿, 순서 다이어그램과 출처 보드 | 현행 엔진대로 **배치 생성 뒤** 제공한다. 중복 근거 패널은 없애고 선택 상세에 영향 가설·제작 주의·근거를 둔다. 같은 순서라면 같은 값으로 표시한다. | [1440](after/concept-1440.png) · [1024](after/concept-1024.png) · [390](after/concept-390.png) |
| 공간 | A/B/C, 벡터 도면, 축척·표제란·범례, 대안/동선 분석 도크, 선택형 속성 | 도면과 범례/표제란을 나란히 얹기보다 연속 시트로 붙여 줌·좁은 폭에서 덜 가린다. 도면+수치 카드는 공간 비교, 계산 근거 표는 검토 비교에 둔다. DXF·JSON·해상도는 고급 설정 대화상자 하나에만 둔다. | [1440](after/spatial-1440.png) · [1024](after/spatial-1024.png) · [390](after/spatial-390.png) |
| 검토 | 기계 검사·사람 평가·승인 요약과 항목/비교/사람 평가 전환, 선택 상세와 출처 기록 | 한국어 목록 제목·상태와 서버 근거 원문을 함께 사용한다. 명시된 출처 ID만 표시하고 연결 정보가 없는 객체로 이동하는 버튼은 만들지 않는다. | [1440](after/critique-1440.png) · [1024](after/critique-1024.png) · [390](after/critique-390.png) |
| 산출물 | 형식 목록·실제 HTML/SVG/JSON 미리보기·버전/열기 | 원본과 후보를 구분한다. 후보 기획서와 발표자료 첫 장표는 같은 Revision의 읽기 전용 미리보기다. 전체 장표 이동과 인쇄는 새 탭에서 한다. 워크벤치 읽기 라우트는 입력 Revision·입력 SHA-256·후보 전체 스냅샷에 묶어 바뀐 후보를 409로 거절한다. | [1440](after/deliverables-1440.png) · [1024](after/deliverables-1024.png) · [390](after/deliverables-390.png) |

## 기능 이동 및 증거

| 매핑 | 주 경로 | 검증 범위 |
|---|---|---|
| F-01–12 | 공통 좌측 레일/모바일 하단 탭, 상단 프로젝트·활성 화면·현재 단계·다음 행동·미승인/Revision, 원본 HTML은 산출물 | 6개 탭/패널 연결, roving Tab·End, 화면과 독립된 단계, 5개 뷰포트 헤더. |
| F-13–22 | 시연 데이터 대화상자, 공간 고급 설정 DXF 검수·JSON 편집/정리/저장·대안 수/해상도·생성 | 브라우저의 예시 교체, 입력 변경 무효화, DXF 추출/만료/재추출/미승인 JSON 반영 및 실패 복구. 다운로드·대안 수/해상도 조작은 연결 보존 확인; 모든 옵션 조합 실사용 검증은 아님. |
| F-23–33 | 프로젝트 표지·스텝퍼·외곽·존 프로그램·남은 확인, 브리프 문서·근거 | 실제 프로그램 값과 헤더 동기화, 브리프 오류 포커스·성공 토스트·이전 후보 차단. |
| F-34–39 | 컨셉 카드+상세+레퍼런스, 검토의 항목/출처와 사람 평가 | 컨셉 3안→선택 후 상세, 출처 대조·권리, BX 4축 근거/수정 사항의 저장과 JSON 재조회. |
| F-40–52 | 공간 도면/레이어/표제란/축척·동선 도크·동일 입력 A/B/C·선택 속성 | 비교 카드 3안/5종 지표/파레토·검토 표·단위 없는 미평가, SVG 줌/맞춤·일반 휠, 선택 전 상세 없음, 핀·좌표 거부/복원·이동·Undo·권한 없음. |
| F-53–67 | CADCraft 복사본 열기, 원본 반영 확인, 후보 산출물, 검토 요약/이력, stale·피드백, 작업 화면 계약 | CADCraft 연결 및 어댑터 계약(기존 pytest, GUI 제외), 후보 산출물 4종의 Revision/digest 일치와 오래된 URL 409, stale 재생성, 로딩·오류·포커스/모션. 원본에 쓰는 최종 버튼은 브라우저 QA에서 승인하지 않았다. |

## Designer 1차 검수 지적 반영

| 항목 | 수정 및 실브라우저 증거 | 다시 볼 화면 |
|---|---|---|
| F-55/56 · 산출물 미리보기 | `sandbox`에 권한을 추가하지 않고 서버도 CSP로 스크립트를 막는다. 발표자료는 첫 장표 1장, 기획서는 본문을 표시하며 작동하지 않는 인쇄/이동 버튼은 숨긴다. 독립 HTML에서 발표자료 `1/7 → 2/7`, 두 문서의 인쇄 핸들러 호출을 확인했다(인쇄 대화상자/PDF 생성은 제외). 미리보기와 내보내기의 원본·후보 Revision과 스냅샷이 같고 오래된 요청은 409다. | [발표자료 1024](after/deliverables-presentation-1024.png) · [기획서 1024](after/deliverables-1024.png) |
| F-50/62 · 390px 이동 성공 알림 | 객체 속성 시트의 상한 높이 밖에 토스트를 배치한다. 알림이 보이는 상태에서 반영/Undo 버튼 모두 노출·히트 테스트를 통과했다. 터치로 Rev 1→2→1, 알림 닫기, reduced-motion 적용을 확인했다. | [저장 성공 알림과 버튼 390](after/spatial-saved-toast-390.png) |
| F-05 · 1024/960 내비 | 56px 폭은 유지하고 진행 마커 아래에 6개 작업 영역 이름을 계속 표시한다. 두 폭에서 접근성 트리의 이름, 활성 상태·방향키·터치 탭 이동, 참고 자료·현장 DXF·시연 데이터의 터치 진입을 확인했다. | [1024](after/spatial-nav-1024.png) · [960](after/spatial-nav-960.png) |
| F-47/48/64 · 비교 키보드 포커스 | 누른 버튼이 있던 후보 목록에서 포커스를 복원한다. 비교에서 B안 `Enter` → 선택된 B안 버튼 → `Tab`으로 C안 버튼을 확인했다. | [B안 선택 직후 포커스 1440](after/spatial-compare-focus-1440.png) |

## Designer 2차 검수 지적 반영 · F-45/48/49/61

- **이전 화면:** 같은 프로젝트/케이스 ID와 입력 Rev 1을 가진 탭 A(72㎡)·B(216㎡)에서, B가 배치를 생성한 뒤 A가 비교 대안을 바꾸면 216㎡의 6개 존이 A의 72㎡ 표제란과 함께 표시되고 ‘선택안 새 Revision으로 반영’이 활성 상태였다.
- **구현:** 동일한 입력 Revision·입력 SHA-256·대안별 모델 SHA-256을 확인한 스냅샷 묶음으로만 도면, 표제란, 비교 지표 및 썸네일을 렌더한다. 비교의 도면 중심 썸네일은 하단 배치 대안과 같은 렌더러를 사용한다. 탭에 돌아오거나 후보·비교·편집/반영을 조작할 때 불일치를 확인하면 이전 그림/표/속성을 숨기고 조작을 막으며 현재 입력에서 재생성하도록 안내한다.
- **같은 경로 재검수:** 탭 A에서 `compact_72_brief`를 생성한 뒤 `대안 비교`. 탭 B에서 `lshape_216`을 열고 고급 설정 JSON의 `project_id`·`case_id`만 `PJT-BRIEF-DEMO`·`CASE-BRIEF-72`로 바꿔 생성. A로 돌아오면 [공간 stale 경고와 재생성 안내](after/spatial-cross-tab-stale-1440.png), 재생성하면 [A의 72㎡·3존 복구](after/spatial-cross-tab-recovered-1440.png). B에서 정상 비교·6존 도면을 확인했다. 같은 72㎡ 입력을 두 탭에서 사용하면서 B의 컨셉만 바꿔 후보 Revision 1을 유지한 경우에도, A로 돌아오면 스냅샷 불일치로 잠긴다.

## Designer 3차 검수 지적 반영 · F-34/35/61

- **이전 화면:** A의 `GEN-01`에 `CON-FLOW`, B의 같은 후보에 `CON-HERO`를 고르면 입력 SHA-256과 두 숫자 Revision은 같아도 후보 내용은 다르다. 이전 A는 `CON-FLOW · 선택됨`, 선택 상세, `BX 평가 기록`을 현재 결정처럼 표시했다.
- **구현:** 컨셉 화면 진입 및 브라우저 탭 복귀와 선택된 카드의 상세 열기에서 기존 후보 SHA-256 검사를 쓴다. 불일치하면 이전 선택·상세·평가 진입/기록을 현재 근거로 보여 주지 않고, [Revision 불일치 경고와 배치안 다시 생성](after/concept-cross-tab-stale-1440.png)을 표시한다. 사라진 카드·상세에 있던 포커스는 경고로 이동한다. 입력 브리프와 사용자 제공 레퍼런스 읽기는 유지한다.
- **같은 경로 재검수:** `/general` 두 탭에서 각각 같은 `compact_72_brief`로 생성. A `메시지 흐름 중심(CON-FLOW)`을 선택하고 상세 닫기 → B `대표 체험 중심(CON-HERO)` 선택 → A의 컨셉으로 다시 들어가거나 이미 열려 있는 A 탭으로 돌아온다. 별도로 탭 전환 이벤트 없이 A의 기존 카드에서 Enter만 눌러도 같은 경고가 나온다. 재생성하고 다시 선택하면 [정상 상세와 닫기 포커스](after/concept-current-detail-1440.png)가 복구되고, 닫기 또는 Esc는 [현재 선택 카드로 포커스](after/concept-detail-return-focus-1440.png)를 돌려준다. 원본 프로젝트를 변경하지 않았고 공간 반영·산출물 차단도 유지한다.

## Designer 4차 검수 지적 반영 · F-07/27/28/30/61

- **수정 전:** 같은 `compact_72_brief`를 쓴 두 탭에서 입력 SHA-256과 입력/후보 Revision `1`이 같아도, B에서 `CON-HERO`를 선택하면 후보 SHA-256이 달라진다. A의 프로젝트에는 이전 `메시지 흐름 중심 · 진행됨`, 공통 헤더와 표지에는 `BX 평가 기록`이 경고 없이 남았다.
- **수정 후:** 작업대 진입 및 브라우저 복귀의 스냅샷 검사에 예외 화면을 두지 않는다. 불일치하면 후보·이전 검토/산출물 상태를 제거하고, 표지와 공통 헤더 모두 다음 행동을 `배치안 생성`으로 되돌린다. 프로젝트·브리프·검토에도 지속되는 Revision 불일치 안내를 표시한다. 표지와 헤더의 다음 행동은 눌렀을 때도 검사하므로 이전 후보의 BX 평가 화면을 열지 않는다. 입력 브리프·프로그램·가정 외곽 및 아직 저장하지 않은 브리프와 포커스는 유지한다.
- **같은 경로 재검수:** `/general` 탭 A에서 `compact_72_brief`로 생성 → `GEN-01`의 `CON-FLOW` → 상세 닫기 → 브리프. 탭 B에서 같은 예시로 생성 → `GEN-01`의 `CON-HERO`. A로 돌아가 [프로젝트 진입](after/project-cross-tab-stale-entry-1440.png), 또는 A가 프로젝트를 이미 열어 둔 채 같은 교체를 하고 [브라우저 탭에 복귀](after/project-cross-tab-stale-return-1440.png). [390px 프로젝트 복귀](after/project-cross-tab-stale-return-390.png)와 [미저장 브리프 보존](after/brief-cross-tab-stale-return-1440.png)도 확인했다. 정상 일치 시 [프로젝트의 진행 상태와 BX 다음 행동](after/project-current-cover-1440.png)이 표시되고, stale 경고의 안내대로 재생성·선택하면 정상 상태로 돌아온다. 산출물에서 탭에 복귀할 때도 같은 검사로 이전 링크를 제거한다.

## Designer 5차 검수 지적 반영 · F-07/08/32/39/55/61/62

| 결함 | 변경과 재검수 경로 |
|---|---|
| 브리프의 이전 생성 버튼이 검토 이력을 지움 | `/general` → 시연 데이터 `compact_72_brief` → 브리프 수정·반영 → [본문 ‘반영한 입력으로 배치안 생성’](after/brief-saved-recovery-1440.png) → `GEN-01`의 `CON-FLOW` → 출처 검토와 BX 평가 각 1건 → 산출물 JSON 200 → [브리프 재진입](after/brief-current-candidate-1440.png). 현재 단계는 `5 산출물`이고 저장 확인만 남으며, 이전 생성 버튼은 보이지도 작동하지도 않는다. 기존 JSON이 200으로 같은 입력 해시·후보 Revision·스냅샷과 컨셉·평가·출처를 반환한다. 미반영 변경이 없는 stale 상태에는 본문 생성이 다시 가능하다. 다른 입력을 로드하면 이전 입력의 저장 확인을 버린다. |
| Revision 불일치와 이전 후보 성공 토스트가 동시에 표시 | 같은 72㎡ 입력으로 탭 A에서 `CON-FLOW` 선택 → 토스트가 사라지기 전에 B에서 `CON-HERO` 선택 → A의 [390px 프로젝트](after/project-cross-tab-stale-return-390.png), [1440px 프로젝트](after/project-cross-tab-stale-return-1440.png) 또는 [1440px 브리프](after/brief-cross-tab-stale-return-1440.png)로 복귀. 불일치를 표시할 때 이전 후보의 컨셉·좌표·Undo·출처·BX 성공 알림은 즉시 제거한다. 브리프 미저장 값·포커스와 독립적인 입력 저장 알림, 현재 후보의 정상 알림과 모션 감소는 유지한다. |

## Designer 6차 검수 지적 반영 · F-07/08/31/32/61

| 상태 | 변경과 재검수 경로 |
|---|---|
| 브리프 미반영 변경 + 이전 후보 무효 | 탭 A에 `compact_72_brief` → 생성 → `CON-FLOW` → 브리프 목표 입력(반영하지 않음). 탭 B에서 같은 예시로 생성하고 `CON-HERO`를 고른 뒤 A로 복귀한다. [이전 후보 경고·미반영 목표·상단 행동](after/brief-cross-tab-stale-return-1440.png)이 함께 보인다. 본문의 생성 버튼은 숨겨지고, 폼은 먼저 `브리프 변경사항 반영`을 누르라고 안내한다. 미반영 값과 입력 포커스는 유지한다. |
| 상단·공간의 생성 경로 | `브리프 반영으로 이동`은 자동 저장하거나 계산하지 않고 [명시적 반영 버튼에 포커스](after/brief-draft-apply-focus-1440.png)를 둔다([390px 터치](after/brief-draft-apply-focus-390.png)). 이전 입력으로 실행되지 않도록 실제 생성 직전에도 검사하고, 공간 고급 설정에서 누르면 모달을 닫고 같은 곳으로 이동한다. |
| 반영 후 생성 / 수정 없이 복구 | 반영하면 `반영한 입력으로 배치안 생성`이 다시 보인다. 실행 뒤 새 입력 SHA-256이 기존과 다르고 공간 비교와 일치한다. [컨셉 브리프 요약](after/concept-applied-brief-recovery-1440.png)은 새 경험 목표와 일치한다. 미반영 변경이 없는 stale 브리프는 기존대로 바로 생성할 수 있고, 최신 후보의 컨셉·BX/출처 기록·JSON 200은 유지한다. |

## 실화면 재검수에 넘길 증거

- [대안 비교](after/spatial-compare-1440.png) · [거부된 좌표](after/spatial-rejected-1440.png) · [선택형 속성 1280](after/spatial-selected-1280.png) · [선택형 속성 390](after/spatial-selected-390.png) · [960 공간](after/spatial-960.png) · [L자형 216㎡](after/spatial-lshape-390.png) · [stale 산출물](after/deliverables-stale-390.png).
- 브라우저로 찾아낸 390px 결함: 화면 진입 애니메이션의 `transform`이 `position: fixed` 속성 시트 기준을 뷰포트에서 본문으로 바꿔 저장 버튼이 화면 밖에 있었다. 진입을 불투명도만 변경하도록 수정하고 실제 좌표 클릭·저장 버튼 위치를 재검증한 뒤 캡처했다.
- 재제출 `after/`는 기본 6화면 × 3폭(18장), 상태와 보강 폭(27장)으로 총 45장이다. 기본 화면은 토스트가 모두 닫힌 뒤에, 저장 성공은 알림이 표시된 순간에 따로 캡처했다.
- Designer가 위 캡처와 `/general`을 8개 게이트로 **독립 렌더·육안 재검수**해야 한다. Development는 Chrome 렌더의 DOM·상호작용과 Aside의 접근성 트리를 확인했다. 워커는 PNG 픽셀을 육안으로 대조하지 않았다. 실무 BX UT, 실기기, 종합 접근성 감사, CADCraft GUI, 실제 고객 CAD는 별도다.
