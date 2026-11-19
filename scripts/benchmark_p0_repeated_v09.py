"""P0 repeated baseline: same synthetic scenarios, no CAD / live project writes.

Deliberately assigns visitor sequences to case fixtures that omit one.
These are evaluation hypotheses, not inferred real visitor behavior.
"""
from __future__ import annotations

import json
import platform
import statistics
import subprocess
import time
from datetime import datetime
from pathlib import Path

from shapely.geometry import Polygon
from scripts.benchmark_baseline_v09 import canonical_sha, collect_metrics, different
from general_layout import FeasibilityError, generate_layouts
from engine import validate

ROOT=Path(__file__).resolve().parents[1]
CASES=["examples/compact_72.json","examples/rectangle_120.json",
       "examples/lshape_216.json","examples/irregular_420.json"]
RUNS=3


def run():
    revision=subprocess.check_output(["git","rev-parse","--short","HEAD"],cwd=ROOT,text=True).strip()
    results=[]
    for filename in CASES:
        original=json.loads((ROOT/filename).read_text(encoding="utf-8"))
        scenario=json.loads(json.dumps(original))
        assigned=not bool(scenario.get("visitor_sequence"))
        if assigned:
            scenario["visitor_sequence"]=[z["id"] for z in scenario["zones"]]
        if len(scenario["visitor_sequence"])!=len(scenario["zones"]):
            raise ValueError("Explicit scenario must cover every zone")
        row={"case":filename,"source_sha256":canonical_sha(original),
             "scenario_sha256":canonical_sha(scenario),
             "sequence":scenario["visitor_sequence"],
             "sequence_origin":"test_author_hypothesis_not_real_visitor_evidence" if assigned else "source_fixture_declared",
             "runs":[]}
        for repeat in range(RUNS):
            start=time.perf_counter()
            result=None
            try:
                result=generate_layouts(scenario,count=3,resolution=.5)
                elapsed=time.perf_counter()-start
                models=[]
                metric_start=time.perf_counter()
                candidates=[]
                for item in result["candidates"]:
                    validation=validate(item["model"])
                    if not validation["valid"]:
                        raise RuntimeError("Invalid generated candidate "+item["id"])
                    model=item["model"]
                    models.append(model)
                    metrics=collect_metrics(scenario,model,validation)
                    candidates.append({
                        "id":item["id"],"hard_geometry_error_count":validation["errors"],
                        "itinerary_length_m":metrics["itinerary_length_m"]["value"],
                        "repeated_segment_length_m":metrics["repeated_segment_length_m"]["value"],
                        "route_network_length_m":metrics["route_network_length_m"]["value"],
                        "zone_target_abs_deviation_m2":metrics["zone_target_abs_deviation_m2"]["value"],
                        "review_items":validation["review_items"]})
                distinct=[]
                area=Polygon(scenario["site"]["boundary"]).area
                for model in models:
                    if all(different(model,b,area) for b in distinct):
                        distinct.append(model)
                row["runs"].append({
                    "run":repeat+1,"outcome":"generated","generate_elapsed_wall_s":round(elapsed,5),
                    "metric_validation_elapsed_wall_s":round(time.perf_counter()-metric_start,5),
                    "candidate_count_valid":len(models),"candidate_count_distinct":len(distinct),
                    "candidates":candidates,
                    "rejected_variant_count":len(result.get("rejected",[]))})
            except FeasibilityError as exc:
                row["runs"].append({"run":repeat+1,"outcome":"no_feasible",
                                    "elapsed_wall_s":round(time.perf_counter()-start,5),
                                    "failure":exc.as_dict()})
        timings=[x["generate_elapsed_wall_s"] for x in row["runs"] if x["outcome"]=="generated"]
        row["timing_summary"]={
            "sample_count":len(timings),
            "median_generate_s":round(statistics.median(timings),4) if timings else None,
            "observed_max_generate_s":round(max(timings),4) if timings else None,
            "p95_statistically_reliable":False}
        results.append(row)
        print(json.dumps({"case":filename,"times":timings,
                          "valid":[r.get("candidate_count_valid") for r in row["runs"]],
                          "distinct":[r.get("candidate_count_distinct") for r in row["runs"]]}),
              flush=True)
    out={"status":"P0_repeated_baseline_not_OR_Tools_or_NetworkX",
         "timestamp_local":datetime.now().astimezone().isoformat(timespec="seconds"),
         "git_revision":revision,"python":platform.python_version(),"os":platform.platform(),
         "sample_count_each":RUNS,"candidate_request":3,"resolution_m":.5,
         "no_actual_surveyed_CAD":True,"no_expert_approval":True,
         "p95_cannot_be_inferred_from_3_samples":True,"results":results}
    dest=ROOT/"workspace"/"benchmarks"/("P0-REPEATED-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".json")
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():raise FileExistsError(dest)
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("P0_REPORT="+str(dest),flush=True)


if __name__=="__main__":
    run()
