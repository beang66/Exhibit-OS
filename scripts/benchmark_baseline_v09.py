"""Local baseline audit for Exhibit OS's PROPOSED v0.9 optimization contract.

Run from project root: python scripts/benchmark_baseline_v09.py
No NetworkX/OR-Tools, no CAD edits, no project revision application.
One preliminary measurement per synthetic fixture, not a P1 acceptance test.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shapely.geometry import Polygon
from engine import validate
from general_layout import FeasibilityError, generate_layouts

CASE_FILES = [
    "examples/compact_72.json",
    "examples/rectangle_120.json",
    "examples/lshape_216.json",
    "examples/irregular_420.json",
]
METRIC_IDS = [
    "hard_geometry_error_count",
    "net_zone_min_margin_m2",
    "route_network_length_m",
    "itinerary_length_m",
    "repeated_segment_length_m",
    "detour_ratio",
    "required_adjacency_satisfied_count",
    "zone_target_abs_deviation_m2",
    "zone_access_reachable_count",
    "human_bx_axis_ratings",
]


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def canonical_sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8")).hexdigest()


def reachable_count(model):
    graph = model["circulation"]
    links = {n["id"]: set() for n in graph["nodes"]}
    for edge in graph["edges"]:
        links[edge["from"]].add(edge["to"])
        links[edge["to"]].add(edge["from"])
    seen = {graph["entrance_node_id"]}
    q = deque(seen)
    while q:
        for nxt in links[q.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return sum(z["access_node_id"] in seen for z in model["zones"])


def collect_metrics(program, model, report):
    site = Polygon(model["site"]["boundary"])
    shapes = {z["id"]: Polygon(z["polygon"]) for z in model["zones"]}
    obstacle_shapes = [Polygon(x["polygon"]) for x in model["site"].get("obstacles", [])]
    prog_by_id = {z["id"]: z for z in program["zones"]}
    gross_sum = sum(float(p["target_area_m2"]) for p in prog_by_id.values())
    margins = []
    deviation = 0.0
    adjacency_ok = 0
    for zone_id, shape in shapes.items():
        program_zone = prog_by_id[zone_id]
        unusable = sum(shape.intersection(obs).area for obs in obstacle_shapes)
        margins.append(shape.area - unusable - float(program_zone.get("min_area_m2", 0)))
        deviation += abs(shape.area - site.area *
                         float(program_zone["target_area_m2"]) / gross_sum)
        for near in program_zone.get("adjacent_to", []):
            if (shape.boundary.intersection(shapes[near].boundary).length + 1e-5
                    >= float(program_zone.get("min_shared_boundary_m", 0.05))):
                adjacency_ok += 1

    nodes = {n["id"]: n["point"] for n in model["circulation"]["nodes"]}
    route_len = sum(math.dist(nodes[e["from"]], nodes[e["to"]])
                    for e in model["circulation"]["edges"])
    journey = model.get("experience_review", {})
    computed = journey.get("status") == "computed_proxy"
    measurements = {
        "hard_geometry_error_count": report["errors"],
        "net_zone_min_margin_m2": round(min(margins), 4),
        "route_network_length_m": round(route_len, 4),
        "itinerary_length_m": journey.get("itinerary_length_m") if computed else None,
        "repeated_segment_length_m": journey.get("repeated_segment_length_m") if computed else None,
        "detour_ratio": journey.get("detour_ratio") if computed else None,
        "required_adjacency_satisfied_count": adjacency_ok,
        "zone_target_abs_deviation_m2": round(deviation, 4),
        "zone_access_reachable_count": reachable_count(model),
        "human_bx_axis_ratings": None,
    }
    assert set(measurements) == set(METRIC_IDS)
    return {key: {"status": "computed" if val is not None else "not_evaluated",
                  "value": val} for key, val in measurements.items()}


def different(a, b, site_area):
    zones_a = {z["id"]: Polygon(z["polygon"]) for z in a["zones"]}
    zones_b = {z["id"]: Polygon(z["polygon"]) for z in b["zones"]}
    if zones_a.keys() != zones_b.keys():
        return True
    change_area = sum(zones_a[z].symmetric_difference(zones_b[z]).area
                      for z in zones_a) / 2
    if change_area >= .01 * site_area:
        return True
    assets_a = {x["id"]: x["position"] for x in a["assets"]}
    assets_b = {x["id"]: x["position"] for x in b["assets"]}
    return any(math.dist(assets_a[key][:2], assets_b[key][:2]) >= .5
               for key in assets_a.keys() & assets_b.keys())


def run():
    contract = json.loads((ROOT / "docs/contracts/optimization-evaluation-v1.json")
                          .read_text(encoding="utf-8"))
    assert contract["contract_id"] == "exhibit-os.optimization-evaluation.v1"
    assert set(METRIC_IDS) == {x["id"] for x in contract["metric_definitions"]}
    revision = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    start = time.perf_counter()
    record = {
        "experiment_id": "BASELINE-" + datetime.now().astimezone().strftime("%Y%m%d-%H%M%S"),
        "experiment_status": "preliminary_single_run_not_acceptance",
        "observed_at_local": now(),
        "timezone": str(datetime.now().astimezone().tzinfo),
        "code_commit": revision,
        "method": "baseline_v082",
        "contract_id": contract["contract_id"],
        "python": platform.python_version(),
        "platform": platform.platform(),
        "candidate_count_requested": 3,
        "repetitions": 1,
        "case_results": [],
        "scope_note": "Unverified synthetic geometry; no human BX score, legal review, NetworkX or OR-Tools comparison",
    }
    for filename in CASE_FILES:
        program = json.loads((ROOT / filename).read_text(encoding="utf-8"))
        t0 = time.perf_counter()
        row = {"case": filename, "source_sha256": canonical_sha(program),
               "visitor_sequence": program.get("visitor_sequence"),
               "source_revision": None, "solver_status": "NOT_RUN",
               "candidate_count_requested": 3, "candidates": []}
        try:
            output = generate_layouts(program, count=3)
            models = []
            for item in output["candidates"]:
                valid = validate(item["model"])
                measurements = collect_metrics(program, item["model"], valid)
                if not valid["valid"]:
                    raise AssertionError(f"Baseline candidate {item['id']} invalid")
                models.append(item["model"])
                row["candidates"].append({
                    "candidate_id": item["id"], "validation": {
                        "valid": valid["valid"], "errors": valid["errors"],
                        "warnings": valid["warnings"], "review_items": valid.get("review_items", 0)},
                    "metrics": measurements,
                    "human_approval": "unapproved_concept",
                    "source_revision": item["model"]["revision"],
                })
            site_area = Polygon(program["site"]["boundary"]).area
            distinct = []
            for model in models:
                if all(different(model, other, site_area) for other in distinct):
                    distinct.append(model)
            row["candidate_count_distinct"] = len(distinct)
            row["candidate_count_valid"] = len(models)
            row["rejections"] = output.get("rejected", [])[:10]
            row["outcome"] = "generated"
        except FeasibilityError as exc:
            row["outcome"] = "no_feasible"
            row["failure"] = exc.as_dict()
            row["candidate_count_distinct"] = 0
            row["candidate_count_valid"] = 0
        row["elapsed_wall_s"] = round(time.perf_counter() - t0, 4)
        record["case_results"].append(row)
        print(json.dumps({"case": filename, "outcome": row["outcome"],
              "valid": row["candidate_count_valid"],
              "distinct": row["candidate_count_distinct"],
              "elapsed_s": row["elapsed_wall_s"]}), flush=True)
    record["total_elapsed_wall_s"] = round(time.perf_counter() - start, 4)
    record["ended_at_local"] = now()
    dest = ROOT / "workspace" / "benchmarks"
    dest.mkdir(parents=True, exist_ok=True)
    outpath = dest / (record["experiment_id"] + ".json")
    if outpath.exists():
        raise FileExistsError(outpath)
    outpath.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    print("BASELINE_REPORT=" + str(outpath), flush=True)


if __name__ == "__main__":
    run()
