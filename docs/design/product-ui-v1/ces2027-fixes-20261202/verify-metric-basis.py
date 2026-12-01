import hashlib,json,pathlib,urllib.parse,urllib.request
folder=pathlib.Path(__file__).resolve().parent
base="http://127.0.0.1:8766"
def get(path):
    with urllib.request.urlopen(base+path) as response:return response.read()
workspace=json.loads(get("/api/general/workspace"));plan=workspace["plan"];selected=workspace["selected"]
query=urllib.parse.urlencode({"source_revision":plan["source_revision"],"source_sha256":plan["source_sha256"],"snapshot":plan["snapshots"][selected],"workspace_token":workspace["workspace_token"]})
files={}
for kind in ["data.json","proposal.html"]:
    data=get("/general/output/"+selected+"/"+kind+"?"+query)
    (folder/("p0-03-"+kind)).write_bytes(data)
    files[kind]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
model=json.loads((folder/"p0-03-data.json").read_text(encoding="utf-8"));proposal=(folder/"p0-03-proposal.html").read_text(encoding="utf-8")
ui=json.loads((folder/"p0-03-metric-basis.json").read_text(encoding="utf-8"))
reads=[step["value"] for step in ui["steps"] if step["type"]=="read"];last=reads[-1]
candidate=next(c for c in plan["candidates"] if c["id"]==selected);distance=model["experience_review"]["itinerary_length_m"]
checks={
    "ui_flow_passed":ui["ok"] and not ui["errors"],
    "current_ui_api_json_match":last["currentDistance"]==last["modelDistance"]==candidate["experience"]["itinerary_length_m"]==distance,
    "current_card_and_analysis_match":all(f'{r["currentDistance"]:.2f}' in r["card"] and f'{r["currentDistance"]:.2f}' in r["analysis"] for r in reads),
    "selection_recalculates_current_only":reads[0]["currentDistance"]!=reads[1]["currentDistance"] and reads[0]["commonDistance"]==reads[1]["commonDistance"],
    "common_sequence_distinct":last["sequence"]!=last["commonSequence"] and last["commonDistance"]["value"]!=distance,
    "basis_labels_explicit":"선택한 컨셉 기준" in last["card"] and "선택한 컨셉 기준" in last["analysis"] and "입력 공통 방문 순서 기준" in last["comparisonLabel"],
    "proposal_current_metric_and_order":f'선택한 컨셉 기준: {" → ".join(model["experience_review"]["sequence"])}' in proposal and f'<b>{distance}m</b>' in proposal,
    "same_snapshot":files["data.json"]["sha256"]==last["snapshot"]==plan["snapshots"][selected],
    "no_horizontal_overflow":all(not s["value"]["overflow"] for s in ui["steps"] if s["type"]=="inspect")
}
result={"checks":checks,"files":files,"current_sequence":last["sequence"],"current_distance_m":distance,"common_sequence":last["commonSequence"],"common_distance_m":last["commonDistance"]["value"],"snapshot":last["snapshot"]}
(folder/"p0-03-verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print(json.dumps(result,ensure_ascii=False));assert all(checks.values())
