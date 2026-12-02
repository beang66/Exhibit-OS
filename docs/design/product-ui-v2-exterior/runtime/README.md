# EXO-EXT-D3 · 실제 런타임 증거 (신규 시안 아님)

디자인 제안 `../README.md`(D0–D2, 하이브리드 C, BLACK/GRAY/BEIGE 잠금)를 `/general` 실제 앱에 구현한 결과다. **사용자 시각 승인·Master 인수·운영 배포가 아니다.**

- `before/`, `after/` — 동일한 격리 QA 데이터(CES 파일럿 7존·전시품 10·후보 3, Rev 4)로 HEAD(8ed23f9)와 작업본을 1440×900 / 390×844에서 6화면씩 캡처. `after/full/`은 전체 페이지.
- `after/func-results.json`(36/36), `mobile-results.json`(9/9), `palette.json`, `resp/resp.json`(10개 폭×6화면), `probe.json`(치수 실측).
- `tools/` — 위 검사 스크립트. 격리 서버(`serve_any.py <코드> <저장소 복사본> <포트>`)와 시드(`seed_qa.py`) 후 `run_func.py`로 실행. 실제 `workspace/`는 건드리지 않는다.

## 이번 단계의 결과
- 헤더 56px(내비·상태·자료 메뉴), 상태줄 36px, ≤1100px 52px 헤더 + 64px 하단 내비. 공간 = 레이어 | 캔버스 | 컨텍스트 인스펙터.
- 데스크톱 결함 수정(Master 지적): 컨셉 = 선택 컨셉·대안 2개가 첫 화면, 브리프·근거는 우측 요약 열 / 공간 = 레이어명 2줄 줄바꿈+전체 title, 단일 도구줄 / 산출물 = contain 썸네일(ID 라벨), 어두운 표지 대비 수정, 미리보기가 제목 바로 아래 / 브리프 = 입력창 통일 / 검토 = 구분선 중심 행·밑줄 활성 탭 / 헤더·상태줄 중복 ID·Rev·CTA 정리.

## 한계 (정직한 기록)
- 이 작업 세션은 이미지를 볼 수 없다. 화면은 DOM 실측·접근성·픽셀 통계로만 확인했고 **시각 판단은 Master/Designer(D4)의 직접 열람이 필요**하다.
- `scripts/workbench_e2e_cdp.mjs` 전체 흐름은 HEAD에서도 이 격리 환경에서 `Brief save must offer first generation`으로 중단되어 끝까지 재현하지 못했다(제 변경 이전부터). 기하 단언(PROJECT_FIDELITY)만 새 계약으로 고쳐 `EXO_QA_FIDELITY_ONLY=1`로 통과를 확인했다. 나머지 `approvedLayout` 단언은 `tools/func.mjs`가 같은 내용을 검증한다.
- 산출물 HTML·렌더 팔레트(청록/남색), data.json의 Rev1 잔재, 320px 미만·200% 확대 실사용·보조기술·실기기 터치는 범위 밖/미검증.
