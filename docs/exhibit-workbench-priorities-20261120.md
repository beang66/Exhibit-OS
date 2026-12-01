# Exhibit OS — Product-level Experience Workbench (2026-11-20)

## Binding product intent
Exhibit OS is **an evidence-backed exhibition planning/brand experience decision workspace**, not a clone of CAD/Figma, a construction authority, or an automatic publication CMS. Brand message → visitor journey → spatial objects → evidence/constraints → revision-bound decision is the competitive advantage. Keep the visual working artifact central, not a generic SaaS card dashboard.

## 첫 실무 프로젝트 (2026-11-27)

- **완료 기준** · 기존 Spatial·Blender·DXF·기획 자산을 먼저 재현하고 실제 전시·BX 프로젝트 1건을 완수한다. AI in Motion은 미확정 후보다. 사용 허가된 브리프/RFP·브랜드 자료·실측 도면을 확보한 뒤 원본 해시, 단위·레이어·개구부, 승인 Revision과 도면·3D·기획/제안 산출물 일치, BX 기획자 2인의 독립 평가를 확인한다. 현장·안전·권리는 담당자가 검토한다.
- **개발 범위** · 첫 프로젝트 완수를 막는 필수 결함만 수정한다. 추가 개발 6~10시간과 프로젝트 제작 4~6시간은 실무 검증 전 가설이다. 실제 작업 시간과 지출을 기록하고 추가 API 비용은 3만원 이내로 제한한다.
- **선택적 재사용·도입** · [Blender](https://github.com/blender/blender/blob/main/COPYING)(GPL 계열), [Shapely](https://github.com/shapely/shapely)(BSD-3-Clause, GEOS 별도), [ezdxf](https://github.com/mozman/ezdxf)(MIT)는 기존 경로를 우선 검증한다. [Poly Haven](https://polyhaven.com/license)(CC0 자산), [Plancraft](https://github.com/pedroodb/plancraft)(MIT, 설계 문법 참고), [PptxGenJS](https://github.com/gitbrent/PptxGenJS)(MIT, 편집 가능한 제안서가 필요할 때)는 필요가 확인되면 검토한다. 사용 버전의 의존성·자산·재배포 조건을 도입 전에 확인한다.
- **장기 방향** · 전시 설계 지식과 설계 문법(grammar), 브랜드→스토리→공간→콘텐츠→제작 연결, Revision 변경 영향 추적, 실무 산출물·QA, 기존 도구와의 호환을 발전시킨다. IFC/BIM 전체 통합·관람객 시뮬레이션·그래픽 편집기·자동 견적·미디어 제어는 후순위다. 아래 4단계는 첫 프로젝트 차단 해결에 필요한 부분부터 적용한다.

## User-approved development priorities (implement in order)

### Priority 1 — Connected Workspace / IA (P0)
- Reorganize the existing Project, Brief, Concept, Spatial, Critique, Deliverables workspaces **without deleting or breaking their features**.
- Working environment: left hierarchical **Experience & Object Tree** (story / journey stages / zones / exhibits) ⇄ central spatial/experience canvas ⇄ right context-aware **Decision/Properties Inspector** (selected entity, evidence, constraint, review, revision).
- Tree selection ↔ SVG canvas selection ↔ properties editor must refer to the same actual entity; mobile has reachable drawer navigation.
- Project landing focuses recent real work/selected candidate and next task; avoid invented recent activity or fake collaboration.

### Priority 2 — Spatial Alternatives & Decision Support (P0)
- A/B/C actual spatial alternatives are comparable on synchronized diagrams, visitor routes and meaningful *computed* metrics. Visually indicate moved zones/exhibits and the tradeoffs across alternatives.
- Explainable comparison: candidate ID/source revision, actual computed stats, warnings and missing/unreviewed metrics; no invented impact ratings or unverified “best” verdicts.
- Cross-highlight route segments, bottlenecks, hard constraints and zone identities only when existing engine exposes evidence; otherwise mark “검토 필요/미평가” rather than making things up.
- Preserve selecting candidate, coordinate X/Y edits, invalid-move hard fail, Undo, stale-revision handling.

### Priority 3 — Brand Story → Visitor Journey → Space (P1)
- Make each concept’s message, visitor moment, zone and planned exhibit traceable through visibly interactive relations in the existing data, without inventing unproven connections.
- Build progressive experience/storyline editor or mapped view with meaningful empty/loading/validation states.
- Editable relations must update only authorized project JSON fields and invalidate downstream drafts correctly. Do not silently write original DXF or auto-approve claims.

### Priority 4 — Client Presentation / Review Mode (P1)
- Independent **Presentation/Review Mode** for communicating concept, journey and spatial alternative decisions; read-only to clients by default, while the professional Editor remains separate.
- Render candidate/revision, source assumptions, evidence gaps, unapproved stamp, coherent diagrams. Compare selected options without exposing developer-only JSON.
- No external publishing, login, authorization bypass, public share, or client approval workflow claims until actually implemented and vetted. View only in local running application.

## Visual direction
A professional exhibition/architectural design sheet, refined and functional. Meaningful layout hierarchy, adequate type and contrast, accessible keyboard/touch, precise typography, consistent semantic colors, actual object-linked panels, responsive 1440/1280/960/390px. Use existing HTML/CSS/JS and FastAPI architecture. Reference project DESIGN.md and Notion Exhibit OS UX/IA spec (https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45) as *guidance*, not sources of authority over active code. Avoid cosmetic-only retheming.

## Engineering boundaries and correctness
- Master code baseline is latest `a5a660e` plus isolated snapshot `6d8fb2c` of existing user changes. Work exclusively in this Taskelier project worktree. Never overwrite user's original worktree, `.env`, secrets, local CAD, original DXF/DWG or any external repositories.
- Preserve existing FastAPI geometry engine, JSON source revision/hash, SHA/candidate revision, Shapely constraints, DXF read-only provenance, branch state and approvals.
- Do not regress v0.9.4 Claude P1 gate (3 fixes) and existing 123 pytest tests, CDP E2E.
- Never represent computation as BX validation, legal/site compliance, copyright clearance or human approval.
- UI-specific tasks **must enable designMode:on**, follow Taskelier design-mode SKILL, capture real Chrome screenshots. Claude independent visual QA and Codex independent review required (not self-certified).
- Report counts of passing tests and exact browser screenshots; explicitly distinguish developer smoke check from independent QA and human BX usability.
- Previously Taskelier QA Docker failed on Windows absolute .venv Python path and missing Git inside Linux container (exit 127). Do not loop on same nonportable commands: first use container-compatible commands (e.g. node --check) for container and run Windows .venv pytest + Chrome CDP on host as separate gate. If the docker runner still blocks, mark pipeline blocked; do not force DONE or falsify QA.
- Use the smallest coherent change set. No unnecessary framework migration or synthetic product metrics. No GitHub push, deployments, external messages or PR merges.
- Development log must distinguish pure active coding time from model/CI/browser waiting; no fabricated coding time. Save meaningful implementation log and QA handoff in project docs/Notion when possible.

## Required milestones / acceptance
1. **M1 Workspace:** all six stages usable; one active object ID appears consistently in left tree, central drawing, right inspector; accessible tab/panel controls; actual content preserved.
2. **M2 Spatial decision:** A/B/C visuals synchronize with same source revision, metrics are genuine or marked unverified, candidate edit/Undo/hard constraints preserved.
3. **M3 Brand journey:** story/experience/zone/object references actually backed by stored fields, reversible edits invalidate dependent state correctly.
4. **M4 Presentation:** entry/exit Editor↔Presentation, clear read-only distinction, actual concept/route/alternatives and unapproved Revision context.
5. **M5 QA:** Python 123 regression tests at minimum, Chrome CDP E2E, desktop/mobile screenshots; independent Claude and Codex review only reported complete if actually executed.

## Scope / sequencing
Master should develop and verify M1 + M2 first; then M3; then M4. Prefer no more than 2-3 owned files per independent task and sequentially dependent tasks when touching the same code. Materialize an explicit plan, decisions, acceptance tests and implementation evidence. Preserve Task Ledger auditability and incremental commits. If a phase is blocked, report its exact blocker while keeping prior verified work intact.