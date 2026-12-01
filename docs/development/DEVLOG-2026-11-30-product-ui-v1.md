# DEVLOG · EXO-UX-02 · Product UI v1

- 카드 `t_c57e13b5` · Exhibit OS Spatial Studio · `feat/product-ui-v1` · 인수 커밋 `b35bafe`.
- 구현·검증 모델: `openai-codex/gpt-6.2-sol` (Development 프로필, 카드 override). 독립 Designer 판정과 실무 BX 사용성 검증은 이 로그의 범위가 아니다.

## 변경

- `general_studio.html`, `workbench_ui.js/.css`, `workbench_refinement.js`: 6개 독립 작업 화면, 공통 다음 행동/단계와 반응형 내비, 프로젝트 표지, 문서형 브리프, 컨셉/근거 보드, 공간 도면과 필요할 때만 열리는 설정·속성, 검토 목록/사람 평가, 버전별 산출물 미리보기. 기존 토큰·벡터 렌더러·피드백 재사용. 엔진·모델·CAD 검수 계약과 기존 API는 유지했다.
- `app.py`: 읽기 전용 `/general/output/…` UI 경로만 추가. 입력 Revision·공간 프로그램 SHA-256·후보 JSON SHA-256이 모두 같은 스냅샷일 때만 HTML/SVG/JSON을 렌더한다. 같은 후보 번호와 같은 숫자 Revision에서 컨셉만 달라져도 오래된 링크는 409를 반환한다. 기존 API/CDP의 의미를 유지한 채 옛 패널과 중복 컨셉 셀렉터만 새 경로로 갱신했다.
- [설계 차이·기능 매핑·실렌더 25장](../design/product-ui-v1/05-implementation-diff.md) — 기본 18장(6화면 × 3폭), 상태·추가 폭 7장. PNG 크기와 차원을 파일에서 확인했다.

## 실제 실행 증거

| 검사 | 결과 |
|---|---|
| 기준선 `.venv/Scripts/python.exe -m pytest -q` | 123 통과, 기존 Starlette `httpx` 폐기 예정 경고 1건. 51.88초(pytest), 셸 실경과 53.228초. |
| 최종 전체 pytest | **124 통과**, 같은 경고 1건. 45.50초(pytest), 셸 실경과 46.259초. 같은 숫자 Revision에 후보 콘텐츠가 바뀐 경우 이전 URL을 막는 계약 검사 1건 추가. |
| `python scripts/check_ui_syntax.py` 및 `node --check` | `/general` 스크립트 4, 기존 Studio 1과 수정한 외부 JS/CDP 스크립트 구문 통과. `git diff --check` 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 13.477초. 브리프 거부/수정/확인→72㎡ 3안 생성→컨셉 3안 중 선택→SVG 줌/맞춤/축척·비교→전시품 거부·좌표 이동 Rev 1→2·Undo Rev 1 (정확한 좌표 복원)→출처/BX 각각 1건 기록→후보 HTML 2종·SVG·JSON 4/4 HTTP 200, 입력/후보 Revision 및 후보 SHA-256 일치. 다른 입력에서 재사용된 후보 ID의 이전 출력 409, 지연 응답 폐기, 권한 없음, reduced-motion, 390px 실제 좌표 클릭 및 저장 위치 확인. JS 예외 0. |
| 추가 예시 / 원본 대조 | `lshape_216` 216㎡·존 6개 라벨. `/api/example.dxf` 200·36,622바이트; 만료 검수 토큰에서 409 및 미변경, 재추출 후 **입력 JSON에만** 미승인 상태로 한 번 반영. QA 전후 `/api/model` 모델 동일. 원본 예시 DXF SHA-256은 인수 커밋과 현재 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8`로 동일. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 5.945초. 1440/1280/1024/960/390 헤더와 마지막 탭, 문서 가로 넘침 0, 390 고정 내비 위에 브리프 저장, 키보드 End·오류 JSON 처리. 예외 0. |

격리 QA: 로컬 `127.0.0.1:18766/general`, Chrome CDP `127.0.0.1:19222`. 스크립트 `EXO_STUDIO_URL`, `EXO_CDP_URL`, `EXO_QA_OUTPUT`으로 재현할 수 있다. 실측 근거는 합성 예시로만 사용했다. 1440 공간 SVG 작업 영역 1127.66×504 CSS px, 1m 막대 47.25px로 SVG 환산과 일치. 390에서 상세 패널이 화면 밖으로 밀리는 결함은 실제 브라우저 좌표로 발견했다. 진입 애니메이션에서 `transform`을 제거했고 동일 경로 재검증·재캡처했다.

### 정정/재검증 기록

- 기준 제품에서 새 `tabpanel` 계약이 실제 Chrome에서 기대대로 실패(RED)한 뒤 구현 기록에서 통과했다. 전체 pytest 중간 2건은 `cadcraftOpen`/`conceptOptions`의 이전 정적 위치를 검사하던 것으로, 동일 바인딩/컨셉 선택 검사를 옮겨 2건을 재확인 후 전체를 통과했다.
- 브라우저 중간 실패: 규격 미달 DXF 토큰이 409 대신 FastAPI 422였고, CDP 동일 컨텍스트에서 QA `const p`가 중복 선언됐다. 토큰 길이를 그대로 유지한 만료 사례 및 지역 범위로 수정 후 두 CDP 스크립트를 같은 제품 코드에서 다시 통과했다.

## 시간·미검증

- KST 실행 이정표: 2026-12-01 02:06:07 시작/기준 조회, 02:08:04 기준선·RED 뒤 구현 시작 직전, 02:43:34 최종 브라우저 검증 완료 및 작업 트리 확인. 문서 정리·커밋·인계는 이후 별도. 순수 개발 시간은 구간별 활성 계측이 없어 **미계측**. 이정표 간 경과에는 문서 읽기/설계/편집/디버깅과 도구 실행·대기가 섞이므로 합산하지 않는다. 검증 자동 실행시간은 위 표에 따로 기록했고 의존성 설치·승인 대기는 개발 시간에 넣지 않았다(이 실행에서 신규 설치 없음).
- Aside에서 제품 접근성 트리 확인은 성공했으나 화면 이미지 결과는 시간 초과(두 시도). Chrome PNG를 렌더·저장하고 브라우저 좌표/동작을 검증했지만 워커는 이미지를 육안으로 보지 못했다. Designer 직접 렌더·8게이트 재검수 및 Master 인수 필요.
- 실무 BX 기획자 UT, 실제 고객 데이터/CAD, 실기기·보조기기 종합 검사, CADCraft 실제 GUI와 프로젝트 원본의 명시적 영속 반영은 실행하지 않았다. 단일 사용자 API의 쓰기 동작은 기존 계약이며 다중 탭 쓰기 원자성을 새로 보장하지 않는다. 원격 푸시·배포·데이터 삭제·원본 CAD 편집 없음.

## 1차 Designer 요청 재작업 · 2026-12-01

- 기준 `a0bb7d3`, 카드 `t_c57e13b5` run 158, `openai-codex/gpt-6.2-sol`. `app.py`의 읽기 라우트와 `workbench_ui.js/.css`, `workbench_refinement.js`, `general_studio.html`에서 격리된 HTML 미리보기, 390px 토스트 위치, 1024/960px 레일 이름·자료 진입, 공간 비교 포커스를 수정했다. 엔진·데이터 모델·원본 CAD·표준 내보내기 렌더러는 변경하지 않았다.
- 제품 수정 전 Chrome에서 발표자료 **0장/무효 버튼 3개**, 기획서의 무효 인쇄 버튼, 390px 토스트의 조작 버튼 2개 가림, 1024/960px 탭 라벨 숨김, 비교 B안 선택 뒤 포커스와 다음 Tab 이탈을 재현했다. 처음에 CDP Enter 입력과 sandbox 자식 프레임 관찰 방식도 보정한 뒤 이 결과를 얻었다.

| 최종 실행 | 증거 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건. 46.45초(pytest), 셸 `time` 47.293초. 같은 리비전 번호의 다른 후보 내용에 대해 미리보기와 내보내기 409 및 CSP/Revision 헤더를 검사한다. |
| `scripts/check_ui_syntax.py`, 변경 JS·브라우저 스크립트 `node --check`, `git diff --check` | 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 셸 `time` 27.111초. 미리보기 발표자료 1장과 기획서 본문, 격리, 미리보기의 비작동 버튼 0개, 독립 발표자료 `1/7 → 2/7` 및 두 HTML의 인쇄 핸들러 호출. 390에서 알림 중 좌표 반영·Undo의 실제 CDP 터치 및 닫기, 1024/960에서 6탭의 표시·접근성 이름·활성·키보드/터치와 자료 경로, 비교 Enter→B안 포커스→Tab으로 C안 확인. 72㎡ 3안→컨셉·이동/Undo→출처/BX 각 1건→HTML 2종·SVG·JSON의 Revision/스냅샷 일치, stale 409, L형 216㎡ 6존, 예시 DXF 36,622바이트를 JSON에만 한 번 반영. 원본 모델 동일·JS 예외 0. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 셸 `time` 6.004초. 1440/1280/1024/960/390, 가로 넘침 없음·390 저장 위치·키보드 End·JSON 오류 표시, JS 예외 0. |
| [실화면 차이표와 PNG](../design/product-ui-v1/05-implementation-diff.md#designer-1차-검수-지적-반영) | 30장(기본 18장, 상태·보강 12장), 원본 Chrome 캡처와 복사본 `cmp`, PNG 크기 및 SHA-256 대조. 보통 화면은 토스트 종료 후, 저장 성공은 알림 표시 상태에서 별도 캡처. |

- KST: 작업 시작 `02:53:36`(카드 run), 로컬 기준 확인 `02:54:11`, RED 확인 뒤 구현 기준 `03:01:10`, 최종 CDP 종료 `03:07:31`, 전체 pytest 종료 `03:08:19`, 최종 diff 검토 종료 `03:09:38`. 재작업 시간은 이정표·쉘 실측과 분리했다. 도구 호출 사이의 최종 diff 검토 구간(`03:09:23–03:09:38`, 15초)만 확인 가능한 구간으로 기록한다. 그 외 활동을 도구/API 대기와 정확히 분리한 **전체 순수 개발 시간은 미계측**이며, 최초 구현 시간도 소급하지 않았다. RED 재현 22.374초, 최종 자동 실행 위 표, Aside 이미지 응답 대기 24초(시간 초과)는 개발 시간에 넣지 않았다. 설치와 승인 대기 없음.
- 검증 서버는 격리된 `127.0.0.1:18776/general`, Chrome CDP는 `127.0.0.1:19232`. PNG 육안 판정은 Designer 재검수로 넘긴다. 실무 BX UT, 실기기·보조기기 종합 검사, 실제 인쇄/PDF, 실제 CADCraft GUI 및 프로젝트 영속 반영은 미실시. 푸시·배포·원본 변경 없음.

## 2차 Designer 요청 재작업 · 2026-12-01

- 기준 `dec4e20`, 카드 `t_c57e13b5` run 160, `openai-codex/gpt-6.2-sol`. 이전 제품은 생성 요약, 후보 JSON 및 비교 SVG를 독립 요청해 공유 캐시에서 재사용된 `GEN-xx`를 같은 후보로 추정했다. Chrome RED(4.286초): 같은 프로젝트/케이스·입력 Rev 1의 두 탭에서 **72㎡·이전 입력 해시와 216㎡·6존**이 결합되고 반영이 활성화됨을 재현했다.
- `app.py`의 `/general/spatial`은 모델·대안별 SHA-256·비교 지표를 한 캐시 스냅샷에서 생성하고, 입력 Revision·SHA-256 불일치는 409로 거부한다. 생성 및 후보 편집 응답이 서버에서 확정한 SHA-256을 반환한다. 워크벤치는 기대값과 일치하는 묶음만 도면·표제란·썸네일·비교 지표에 사용하며, 탭 재진입·후보 전환·비교·쓰기 전 확인에서 불일치가 나면 기존 도면/표/속성을 숨기고 재생성을 제시한다. 엔진, 데이터 모델, 원본 CAD, 영속 반영 계약은 변경하지 않았다. 다중 탭 쓰기 원자성은 이 변경에서 제공하지 않는다.

| 최종 실행 | 증거 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건(52.37초; 셸 53.381초). 공간 묶음·산출물의 동일 모델/해시, 후보 콘텐츠만 바꿀 때 해시 변경, 같은 숫자 Revision의 입력 교체에서 409를 검증했다. |
| `scripts/check_ui_syntax.py`, 변경 JS·CDP `node --check`, `git diff --check` | 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 35.798초, JS 예외 0건. 1차 지적 4건과 72㎡ 브리프→3안→컨셉→이동/Undo(1→2→1)→BX·출처 각 1건→HTML 2종·SVG·JSON의 동일 Revision/스냅샷·이전 산출물 409를 재확인했다. 순차 두 탭에서 다른 입력(72/216㎡, 입력 Rev 1)과 같은 입력에서의 비선택 후보 콘텐츠 변경(후보 Rev 1)을 모두 차단했으며 재생성·정상 비교를 확인했다. `lshape_216`과 예시 DXF 36,622바이트의 검수 JSON 반영 1회, 원본 `/api/model` 불변 및 예시 DXF 전후 SHA-256 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8` 일치를 확인했다. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 6.269초, JS 예외 0건. 1440/1280/1024/960/390의 헤더·탭·가로 넘침, 390 브리프 저장 위치, 키보드·JSON 오류를 확인했다. |
| [차이표와 재캡처](../design/product-ui-v1/05-implementation-diff.md#designer-2차-검수-지적-반영--f-45484961) | 기본 18장, 상태·보강 14장. Chrome 렌더에서 파일을 가져와 복사 전후 바이트와 PNG 규격을 확인했다. 이번 결함의 stale/복구 두 상태는 1440×900으로 별도 캡처했다. |

- KST 이정표: `03:20:40` 로컬 기준 확인, `03:27:04` 1차 수정 구문 검사 완료, `03:29:57` 최종 Chrome 종료, `03:30:08` 전체 pytest 종료, `03:30:46` PNG 검증 완료. 순수 설계·편집·디버깅·검토를 다른 시간과 분리한 합계는 **미계측**이다. 자동 실행은 `time`으로 별도 측정했다(RED 4.286초, 집중 GREEN 7.630초, 최종 위 표). Aside 스크린샷 시간 초과(도구 보고 5.889초), 도구 대기 및 설치·승인(없음)은 순수 개발 시간에 포함하지 않는다.
- 격리 실행: 서버 `127.0.0.1:18787/general`, CDP `127.0.0.1:19242`. 집중 재현은 `EXO_QA_SPATIAL_ONLY=1 node scripts/workbench_e2e_cdp.mjs`에 같은 URL·출력 경로를 지정한다. 브라우저 DOM/실제 상호작용과 파일을 확인했으나 이미지 육안 판정은 하지 못했다(Aside 접근성 트리는 확인, 캡처 시간 초과). Designer의 독립 8게이트 검수, Master 인수 및 실무 BX UT는 별도다. 푸시·배포·원본 편집·영속 반영 없음.

## 3차 Designer 요청 재작업 · 2026-12-01

- 기준 `3c937d1`, 카드 `t_c57e13b5`, 모델 `openai-codex/gpt-6.2-sol`. Chrome RED에서 A·B의 입력 SHA-256과 입력/후보 Revision 1은 같지만 `GEN-01`의 선택은 `CON-FLOW`/`CON-HERO`이고 후보 해시가 달랐다. 수정 전 A는 `CON-FLOW · 선택됨`·이전 상세·`BX 평가 기록`을 경고 없이 표시했다. 컨셉이 화면 진입/복귀 검사 대상이 아니었고, 기존 선택의 상세 열기는 공통 가드를 우회했다.
- `general_studio.html`, `workbench_ui.js`: 컨셉 진입·복귀와 선택한 컨셉 상세 열기를 기존 SHA-256 스냅샷 검사에 연결했다. 불일치하면 이전 상세·선택·평가 행동을 제거하고 현재 입력으로 재생성하는 경로를 보여 준다. 정상 상세의 닫기/`Esc`는 카드를 다시 포커스한다. 엔진·API·데이터 모델·CAD 변경 및 새 쓰기 동작 없음.

| 최종 실행 | 증거 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건. 49.34초(pytest), 셸 `time` 50.271초. |
| `scripts/check_ui_syntax.py`, 외부 UI JS와 CDP `node --check`, `git diff --check` | 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 47.472초, JS 예외 0건. 같은 입력·Revision의 두 탭에서 컨셉 진입, 브라우저 탭 복귀, 탭 전환 없이 상세 읽기를 각각 차단했다. 재생성 후 선택 상세·닫기/`Esc` 포커스 복원과 stale 공간 반영·산출물 차단을 확인했다. 이전 Designer 지적, 합성 72㎡ 브리프→배치·컨셉→이동/Undo(1→2→1)→BX·출처→HTML×2·SVG·JSON 버전 일치 및 이전 URL 409, 216㎡·6존, 예시 DXF 36,622바이트 검수 결과 1회 JSON 반영과 원본 모델 불변을 재검증했다. 예시 DXF SHA-256 전후 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8`. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 6.153초, JS 예외 0건. 1440/1280/1024/960/390 내비·헤더, 모바일 브리프 저장 위치, 키보드 이동·JSON 오류를 확인했다. |
| [실화면 차이표와 PNG](../design/product-ui-v1/05-implementation-diff.md#designer-3차-검수-지적-반영--f-343561) | Chrome 렌더 35장(기본 18장 + 상태·폭 17장), 복사본 바이트와 PNG 규격 확인. 컨셉 차단·정상 상세·포커스 복원은 1440×900 보강 3장. 별도 Aside 렌더에서 접근성 트리의 상세 제목과 닫기 포커스를 확인했으며, 이미지 픽셀 육안 판정은 Designer 검수 범위다. |

- KST 실행 이정표: `03:39:50` 기준 확인 → `03:42:14` 회귀 추가·구문 확인 → `03:43:48` 수정 후 구문 확인 → `03:45:10` 전체 브라우저 종료 → `03:45:54` PNG 사본 검증. 실제 설계·편집·검토와 호출 사이 대기가 섞여 전체 순수 개발 시간은 **미계측**. 자동 실행은 셸 `time`으로 분리(RED 7.345초, 집중 GREEN 11.873초, 최종은 위 표); 설치·승인 대기 없음.
- 격리 실행: `127.0.0.1:18797/general`, CDP `127.0.0.1:19252`. `EXO_QA_CONCEPT_ONLY=1 node scripts/workbench_e2e_cdp.mjs`에 같은 URL·출력 경로를 지정하면 컨셉 회귀만 실행한다. Designer 8개 게이트 육안 검수, Master 인수, 실제 BX UT·실기기·보조기기·인쇄/CADCraft GUI·영속 원본 반영은 별도. 푸시·배포 없음.

## 4차 Designer 요청 재작업 · 2026-12-01

- 기준 `6b214f1`, 카드 `t_c57e13b5`, 모델 `openai-codex/gpt-6.2-sol`. 수정 전 Chrome RED(15.143초): 같은 입력·숫자 Revision의 두 탭에서 서버 선택이 `CON-HERO`로 바뀌었는데 A의 프로젝트 진입 후에도 `메시지 흐름 중심 · 진행됨`, `현재 단계 4 검토`, 헤더/표지 `BX 평가 기록`이 남고 경고가 없었다. 스냅샷 검사는 네 작업대만 대상으로 했지만 헤더와 표지 계산은 전체에서 후보를 사용했다.
- `workbench_ui.js`와 `general_studio.html`: 전체 작업대에 기존 스냅샷 검사 적용. 불일치 후 후보 상태·이전 BX 행동을 없애고 경고와 `배치안 생성` 복구를 제공한다. 헤더와 표지 CTA가 실행 직전에도 같은 검사를 사용한다. 브리프 원본 및 미저장 편집과 포커스, 입력 프로그램·가정 외곽은 보존한다. 산출물의 이전 포커스 리스너가 이미 제거된 `checkVisibleOutput`을 호출해 예외가 나는 것을 별도 RED(24.000초)로 확인해 중복 리스너만 제거했다. 엔진·API·데이터 모델·CAD 미변경.

| 최종 실행 | 증거 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건, 46.49초(pytest), 셸 `time` 47.339초. |
| `scripts/check_ui_syntax.py`, 변경 UI JS·CDP 스크립트 `node --check`, `git diff --check` | 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 62.681초, 제품 JS 예외 0. 프로젝트 진입/복귀, 브리프 복귀와 미저장 입력/포커스 보존, 헤더·표지 Enter 조작 차단 및 복구, 390px 경고 가시/가로 넘침 없음, 산출물 탭 복귀와 이전 링크 제거. 이전 리뷰 회귀, 합성 72㎡ 흐름·이동/Undo(1→2→1)·BX/출처·HTML×2/SVG/JSON의 Revision·해시·이전 URL 409, 216㎡·6존, 36,622바이트 예시 DXF 검수 JSON 1회와 원본 모델 불변 재확인. 예시 DXF 전후 SHA-256 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8`. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 5.858초, 제품 JS 예외 0. 1440/1280/1024/960/390 헤더·내비, 모바일 브리프 저장 위치, 키보드·JSON 오류. |
| [차이표와 PNG](../design/product-ui-v1/05-implementation-diff.md#designer-4차-검수-지적-반영--f-0727283061) | Chrome 실제 렌더 40장(기본 18 + 상태·폭 22), PNG 규격·원본/복사본 일치 확인. 집중 캡처 5장: 정상 프로젝트, stale 프로젝트 진입·복귀(1440/390), stale 브리프 복귀. |

- KST 이정표: `03:56:08` 기준 확인, `03:58:42` 첫 RED 뒤 코드 수정 전 조회, `04:01:36` 집중 브라우저 확인 중, `04:04:43` 최종 구문/브라우저 실행 구간, `04:06:11` PNG 검증 완료. 순수 설계·편집·디버깅·검토 합계는 호출 사이 대기와 분리 계측하지 않았다. 자동 실행시간은 별도 셸 `time`(위 표 및 RED, 최초 집중 GREEN 21.778초), Aside 이미지 포함 집중 검수 시도는 32초 시간 초과로 개발 시간에 합산하지 않았다. 설치·승인 대기 없음.
- 격리 실행: `127.0.0.1:18807/general`, CDP `127.0.0.1:19262`. 집중 재현은 `EXO_QA_PROJECT_ONLY=1 node scripts/workbench_e2e_cdp.mjs`에 `EXO_STUDIO_URL`·`EXO_CDP_URL`·`EXO_QA_OUTPUT`을 지정한다. 기본 프로젝트의 Aside 접근성 트리는 확인했으나 PNG 픽셀 육안 검수는 하지 못했다. Designer 독립 8개 게이트와 Master 인수, 실무 BX UT·실기기·보조기기·인쇄/CADCraft GUI·원본 영속 반영은 별도. 푸시·배포·원본 CAD 변경 없음.

## 5차 Designer 요청 재작업 · 2026-12-01

- 기준 `0695361`, 카드 `t_c57e13b5`, 모델 `openai-codex/gpt-6.2-sol`. 수정 전 실제 Chrome에서 브리프 재진입 후 남은 본문 버튼을 실행하니 같은 입력 해시의 `CON-FLOW`와 BX/출처 각 1건이 사라지고 기존 JSON이 `200 → 409`로 바뀌었다(11.657초). 별도 두 탭 회귀에서는 390px 프로젝트와 1440px 브리프의 Revision 경고에 이전 후보 성공 알림이 동시에 남았다(17.731초).
- `workbench_ui.js`: 저장 확인은 해당 입력에만 연결하고, 본문 생성 버튼의 노출·비활성과 이벤트 진입을 같은 조건으로 제한했다. 최초 저장 뒤 또는 실제 stale 때만 생성할 수 있다. `general_studio.html`, `workbench_refinement.js`: 후보에 귀속한 성공 알림만 invalidation과 동시에 제거한다. 독립적인 브리프 입력 확인, 정상 토스트·모션 감소, 미저장 입력·포커스는 유지했다. 공간의 명시적 재생성, 엔진·API·CAD·데이터 모델과 쓰기 정책은 변경하지 않았다.

| 최종 실행 | 증거 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건. 53.45초(pytest), 셸 54.619초. |
| `scripts/check_ui_syntax.py`, 변경 UI 및 CDP `node --check`, `git diff --check` | 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 67.550초, JS 예외 0. 브리프 최초 생성·stale 복구·다른 입력 전환, 정상 후보의 `CON-FLOW`·BX/출처 각 1건과 같은 JSON 200 보존. 성공 토스트가 남은 채 390px 프로젝트 및 1440px 브리프로 복귀했을 때 불일치와 동시에 이전 후보 알림이 제거됐다. 미저장 값·포커스, 정상 모바일 토스트와 모션 감소, 이전 검수 회귀를 유지했다. 합성 72㎡ 배치→객체 이동/Undo `1→2→1`→BX/출처→HTML×2/SVG/JSON Revision·SHA-256 일치, 이전 산출물 409, 216㎡·6존, 예시 DXF 36,622바이트의 검수 결과 1회 JSON 반영 및 원본 모델 불변. 예시 DXF SHA-256 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8`. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 7.827초, JS 예외 0. 1440/1280/1024/960/390의 헤더·내비·키보드·좁은 브리프 저장 및 JSON 오류. |
| [차이표와 PNG](../design/product-ui-v1/05-implementation-diff.md#designer-5차-검수-지적-반영--f-07083239556162) | Chrome `after/` 42장(기본 18 + 상태·폭 24), 전체 규격과 캡처/사본의 바이트 일치 확인. 이전 버튼 노출·현재 후보 보존·Revision 경고 시 토스트 제거 근거 포함. |

- KST 이정표 및 측정 방식: `04:16:20` 기준 확인 → `04:21:08` 제품 변경 정적 검사 → `04:21:57` diff/원본 DXF 확인 → `04:28:10` 최종 회귀·PNG 검증. 순수 설계·구현·디버깅·검토 합계는 도구 대기와 분리 계측하지 못했다. 자동 실행은 셸 `time` 별도, 설치·승인 대기는 없었다. 첫 GREEN 시도는 마지막 B탭 재생성 대기 시간 초과(86.197초), 다음 시도는 공간 stale UI에서 작업 잠금이 풀리기 전의 기존 단정 실패(54.542초). 브라우저 회귀에서 재생성 시작/종료 및 작업 잠금 해제를 명시적으로 기다리도록 보강했다. 제품 코드는 반복 확인 중 변경하지 않았다.
- 격리 실행: `127.0.0.1:18817/general`, CDP `127.0.0.1:19272`. Aside에서 실제 `/general` 브리프의 접근성 구조를 확인했다. PNG는 Chrome이 렌더했으며 독립 픽셀/8게이트 확인은 Designer 범위다. Master 인수, 실무 BX UT, 실기기·보조기기, 실제 인쇄/CADCraft GUI, 영속 원본 반영은 별도다. 푸시·배포 없음.

## 6차 Designer 요청 재작업 · 2026-12-01

- `t_c57e13b5`, 모델 `openai-codex/gpt-6.2-sol`, 기준 `14ecc1f`. run 169 중단 후 작업 트리의 브리프 수정과 회귀를 보존하여 재개했다. 기준 커밋을 별도 QA 폴더에 풀어 코드 되돌리기 없이 Chrome RED를 실행했다(19.647초). B가 같은 입력에서 `CON-HERO`를 선택한 뒤 A로 복귀해 본문 생성 버튼을 누르면, 폼의 미반영 목표가 남아 있는데도 이전 목표와 동일 입력 해시 `ba3b7a0984ea…`로 계산됨을 재현했다.
- `workbench_ui.js`/`general_studio.html`: 브리프 편집값과 입력에 반영된 값을 비교한다. 미반영 변경이 있으면 본문 생성 대신 반영 안내를 띄우고, 헤더/표지와 공간의 생성 버튼은 `브리프 반영으로 이동`으로 명시한다. 생성 진입부도 같은 조건으로 막는다. 이 이동은 저장이나 생성을 호출하지 않고 반영 버튼에 포커스를 준다. 원래 필드 값과 복귀 시 포커스는 유지된다. 엔진·API·CSS·CAD·데이터 모델 미변경.

| 최종 실행 | 증거 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건. 51.07초(pytest), 52.034초(셸 `time`). |
| `scripts/check_ui_syntax.py`, `node --check`, `git diff --check` | 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 75.392초, JS 예외 0. 실제 두 탭 복귀에서 이전 알림 제거와 미반영 목표/포커스 보존, 본문과 상단/공간 경로의 암묵 저장·생성 없음, 390px 터치 및 키보드 Enter 반영을 확인했다. 명시 반영 후 새 입력과 공간 비교 SHA-256 `6559c360ed425df28b09a382625889d4b2eeea23ebcf5553bc5fda43e4a04cff`가 같고 컨셉 요약도 새 목표를 표시했다. 편집 없는 stale은 직접 복구, 정상 후보 JSON 200·스냅샷·컨셉·BX/출처 각 1건 보존. 이전 Designer 회귀, 합성 72㎡ 배치→이동/Undo(후보 Rev 1→2→1)→BX/출처→HTML×2/SVG/JSON Revision·해시, 이전 URL 409, 216㎡·6존, 예시 DXF 36,622B 검수의 입력 JSON 1회 반영과 원본 불변을 재확인했다. 예시 DXF SHA-256 전후 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8` 일치. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 6.333초, JS 예외 0. 1440/1280/1024/960/390 및 모바일 브리프·내비, 키보드, 잘못된 JSON 처리. |
| [차이표와 PNG](../design/product-ui-v1/05-implementation-diff.md#designer-6차-검수-지적-반영--f-0708313261) | 기본 18장 + 보강 27장, Chrome 캡처와 저장본 45장 전체 PNG 규격·바이트 일치. Aside에서 390px 브리프 안내의 `status`와 반영 버튼 포커스를 확인했다. PNG 픽셀의 육안 평가는 하지 않았다. |

- KST 이정표: `05:20:14` 재개·기준 확인 → `05:24:31` 최종 정적 검토 → `05:25:47` 최종 브라우저·PNG 검증 완료. 재개 전 순수 설계·구현 시간과 재개 후 검토·디버깅의 활성 합계는 **미계측**이다. 자동 실행시간은 별도(기준 RED 위, 집중 GREEN 33.932초, 최종 위 표). 도구 대기·중단·설치/승인 시간은 순수 개발에 합산하지 않았다. 신규 설치 없음.
- 서버 `127.0.0.1:18837/general`, CDP `127.0.0.1:19282`. 같은 두 탭 경로는 `EXO_QA_PROJECT_ONLY=1 node scripts/workbench_e2e_cdp.mjs`로 재실행할 수 있다(`EXO_STUDIO_URL`, `EXO_CDP_URL`, `EXO_QA_OUTPUT` 지정). Designer의 독립 8게이트 육안 검수와 Master 인수, 실무 BX UT·실기기·보조기기·실제 인쇄/CADCraft GUI·원본 영속 반영은 별도다. 푸시·배포 없음.

## JB 승인 SVG 구현 · 2026-12-01

- `t_c57e13b5` · Exhibit OS Spatial Studio · `feat/product-ui-v1`, 기준 `1b92468` · 모델 `openai-codex/gpt-6.2-sol`. Master 14:54 KST 승인 코멘트의 `reference/jb-approved-0.svg`~`jb-approved-6.svg`를 Aside에서 각각 직접 렌더했다. 앞서 불합격한 시안은 시각 기준으로 쓰지 않았다. 변경한 제품 파일은 `general_studio.html`, `workbench_ui.js`, `workbench_ui.css`, `workbench_refinement.css`다. 신규 의존성·라우트 및 엔진·모델·CAD 변경 없음.
- 전체 폭의 상단 바, 프로젝트 도면·세로 진행표·최근 작업 3칸, 브리프 원고/존 요구 표, 컨셉 비대칭 보드, 공간 제도면과 전용 도구줄, 검토 행 인라인 상세, 산출물 표지 3종과 실제 본문으로 변경했다. 현행 후보 검증을 그대로 사용하며, stale일 때 프로젝트 후보 개요·썸네일을 없애고 가정 외곽으로 돌아간다. 두 탭 회귀가 입력·미반영 편집값·포커스 유지와 후보 개요 제거를 확인한다. 인라인 상세는 같은 행 활성화 또는 Esc로 접고 포커스를 복원한다.

| 실행 | 결과 |
|---|---|
| 기준 `1b92468` + 새 Chrome 레이아웃 검사 | **RED**, 2.052초. 상단 바와 Project/Brief/Concept/Critique/Deliverables 배치가 승인 구조 조건에 실패했다. 공간의 기본 전폭·선택 전 속성 없음은 기준부터 충족했다. |
| 첫 실화면 검토 및 수정 | 첫 GREEN에서 6화면 배치 및 전체 E2E 통과(75.709초). 펼친 검토 행에 다시 입력해도 접히지 않는 문제를 추가 테스트로 재현(RED 1.683초), 같은 행 접기를 구현하고 실제 브라우저에서 재검수했다. 모바일 브리프 반영 포커스는 버튼이 헤더/하단 탭에 가리지 않고 터치 가능한 위치가 될 때 캡처한다. |
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건. pytest 52.24초 / 셸 53.337초. |
| `scripts/check_ui_syntax.py`, `node --check`, `git diff --check` | 통과. |
| `node scripts/workbench_e2e_cdp.mjs` | **PASS** 77.601초, 제품 JS 예외 0건. 승인 레이아웃 6화면 및 3폭의 외부 가로 넘침/중복 작업대 없음, 인라인 검토 열기·닫기, HTML 미리보기 격리, 토스트·셰이크·포커스·모션 감소/스켈레톤·stale 회귀. 가상 `compact_72_brief` 수정 → 3안 생성 → `CON-FLOW` → 객체 이동·Undo(후보 Rev 1→2→1) → BX·출처 각 1건 → HTML 2종/SVG/JSON 4/4 HTTP 200, 입력·후보 Revision과 스냅샷 일치, 오래된 출력 409. `lshape_216` 216㎡·6존, 예시 DXF 36,622B 확인, 만료 토큰 거부 후 DXF 검수 결과 **입력 JSON에만** 한 번 반영. `/api/model` 전후 동일. 예시 DXF SHA-256 전후 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8` 일치. |
| `node scripts/workbench_p1_reqa_cdp.mjs` / Aside | **PASS** 6.138초, JS 예외 0건, 1440/1280/1024/960/390, 접근 가능한 내비 이름·키보드, 헤더와 실제 입력, 오류 JSON. 별도 Aside 390px 실제 탭 활성화와 한 문서의 입력·현장·존 표·레퍼런스 접근성 트리 확인. |
| [차이표 및 캡처](../design/product-ui-v1/05-implementation-diff.md#jb-승인-svg--실제-제품) | `after/jb-approved/`의 18 기본 + 8 집중 상태(26장). 원 캡처와 복사본 바이트 일치·PNG 규격 검증. 압축본 1,320,266B, SHA-256 `481a00a1366a57a04da3103912ef5181c5838033abcb73d3c6870a456636fba7`. 기존 시안·이전 캡처·사용자 `AGENTS.md` 변경 보존. |

- **시간 계측(KST):** 15:12:18 작업 트리 확인으로 시작 → 15:20:18 첫 구현의 정적 검사 → 15:23:53 최종 제품 변경의 정적 검사 → 15:26:01 PNG 규격·바이트와 ZIP 검증 종료. 셸 `time`으로 자동 실행 구간만 각각 측정했다(병렬 실행이므로 합산 시간이 아니다). 설계·편집·디버깅·검토 활성 구간만 따로 잰 시계가 없어 순수 개발시간 합계는 **미계측**이다. 이정표 사이 벽시계 경과나 도구·브라우저 대기, 승인·이전 중단 시간을 순수 개발로 더하지 않았다. 신규 설치 없음. 계측 범위를 인수할지는 Master 결정이 필요하다.
- **재현:** 로컬 `./.venv/Scripts/python.exe -m uvicorn app:app --host 127.0.0.1 --port 18847` → `/general`. `EXO_STUDIO_URL`, `EXO_CDP_URL`, `EXO_QA_OUTPUT`(Windows 네이티브 `C:/…` scratch 경로)을 지정하여 Chrome 회귀 2종을 순서대로 실행한다. 이 실행의 Bash `$TMPDIR`이 `/tmp`로 풀려 Windows Node 원 캡처가 `C:/tmp/exo-jb-final`에 생성되었다. 검증 복사본만 저장소에 남겼고 원 캡처를 삭제하지 않았다.
- **미해결·제외:** Designer가 새 승인 기준으로 `/general`·PNG를 독립 육안 재검수(8게이트)해야 한다. 작업자는 실제 렌더의 위치·DOM·접근성 트리·상호작용은 검증했으나 PNG 픽셀은 육안 판정하지 않았다. 실무 BX UT, 실기기·보조기기 전수, 실제 인쇄/CADCraft GUI, 원본 영속 반영, Master 인수는 별도다. 푸시·배포 없음.

## JB 승인판 Designer 재검수 수정 · 2026-12-01

- `t_c57e13b5` · Exhibit OS Spatial Studio · `feat/product-ui-v1` · 기준 `0bdb430` · 모델 `openai-codex/gpt-6.2-sol`. Designer 코멘트 188의 P1/P2만 수정했다. `workbench_ui.js`의 인라인 검토·브리프 반영 초점을 새 공통 스크롤 여백 안으로 안내하고, `workbench_ui.css`에서 모바일 가로 클리핑이 세로 스크롤 컨테이너를 만들지 않게 했다. 문서 스크롤은 즉시 진행되어 Tab 직후 출처 입력이 가려지지 않는다. 기존 구조·동작·데이터 계약 유지. `scripts/workbench_e2e_cdp.mjs`에 실제 키 입력과 히트/좌표 검사 추가.

| 실행 | 결과 |
|---|---|
| `EXO_QA_EDGE_ONLY=1` · 기준 RED | 2.549초. 390에서 `닫기` y=784.97–821.56은 하단 탭(`tab-deliver`) 뒤, 1024에서 y=776.92–813.52는 화면 밖. 390 스크롤 때 검토/브리프의 상단 바 하단 y=-358.13/-615.13. 첫 시험은 초기 행 위치 허용폭 확인에서 멈춰 경계 20px 이내로 조정했다. |
| 집중 GREEN 및 보강 | 첫 GREEN 2.607초. 보강 검사에서 Tab이 모바일 출처 폼에 도달했지만 이전의 부드러운 문서 스크롤 때문에 즉시 보이지 않는 것을 재현(2.624초). 제품 문서 스크롤을 즉시로 지정 후 최종 집중 **PASS**, 2.960초. 390/1024 Enter/닫기/Esc/같은 행 재활성, 모바일 폼 탭 순서와 중앙 히트, PageDown/End 뒤 공통 바와 터치 CTA 확인. 별도 Aside 390 실렌더에서 브리프 근거로 스크롤(611px)한 뒤 접근성 트리의 프로젝트·현재 단계·CTA와 바 하단 88.89px 확인. |
| `.venv/Scripts/python.exe -m pytest -q` | **124 통과**, 기존 Starlette 경고 1건. pytest 56.67초 / 셸 58.210초. |
| UI/Node 구문·Git diff | `scripts/check_ui_syntax.py`, `node --check`(제품 JS 및 두 브라우저 스크립트), `git diff --check` 통과. |
| 전체 Chrome CDP 2종 | workbench E2E **75.906초**, P1 ReQA **6.094초**, 각각 종료 0·JS 예외 0. 합성 72㎡ 브리프 수정→3안→`CON-FLOW`→객체 이동/Undo(1→2→1)→BX·출처 각 1건→HTML 2종/SVG/JSON 4/4 HTTP 200, 입력·후보 Revision 및 스냅샷 일치, 이전 출력 409. 두 탭의 미반영 편집값·포커스와 정상 후보 보존도 재통과. `lshape_216` 216㎡·6존, 예시 DXF 36,622B 로컬 검사 후 입력 JSON에만 1회 반영, 원본 `/api/model` 및 DXF 불변. DXF SHA-256 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8`. |
| [현행 차이표 및 26장](../design/product-ui-v1/05-implementation-diff.md#jb-승인판-재검수--검토-포커스와-모바일-공통-바-f-010711373864) | `after/jb-approved/keyboard-r1/` 기본 18장 + 집중 8장. 원 캡처와 바이트 일치, PNG 크기 및 ZIP 내 해시 검증. ZIP 1,244,473B, SHA-256 `7592dbbc7932c226688cce6e8646644ab88a1b9506d547b09918395bc6aa165d`. |

- **시간(KST):** 15:50:59 시작·작업 트리 확인 → 15:56:02 최종 정적 검사 → 15:57:35 캡처 파일·압축 검증. 자동 실행시간은 위 표에 Bash `time`의 `real`로 분리했다. 병렬 실행은 합산하지 않았다. 실제 설계·편집·디버깅·검토의 활성 합계는 미계측이며, 도구·검증 대기와 이전 승인/중단 시간, 벽시계 경과를 순수 작업시간으로 대체하지 않는다. 신규 설치 없음. Master의 계측 범위 인수 결정은 남아 있다.
- **재현과 제외:** `./.venv/Scripts/python.exe -m uvicorn app:app --host 127.0.0.1 --port 18857` → `/general`; Chrome CDP `127.0.0.1:19292`, `EXO_STUDIO_URL`, `EXO_CDP_URL`, `EXO_QA_OUTPUT` 지정. 독립 Designer 픽셀 검수 및 Master 인수, 실무 BX UT·실기기·보조기기·실제 인쇄/CADCraft GUI·영속 원본 반영은 별도. 외부 전송·푸시·배포·엔진/모델/CAD 변경 없음.
