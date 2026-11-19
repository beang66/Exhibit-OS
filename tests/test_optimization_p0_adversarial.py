"""P0 adversarial geometry/graph cases and independent shortest-route check.

No NetworkX/OR-Tools dependency. Tests use synthetic input only.
"""
import copy
import json
import math
from pathlib import Path

import pytest

from engine import asset_shape, load, validate
from experience_review import evaluate_itinerary
from general_layout import FeasibilityError, generate_layouts
from scripts.benchmark_baseline_v09 import canonical_sha, collect_metrics


ROOT=Path(__file__).resolve().parents[1]


def _code(report, code):
    return any(issue["code"] == code and issue["severity"] == "error"
               for issue in report["issues"])


def _bellman_ford_length(graph, start, end):
    """Independent O(VE) reference for small test graphs, NOT production routing."""
    points={n["id"]:n["point"] for n in graph["nodes"]}
    edges=[(e["from"],e["to"],math.dist(points[e["from"]],points[e["to"]]))
           for e in graph["edges"]]
    best={n:math.inf for n in points}
    best[start]=0.
    for _ in range(len(points)-1):
        for u,v,w in edges:
            best[v]=min(best[v],best[u]+w)
            best[u]=min(best[u],best[v]+w)
    return best[end]


def test_weighted_itinerary_matches_independent_graph_reference():
    p=json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf-8"))
    model=generate_layouts(p,count=1)["candidates"][0]["model"]
    graph=model["circulation"]
    stops=[graph["entrance_node_id"]]+["A-"+x for x in p["visitor_sequence"]]+[graph["exit_node_id"]]
    shortest=sum(_bellman_ford_length(graph,a,b) for a,b in zip(stops,stops[1:]))
    result=evaluate_itinerary(model,p["visitor_sequence"])
    assert result["status"]=="computed_proxy"
    assert abs(shortest-result["itinerary_length_m"]) <= .0051 # rounded to 0.01 m


def test_disconnected_portal_and_zone_must_fail_validation():
    p=json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf-8"))
    model=generate_layouts(p,count=1)["candidates"][0]["model"]
    disconnected=copy.deepcopy(model)
    disconnected["circulation"]["edges"]=[
        e for e in disconnected["circulation"]["edges"]
        if "ENT" not in (e["from"],e["to"])]
    report=validate(disconnected)
    assert not report["valid"] and _code(report,"PATH_DISCONNECTED")
    assert _code(report,"ZONE_PATH_DISCONNECTED")
    assert evaluate_itinerary(disconnected,p["visitor_sequence"])["status"]=="unavailable"
    assert validate(model)["valid"]


def test_blocked_entrance_is_not_silently_connected():
    p=json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf-8"))
    before=canonical_sha(p)
    p["site"]["obstacles"].append({"id":"BLOCK-ENTRY","polygon":[[0,0],[1,0],[1,8],[0,8]]})
    with pytest.raises(FeasibilityError) as failure:
        generate_layouts(p,count=3)
    assert failure.value.code in ("NO_FEASIBLE_LAYOUT","PORTAL_BLOCKED","NO_WALKABLE_SPACE")
    if failure.value.code=="NO_FEASIBLE_LAYOUT":
        reasons=str(failure.value.as_dict())
        assert "PORTAL_BLOCKED" in reasons or "PATH_DISCONNECTED" in reasons
    assert canonical_sha(json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf-8")))==before


def test_required_service_clearance_zone_violation_is_hard_error():
    model=load(ROOT/"case001_spatial.json")
    model["assets"][0]["position"]=[1.2,1.2,0]
    report=validate(model)
    assert _code(report,"SERVICE_CLEARANCE")
    assert not report["valid"]


def test_required_service_clearance_between_two_assets_is_hard_error():
    p=json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf-8"))
    model=generate_layouts(p,count=1)["candidates"][0]["model"]
    asset=model["assets"][0]
    other=copy.deepcopy(asset)
    other["id"]="SECOND-SCREEN"
    other["position"][0]+=asset["dimensions_m"][0]+0.05
    model["assets"].append(other)
    report=validate(model)
    assert _code(report,"ASSET_SERVICE_CLEARANCE")


def test_fixed_obstacle_must_not_occupy_service_buffer():
    p=json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf-8"))
    model=generate_layouts(p,count=1)["candidates"][0]["model"]
    b=asset_shape(model["assets"][0]).bounds
    x=b[2]+0.025
    y=(b[1]+b[3])/2
    model["site"]["obstacles"].append(
        {"id":"NEAR-BUT-NO-TOUCH","polygon":[[x,y],[x+0.025,y],[x+0.025,y+0.025],[x,y+0.025]]})
    report=validate(model)
    assert _code(report,"OBSTACLE_SERVICE_CLEARANCE")


def test_existing_baseline_missing_visitor_order_stays_not_evaluated():
    p=json.loads((ROOT/"examples/rectangle_120.json").read_text(encoding="utf-8"))
    assert "visitor_sequence" not in p
    result=generate_layouts(p,count=1)["candidates"][0]
    metrics=collect_metrics(p,result["model"],result["report"])
    assert metrics["itinerary_length_m"]=={"status":"not_evaluated","value":None}
