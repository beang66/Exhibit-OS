"""serve_any.py <code_dir> <store_dir> <port> — run the app from code_dir against an isolated (possibly empty) store_dir."""
import pathlib, sys, json
code, store, port = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve(), int(sys.argv[3])
sys.path.insert(0, str(code))
store.mkdir(parents=True, exist_ok=True)
import app, uvicorn
assert pathlib.Path(app.__file__).resolve().parent == code, app.__file__
app.STORE = store
app.SAVEFILE = store / 'current_model.json'
app.model = app.load(app.SAVEFILE)
print(json.dumps({'code': str(code), 'store': str(store), 'port': port}), flush=True)
uvicorn.run(app.app, host='127.0.0.1', port=port, log_level='warning')
