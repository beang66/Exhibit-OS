import json,pathlib,urllib.request
folder=pathlib.Path(__file__).resolve().parent
with urllib.request.urlopen("http://127.0.0.1:8766/api/general/workspace") as r:out=json.load(r)
(folder/"p0-01-recovered-input.json").write_text(json.dumps(out["program"],ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print(json.dumps({"project":out["project"]["id"],"candidate_count":len((out.get("plan") or {}).get("candidates",[]))}))