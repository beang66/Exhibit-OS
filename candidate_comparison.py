"""Read-only, explainable same-scenario comparison for generated concepts.

P0 decision support, NOT a CP-SAT solver or an objective design quality ranking.
shortcut: reuse the audited benchmark metric collector; extract to shared core if more
production metric consumers appear.
"""
from __future__ import annotations

from pathlib import Path
import json

from engine import validate
from experience_review import evaluate_itinerary
from scripts.benchmark_baseline_v09 import canonical_sha, collect_metrics

CONTRACT = json.loads((Path(__file__).resolve().parent /
                       "docs/contracts/optimization-evaluation-v1.json").read_text(encoding="utf-8"))
DEFS = {item["id"]: item for item in CONTRACT["metric_definitions"]}
DIMENSIONS = CONTRACT["pareto_policy"]["dimensions"]
EPSILON = CONTRACT["pareto_policy"]["epsilon"]


def compare_candidates(program: dict, candidates: list[dict], source_revision: int) -> dict:
    """Same program, explicit visitor sequence and validation for every candidate."""
    sequence = program.get("visitor_sequence")
    source_sha = canonical_sha(program)
    records = []
    for item in candidates:
        model = item["model"]
        checked = validate(model)
        # Evaluate the *common scenario* instead of a candidate-specific selected concept.
        # A different concept sequence may be valid but must not silently skew comparison.
        common_journey = evaluate_itinerary(model, sequence)
        measured = collect_metrics(program,
                                   {**model, "experience_review": common_journey}, checked)
        zone_ids = [z["id"] for z in model["zones"]]
        route_ids = [e["id"] for e in model["circulation"]["edges"]]
        references = {
            "hard_geometry_error_count": sorted({x["entity"] for x in checked["issues"]
                                                  if x["severity"] == "error"}),
            "net_zone_min_margin_m2": zone_ids,
            "route_network_length_m": route_ids,
            "itinerary_length_m": common_journey.get("route_edge_ids", []) + ["ENT", "EXIT"] + [f"A-{z}" for z in (sequence or [])],
            "repeated_segment_length_m": common_journey.get("repeated_edge_ids", []),
            "detour_ratio": common_journey.get("route_edge_ids", []) + ["ENT", "EXIT"] + [f"A-{z}" for z in (sequence or [])],
            "required_adjacency_satisfied_count": [z["id"] for z in program["zones"]
                                                      if z.get("adjacent_to")],
            "zone_target_abs_deviation_m2": zone_ids,
            "zone_access_reachable_count": [z["access_node_id"] for z in model["zones"]],
            "human_bx_axis_ratings": [],
        }
        metrics = {key: {**value, "unit": DEFS[key]["unit"],
                         "direction": DEFS[key]["direction"],
                         "trace_ids": references[key]}
                   for key, value in measured.items()}
        if not checked["valid"]:
            status = "fail"
        elif any(metrics[k]["status"] != "computed" for k in DIMENSIONS):
            status = "not_evaluated"
        else:
            status = "eligible"
        records.append({
            "candidate_id": item["id"], "label": item["label"],
            "source_revision": source_revision, "source_sha256": source_sha,
            "solver_status": "NOT_RUN", "method": "baseline_v082",
            "validation": {
                "status": "pass" if checked["valid"] else "fail",
                "errors": checked["errors"], "warnings": checked["warnings"],
                "review_items": checked.get("review_items", 0),
                "findings": [x for x in checked["issues"] if x["severity"] == "error"],
            },
            "metrics": metrics,
            "pareto_status": status, "dominated_by": [],
            "approval": "unapproved_concept",
        })

    # No incomparable/missing objectives in the Pareto set; no hidden scalar score.
    eligible = [r for r in records if r["pareto_status"] == "eligible"]
    for record in eligible:
        for other in eligible:
            if record is other:
                continue
            a = record["metrics"]
            b = other["metrics"]
            if (all(b[k]["value"] <= a[k]["value"] + EPSILON[k] for k in DIMENSIONS)
                and any(b[k]["value"] < a[k]["value"] - EPSILON[k] for k in DIMENSIONS)):
                record["dominated_by"].append(other["candidate_id"])
        record["pareto_status"] = ("dominated" if record["dominated_by"]
                                   else "nondominated")

    for record in records:
        changes = []
        if record["pareto_status"] == "nondominated":
            changes.append("측정된 세 지표에서 다른 후보에 ε-지배되지 않음")
        elif record["pareto_status"] == "dominated":
            changes.append("해당 지표에서 우세한 후보: " + ", ".join(record["dominated_by"]))
        elif record["pareto_status"] == "not_evaluated":
            changes.append("공통 방문 순서에 대한 비교 지표 부족: 파레토 판단 보류")
        else:
            changes.append("기하 필수 제약 위반으로 비교 대상에서 제외")
        record["explanation"] = {
            "statements": changes,
            "trace_ids": sorted({rid for name in DIMENSIONS
                                 for rid in record["metrics"][name]["trace_ids"]}),
            "scope": "같은 가상 입력과 기하 대리 지표에 한함; BX 우수성·피난/안전 인증 아님",
        }
    return {
        "contract_id": CONTRACT["contract_id"],
        "source_revision": source_revision, "source_sha256": source_sha,
        "scenario": {
            "visitor_sequence": sequence,
            "status": "declared" if sequence else "not_evaluated",
            "note": "Common program sequence only; per-candidate concept choices do not alter this comparison",
        },
        "dimensions": [{"id": key, "unit": DEFS[key]["unit"],
                        "epsilon": EPSILON[key]} for key in DIMENSIONS],
        "candidates": records, "approved": False, "project_modified": False,
        "limitations": "No solver, human BX quality proof, site survey, accessibility or legal egress review",
    }
