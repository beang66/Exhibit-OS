"""Visitor scope must survive concepts, scenes, selection, export and reopening."""
from copy import deepcopy
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

import ai_engine
import app
from ai_engine import ai_concepts, offline_concepts, offline_general_concepts
from engine import validate
from experience_review import evaluate_itinerary
from general_layout import FeasibilityError, _normalize_program, generate_layouts
from html_export import report_html
from planning_evidence import planning_review
import project_store
from visitor_scope import visitor_zone_sequence

ROOT = Path(__file__).resolve().parents[1]


def scope_program():
    program = json.loads((ROOT / "examples/compact_72_brief.json").read_text(encoding="utf-8"))
    program["zones"][0].update(role="public", name="운영이라는 이름의 공개 체험")
    program["zones"][1].update(role="operational", name="일반 이름의 비공개 공간")
    program["zones"][2]["role"] = "partner"
    program["zones"].append({"id": "Z4", "name": "마무리", "role": "public",
                             "target_area_m2": 8, "min_area_m2": 4, "message": "Next step"})
    program["visitor_sequence"] = ["Z1", "Z3", "Z4"]
    return program


@pytest.fixture(scope="module")
def scoped_bundle():
    program = scope_program()
    return program, generate_layouts(program, count=1)


@pytest.fixture
def workspace(monkeypatch, tmp_path, scoped_bundle):
    program, bundle = scoped_bundle
    original = deepcopy(bundle["candidates"][0]["model"])
    monkeypatch.setattr(app, "SAVEFILE", tmp_path / "workspace/current_model.json")
    monkeypatch.setattr(app, "STORE", app.SAVEFILE.parent)
    monkeypatch.setattr(app, "model", original)
    for name in ("_general_cache", "_cad_cache", "_layout_cache", "_concept_cache",
                 "_workspace_state", "_workspace_path"):
        monkeypatch.setattr(app, name, None)
    project_store.atomic_write_json(app.SAVEFILE, original)
    monkeypatch.setattr(app, "generate_layouts", lambda p, count, resolution: deepcopy(bundle))
    with TestClient(app.app) as client:
        state = client.get("/api/general/workspace").json()
        client.headers["X-Exhibit-Workspace"] = state["workspace_token"]
        confirmed = client.post('/api/general/workspace/save', json={
            'program': program, 'expected_version': state['version'],
            'min_area_confirmations': {z['id']: z.get('min_area_m2', 0) for z in program['zones']}})
        assert confirmed.status_code == 200, confirmed.text
        program = confirmed.json()['program']
        response = client.post("/api/general/generate", json={"program": program, "count": 1})
        assert response.status_code == 200, response.text
        plan = response.json()
        client.headers["X-Exhibit-Workspace"] = plan["workspace_token"]
        yield client, plan, original


def test_all_concepts_keep_declared_scope_and_operational_geometry(scoped_bundle):
    program, bundle = scoped_bundle
    model = bundle["candidates"][0]["model"]
    assert validate(model)["valid"]
    assert model["visitor_sequence"] == program["visitor_sequence"]
    assert all(set(c["sequence"]) == set(program["visitor_sequence"])
               and c["hero_zone_id"] in program["visitor_sequence"] for c in model["concept_options"])
    assert {scene["zone_id"] for scene in model["scenes"]} == set(program["visitor_sequence"])
    operational = next(z for z in model["zones"] if z["id"] == "Z2")
    assert operational["role"] == "operational" and operational["scene_ids"] == []
    assert operational["access_node_id"] in {node["id"] for node in model["circulation"]["nodes"]}
    assert any(asset["zone_id"] == "Z2" for asset in model["assets"])
    assert model["experience_review"]["sequence"] == program["visitor_sequence"]


def test_ces_seven_zone_templates_exclude_largest_operational_zone_and_omitted_public():
    model = {"revision": 1, "brief": {"goal": "Synthetic CES exercise", "audience": "Test visitors"},
             "zones": [{"id": f"Z{i}", "name": "Same name", "code": "ZN-EXP",
                        "role": "operational" if i == 7 else "partner" if i == 6 else "public",
                        "intended_area_m2": i * 100} for i in range(1, 8)],
             "visitor_sequence": ["Z1", "Z2", "Z3", "Z4", "Z5", "Z6"]}
    for sequence in (model["visitor_sequence"], ["Z1", "Z2", "Z3", "Z4", "Z6"]):
        options = offline_general_concepts(model, sequence)
        assert len(options) == 3
        assert all(len(c["sequence"]) == len(sequence) and set(c["sequence"]) == set(sequence)
                   and c["hero_zone_id"] in sequence for c in options)


@pytest.mark.parametrize("role", ["staff", "", None, 4, {}])
def test_unknown_roles_are_rejected_before_generation(role):
    program = scope_program()
    program["zones"][1]["role"] = role
    with pytest.raises(FeasibilityError, match="role must") as error:
        _normalize_program(program)
    assert error.value.code == "ZONE_ROLE_INPUT"


def test_operational_stop_and_no_public_zone_fail_with_controlled_input_errors():
    program = scope_program()
    program["visitor_sequence"].append("Z2")
    with pytest.raises(FeasibilityError, match="Z2") as error:
        _normalize_program(program)
    assert error.value.code == "VISITOR_SEQUENCE"
    for zone in program["zones"]:
        zone["role"] = "partner"
    with pytest.raises(FeasibilityError, match="public experience"):
        _normalize_program(program)


@pytest.mark.parametrize("sequence", [[], ["Z1"], ["Z1", "Z1"], ["Z1", "MISSING"]])
def test_declared_scope_preserves_existing_sequence_input_contract(sequence):
    with pytest.raises(ValueError):
        visitor_zone_sequence(scope_program()["zones"], sequence)


def test_one_public_zone_without_declared_sequence_does_not_crash_or_add_partner():
    program = scope_program()
    program.pop("visitor_sequence")
    program["zones"][-1]["role"] = "partner"
    candidate = generate_layouts(program, count=1)["candidates"][0]
    model = candidate["model"]
    assert model["visitor_sequence"] is None
    assert all(c["sequence"] == ["Z1"] and c["hero_zone_id"] == "Z1" for c in model["concept_options"])
    assert [scene["zone_id"] for scene in model["scenes"]] == ["Z1"]
    assert candidate["experience"]["status"] == "not_configured"


def test_each_concept_selection_export_and_reopen_keeps_the_scope(workspace):
    client, plan, original = workspace
    candidate_id = plan["candidates"][0]["id"]
    for option in plan["concepts"]:
        response = client.post(f"/api/general/candidates/{candidate_id}/concepts/select", json={
            "source_revision": plan["source_revision"], "concept_id": option["id"]})
        assert response.status_code == 200, response.text
        client.headers["X-Exhibit-Workspace"] = response.json()["workspace_token"]
        model = client.get(f"/api/general/candidates/{candidate_id}/data.json").json()
        assert validate(model)["valid"]
        assert [scene["zone_id"] for scene in model["scenes"]] == option["sequence"]
        assert model["experience_review"]["sequence"] == option["sequence"]
        assert model["visitor_sequence"] == ["Z1", "Z3", "Z4"]
        assert not {"STORY_SEQUENCE_INVALID", "STORY_SCENE_MISMATCH"} & {
            f["code"] for f in model["planning_review"]["findings"]}
        for kind in ("proposal.html", "presentation.html"):
            html = client.get(f"/api/general/candidates/{candidate_id}/{kind}").text
            assert option["title"] in html and "Z2" in html
            assert "Z1 → Z2" not in html and "Z2 →" not in html
        saved = client.get("/api/general/workspace").json()
        app.model = json.loads(app.SAVEFILE.read_text(encoding="utf-8"))
        app._workspace_state = None
        app._workspace_path = None
        app._general_cache = None
        reopened = client.get("/api/general/workspace").json()
        assert reopened == saved
        assert client.get(f"/api/general/candidates/{candidate_id}/data.json").json() == model
    assert app.model == original
    assert json.loads(app.SAVEFILE.read_text(encoding="utf-8")) == original


def test_legacy_accept_recalculates_journey_and_review_for_a_general_model(workspace):
    client, _, original = workspace
    response = client.post("/api/concepts/generate", json={"mode": "offline"})
    assert response.status_code == 200, response.text
    choices = response.json()
    option = next(c for c in choices["options"] if c["id"] == "CON-RECALL")
    assert option["sequence"] != original["experience_review"]["sequence"]
    selected = client.post("/api/concepts/accept", json={
        "concept_id": option["id"], "source_revision": choices["source_revision"]})
    assert selected.status_code == 200, selected.text
    model = selected.json()["model"]
    assert model["experience_review"] == evaluate_itinerary(model, option["sequence"])
    assert model["planning_review"] == planning_review(model)
    assert model["planning_review"]["source_revision"] == model["revision"]
    assert selected.json()["selected_concept"]["source_revision"] == model["revision"]
    assert all(c["source_revision"] == model["revision"] for c in model["concept_options"])
    assert model["visitor_sequence"] == original["visitor_sequence"]
    assert [scene["zone_id"] for scene in model["scenes"]] == option["sequence"]
    assert "선택한 컨셉 기준: " + " → ".join(option["sequence"]) in report_html(model)
    assert validate(model)["valid"]


def test_legacy_unavailable_route_discards_old_computed_metrics(monkeypatch, tmp_path):
    model = json.loads((ROOT / "case001_spatial.json").read_text(encoding="utf-8"))
    model["experience_review"] = {"status": "computed_proxy", "sequence": ["BOH", "Z01"],
                                  "itinerary_length_m": 999, "repeated_segment_length_m": 999}
    monkeypatch.setattr(app, "SAVEFILE", tmp_path / "current_model.json")
    monkeypatch.setattr(app, "STORE", tmp_path)
    monkeypatch.setattr(app, "model", model)
    for name in ("_general_cache", "_cad_cache", "_layout_cache", "_concept_cache",
                 "_workspace_state", "_workspace_path"):
        monkeypatch.setattr(app, name, None)
    with TestClient(app.app) as client:
        generated = client.post("/api/concepts/generate", json={"mode": "offline"})
        assert generated.status_code == 200, generated.text
        choices = generated.json()
        response = client.post("/api/concepts/accept", json={
            "concept_id": "CON-TECH", "source_revision": choices["source_revision"]})
        assert response.status_code == 200, response.text
    selected = response.json()["model"]
    # CASE-001 uses legacy graph node IDs, so no general A-<zone> journey is asserted.
    assert selected["experience_review"]["status"] == "unavailable"
    assert "BOH" not in selected["experience_review"]["sequence"]
    assert "itinerary_length_m" not in selected["experience_review"]
    assert selected["planning_review"]["source_revision"] == selected["revision"]
    assert "JOURNEY_NOT_RECALCULATED" in {f["code"] for f in selected["planning_review"]["findings"]}
    assert "예상 이동거리 <b>999" not in report_html(selected)


@pytest.mark.parametrize("invalid", ["sequence", "hero"])
def test_bad_cached_concept_does_not_partially_mutate_candidate_or_catalog(workspace, invalid):
    client, plan, _ = workspace
    candidate = app._general_cache["result"]["candidates"][0]
    option = candidate["model"]["concept_options"][0]
    if invalid == "sequence":
        option["sequence"].append("Z2")
    else:
        option["hero_zone_id"] = "Z2"
    before = deepcopy(candidate)
    catalog_before = app._project_store_path().read_bytes()
    response = client.post(f'/api/general/candidates/{candidate["id"]}/concepts/select', json={
        "source_revision": plan["source_revision"], "concept_id": option["id"]})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "CONCEPT_VISITOR_SCOPE"
    assert app._general_cache["result"]["candidates"][0] == before
    assert app._project_store_path().read_bytes() == catalog_before


def test_review_rejects_added_operational_stop_and_invalid_hero(scoped_bundle):
    _, bundle = scoped_bundle
    model = deepcopy(bundle["candidates"][0]["model"])
    option = model["concept_options"][0]
    model["selected_concept_id"] = option["id"]
    option["sequence"].append("Z2")
    assert "STORY_SEQUENCE_INVALID" in {f["code"] for f in planning_review(model)["findings"]}
    option["sequence"].remove("Z2")
    option["hero_zone_id"] = "Z2"
    assert "STORY_SEQUENCE_INVALID" in {f["code"] for f in planning_review(model)["findings"]}


def test_external_ai_uses_and_enforces_the_same_scope(monkeypatch, scoped_bundle):
    _, bundle = scoped_bundle
    model = deepcopy(bundle["candidates"][0]["model"])
    options = deepcopy(model["concept_options"])
    seen = {}
    def provider(task, context):
        seen.update(context)
        return {"concepts": options}
    monkeypatch.setattr(ai_engine, "call_openai_json", provider)
    assert all(set(c["sequence"]) == {"Z1", "Z3", "Z4"} for c in ai_concepts(model))
    assert seen["visitor_zone_ids"] == ["Z1", "Z3", "Z4"]
    assert next(z for z in seen["zones"] if z["id"] == "Z2")["role"] == "operational"
    options[0]["sequence"].append("Z2")
    with pytest.raises(RuntimeError, match="scope invalid"):
        ai_concepts(model)


def test_legacy_case_codes_and_missing_roles_stay_compatible(monkeypatch):
    model = json.loads((ROOT / "case001_spatial.json").read_text(encoding="utf-8"))
    expected = {z["id"] for z in model["zones"]} - {"Z00", "BOH"}
    options = offline_concepts(model)
    assert len(options) == 3 and all(set(c["sequence"]) == expected for c in options)
    monkeypatch.setattr(ai_engine, "call_openai_json", lambda *args: {"concepts": options})
    assert all(set(c["sequence"]) == expected for c in ai_concepts(model))
    assert visitor_zone_sequence([{"id": "BOH", "name": "운영"}, {"id": "Z00", "name": "동선"}]) == ["BOH", "Z00"]


def test_model_recovery_preserves_roles_and_declared_sequence_instead_of_selected_order(scoped_bundle):
    _, bundle = scoped_bundle
    model = deepcopy(bundle["candidates"][0]["model"])
    model["experience_review"]["sequence"] = ["Z1", "Z4", "Z3"]
    recovered = project_store.program_from_model(model)
    assert recovered["visitor_sequence"] == ["Z1", "Z3", "Z4"]
    assert {z["id"]: z["role"] for z in recovered["zones"]} == {z["id"]: z["role"] for z in model["zones"]}
    for declared in (None, []):
        model["visitor_sequence"] = declared
        assert project_store.program_from_model(model)["visitor_sequence"] == declared
