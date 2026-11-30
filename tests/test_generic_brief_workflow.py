"""Generic brief -> three offline concepts -> choice -> HTML proposal workflow.

A selected template is an unapproved planning hypothesis, NOT a generated AI strategy.
"""
from copy import deepcopy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
from general_layout import FeasibilityError, apply_generated_layout, generate_layouts
from engine import validate

ROOT = Path(__file__).resolve().parents[1]


def program():
    return json.loads((ROOT / "examples/compact_72_brief.json").read_text(encoding="utf-8"))


def test_brief_generates_site_specific_three_concepts_not_hardcoded_300m2():
    p = program()
    result = generate_layouts(p, count=1)
    model = result["candidates"][0]["model"]
    assert validate(model)["valid"]
    assert model["brief"]["goal"] == p["brief"]["goal"]
    options = model["concept_options"]
    assert len(options) == 3
    zones = {z["id"] for z in model["zones"]}
    assert zones == {"Z1", "Z2", "Z3"}
    assert all(set(c["sequence"]) == zones and len(c["sequence"]) == 3 for c in options)
    assert all(c["hero_zone_id"] in zones for c in options)
    assert all(c["generator"] == "offline_general_templates_not_ai" for c in options)
    assert model["selected_concept_id"] is None


@pytest.mark.parametrize("value", [{"goal":"","audience":"All"}, {"goal":"OK","audience":""},
                                     "bad", {"goal":"Good","audience":"People","oops":"ignore"}])
def test_invalid_or_incomplete_brief_is_rejected_or_filtered(value):
    p = program()
    p["brief"] = value
    with pytest.raises(FeasibilityError) as err:
        generate_layouts(p,1)
    assert err.value.code == "BRIEF"


def test_selecting_candidate_concept_changes_html_not_source_project():
    p = program()
    client = TestClient(app.app)
    source = deepcopy(app.model)
    res = client.post("/api/general/generate",json={"program":p,"count":1})
    assert res.status_code == 200,res.text
    body = res.json()
    assert len(body["concepts"]) == 3
    cid = body["candidates"][0]["id"]
    concept = body["concepts"][1]
    before = client.get(f"/api/general/candidates/{cid}/proposal.html").text
    assert concept["title"] not in before
    fail = client.post(f"/api/general/candidates/{cid}/concepts/select",
                       json={"source_revision":body["source_revision"]+1,
                             "concept_id":concept["id"]})
    assert fail.status_code == 409
    result = client.post(f"/api/general/candidates/{cid}/concepts/select",
                         json={"source_revision":body["source_revision"],"concept_id":concept["id"]})
    assert result.status_code == 200,result.text
    assert result.json()["project_modified"] is False
    proposal = client.get(f"/api/general/candidates/{cid}/proposal.html").text
    presentation = client.get(f"/api/general/candidates/{cid}/presentation.html").text
    assert concept["title"] in proposal and concept["title"] in presentation
    assert p["brief"]["goal"] in proposal
    assert client.get(f"/api/general/candidates/{cid}/data.json").json()["selected_concept_id"] == concept["id"]
    assert app.model == source
    accepted_candidate = app._general_cache["result"]["candidates"][0]
    revision = apply_generated_layout(source,accepted_candidate)
    assert revision["concept_options"][1]["source_revision"] == revision["revision"]
    assert revision["selected_concept_id"] == concept["id"]
    assert validate(revision)["valid"]
    ui = client.get("/general/workbench.js")
    assert ui.status_code == 200
    assert 'id="conceptGallery"' in ui.text and 'data-workbench-concept' in ui.text
