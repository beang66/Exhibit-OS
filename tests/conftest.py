"""Keep every pytest session outside the user's saved workbench catalog."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def pytest_sessionstart(session):
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import app

    isolated = TemporaryDirectory(prefix="exhibit-pytest-workspace-")
    session.config._exhibit_workspace = isolated
    app.STORE = Path(isolated.name) / "workspace"
    app.SAVEFILE = app.STORE / "current_model.json"
    app.model = app.load(root / "case001_spatial.json")
    app.site_candidate = None
    for name in ("_general_cache", "_cad_cache", "_layout_cache", "_concept_cache",
                 "_workspace_state", "_workspace_path"):
        setattr(app, name, None)


def pytest_unconfigure(config):
    isolated = getattr(config, "_exhibit_workspace", None)
    if isolated is not None:
        isolated.cleanup()
