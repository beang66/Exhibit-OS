# Exhibit OS

> **브랜드의 메시지를, 검토 가능한 공간으로.**

전시·브랜드 경험(BX) 기획자의 브리프를 공간 조닝, 관람 동선, 전시품 배치, 기획 산출물로 연결하는 로컬 공간 기획 워크벤치입니다. 기획 의도와 기하학적 제약을 하나의 데이터 모델에서 비교하고, 사람이 근거를 검토하여 대안을 선택하도록 설계했습니다.

[실행 방법](#quickstart) · [시스템 설계](DESIGN.md) · [개발 이력](CHANGELOG.md)

[![Quick start](https://img.shields.io/badge/Quick_start-171717?style=for-the-badge)](#quickstart)
[![Architecture](https://img.shields.io/badge/Architecture-555555?style=for-the-badge)](#architecture)
[![Verification](https://img.shields.io/badge/Verification-555555?style=for-the-badge)](../../actions)

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square)
![Shapely](https://img.shields.io/badge/Shapely-geometry-555555?style=flat-square)
![ezdxf](https://img.shields.io/badge/ezdxf-CAD-555555?style=flat-square)
![SVG](https://img.shields.io/badge/SVG-vector-555555?style=flat-square)

<div align="center"><img src="docs/screenshots/spatial.png" width="95%" alt="Exhibit OS Spatial Studio — 공간 조닝, 관람 동선, 전시품 좌표 Inspector"></div>

**최신 개발 화면:** [제품 UI 개발 브랜치](https://github.com/beang66/Exhibit-OS/tree/9e9c1339d786ff7881142aee0cd2d5b86c2ccbc1) · 가상 CES 2027 기획 사례(1,200㎡ · 7개 존 · 10개 전시품). 현대자동차의 공식 전시 또는 승인된 실측·시공안이 아닙니다. 아래 화면은 개발 브랜치의 실행 화면이며 기본 브랜치의 실행 코드와 구분됩니다.

**🗓️ 작업 기간:** 2026.11.19–11.20 (저장소 개발 이력 기준) · **👤 담당 역할:** 안정빈 — 제품 기획, 전시·BX 공간 요구사항 정의, UX 설계, 구현 방향 결정 및 품질 검수 / Codex·Claude 협업 구현 및 QA

<a id="highlights"></a>

### 🏆 핵심 성과

| 123개 | 12회 | 10m | 4종 |
| :---: | :---: | :---: | :---: |
| 자동 회귀·계약 테스트 통과 | 72·120·216·420㎡ 공간 반복 검증 | 가상 420㎡ 사례의 개념 관람 경로 단축 | 데스크톱부터 모바일까지 화면 해상도 검증 |

[테스트·벤치마크 근거](#verification) · [GitHub Actions 검증 통과](../../actions/runs/46830906911)

<a id="fullstack"></a>

### 🧱 풀스택 구성

| 계층 | 기술 | 구현 범위 |
| --- | --- | --- |
| Frontend | HTML · CSS · JavaScript · SVG | 6개 기획 화면, 벡터 캔버스, 속성 편집·비교 |
| Backend | Python · FastAPI · Uvicorn | 공간 생성·검증·수정, 산출물 API |
| 공간·CAD | Shapely · ezdxf · CADCraft(선택) | 기하 연산, 제약 검사, DXF 추출·검토 |
| 데이터 | JSON · JSON Schema | 공간 모델, 후보, Revision 및 검토 이력 |
| AI | 규칙 기반 엔진 · OpenAI Responses API(선택) | 범용 컨셉 생성, 기존 CASE-001 AI 제안·크리틱 |
| 실행·검증 | 로컬 웹 서버 · pytest · Chrome CDP · GitHub Actions | 로컬 실행, 회귀 및 브라우저 검증 |

<a id="features"></a>

### ✨ 핵심 기능

| 브랜드 경험 기획 | 공간 배치 | 비교·검토 | 산출물 |
| --- | --- | --- | --- |
| 목표와 경험의 구조화 | 기하 데이터 기반 설계 | 근거 기반 대안 선택 | 동일 Revision의 결과물 |
| 브리프·레퍼런스<br>규칙 기반 컨셉 3안<br>스토리·관람 순서 | DXF 입력<br>조닝·전시품 배치<br>최대 4개 배치 대안 | A/B/C 비교<br>공간 제약 검사<br>사람의 BX 평가 | HTML 기획서<br>HTML 슬라이드<br>SVG·JSON |

<a id="contents"></a>

## 📑 목차

[핵심 성과](#highlights) · [풀스택 구성](#fullstack) · [핵심 기능](#features)

1. [개요](#overview)
2. [기획 배경](#problem)
3. [기술 스택과 배포 구조](#architecture)
4. [주요 화면](#screens)
5. [핵심 처리 흐름](#workflow)
6. [해석 원칙](#interpretation)
7. [기술적 의사결정](#decisions)
8. [프로젝트 구조와 데이터 모델](#structure)
9. [실행 방법](#quickstart)
10. [검증 결과](#verification)
11. [회고와 향후 계획](#retrospective)
12. [라이선스](#license)

<a id="overview"></a>

## 📋 1. 개요

| 구분 | 내용 |
| --- | --- |
| 목표 | 전시 기획 의도를 공간 조건 및 검증 가능한 대안과 연결 |
| 대상 | 전시 기획자, BX 기획자, 공간 디자이너, 프로젝트 검토 담당자 |
| 설계 원칙 | Geometry as source of truth · Evidence before approval · Human-in-the-loop |
| 역할 | 안정빈: 제품 기획, 공간·BX 도메인 정의, UX 설계 및 검수 / AI 에이전트 협업 구현·QA |
| 작업 기간 | 2026.11.19–11.20 (저장소 개발 이력 기준) · [CHANGELOG](CHANGELOG.md) · [개발 로그](docs/development/) |
| 실행 환경 | Python 기반 단일 사용자 로컬 웹앱, Windows / macOS / Linux |
| 제품 범위 | 전시 개념 기획 및 대안 검토. CAD 저작 도구, BIM, ERP 또는 시공 승인 시스템을 대체하지 않음 |

<a id="problem"></a>

## 🎯 2. 기획 배경

전시 기획에서는 브랜드 전략이 문서에, 공간 조건이 CAD에, 시각 자료가 별도 파일에 흩어지기 쉽습니다. 컨셉이 바뀌면 조닝과 관람 순서, 전시품 위치, 제안서까지 함께 검토해야 하지만 그 관계를 추적하는 작업은 대부분 기획자의 몫입니다.

| 문제 | 왜 문제인가 | 해결 |
| --- | --- | --- |
| 브랜드 메시지와 공간 구성의 분리 | 공간 변경이 관람 경험에 어떤 영향을 주는지 설명하기 어려움 | 브리프·존 메시지·컨셉·관람 순서를 연결 |
| 대안 비교 기준 불일치 | 다른 방문 순서나 입력을 비교하면 수치의 의미가 달라짐 | 동일 입력과 방문 순서 기준의 비교 계약 |
| 제약 조건을 늦게 발견 | 배치가 그럴듯해도 장애물·이격·동선 충돌이 발생할 수 있음 | 서버 기하 검증과 오류 사유 반환 |
| 수정 후 자료 불일치 | 오래된 기획서 또는 검토 기록이 최신 대안의 근거처럼 사용될 수 있음 | Revision에 묶인 검토·산출물과 명시적 반영 |
| 자동 생성과 전문가 판단의 혼동 | 수치나 AI 응답만으로 브랜드 경험·권리·안전을 판단할 위험 | 규칙/AI/사람의 판단과 검토 상태 분리 |

```mermaid
flowchart LR
    A["브리프 · 도면"] --> B["컨셉 · 경험 순서"]
    B --> C["조닝 · 전시품 · 동선"]
    C --> D["대안 비교 · 검증"]
    D --> E{"기획자 선택"}
    E -->|수정| B
    E -->|반영| F["Revision · 기획서 · 슬라이드"]
```

<a id="architecture"></a>

## 🏗️ 3. 기술 스택과 배포 구조

| 계층 | 기술 | 역할 |
| --- | --- | --- |
| Frontend | HTML · CSS · JavaScript | 6개 작업 영역, 벡터 캔버스, Inspector, 비교 UI |
| Backend | Python · FastAPI · Uvicorn | 공간 생성, 편집, 검증, 산출물 API |
| Geometry | Shapely | 폴리곤 연산, 충돌·이격·면적 검사 |
| CAD | ezdxf · 선택적 CADCraft | 지정 레이어 DXF 추출, 별도 검토용 DXF 생성 |
| Data | JSON · JSON Schema | 공간·제약·검토 기록과 Revision 관리 |
| AI | OpenAI Responses API · 규칙 기반 템플릿 | 기존 CASE-001의 선택적 AI 컨셉/크리틱, 오프라인 기획 |
| QA | pytest · Chrome CDP · GitHub Actions | 회귀·계약·브라우저 검증 |
| 실행 | 로컬 Uvicorn | `127.0.0.1:8765/general` 워크벤치 |

```mermaid
flowchart TB
    subgraph UI["Client"]
        W["Workbench /general"]
        S["2D SVG Canvas · Inspector"]
        W <--> S
    end
    subgraph Server["FastAPI"]
        A["app.py"]
        G["general_layout · engine"]
        C["candidate_comparison · experience_review"]
        R["planning_evidence · review_workflow"]
        H["html_export"]
        A --> G --> C
        A --> R
        A --> H
    end
    subgraph Storage["Local data"]
        J["JSON model · schema · Revision"]
        D["DXF input / separate preview"]
        O["HTML · SVG · JSON"]
    end
    W <--> A
    G <--> J
    R <--> J
    D --> G
    H --> O
    A -. "사용자 명시 호출" .-> X["OpenAI API · 기존 CASE-001"]
    G -. "검토용 복사본" .-> Y["CADCraft"]
```

주요 진입점: `/general`(범용 설계), `/`(기존 CASE-001), `/api/docs`(API 명세), `/api/general/compare`(동일 입력 대안 비교).

<a id="screens"></a>

## 🖼️ 4. 주요 화면

### 📁 Project — 프로젝트 개요

<img src="docs/screenshots/project.png" width="95%" alt="프로젝트 개요와 Revision">

입력된 프로젝트 ID와 면적, 존 수, 생성 대안 및 원본 Revision을 확인하고 작업 영역으로 진입합니다. 프로젝트 반영 여부와 전문가 승인 여부를 구분합니다.

### 📝 Brief — 브랜드 브리프

<img src="docs/screenshots/brief.png" width="95%" alt="브랜드 브리프 입력">

브랜드, 목표, 관람객, 공간·운영 조건을 구조화합니다. 레퍼런스의 출처 및 관찰 내용을 관련 존과 연결해 이후 판단의 근거로 사용할 수 있습니다.

### 💡 Concept — 컨셉 비교

<img src="docs/screenshots/concept.png" width="95%" alt="컨셉 대안 비교">

범용 브리프와 존 ID를 바탕으로 컨셉을 검토합니다. 컨셉 선택에 따라 경험 시퀀스와 장면 순서가 갱신되며, 개발 UI에서는 현재 후보 도면과 존별 관람 흐름을 함께 확인합니다.

### 📐 Spatial — 공간 설계

<img src="docs/screenshots/spatial.png" width="95%" alt="공간 조닝, 동선 및 전시품 편집">

2D 벡터 캔버스에서 존, 장애물, 입출구, 전시품과 경로를 검토합니다. 전시품을 선택해 X/Y 좌표를 편집하고 기하 검증을 거쳐 수정하거나 Undo할 수 있습니다.

<img src="docs/screenshots/spatial-selected.png" width="95%" alt="전시품 선택 및 객체 속성 Inspector">

<img src="docs/screenshots/comparison.png" width="95%" alt="배치 대안 A/B/C 비교">

동일 입력으로 생성한 대안의 이동 거리, 반복 이동, 존 목표 면적 편차, 가용 면적 및 제약 검사 결과를 비교합니다.

### 🔎 Critique — 근거 및 BX 검토

<img src="docs/screenshots/critique.png" width="95%" alt="기하 검사와 사람의 BX 검토">

기계가 검사할 수 있는 항목과 사람이 판단해야 할 항목을 나누어 보여 줍니다. 출처·권리와 브랜드 메시지·관람객 적합성·경험 순서·공간 실현 가능성에 대한 수동 평가 이력을 기록합니다.

### 📄 Deliverables — 산출물

<img src="docs/screenshots/deliverables.png" width="95%" alt="기획서, 슬라이드 및 기술 산출물">

선택한 대안에서 HTML 기획서, 16:9 HTML 슬라이드, SVG 배치도와 JSON 모델을 검토합니다. 개발 UI에서는 검토용 DXF와 선택 후보의 문서 미리보기도 제공합니다. 프로젝트 원본 반영은 별도의 사용자 동작이며 시공 승인을 의미하지 않습니다.

<a id="workflow"></a>

## ⚙️ 5. 핵심 처리 흐름

```mermaid
flowchart TB
    A["현장 경계 · 존 프로그램 · 전시품"] --> B{"입력 유효성"}
    B -->|실패| X["오류 원인 반환"]
    B -->|통과| C["다각형 이분 분할"]
    C --> D["가용 면적 · 인접성"]
    D --> E["전시품 footprint · 이격"]
    E --> F["격자 기반 경로 탐색"]
    F --> G{"기하 제약 통과?"}
    G -->|아니오| X
    G -->|예| H["미승인 후보"]
    H --> I["동일 입력 지표 비교 · 컨셉 선택"]
    I --> J["사람의 검토 · 편집"]
    J -->|수정| G
    J -->|명시적 반영| K["새 Revision · 산출물"]
```

| 설계 규칙 | 처리 |
| --- | --- |
| 단위 및 경계 | 미터 기반 로컬 XY, 단일 단순 폴리곤; 장애물은 별도 폴리곤 |
| 조닝 | 목표 면적은 상대 가중치, 최소 가용 면적은 장애물 차감 후 검사 |
| 배치 | 전시품 footprint·설치 여유·층고·충돌 검증 |
| 동선 | 장애물과 전시품을 회피하는 개념 경로; 방문 순서 미입력 시 관련 지표 미평가 |
| CAD | 지정 DXF 레이어를 추출하고 벽 관통 개구부는 사람이 선택한 경우에만 반영 |
| 원본 보호 | 후보 편집 및 CADCraft 검토는 원본 CAD를 덮어쓰지 않음 |
| 검토 이력 | 원본 Revision과 연결; 변경 후 과거 검토 승인을 자동 승계하지 않음 |

```mermaid
sequenceDiagram
    actor P as Planner
    participant W as Workbench
    participant A as FastAPI
    participant G as Geometry engine
    participant M as JSON model
    P->>W: 공간 조건 입력 · 대안 생성
    W->>A: 생성 요청
    A->>G: 조닝 · 배치 · 경로 탐색
    G-->>A: 후보와 검증 결과
    A-->>W: 미승인 대안 · 비교 근거
    P->>W: 전시품 좌표 수정
    W->>A: 후보 편집 요청
    A->>G: 제약 재검증
    alt 유효한 수정
        G-->>W: 후보 갱신
    else 제약 위반
        G-->>W: 수정 거부 · 오류
    end
    P->>W: 선택안 명시적 반영
    W->>A: 적용 요청
    A->>M: 새 Revision 저장
```

<a id="interpretation"></a>

## ⚖️ 6. 해석 원칙

| 할 수 있는 말 | 할 수 없는 말 |
| --- | --- |
| 지정한 공간과 기하 제약을 충족한 후보 | 실제 현장 시공·소방·피난·접근성 인증 |
| 같은 방문 순서에서 계산된 거리 및 반복 통행 길이 | 실제 체류 시간, 혼잡도, 고객 만족도 |
| 주어진 지표에서 파레토 비지배 후보 | 모든 브랜드 경험을 고려한 전역 최적해 |
| 입력 브리프 기반 규칙 컨셉 또는 명시 호출한 AI 제안 | 독립적으로 검증된 브랜드 전략·창의성 |
| 사용자가 기록한 출처·권리 및 BX 검토 | 제3자 권리 허가, 법률 적합성, 전문가 인증 |

**CONCEPT ONLY · NOT FOR CONSTRUCTION.** 실측 도면·현장 여건·안전·권리·시공 조건은 별도 검토해야 합니다.

<a id="decisions"></a>

## 💡 7. 기술적 의사결정

| 항목 | 채택안 | 비교 대상·대안 | 이유 |
| --- | --- | --- | --- |
| 공간 원본 | Revision 기반 JSON + Shapely | 이미지·생성 결과 자체를 원본으로 사용 | 기하 조건과 변경 이력을 재현 가능하게 유지 |
| 조닝·경로 | 휴리스틱 분할·격자 탐색 | NetworkX / OR-Tools 최적화 도입 | 우선 검증 가능한 기준선과 비교 계약을 확보 |
| 대안 평가 | 동일 순서의 지표 및 파레토 비교 | 단일 종합 점수 | 가중치에 따라 브랜드·공간 품질을 임의 단정하지 않음 |
| 편집 UI | 기존 HTML/JS + SVG 작업 캔버스 | 신규 UI 프레임워크 전면 전환 | 기존 검증·편집·Undo 계약을 유지하면서 작업 공간 확대 |
| CAD 연계 | 지정 레이어 DXF + 별도 검토 복사본 | DWG 자동 변환·원본 덮어쓰기 | CADCraft 왕복 실험의 메타데이터 손실 및 원본 훼손 위험 |
| AI 활용 | 오프라인 규칙 기본 + 선택적 API | 모든 단계를 외부 LLM에 위임 | 비용·데이터 전송을 줄이고 공간 계산의 결정론적 검증 유지 |
| 산출물 | HTML · SVG · JSON | PPTX 자동 생성 | 같은 공간 원본에서 기획서와 슬라이드의 정보 정합성 유지 |

설계 기록: [최적화 ADR](docs/architecture/ADR-004-explainable-spatial-optimization.md) · [후보 비교 ADR](docs/architecture/ADR-005-explainable-candidate-comparison.md) · [Workbench UX ADR](docs/architecture/ADR-006-notion11-workbench-ux.md)

<a id="structure"></a>

## 📂 8. 프로젝트 구조와 데이터 모델

```text
Exhibit-OS/
├── app.py                         # FastAPI · 로컬 워크벤치 API
├── general_studio.html            # Project / Brief / Concept / Spatial / Critique / Deliverables
├── workbench_ui.js                # 화면 전환 및 작업 흐름
├── workbench_ui.css               # 작업 화면 스타일
├── workbench_refinement.js        # 벡터 캔버스 및 상호작용
├── workbench_refinement.css       # 캔버스 중심 UI
├── general_layout.py              # 범용 공간 대안 생성
├── engine.py                      # Shapely 검증 · 편집 · SVG
├── candidate_comparison.py        # 동일 입력 대안 비교
├── experience_review.py           # 방문 순서와 거리 지표
├── planning_evidence.py           # 레퍼런스와 기획 근거
├── review_workflow.py             # 사람의 검토 이력
├── ai_engine.py                   # 규칙 기반·선택적 AI 연계
├── dxf_io.py / cad_semantics.py   # DXF 추출 및 의미 검토
├── cadcraft_bridge.py             # 검토용 CAD 복사본
├── html_export.py                 # 기획서 · 슬라이드
├── spatial.schema.json            # 공간 데이터 계약
├── examples/                      # 공간 시나리오 및 합성 DXF
├── scripts/                       # 벤치마크 · 브라우저 검사
├── tests/                         # 회귀·계약 테스트
└── docs/                          # ADR · 벤치마크 · 개발 기록 · 화면
```

| 데이터 | 역할 |
| --- | --- |
| project_id / revision | 프로젝트 및 변경 기준 |
| site | 외곽·층고·장애물·입출구 |
| zones | 목표·최소 면적, 메시지, 인접 조건 |
| assets | 존 연결, 전시품 치수 및 설치 여유 |
| visitor_sequence | 기획자가 명시한 관람 순서 |
| brief / references | 브랜드 목표, 관람객, 기획 근거 |
| experience_review / planning_review | 계산 지표 및 근거 관련 검토 |

입력 예시(미터 단위):

```json
{
  "project_id": "PJT-DEMO",
  "case_id": "CASE-DEMO",
  "route_width_m": 0.9,
  "site": {
    "boundary": [[0,0],[12,0],[12,10],[0,10]],
    "height_m": 4.2,
    "status": "assumed_not_surveyed",
    "evidence": "Unverified source plan",
    "obstacles": [],
    "entrances": [{"id":"ENTRY","point":[0,5]}],
    "exits": [{"id":"EXIT","point":[12,5]}]
  },
  "zones": [
    {"id":"Z01","name":"Intro","target_area_m2":35,"min_area_m2":20,"message":"Brand story"},
    {"id":"Z02","name":"Demo","target_area_m2":85,"min_area_m2":45,"message":"Core experience"}
  ],
  "assets": [
    {"id":"DISPLAY-01","name":"Concept exhibit","zone_id":"Z02","dimensions_m":[1.6,1.2,2.1],"service_clearance_m":0.2}
  ],
  "visitor_sequence": ["Z01","Z02"]
}
```

실행용 파일: [72㎡ 브랜드 브리프](examples/compact_72_brief.json) · [120㎡ 직사각형](examples/rectangle_120.json) · [216㎡ L형](examples/lshape_216.json) · [420㎡ 비정형](examples/irregular_420.json).

<a id="quickstart"></a>

## 🚀 9. 실행 방법

Python 3.10 이상과 Git이 필요합니다. 저장소 접근 권한으로 clone합니다.

### 💻 방법 1 — Windows

```powershell
git clone https://github.com/beang66/Exhibit-OS.git
cd Exhibit-OS
.\start_windows.bat
```

### 🖥️ 방법 2 — macOS / Linux

```bash
git clone https://github.com/beang66/Exhibit-OS.git
cd Exhibit-OS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

브라우저에서 [Spatial Workbench](http://127.0.0.1:8765/general)를 열고 72㎡ 브랜드 브리프를 불러온 뒤 배치 생성 → 컨셉 선택 → 공간·근거 검토 → 산출물 순서로 진행합니다.

### 🧪 CLI와 테스트

```bash
python general_cli.py --program examples/lshape_216.json --count 3 --out output/lshape_216
python -m pytest -q
python scripts/check_ui_syntax.py
```

CLI는 배치 후보의 HTML/SVG/JSON 및 오프라인 비교용 `index.html`을 생성합니다. UI 구문 검사는 Node.js가 설치된 환경에서 실행합니다.

| 환경 변수 | 필수 | 설명 | 없을 때 |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | 아니오 | 기존 CASE-001의 명시적 AI 요청에 사용 | 범용 조닝·규칙 기반 컨셉 실행 가능 |
| `EXHIBIT_OS_AI_MODEL` | 아니오 | 선택적 AI 모델 지정 | 코드 기본값 `gpt-4.1-mini` |

CADCraft는 Windows의 선택적 검토 도구입니다. 미설치 상태에서도 기본 공간 계산과 산출물 생성은 사용할 수 있습니다. 외부 AI 요청 시 프로젝트 요약과 선택한 이미지가 전송될 수 있으므로 사용 권한을 확인한 자료만 사용합니다.

<a id="verification"></a>

## ✅ 10. 검증 결과

| 항목 | 방법 | 결과 |
| --- | --- | --- |
| 회귀·계약 검사 | Windows `python -m pytest -q` | 개발 로그: 123 passed, 1 warning |
| 브라우저 E2E | Chrome CDP `scripts/workbench_e2e_cdp.mjs` | 6개 탭, 컨셉·배치 3안, 좌표 편집·Undo, 산출물 링크 4개, JS 예외 0건(개발 로그) |
| 반응형 재검수 | `scripts/workbench_p1_reqa_cdp.mjs` | 1440·1280·960·390px 4개 뷰포트 PASS(개발 로그) |
| 공간 기준선 | 72/120/216/420㎡ 합성 사례, 각 3회 | 12회 측정; [반복 벤치마크](docs/benchmarks/optimization-baseline-repeated-2026-11-19.md) |
| 경로 개선 | 가상 420㎡ GEN-02 동일 입력 비교 | 109.08m → 99.08m, 개념 경로 10m 단축; [근거](docs/benchmarks/route-shortcut-regression-v091.md) |
| 독립 시각 QA | Claude 스크린샷 검수 및 P1 재검수 | P1 3건 수정 후 gate PASS; [QA 기록](docs/development/DEVLOG-2026-11-20-v094-p1-claude-reqa.md) |
| 원격 CI | GitHub Actions Verify | [검증 통과](../../actions/runs/46830906911) · [전체 실행 기록](../../actions) |
| 확인하지 않은 범위 | 실제 BX 기획자 과업 평가, 실제 허가 CAD, 실기기·스크린리더, 현장 안전·권리 | 별도의 전문가 검토와 실무 검증 필요 |

위 자동 테스트와 벤치마크는 공간·소프트웨어 검증의 근거이며 실제 전시 성과 또는 시공 적합성을 측정한 값이 아닙니다.

<a id="retrospective"></a>

## 📈 11. 회고와 향후 계획

### 🔧 해결한 문제

| 문제 | 원인 | 해결 |
| --- | --- | --- |
| 대안별 거리 비교 불일치 | 컨셉 순서가 공통 비교 기준에 섞임 | 원본 SHA-256·Revision 및 공통 방문 순서 고정 |
| 불필요한 동선 우회 | 트리 구조의 연결만 이용 | 유효 격자에서 더 짧은 연결 보강 |
| 도면보다 JSON이 화면을 지배 | 원시 입력의 과도한 상시 노출 | 벡터 캔버스, 접이식 데이터/Inspector, 비교 모드 |
| 프로젝트 면적·ID 불일치 | 예제 선택값과 실제 데이터의 분리 | 로딩 JSON과 경계 면적으로 헤더 계산 |
| 모바일 탐색·버튼 가림 | 하단 고정 도크 및 탭 노출 부족 | 안전 여백, 보조 버튼 라벨, 활성 탭 자동 스크롤 |

### 🗺️ 남은 중요한 문제

| 문제 | 왜 중요한가 | 다음 행동·완료 기준 |
| --- | --- | --- |
| 실제 전시 기획 적용성 | 계산 가능한 배치가 좋은 BX 기획을 의미하지 않음 | BX 기획자 과업 테스트 및 실제 프로젝트 제안서 검토 |
| 현장 도면 의미 보존 | 입력 해석 오류는 전체 공간 판단에 영향 | 권한 있는 실도면 1건 이상에서 형상·단위·문·장애물 대조 |
| 공간 최적화와 경험 평가 | 현재 휴리스틱은 전역 최적화가 아님 | 기준선과 후보 솔버를 동일 계약으로 비교; 시야·체류·운영 지표 검증 |
| 접근성 및 출시 품질 | 자동 CDP와 스크린샷은 실제 사용성을 보증하지 않음 | 실기기·키보드·스크린리더 검토와 원격 CI 정상화 |

**Keep** — 원본과 후보의 분리, 제약 오류의 명시적 처리, 사람의 판단과 기계 계산의 구분.

**Problem** — 기하학적 검증과 실제 브랜드 경험 품질 사이의 간극.

**Try** — 실무 사례를 동일한 흐름으로 제작하고 관찰 가능한 과업 성공률과 결과물 품질을 기준으로 제품을 개선합니다.

상세 이력: [CHANGELOG](CHANGELOG.md) · [개발 로그](docs/development/) · [기존 버전별 사용·기술 참고 문서](https://github.com/beang66/Exhibit-OS/blob/a5a660ea45df5476c864f4760f8f978b2286c0e1/README.md)

<a id="license"></a>

## 📄 12. 라이선스

[저작권 및 이용 허락 안내](COPYRIGHT.md)

Copyright © 2026 안정빈. 별도의 LICENSE 파일이 제공되지 않으므로 오픈소스 라이선스를 부여한 것으로 간주하지 않습니다. 외부 라이브러리·레퍼런스의 권리는 각 권리자에게 있습니다.
