# Exhibit OS · 개발 작업 기록 (KST)

이 문서는 Windows 소스 폴더의 지속적인 개발 작업일지이다. **모든 시각은 Asia/Seoul (UTC+09:00)** 기준이며, 메시지·도구 시각과 실제 집중 작업시간을 혼동하지 않는다. 시작·종료 시각을 충분히 계측하지 못하면 순수 작업시간을 `미측정`으로 남긴다. 세부 연구 및 승인 자료는 Notion/Obsidian에서 추적한다.

## 2026-11-19 19:51–19:59 KST · v0.9 설계 검증 및 P0 최초 기준선

| 구분 | 날짜·시간 (KST) | 근거·결과 |
| --- | --- | --- |
| 작업 시작 관측 | 2026-11-19 19:51:15+09:00 | 사용자 요청 이후 로컬 시각 조회 |
| 개발 PC 상태 확인 | 2026-11-19 19:51:25+09:00 | Windows 설치 폴더/계약 7 hard 규칙·10 metric·4 fixture 확인 |
| 기존 엔진 기준선 측정 | 2026-11-19 19:53:22–19:53:31+09:00 | 프로그램 실행 측정 8.6575초, 4개 합성 공간×3안, 전부 현행 Shapely 검사 통과 |
| 후속 계약 보정 | 2026-11-19 19:53 이후 | 기존 B0가 3/3 구별 가능한 후보이므로 단순 후보 개수 대신 통합 Pareto/ε-지배 개선으로 P1 게이트 보정 |
| 테스트 검증 | 2026-11-19 19:59:20+09:00까지 확인 | 전체 pytest **104 passed, 1 비차단 Starlette/httpx 경고**, 신규 계약/지표 3개 테스트 포함 |
| Obsidian 자산화 검증 | 2026-11-19 19:59:20+09:00까지 확인 | 기존 ADR-004·BENCH-001·평가 계약의 Git HEAD 버전과 비교 후, 수정 없는 거울 사본만 동기화. 별도 BENCH-002 실제 결과 추가 |

- **이번 단계의 재사용 가능한 산출물:** `docs/architecture/ADR-004-explainable-spatial-optimization.md`, `docs/contracts/optimization-evaluation-v1.json`, `docs/benchmarks/optimization-benchmark-v1.md`, `scripts/benchmark_baseline_v09.py`, `tests/test_optimization_contract_v09.py`, `docs/benchmarks/optimization-baseline-2026-11-19.md`.
- **기계가 남긴 실제 원시 측정 데이터:** `workspace/benchmarks/BASELINE-20261119-195322.json` (Git 제외/로컬 저장; 각 입력 SHA256과 후보별 metric 값).
- **후보 생성 결과:** 72㎡ 0.6575초, 120㎡ 1.0598초, 216㎡ 2.0401초, 420㎡ 4.8723초(단일 반복; p95 아님). 12개 기하 검증 유효안; 실제 전문기획·법규 승인 의미 아님.
- **미평가:** 120/216/420㎡ 예제의 관람 순서 미입력으로 itinerary 지표는 `not_evaluated/null`; NetworkX/OR-Tools 미설치, 실무 CAD·인간 BX 전문가 2인 독립 검토 미실시.
- **실제 개발 투입시간:** 미측정. 위 시작/종료는 사용자와 도구가 관측한 활동 시점이지 집중 코딩 시간은 아님.
- **향후 기록 규칙:** `start_at_kst`/`end_at_kst`, `work_type`, `git_sha`, `tests`, `input_hash`, `observed_time_s`(실측만), `limitations`, `notion_url`을 남기고, 사용자가 승인하지 않은 코드·고객 자료를 외부 Git으로 전송하지 않는다.

관련: [Notion 09 벤치마크](https://app.notion.com/p/41d95143816a8191a332f6872de21af1) · [Notion 10 v0.9 설계·계약](https://app.notion.com/p/41d95143816a8195a357c7f474431172)
