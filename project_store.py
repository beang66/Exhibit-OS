"""Durable, local-only workbench projects; filenames never come from project titles.

The catalog is the workbench commit record. It includes drafts and complete candidate
snapshots, so opening a project never reruns the layout generator or grants approval.
"""
from __future__ import annotations

import copy
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from shapely.geometry import Polygon
from shapely.ops import unary_union
from route_selection import route_usage
from program_authoring import AuthoringError, empty_provenance, planning_context, restoration_notice


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def project_id() -> str:
    return str(uuid4())


def valid_id(value: str) -> bool:
    try:
        return str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def same_program(left, right) -> bool:
    """JSON numeric values survive JavaScript's 140.0 -> 140 serialization.

    Keep booleans distinct from numbers (unlike Python's True == 1), and retain
    list order and every object key. This is input equality, not an export hash.
    """
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same_program(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(same_program(a, b) for a, b in zip(left, right))
    return left == right


def atomic_write_json(path: Path, value: dict) -> None:
    """One replace commits the whole catalog; failed writes leave its previous bytes."""
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    atomic_write_bytes(path, raw)


def atomic_write_bytes(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + "." + uuid4().hex + ".tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_catalog(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("projects"), dict)
            or data.get("active_id") not in data["projects"]
            or not valid_id(data.get("workspace_token"))):
        raise ValueError("Invalid project catalog")
    for key, record in data["projects"].items():
        if (not valid_id(key) or not isinstance(record, dict) or record.get("id") != key
                or not isinstance(record.get("program"), dict)
                or not isinstance(record.get("model"), dict)
                or not isinstance(record.get("draft", {}), dict)
                or not isinstance(record.get("version"), int) or record["version"] < 1
                or not isinstance(record.get("title"), str)
                or not isinstance(record.get("saved_at"), str)
                or (record.get("cache") is not None and not isinstance(record["cache"], dict))):
            raise ValueError("Invalid project record")
        cache = record.get("cache")
        if cache is not None:
            if (not isinstance(cache.get("program"), dict)
                    or not isinstance(cache.get("result"), dict)
                    or not isinstance(cache["result"].get("candidates"), list)
                    or not isinstance(cache.get("source_revision"), int)
                    or not isinstance(cache.get("program_sha"), str)
                    or not isinstance(cache.get("source_model_sha"), str)):
                raise ValueError("Invalid saved candidate bundle")
            for candidate in cache['result']['candidates']:
                if (not isinstance(candidate, dict) or not isinstance(candidate.get('model'), dict)
                        or not isinstance(candidate.get('report'), dict)
                        or not isinstance(candidate.get('metrics'), dict)
                        or not isinstance(candidate.get('id'), str)):
                    raise ValueError("Invalid saved candidate")
    return data


def blank_program() -> dict:
    return {"project_id": "", "case_id": "", "site": {
        "boundary": [], "obstacles": [], "entrances": [], "exits": []},
        "zones": [], "assets": [], "visitor_sequence": None, "brief": {}}


def blank_model(program: dict) -> dict:
    """An explicitly incomplete project seed, never a generated/validated candidate."""
    site = copy.deepcopy(program.get("site") or {})
    site.setdefault("boundary", [])
    site.setdefault("obstacles", [])
    site.setdefault("entrances", [])
    site.setdefault("exits", [])
    site.update(id="SITE-DRAFT", nominal_area_m2=0, status="draft_unverified")
    return {"schema_version": "0.8.2", "project_id": program.get("project_id", ""),
        "case_id": program.get("case_id", ""), "revision": 1,
        "lifecycle": "concept_unapproved", "geometry_unit": "m",
        "coordinate_system": "local_xy_m_z_up", "source_data": {
            "notion_db": "", "record_count": 0, "verified_fields": [], "source_date": "unverified_input"},
        "site": site, "zones": [], "scenes": [], "assets": [],
        "circulation": {"nodes": [], "edges": []}, "rules": [], "deliverables": [],
        "revisions": [], "risk_register": [], "brief": copy.deepcopy(program.get("brief", {}))}


def program_from_model(saved: dict) -> dict:
    """Recover editable inputs from actual geometry, with missing constraints explicit.

    The historical model did not store original target/minimum-area requirements.
    Derived area targets below describe the saved geometry; they are not restored
    client requirements. The caller exposes this migration limitation to the user.
    """
    program = {"project_id": saved.get("project_id", ""), "case_id": saved.get("case_id", ""),
        "geometry_unit": saved.get("geometry_unit", "m"), "site": copy.deepcopy(saved["site"]),
        "zones": [], "assets": copy.deepcopy(saved.get("assets", []))}
    usage = route_usage(saved)
    if usage['status'] == 'computed_pair':
        program['route_selection'] = copy.deepcopy(usage['route_selection'])
    for zone in saved.get("zones", []):
        program["zones"].append({"id": zone["id"], "name": zone.get("name", zone["id"]),
            "code": zone.get("code", "ZN-EXP"), "message": zone.get("message", ""),
            "target_area_m2": Polygon(zone["polygon"]).area, "min_area_m2": 0})
        if "role" in zone:
            program["zones"][-1]["role"] = zone["role"]
    if "visitor_sequence" in saved:
        program["visitor_sequence"] = copy.deepcopy(saved["visitor_sequence"])
    else:
        sequence = (saved.get("experience_review") or {}).get("sequence")
        if not sequence:
            sequence = [s["zone_id"] for s in sorted(saved.get("scenes", []), key=lambda s: s.get("order", 0))]
        sequence = list(dict.fromkeys(sequence or []))
        if len(sequence) >= 2:
            program["visitor_sequence"] = sequence
    widths = [e["width_m"] for e in saved.get("circulation", {}).get("edges", []) if "width_m" in e]
    if widths:
        program["route_width_m"] = min(widths)
    if saved.get("brief"):
        program["brief"] = copy.deepcopy(saved["brief"])
        fields = {"id", "title", "source", "observation", "zone_id", "source_url"}
        program["references"] = [{k: v for k, v in r.items() if k in fields}
                                  for r in saved.get("reference_evidence", [])]
    program['input_provenance'] = {
        'version': 1, 'origin': 'restored_model', 'target_area_source': 'saved_geometry',
        'unknown_min_area_zone_ids': [zone['id'] for zone in program['zones']],
        'min_area_confirmations': {}}
    _recover_concept_drafts(program, saved)
    return program


def _recover_concept_drafts(program, saved):
    if 'concept_drafts' in program or not saved.get('concept_options'):
        return
    try:
        _, fingerprint = planning_context(program)
    except AuthoringError:
        fingerprint = ''
    program['concept_drafts'] = {'input_fingerprint': fingerprint,
        'options': copy.deepcopy(saved['concept_options']),
        'selected_id': saved.get('selected_concept_id')}


def migrate_restored_inputs(catalog, program_digest):
    """Annotate only evidenced legacy restores; leave every model snapshot untouched."""
    state = copy.deepcopy(catalog)
    changed = False
    for record in state['projects'].values():
        program = record['program']
        original = copy.deepcopy(program)
        cache = record.get('cache')
        record_changed = False
        for target in ([program, cache['program']] if cache else [program]):
            if 'input_provenance' in target and empty_provenance(target['input_provenance']):
                target.pop('input_provenance')
                record_changed = True
        provenance = program.get('input_provenance')
        annotated = isinstance(provenance, dict) and provenance.get('origin') == 'restored_model' and provenance.get('version') == 1
        candidates = (cache or {}).get('result', {}).get('candidates', [])
        restored = [candidate for candidate in candidates if candidate.get('generator') == 'restored_saved_model']
        missing = {zone['id'] for candidate in restored for zone in candidate['model'].get('zones', [])
                   if zone['id'] in candidate.get('metrics', {})
                   and candidate['metrics'][zone['id']].get('minimum_net_m2', 'absent') is None}
        if missing and not annotated:
            same_input = same_program(program, cache['program'])
            recovered = next((candidate for candidate in restored if candidate['id'] == record.get('selected')), restored[0])
            for target in (program, cache['program']):
                target['input_provenance'] = {
                    'version': 1, 'origin': 'restored_model', 'target_area_source': 'saved_geometry',
                    'unknown_min_area_zone_ids': sorted(missing), 'min_area_confirmations': {}}
            if same_input:
                _recover_concept_drafts(program, recovered['model'])
                _recover_concept_drafts(cache['program'], recovered['model'])
            record['restoration_notice'] = restoration_notice(program)
            record_changed = True
        if not record_changed:
            continue
        if cache:
            cache['program_sha'] = program_digest(cache['program'])
        draft = record.setdefault('draft', {})
        try:
            matches = same_program(json.loads(draft.get('program_text', '')), original)
        except (ValueError, TypeError):
            matches = False
        if matches:
            draft['program_text'] = json.dumps(program, ensure_ascii=False, indent=2)
        record['version'] += 1
        record['saved_at'] = now()
        changed = True
    if changed:
        state['workspace_token'] = project_id()
    return state, changed


def restored_result(saved: dict, checked: dict, program: dict) -> dict:
    """Measure a saved candidate without changing its model or generating geometry."""
    site = Polygon(saved["site"]["boundary"])
    obstacles = unary_union([Polygon(x["polygon"]) for x in saved["site"].get("obstacles", [])])
    metrics = {"site_area_m2": round(site.area, 3),
        "net_site_area_m2": round(site.difference(obstacles).area, 3),
        "obstacle_area_m2": round(site.intersection(obstacles).area, 3),
        "geometry_errors": checked["errors"], "route_width_m": program.get("route_width_m")}
    for zone in saved.get("zones", []):
        shape = Polygon(zone["polygon"])
        metrics[zone["id"]] = {"gross_area_m2": round(shape.area, 3),
            "net_area_m2": round(shape.difference(obstacles).area, 3),
            "minimum_net_m2": None, "target_share_area_m2": round(shape.area, 3)}
    nodes = {n["id"]: n["point"] for n in saved.get("circulation", {}).get("nodes", [])}
    metrics["route_length_m"] = round(sum(math.dist(nodes[e["from"]], nodes[e["to"]])
        for e in saved.get("circulation", {}).get("edges", [])), 2)
    return {"valid_count": 1, "requested_count": 1, "rejected": [],
        "limitations": "저장한 기하·브리프·검토 기록을 복구했습니다. 기존 모델에 없던 원래 목표·최소면적 조건은 복구되지 않았습니다.",
        "candidates": [{"id": "GEN-01", "label": "저장한 배치", "model": copy.deepcopy(saved),
            "report": checked, "metrics": metrics, "experience": copy.deepcopy(saved.get("experience_review", {})),
            "generator": "restored_saved_model", "approval": "unapproved_concept"}]}
