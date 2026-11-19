---
kind: benchmark-result
stage: P0-baseline
date: 2026-11-19
timezone: Asia/Seoul
status: measured-preliminary-single-run
method: baseline_v082
code_commit_at_measurement: b3477a9
contract: docs/contracts/optimization-evaluation-v1.json
report_json: workspace/benchmarks/BASELINE-20261119-195322.json
---
# Exhibit OS · 공간 배치 P0 기준선 측정 #1

- **기록 기준:** 2026-11-19 19:53:22–19:53:31 KST (측정 스크립트 시작·종료 시각; 스크립트 총 측정 시간 **8.6575초**).
- **측정 장치:** Windows 사용자 PC AJB, 기존 v0.8.2 코드 커밋 `b3477a9`, 기존 `generate_layouts(program,count=3)`.
- **측정 대상:** 사용자가 허가한 실측 파일이 아닌 기존 내장 합성 72/120/216/420㎡ 4개 JSON fixture. 각 사례 1회(요청 후보 3). 결과 원본은 Git 추적에서 제외된 `workspace/benchmarks/BASELINE-20261119-195322.json`에 각 프로그램의 SHA-256과 후보별 10개 metric status를 포함하여 보존.
- **입력 원본 수정 없음**, CADCraft/NetworkX/OR-Tools 실행 없음, 실측·법정 피난 검증 없음. 전시 기획 의도를 사람이 승인한 사례도 아님.

| 사례 | 생성 유효안 | 구별 가능한 안 | 실행 시간(초) | 방문 순서 지표 |
| --- | ---: | ---: | ---: | --- |
| 72㎡ compact | 3/3 | 3 | 0.6575 | 입력된 `Z1→Z2→Z3` 기준 순회 13.08 / 17.08 / 20.08m |
| 120㎡ rectangle | 3/3 | 3 | 1.0598 | **명시적 방문 순서 없음: not_evaluated** |
| 216㎡ L-shape | 3/3 | 3 | 2.0401 | **명시적 방문 순서 없음: not_evaluated** |
| 420㎡ irregular | 3/3 | 3 | 4.8723 | **명시적 방문 순서 없음: not_evaluated** |

- **결과:** 총 12개 후보가 현행 Shapely `engine.validate`에서 기하 hard-fail 없이 생성되었고, 존 경계/전시품 차이에 대한 사전 정의된 다양성 기준으로 각 사례가 3개 다른 대안을 가졌다. 이는 BX 품질·실측 적합성·최적해 증명이 아니다.
- **다른 이동거리 지표:** 72㎡ 3안의 동선 네트워크 총길이(`route_network_length_m`)는 약 12.0811 / 12.0811 / 11.0811m. 위의 관람 순서별 `itinerary_length_m` 13.08 / 17.08 / 20.08m와 **서로 다른 분모/정의**임.
- **해석 한계:** 1회 실행으로는 p95·분산을 추정할 수 없다. NetworkX를 기존 Dijkstra와 교차 비교하지 않았고, OR-Tools의 품질·속도 개선 여부도 말할 수 없다. 현재 4개 중 3개에는 관람 순서가 없으므로, **상호 비교 가능한 스토리 순서 시나리오**를 명시한 별도 버전을 먼저 작성해야 한다.
- **합격 게이트 보정:** 기존 B0가 이미 각 사례에서 서로 다른 3/3 후보를 채웠으므로, OR-Tools가 요청당 3안을 만드는 조건하에서 **단순 후보 개수 증가를 성능 목표로 삼는 것은 불가능/무의미**하다. P1은 B0+P1 합집합의 파레토 개선 또는 기존 후보에 대한 ε-지배, 해석 가능한 트레이드오프, 무효해 0, 실행 비용을 종합 평가하도록 계약을 보정했다.

## 다음 실행 순서

1. 실패 fixture(끊어진 그래프·막힌 출입구·도착 불가능 존·전시품 clearance) 구축.
2. 모든 사례에 **명시적** 관람 순서를 적용한 사용자 또는 실험 설계자가 지정한 시나리오 JSON 복사본 생성. 자동 존 배열 순서 추론 금지.
3. P0 기존 경로 알고리즘과 NetworkX shadow 비교; 현재 코드에 없는 결함 또는 유지보수 비용 개선이 입증되면 도입.
4. P1 OR-Tools 이산 후보 PoC는 위 게이트를 통과한 후 진행. 현행 엔진을 대체하거나 CAD 원본에 자동 반영하지 않음.
