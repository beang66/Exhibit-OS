"""v0.8.1 traceable source hypotheses, narrative/scene revision and HTML parity."""
import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
from engine import validate
from general_layout import FeasibilityError, generate_layouts, apply_generated_layout
from html_export import report_html, presentation_html
from planning_evidence import normalize_references, planning_review


BASE = Path(__file__).resolve().parents[1]


def program():
    return json.loads((BASE / "examples" / "compact_72_brief.json").read_text(encoding="utf-8"))


def test_supplied_references_are_attributions_not_verified_evidence():
    model = generate_layouts(program(), 1)["candidates"][0]["model"]
    assert model["schema_version"] == "0.8.2"
    assert model["brief"]["goal"]
    assert len(model["reference_evidence"]) == 2
    assert all(x["verification_status"] == "user_supplied_unverified" for x in model["reference_evidence"])
    assert set(model["concept_options"][0]["reference_ids"]) <= {r["id"] for r in model["reference_evidence"]}
    assert model["planning_review"]["source_revision"] == model["revision"]
    assert "CONCEPT_NOT_SELECTED" in {f["code"] for f in model["planning_review"]["findings"]}
    assert "REFERENCES_UNVERIFIED" in {f["code"] for f in model["planning_review"]["findings"]}
    assert validate(model)["valid"]


@pytest.mark.parametrize("bad", [
    {"id": "A", "title": "x", "source": "s", "observation": "o", "zone_id": "MISSING"},
    {"id": "A", "title": "x", "source": "s", "observation": "o", "source_url": "javascript:alert(1)"},
    {"id": "A", "title": "x", "source": "s", "observation": "o", "source_url": "https://example.org/'>"},
    {"id": "A", "title": "x", "source": "s", "observation": "o", "admin_approved": True},
])
def test_unsupported_or_unsafe_reference_fails_closed(bad):
    p = program()
    p["references"] = [bad]
    with pytest.raises(FeasibilityError) as e:
        generate_layouts(p,1)
    assert e.value.code == "REFERENCES"


def test_reference_ids_must_be_unique_and_valid():
    with pytest.raises(ValueError, match="Duplicate reference"):
        normalize_references([
            {"id":"X","title":"A","source":"B","observation":"C"},
            {"id":"X","title":"D","source":"E","observation":"F"}
        ],{"Z1"})
    with pytest.raises(ValueError):
        normalize_references([{"id":"X","title":"A","source":"B","observation":""}],{"Z1"})


def test_selected_concept_updates_actual_scene_order_and_revision_bound_review():
    client = TestClient(app.app)
    original = copy.deepcopy(app.model)
    response = client.post("/api/general/generate",json={"program":program(),"count":1})
    assert response.status_code == 200,response.text
    data = response.json()
    candidate_id=data["candidates"][0]["id"]
    concept = next(x for x in data["concepts"] if x["id"] == "CON-RECALL")
    chosen = client.post(f"/api/general/candidates/{candidate_id}/concepts/select",
       json={"source_revision":data["source_revision"],"concept_id":concept["id"]})
    assert chosen.status_code == 200,chosen.text
    out = chosen.json()
    assert out["planning_review"]["selected_concept_id"] == concept["id"]
    assert "STORY_SCENE_MISMATCH" not in {x["code"] for x in out["planning_review"]["findings"]}
    assert out["planning_review"]["source_revision"] == 1

    model=client.get(f"/api/general/candidates/{candidate_id}/data.json").json()
    assert [s["zone_id"] for s in sorted(model["scenes"],key=lambda s:s["order"])]==concept["sequence"]
    assert model["experience_review"]["sequence"]==concept["sequence"]
    assert model["planning_review"]==out["planning_review"]
    assert validate(model)["valid"]

    html=client.get(f"/api/general/candidates/{candidate_id}/proposal.html").text
    slides=client.get(f"/api/general/candidates/{candidate_id}/presentation.html").text
    assert concept["title"] in html and concept["title"] in slides
    assert "REF-INTRO" in html and "REF-TECH" in html
    assert "REFERENCES_UNVERIFIED" in html and "REFERENCES_UNVERIFIED" in slides
    assert "독립 검증" in html
    assert app.model==original
    candidate=app._general_cache["result"]["candidates"][0]
    next_model=apply_generated_layout(original,candidate)
    assert next_model["revision"]==original["revision"]+1
    assert next_model["planning_review"]["source_revision"]==next_model["revision"]
    assert all(x["source_revision"]==next_model["revision"] for x in next_model["concept_options"])
    assert next_model["lifecycle"]=="concept_unapproved"
    assert validate(next_model)["valid"]


def test_missing_references_cause_explicit_gap_not_fabricated_support():
    p=program()
    del p["references"]
    model=generate_layouts(p,1)["candidates"][0]["model"]
    assert "NO_REFERENCE_SOURCES" in {f["code"] for f in model["planning_review"]["findings"]}
    assert not model["reference_evidence"]


def test_source_reference_text_is_html_escaped():
    p=program()
    p["references"][0]["title"]="<script>unsafe()</script>"
    model=generate_layouts(p,1)["candidates"][0]["model"]
    html=report_html(model)
    assert "<script>unsafe()</script>" not in html
    assert "&lt;script&gt;unsafe()&lt;/script&gt;" in html

def test_references_need_a_brief_and_empty_url_does_not_claim_verification():
    p=program()
    p.pop("brief")
    with pytest.raises(FeasibilityError) as e:
        generate_layouts(p,1)
    assert e.value.code=="REFERENCES"
    with pytest.raises(ValueError):
        normalize_references([{"id":"R","title":"T","source":"S","observation":"O",
                               "source_url":"https://"}],{"Z1"})
