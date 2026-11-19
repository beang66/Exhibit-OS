---
type: adr
id: ADR-005
status: implemented-p0
date: 2026-11-19
project: Exhibit OS
related: docs/architecture/ADR-004-explainable-spatial-optimization.md
---
# ADR-005 · A/B/C 배치안 비교 UX·평가 계약 v0.9 P0

## 결론

사용자 기획 판단에 필요한 화면은 **후보 생성 → 같은 입력을 가진 대안 비교 → 결정 근거 확인 → 사람 승인 후 Revision 반영** 흐름이다. 기존 v0.8.2 배치 생성과 CADCraft 복사본 열기를 보존하면서, 새 **read-only 비교 API + 후보 비교 테이블**을 구현했다. 복잡한 새 UI 프레임워크나 외부 solver는 불필요하다.

## 실제 구현

- `candidate_comparison.py`: 기존 `collect_metrics()` 및 `engine.validate()`를 재사용. 각 대안에 `source_revision`·`source_sha256`·객체 ID·각 metric의 단위/상태를 부착한다.
- `GET /api/general/compare`: 입력 조건의 스냅샷과 생성 캐시를 조회. 신규 후보를 생성하거나 프로젝트를 수정하지 않음. 후보 없음 404, 현재 프로젝트 Revision 변경 409.
- `experience_review.evaluate_itinerary()`: 실제 지나간 그래프 경로의 **route_edge_ids** 및 **repeated_edge_ids** 반환. 그래프 예제에 ID가 없으면 임의의 가짜 ID를 만들어내지 않음.
- `general_studio.html`: A/B/C 기준표(이동거리·반복 이동·동선망 총길이·면적 편차·최소 존 여유·기하 오류/파레토 상태), 각 항목의 단위, 클릭으로 확인하는 근거 ID, 비평가 범위 안내. 입력이 바뀌면 옛 후보와 적용 링크를 지움.
- 기존 DXF·브리프·BX 사람 평가·HTML/CSV 아닌 HTML 산출·프로젝트 Revision은 변경하지 않음.

## 비교 계약 및 해석

- 한 세션의 모든 후보는 **동일한 원본 program JSON**을 사용. 단일 후보에서 선택한 컨셉의 스토리 순서와 **비교용 공통 방문 시퀀스**를 분리한다.
- 원본 입력에 `visitor_sequence`가 있으면 전 후보의 기하학적 이동 거리·반복 구간을 그 시퀀스로 **다시 계산**한다. 특정 컨셉 선택 뒤에도 비교 수치가 흔들리지 않음.
- `visitor_sequence`가 없다면 이동/반복 경로는 `not_evaluated` 및 `null`, **파레토 판정도 보류**. 자동으로 존 배열 순서를 방문 시퀀스로 해석하지 않음.
- **파레토 목적 (낮을수록 좋음):** `itinerary_length_m` (m), `repeated_segment_length_m` (m), `zone_target_abs_deviation_m2` (㎡).
- **ε 허용차:** 0.1m / 0.1m / 0.1㎡. A가 B를 ε-지배하려면 모든 지표가 B+ε 이하이고 한 지표 이상이 B-ε보다 작아야 함. **모든 objective가 계산됐고 기하 검증에 통과한 후보만** 판단.
- 다른 metric은 추가 정보일 뿐, 평균 점수나 미학적 순위에 포함하지 않음. 파레토 비지배 = 완성도 보증/실제 BX 경험 최적이 아님.
- 비교표의 **기하 통과**는 현재 코드에 구현된 기하 검증만 뜻함. 기획/피난/법규/시야/실측/권리 검증까지 통과했다는 뜻이 아님.
- `solver_status=NOT_RUN`으로 표기. **OR-Tools 최적화 모델이 아니라 기존 배치안의 비교 화면**이다.

## 검증·오류·보호

- 신설: `tests/test_candidate_comparison_v09.py` — 공통 시퀀스·해시/Revision·단위/근거 ID·파레토 지배·미평가·API stale 차단·원본 불변과 경로 trace 검증.
- 레거시 간단 그래프가 edge ID를 생략하는 사례가 있어 하위호환 보호: trace ID 없으면 누락 표시, 경로 계산은 정상 동작.
- **P0 기준선 측정 결과 별도:** 72/120/216/420㎡ 합성 사례 각 3회, 3/3 유효 후보. 참고: `docs/benchmarks/optimization-baseline-repeated-2026-11-19.md`. 이는 구현의 성능을 넘어선 OR-Tools 우월성 증거가 아니다.
- 테스트·실제 API·UI 검증 완료 범위를 실행 기록에서 확인할 것. 기획자가 화면을 직접 눌러 본 사용성 테스트는 별도 게이트.

## 다음 단계 UI/UX 결정

1. **현재:** 사용자 구조/상태/용어와 A/B/C 수치·근거·승인 상태 UX를 우선 검증한다. 컴포넌트 스킨·테마 전체 교체 금지.
2. **차기 P1:** 그래프망 생성/단절 오류와 NetworkX 필요성 증명, 그다음 OR-Tools 이산 위치 조합 PoC에서 baseline과 신규 후보의 파레토 기여를 동일 계약으로 재평가. 충분한 증거 없으면 새 라이브러리 채택 보류.
3. **핵심 E2E 완료 후:** 실제 전시 BX 기획자 2명 이상이 A/B/C 비교 화면에서 판단·수정하는 UT. 이때 정보 구조·오류·상태 인지 실패를 먼저 수정.
4. **그 후:** 공통 디자인 시스템, 키보드/반응형, 고품질 SVG/공간 시각화, 시각 디자인 디테일 정교화.

## 제한 사항

아직 NetworkX/OR-Tools 미도입, 법규/접근성/피난/실제 방문자 효과 검증 전. 화면은 기존 데스크톱 브라우저 중심이며 수동 GUI 클릭·실제 기획자 테스트는 필요. CADCraft 원본을 수정하지 않았다.
