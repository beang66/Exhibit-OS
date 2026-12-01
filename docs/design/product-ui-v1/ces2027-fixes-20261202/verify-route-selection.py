import hashlib,html,json,pathlib,re,urllib.error,urllib.parse,urllib.request
folder=pathlib.Path(__file__).resolve().parent
base="http://127.0.0.1:8766"
def get(path):
    with urllib.request.urlopen(base+path) as response:return response.read()
workspace=json.loads(get("/api/general/workspace"));plan=workspace["plan"];selected=workspace["selected"]
query=urllib.parse.urlencode({"source_revision":plan["source_revision"],"source_sha256":plan["source_sha256"],"snapshot":plan["snapshots"][selected],"workspace_token":workspace["workspace_token"]})
files={};texts={}
for kind in ["data.json","plan.svg","proposal.html","presentation.html"]:
    data=get("/general/output/"+selected+"/"+kind+"?"+query);(folder/("p1-05-"+kind)).write_bytes(data)
    files[kind]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    texts[kind]=html.unescape(re.sub(r"<[^>]*>"," ",data.decode("utf-8")))
model=json.loads((folder/"p1-05-data.json").read_text(encoding="utf-8"))
run=json.loads((folder/"p1-05-selected-portals.json").read_text(encoding="utf-8"))
reopen=json.loads((folder/"p1-05-reopen.json").read_text(encoding="utf-8"));reads=[s["value"] for s in reopen["steps"] if s["type"]=="read"]
old=next(s["value"]["oldExport"] for s in run["steps"] if s["type"]=="read" and "oldExport" in s["value"])
try:get(old);old_status=200
except urllib.error.HTTPError as error:old_status=error.code
pair={"entrance_id":"ENTRY-PARTNER","exit_id":"EXIT-PARTNER"};nodes={n["id"]:n["point"] for n in model["circulation"]["nodes"]}
checks={"ui_passed":run["ok"] and reopen["ok"] and not run["errors"] and not reopen["errors"],
"selection_persisted":workspace["program"]["route_selection"]==model["circulation"]["route_selection"]==pair,
"explicit_source":model["circulation"]["route_selection_source"]=="explicit",
"actual_endpoints":nodes["ENT"]==[0,22] and nodes["EXIT"]==[40,22],
"used_markers":{m["id"] for m in reads[0]["markers"] if m["state"]=="used"}==set(pair.values()),
"uncalculated_markers":{m["id"] for m in reads[0]["markers"] if m["state"]=="unused"}=={"ENTRY-MAIN","EXIT-PUBLIC"},
"unknown_is_not_promoted":all(reads[0][key] for key in ["unknownIfDisconnected","unknownIfNullMetadata","unknownIfMissingEndpoint"]),
"reopened_controls":reads[1]=={"entrance":"ENTRY-PARTNER","exit":"EXIT-PARTNER"},
"same_snapshot":files["data.json"]["sha256"]==reads[0]["snapshot"]==plan["snapshots"][selected],
"stale_output_rejected":old_status==409,
"all_outputs_scope":all("ENTRY-PARTNER → EXIT-PARTNER" in texts[k] and "미계산" in texts[k] and "운영 동선" in texts[k] for k in ["plan.svg","proposal.html","presentation.html"]),
"no_horizontal_overflow":all(not s["value"]["overflow"] for s in reopen["steps"] if s["type"]=="inspect")}
result={"checks":checks,"selected":selected,"pair":pair,"distance_m":model["experience_review"]["itinerary_length_m"],"files":files,"stale_status":old_status}
(folder/"p1-05-verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print(json.dumps(result,ensure_ascii=False));assert all(checks.values())
