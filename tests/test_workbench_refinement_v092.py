"""Refined canvas-first Exhibit OS UI keeps functional contracts intact."""
from fastapi.testclient import TestClient
import app


def test_refinement_assets_and_accessible_shell_are_served():
    client=TestClient(app.app)
    css=client.get("/general/refinement.css")
    js=client.get("/general/refinement.js")
    html=client.get("/general")
    assert css.status_code==js.status_code==html.status_code==200
    assert css.headers["content-type"].startswith("text/css")
    assert js.headers["content-type"].startswith("application/javascript")
    assert "canvas-first" in css.text
    assert "workbench_refinement" not in html.text # URLs don't leak filesystem names
    assert "/general/refinement.css" in html.text
    assert "/general/refinement.js" in html.text
    assert "EXHIBIT OS" in html.text
    assert "workbench" in js.text.lower() or "spatial" in js.text.lower()
    assert 'id="workflowNav"' in html.text


def test_refinement_does_not_change_spatial_approval_contracts():
    client=TestClient(app.app)
    assert client.get("/api/capabilities").json()["version"]=="0.9.2"
    assert client.get("/general").status_code == 200
