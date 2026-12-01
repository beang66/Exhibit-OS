import json,pathlib
folder=pathlib.Path(__file__).resolve().parent
run=json.loads((folder/"p1-04-recovery.json").read_text(encoding="utf-8"))
reads=[s["value"] for s in run["steps"] if s["type"]=="read"]
checks={"flow_passed":run["ok"],"no_javascript_errors":not run["errors"],"failed_input_preserved":reads[0]["inputPreserved"]==[99,99,1.1],"failed_candidate_absent":not reads[0]["hasCandidate"],"correct_entity_link":any(x["entity"]=="AI-EXPLAINER" and x["kind"]=="assets" for x in reads[0]["links"]),"recovery_focus":reads[1]["dialog"] and reads[1]["focused"]=="program" and reads[1]["selection"]=='"AI-EXPLAINER"',"retry_valid":reads[2]["validCount"]==1 and all(x["errors"]==0 for x in reads[2]["candidates"]),"original_dimensions_restored":reads[2]["assetDimensions"]==reads[2]["input"]==[3,1.6,1.1],"no_horizontal_overflow":all(not s["value"]["overflow"] for s in run["steps"] if s["type"]=="inspect"),"single_failure_heading":sum(h=="배치안을 만들지 못했습니다" for h in next(s["value"]["headings"] for s in run["steps"] if s["type"]=="inspect"))==1}
(folder/"p1-04-ui-verification.json").write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print(json.dumps(checks,ensure_ascii=False));assert all(checks.values())
