import json,pathlib
folder=pathlib.Path(__file__).resolve().parent
program=json.loads((folder/"p0-02-visitor-program.json").read_text(encoding="utf-8"))
asset=next(a for a in program["assets"] if a["id"]=="AI-EXPLAINER")
asset["dimensions_m"]=[99,99,1.1]
(folder/"p1-04-impossible-program.json").write_text(json.dumps(program,ensure_ascii=False,indent=2),encoding="utf-8",newline="\n")
print("Impossible footprint test fixture prepared; production unchanged")
