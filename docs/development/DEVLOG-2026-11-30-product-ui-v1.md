# DEVLOG · EXO-UX-02 · Product UI v1

- 카드 `t_c57e13b5` · Exhibit OS Spatial Studio · `feat/product-ui-v1` · 인수 커밋 `b35bafe`.
- 구현·검증 모델: `openai-codex/gpt-6.2-sol` (Development 프로필, 카드 override). 독립 Designer 판정과 실무 BX 사용성 검증은 이 로그의 범위가 아니다.

## 변경

- `general_studio.html`, `workbench_ui.js/.css`, `workbench_refinement.js`: 6개 독립 작업 화면, 공통 다음 행동/단계와 반응형 내비, 프로젝트 표지, 문서형 브리프, 컨셉/근거 보드, 공간 도면과 필요할 때만 열리는 설정·속성, 검토 목록/사람 평가, 버전별 산출물 미리보기. 기존 토큰·벡터 렌더러·피드백 재사용. 엔진·모델·CAD 검수 계약과 기존 API는 유지했다.
- `app.py`: 읽기 전용 `/general/output/…` UI 경로만 추가. 입력 Revision·공간 프로그램 SHA-256·후보 JSON SHA-256이 모두 같은 스냅샷일 때만 HTML/SVG/JSON을 렌더한다. 같은 후보 번호와 같은 숫자 Revision에서 컨셉만 달라져도 오래된 링크는 409를 반환한다. 기존 API/CDP의 의미를 유지한 채 옛 패널과 중복 컨셉 셀렉터만 새 경로로 갱신했다.
- [설계 차이·기능 매핑·실렌더 25장](../design/product-ui-v1/05-implementation-diff.md) — 기본 18장(6화면 × 3폭), 상태·추가 폭 7장. PNG 크기와 차원을 파일에서 확인했다.

## 실제 실행 증거

| 검사 | 결과 |
|---|---|
| 기준선 `.venv/Scripts/python.exe -m pytest -q` | 123 통과, 기존 Starlette `httpx` 폐기 예정 경고 1건. 51.88초(pytest), 셸 실경과 53.228초. |
| 최종 전체 pytest | **124 통과**, 같은 경고 1건. 45.50초(pytest), 셸 실경과 46.259초. 같은 숫자 Revision에 후보 콘텐츠가 바뀐 경우 이전 URL을 막는 계약 검사 1건 추가. |
| `python scripts/check_ui_syntax.py` 및 `node --check` | `/general` 스크립트 4, 기존 Studio 1과 수정한 외부 JS/CDP 스크립트 구문 통과. `git diff --check` 통과. |
| `scripts/workbench_e2e_cdp.mjs` | **PASS**, 13.477초. 브리프 거부/수정/확인→72㎡ 3안 생성→컨셉 3안 중 선택→SVG 줌/맞춤/축척·비교→전시품 거부·좌표 이동 Rev 1→2·Undo Rev 1 (정확한 좌표 복원)→출처/BX 각각 1건 기록→후보 HTML 2종·SVG·JSON 4/4 HTTP 200, 입력/후보 Revision 및 후보 SHA-256 일치. 다른 입력에서 재사용된 후보 ID의 이전 출력 409, 지연 응답 폐기, 권한 없음, reduced-motion, 390px 실제 좌표 클릭 및 저장 위치 확인. JS 예외 0. |
| 추가 예시 / 원본 대조 | `lshape_216` 216㎡·존 6개 라벨. `/api/example.dxf` 200·36,622바이트; 만료 검수 토큰에서 409 및 미변경, 재추출 후 **입력 JSON에만** 미승인 상태로 한 번 반영. QA 전후 `/api/model` 모델 동일. 원본 예시 DXF SHA-256은 인수 커밋과 현재 `57513dace48b2ab6819d0db030497eb9aad9de949058c182b0f8d60da630f2a8`로 동일. |
| `scripts/workbench_p1_reqa_cdp.mjs` | **PASS**, 5.945초. 1440/1280/1024/960/390 헤더와 마지막 탭, 문서 가로 넘침 0, 390 고정 내비 위에 브리프 저장, 키보드 End·오류 JSON 처리. 예외 0. |

격리 QA: 로컬 `127.0.0.1:18766/general`, Chrome CDP `127.0.0.1:19222`. 스크립트 `EXO_STUDIO_URL`, `EXO_CDP_URL`, `EXO_QA_OUTPUT`으로 재현할 수 있다. 실측 근거는 합성 예시로만 사용했다. 1440 공간 SVG 작업 영역 1127.66×504 CSS px, 1m 막대 47.25px로 SVG 환산과 일치. 390에서 상세 패널이 화면 밖으로 밀리는 결함은 실제 브라우저 좌표로 발견했다. 진입 애니메이션에서 `transform`을 제거했고 동일 경로 재검증·재캡처했다.

### 정정/재검증 기록

- 기준 제품에서 새 `tabpanel` 계약이 실제 Chrome에서 기대대로 실패(RED)한 뒤 구현 기록에서 통과했다. 전체 pytest 중간 2건은 `cadcraftOpen`/`conceptOptions`의 이전 정적 위치를 검사하던 것으로, 동일 바인딩/컨셉 선택 검사를 옮겨 2건을 재확인 후 전체를 통과했다.
- 브라우저 중간 실패: 규격 미달 DXF 토큰이 409 대신 FastAPI 422였고, CDP 동일 컨텍스트에서 QA `const p`가 중복 선언됐다. 토큰 길이를 그대로 유지한 만료 사례 및 지역 범위로 수정 후 두 CDP 스크립트를 같은 제품 코드에서 다시 통과했다.

## 시간·미검증

- KST 실행 이정표: 2026-12-01 02:06:07 시작/기준 조회, 02:08:04 기준선·RED 뒤 구현 시작 직전, 02:43:34 최종 브라우저 검증 완료 및 작업 트리 확인. 문서 정리·커밋·인계는 이후 별도. 순수 개발 시간은 구간별 활성 계측이 없어 **미계측**. 이정표 간 경과에는 문서 읽기/설계/편집/디버깅과 도구 실행·대기가 섞이므로 합산하지 않는다. 검증 자동 실행시간은 위 표에 따로 기록했고 의존성 설치·승인 대기는 개발 시간에 넣지 않았다(이 실행에서 신규 설치 없음).
- Aside에서 제품 접근성 트리 확인은 성공했으나 화면 이미지 결과는 시간 초과(두 시도). Chrome PNG를 렌더·저장하고 브라우저 좌표/동작을 검증했지만 워커는 이미지를 육안으로 보지 못했다. Designer 직접 렌더·8게이트 재검수 및 Master 인수 필요.
- 실무 BX 기획자 UT, 실제 고객 데이터/CAD, 실기기·보조기기 종합 검사, CADCraft 실제 GUI와 프로젝트 원본의 명시적 영속 반영은 실행하지 않았다. 단일 사용자 API의 쓰기 동작은 기존 계약이며 다중 탭 쓰기 원자성을 새로 보장하지 않는다. 원격 푸시·배포·데이터 삭제·원본 CAD 편집 없음.
