# Exhibit OS — Professional Exhibition Planning Workbench

## Current manual application · 2026-12-02
- Apply **웹앱 UI/UX 제품 매뉴얼 v1.0.0** (2026-12-01), source: `C:/Users/JB/Documents/Obsidian Vault/wiki/concepts/웹앱 UI-UX 제품 매뉴얼.md`.
- This iteration uses sections **0, 4–8, 10–12**. For the directed desktop finish, use the populated revision-bound application and phase 1 captures as the design source. The earlier master remains a reference.
- Continue existing card **t_c57e13b5**, branch `feat/product-ui-v1`, and the canonical repository specified by the current user request. The current task-specific layouts take precedence over the earlier generic three-zone/worktree guidance below.
- Keep input drafts after rejected edits. Clear required/minimum-length/JSON errors only after the corresponding condition is valid; keep geometric rejection until server validation succeeds. The displayed drawing remains the validated model.
- On narrow screens, preserve candidate actions, readable exhibit selection and single-tap pan controls. Collapse drawing metadata while retaining the visible candidate, Revision, area and unapproved status. Details retain the full identifiers, source hash, measured scale and legend.
- State labels describe actual input, selection, generated alternatives and review records. Neither a completed worker nor a prior test run counts as user approval.
- Evidence and remaining scope: `docs/design/product-ui-v1/fidelity/manual-v1-20261202/README.md`. Actual BX planner usability research, assistive-device testing and field Web Vitals are separate from this implementation review.

## Neutral exterior v2 · EXO-EXT-D3 (2026-12-02)
- Source contract: `docs/design/product-ui-v2-exterior/README.md` (D0–D2, hybrid "C" shell). The palette stays locked to the existing BLACK/GRAY/BEIGE tokens; semantic and zone-role colours keep their meaning. This is an implementation of that design **proposal**; the user's visual approval is still open.
- Desktop finish: 62px ink header (project title · six task tabs with a 2px beige active rule · state · `자료` menu · primary action), page, 34px status line (`화면용 · 실측 축척 아님`). The full technical ID remains on the drawing sheet. ≤1100px: 52px header + 64px bottom navigation, side details become sheets.
- Tokens are declared once, in `workbench_refinement.css` (`:root`, the only place with hex literals). `workbench_ui.css` owns shell and screens; do not re-add a second token layer or a body-level override.
- Project uses a compact title above the selected drawing and a 312px action/progress column. The desktop shell is shared across all six screens. Serve the bundled Pretendard Variable v1.3.9 for Korean UI and inline plan labels. Each standalone HTML or SVG embeds the font and its OFL license once.
- Spatial = 212px layers rail | canvas | 288px context inspector (candidate summary without a selection, object properties with one). The route is a black dashed line; obstacles are gray. Exported proposal/presentation HTML and SVG share the neutral palette and bundled typography.
- Regression: `scripts/workbench_e2e_cdp.mjs` PROJECT_FIDELITY asserts this contract (`EXO_QA_FIDELITY_ONLY=1`); the full flow could not be completed in the isolated setup even on HEAD. Interaction/responsive checks: `docs/design/product-ui-v2-exterior/runtime/tools/`. Always run against an isolated store copy.
- **PC 디자인 최종 인수(2026-12-03):** 실제 6개 화면·3개 PC 폭, 선택·대안 비교·산출물 렌더·인쇄 및 회귀 검수 결과는 [`runtime/directed-20261203/final-qa/ACCEPTANCE.md`](docs/design/product-ui-v2-exterior/runtime/directed-20261203/final-qa/ACCEPTANCE.md)를 따른다. 모바일 디자인 인수는 별도다.

## Product boundary
Exhibit OS is an evidence-backed exhibition / brand-experience *concept planning* tool, not CAD authoring, construction engineering, ERP or event CMS.
The authoritative artifact is revision-bound site/zones/assets/paths/constraints JSON validated server-side. Human judgement and approval remain separate from machine checks.

## Design intent
Make the interface resemble a credible exhibition designer's architectural working sheet and review table: confident, disciplined, accessible, visually coherent, and distinct from generic SaaS cards.
Use one unified responsive system for Project, Brief, Concept, Spatial, Critique, Deliverables; keep fast independent movement between workspaces.
Preferred design language: neutral paper, deep ink, precise hairline grids, architectural drawing conventions, restrained one-color interaction emphasis; meaningful zone palette with legend rather than arbitrary rainbow pastel. Avoid gradients, emoji decoration, fake statistics, generic oversized dashboard cards, duplicated eyebrow and numbered section labels.

## Prior Claude QA findings to address (existing local work may already partially fix)
1. Design tokens have conflicting legacy / new declarations. Consolidate semantic tokens for text, surface, border, action, focus, success, warning, danger; avoid inconsistent overrides.
2. Spatial is the hero: prioritize canvas and actual zone drawing, comparison A/B/C, compact factual metrics, visible property editing and undo.
3. Move primary CTA out of cramped tab hierarchy; clear editable states, AI-generated vs rule template, validation vs permission.
4. Render a drawing title block with project ID, revision, area, an explicit UNAPPROVED / CONCEPT ONLY annotation, and a real scale interpretation (never invent accuracy).
5. Clipped labels, low contrast, unreadable microtype, horizontal overflow on 390px and 960px, object movement failure and stale revision handling must be considered.
6. Human review, source/rights and export should remain evidence linked and source revision correct.

## Design tokens and systems
Use a small 12/14/16/20/28px type scale, readable Korean, three purposeful weights and tabular numbers. 4/8/12px corner families, semantic status colors, 8px spacing base, keyboard focus and WCAG contrast. Typography reflects visual hierarchy, not many arbitrary one-off font sizes.
Navigation controls are not content cards. No inert fake CTAs. For disabled/loading/error, preserve accessible names and readable feedback. Distinguish 0 errors (success/neutral) from warnings.

## Screens and tasks
Project: current *single* project, status and three entry actions; no faux multi-project functionality.
Brief: editable brand/goal/audience plus clear source/site assumptions and primary action.
Concept: 3 variants with comparable message, narrative, why and evidence, honest offline-rule-template badge.
Spatial: primary 2D vector viewport, zoom/pan, selectable real objects, side inspector X/Y, keyboard access, A/B/C compare with same input revision, legible metric and transparent not-evaluated status.
Critique: separate machine checks, human BX rating, evidence and approval with clear issues.
Deliverables: revision-bound HTML / SVG / JSON outputs, design preview and stale warning; don't claim approval.
At 1440x900 and 1280x800 use efficient three-zone workbench when possible, at 960 side collapses, at 390 mobile navigates/reads and allows safe key actions without horizontal overflow.

## Integrity and QA
Keep current FastAPI/Shapely/CADCraft/DXF and existing CSS/JS behavior unless replacing explicitly. Preserve original CAD, revision semantics, hard constraints, asset move and undo. Do NOT transmit user CAD, private examples, credentials, or source code to external APIs other than authorized code-agent execution. Do not push commits or deploy. Dedicated Taskelier worktree only.
Implement in scoped tasks, record screenshot evidence on desktop 1440x900 and mobile 390x844. Claude performs independent visual QA and Codex reviews; tests and screenshot are not equivalent to BX human validation.
Review Notion Exhibit OS UX spec page https://app.notion.com/p/41d95143816a81fabc87f2bc34217f45 only as provided reference if accessible. Existing local QA and design notes are authoritative to the extent supported by actual code.