import hashlib,json,pathlib,urllib.request
import app,uvicorn
folder=pathlib.Path(__file__).resolve().parent
app.STORE=app.BASE/"workspace"/"ces2027-hyundai-pilot"
app.STORE.mkdir(parents=True,exist_ok=True)
with urllib.request.urlopen("http://127.0.0.1:8765/api/model") as r: original=r.read()
(app.STORE/"source-model-before.json").write_bytes(original)
identity={"production_model_sha256":hashlib.sha256(original).hexdigest(),"pilot_store":str(app.STORE),"pilot_url":"http://127.0.0.1:8766/general"}
(folder/"session-identity.json").write_text(json.dumps(identity,indent=2),encoding="utf-8")
app.SAVEFILE=app.STORE/"current_model.json"
app.model=app.load(app.SAVEFILE if app.SAVEFILE.exists() else app.BASE/"case001_spatial.json")
print(json.dumps(identity),flush=True)
uvicorn.run(app.app,host="127.0.0.1",port=8766,log_level="warning")
