"""v0.9 same-input A/B/C comparison tests (geometry proxy, not a solver)."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
from candidate_comparison import compare_candidates
from general_layout import generate_layouts
from scripts.benchmark_baseline_v09 import canonical_sha

ROOT=Path(__file__).resolve().parents[1]


def example(name):
    return json.loads((ROOT/"examples"/name).read_text(encoding="utf-8"))


def test_comparison_exposes_same_scenario_trace_units_and_unapproved_status():
    p=example("compact_72.json")
    generated=generate_layouts(p,3)
    before=deepcopy(generated)
    cmp=compare_candidates(p, generated["candidates"], 5)
    assert cmp["source_sha256"]==canonical_sha(p)
    assert cmp["source_revision"]==5
    assert cmp["scenario"]["visitor_sequence"]==p["visitor_sequence"]
    assert len(cmp["candidates"])==3
    assert all(x["solver_status"]=="NOT_RUN" and x["approval"]=="unapproved_concept"
               and x["source_revision"]==5 and x["validation"]["status"]=="pass"
               for x in cmp["candidates"])
    assert all(x["pareto_status"] in ("nondominated","dominated") for x in cmp["candidates"])
    assert all(x["metrics"]["itinerary_length_m"]["status"]=="computed" for x in cmp["candidates"])
    assert cmp["candidates"][0]["metrics"]["route_network_length_m"]["unit"]=="m"
    assert cmp["candidates"][0]["metrics"]["itinerary_length_m"]["trace_ids"]
    assert cmp["candidates"][0]["metrics"]["itinerary_length_m"]["trace_ids"][0].startswith("PATH-")
    assert "human_bx_axis_ratings" in cmp["candidates"][0]["metrics"]
    assert cmp["candidates"][0]["metrics"]["human_bx_axis_ratings"]["status"]=="not_evaluated"
    assert cmp["approved"] is False and cmp["project_modified"] is False
    assert generated == before


def test_without_common_sequence_itinerary_and_pareto_are_not_evaluated():
    p=example("rectangle_120.json")
    result=generate_layouts(p,2)
    cmp=compare_candidates(p,result["candidates"],1)
    assert cmp["scenario"]["status"]=="not_evaluated"
    for row in cmp["candidates"]:
        assert row["pareto_status"]=="not_evaluated"
        assert row["metrics"]["itinerary_length_m"]["value"] is None
        assert row["metrics"]["repeated_segment_length_m"]["value"] is None
        assert row["metrics"]["zone_target_abs_deviation_m2"]["status"]=="computed"
        assert row["validation"]["status"]=="pass"


def test_selected_individual_concept_cannot_distort_common_comparison():
    p=example("compact_72.json")
    result=generate_layouts(p,2)
    baseline=compare_candidates(p,result["candidates"],1)
    result["candidates"][0]["model"]["experience_review"]={
        "status":"computed_proxy","sequence":["Z3","Z2","Z1"],
        "itinerary_length_m":999.0,"repeated_segment_length_m":999.0}
    new=compare_candidates(p,result["candidates"],1)
    assert new["candidates"][0]["metrics"]==baseline["candidates"][0]["metrics"]


def test_pareto_marks_weak_candidate_dominated_without_single_score():
    p=example("compact_72.json")
    result=generate_layouts(p,2)
    original=compare_candidates(p,result["candidates"],1)
    actual=original["candidates"][0]["metrics"]
    with patch("candidate_comparison.collect_metrics") as mocked:
        def value(i):
            return {key:{"status":"computed" if item["value"] is not None else "not_evaluated",
                         "value":item["value"]} for key,item in actual.items()}
        best=value(0)
        weak=deepcopy(best)
        for k in ("itinerary_length_m","repeated_segment_length_m","zone_target_abs_deviation_m2"):
            weak[k]["value"]=best[k]["value"]+5
        mocked.side_effect=[best,weak]
        compared=compare_candidates(p,result["candidates"],1)
    assert compared["candidates"][0]["pareto_status"]=="nondominated"
    assert compared["candidates"][1]["pareto_status"]=="dominated"
    assert compared["candidates"][1]["dominated_by"]==[compared["candidates"][0]["candidate_id"]]
    assert "overall_score" not in compared


def test_comparison_api_uses_cached_input_and_revision_without_mutation():
    p=example("compact_72.json")
    original=deepcopy(app.model)
    old_cache=app._general_cache
    try:
        client=TestClient(app.app)
        assert client.get("/api/general/compare").status_code in (200,404,409)
        generated=client.post("/api/general/generate",json={"program":p,"count":2})
        assert generated.status_code==200,generated.text
        response=client.get("/api/general/compare")
        assert response.status_code==200,response.text
        data=response.json()
        assert data["source_sha256"]==canonical_sha(p)
        assert data["source_revision"]==generated.json()["source_revision"]
        assert len(data["candidates"])==2
        assert app.model==original
        assert "comparisonPanel" in client.get("/general").text
        app.model={**original,"revision":original["revision"]+1}
        assert client.get("/api/general/compare").status_code==409
    finally:
        app.model=original
        app._general_cache=old_cache


def test_itinerary_reports_only_used_route_edge_ids():
    p=example("compact_72.json")
    item=generate_layouts(p,1)["candidates"][0]
    exp=item["experience"]
    all_edges={edge["id"] for edge in item["model"]["circulation"]["edges"]}
    assert exp["status"]=="computed_proxy"
    assert set(exp["route_edge_ids"])<=all_edges
    assert set(exp["repeated_edge_ids"])<=set(exp["route_edge_ids"])
