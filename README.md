# Exhibit OS · Workbench v0.9.2 — 공간 배치·BX 기획·검증·UI/UX

> **v0.9 P0 기준선·배치 대안 비교 UX 구현 완료, 최적화 솔버 미구현:** [설명 가능한 최적화 ADR-004](docs/architecture/ADR-004-explainable-spatial-optimization.md) · [평가 계약 JSON](docs/contracts/optimization-evaluation-v1.json) · [벤치마크 프로토콜](docs/benchmarks/optimization-benchmark-v1.md). NetworkX·OR-Tools는 설치/실행하지 않았고 **v0.9.2가 이 기준선의 서버 버전**입니다. [72/120/216/420㎡ 3회 반복 결과·적대적 테스트](docs/benchmarks/optimization-baseline-repeated-2026-11-19.md)를 별도 기록했습니다.

**기하 데이터가 원본인 AI 전시 기획안 생성 프로그램의 로컬 프로토타입**입니다. 이전 v0.4의 고정 300㎡/11존 시나리오에 의존하지 않고, 새로운 공간 외곽선과 출입구·장애물·존 목표 면적·전시품 크기를 입력하면 **존 다각형을 새로 생성하고, 객체를 배치하고, 동선을 탐색**합니다. 결과를 시각적으로 검토하고 승인 전 대안으로 저장합니다.

> **CONCEPT ONLY · NOT FOR CONSTRUCTION.** 자동 통과한 기하 계산은 실측, 법규, 피난, 접근성, 하중, 소방, 실제 로봇 운용이나 시공 가능성을 뜻하지 않습니다. 실제 브랜드·기기·제작비·이미지 권리는 별도 확인이 필요합니다.

## 첫 실무 프로젝트 · 2026-11-27

**목표는 실제 전시·BX 프로젝트 1건 완수**입니다. 후보 **AI in Motion**은 제안 단계입니다. Spatial 비교·검증, DXF 검토용 사본, Blender, 기존 기획·제안 산출물을 우선 재현해 재사용합니다. [실무 인수 기준과 개발 범위](docs/exhibit-workbench-priorities-20261120.md#첫-실무-프로젝트-2026-11-27)를 참고하세요.

**확인된 상태** · 로컬 PJT-011 커밋 8ca81ec은 합성 GEN-01 R1에서 동일 후보 Revision의 P01/E01/S01 SVG, 편집 가능한 .blend와 선택 PNG 4종을 생성합니다. 기존 인수 기록은 영향 테스트 83건, 도면 세트 16건, Chrome 오류 0건입니다. 실제 허가 도면·RFP와 BX 기획자 평가를 포함한 종단 검증은 남아 있습니다. [Notion 개발·검증 기록](https://app.notion.com/p/41d95143816a81bebc77c8e65ae18718)

## v0.9.2 · 캔버스 중심 UI/UX 리파인먼트

- 기존 화면의 과밀한 JSON·작은 배치도·작은 글씨·동등한 시각 위계를 해결하기 위해 **밝은 중립 톤의 단일 디자인 토큰과 도면 중심 화면** 적용. 좌측 원본 데이터 패널은 기본 접힘, 우측 Inspector는 필요 시 숨김 가능.
- 기존 보고서 SVG 이미지를 단순 확대하지 않고 **동일 JSON 모델의 존·동선·전시품·장애물·출입구를 SVG 벡터로 재구성한 작업용 캔버스** 사용. 마우스 휠/버튼 확대·축소·화면 맞춤·드래그 이동, 전시품 선택과 기존 Shapely 검증·Undo 연동을 유지.
- 화면 상단의 항상 보이는 **배치안 생성** 버튼으로 데이터 패널을 펼치지 않고 배치 생성 가능. 생성 후 Spatial 탭으로 자동 이동. Inspector 탭 한글·가로 스크롤 제거.
- 이전 FastAPI·HTML·기하 모델·CADCraft·승인 절차를 유지하며 새 UI 프레임워크/외부 폰트/의존성 추가 없음. 개발·시각 검증 기록: [v0.9.2 UI 리파인먼트 로그](docs/development/DEVLOG-2026-11-20-v092-ux-refinement.md).
- **검증:** 전체 Python 회귀 123개 통과/비차단 경고 1건, 실제 Chrome headless에서 새 캔버스·줌·원본 데이터 펼치기·브리프·생성·컨셉 선택·객체 편집 및 Undo·산출물 정상, JS 예외 0건. 실제 전문 BX 사용자 평가/접근성 종합 검증은 별도.

## v0.9.1 · Notion 11 디자인 워크벤치와 검증 가능한 공간 수정

- **Notion 11 UX/IA** 기반 Overview + Brief/Concept/Spatial/Critique/Deliverables 5개 작업 영역과 공통 Inspector(속성·근거·BX 리뷰·Revision), 키보드 탭 접근·반응형 초기 구현. 기존 JSON·FastAPI·HTML을 유지하고 새 UI 프레임워크는 추가하지 않았습니다.
- **경로 최적화 P0:** 원본에 visitor_sequence가 있을 때만 전체 유효 격자의 가중 최단 거리로 불필요한 연결을 보강. 동일 가상 420㎡ GEN-02 기준 109.08m→99.08m(10.00m 단축); 다른 개선 사례는 [BENCH-003](docs/benchmarks/route-shortcut-regression-v091.md). **법정 피난·실측 경로 증명 아님.**
- **공간 편집 수직 흐름:** SVG 전시품 핀 선택→오른쪽 X/Y(m) 편집→미승인 후보에만 Shapely hard 검증 반영, invalid 이동은 422 거절, Undo 복구. 프로젝트 원본과 CAD 원본에는 자동 저장하지 않습니다. 변경 뒤 예전 BX 검토 기록을 현재 Revision 승인으로 재사용하지 않습니다.
- **검증:** Windows 전체 **121 tests passed**, 비차단 Starlette 경고 1건. Chrome headless 실제 브라우저에서 6탭, 72㎡ 3안·컨셉 3안·파레토 비교, SVG 전시품 선택·수정·Undo, HTML/SVG/JSON 링크와 JS 예외 0건을 확인했습니다. 실사용 BX 기획자 UX 테스트는 아직 미실시.
- **정확한 범위:** NetworkX/OR-Tools, 자유 드래그·3D, 실제 시공 승인, 고객 실도면/권리 증명, AI 창의적 품질·전문가 평가는 미구현 또는 미검증.
- **개발 시간 계측:** 2026-11-19 23:29:32.694 ~ 23:50:26.667 KST 작업 구간 20분 53.97초. 연구·사후 문서 시간 제외, 원격 도구 대기시간은 포함될 수 있어 정확한 키보드 활동시간이 아닙니다. 원본: `workspace/devlogs/2026-11-19-P0-ui-session.json`.
- 자세한 개발·UX 구조: [ADR-006](docs/architecture/ADR-006-notion11-workbench-ux.md) · [DEVLOG](docs/development/DEVLOG-2026-11-19-v091.md).

## v0.9 P0 · 동일 시나리오 기반 배치 대안 비교

- 범용 Studio `http://127.0.0.1:8765/general`에서 배치 대안 생성 후 **동일 입력 기준 A/B/C 비교표** 제공: 관람 거리·반복 거리·동선 네트워크 전체 길이·존 타깃 면적 편차·최소 순면적 여유·기하 검사 상태·파레토 비지배 여부.
- 새 읽기 전용 API `GET /api/general/compare`는 생성에 사용한 원본 JSON 스냅샷의 SHA-256과 원본 Revision을 고정하고, 같은 `visitor_sequence`로만 이동 지표를 재계산합니다. 개별 컨셉의 다른 관람 순서를 공통 비교 수치에 섞지 않습니다.
- 명시적 방문 순서가 없다면 이동/반복 거리와 파레토 판정은 **미평가**, `null`로 보존. 단일 품질 총점이나 '가장 좋은 전시' 평가는 수행하지 않습니다.
- 비교 근거로 `route_edge_ids`/실제 반복 간선 ID, 존/객체 ID를 제공하며 기하 제약 통과/저작권·안전·법규·BX 사람 검토를 혼동하지 않습니다. 입력 변경 시 과거 후보/적용 버튼을 제거합니다.
- 실제 Windows 전체 테스트 **117개 통과**, localhost 72㎡ 3안 비교/컨셉 변경 후 공통 순서 불변/120㎡ 순서 누락 시 미평가/저장 파일 해시 불변 확인. 브라우저 JavaScript 구문 통과. **실제 사용자의 브라우저 클릭 테스트는 아직 미실시**.
- 구현/결정 기록: [ADR-005](docs/architecture/ADR-005-explainable-candidate-comparison.md). NetworkX·OR-Tools 미설치/미실행. 외부 CAD·프로젝트 원본 데이터는 수정하지 않음.

## v0.8.2 · 사람이 검토하는 출처 신뢰성·BX 컨셉 품질

- 범용 설계 화면 **`/general`** 오른쪽에 접이식 **레퍼런스 출처·권리 수동 검토** 및 **BX 기획자 평가** 입력 기능을 추가했습니다. 사용자가 입력한 기존 `reference_evidence`의 ID와 연결하며, 기획자 이름·판단 근거·검토 시각·후속 조치를 미승인 후보에 기록합니다.
- 출처 상태 `insufficient_evidence` / `consistent_with_source` / `conflicting` 와 권리 상태 `unknown` / `permission_required` / `reviewer_reports_permission` / `restricted` 는 **사람의 진술**입니다. 권리 확인 보고만으로 허가 문서가 입증되거나 `user_supplied_unverified`가 자동 인증으로 바뀌지 않습니다.
- BX 네 축: `message_clarity`(브랜드 메시지), `audience_fit`(관람객), `experience_sequence`(스토리), `spatial_feasibility`(공간·운영). 사람이 **각 1~5점과 해당 평가 근거 15자 이상**, 다음 수정 사항 15자 이상을 입력해야 저장합니다. 프로그램은 점수 평균·최적 컨셉 순위를 만들어내지 않습니다.
- 동일 자료/컨셉을 재검토하면 **이전 기록은 지우지 않고 이력에 추가**합니다. 최신 판단으로 남은 위험을 점검하되 이전 논쟁과 평가도 JSON에 보존합니다. 프로젝트 승인/영속 변경은 기존 **선택안 새 Revision으로 반영** 절차가 따로 필요합니다.
- HTML 기획서는 출처 대조/권리 상태·검토자·판단 근거·컨셉별 네 축 주관적 평가·수정 권고를 보고하며, HTML 발표자료에는 사람 검토 건수와 승인 전 경고를 표시합니다. **실제 전문가가 참여한 결과는 아닙니다.**
- **실제 공개 자료 연습 예제**: `examples/compact_72_public_references.json`(가상의 72㎡ 공간+BMW 공식 웹사이트 2건) 및 `docs/reference_research_official_sources.json`(공식 자체 설명 확인 범위). [BMW Museum House of the Company](https://www.bmw-welt.com/en/ausstellungen/ausstellungen-im-bmw-museum/haus-des-unternehmens.html), [BMW Welt App](https://www.bmw-welt.com/en/specials/bmw-welt-app.html) 공식 발표 내용만 인용·요약하며 실제 성과·이미지 라이선스·브랜드 협업은 확인하지 않았습니다. **BMW의 현장 도면이 아니며 BMW가 Exhibit OS와 제휴한 것도 아닙니다.**
- 표준라이브러리/Ponytail 방식으로 구현. 검증되지 않은 웹 페이지를 서버에서 자동 수집하지 않고, 외부 AI나 CAD 원본/브랜드 데이터를 변경하지 않습니다.

## v0.8.1 · 레퍼런스 근거 추적 · 스토리라인 정합성 · HTML 크리틱

- 범용 설계 입력 JSON에 **선택적** `references` 배열을 추가했습니다. `brief`가 있어야 레퍼런스를 입력할 수 있고, 개별 항목은 `id`, `title`, `source`, `observation`, 선택적 `zone_id`, `source_url`을 사용합니다. `source_url`은 유효한 `https://` 주소만 허용하며 URL 내용을 자동으로 열거나 외부에 업로드하지 않습니다.
- 각 레퍼런스는 `user_supplied_unverified`로 저장합니다. 사용자가 작성한 관찰·출처는 **관련성 추적용 메타데이터**이지 사실/브랜드 권리·사용 허가·시장성에 대한 검증 결과가 아닙니다.
- 규칙 기반 컨셉 3안은 관련 존의 레퍼런스 ID를 참조할 수 있습니다. **대표 존/관람객/브랜드 목표는 입력한 데이터에만 근거하며, 생성형 AI 기반의 창의적 기획이나 검증된 조사 결과라고 주장하지 않습니다.**
- 컨셉 선택 시 후보의 `scenes.order`를 선택된 `sequence`에 맞추고, 방문 거리·반복 이동거리와 `planning_review`를 다시 계산합니다. 컨셉/장면 순서 불일치, 대표 존 근거 부족, 출처 미검증, 스토리 동선 미계산 등 **검증 가능한 항목만** 지적합니다. 자의적인 창의성·미학 점수는 계산하지 않습니다.
- 미승인 후보의 HTML 기획서에는 사용자가 입력한 레퍼런스(기본 HTML escaping), 스토리 순서, 공간 경로·근거 검토 항목과 Revision을 명시하고, HTML 발표자료에도 스토리·근거·크리틱 요약을 추가했습니다.
- 범용 Studio `/general`에서 `72㎡ 브랜드 브리프·레퍼런스 예제`를 선택 → 배치 대안 생성 → 컨셉 선택 → 우측 기획 근거 리뷰 → HTML 기획서/HTML 발표자료 → 명시적 새 Revision 반영.
- 원본 공간 모델·기존 DXF·CADCraft 연결은 유지. 입력 레퍼런스는 외부 AI에 자동 전송되지 않으며 실제 전문가의 조사·확인·승인은 별도로 진행해야 합니다.

## v0.8 · Ponytail 기반 개발 / CADCraft 연결 / 범용 브랜드 브리프

- **현재 실행:** 사용자 Windows PC `C:\myproject\Exhibit-OS-Spatial-Studio`; `start_windows.bat` 후 `http://127.0.0.1:8765/general`.
- **Ponytail:** 정식 GitHub 저장소 `DietrichGebert/ponytail`의 `SKILL.md`를 `.agents/skills/ponytail/SKILL.md`에 프로젝트 스코프로 설치. `AGENTS.md`가 읽기→기존 코드 재사용→최소 수정→테스트 원칙을 상시 참조합니다.
- **CADCraft 연결:** 실제 설치 `C:\Program Files\ArtCraft\CADCraft\cadcraft.exe` 및 `cadcraft-cli.exe`(v0.20.1) 확인. 범용 설계 화면에서 대안을 생성 후 **CADCraft에서 검토용 DXF 열기** 버튼을 클릭하면 원본 프로젝트와 별개인 `workspace/cadcraft_exports/GEN-XX-<hash>.dxf`를 만듭니다. 먼저 CADCraft CLI `info`에서 도면·핵심 레이어를 검증한 뒤 GUI에 전달합니다.
- DXF 미리보기에는 SITE_BOUNDARY, OBSTACLE, EXHIBIT_ZONE, EXHIBIT_ASSET, EXHIBIT_ROUTE, ENTRANCE, EXIT 레이어가 기록되며 단위는 m입니다. **CADCraft의 편집·저장 결과를 Exhibit OS에 자동 재반영하지 않습니다.** 가져오기 전에는 기존 v0.7 도면 검토 및 승인 절차를 사용하세요.
- **중요 무결성 실험:** v0.20.1의 합성 DXF 왕복에서 DXF→DXF 197건 누락·17건 변경, DXF→DWG 104건 누락·10건 추가·65건 변경이 보고되었습니다(주로 DXF 헤더·핸들 등). 핵심 SITE/WALL/COLUMN/DOOR_OPENING의 합성 기하는 별도 비교에서 일치했지만, **실제 도면의 무손실 변환을 보장하지 않습니다.** 따라서 DWG/DXF 자동 덮어쓰기 비활성화.
- **범용 기획 흐름:** `examples/compact_72_brief.json`(합성 72㎡/가상 브랜드·관람객·전시 목표)을 왼쪽에서 선택하여 대안을 생성하면 임의의 존 ID에서 *규칙 기반* 컨셉 3안을 만들고, 기획자가 한 컨셉을 선택해 관람 순서 대리 지표와 HTML 기획서·HTML 발표자료를 확인할 수 있습니다. 이것은 **생성형 AI·전문가 기획/감성 평가가 아닙니다**.
- 브리프는 `brief.goal` 및 `brief.audience`가 필수이며 지원하지 않는 필드는 조용히 버리지 않고 오류로 돌려줍니다. 컨셉 선택은 미승인 후보에만 반영되며, 프로젝트 영속 저장은 기존의 **선택안 새 Revision으로 반영** 절차를 거쳐야 합니다.
- **미검증:** 실제 고객 DWG 왕복, CADCraft GUI에서 편집한 도면의 재수입·의미 보존, 실제 관람객 경험/시야·현장·법규·시공성, 외부 AI 컨셉·크리틱 품질.
- 자동 테스트: `.venv\Scripts\python.exe -m pytest -q`. 설치·배포·코드 버전 관리는 원본이 있는 로컬 Git에서 수행.

## v0.7 · CAD 벽과 개구부를 검토한 뒤 배치에 반영

- **기존 설치 폴더**: `C:\myproject\Exhibit-OS-Spatial-Studio`; `start_windows.bat` 실행 후 `http://127.0.0.1:8765/general`.
- 벡터 DXF에 `SITE_BOUNDARY`(현장 외곽), `OBSTACLE`(기존 제약), `COLUMN`(기둥), `WALL`(벽 실제 점유 다각형), `DOOR_OPENING`(벽을 관통하는 개구 영역), `ENTRANCE`/`EXIT`(위치 마커)를 **도면 레이어로 명시**할 수 있습니다.
- `WALL`과 `COLUMN`의 폴리곤은 기본적으로 통행/전시품 배치 **금지 영역**으로 처리합니다. `DOOR_OPENING`은 벽을 실제로 관통하는 2D 폴리곤인 경우 **확인 후보**로 표시할 뿐, 자동으로 문이 열렸다고 가정하지 않습니다.
- DXF **도면 추출** → 도형 미리보기(벽/기둥/개구부 후보) → 채택 가능한 개구부를 체크 → **검토 결과를 공간 조건 JSON에 반영** → 존 목표 면적과 층고를 확인하고 **공간 배치 대안 생성**. 검토 버튼은 기존 프로젝트 원본을 절대 변경하지 않습니다.
- 관통하지 않는 문 표현, 잘못된 개구부 폭, 지원하지 않는 `WALL` 엔티티는 **보류/거절**합니다. 원본 CAD에서 닫힌 폴리곤과 단위를 수정한 뒤 다시 검사하세요. 구형 Studio의 DXF 입력 경로도 벽·문 레이어를 조용히 건너뛰지 못하도록 차단했습니다.
- 파일 예제: `examples/synthetic_wall_door_v07.dxf` (**인공 생성 120㎡ 훈련 도면**, 실측 아님). 벽을 통과하도록 확인한 경우에만 배치가 가능하며, 문 확인 없이 벽 전체가 연결 공간을 가로막으면 배치 실패 원인을 반환합니다.
- 단위·레이어·원점/발주처 검증은 여전히 사용자 책임이며, **문 폭의 합법성·방화 등급·개폐 방식·장애인 접근/피난·구조벽 철거를 승인하지 않습니다**. 실제 허가된 현장 도면은 아직 테스트하지 않았습니다.
- **CLI 안전 규칙:** `--dxf`에 벽·문 레이어가 있으면 `--review-cad`가 없을 때 실패합니다. 확인한 개구부만 `--accept-opening OPEN-001`로 지정합니다. 누락한 개구부는 닫힌 벽으로 남습니다.

### v0.7 동작 확인용 명령

```powershell
cd C:\myproject\Exhibit-OS-Spatial-Studio
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe general_cli.py --program examples/rectangle_120.json --dxf examples/synthetic_wall_door_v07.dxf --review-cad --accept-opening OPEN-001 --count 2 --out output/cad_review_v07
```

## 1. Windows에서 시작

1. Python **3.10 이상** 설치 (설치 시 `Add Python to PATH` 선택).
2. 이 폴더를 원하는 곳에 압축 해제하고 **`start_windows.bat`** 실행. 최초 실행 시 `requirements.txt`의 패키지가 설치될 수 있습니다.
3. 브라우저에서 `http://127.0.0.1:8765/general` 방문. **기존 v0.4 서버가 8765 포트를 사용한다면 먼저 종료**하세요.
4. 왼쪽 예시(72/120/216/420㎡)를 불러오거나 프로그램 JSON을 편집하고 **공간 배치 대안 생성** 클릭.
5. 각 후보의 존/전시품/동선 검증 결과 비교 → **HTML 제안서** 확인 → 마음에 드는 후보만 **새 Revision으로 반영**. 선택된 모델은 `workspace/current_model.json`에 저장됩니다.
6. 다음 실행 시 저장된 모델이 로드됩니다. **기존 CASE-001 Studio**는 `http://127.0.0.1:8765/`에서 계속 사용할 수 있습니다.

macOS/Linux: `python -m pip install -r requirements.txt` 후 `python app.py` 또는 `./start_mac_linux.sh`.

**중요:** 프로젝트 파일에는 API 키를 기록하지 마세요. OpenAI 호출은 기존 기능에서 사용자가 별도 실행하고 키가 설정됐을 때만 가능합니다. 새로운 범용 배치 계산은 OpenAI 키 없이 동작하며 머신러닝이 아닌 결정론적 공간 알고리즘입니다.

## 2. 공간 프로그램 입력 형식

프로그램 JSON 예시: `examples/rectangle_120.json`, `examples/lshape_216.json`, `examples/compact_72.json`, `examples/irregular_420.json`.

```json
{
  "project_id":"PJT-DEMO", "case_id":"CASE-DEMO", "route_width_m":0.9,
  "site": {
    "boundary":[[0,0],[12,0],[12,10],[0,10]],
    "height_m":4.2, "status":"assumed_not_surveyed",
    "evidence":"Unverified source plan",
    "obstacles":[{"id":"COL-1","polygon":[[3,3],[3.5,3],[3.5,3.5],[3,3.5]]}],
    "entrances":[{"id":"ENTRY","point":[0,5]}],
    "exits":[{"id":"EXIT","point":[12,5]}]
  },
  "zones":[
    {"id":"Z01","name":"Intro","target_area_m2":35,"min_area_m2":20,"message":"Brand story"},
    {"id":"Z02","name":"Demo","target_area_m2":85,"min_area_m2":45,"message":"Core experience"}
  ],
  "assets":[
    {"id":"PLC-01","name":"Concept exhibit","zone_id":"Z02",
      "dimensions_m":[1.6,1.2,2.1],"service_clearance_m":0.2}
  ]
}
```

- 모든 좌표와 치수는 **미터(m)**, 평면 좌표계는 로컬 XY입니다. 입구·출구는 단순한 점 마커이며 실제 문 폭·문틀·피난 조건은 별도로 확인해야 합니다.
- `site.boundary`는 **자기 교차와 홀(hole)이 없는 단일 닫힌 폴리곤**입니다. 오목한 L·계단형 공간을 지원합니다. 기둥 등 내부 장애물은 `site.obstacles`의 폴리곤으로 입력합니다.
- `target_area_m2`는 **전체 면적을 나누는 상대적 목표 가중치**입니다(원본 목표 수치가 총면적과 달라도 비례 재분배). `min_area_m2`는 장애물 면적을 뺀 **존별 최소 이용가능 면적**입니다. 최종 리포트에 총 면적과 장애물 차감 가용 면적을 모두 기록합니다.
- 존에는 선택적으로 `"adjacent_to":["Z02"]`와 `"min_shared_boundary_m":0.2`를 설정할 수 있습니다. 그러면 두 존의 경계가 최소 0.2m 이상 실제로 맞닿는 배치만 통과합니다. 이 검사는 **개구부/통행·방화·피난 가능성은 확인하지 않으며**, 지정된 조건을 만족하는 대안이 없을 때 원인을 반환합니다.
- `assets[].dimensions_m`은 전시물의 가정 너비/깊이/높이. `service_clearance_m`는 개념 설계용 설치 여유이며 안전 법규 수치가 아닙니다.
- `route_width_m`는 탐색 시 장애물·전시품에서 확보하려는 개념 동선 폭입니다. 실제 관람객 동선/피난·접근성 기준 충족을 보장하지 않습니다.
- **v0.6 새 입력:** `visitor_sequence`는 기획자가 명시하는 관람 순서(예: `["Z01","Z02"]`)입니다. 2개 이상의 중복 없는 유효한 존 ID를 지정해야 합니다. 누락하면 경험 경로를 임의로 추정하지 않고 `not_configured`로 표시합니다.
- **v0.6 새 지표:** 출입구→입력 순서의 존 접근점→출구를 연결한 경로 총 이동 거리, 직선거리 하한, 반복 통행 구간(되돌아간 길이)을 계산하고 요청 순서가 있는 후보만 **이동 거리순**으로 정렬합니다. 브랜드·창의성·감정·시야·체류·혼잡·피난·접근성 품질 점수가 **아닙니다**. 입력한 의도와 계산된 결과는 선택 시 동일 Revision에 `experience_review`로 보존됩니다.

## 3. DXF 도면 가져오기

범용 공간 설계기에서 `.dxf` 파일을 선택하고 도면 단위를 확인한 뒤 **도면 추출**을 누르세요. 추출 결과는 아직 기존 공간에 자동 적용되지 않으며, 편집 가능한 JSON의 `site` 입력이 됩니다.

| DXF 레이어 | 지원 형식 | 의미 |
| --- | --- | --- |
| `SITE_BOUNDARY` | 닫힌 LWPOLYLINE / 2D POLYLINE 1개 | 도면 외곽선 |
| `OBSTACLE` | 닫힌 폴리라인 여러 개 | 기타 고정 장애물 |
| `COLUMN` | 닫힌 2D 폴리라인 여러 개 | 기둥의 실제 점유 면적 |
| `WALL` | 닫힌 2D 폴리라인 여러 개 | 벽 실제 점유 면적, 기본 통행 불가 |
| `DOOR_OPENING` | 닫힌 2D 폴리라인 여러 개 | 벽 관통 개구부의 평면 영역. **사람의 선택 후에만** 벽에서 공제 |
| `ENTRANCE` | POINT 1개 이상 | 출입 지점 |
| `EXIT` | POINT 1개 이상 | 출구 지점 |

- DXF `$INSUNITS`가 정확할 때 자동 변환. 없는/잘못된 도면은 `m/mm/cm/ft/in` 등 단위를 명시해 보정. CAD의 절대 원점은 로컬 (0,0) 기준으로 이동합니다.
- **현재 한계:** 블록 참조·ARC/SPLINE·HATCH·치수 객체·벽 두께·문 폭·3D 솔리드·층별 복합 도면·내부 홀·PDF/이미지 도면은 자동으로 복원하지 않습니다. 지원하지 않는 CAD 형상은 전문가/사용자가 지정 레이어의 닫힌 폴리곤으로 정리해야 합니다.
- **포함된 검증용 DXF:** `examples/lshape_216_sample.dxf` — 실제 도면이 아닌 합성 실습 데이터입니다.
- 도면 추출 상태는 `drawing_imported_unverified`이며 측량/현장 확정으로 자동 승격하지 않습니다.

## 4. 공간 설계 알고리즘

1. **검증:** 단일 사이트 폴리곤과 장애물·출입점·존 ID/면적, 실제 이용 가능한 바닥 면적과 최소 요구 면적의 관계를 검토. 불가능하면 명확한 오류 반환.
2. **존 생성:** 입력한 존 면적 가중치를 기준으로 전체 사이트를 재귀적으로 이분 분할. 0°/90°/45°/135° 방향으로 절단을 탐색하고 단일 연결 영역·정확한 면적·경계 유효성을 유지. *전역 최적화가 아니라 제한적 휴리스틱*.
3. **가용 면적·필수 인접성:** 각 존에서 장애물과 교차하는 면적을 차감하고, 최소 이용 면적 또는 존 간 지정 공유 경계 길이 위반 후보는 폐기.
4. **전시품 배치:** 존 안에서 객체 실제 footprint 및 요청 여유 공간이 들어가는 위치와 0°/90° 방향을 탐색. 충돌·층고 제약을 위반하면 폐기.
5. **동선:** 제안 폭을 갖춘 통로를 위해 장애물/전시품/경계를 버퍼로 제외하고, 4방향 격자 그래프를 탐색. 입구→출구 연결에 존별 접근 지점을 연결. 경로 위치·모델 참조 무결성 검증.
6. **대안:** 방향 우선순위를 바꾸어 서로 다른 1~4개 후보 생성, 검사 불통과 안은 거부하고 이유 반환. **미리보기는 원본 모델을 수정하지 않음**.
7. **선택·기록:** 사용자가 최종 선택 버튼을 누른 경우에만 새로운 **미승인 Revision**으로 기록·저장. 파생 산출물 재검토 필요 표시.

### 계산 범위의 중요 제한

- 이 엔진이 생성한 존의 유효성은 **기하·면적·참조·제안 동선 간섭에 한정**됩니다. 실제 관람객이 모든 전시 장면을 방문하는 최적 동선/시야, 전시장의 마스터 컨셉·브랜드 경험 완성도, 관람객 수용 인원, 피난 인증을 해결하지 않습니다.
- 커다란 복합 공간이나 극도로 가늘고 구부러진 현장, 좁은 현장 등은 격자 한계나 연속 절단 제약으로 **실제로 가능해도 자동 후보가 생성되지 않을 수 있습니다**. 실패 시 도면/요구사항을 수정하거나 전문 CAD 설계를 병행해야 합니다.
- 경로 그래프 `route_length_m`는 **배치된 전체 경로 네트워크의 간선 총합**이며 단일 관람객의 실제 이동거리·체류시간이 아닙니다.
- **v0.5는 CAD/BIM 엔진, 법규 검사기 또는 확정 시공도면 생성기가 아닙니다.** 2D 전시 기획·설치 개념의 후보를 제공하는 프로토타입입니다.

## 5. 산출물은 HTML을 원본으로 사용

- **HTML 제안서:** `/api/proposal.html` — 브리프·조닝·존 메시지·장비·검증 결과와 같은 Revision을 참조하며, 브라우저에서 인쇄/PDF 파생 가능.
- **HTML 발표자료:** `/api/presentation.html` — 16:9 브라우저 장표, 방향키 전환, 인쇄 지원.
- **HTML 대안 검토:** `python general_cli.py ...` 출력 `index.html` — 각 후보의 SVG/HTML/JSON을 오프라인 브라우저에서 열람.
- 공간 분석 원본은 JSON이고 배치도는 SVG입니다. **PPT/PPTX 자동 생성을 제거**했습니다. 과거 v0.4 파일은 역사적 기록으로만 유지됩니다.

### 후보 기본설계 시트 (PJT-011)

1. `/general`에서 **72㎡ 브랜드 브리프·레퍼런스 예제**(합성)로 배치안을 생성하고 후보를 선택합니다.
2. **05 Deliverables → 기본설계 시트**에서 절단선 A와 A′의 로컬 X/Y(m)를 입력합니다. 합성 예제는 `A=(0, 4)`, `A′=(9, 4)`로 지정하면 9.00 m의 실내 절단 길이와 `COL-A`의 0.60 m 절단 폭을 확인할 수 있습니다.
3. **기본설계 HTML 열기** 또는 **기본설계 SVG 열기**를 선택합니다. 같은 후보·원본 리비전·시트 ID를 공유하는 `P01`(평면), `E01`(−Y에서 본 입면), `S01`(A→A′ 단면)으로 구성됩니다. SVG/HTML 모두 외부 리소스 없이 파일로 열 수 있습니다.

입면은 투영 폭만 계산하고 가림을 해석하지 않습니다. 단면은 지정한 구간의 실제 폴리곤 교차만 표시하며, 배경·벽체 상세·시공용 축척은 제공하지 않습니다. 장애물은 입면·단면에서 높이가 없는 평면 자료로 취급합니다. `site.height_m`을 모르면 생략하거나 프로그램에 `null`을 입력할 수 있습니다. 수직 여유는 미평가이며 기본 층고를 넣지 않습니다. 전시품은 W/D/H를 명시해야 합니다.

기본설계 시트는 프로그램에 `"geometry_unit": "m"`이 명시되어 있거나, 현재 DXF 검토에서 미터로 변환한 공간 기하와 입력이 일치할 때만 열립니다. 시트 헤더에 입력 단위 근거 또는 DXF 원본 단위 근거(`$INSUNITS`/수동 지정)가 표시됩니다. 단위 근거가 없으면 기존 산출물은 유지되지만 시트는 열리지 않습니다. 근거를 확인한 후 명시하거나 DXF를 다시 검토하고 배치안을 생성하세요. 단위 근거는 현장 치수 검증이나 승인과 별개입니다.

후보 또는 원본 모델이 바뀌면 이전 시트 링크는 `409`로 거절됩니다. 정확히 같은 상태로 Undo 하면 동일 스냅샷을 다시 열 수 있습니다. 이미 저장된 파일은 그때의 **미승인 스냅샷**으로 남습니다. 기존 평면·HTML 기획서/발표자료·CADCraft 복사본·명시적 Revision 반영은 별개입니다.

#### 도면 3종 + BLEND 한 번에 생성 (PJT-011)

기본설계 시트 패널의 **도면 3종 + BLEND 생성**(또는 `POST /api/general/candidates/{id}/drawing-set`, 본문 `version`·`ax·ay·bx·by`)은 같은 후보 Revision에서 평면도 `P01`·입면도 `E01`·단면도 `S01` SVG와 편집 가능한 `.blend`를 만듭니다. 응답·파일명·SVG/BLEND 메타에 Revision, `sheet_id`, SHA-256이 들어가며, 네 파일 모두 같은 Spatial JSON(`data.json`과 동일 바이트)의 SHA-256에서 파생됐다고 표기합니다(`same_spatial_json`). 파일은 `GET /api/general/drawing-sets/{set_id}/files/{plan|elevation|section|blend|spatial_json}`로 내려받습니다.

- BLEND는 단위 m·좌표 그대로·객체 1개=원본 엔티티 1개이며, 높이를 모르는 장애물은 높이를 채우지 않은 평면으로 둡니다. 기본 BLEND에는 재질·조명·카메라·렌더가 없습니다(선택 옵션은 아래 E4 절). 생성 직후 새 Blender 프로세스로 다시 열어 ID·좌표·치수·단위·Revision·SHA-256을 대조하고(`blend_check`), 불일치하면 세트를 만들지 않습니다.
- Blender는 `EXHIBIT_OS_BLENDER` 환경변수(기본값: 고정 경로 `blender-5.2.5-windows-x64/blender.exe`)로 지정합니다. 없으면 `503 BLENDER_UNAVAILABLE`(경로·조치 안내), 변환 거부는 `422`, 실행 실패·시간 초과(`EXHIBIT_OS_BLENDER_TIMEOUT_S`, 기본 120초)는 `502`입니다. `GET /api/general/blender/status`로 사전 확인할 수 있습니다.
- Blender가 없을 때는 UI의 **도면 3종만 생성 (BLEND 제외)**(또는 요청 본문 `include_blend=false`)로 Revision 파일명·SHA-256이 붙은 평면·입면·단면 SVG와 원본 Spatial JSON만 받을 수 있습니다. BLEND 버튼만 `aria-disabled`+사유로 막히고, BLEND가 없는 세트에서 `…/files/blend`는 `404 DRAWING_SET_FILE_ABSENT`입니다. `.blend` 파일명의 해시는 실행마다 달라질 수 있으며 Revision 차이가 아닙니다(SVG·Spatial JSON 해시는 같은 입력이면 불변).
- 테스트: `python -m pytest -q tests/test_drawing_set.py` (Blender가 없으면 Blender 필요 테스트는 건너뜁니다). 세트는 서버 메모리에 최근 8개만 보관하며 재시작하면 사라집니다.

#### 재질·조명·카메라·렌더 (PJT-011 E4, 선택 옵션)

패널의 **재질·조명·카메라 렌더 포함**(또는 본문 `include_render=true`, `render_preset=draft|standard`; 프리셋 목록은 `GET /api/general/render/presets`)을 켜면 기존 4종+JSON 위에 렌더 PNG 4장(`render_iso`·`render_top`·`render_front`·`render_entrance`)과 재질·조명·카메라가 들어간 `blend_styled`가 추가됩니다. 끄면(기본값) 응답·파일은 이전과 같습니다. `include_blend=false`와 함께 요청하면 `422 RENDER_NEEDS_BLEND`, 모르는 프리셋은 `422 RENDER_PRESET_UNKNOWN`, 렌더 실패는 `502 BLEND_RENDER_FAILED`입니다.

- 모든 값은 데이터입니다: `blender_scripts/render_presets.json`(객체 카테고리별 재질 규칙, 조명 3종, 카메라 4종, 해상도·엔진 프리셋). 재질은 `src_kind/src_type/src_code`로 고르고, 매칭이 없으면 스타일을 입히지 않습니다. 높이를 모르는 객체는 평면(z=0) 그대로이며 프리셋에 높이·치수를 넣을 수 없습니다.
- `draft`=Workbench 1280×720(결정적, 광선추적 없음), `standard`=EEVEE 1920×1080·16샘플(GPU 컨텍스트 필요, 첫 실행 셰이더 컴파일로 20초 안팎). 같은 입력·프리셋이면 PNG 바이트와 SHA-256이 같습니다(렌더 메타데이터 스탬프 제거).
- 렌더는 검증이 끝난 `.blend`의 읽기 전용 사본에서 `render_job.py`가 만듭니다. 원본 객체의 ID·위치·회전·치수·정점·`src_*` 속성은 전후 스냅샷으로 비교하고(다르면 종료 코드 4), 추가물은 모두 `RIG_` 접두사(바닥·입구/출구 마커·ID 라벨·조명·카메라·캡션)입니다. 스타일 `.blend`도 기존 `verify_blend.py`(`--ignore-prefix RIG_`)로 다시 열어 ID·좌표·치수·Revision·SHA-256을 대조합니다. 입구 시점은 JSON에 입구가 있을 때만 만들고 없으면 건너뜁니다(`views_skipped`).
- 작업 파일 위치: `EXHIBIT_OS_RENDER_TMP`(예: D 스크래치 Render 폴더)가 있으면 그 아래 임시 폴더, 없으면 시스템 임시 폴더. 최종 파일은 다운로드 응답으로만 나가며 영구 저장하지 않습니다. 시간 제한 `EXHIBIT_OS_RENDER_TIMEOUT_S`(기본 300초).
- CLI 재현: `blender --background --factory-startup --python-exit-code 1 SOURCE.blend --python blender_scripts/render_job.py -- --presets blender_scripts/render_presets.json --preset draft --out-dir DIR --stem NAME --report REPORT.json [--save-styled STYLED.blend] [--views iso,top]`.
- 렌더는 개념 시각화입니다. 합성/예제 입력이면 그대로이며 제안서·시공·법규·안전 승인이 아닙니다. 테스트: `python -m pytest -q tests/test_render_automation.py`, 브라우저 E2E: `scripts/render_e2e_cdp.mjs`(머리말 참고).

## 6. 개발·자동 테스트

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python general_cli.py --program examples/lshape_216.json --count 3 --out output/lshape_216
python general_cli.py --program examples/lshape_216.json --dxf examples/lshape_216_sample.dxf --out output/from_dxf
```

테스트는 이전 v0.2~v0.4 기하·변경·AI 모의 호출, 신규 일반 공간 72/120/216/420㎡, 과도한 최소 면적과 장비 배치 불가 거부, DXF 좌표/단위, API 생성·미리보기·저장, HTML 산출물 구조 등을 포함합니다. 테스트의 `0 errors`는 자동 구현된 검사 항목만 통과했음을 뜻합니다.

**실제 브라우저 접근 테스트 제한:** 실행환경 정책에 따라 자동화 브라우저가 로컬 서버 HTTP 주소로 직접 이동하지 못했습니다. `TestClient`로 실제 API 호출을 검증하고, 별도 headless Chromium에서 샘플 데이터를 연결한 UI 조작·SVG 표시를 시험했습니다. **사용자의 Windows 브라우저에서 실행하는 과정은 아직 확인하지 못했습니다.**

## 7. 개발 로드맵

- [ ] 현업에서 익명화·사용 허가를 받은 **실제 도면 1건**으로 CAD 레이어/문 너비/치수/기둥/출입구·기초 제약 검증
- [ ] 홀/멀티폴리곤·다층·벽/문 라우팅 모델, 동선 시야·장애인 이동 접근성 보조 검사 확장
- [x] **초기 지표:** 기획자가 명시한 관람 순서에 따른 동선 거리·되돌아가는 구간 비교(개념적 기하 지표, UX 점수 아님)
- [ ] 시야·브랜드 경험/스토리·관람객 체류·존 전면 활성·설치비를 증거 기반 다목적 평가 함수로 정식화하여 실무 평가
- [ ] 실제 현장/관람객의 흐름과 비교해 지표의 설명력을 검증
- [ ] 브랜드 브리프/컨셉 생성 AI와 공간 제약을 연결하여 후보-크리틱-수정-HTML 기획서 E2E를 실제 전문가에게 검증
- [ ] 제안 검증 실패·수정 입력·기획자 선택 이력을 합법적으로 수집하여 추천 성능 개선에 활용
