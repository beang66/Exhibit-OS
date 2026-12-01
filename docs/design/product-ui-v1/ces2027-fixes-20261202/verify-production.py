import hashlib,json,pathlib,urllib.request
root=pathlib.Path(__file__).resolve().parents[4]
before=json.loads((root/"workspace"/"ces2027-fixes"/"source-model-before.json").read_text(encoding="utf-8"))["model"]
with urllib.request.urlopen("http://127.0.0.1:8765/api/general/workspace") as r:workspace=json.load(r)
with urllib.request.urlopen("http://127.0.0.1:8765/api/model") as r:after=json.load(r)["model"]
digest=lambda value:hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
result={"production_model_equal":before==after,"before_model_sha256":digest(before),"after_model_sha256":digest(after),"source_revision":workspace["source_revision"],"workspace_available":bool(workspace["workspace_token"]),"candidate_count":len((workspace.get("plan") or {}).get("candidates",[]))}
print(json.dumps(result))
(pathlib.Path(__file__).resolve().parent/"p0-01-production-verification.json").write_text(json.dumps(result,indent=2),encoding="utf-8",newline="\n")
assert before==after
