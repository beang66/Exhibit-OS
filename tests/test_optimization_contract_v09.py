"""Contract and v0.8.2 reproducible baseline metric semantics (not OR-Tools proof)."""
import json
from pathlib import Path

from shapely.geometry import Polygon

from general_layout import generate_layouts
from scripts.benchmark_baseline_v09 import (
    METRIC_IDS, canonical_sha, collect_metrics, different,
)

ROOT = Path(__file__).resolve().parents[1]


def test_optimization_contract_matches_sources_and_baseline_script():
    contract = json.loads((ROOT/"docs/contracts/optimization-evaluation-v1.json").read_text(encoding="utf8"))
    assert contract["status"] == "proposed_not_implemented"
    metric_ids = [m["id"] for m in contract["metric_definitions"]]
    rule_ids = [r["id"] for r in contract["hard_constraints"]]
    assert len(metric_ids) == len(set(metric_ids)) and set(metric_ids) == set(METRIC_IDS)
    assert len(rule_ids) == len(set(rule_ids))
    assert all(n in metric_ids for n in contract["pareto_policy"]["dimensions"])
    assert not any(m["id"] == "human_bx_axis_ratings" and
                   m["direction"] != "not_automatically_optimized" for m in contract["metric_definitions"])
    assert all((ROOT / filename).is_file() for filename in
               contract["baseline_and_cases"]["mandatory_examples"])


def test_metric_separation_itinerary_is_not_graph_total():
    program = json.loads((ROOT/"examples/compact_72.json").read_text(encoding="utf8"))
    outcome = generate_layouts(program, count=1)
    item = outcome["candidates"][0]
    measured = collect_metrics(program, item["model"], item["report"])
    assert measured["hard_geometry_error_count"]["value"] == 0
    assert measured["route_network_length_m"]["value"] == item["metrics"]["route_length_m"] or abs(
        measured["route_network_length_m"]["value"] - item["metrics"]["route_length_m"]) < .02
    assert measured["itinerary_length_m"]["value"] == item["experience"]["itinerary_length_m"]
    assert measured["itinerary_length_m"]["value"] != measured["route_network_length_m"]["value"]
    assert measured["human_bx_axis_ratings"] == {"status": "not_evaluated", "value": None}
    assert different(item["model"], item["model"], Polygon(program["site"]["boundary"]).area) is False


def test_missing_story_order_remains_unmeasured_not_guessed():
    program = json.loads((ROOT/"examples/rectangle_120.json").read_text(encoding="utf8"))
    assert "visitor_sequence" not in program
    item = generate_layouts(program, count=1)["candidates"][0]
    values = collect_metrics(program, item["model"], item["report"])
    for key in ("itinerary_length_m", "repeated_segment_length_m", "detour_ratio"):
        assert values[key] == {"status": "not_evaluated", "value": None}
    assert values["route_network_length_m"]["status"] == "computed"
    assert canonical_sha(program) == canonical_sha(json.loads(json.dumps(program)))
