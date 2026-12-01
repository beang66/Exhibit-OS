# P1-07 · 구조화 입력·컨셉 초안·복구 무결성

작성: 2026-12-02 KST. 기준 브랜치 `feat/product-ui-v1`, 구현 시작 기준 `7b4c6b0`.
이 문서는 P1-07 백엔드 범위와 실제 화면에서 발견한 회귀의 원인·수정·검증을 기록한다.
화면 전체의 최종 인수 결과는 같은 폴더의 `README.md`에서 관리한다.

## 변경 범위

- `app.py`: 구조화 초안 저장/적용, 입력 기준 충돌, 순수 컨셉 미리보기 API, authoring 스크립트 제공, 선택 후 workspace 동기화.
- `project_store.py`: 복구 근거 이관, 빈 메타데이터 정리, 새 프로젝트의 미지정 방문 범위.
- `program_authoring.py`: 입력 형식·참조 검증, 컨셉 fingerprint/옵션 검증, 최소면적 확인 보호.
- `general_layout.py`, `ai_engine.py`: 기하 전 규칙 초안과 사용자 서술 보존, 선택 시나리오·scene·검토 결과 연결.
- `spatial.schema.json`, `html_export.py`: 전체 브리프와 `brief.title` 지원, 제안서/프레젠테이션 표지 및 브라우저 제목 연결.
- 신규 `tests/test_program_authoring_p107.py`; 기존 persistence/scope 테스트의 명시 확인 준비 단계와 변경된 HTML 명칭 단언 보완.

이 작업자는 제품 서버 재시작, 실제 프로젝트 API 쓰기, 원본 모델/CAD 수정, 커밋을 실행하지 않았다.
pytest는 저장소의 `tests/conftest.py` 및 테스트별 임시 저장소에서 실행했다. 실제 UI 검수는 root가 별도 8766 서버에서 수행했다.

## 확정 API·데이터 계약

`GET /general/authoring.js`는 `text/javascript`, `Cache-Control: no-store`로 제공한다.

`POST /api/general/workspace/save`는 기존 `expected_version` 외에 다음을 지원한다.

- `draft.authoring`: `base_program_text`, `program`, `section`, 선택적 `min_area_confirmations`, `form_state`.
- 작성 중인 `program` 숫자 문자열과 `form_state`의 좌표 원문을 그대로 저장한다. 초안 저장은 canonical program이나 후보 모델을 수정하지 않는다.
- `draft.authoring: null`은 명시적인 초안 삭제다. 해당 키를 생략하면 기존 초안을 유지한다.
- 명시 반영은 `program`, `authoring_base_program_text`, `expected_version`을 함께 보낸다. 기준 입력이 달라지면 `409 AUTHORING_BASE_CHANGED`, 버전이 달라지면 `409 WORKSPACE_VERSION_CONFLICT`로 거절한다.
- top-level `min_area_confirmations: {zoneId: number}`만 최소면적의 명시 확인으로 처리한다. 유한 숫자·0 이상이며 제출한 존 값과 일치해야 한다. 초안 안의 raw 확인 문자열은 확인 행위가 아니다.
- 미확인 최소면적이 남아 있어도 입력 저장과 텍스트 컨셉 미리보기는 가능하다. 실제 배치 생성은 `422 MIN_AREA_UNCONFIRMED`로 차단한다.
- 명시 반영 후 `draft.program_text`는 서버가 보호·확인한 canonical program과 동기화한다. 별도의 미완성 raw/브리프/authoring 초안은 일반 저장 및 컨셉 선택에서 보존한다.

`POST /api/general/concepts/preview`는 `{program, options?}`를 받아 기하 없이 텍스트 초안을 생성하거나 사용자가 수정한 옵션을 검증한다.

- 글로벌 모델·후보·프로젝트 카탈로그를 읽거나 쓰지 않는다. workspace token/version도 반환하지 않는다.
- 응답: `input_fingerprint`, `options`, `visitor_zone_ids`, `geometry_evaluated:false`, `approved:false`, `project_modified:false`.
- `options` 생략만 규칙 초안 생성이다. 명시적인 `[]`/`null`을 새 템플릿으로 바꾸지 않는다.
- fingerprint는 전체 정규화 브리프, 존 ID/명칭/역할/메시지/목표면적, 방문 범위, 레퍼런스를 포함한다. 현장 기하, 전시품, 최소면적, 복구 metadata, 컨셉 초안 자체는 제외한다.
- `program.concept_drafts={input_fingerprint,options,selected_id}`로 편집 서술과 선택을 보존한다. 입력 맥락이 달라진 초안을 다시 확인하지 않고 생성하면 `CONCEPT_DRAFTS_STALE`로 거절한다.
- 옵션의 방문 순서는 선언한 방문 존을 정확히 한 번씩 포함해야 하며, 중심 존과 레퍼런스는 실제 ID를 참조해야 한다. 존 삭제가 참조를 깨뜨릴 때 자동으로 연결을 지우지 않는다.

생성 후 기존 `concepts/select`는 canonical `concept_drafts.selected_id`도 저장한다. program SHA가 바뀐 경우 성공 응답의 `workspace`를 먼저 hydrate해야 한다. 원본 모델의 source SHA/revision과 기하는 변하지 않는다. 선택에 따른 후보 snapshot과 program SHA는 의도적으로 바뀌며, 다음 생성에서도 선택한 문장·장면 순서가 유지된다.

## 복구한 최소면적의 의미

과거 저장 모델은 원래 기획 최소면적을 보존하지 않았으므로, 그 값을 0이라고 확정할 수 없다.

`generator=restored_saved_model`이고 해당 존의 `metrics.minimum_net_m2 is None`인 근거가 있을 때만 기존 카탈로그를 이관한다. 새 사용자가 입력한 0 또는 기록된 최소면적 0을 미확인으로 추정하지 않는다.

복구 program의 `input_provenance`에는 `origin:restored_model`, `target_area_source:saved_geometry`, `unknown_min_area_zone_ids`, `min_area_confirmations`를 둔다. 최소면적의 메타데이터를 삭제하거나 숫자만 바꾸거나 JSON을 재저장해도 기존 미확인 상태가 해제되지 않는다. 이미 명시 확인한 ID는 늦게 도착한 이전 초안 metadata가 다시 미확인으로 되돌리지 못한다.

이관은 canonical/cache program과 cache program SHA, 기존 canonical과 일치하는 raw JSON을 맞춘다. 별도의 미완성 raw는 보존한다. 원본 모델, 후보 model/result, source model SHA, 선택한 후보와 기하 snapshot을 다시 만들지 않는다.

## 실제 화면에서 발견·수정한 회귀

### 1. 변경 없는 자동 저장이 기존 후보를 숨김

근거: `p1-07-authoring-open-response-7.json`과 `p1-07-authoring-open-response-16.json`.

초기 응답에는 `GEN-02`, 7개 존, 10개 전시품과 정상 plan이 있었다. 편집창을 열기만 한 뒤 저장 응답의 program에 `input_provenance:{min_area_confirmations:{}}`가 새로 생기고 `plan:null`이 되었다.

원인은 빈 `supplied` dict를 `protected`로 참조한 뒤 빈 확인 dict를 추가한 alias 부작용이었다. 함수 마지막의 존재 여부 검사가 그 변경된 dict를 보고 의미 있는 provenance로 잘못 판단했다. 따라서 canonical program만 달라지고 기존 cache program과의 일치가 깨졌다.

수정은 두 부분이다.

1. 의미 있는 provenance나 실제 확인값이 없으면 원본 입력의 복사본을 즉시 반환한다. 보호용 dict도 별도로 복사한다.
2. 이미 저장된 empty-only metadata는 카탈로그 초기화에서 program/cache와 일치하는 raw에서만 제거한다. cache SHA를 다시 맞추고 기존 후보를 다시 연결한다. 새 배치 생성은 하지 않는다.

회귀 `test_noop_autosave_does_not_add_provenance_or_hide_existing_candidate`는 no-op 저장의 동일 program/SHA/snapshot, 이미 오염된 catalog의 재시작 복구, 원본 model/result 불변, raw 정합, 이관 멱등성을 검사한다.

실제 UI 재검수 근거: `p1-07-authoring-open-v2.json`, `p1-07-authoring-open-v2-response-26.json`.

- 초기 화면은 기존 source SHA `a7272bf86a3c0370580243b46cf43485b3caec494f0d3b105cc980a8d2dd8403`와 snapshot `fec01a3da90486a57cbcb622793c3900ed87b607f8f0aac9af9a74b2b95a4117`로 정상 조회되었다. 이 시나리오에 생성 API 호출은 없다.
- 단순 컨셉 편집창 열기/닫기는 `draft:false`, 반영 버튼 비활성 상태를 유지했다. 7개 존·10개 전시품을 유지했다.
- `CON-FLOW` 선택 후 program SHA는 `4ab0704d0285e33b98d246dfd990ca7672a1d8dab91fc52277f6eca77bf2b415`로 바뀌고, 새로고침 후 같은 선택·같은 SHA·`stale:false`로 복원되었다.
- 로그의 `ok:true`, JavaScript `errors:[]`, 작업 API 오류 0건. favicon 404는 별도 요청이다.
- 이 프로젝트의 기존 `has_unapplied_input:true`는 초기 응답에도 있었고 별도로 보존된 입력을 나타낸다. 단순 편집창 열기에서 구조화 초안이 생성되었다는 뜻은 아니다.

### 2. 명시 0 확인 후 이전 raw가 미확인 상태를 재유입

UI 반영 요청은 확인 전 program을 직렬화한 `draft.program_text`도 포함했다. 서버가 unknown ID를 해제한 후 draft merge가 이전 metadata를 다시 넣으면 다음 autosave에서 미확인이 재유입될 수 있었다.

명시 반영 마지막에 canonical raw를 동기화하고, 서버에 기록된 명시 확인 상태가 뒤늦은 metadata보다 우선하도록 수정했다. 실제 UI와 같은 payload → autosave → 재시작 순서를 `test_ui_apply_raw_payload_cannot_reintroduce_confirmed_unknown_minima`로 검증한다. 독립적인 작성 중 브리프는 유지한다.

### 3. 새 프로젝트의 미지정 방문 범위가 명시 빈 배열로 저장됨

근거: `p1-07-before-geometry-response-6.json`. `blank_program()`이 `visitor_sequence:[]`를 만들었으므로 public 존 2개를 작성해도 명시적인 잘못된 범위로 해석되어 `VISITOR_SEQUENCE`가 발생했다.

새 프로젝트 기본값만 `null`로 바꾸었다. 사용자 입력의 명시적인 `[]`를 전체적으로 자동 보정하지 않는다. 새 프로젝트 → public 존 2개·레퍼런스 → 구조화 반영 → 기하 전 미리보기 성공과 명시 `[]` 거절을 같은 회귀에서 확인했다.

### 4. 기존 전시품 바닥 높이 입력의 검증

기존 생성기가 사용하는 `assets[].z_m`은 선택 필드다. 존재할 때만 유한 숫자·0 이상인지 검사한다. 값이 없으면 새로 채우지 않아 기존 생성기 기본값을 유지한다. 미입력·0·양수 보존, 음수·Infinity·미완성 문자·boolean 거절을 단일 경계 테스트로 확인했다.

## 기하 전 작성·미완성 초안 실제 UI 근거

`p1-07-before-geometry-v2.json`은 현장 boundary/entrances가 빈 상태, `plan:null`, public 존 2개·레퍼런스 1개로 규칙 컨셉 3개와 `CON-FLOW` 선택을 만드는 흐름을 기록한다. 초기 QA 프로젝트의 명시 방문 범위를 해제한 뒤 진행한 시나리오다. 새 프로젝트 기본값 수정은 위 전용 회귀에서 별도로 검증했다.

기존 canonical 목표면적 20은 그대로 둔 채 초안 `2.`를 저장하고 다시 열었으며, 반영 시 완성되지 않은 숫자로 안내되고 초안이 사라지지 않았다. 초안을 버린 뒤 canonical 20으로 돌아왔다. 로그는 `ok:true`, JavaScript 오류 및 작업 API 오류 0건이다. 전체 브리프의 제목·브랜드·목표·관람객·경험·톤·제약·예산·일정도 유지되었다.

## 실행한 검증

| 단계 | 명령 및 결과 |
| --- | --- |
| P107 + persistence + brief + evidence + scope 1차 | `python -m pytest -q tests/test_program_authoring_p107.py tests/test_project_workspace_persistence.py tests/test_generic_brief_workflow.py tests/test_planning_evidence_v081.py tests/test_visitor_scope_p002.py` → 74 passed, 4 setup errors. 신규 최소면적 확인 계약에 맞춰 기존 P0-02 fixture의 명시 확인 준비만 보완했다. |
| scope + P105 API 연결 | `python -m pytest -q tests/test_visitor_scope_p002.py tests/test_route_selection_p105.py::test_api_generation_exports_and_reopen_preserve_selected_pair` → 22 passed, 1 failed. 실패는 HEAD에서 이미 바뀐 HTML 명칭을 옛 테스트가 기대한 항목이었다. 같은 선택 순서 검증을 유지하며 명칭을 갱신했다. |
| 해당 HTML 회귀 재확인 | `python -m pytest -q tests/test_visitor_scope_p002.py::test_legacy_accept_recalculates_journey_and_review_for_a_general_model` → 1 passed, 0.43s. |
| no-op autosave·명시 0 raw 재유입 보완 후 | `.venv\Scripts\python.exe -m pytest -q tests/test_program_authoring_p107.py tests/test_project_workspace_persistence.py` → **42 passed**, 1 warning, **6.57s**. 당시 신규 26개 + 기존 persistence 16개. |
| 새 프로젝트 기본 범위 보완 | 신규 `test_blank_project_uses_implicit_public_scope_until_explicitly_declared` 선택 실행 → **1 passed**, 16 deselected, **0.55s**. |
| 선택적 바닥 높이 보완 | `.venv\Scripts\python.exe -m pytest -q tests/test_program_authoring_p107.py::test_optional_asset_base_height_is_preserved_and_requires_a_nonnegative_number` → **1 passed**, 1 warning, **0.14s**. |

모든 pytest는 Windows 저장소의 `.venv\Scripts\python.exe`로 실행했다. 표의 짧은 `python` 표기도 같은 실행 파일을 뜻한다. 경고는 기존 Starlette TestClient/httpx 사용 중단 예고이며 이번 검증에서 제품 오류로 분류하지 않았다.

마지막 두 경계 추가 후 신규 파일은 28개 테스트 케이스다. 이 문서는 44개를 한 번에 실행했다고 주장하지 않는다. 전체 통합 회귀와 최종 화면 검수는 root의 인수 게이트에서 수행한다.

독립 읽기 검토는 복구 근거·명시 확인·draft 보존·snapshot 무결성 및 no-op hotfix를 확인했다. 별도의 실제 BX 기획자 사용성 연구나 전문 현장/안전/시공 검증을 수행한 것은 아니다.
