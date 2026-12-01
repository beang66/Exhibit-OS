import json,pathlib
root=pathlib.Path(__file__).resolve().parents[4]
baseline=root/"docs"/"design"/"product-ui-v1"/"pilot-ces2027-hyundai-20261202"/"input-program-03-exit-adjusted.json"
p=json.loads(baseline.read_text(encoding="utf-8"))
for zone in p["zones"]:
    zone["role"]="operational" if zone["id"]=="Z7" else "partner" if zone["id"]=="Z6" else "public"
out=pathlib.Path(__file__).resolve().parent/"p0-02-visitor-program.json"
out.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print(json.dumps({"visitor_sequence":p["visitor_sequence"],"roles":{z["id"]:z["role"] for z in p["zones"]},"constraints_preserved":all({k:v for k,v in z.items() if k!="role"}==old for z,old in zip(p["zones"],json.loads(baseline.read_text(encoding="utf-8"))["zones"]))}))
