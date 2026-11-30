# 04 · Development 인계 — Exhibit OS Product UI v1

**설계 기준:** `feat/product-ui-v1`, 제품 코드 기준 `eb0782f`. [기능 인벤토리/IA](02-scenario-ia.md), [크리틱과 캡처](03-critique.md). `mockups/*.html`은 실제 예시를 읽어 고정한 시안, `mock.js`는 일부 시안 상태 탐색 전용이다. HTML을 제품으로 복사하거나 버튼 동작을 시안 JS에서 가져오지 않는다. 이 인계는 Designer 산출물이며 Master 인수가 아니다. **EXO-UX-02(t_c57e13b5)는 Master 인수 코멘트 후 착수.**

## 1. 공통 DOM과 코드 연결

- `general_studio.html`의 `.top`, `#workflowNav`, `main.workspace`와 `setupWorkbench()`를 재구성하되 실제 `#view-dashboard` / `#view-brief` / `#view-concept` / `#view-spatial` / `#view-critique` / `#view-deliver` 컨테이너와 `data-stage` 문자열은 유지한다. `showWorkbench()`가 `hidden`, `aria-selected`, roving tabindex 및 본문을 일치시킨다. 동일 DOM을 CSS로 좌측 내비→하단 내비로 배치; 두 세트를 동시에 포커스에 노출하지 않는다. 가로/세로 방향키, Home/End, Tab 및 `aria-controls`-`tabpanel` 관계를 검증한다. 활성 탭과 프로젝트 진행 상태를 구분해 읽힌다.
- `#projectName`, `#projectContext`, `#workspaceState`, `#workflowProgress`, `#quickGenerate[data-primary-cta]`를 프로젝트 상태에서 계산. `exhibitNextStep()` (`workbench_ui.js`의 `coverNextStep()`)를 공통 헤더와 Project 스텝퍼에 공유하고, `general_studio.html`의 화면별 CTA 덮어쓰기를 제거하는 대신 기존 행동을 각 작업대로 옮긴다(F-04/08). 로딩된 `#program`이 이름/외곽/근거 원본; 예시 선택값은 원본이 아니다. 상태 순서는 잘못된 JSON → 브리프 입력 → 배치 생성 → 컨셉 선택 → BX 평가 → 산출물. **컨셉은 기존 생성 이후 제공**되며 브리프를 바꿨다면 이전 선택/비교/산출을 새 결과처럼 보이지 않는다.
- `workbench_ui.js`의 `refreshWorkbench()` / `renderCover()` / `selectWorkbenchAsset()` 및 `workbench_refinement.js` 벡터 렌더러를 재사용. `render()`가 `innerHTML`로 링크/입력을 다시 생성하는 구간은 자식 이동 후 재생성이나 중복 바인딩이 없게 고친다. DOM을 이동해도 모델과 버전의 소유권은 하나다. 비동기 응답은 현재 입력·후보의 식별자가 맞을 때만 그린다. 숨은 탭·시트의 상호작용은 `hidden`/`inert`로 차단.
- 모든 상태는 데이터에서 계산한다. `Rev 1`, 후보 수, 경고 건수, `GEN-01`, KPI·치수·예시 카피를 제품에 하드코딩하지 않는다. 유효한 고객 데이터가 없으면 `미정`/`미평가`/`—`와 이유. 키보드로 닫기, 열었던 컨트롤로 포커스 복원. 인라인 상세는 트랩하지 않으며 차단형 모달만 포커스 가둠. 시안에서 별도 URL 상태를 쓰더라도 제품에 새 라우터·API를 추가하지 않는다.

## 2. 화면별 구조와 동작

| 화면 / 시안 | DOM 및 컴포넌트 | 연결·완료 조건 |
|---|---|---|
| [프로젝트](mockups/project.html), [요청 시 데이터](mockups/project.html?state=example) | 본문 `#view-dashboard` → 표지 헤더 → 진행 `<ol>` → 평면 시트와 읽기 요약 → 작업물/사람 확인. 제품 내비를 제외한 상시 입력·속성 패널 0개. | `coverMarkup()/renderCover()`, `#coverTitle`, `#coverId`, `#coverChips`, `#coverGoal`, `#coverPlan/#coverPlanCaption`, `#coverTitleBlock`, `#coverZones/#coverZoneSum`, `#coverFlow`, `[data-overview-go]`, `#coverOpen`. `#coverNextStep/#coverNextWhy/#coverNextAction`의 데이터/근거·행동을 헤더와 스텝퍼로 통합. `#example`과 `#loadExample`은 자료 팝오버(390은 Project 내 보조 링크). `loadSample()`은 한 번만 호출하고 읽은 프로젝트로 동기화. 가상 데이터 교체 경고. 레퍼런스·현장·BX·법규 확인 항목 및 기존 Studio(`/`) 링크 유지. |
| [브리프](mockups/brief.html), [검증 거부](mockups/brief.html?state=error), [저장](mockups/brief.html?state=saved) | `#view-brief` → `<article>` 제목·`<form>` 3필드·저장 → 읽기 근거 `#briefRefs`; 좁은 폭은 마지막. | `#briefBrand/#briefGoal/#briefAudience` + `#saveBrief` → `saveWorkbenchBrief()` + 기존 `invalidatePlans()`. 잘못된 값은 기존 입력 유지. 성공과 이전 후보 무효화는 별개로 전달(토스트+지속 안내). 레퍼런스 및 가정 외곽은 `#program`에서 읽고 깊은 링크로 Spatial 고급 설정 해당 부분을 열기. |
| [컨셉](mockups/concept.html), [선택 상세](mockups/concept.html?state=selected) | `#view-concept` → 브리프 요약 → `#conceptGallery` 목록(서사·순서도·근거), 레퍼런스 `#refs` → 선택에만 상세. | `refreshWorkbench()`의 `.concept-tile`/[data-workbench-concept] → `selectConcept()` (`…/concepts/select`), `#conceptOptions`의 중복 버튼은 버린다. 비교 카드·인스펙터는 동일 `candidate.concepts`, `reference_ids` 사용. 이미 선택한 안=텍스트+상태; 실패 시 실제 선택 유지. 동일한 순서인 후보는 차이를 과장하지 않는다. 근거 보기/기록은 Critique의 적절한 ID로. |
| [공간](mockups/spatial.html), [비교](mockups/spatial.html?state=compare), [선택](mockups/spatial.html?state=selected), [설정](mockups/spatial.html?state=settings) | `#view-spatial` → 라벨 붙은 도구줄 → `#preview` 벡터 도면·레이어·범례·표제란 → `#candidates`·`#experienceReview` 도크. `#assetEditor`는 명시 선택 시만; `#inputPane` 고급 설정은 호출 시만. | 도구줄/카드 같은 후보 전환 핸들러, `#toggleCompare`와 `compare-mode` 유지. `renderComparison()`의 동일 입력 Revision과 근거/파레토를 비교·검토에서 공용 사용. `#sheetBlock`, `#sheetRevision/#sheetVariant/#sheetLegend`에 ID·입력/후보 버전·실측 전·미승인·실제 m 막대(`syncSheet()/updateScale()`, 현재 기술 축척 표시만); 겹치면 보조라벨을 숨기거나 위치 조정, 실제 객체 경계·위치는 건드리지 않는다. 존 합·장애물·존별 총/가용/최소 값(`render()`의 `#zoneList`)은 `동선 분석` 도크의 `존별 면적` 자세히에 보존. `#canvasZoomIn/Out/#canvasFit`, `.spatial-drawing`, `.asset-pin[data-asset]` 보존. 일반 휠은 문서 스크롤, Ctrl/⌘+휠·버튼 줌·팬. 좌표·레이어 행 & 핀은 같은 `assetSelected`; `#editAssetId`는 목록 선택 유지, 탭/좁은 폭에서도 폼 접근 가능. `#moveAsset/#undoAsset` → `submitAssetEdit()/undoCandidateEdit()`, 검증 `GEOMETRY_CONSTRAINT` 거부 시 원래 좌표·버전 복원. `refreshAssetOverlay()`의 기본값 초기화와 사용자가 선택한 상태를 구분해 선택 없이 패널 열지 않기. `#applyChoice`는 도구줄에서 기존 명시 확인 후 `/api/general/apply` 호출; ‘미승인 원본 반영’이지 ‘승인’ 아님. |
| [검토](mockups/critique.html), [출처](mockups/critique.html?state=selected), [사람 평가](mockups/critique.html?state=review) | `#view-critique` → `#critiqueSummary`의 기계·사람·승인 요약 → 항목/비교/평가 탭 → 문제 리스트(심각도, 근거, 조치, 객체) → 선택 상세. | `#planningReview`의 `findings` 및 `#resultNote`, `#comparisonPanel`(`renderComparison()`) 유지. 해당 객체가 실제로 연결된 경우만 이동; 없는 근거는 명시. `#sourceReviewPanel`, `#refReviewId/#refReviewVerdict/#refReviewRights/#refReviewer/#refRationale`, `#recordReference`에 `recordReference()`; 포맷/유효 기존 계약 유지. `#expertReviewPanel`, `#bxAxisInputs`(`score_`/`reason_`), `#bxReviewer`, `#bxNextAction`, `#recordBXReview/#bxReviewHistory`에 `recordBXReview()`. 컨셉 미선택이면 저장 비활성·컨셉 링크; 사람의 출처·권리 기록과 실제 권리·현장 승인을 동일시하지 않는다. |
| [산출물](mockups/deliverables.html), [이전 버전](mockups/deliverables.html?state=stale) | `#view-deliver` → 산출물 목록(현재 선택) → `#deliverSummary` 미리보기 → 선택한 버전·내보내기 `#exportLinks` / `#revisionInspector` 정보. 상세는 선택의 맥락, 기본은 선택 가능한 현재 HTML이 있을 때만. | `/api/general/candidates/{id}/proposal.html`, `/presentation.html`, `/plan.svg`, `/data.json`의 후보·입력 Revision을 미리보기와 일치시키고 링크 생성. 원본 보기(`/api/proposal.html`)는 후보와 별도, 원본도 제품의 검증·승인 상태를 표시. CADCraft 버튼 `#cadcraftOpen` → `openInCadcraft()`(로컬 복사본만, 없음/실패 안내). DXF를 기획서 포맷으로 오인시키지 않는다. 최초 생성 전 빈 상태, 선택 변경/원본 변경 때 미리보기와 내보내기 동시 갱신. 현재 후보 조회를 근거 없이 보관된 과거 Revision 조회로 취급하지 말 것. |

### 공간 고급 설정: F-13–22의 실제 도달 경로

- `#example/#loadExample`(시연 데이터) → 공통 자료/Project. `#dxfFile/#dxfUnits/#inspectDXF` → `inspectDXF()` → `/api/general/dxf/inspect` → `#cadReview` 하위 레이어·면적·벽/기둥·개구부 `[data-door]` 체크. `#acceptCadReview` → `applyCadReview()` → `/api/general/dxf/review`의 검수 토큰으로 **조건 JSON만** 갱신. 문은 기본 닫힘, 사람이 확인한 개구부만 반영. 오래된 토큰은 재추출. 원본 CAD 쓰기/외부 전송/DWG 자동 변환 금지.
- `#programSourceDetails > #program` / `#formatJSON` / `#downloadProgram` / `#resolution` / `#optionCount` / `#generate` 유일 노드. 숨은 패널의 폼을 복제하지 않고 노출 제어. 공간 도구줄·빈 상태·상단 다음 행동은 같은 `generate()` 호출; 호출 중 중복 방지. 샘플 유효성, 부분 생성 N/M·무효 원인 유지. DXF↔JSON 연결 후 stale 처리 동일.

## 3. 토큰과 분기

- 토큰 단일 원본 `workbench_refinement.css:8–47`: `--color-paper/surface/soft` / `--color-ink/muted/subtle` / `--color-line` / `--color-action` / `--color-focus`; success/warning/danger는 기존 text/bg/line 묶음. 후보 선택은 경계선+선택 텍스트, 기하 통과는 성공, 승인 대기는 경고, stale/오류는 조치 텍스트 동반. 존 색은 범례·ID를 동반하며 사이트의 미측정 영역·다른 상태와 혼용하지 않는다.
- `--text-xs/sm/md/lg/xl` 12/14/16/20/28px, weight 400/600/700, 반경 4/8/12px, 8px 기반, ID·좌표는 `--font-mono`, 숫자 비교는 tabular-nums, 본문 `--font-ui`. 화면상 짧은 한국어 우선, 코드 ID/파일명만 원문. 3px `--color-focus`, hover 140ms·기본 240ms. 시안의 `.x-*`는 배치 설명이며 새 디자인 시스템/라이브러리 불필요.
- **1440 / 1280**: 내비 232px, 48px 상단; 1280 안쪽 여백 단계 축소. 공간은 선택 전 캔버스 전폭, 선택하면 우측 약 320–340px. 프로젝트는 한 본문이며 아래 평면/요약은 읽기 내용이지 도구 패널이 아니다.
- **1024 / 960**: 내비 56px(레일 항목 접근성 이름/팁), 현재 단계·다음 행동은 헤더에 남김. Brief 본문 아래 근거; Spatial/Concept/Critique 상세는 필요 시 오버레이. 산출물은 목록 176px + 미리보기 가변 + 내보내기/버전 212px, 쓰기/열기 진입점을 숨기지 않는다.
- **390**: 두 줄 상단(화면/프로젝트+다음 행동, 미승인/Revision+현재 단계), 하단 6탭 60px + `env(safe-area-inset-bottom)`, sticky 하단보다 큰 본문 여백. 프로젝트 스텝퍼 세로, 브리프 문서→근거, 컨셉 카드 한 열, 공간 도면→대안→분석/속성 시트(닫기·편집 영역 스크롤·하단 저장/Undo 고정), 검토 항목 세로, 산출물 형식 선택→미리보기→버전/열기. 범례·층 정보와 기존 Studio/예시 접근을 숨겨 잃지 않는다. 가로 스크롤은 비교표/형식 선택 같은 **명시된 내부 영역만**, 외부 본문 0. 200% 확대·긴 제목·모바일 키보드/노치에서 현재 작업 입력을 다시 검수.

## 4. 상태·포커스 계약

| 상태 | 발동과 표현 | 동작·복구 |
|---|---|---|
| 빈 | 유효한 브리프 없음 / 후보 없음 / 산출물 없음. 해당 문서/캔버스에만 한 줄 문제·한 행동 | 브리프 입력, 배치 생성 또는 공간 설정. 0과 미평가를 구별. |
| 로딩 | 초기 로드·생성 요청 중, 해당 자리 레이아웃 보존. `aria-busy="true"`, 숨은 안내, 장식 막대 `aria-hidden` | `exhibitSkeleton()`/`coverSkeleton()`과 `busy()` 재사용. DOM 대체 후 이동 가능, 요청 의존 버튼 비활성화. opacity 펄스만, 오류 시 제거. |
| 저장 성공 | 실제 저장/기록 성공 후 단일 `role=status` / `aria-live=polite` | `exhibitToast()`, 4초 후 닫힘, 호버/포커스 시 유지, 수동 닫기, 최대 3. 후속 행동이 필요하면 토스트 외에 유지되는 안내. |
| 입력 오류 | `exhibitRejectInput()`, `aria-invalid=true`, 연결된 오류 문구와 경계, 첫 거부 필드 포커스. 좌표 실패는 기존 값 복원 | 다시 입력 시 해제. 0.35초·4px 이내 transform; reduced-motion에서는 셰이크·펄스·토스트 이동 없음. 미처리 원문 서버 오류 대신 고칠 방법. |
| 요청 오류 | 해당 화면에 인라인 오류(필요하면 alert); 입력·안전 상태 보존 | 재시도 또는 고급 설정. 원본/이전 정상 좌표는 수정하지 않음. |
| 호버·선택·권한 | 색과 텍스트/윤곽 및 ARIA 함께. 편집 가능 / 읽기 전용 / 권한 없음 표시 | 핀·목록·키보드로 선택, 반복 선택/닫기·Esc 후 포커스 복귀. 명시 선택 전 인스펙터 없음. 제한 상태에서 호출 막음. |
| 미승인 / stale | 현장·개구부·후보·출력은 미승인 유지. 원본 입력과 출력 `source_revision`/후보 기준 불일치 시 ‘원본과 다름’ | Workspace에서 읽고 있던 오래된 미리보기는 명확히 나누고, 후보 비교/원본 반영/최신 출력 액션 차단. 다시 생성 또는 최신 후보로 이동. 서버 409와 토큰 실패 동일하게 처리. |

## 5. 회귀 인수 체크리스트

1. `scripts/workbench_e2e_cdp.mjs` 및 `scripts/workbench_p1_reqa_cdp.mjs`를 읽고 `#view-dashboard`, `[data-overview-go]`, `#workflowNav [role=tab]`, `#view-*`, `#example`, `#loadExample`, `#program`, `#generate`, `#quickGenerate`, `[data-primary-cta]` 보존. 쉘 레이아웃·옛 패널 전용 `#toggleInput`, `#toggleInspector`, `.sidebar.left/right` 검증만 목적 동등하게 변경: 기본 접힘→고급 설정 열기, 선택 전 상세 0→핀 선택 후 가시·닫기→복원. `#quickGenerate`가 비교/편집 외 화면에서 다음 행동으로 바뀌었으므로 생성 회귀는 `#generate`와 공간 도구줄로 옮기고 공통 CTA 전이는 별도 테스트.
2. `#spatialComparison .compare-table`을 시안의 도면+지표 카드로 대체할 경우 **3안의 같은 입력·5종 지표·파레토·근거·소수 2자리 및 비교 밖에서 중복 없음**을 동등하게 검증한다. `#comparisonPanel details summary` 대비 4.5:1, 표 열/행 헤더, 미평가 단위 미표시. `.concept-tile`, `[data-workbench-concept]`, `.asset-pin`, `.spatial-drawing`, `#candidates img[data-select]`, `#editAsset{Id,X,Y}`, `#assetError`, `#moveAsset`, `#undoAsset`, `#exportLinks a[href]` 행동 회귀 유지.
3. 합성 `compact_72_brief`: 브리프 수정→후보 무효화→생성→컨셉 선택→3안 같은 입력 비교→좌표 오류 복원 및 유효 이동/Undo→출처·BX 평가 기록→후보 JSON/SVG/HTML(기획서·발표자료) 같은 Revision. 같은 `GEN-01` 이름만으로 동일 출력 판정 금지. 권한 없음, 오래된 후보, 요청 경쟁, DXF 검수 토큰 실패를 포함. 추가로 `lshape_216` 생성·라벨, `/api/example.dxf`로 로컬 예시 DXF 검토, 원본 무변경·미승인 확인. **실제 고객 CAD와 인간 평가로 보고하지 않는다.**
4. 로컬 `.venv\Scripts\python.exe -m pytest -q`, `python scripts/check_ui_syntax.py`, 기존 브라우저 회귀 통과 및 정확한 결과 기록. 실제 브라우저 `after/`: 6화면 × 1440×900/1024×768/390×844 및 좁은 조건 1280/960 보강, 수정 경로 재캡처. 05 차이표·개발 로그 제출 후 Designer 독립 실화면 검수. 실무자 UT·실기기·전체 접근성·Master 최종 인수는 분리한다.
