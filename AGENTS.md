# Exhibit OS · Development instructions

Use the repository-local Ponytail development skill at `.agents/skills/ponytail/SKILL.md` for coding, reviewing and dependency choices. Source: https://github.com/DietrichGebert/ponytail (MIT). Work at its **full** level: read touched callers/tests, reuse existing code, make the smallest complete change, retain validation, test changed logic, report skipped checks and risks.

## Exhibit OS non-negotiables

- Product goal is evidence-backed **exhibition / brand experience concept planning**, not CAD authoring, construction approval, or ERP.
- Geometry truth is the validated revision-bound JSON + Shapely model; CADCraft is a local optional **copy-only DXF preview adapter**.
- Keep source CAD unmodified, never silently import/convert/write back user DWG, and keep site/door review as unapproved until a person acts.
- Publish proposals and presentations as **HTML**, not PPT/PPTX. SVG and JSON are permitted technical outputs.
- Keep fictional sample briefs, site dimensions, assets and KPIs visibly unverified. Do not invent safety or regulatory certification or real AI results.
- Do not send unpublished CAD, credentials or portfolio material to an external provider without explicit consent.
- Run `.venv\Scripts\python.exe -m pytest -q` and UI syntax checks after changes, then commit to local Git only unless publication is explicitly requested.
