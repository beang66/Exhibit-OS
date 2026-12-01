import json,urllib.request,pathlib
with urllib.request.urlopen("http://127.0.0.1:8766/api/general/workspace") as r:o=json.load(r)
draft=o.get("draft",{})
raw=json.loads(draft.get("program_text","{}"))
print(json.dumps({"keys":list(o),"plan":bool(o.get("plan")),"selected":o.get("selected"),"has_unapplied_input":o.get("has_unapplied_input"),"program_equal_raw":raw==o["program"],"program_keys":list(o["program"]),"raw_keys":list(raw),"plan_keys":list(o.get("plan") or {})},ensure_ascii=False))
