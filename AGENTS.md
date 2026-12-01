# Exhibit OS · Development instructions

For substantial coding, reviews or dependency decisions, consult the repository-local Ponytail skill at `.agents/skills/ponytail/SKILL.md` only as needed (source: https://github.com/DietrichGebert/ponytail, MIT). Read relevant callers/tests, reuse the existing implementation, make the smallest complete change and verify affected behavior; do not scan unrelated files or force heavyweight reviews for trivial edits.

## Exhibit OS non-negotiables

- Product goal is evidence-backed **exhibition / brand experience concept planning**, not CAD authoring, construction approval, or ERP.
- Geometry truth is the validated revision-bound JSON + Shapely model; CADCraft is a local optional **copy-only DXF preview adapter**.
- Keep source CAD unmodified, never silently import/convert/write back user DWG, and keep site/door review as unapproved until a person acts.
- Publish proposals and presentations as **HTML**, not PPT/PPTX. SVG and JSON are permitted technical outputs.
- Keep fictional sample briefs, site dimensions, assets and KPIs visibly unverified. Do not invent safety or regulatory certification or real AI results.
- Do not send unpublished CAD, credentials or portfolio material to an external provider without explicit consent.
- Validate in proportion to change risk: run targeted `pytest` tests for routine logic changes, and `python scripts/check_ui_syntax.py` when UI scripts change. Run the full `.venv\Scripts\python.exe -m pytest -q` for integration, release or changes affecting geometry, revision integrity, trust boundaries or CAD data. Avoid duplicate runs on unchanged code; only commit to local Git unless publication is explicitly requested.
