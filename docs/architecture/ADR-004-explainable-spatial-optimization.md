---
type: architecture-decision-record
id: ADR-004
title: Explainable Spatial Optimization Engine
status: proposed-for-P0-P1-gates
date: 2026-11-19
project: Exhibit OS
source: https://app.notion.com/p/41d95143816a8191a332f6872de21af1
canonical: docs/architecture/ADR-004-explainable-spatial-optimization.md
tags: [exhibit-os, spatial-optimization, shapely, networkx, or-tools, explainability]
---
# ADR-004 · 설명 가능한 공간 배치 최적화 엔진 (설계안)

> **결정 상태: 설계 제안 / 미구현.** 사용자 제공 Notion 09번 벤치마크의 P0(기존 결손 시험) → P1(OR-Tools 소형 PoC) 게이트를 유지한다. 현재 프로그램은 v0.8.2, 로컬 Git `b3477a9`. networkx 및 ortools는 설치되지 않았고 결과 성능은 측정되지 않았다.

## 목적과 비목적

- 목적: **동일한 브리프·사이트·존·전시품·스토리 순서에 대해**, 조건을 만족하는 배치 후보를 탐색하고 **왜 각 대안이 다르게 평가되는지 수치·관계·근거 ID**로 제시한다.
- 비목적: CAD/BIM 대체, 미학/창의성 자동 인증, 실제 관람객 행동·법규/피난 예측, 전시 운영 ERP, 단일 "최고의 전시" 점수 만들기.
- 사람의 BX 4축 주관적 평가, 브랜드 사용권·출처 검토, 현장·안전 승인은 별도로 유지한다. 미검증을 통과로 치환하지 않는다.

## 확인된 현재 코드와 설계상 차이

- `general_layout.py`: 비정형 현장 외곽의 결정론적 폴리곤 분할, 0~9번 변형 탐색(1~4개 후보), 전시품 배치, 장애물 회피 격자 동선 생성. 네트워크 구성에 unweighted BFS를 활용.
- `experience_review.py`: 사용자 명시 `visitor_sequence`에 따라 **가중 Dijkstra**로 구간별 이동거리/중복 통행 측정. NetworkX가 없더라도 현재 계산 가능. **주의:** 같은 그래프에서 Dijkstra 결과가 일치해도, `_routing()`의 BFS 기반 경로망 생성이 최적이라는 뜻은 아니다. 그래프 생성 품질은 별도 평가한다.
- `engine.validate()`: JSON Schema/기하/겹침/통행 경로 및 접근 노드 검증; 보고되는 경로 폭은 법정 피난 폭이 아님.
- `route_length_m` = 네트워크에 있는 **모든 동선 간선 길이 합**; `itinerary_length_m` = **입구→방문 존 순서→출구를 따른 최단 경로의 총 거리**; `repeated_segment_length_m` = 반복 사용 간선 길이. 이 셋은 **서로 다른 개념**이며 공통 목적 함수로 혼용하지 않는다.
- 현재 후보 생성기는 명시적 `visitor_sequence`가 있을 때 이동거리 기준으로 배치안을 정렬한다. v0.9 비교 화면은 이 단일 순위를 **다목적 지표/파레토 비교로 대체**하되, 사용자 선택 전에는 '최고'라고 단정하지 않는다.
- 현재 `deliverables[].depends_on`은 사이트·존·전시품·장면 중심이라 **브리프/레퍼런스/규칙·평가지표 변경 시 stale 전파가 충분한지** 추가 검사해야 한다. 신규 trace/constraint ID를 설계에 포함한다.
- `spatial.schema.json` v0.8.2가 현재 영속 원본. `cadcraft_bridge.py`는 원본 CAD 수정 없는 별도 DXF 검토용 복사본만 연다.
- `requirements.txt`는 Shapely/ezdxf를 포함하지만 NetworkX 및 OR-Tools는 포함하지 않음.

## 아키텍처 · 기존 모듈 재사용

```text
[브리프 / BX 메시지 / 레퍼런스 ID / 존·전시품·CAD 사이트 원본]
                   │ Revision-bound, immutable snapshot
                   ▼
     Input validation (existing schema + program checks)
                   │
                   ▼
 P0 Baseline generate_layouts() ────────────────────┐
                   │                                │
     [Candidate & intent mapping]                  │  P1 optional
                   │                      OR-Tools placement chooser
                   │                        (discrete placements only)
                   │                                │
                   └─────────────┬──────────────────┘
                                 ▼
           Shapely + engine.validate() fail-closed
                                 │
                                 ▼
             Route graph & metric evaluation
              existing Dijkstra ↔ optional NetworkX
                                 │
                                 ▼
        CandidateMetric + Evidence + ConstraintFindings
                                 │
                                 ▼
           Pareto filtering (no forced single score)
                                 │
                                 ▼
             A/B/C candidates + explanation report
                                 │ human selected revision
                                 ▼
               HTML plan / proposal / presentation
                    + optional CADCraft DXF copy
```

**모듈 책임**: `general_layout.py`와 `engine.py`를 유지한다. 신규 모듈은 P0 측정 차이가 확인되는 범위에 한해 `optimization_metrics.py` (기존 metric 정규화) 및 `route_graph_adapter.py` (NetworkX shadow parity), P1에서만 `discrete_placement_solver.py` (OR-Tools CP-SAT)를 제안한다. 현재는 파일명 **설계 명세**이지 새 코드가 아니다.

### Phase P0 — 바꾸지 말고 먼저 대조

1. 현재 `generate_layouts()`를 동일 seed/입력으로 측정; 기존 `validate()`를 최종 진실로 유지.
2. 그래프 snapshot에서 기존 Dijkstra·NetworkX 가중 최단경로/연결 여부를 비교하는 **shadow mode**. NetworkX 도입은 불일치/복잡도·유지보수 이익을 재현한 경우에만.
3. 단절, 도착 불가능 존, 폭·장애물, 출입구 위치가 복잡한 합성 fixture와 허가된 실제 DXF 1건으로 실패 원인과 오탐 점검.
4. 기하 계산으로 유효·무효를 가르고, 실측 미확인/안전 승인 필요는 별도 `review` 상태로 유지.

### Phase P1 — OR-Tools를 작게 실험

- Shapely가 유효한 존·전시품 **후보 위치(좌표·각도·치수·clearance)**를 생성하고, CP-SAT는 각 전시품에 대한 `choose-one` 및 후보 쌍의 겹침 배제와 존 소속·금지영역·우선 인접성/경로 목표를 조합.
- CP-SAT는 정수 기반이다. 위치를 cm 단위로 고정/이산화하고 과도한 grid 세분화를 금지. 회전은 지원하는 명시적 각도 후보에 한정; 임의 자유곡선은 직접 최적화하지 않는다.
- 사각형 모델만 사용할 경우 AddNoOverlap2D를 활용할 수 있으나, **비정형/회전 폴리곤/실제 이격영역은 Shapely 후검증**으로 책임 분리. 간섭 충돌 그래프와 허용 후보 기반 선택이 더 간단하면 AddNoOverlap2D를 억지로 쓰지 않는다.
- solver가 내놓은 해가 기하·접근 제약을 위반하면 **배치안을 기각**하고 이유·엔티티 ID를 기록한다. `FEASIBLE`과 `OPTIMAL`을 구분하며 시간 제한/UNKNOWN/INFEASIBLE은 숨기지 않는다.
- 동일 조건의 여러 해를 얻기 위해 다양성 제약 또는 no-good cut을 적용하되, 단순 seed만 바꿔 유사한 배치를 3개라고 주장하지 않는다. 유효·서로 다른 후보를 얻지 못하면 1~2개만 제시한다.

## 입력·출력·Revision 계약

- **입력**: 현재 0.8.2 모델/브리프 스냅샷, 존·장면/메시지/전시품의 안정 ID, 사이트/장애물/출입·폭 조건, *기획자가 명시한* 방문 순서, 제약과 우선목표, 미확인 출처 상태.
- **출력**: `experiment_id`, `source_revision`, `source_sha256`, `method/version`, `solver_status`, `time_limit_s`, `seed`, 후보 `candidate_id`, 모델/metric/violation/provenance 상태, `scenario_id`, 위험·미승인 상태.
- **정합성**: 모든 후보가 동일한 입력 스냅샷을 공유. 기획자가 원본을 수정하면 이전 결과를 stale로 표시. 기존 Revision 파일·CAD 원본에 직접 overwrite 금지.
- **설명**: "A안 선택 이유"는 측정 지표 + 근거가 되는 존/전시품/출입·구간 ID + 조건(가정/미검증)으로만 구성. **근거 없는 미학적 평가 문구/관람 효과 확정 금지**.
- 기계 판정은 `pass / fail / not_evaluated`, 사람 판정은 `review / approved_by_human` 등 별도. 미평가 항목은 `null`, 0으로 채우지 않는다.

## Hard/Soft 정책 (제안)

- **Hard**: 입력·단위·유효 다각형, 사이트 경계, 존 면적 최소(순면적/실면적 구분), 전시품·고정 장애물·필수 clearances 충돌 금지, 필수 출입구·존 연결, 사람 지정 필수 인접 조건, 안전한 snapshot/ID 참조.
- **Soft**: 방문 순서상 거리, 반복 동선, 장비·특정 존 간 거리, 유효면적 배분 편차, 존 인접 선호, 대안 다양성. **브랜드/스토리 가치는 BX 사람이 별도 평가**.
- **미검증/전문가 승인 필요**: 실제 피난·방화·접근성·구조/전기/로봇 안전, 관람 시야/감정/체류·기억률, 저작권·브랜드 사용권/현장 실측.

## 평가 계약과 공정 비교

- Machine-readable canonical: `docs/contracts/optimization-evaluation-v1.json`; 측정·실패·상태·합격 게이트 정의는 그 파일에 둔다.
- Test protocol: `docs/benchmarks/optimization-benchmark-v1.md`. 72㎡ 소형, 120㎡ 사각, 216㎡ L자, 420㎡ 비정형(합성 4종) + 허가된 실제 도면(가능해질 때만). 3개 이상으로 먼저 P1 게이트 판정.
- 모든 방법은 동일 사이트/브리프/존·전시품/명시 시퀀스/개념 통로 폭/하드 제약, 동일 후보 요청 수, 동일 사용자 PC 사양·런 횟수에서 비교한다. `source_revision`을 섞지 않는다.
- **A/B/C 3안은 목표이지 보장 결과가 아님**. 실행시간 및 성능 판정은 관측 후 기입하며, 아래 초기 목표는 실측이 아닌 제안된 합격 기준.
- P0 합격: 적대적 그래프·기하 fixture에서 실제 오류 탐지 재현 및 기존 대비 명확한 결손/유지보수 이점. 불일치 없으면 NetworkX 미도입.
- P1 합격(검증 전 제안): 3개 이상 독립 사례에서 Shapely hard-fail 0, 최소 2개 사례에서 **B0+P1 통합 파레토 집합에 새롭게 기여하는 ε-비지배 해 또는 비교 가능한 B0 해를 ε-지배하는 대안**을 실제 지표·trace ID로 확인. 기존 B0가 이미 3개 중 3개 다른 후보를 내므로 **후보 개수 증가만을 합격 기준으로 삼지 않는다**. 악화되는 지표도 함께 명시. 72/120/216㎡ 목표 p95 30초, 420㎡ 60초(실측 전 UX 예산).
- 어떤 개선도 관측되지 않거나 복잡도/유지보수·라이선스 비용이 크면 OR-Tools를 기본 엔진으로 승격하지 않고 실험 기능으로 보존 또는 삭제한다.
- 별도 병행 게이트: 실제 BX 기획자 2명 이상과 동일 브리프 3개 안 독립 평가, 허가된 실제 도면 1건, HTML Revision/출처 감사 추적; **외부 솔버 개발 때문에 미루지 않는다**.

## 라이선스·보안·실패 처리

- 의존성 추가 전에 실제 버전/Python 3.14 Windows 호환/배포 라이선스 최신 확인. GPL 계열의 depthmapX/기타 엔진은 핵심 경로로 넣지 않는다.
- 외부 API·CADCraft MCP·도면 업로드 금지(별도 동의 전). 로컬 solver 사용. 시간 제한·메모리 제한·취소·최종 재검증을 반드시 기록한다.
- 실패는 `no_feasible` / `solver_timeout` / `invalid_geometry` / `missing_evidence` / `not_evaluated` 등을 구분. 실패 원인에 특정 존·장비·규칙 ID를 포함하고, 안전/법규 승인으로 오해할 표현을 쓰지 않는다.

## ADR 관계와 출처

- [09_오픈소스·상용 제품·학술 벤치마크](https://app.notion.com/p/41d95143816a8191a332f6872de21af1) — P0/P1/P2/P3 게이트와 제품 범위의 근거
- [기존 제품 결정 기록](https://app.notion.com/p/41d95143816a81588ef7f9b9a9da464f) — 브리프→컨셉→크리틱→사람 승인→HTML
- NetworkX Dijkstra: https://networkx.org/documentation/stable/reference/algorithms/shortest_paths.html
- OR-Tools CP-SAT / AddNoOverlap2D: https://developers.google.com/optimization/cp/cp_solver , https://or-tools.github.io/docs/pdoc/ortools/sat/python/cp_model.html
- Shapely STRtree/geometry predicates: https://shapely.readthedocs.io/en/stable/strtree.html
- 이 ADR은 v0.9의 **최적화 엔진 설계 산출물**이다. 다만 이후 v0.9 P0 기준선 계측/적대적 검증은 `docs/benchmarks/optimization-baseline-repeated-2026-11-19.md`에 실측 결과가 기록되었다. NetworkX·OR-Tools 설치·실험군 성능 비교는 여전히 미실시다.

## UI/UX 작업 단계 · v0.9 이후 결정

- **현재 P0:** Brief → Concept → Spatial Planning → Evaluate & Refine → Deliver의 IA/용어·입출력·상태·검증/오류 피드백을 고정한다. UI 전체 재디자인은 보류.
- **v0.9 평가 엔진 E2E:** 배치 대안 A/B/C의 공통 입력 조건·metric 단위·근거 ID·hard pass/fail/not_evaluated·human review 상태를 비교할 UX를 우선 검증한다. 시각만 화려한 단일 총점/최적 문구 금지.
- **핵심 기능 안정화 후:** 공통 디자인 토큰·컴포넌트·인터랙션·반응형·키보드 접근성을 정교화하고 실제 기획자 테스트에서 발견된 흐름 문제를 수정.
- **실제 기획자 UT 이후:** 편집 디테일·애니메이션·장면 비주얼을 고도화. 전 기능 완성 이후 처음 UX를 시작하는 것은 재작업 위험이 높다.
- 위 단계는 우선순위 결정이지 UI/UX 구현이나 실제 UT가 완료됐다는 뜻이 아니다.
