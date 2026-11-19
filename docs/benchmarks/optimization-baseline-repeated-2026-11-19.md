---
kind: benchmark-result
stage: P0-repeated-and-adversarial
date: 2026-11-19
timezone: Asia/Seoul
status: measured-3-runs-per-case-not-optimizer-comparison
source_commit: c20cf16
repeat_report: workspace/benchmarks/P0-REPEATED-20261119-220456.json
---
# Exhibit OS · P0 반복 기준선·적대적 경로/기하 검증 #2

> **이 데이터는 2026-11-19 22:04:56 KST, 사용자 Windows AJB PC의 기존 v0.8.2 기반 generate_layouts 실측**이며, OR-Tools/NetworkX를 사용하거나 실무 배치를 승인한 결과가 아니다. 측정 중 검증기의 이격거리 오류를 발견하여 이후 코드를 보강했으므로 **아래 기준선은 수정 전 Git c20cf16의 결과**로 기록한다.

## 1. 동일 조건 3회 반복

각 사례 `count=3`, `resolution=0.5m`, 동일한 합성 현장과 명시된 목표/전시품/제약. 검증에 사용한 스크립트는 `scripts/benchmark_p0_repeated_v09.py`이고, 결과 원본의 `source_sha256`(수정 전 입력)과 `scenario_sha256`(비교용 방문 순서 포함)을 별도로 기록했다.

| 합성 사례 | 생성 시간(초) · 3회 실측 | 중앙값(초) | 관측 최댓값(초) | 매회 유효/구별 가능 대안 |
| --- | --- | ---: | ---: | --- |
| 72㎡ | 0.687 / 0.616 / 0.620 | **0.620** | 0.687 | **3/3** |
| 120㎡ | 1.208 / 1.338 / 1.374 | **1.338** | 1.374 | **3/3** |
| 216㎡ L자 | 2.116 / 2.134 / 2.107 | **2.116** | 2.134 | **3/3** |
| 420㎡ 비정형 | 4.485 / 4.712 / 4.475 | **4.485** | 4.712 | **3/3** |

**관람 순서:** 72㎡는 원본에 `Z1 → Z2 → Z3`이 이미 명시되어 있음. 나머지 120·216·420㎡는 원본에 관람 순서가 없어, **실험자가 독립 비교용으로 존 배열의 ID 순서를 명시한 가상 시나리오**를 입력 사본에 추가했다. 이 순서가 실제 BX 스토리·관람 행동을 나타낸다는 뜻이 아니며 원본 JSON은 수정하지 않았다.

- 각 사례 첫 번째 대안의 itinerary 길이: 72㎡ 13.08m / 120㎡ 18.08m / 216㎡ 39.08m / 420㎡ 41.08m. 수치는 해당 **가정된 시퀀스+기하학적 최단 경로**에만 해당하고 관람객 체류·몰입·기억률을 의미하지 않는다.
- 3회 반복은 중앙값/관측 최댓값만 기술. **p95 분포/장치 간 변동은 추정하지 않는다.**
- 현행 엔진은 이미 4종 모든 사례에서 요청 3안/3안 유효하고 서로 다름. OR-Tools 도입의 합격 기준은 **3안 수량**이 아닌 **파레토 개선/새로운 비지배 해와 제약 충족**으로 설정해야 한다.
- 별도 실측 고객 현장 DXF, 실제 작업자 BX 평가, NetworkX·OR-Tools 상대 성능은 **미검증**.

## 2. P0 적대적 검증 — 실제로 찾아낸 결함

`tests/test_optimization_p0_adversarial.py`에서 다음 경계 조건을 검증했다.

1. 기존 Dijkstra의 관람 이동거리와 **독립적인 Bellman-Ford 구현**의 같은 그래프상 경로 거리 일치(기하 보고 소수 2자리 반올림 오차 범위).
2. 입구 그래프 간선 제거 시 `PATH_DISCONNECTED` 및 `ZONE_PATH_DISCONNECTED` hard 오류, 관람 경로 `unavailable` 처리.
3. 합성 72㎡ 출입구를 고정 장애물로 차단하면 배치 실패, 입력 JSON 해시 불변 확인.
4. 전시품의 **서비스 이격 버퍼가 할당 존 밖으로 나갈 때** 기존 `SERVICE_CLEARANCE`가 경고인데도 `validate()['valid'] == True`인 허점을 재현. **기획계약 HC-COLLISION의 필수 조건 위반**으로 분류해 `engine.validate`에서 hard error로 승격.
5. 서로 다른 두 전시품의 요구 서비스 이격 버퍼가 겹치는 경우 `ASSET_SERVICE_CLEARANCE` hard error.
6. 고정 장애물이 전시품 본체는 침범하지 않지만 필수 서비스 이격 버퍼를 침범하면 `OBSTACLE_SERVICE_CLEARANCE` hard error.
7. 사용자가 관람 순서를 입력하지 않은 경우 `itinerary_length_m`는 0으로 채우지 않고 `not_evaluated` 유지.

**남은 미해결 판단:** 서비스 공간이 일반 관람 통로를 겸할 수 있는지, 장비가 가동되는 동안 접근 통로를 반드시 분리해야 하는지는 장비·운영 규칙에 따라 상이하다. 현재는 장비의 존 경계·고정 장애물·타 전시품 버퍼 충돌만 hard error 처리; 법규 적합성/운영 승인 아님.

## 3. NetworkX / OR-Tools 도입 판단

- NetworkX 설치 **보류**: 현 그래프에 대한 독립 Bellman-Ford 교차검증은 통과. 그래프 전체 생성 품질과 복잡한 가중/우회 사례에 대한 광범위한 parity 검증은 추가 필요. 독립 구현이 통과했다고 NetworkX와 실제 shadow parity 검증을 완료한 것은 아님.
- OR-Tools 설치 **보류**: 현재 3개 후보 모두 유효하고 다양성이 확보된 상태라, 파레토 비교의 개선 목표 및 CP-SAT의 실제 유효 좌표 후보 집합/위반 재검증을 준비한 뒤 소형 PoC로 실행할 것.
- 제품 UI/UX: 이 단계에서는 **IA·의사결정 흐름·검증 상태 표시**만 확정. 엔진 대안 비교/기획 크리틱 E2E 및 실제 기획자 UT 이후 **시각 디자인 시스템과 인터랙션**을 정교화할 것. 즉, 기능 완료 후에 UX를 몰아서 시작하지 않는다.

## 4. 다음 P0/P1 게이트

1. 서비스/조닝/동선 hard-validation 전체 회귀 테스트와 사용자 브라우저 동작 확인.
2. `route_network_length_m` vs `itinerary_length_m`을 UI에서 명확히 분리, 각 결과값 출처·규칙·미평가 상태 표기.
3. 독립 그래프 조건이 복잡해질 때만 NetworkX shadow 구현·설치 정당화(기능 또는 유지보수 이득 재현).
4. 파레토 후보 비교의 **서로 다른 실제 장단점**이 나타나고 같은 입력 조건이 보장되면 OR-Tools discrete placement PoC 진행.
5. 실제 BX 기획자 및 허가된 CAD 파일/현장 검증은 이 최적화 작업과 별도 필수 게이트.

[ADR-004](../architecture/ADR-004-explainable-spatial-optimization.md) · [평가 계약](../contracts/optimization-evaluation-v1.json) · [BENCH-001](optimization-benchmark-v1.md)
