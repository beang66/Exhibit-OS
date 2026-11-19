---
kind: benchmark
date: 2026-11-19
case: P0-route-shortcuts
program: Exhibit OS v0.9.1
source_commit_before: 49d6c46
status: measured-synthetic
---
# BENCH-003 · 동선 경로망 우회 수정 전후 계측

사용자 Windows의 `C:\myproject\Exhibit-OS-Spatial-Studio`에서 합성 사례 4개
`compact_72, rectangle_120, lshape_216, irregular_420`의 각 3개 배치안을 비교하였다.
장애물·통로폭·입구/출구/존별 접근점과 기본 0.5m 격자 지오메트리는 동일하게 고정하였다.

| 사례 | 후보 | 수정 전 순서 이동거리 | 수정 후 | 차이 | 조건 |
| --- | --- | ---: | ---: | ---: | --- |
| 72㎡ | GEN-01~03 | 13.08/17.08/20.08m | 동일 | 0m | 원본 visitor_sequence |
| 120㎡ | GEN-01 | 18.08m | 18.08m | 0m | 실험용 존 ID 순서 |
| 120㎡ | GEN-02 | 39.08m | 37.08m | **−2.00m** | 실험용 존 ID 순서 |
| 120㎡ | GEN-03 | 39.08m | 39.08m | 0m | 실험용 존 ID 순서 |
| 216㎡ | GEN-01 | 39.08m | 39.08m | 0m | 실험용 존 ID 순서 |
| 216㎡ | GEN-02 | 67.08m | 65.08m | **−2.00m** | 실험용 존 ID 순서 |
| 216㎡ | GEN-03 | 66.08m | 66.08m | 0m | 실험용 존 ID 순서 |
| 420㎡ | GEN-01 | 41.08m | 41.08m | 0m | 실험용 존 ID 순서 |
| 420㎡ | GEN-02 | 109.08m | 99.08m | **−10.00m** | 실험용 존 ID 순서 |
| 420㎡ | GEN-03 | 93.08m | 91.08m | **−2.00m** | 실험용 존 ID 순서 |

계산 검증 스크립트(프로그램 결과를 변경하지 않음):
```powershell
cd C:\myproject\Exhibit-OS-Spatial-Studio
.\.venv\Scripts\python.exe -m output.p0_path_regret_probe
```

같은 grid 전 공간의 independent Dijkstra가 제시한 순서 이동거리와
수정 후 네 사례·12 후보 결과는 소수 둘째 자리 반올림 오차 범위(약 0.001m 차이)에서 일치했다.
이는 선택된 입구/존 접근점 및 해당 미터 격자에서만 성립한다.

**중요한 판정 경계:** 선택 입력에 visitor_sequence가 없을 때
우회 개선 경로를 임의의 스토리 순서에 맞춰 생성하지 않는다.
`NetworkX` 및 `OR-Tools` 패키지 미설치, 해당 라이브러리 상대 성능 실험은 실시하지 않았다.
안전·피난·접근성·실측 동선과 실제 관람객의 경험 평가는 범위 밖이다.

[ADR-006](../architecture/ADR-006-notion11-workbench-ux.md)
