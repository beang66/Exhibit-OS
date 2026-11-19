# Exhibit OS Spatial Studio — Release Notes

## v0.9.2 · 2026-11-20 · 캔버스 중심 인터페이스 리파인먼트

- UI/UX 원인 분석: 좌측 JSON 상시 노출, 가독성 낮은 10~13px 텍스트, 축소된 리포트 SVG, 3단 패널 과밀, 비일관 버튼과 정보 위계.
- `workbench_refinement.css/js` 및 정적 자산 API: 새로운 라이트 뉴트럴 토큰, 공간 작업 최우선 레이아웃, 접이식 데이터/속성, 벡터 배치도 SVG(존·통로·전시품·장애물/입구), 확대·축소·화면 맞춤·드래그 이동, 선택 핀/기하 검증·Undo 유지.
- 상단 고정 배치 생성 버튼 추가 및 생성 후 Spatial 자동 이동, Inspector 탭 한글화/스크롤 제거, 복잡 다각형·객체 충돌을 고려한 존 라벨 위치 선택.
- 기존 승인/원본/기하 엔진/조건·출력 스키마 변경 없음. 종전 브리프→3안→파레토→객체 편집/Undo Chrome E2E, 줌·패널 토글 검증, 전체 123개 자동 테스트 통과/비차단 경고 1. 실사용자/모바일 실제 수동 UT 전.
- `docs/development/DEVLOG-2026-11-20-v092-ux-refinement.md` 기록. 추가 패키지 의존성 없음.

## v0.9.1 · 2026-11-19 · 경로 우회 개선 + Notion 11 UI/UX Workbench (솔버 미도입)

- `general_layout.py`: 명시한 방문 시퀀스에서 기존 안전 통과 격자에 더 짧은 연결을 추가하여 기존 tree의 불필요한 우회 제거. 420㎡ GEN-02 10m 단축, 12개 합성 후보의 그리드 기준 최단거리와 반올림 오차 일치.
- `workbench_ui.js`, `workbench_ui.css`, `general_studio.html`: Overview + Notion 11의 Brief/Concept/Spatial/Critique/Deliverables 및 4분할 Inspector, 키보드·반응형·경고/검토 상태, A/B/C 비교·기획서 HTML.
- `app.py`: 미승인 후보만 수정 가능한 `/assets/move`·`/undo` API. 기존 change_asset() 및 Shapely validate() 재사용. API preview 변경이 프로젝트/CAD 원본을 변경하지 않음.
- `planning_evidence.py`: 수동 BX 검토는 기록된 원본 revision에만 유효하며 수정한 후보에 이전 검토 승인 자동 승계 금지.
- `tests/test_workbench_ux_v10.py`: 신설 4개; 전체 121개 통과, 비차단 경고 1건. Windows Chrome headless 실제 6탭·브리프·3안/3안 비교·전시품 선택·이동/Undo·출력 링크 E2E 통과, JS 예외 0.
- 실제 사용자 UX 검증·허가 DXF/DWG·안전/피난·브랜드 사용권·OR-Tools/NetworkX 성능 PoC는 미완료. 의존성 추가하지 않음.
- 변경/계측: `docs/architecture/ADR-006-notion11-workbench-ux.md`, `docs/benchmarks/route-shortcut-regression-v091.md`, `docs/development/DEVLOG-2026-11-19-v091.md`. 개발 작업 구간 20분 53.97초(원격 대기 포함 가능), 사전 연구/사후 로그 정리 제외.

## v0.9 P0 · 2026-11-19 · 다목적 후보 비교 UX + 읽기 전용 API (솔버 미구현)

- `candidate_comparison.py`: 기존 기하 검증 및 benchmark metric collector 재사용, 같은 프로그램 시퀀스로 3개 목적의 ε-파레토 비지배/지배 판단(관람 이동거리·반복 거리·존 목표 면적 편차). 순서 미입력 시 결측을 0이나 사용자 컨셉 순서로 추측하지 않음.
- `GET /api/general/compare`: 원본 입력 SHA-256/Revision 추적, 후보별 지표 단위·실제 trace ID·제약 상태, 프로젝트 원본 불변·Revision 변경 시 stale 409.
- `general_studio.html`: A/B/C 지표·미평가·비지배·제약 비교표와 근거 ID 상세 표시; 입력 변경 시 이전 대안 및 적용 링크 초기화.
- `experience_review.py`: 사용한 경로의 간선 ID 및 반복 간선 ID 추가. ID 없는 기존 그래프 예제는 하위 호환.
- 전용 6개 테스트 + 기존 회귀 포함 **117개 통과**, 비차단 Starlette 경고 1건. 실제 Windows HTTP 비교·브리프 컨셉 선택 후 공통 시퀀스 일치·프로젝트 파일 불변 확인.
- UX 개발 범위는 정보구조/비교·상태 계약으로 제한하며 시각 디자인 전체 개편, NetworkX·OR-Tools 신규 의존성은 보류.

## v0.9 P0 실험 · 2026-11-19 · 배치 기준선 반복 검증 및 필수 이격거리 보강 (솔버 미구현)

- 기존 `benchmark_baseline_v09.py`와 판정 함수 재사용: 합성 72/120/216/420㎡ 4개 케이스, 각 3회, 후보 3개, 명시적 실험용 방문 순서. 총 12회 생성 측정; 세 번의 표본에서 p95 추정 금지. 별도 원본 결과 JSON 및 분석 문서 저장.
- 현행 `engine.validate`의 서비스 이격 버퍼 침범이 `warning` 상태에서 유효한 후보로 허용되는 결함을 발견하여 hard `error`로 변경. 객체 간 서비스 이격/고정 장애물과의 이격 버퍼 충돌도 hard 오류로 추가.
- `tests/test_optimization_p0_adversarial.py`: 독립 Bellman-Ford 기준값 비교, 단절 그래프, 막힌 출입구, 서비스 이격 하드오류 등 7개 적대적 테스트. 기존 전체 회귀 111개 통과, 비차단 Starlette 경고 1건.
- **NetworkX 및 OR-Tools 미설치**, 실제 사용자·현장·권리/피난/접근성 검증 미실시. UI는 현재 화면의 작업 흐름·비교 항목/상태 계약 먼저 고정하고 실제 사용성 검증 후 시각 디자인 정교화.
- 결과: `docs/benchmarks/optimization-baseline-repeated-2026-11-19.md`. 기준선 실행 당시 Git `c20cf16`; 서비스 이격 검증 보강은 별도 커밋으로 저장.

## v0.8.2 · 2026-11-19 · Human source and BX review

- `review_workflow.py`: 레퍼런스별 출처·권리 상태에 대한 수동 검토와 네 축 BX 품질 평가(1~5점+축별 판단 근거+수정 조치) 기록. 동일 건 재평가 시 기존 기록을 보존하는 append-only 이력.
- `planning_evidence.py`: 출처 대조 누락/출처 모순/권리 미확인/선택 컨셉의 BX 평가 누락을 구분하고 수동 확인을 독립 인증과 명확히 구분.
- 후보 API `/source-review`, `/expert-review`: 현재 source Revision·유효한 자료/컨셉 ID·서술 근거 검증, 미승인 후보만 변경. 정식 프로젝트 원본은 이전 승인 동작 전까지 미변경.
- 브라우저 /general의 수동 평가 패널과 HTML 기획서 검토 이력, HTML 발표자료 출처·사람 평가 건수 연결. JSON Schema v0.8.2의 새 선택적 검토 이력 필드 추가.
- BMW 공식 1차 출처 두 건을 포함한 **별도 가상 공간 연구 예제** 추가. 확인된 것은 공식 사이트가 설명하는 기능뿐이며, 실제 관람 효과/현장 DXF/저작권 허가 및 전문가 평가 검증은 미실시.
- Ponytail full 원칙: 기존 공간·데이터·HTML·테스트 재사용, 외부 수집/AI API·권한 시스템·점수 자동 평균 기능 등 불필요한 범위는 추가하지 않음.

## v0.8.1 · 2026-11-19 · Evidence-aware planning review

- `planning_evidence.py`: 최대 30개 레퍼런스의 필수 ID·출처·관찰·관련 존·안전한 HTTPS 링크를 검사하고 **항상 user_supplied_unverified**로 저장. 잘못된/중복/모르는 존 레퍼런스 거부.
- 공간 JSON 스키마 v0.8.1: `reference_evidence`, `planning_review` 선택 필드 추가(이전 스키마 버전 허용).
- 컨셉 선택 API에서 실제 `scenes.order`와 기획 시퀀스를 동기화한 뒤 경로·반복 통행 및 근거 관련 크리틱 갱신. 입력 자료와 계획은 같은 후보 Revision에 묶이고 명시적 프로젝트 반영 전까지 원본 미변경.
- 범용 Studio 우측 기획 리뷰 패널, 컨셉별 관련 레퍼런스 ID 표시. HTML 기획서·발표자료에 출처 미검증 경고와 스토리·근거·크리틱 반영.
- 합성 레퍼런스 포함 72㎡ 테스트 예제 및 회귀 테스트 추가. 타인 자료·실측 도면·외부 LLM 검증 미실시.
- **Ponytail 적용:** 기존 레퍼런스/공간 모델/HTML 생성기를 재사용하며 별도 조사 DB, 새로운 UI 프레임워크, 외부 API 호출을 추가하지 않음.

## v0.8.0 · 2026-11-19 · Ponytail / CADCraft / 범용 오프라인 기획 연결

- 공식 `DietrichGebert/ponytail` 스킬을 프로젝트 `.agents/skills/ponytail/SKILL.md`에 설치하고 `AGENTS.md` 개발 원칙에 연결. 기존 코드 재사용, 최소 수정, 오류·데이터 보호, 변경 경로별 테스트 기준 명시.
- 설치된 CADCraft 0.20.1(`cadcraft.exe`/`cadcraft-cli.exe`)을 확인하고 CLI `info`·`roundtrip`을 합성 DXF에 실제 실행. DXF→DXF 197건 누락, 17건 변경(주로 헤더/핸들); DXF→DWG 104건 누락, 10건 추가, 65건 변경. 주요 SITE/WALL/COLUMN/DOOR_OPENING 기하 추출 결과는 일치했지만 자동 원본 덮어쓰기 금지.
- `cadcraft_bridge.py`: 기존 공간 모델에서 m 단위/7개 레이어의 개념 DXF를 검증·생성하고 CADCraft CLI로 필수 레이어·엔티티를 재검증. 원본 CAD 및 현재 기획 원본은 수정하지 않음.
- `/api/cadcraft/status`, 명시적 버튼 헤더가 필요한 `POST /api/general/candidates/{id}/cadcraft/open` 및 UI 버튼. 미승인 후보를 로컬 검토용 별도 DXF로 생성한 후 CADCraft GUI에서 열기 요청.
- 기존 CASE-001용 고정 오프라인 템플릿과 별도로 `offline_general_concepts`를 추가. 입력 브리프·실제 존 ID를 기반으로 3개 **규칙 기반 기획 가설(비 AI)** 생성, UI에서 선택하면 해당 미승인 후보의 경험 시퀀스·HTML 기획서·HTML 발표자료에 반영. 사용자 프로젝트 저장은 승인한 Revision에서만.
- 합성 검증용 `examples/compact_72_brief.json` 추가. 알 수 없는 brief 필드는 오류 반환. 신규 CADCraft·범용 컨셉 테스트 작성.
- 이 단계에서 실제 DWG/DXF 왕복 **재편집·자동 재수입/MCP 에이전트 권한 부여는 구현하지 않음**. CADCraft GUI를 통한 육안 확인과 복사본 기반 인터페이스까지만.

## v0.7.0 · 2026-11-19 · CAD semantic geometry review (Windows 로컬 설치본)

- `cad_semantics.py` 신규: DXF의 닫힌 `WALL`/`COLUMN`/`DOOR_OPENING` 2D 폴리곤 인식. 모든 벽은 처음에 차단 상태.
- 문 후보별 관통 형상, 추정 개구부 폭, 해당 벽 ID, 보류 사유 보고. 누락/비관통 개구부를 자동 통로로 간주하지 않음.
- 서버에서 저장한 도면 미리보기 토큰을 기준으로 사용자 확인 체크 항목만 적용. 원본 공간 모델 수정은 `/api/general/apply`에서 별도 승인할 때까지 없음.
- 브라우저 `/general` 도면 검토 시각화/승인 체크박스, 벽에서 선택 개구부를 공제한 최종 장애물 JSON 반영. 도면 변경/인식 정정은 CAD 파일 수정 후 재검사.
- `general_cli.py`에 `--review-cad`/`--accept-opening OPEN-001` 옵션 추가. 벽 레이어가 있는 도면을 구형 CLI/구형 Studio에서 조용히 무시하지 않도록 차단.
- 120㎡ 가상 도면 `examples/synthetic_wall_door_v07.dxf` 포함(벽·기둥·개구부). 열린 문은 배치 2안 생성, 닫힌 벽은 개념 이동 불가로 실패함을 검증.
- **검증:** 전 버전 64개 회귀 테스트 + 신규 CAD 검토 테스트. 모든 지표는 가정된 기하 검증이며 실측, 방화/피난, 문 사용성, 시공 가능성 검증은 아님.
- 실행 폴더: `C:\myproject\Exhibit-OS-Spatial-Studio`; 결과물 기본 형식은 HTML/SVG/JSON, PPTX 자동 생성 없음.

## v0.6.0 · 2026-11-19 (Windows 설치 폴더에서 직접 개발)

- 신규 `experience_review.py`: 명시적 `visitor_sequence`에 대해 입구→존 접근점→출구의 경로 거리와 반복 통행 구간 계산.
- 배치 후보 API·브라우저 비교 화면·HTML 기획서·JSON Revision 원본에 동일 `experience_review`를 반영. 요청한 시퀀스가 없으면 추정/순위 산정을 하지 않음.
- 방문 거리 정렬은 **기하학적 의사결정 보조**이며 전시 품질·미학·접근성·법규 판정을 뜻하지 않음.
- 선택적 `experience_review`를 JSON Schema에 정의하고 생성 모델 버전을 `0.6.0`으로 변경. 기존 0.3~0.5 버전은 계속 허용.
- `tests/test_experience_v06.py` 회귀 8개 추가: 명시 순서, 순서 변경 시 반복 이동, 중복/알 수 없는 존 거부, API·브라우저 지표 표시 및 원본 JSON 정합성.
- **실제 Windows PC에서 자동 테스트 64개 통과**, 의존성 관련 경고 1건. 실제 사람을 대상으로 한 시야·체류·방문 순서 검증 미완료.

## v0.5.0 · 2026-11-19

## v0.5.0 · 2026-11-19

### 새로운 기능
- SITE_BOUNDARY + 장애물 + 출입 마커 + 유연한 존 프로그램·전시품 조건을 받아 **새로운 공간 존 파티션과 경로를 계산**.
- 지원 도형: 단일 단순 폴리곤, 비정형 L·계단형·직사각형; 장애물은 별도 폴리곤.
- 지원 공간 크기: 제한적인 인터랙티브 개념 엔진 (10,000㎡ 이하, 격자 한도에 따라 더 작은 공간에서도 재조정 필요).
- 존 최소 가용 면적, 선택적 필수 인접성(`adjacent_to`, 최소 공유 경계 길이), 장비 footprint/여유 간섭, 출입구–출구–각 존의 경로 연결성 실패 처리.
- 입력 독립적인 동선/전시품 위치 산정 및 1~4개 대안 생성. 미리보기는 원본을 변경하지 않음.
- `GET /general`: 범용 공간 기획 웹 인터페이스. 도면 JSON 수정, DXF 업로드, 대안 비교·적용.
- DXF에서 좌표·단위·입구/출구·장애물 추출 (지정 레이어 기반), 추출 데이터는 미검증 상태 유지.
- `general_cli.py`: 개별 공간 예시의 SVG/JSON/HTML proposal & HTML presentation 및 오프라인 비교용 `index.html` 생성.
- `HTML` 제안서 및 16:9 HTML 발표자료를 기본 산출물로 사용. **PPTX 생성 API 제거**.
- 승인되지 않은 대안의 Revision 적용 및 저장, 이전 모델의 스냅샷 백업.

### 검증
- 기존 v0.4 이하 회귀 테스트 **38개**, 신규 범용 공간 설계·DXF·API·HTML·존 인접성 검증 테스트 **18개**: **총 56개 테스트 통과**.
- 검증 샘플: 소형 직사각형 72㎡, 120㎡, L자형+장애물 216㎡, 비정형 420㎡. 각 3개 대안 생성 성공, 구현된 기하 검사에서 오류 0.
- 합성 L자형 DXF(밀리미터/원점 오프셋)를 가져와 3개 배치 대안 생성 성공.
- UI 화면은 headless Chromium에서 API 모의 응답으로 3개 배치 후보·존 상세·선택 상태를 확인하고 JS 오류 0건. **자동화 브라우저가 로컬 HTTP 방문을 차단하는 환경이어서 실제 브라우저→실제 서버 전체 테스트는 미검증**. 실제 FastAPI 엔드포인트는 별도로 TestClient를 통해 검증.

### 설계 제한 및 투명성
- 출입구 POINT는 문 폭·방향·피난 조건을 포함하지 않으며, 계산 동선 폭은 건축/접근성 기준의 인증이 아님.
- 완전한 실측 도면·BIM·법규 자동 승인은 불가능. 2D 폴리곤 기반 초기 개념 설계에 집중.
- 홀·멀티폴리곤·복층·복잡한 CAD 레이어·장비 안전 범위·관람객 시뮬레이션·비용 예측은 미구현.
- 현재 공간 대안은 결정론적 알고리즘. OpenAI 모델은 별도 선택적 제안/크리틱 경로에만 사용되며, 범용 배치 엔진 자체는 머신러닝 모델이 아님.
- 생성된 대안의 품질·독창성·현장 적용 가능성은 전문가 평가가 아직 필요.
