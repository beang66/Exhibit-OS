import hashlib,html,json,pathlib,re,urllib.request,urllib.parse
folder=pathlib.Path(__file__).resolve().parent
base="http://127.0.0.1:8766"
def get(path):
    with urllib.request.urlopen(base+path) as r:return r.read()
workspace=json.loads(get("/api/general/workspace"))
plan=workspace["plan"];candidate=workspace["selected"]
query=urllib.parse.urlencode({"source_revision":plan["source_revision"],"source_sha256":plan["source_sha256"],"snapshot":plan["snapshots"][candidate],"workspace_token":workspace["workspace_token"]})
files={}
for kind in ["data.json","proposal.html","presentation.html"]:
    data=get("/general/output/"+candidate+"/"+kind+"?"+query)
    target=folder/("p0-02-"+kind)
    target.write_bytes(data)
    files[kind]={"filename":target.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
model=json.loads((folder/"p0-02-data.json").read_text(encoding="utf-8"))
selected=next(o for o in model["concept_options"] if o["id"]==model["selected_concept_id"])
scenes=[s["zone_id"] for s in sorted(model["scenes"],key=lambda s:s["order"])]
checks={"operational_zone_preserved":any(z["id"]=="Z7" and z["role"]=="operational" and z["scene_ids"]==[] for z in model["zones"]),
        "operational_asset_preserved":any(a["id"]=="OPS-STORE" and a["zone_id"]=="Z7" for a in model["assets"]),
        "declared_sequence_preserved":model["visitor_sequence"]==["Z1","Z2","Z3","Z4","Z5","Z6"],
        "all_concepts_exclude_operational":all(set(c["sequence"])==set(model["visitor_sequence"]) and c["hero_zone_id"]!="Z7" for c in model["concept_options"]),
        "story_and_experience_match":scenes==selected["sequence"]==model["experience_review"]["sequence"],
        "no_false_story_blocker":not any(f["code"] in ["STORY_SEQUENCE_INVALID","STORY_SCENE_MISMATCH"] for f in model["planning_review"]["findings"])}
proposal=(folder/"p0-02-proposal.html").read_text(encoding="utf-8")
deck=(folder/"p0-02-presentation.html").read_text(encoding="utf-8")
story=" → ".join(selected["sequence"])
report_story=re.search(r"선택한 스토리라인:</b> (.*?) · <b>중심 존:",proposal)
deck_story=re.search(r'스토리 순서와 근거 상태</h2><p class="bigp">(.*?)</p>',deck)
checks.update(proposal_story_matches=bool(report_story and html.unescape(report_story.group(1))==story),
              presentation_story_matches=bool(deck_story and html.unescape(deck_story.group(1))==story),
              operational_equipment_in_proposal="OPS-STORE" in proposal)
result={"checks":checks,"files":files,"selected":model["selected_concept_id"],"scenario":model["experience_review"]}
(folder/"p0-02-export-verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print(json.dumps({"checks":checks,"files":files,"selected":model["selected_concept_id"],"itinerary_length_m":model["experience_review"]["itinerary_length_m"]},ensure_ascii=False));assert all(checks.values())