# 최종 디렉터 검수 · 2026-12-02

[후속 리뷰 3 · 번호 통일 후 최신 도면과 검증](../consistency/README.md)

리뷰 2의 두 수정과 대상 기능 검증을 마쳤다. 최종 시각 승인은 디렉터 검토 대기다. 격리 프로젝트 ‘움직임을 증명하다’의 입력 Rev 3, GEN-04 후보 Rev 1을 사용했다. 세션 `01a236ac-533e-7cf3-bb29-81688a052427`.

## 산출물 작업 행

다섯 탭을 실제로 전환했다. 매번 버전 옆에 선택한 형식의 동작 하나가 나타났다. 기획서·발표자료·SVG·JSON 요청은 모두 200이었고 원본 리비전·원본 해시·후보 스냅샷·워크스페이스가 일치했다. JSON은 첨부 다운로드 응답이었다. DXF는 기존 CADCraft 버튼과 후보 검증 핸들러를 재사용한다. [기획서 선택](deliver.png) · [JSON 선택](deliver-json.png) · [DXF 선택](deliver-dxf.png) · [요청별 기록](checks.json)

## 지연된 글꼴과 SVG

프로젝트와 글꼴을 병렬로 요청하고, 둘의 결과가 나온 뒤 저장된 프로젝트를 화면에 복원한다. 첫 방문에서 글꼴 응답이 느리면 최초 도면도 그만큼 기다린다. 글꼴 요청이 실패하면 대체 서체로 진행한다. 실제 파일 요청을 차단한 검사에서도 프로젝트와 7개 존이 열렸다. [실패 경로 검사](fallback.json)

Edge의 캐시와 로컬 글꼴 소스를 끄고 WOFF2 요청을 1.8초 보류했다. 페이지 시작 후 응답 종료는 1,886ms, 존 이름의 첫 Canvas 측정은 2,560ms, 출입구의 첫 측정은 2,680ms였다. 존 측정 88회와 출입구 측정 8회 모두 글꼴 로딩 완료 후 실행됐다.

메인 도면에서 실제 SVG 텍스트 요소 두 개를 조회했다. ‘질문의 광장’은 Pretendard Variable Bold 6글리프, ‘입구’는 Regular 2글리프였고 모두 `isCustomFont=true`였다. 확대 후 선택한 OPS-STORE, 미적용 X 초안 22.951, viewBox 및 입력·후보 리비전이 유지됐다. [지연 로딩 후 도면](spatial-cold.png) · [측정값과 SVG 노드](checks.json)

## 독립 HTML 최종 확인

실제 탭의 작업 링크에서 받은 두 HTML은 이전 증거 파일과 바이트 단위로 같았다. 네트워크를 끈 뒤 각 파일을 열어 아래 네 렌더를 직접 확인했다.

| 독립 파일 | 첫 화면 | 본문 |
|---|---|---|
| [기획서 HTML](../proposal.html) | [제목·선택한 컨셉·미승인 표기](proposal-first.png) | [프로젝트 목적과 검증 범위](proposal-content.png) |
| [발표자료 HTML](../presentation.html) | [1/9 표지](presentation-first.png) | [다음 버튼으로 이동한 2/9 본문](presentation-content.png) |

## 변경과 검증 범위

제품 변경은 `workbench_ui.js`에 있다. 형식 전환에 맞춰 `scripts/workbench_e2e_cdp.mjs`와 `docs/design/product-ui-v2-exterior/runtime/tools/func.mjs`의 검사도 갱신했다. 브라우저 대상 검사, CADCraft 연동 pytest 5개, UI 문법 검사, 변경한 JS 3개 문법 검사, Git 공백 검사를 통과했다. 이번 검사에서 차단 결함은 발견되지 않았다.

브랜치는 `feat/product-ui-v1`, HEAD는 `319d0f845b0dc8882c2eeaac246278a0a2b2d1da`다. 운영 데이터 4개 해시를 다시 대조해 일치를 확인했다. 변경은 미커밋 상태다. [기준 해시](../integrity.json)

DXF는 버튼 연결과 자동 연동 검사까지 확인했다. 외부 CADCraft 앱 실행, 인쇄 및 전체 회귀 재실행은 이번 최종 검수 범위 밖이다.
