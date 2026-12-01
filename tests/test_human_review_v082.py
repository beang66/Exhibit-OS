"""Human source and BX assessment evidence chain; no fabricated reviewer outcomes."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
from engine import validate
from general_layout import apply_generated_layout
from review_workflow import AXES, expert_review, reference_review

ROOT=Path(__file__).resolve().parents[1]
PROGRAM=json.loads((ROOT/"examples"/"compact_72_brief.json").read_text(encoding="utf-8"))
LONG_NOTE="Source was compared with the explicitly supplied exhibit observation."
REASONS={key:"Human reviewer description of how this concept meets this axis." for key in AXES}
SCORES={key:3 for key in AXES}


def setup_candidate(client,count=1):
    r=client.post("/api/general/generate",json={"program":PROGRAM,"count":count})
    assert r.status_code==200,r.text
    data=r.json()
    cid=data["candidates"][0]["id"]
    pick=client.post(f"/api/general/candidates/{cid}/concepts/select",
        json={"source_revision":data["source_revision"],"concept_id":"CON-FLOW"})
    assert pick.status_code==200,pick.text
    return data,cid


def test_direct_validation_fails_closed_for_unknowns_and_unsupported_scores():
    with pytest.raises(ValueError):
        reference_review({"revision":1,"reference_evidence":[]},
            "missing","consistent_with_source","unknown","Reviewer",LONG_NOTE)
    with pytest.raises(ValueError,match="source fidelity"):
        reference_review({"revision":1,"reference_evidence":[{"id":"R1"}]},
            "R1","automatically_verified","unknown","Reviewer",LONG_NOTE)
    for bad in [True,0,6,"5",None]:
        model={"revision":1,"concept_options":[{"id":"CON-X"}]}
        ratings=dict(SCORES,message_clarity=bad)
        with pytest.raises(ValueError):
            expert_review(model,"CON-X","Human Reviewer",ratings,REASONS,LONG_NOTE)


def test_reference_and_expert_reviews_are_attributed_not_auto_certified():
    client=TestClient(app.app)
    snapshot=deepcopy(app.model)
    data,cid=setup_candidate(client)
    api=f"/api/general/candidates/{cid}"
    original=client.get(api+"/data.json").json()
    bad=client.post(api+"/source-review",json={
      "source_revision":data["source_revision"],"reference_id":"UNKNOWN",
      "verdict":"consistent_with_source","rights_status":"unknown",
      "reviewer":"Expert Human","rationale":LONG_NOTE})
    assert bad.status_code==422
    stale=client.post(api+"/source-review",json={
      "source_revision":data["source_revision"]+1,"reference_id":"REF-INTRO",
      "verdict":"consistent_with_source","rights_status":"unknown",
      "reviewer":"Expert Human","rationale":LONG_NOTE})
    assert stale.status_code==409
    source=client.post(api+"/source-review",json={
      "source_revision":data["source_revision"],"reference_id":"REF-INTRO",
      "verdict":"consistent_with_source","rights_status":"permission_required",
      "reviewer":"Human Researcher","rationale":LONG_NOTE})
    assert source.status_code==200,source.text
    assert not source.json()["project_modified"]
    assert source.json()["source_review"]["status"]=="human_attestation_not_independent_verification"
    flags={f["code"] for f in source.json()["planning_review"]["findings"]}
    assert "REFERENCE_RIGHTS_UNCLEAR" in flags
    assert "REFERENCES_UNVERIFIED" in flags
    bad_scores=client.post(api+"/expert-review",json={
       "source_revision":data["source_revision"],"concept_id":"CON-FLOW",
       "reviewer":"BX Reviewer","scores":dict(SCORES,message_clarity=5),
       "rationales":dict(REASONS,spatial_feasibility="too short"),
       "next_action":LONG_NOTE})
    assert bad_scores.status_code==422
    rated=client.post(api+"/expert-review",json={
       "source_revision":data["source_revision"],"concept_id":"CON-FLOW",
       "reviewer":"BX Reviewer","scores":SCORES,
       "rationales":REASONS,"next_action":LONG_NOTE})
    assert rated.status_code==200,rated.text
    assert rated.json()["expert_review"]["status"]=="human_qualitative_review_not_certification"
    assert "HUMAN_BX_ASSESSMENT_ONLY" in {
        f["code"] for f in rated.json()["planning_review"]["findings"]}
    exported=client.get(api+"/data.json").json()
    assert exported["reference_evidence"]==original["reference_evidence"]
    assert len(exported["human_source_reviews"])==1
    assert exported["human_source_reviews"][0]["rights_status"]=="permission_required"
    assert exported["human_source_reviews"][0]["source_fidelity"]=="consistent_with_source"
    assert len(exported["expert_reviews"])==1
    assert exported["expert_reviews"][0]["axis_ratings"]==SCORES
    assert exported["expert_reviews"][0]["source_revision"]==exported["revision"]
    assert validate(exported)["valid"],validate(exported)
    report=client.get(api+"/proposal.html").text
    presentation=client.get(api+"/presentation.html").text
    # Display labels are localized; canonical verdict/rights/axis codes remain in JSON above.
    for token in ["REF-INTRO","BX Reviewer","Human Researcher","사용 허가 필요",
                  "브랜드 메시지 명확성","REFERENCE_RIGHTS_UNCLEAR",LONG_NOTE]:
        assert token in report,token
    assert "독립적인 출처 사실 검증이나 저작권 허가증을 대체하지 않습니다." in report
    assert "인간의 주관적 BX 평가" in report
    assert "기획자 평가 1건" in presentation
    assert "사실·권리·안전의 인증이 아닙니다." in presentation
    assert app.model==snapshot

    candidate=app._general_cache["result"]["candidates"][0]
    changed=apply_generated_layout(snapshot,candidate)
    assert changed["revision"]==snapshot["revision"]+1
    assert changed["human_source_reviews"][0]["source_revision"]==changed["revision"]
    assert changed["expert_reviews"][0]["source_revision"]==changed["revision"]
    assert changed["planning_review"]["source_revision"]==changed["revision"]
    assert validate(changed)["valid"]


def test_source_conflict_remains_blocker_and_reviewer_reports_not_rights_cleared():
    client=TestClient(app.app)
    data,cid=setup_candidate(client)
    api=f"/api/general/candidates/{cid}"
    response=client.post(api+"/source-review",json={
      "source_revision":data["source_revision"],"reference_id":"REF-TECH",
      "verdict":"conflicting","rights_status":"reviewer_reports_permission",
      "reviewer":"Source Owner","rationale":LONG_NOTE})
    assert response.status_code==200,response.text
    flags={f["code"]:f for f in response.json()["planning_review"]["findings"]}
    assert flags["SOURCE_CONFLICT"]["severity"]=="blocker"
    assert "REFERENCE_RIGHTS_UNCLEAR" not in flags
    assert "REFERENCES_UNVERIFIED" in flags
    model=client.get(api+"/data.json").json()
    assert model["reference_evidence"][1]["verification_status"]=="user_supplied_unverified"
    assert "not_independent_verification" in model["human_source_reviews"][0]["status"]


def test_concept_assessments_remain_independent_of_other_candidates():
    client=TestClient(app.app)
    data,cid=setup_candidate(client,count=2)
    concept="CON-HERO"
    api=f"/api/general/candidates/{cid}"
    rated=client.post(api+"/expert-review",json={
      "source_revision":data["source_revision"],"concept_id":concept,
      "reviewer":"BX Test Reviewer","scores":SCORES,"rationales":REASONS,
      "next_action":LONG_NOTE})
    assert rated.status_code==200,rated.text
    second=next(x["id"] for x in data["candidates"] if x["id"]!=cid)
    other=client.get(f"/api/general/candidates/{second}/data.json").json()
    assert not other.get("expert_reviews")
    assert not other.get("human_source_reviews")
    assert rated.json()["planning_review"]["selected_concept_id"]=="CON-FLOW"
    assert "BX_REVIEW_PENDING" in {x["code"] for x in rated.json()["planning_review"]["findings"]}


def test_ui_forms_are_present_without_requiring_a_new_framework():
    client=TestClient(app.app)
    response=client.get("/general")
    assert response.status_code==200
    for name in ("sourceReviewPanel","expertReviewPanel","refReviewId","bxReviewer",
                 "bxAxisInputs","recordReference","recordBXReview"):
        assert name in response.text

def test_official_reference_examples_remain_unverified_until_people_review():
    from general_layout import generate_layouts
    demo=json.loads((ROOT/"examples"/"compact_72_public_references.json").read_text(encoding="utf-8"))
    source=json.loads((ROOT/"docs"/"reference_research_official_sources.json").read_text(encoding="utf-8"))
    assert source["rights_permission"]=="unassessed"
    assert source["visitor_outcome_verified"] is False
    assert all(r["source_url"].startswith("https://www.bmw-welt.com/") for r in demo["references"])
    model=generate_layouts(demo,1)["candidates"][0]["model"]
    assert len(model["reference_evidence"])==2
    assert not model.get("human_source_reviews")
    assert not model.get("expert_reviews")
    assert all(x["verification_status"]=="user_supplied_unverified" for x in model["reference_evidence"])
    assert validate(model)["valid"]


def test_re_review_preserves_an_append_only_audit_trail():
    from review_workflow import reference_review, expert_review
    from planning_evidence import planning_review
    from general_layout import generate_layouts
    model=generate_layouts(PROGRAM,1)["candidates"][0]["model"]
    reference_review(model,"REF-INTRO","conflicting","unknown","Person One",LONG_NOTE)
    reference_review(model,"REF-INTRO","consistent_with_source","permission_required","Person Two",LONG_NOTE)
    assert len(model["human_source_reviews"])==2
    codes={x["code"] for x in planning_review(model)["findings"]}
    assert "SOURCE_CONFLICT" not in codes
    assert "REFERENCE_RIGHTS_UNCLEAR" in codes
    expert_review(model,"CON-FLOW","Person One",SCORES,REASONS,LONG_NOTE)
    expert_review(model,"CON-FLOW","Person Two",dict(SCORES,message_clarity=4),REASONS,LONG_NOTE)
    assert len(model["expert_reviews"])==2
    assert validate(model)["valid"]
