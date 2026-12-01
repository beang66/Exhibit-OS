import json,sys,pathlib
folder=pathlib.Path(__file__).resolve().parent
for name in sys.argv[1:]:
    raw=json.loads((folder/(name+".json")).read_text(encoding="utf-8"))
    result={k:raw.get(k) for k in ["scenario","ok","error","errors","dialogs"]}
    result["steps"]=[]
    for s in raw.get("steps",[]):
        if s["type"]=="read":
            value=s.get("value")
            if isinstance(value,dict) and "program" in value:
                p=value.pop("program")
                value["program_summary"]={k:p.get(k) for k in ["project_id","case_id","visitor_sequence","brief"]}
                value["program_summary"].update(zones=len(p.get("zones",[])),assets=len(p.get("assets",[])))
            if isinstance(value,dict) and isinstance(value.get("experience"),dict):
                for key in ["route_edge_ids","repeated_edge_ids"]:value["experience"].pop(key,None)
            result["steps"].append({"type":"read","value":value})
        elif s["type"]=="inspect":result["steps"].append({"type":"inspect","overflow":s["value"]["overflow"],"viewport":s["value"]["viewport"],"headings":s["value"].get("headings"),"text":s["value"]["text"][:1200]})
    result["failed_requests"]=[{"status":r["status"],"url":r["url"]} for r in raw.get("network",[]) if r["status"]>=400]
    if not raw.get("ok"):result["failure"]=raw.get("failureState",{}).get("text","")[:2000]
    print(json.dumps(result,ensure_ascii=False))