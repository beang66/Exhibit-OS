# Exhibit OS · v0.9.4 Claude P1 재검수 결함 개선

- 작업일: 2026-11-20 (Asia/Seoul)
- 범위: VQ-01 / VQ-02 / VQ-03 (P1 3건), P2는 범위 밖
- 대상: `C:\myproject\Exhibit-OS-Spatial-Studio`
- 검수 근거: [Notion Exhibit OS UX/IA](https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45)
- 상태: **Claude 독립 스크린샷 기반 P1 gate PASS**. Taskelier 전체 자동 최종 QA, 실제 BX 사용성, 제품 출시 승인은 아님.

## 실제 변경

| ID | 문제 | 코드 수정 | 완료 기준 |
| --- | --- | --- | --- |
| VQ-01 | 헤더가 선택된 예제 옵션의 텍스트를 출력하여 실제 로딩 JSON과 프로젝트 ID·면적 불일치 | `general_studio.html`에서 `#program` 실제 `project_id`와 `site.boundary` 다각형 shoelace 면적을 바인딩. 두 줄 ID/면적 컨텍스트, 390px에서 면적 상단 고정 가시화. 예제 로딩/JSON 입력 변경/Workbench 갱신 동기화, 잘못된 JSON은 오류 상태 표시 | 120㎡ 기본 예제(PJT-RECT) → 72㎡ 브리프(PJT-BRIEF-DEMO) → 배치안 3개 생성 이후에도 헤더·본문·Rev 일치 |
| VQ-02 | 390px 하단 고정 도크가 콘텐츠·저장 버튼을 가리고 보조 버튼 라벨이 0px로 숨겨짐 | `workbench_refinement.css` 모바일 `#toggleInput/#toggleInspector` 11px 표시·67px 최소 너비, 하단 safe-area / main·aside padding / scroll margin | 실제 모바일 CDP: 저장 버튼 bottom 629.94px vs dock top 774px, 보조 버튼 라벨 '데이터·속성' 확인, 가로 overflow 0 |
| VQ-03 | 마지막 Deliverables 탭 발견성·활성 상태 부족 | `workbench_ui.js`에서 활성 탭 nav 가로 자동 센터링 및 tablist 단계 수 aria 정보, Arrow/Home/End 키 탐색 지원. `general_studio.html` 모바일 '단계 n/6' 표시 | 모바일 390px 실제 탭 Rect 정상 노출, deliver 활성 true, nav scrollLeft 161px, '단계 6/6', End 키로 마지막 탭 진입 확인 |

## 실제 검증

- `node scripts/workbench_p1_reqa_cdp.mjs` · **4개 viewport 전부 PASS**: 1440×900, 1280×800, 960×768, 390×844; 두 예제 입력 및 생성 후 컨텍스트, mobile dock, tab discovery·키보드, JS 예외 0건, JSON 오류 상태.
- `node scripts/workbench_e2e_cdp.mjs` · **PASS**: 6개 탭, 브리프, 규칙 기반 컨셉 3안, 공간 3안 비교·벡터 썸네일, 전시품 선택/기하 제약/정상 좌표 이동·Undo, 모바일 생성, 산출물 링크 4개, 미처리 JS 오류 0.
- `.venv\Scripts\python.exe -m pytest -q` · **123 passed, 1 warning (StarletteDeprecationWarning), failed 0**. 56.04초.
- `.venv\Scripts\python.exe scripts\check_ui_syntax.py`, `node --check workbench_ui.js`, `node --check scripts/workbench_p1_reqa_cdp.mjs`, `git diff --check` 통과.
- 캡처 `workspace/qa-p1-*.png`: project·deliver 4개 뷰포트, 모바일 Brief 저장 버튼 스크롤, 120㎡ 초기 예제 1440·390, 72㎡ 배치 3안 생성 후 Project 1440·390.

## Claude 독립 재검수

1. 최초 독립 Read/Glob 기반 검수: 기존 4장 + 수정 후 8장 실제 PNG 열람, VQ-01/02/03 시각적 결함 모두 resolved로 평가. 다만 390px 면적 잘림과 120→72→3안 전환 증거 부재로 전체 판정 **conditional**.
2. 후속 보강: 프로젝트 헤더를 2줄로 변경하고 추가 120/72/3안 생성 후 이미지 제작.
3. 두 번째 Claude Read/Glob 기반 재검수: 새 PNG 5장 확인. **VQ-01 resolved**, 3개 P1을 종합해 **P1 gate pass**. 실제 동작·스크린리더·사용자 테스트 완료와 무관.
4. Taskelier 원시·UTF-8 보고서 (인코딩 손상 없음): `C:\myproject\Taskelier\orchestrator\projects\exhibit-os-design\evidence\p1-reqa-20261120\CLAUDE-P1-REQA.md` 및 `CLAUDE-P1-SUPPLEMENT.md`, `claude-p1-raw.json`과 `claude-p1-supplement-raw.json`. 2026-11-20 KST 기준 호출. 권한 Read·Glob만 부여. 이미지에는 가상 사례만 포함.
5. 한계: Claude는 스크린샷 기반 시각 QA만 시행. 개발자 Chrome CDP 수치는 보고된 것으로 검토했고 독립 재실행한 것은 아님.

## 남은 P2 및 위험

- 모바일 프로젝트 ID 말줄임, 탭 번호 체계와 진행 표시 중복, 빈 상태 Deliverables CTA, 44px 미만 모바일 보조 터치 타깃.
- Spatial 범례/타이틀 블록 발견성, Critique 인간 BX 검토 미실시 상태, Deliverables 각 링크의 후보/Revision 인지성 등 기존 P2 7건은 해결 범위 밖.
- Taskelier Docker 기반 전체 자동 QA는 Windows venv 경로/Git 컨테이너 실행환경 문제로 중단된 상태이며 **자동으로 DONE 표시 금지**.
- 실제 고객/현장 CAD 원본 및 소유자의 사전 미커밋 `AGENTS.md`, `workbench_refinement.js`는 건드리지 않음. GitHub 원격 푸시·배포 없음.
- 실기기 모바일 접근성, 스크린리더 및 최소 2명 BX 기획자 사용성 T1~T5, CAD/권리/안전 승인은 후속 게이트.

## 시간

- Taskelier P1 항목 실제 `claimed` 이벤트: **2026-11-20 18:48:45.952 KST**.
- 이 작업의 총 경과 시간에는 Claude 외부 모델 호출, 자동 pytest·CDP 대기, 로그 동기화가 포함된다. **순수 개발시간은 활성 계측기가 없어 미실측**이며 임의의 분 수를 기입하지 않는다.
- 자동 검사/모델 검수 소요 시간은 개발 활성시간으로 합산하지 않는다.
