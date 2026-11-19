---
id: BENCH-EXOS-OPT-v1
date: 2026-11-19
status: proposed-not-run
source: https://app.notion.com/p/41d95143816a8191a332f6872de21af1
contract: docs/contracts/optimization-evaluation-v1.json
---
# Exhibit OS v0.9 설명 가능한 최적화 · 비교 실험 프로토콜 (설계안)

> 2026-11-19 기준 **아직 실행하지 않은 평가 계획**. 최초 실행 전 대상 사례·설정·합격 기준을 미리 정하고 이후 변경은 별도 버전으로 남긴다.

## 1. 기준선과 실험군

- **B0 현재 기준선:** `general_layout.generate_layouts(program,count=3,resolution=0.5)` (v0.8.2, baseline `b3477a9`). 동일한 JSON과 입력의 SHA-256을 기록.
- **P0 shadow 그래프:** 기존 `experience_review.evaluate_itinerary`의 weighted Dijkstra와 **같은 노드·간선·거리 가중치**를 사용한 NetworkX 최단경로·연결성 계산. 결과가 같으면 제거/유지보수 필요성으로 판단; 이득 없는 경우 별도 런타임 의존성 추가 금지.
- **P1 선택적 OR-Tools:** Shapely가 유효한 전시품/존 위치 후보 목록을 만들고, CP-SAT가 충돌/우선 인접/선택 조건을 해결하는 실험군. 제출 형식은 B0와 **동일 spatial model JSON**이며 `engine.validate()` 통과가 필수.
- 과거 네 축 **인간 BX 평가 기록은 그대로 유지**하되 솔버 점수 또는 생성 시간과 혼합하지 않는다.

## 2. 필수 합성 fixture와 실제 사례

| ID | Fixture | 확인할 문제 |
| --- | --- | --- |
| CASE-72 | `examples/compact_72.json` | 좁은 공간과 전시품·동선 간섭, 존 최소 면적 |
| CASE-120 | `examples/rectangle_120.json` | 사각 공간에서 배치 후보 다양성과 경로 구조 |
| CASE-216 | `examples/lshape_216.json` | L자 경계·장애물/입출구/불연속 위험 |
| CASE-420 | `examples/irregular_420.json` | 비정형 다각형·탐색 시간과 후보 생성 실패 |
| CASE-REAL-01 | **사전 사용 허가를 받은 현장 DXF** (현재 미확보) | CAD 원점·단위·벽·문 인식, 건축/안전 전문 검토와 교차검증 |

- 별도 독립 적대적 그래프 fixture: (a) 막힌 출입구, (b) 입구와 출구 단절, (c) 출입 가능한 존 하나가 분리됨, (d) 서비스 이격이 필요한 전시품이 이동 통로와 충돌.
- 모든 fixture에 `site`, `zones`, `assets`, `visitor_sequence` 및 테스트 전제의 출처를 기록. 기존 예제에 방문 순서가 없으면 **평가용 JSON 사본에 명시**해 양쪽 방법에 똑같이 적용하고 원본을 덮어쓰지 않는다.
- 최소 3개 사례 이상에서 의사결정하고 4개 모두 완료한 결과를 병행 보고한다. 미확보 CASE-REAL-01은 `not_evaluated`로 유지.

## 3. 실행·재현 프로토콜

1. 기존 Git 및 dependencies, Python/OS/CPU/메모리, 입력 해시, 해상도·간격·제약·방문 순서를 기록. 원본과 CADCraft 파일은 읽기 전용.
2. 후보 요청 개수 3안, 입력/하드 제약/CPU 조건 동일. 각 실험군·사례를 **최소 3회** 반복. 탐색 제한·seed·worker 수와 벽시계를 명시.
3. 단계별 소요 시간 분리: candidate generation, route construction, post-validation, metric calculation, HTML rendering. **솔버 시간만으로 총 사용자 체감 성능을 주장하지 않는다**.
4. 각 후보에서 `validate()` 출력의 errors/warnings/review_items를 기록. hard 오류는 최종 비교에서 제외하되, 기각 횟수·원인·해당 객체 ID도 집계.
5. NetworkX와 기존 Dijkstra가 같은 가중 그래프에서 경로 거리·접근 불가 상태가 일치하는지 `1e-6 m` 허용차로 측정. 다른 그래프 구성/해상도를 비교해 "성능 개선"이라 주장하지 않는다.
6. 측정 metric은 **고정 정의**로 산출: `route_network_length_m`(간선 총합), `itinerary_length_m`(순서대로 방문하는 합), `repeated_segment_length_m`(반복 주행), `zone_target_abs_deviation_m2`, `net_zone_min_margin_m2` 및 제약 충족 여부. 결측 `null`, 미평가 항목을 0으로 대체 금지.
7. 동일 입력에 대한 유효 후보 A/B/C를 비교. **서로 다른 후보 판정:** 존 경계의 ID 대응 symmetric-difference 면적이 사이트의 1% 이상 **또는** 특정 전시품 중심 위치가 0.5m 이상 차이; 미세 좌표 흔들림은 새 대안이 아님.
8. 모든 hard 제약을 충족하고 비교 가능한 지표가 있는 후보만 파레토 필터. 미리 정한 허용오차 0.1m/0.1㎡ 기준의 비지배 여부를 표시한다. **한 개의 임의 종합 점수로 '최고의 전시' 판정 금지**.
9. 시스템 실패/INFEASIBLE/UNKNOWN/FEASIBLE/OPTIMAL/후검증 실패는 별개로 보고. OR-Tools 시간 제한은 해 찾기의 실패가 아니라 완전성/품질 증명의 상태를 의미할 수 있음.
10. 수동 기획자 승인 전에는 `concept_unapproved`. 임시 후보와 실제 저장 Revision을 혼합하지 않고, 선택 후 관련 HTML·SVG·검토용 DXF는 해당 Revision을 표시.

## 4. 제안된 합격 게이트 — 검증 전

| 게이트 | 통과를 주장할 조건 | 미통과/유보 |
| --- | --- | --- |
| P0 기존 결손 발견 | 기존 경로/기하 오류를 재현하는 최소 실패 테스트 및 원인/변경 후 차이 확보 | 결손·이점 없으면 NetworkX 미도입 |
| P0 경로 비교 | 동일 그래프 결과 `abs(delta)<=1e-6m` 및 불가 경로 상태 일치 | 다르면 좌표·간선·포털·가중치 차이부터 조사 |
| P1 후보 유효성 | 비교에 사용한 새 후보는 Shapely hard errors 0건 | 오류 1건이라도 후보 불합격; 기각 사유 보존 |
| P1 배치안 개선 | 최소 3개 사례 중 2개에서 **기존 B0+실험군 통합 파레토 집합에 새 비지배 후보가 추가되거나**, 명시된 비교 지표에서 B0 후보를 ε-지배하는 개선이 확인됨. 어떤 지표가 좋아지고 악화됐는지 함께 제시 | 단지 3개 후보를 생성했다는 이유로 승격 금지. 이미 B0가 3/3 서로 다른 대안을 생성하므로 개수만으로 개선을 증명할 수 없음 |
| P1 지연 시간 | **제안 UX 목표:** CASE-72/120/216 p95 ≤30초, CASE-420 p95 ≤60초 | PC 사양·동일 자원 제한 및 실제 측정 전 확정 금지 |
| 문서 일관성 | 후보·평가·SVG·HTML에 동일 source revision/trace ID, 타인의 기획/허가 자료 유지 | stale/승인 누락이면 공개·승인 금지 |
| BX 실효성 | 사람 BX 기획자 2명 이상이 동일 브리프 3안 평가, 불일치·수정 지적 확인 | 실제 전문가·관람객 평가 전 자동 '최적' 주장 금지 |

**주의:** 위 수치들은 *사전에 등록하는 제안 기준*이지 이미 달성한 성능이 아니다. 실험 후 필요하면 기준 버전을 올리고 실패 원문을 보존한다.

## 5. 리포트 출력 예시 필드 (숫자 임의 생성 금지)

```json
{
  "experiment_id": "EXP-... ",
  "baseline_commit": "b3477a9",
  "input_source_revision": 1,
  "input_sha256": "<sha256 of canonical input>",
  "candidate_id": "GEN-01",
  "solver_status": "NOT_RUN",
  "metrics": {
    "itinerary_length_m": null,
    "repeated_segment_length_m": null,
    "route_network_length_m": null
  },
  "metric_status": "not_evaluated",
  "validation_findings": [],
  "human_approval_status": "unapproved_concept"
}
```

## 6. 종료 조건과 다음 작업

- 기각: 기하 유효성/기밀 보존을 깨뜨림, 시간 초과로 UX 개선 없음, 후보 다양성 개선 없음, 라이선스/Windows 지원/테스트 유지비가 이득을 상회함.
- 다음 실제 작업은 **P0 현행 엔진 계측/적대적 fixture 정의/경로 shadow parity**. NetworkX/OR-Tools는 실측 격차가 확인되기 전 설치하지 않는다.
- 현행 101개 자동 회귀 테스트는 모두 기준선으로 유지; 신규 모듈은 시험 케이스별 단위 테스트와 동일 HTML Revision E2E를 통과해야 한다.

[ADR-004 설계](../architecture/ADR-004-explainable-spatial-optimization.md) · [평가 계약 JSON](../contracts/optimization-evaluation-v1.json)
