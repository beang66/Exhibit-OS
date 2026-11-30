"""CADCraft copy-only bridge; no source CAD overwrite or automatic write-back."""
import copy
import json
from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient

import app
import cadcraft_bridge as bridge
from general_layout import generate_layouts


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sample_model():
    program = json.loads((ROOT / "examples/compact_72.json").read_text(encoding="utf-8"))
    return generate_layouts(program, 1)["candidates"][0]["model"]


def test_dxf_export_is_openable_and_preserves_original_model(sample_model, tmp_path):
    before = copy.deepcopy(sample_model)
    path = tmp_path / "concept.dxf"
    bridge.make_preview(sample_model, path)
    drawing = ezdxf.readfile(path)
    layers = {ent.dxf.layer for ent in drawing.modelspace()}
    assert drawing.header["$INSUNITS"] == 6
    assert {"SITE_BOUNDARY", "EXHIBIT_ZONE", "EXHIBIT_ASSET",
            "EXHIBIT_ROUTE", "OBSTACLE", "ENTRANCE", "EXIT"} <= layers
    assert sample_model == before
    with pytest.raises(FileExistsError):
        bridge.make_preview(sample_model, path)


def test_invalid_geometry_cannot_be_sent_to_cad(sample_model, tmp_path):
    sample_model["geometry_unit"] = "mm"
    with pytest.raises(ValueError, match="metres"):
        bridge.make_preview(sample_model, tmp_path / "invalid.dxf")


@pytest.mark.skipif(not bridge.installed(), reason="CADCraft not installed on this machine")
def test_installed_cadcraft_reads_our_export(sample_model, tmp_path):
    path = tmp_path / "preview.dxf"
    bridge.make_preview(sample_model, path)
    check = bridge.inspect_preview(path)
    assert check["entity_count"] >= 4
    assert "SITE_BOUNDARY" in check["layers"]
    assert "EXHIBIT_ZONE" in check["layers"]
    assert check["read_notes"] == []


def test_api_never_launches_without_direct_user_action(sample_model, tmp_path, monkeypatch):
    client = TestClient(app.app)
    prior = copy.deepcopy(app.model)
    candidate = {"id":"GEN-01","model":sample_model,"report":{"errors":0}}
    old_cache = app._general_cache
    app._general_cache = {"source_revision":1,"result":{"candidates":[candidate]}}
    monkeypatch.setattr(app, "STORE", tmp_path)
    monkeypatch.setattr(app, "cadcraft_installed", lambda: True)
    calls = []
    monkeypatch.setattr(app, "inspect_preview",
                        lambda path: {"entity_count":7,"layers":["SITE_BOUNDARY"],"read_notes":[]})
    monkeypatch.setattr(app, "open_preview", lambda path: calls.append(path) or 1234)
    try:
        assert client.post("/api/general/candidates/GEN-01/cadcraft/open").status_code == 403
        assert client.post("/api/general/candidates/../../cadcraft/open",
                           headers={"X-Exhibit-OS-Action":"open-cadcraft"}).status_code != 200
        assert not calls
        r = client.post("/api/general/candidates/GEN-01/cadcraft/open",
                        headers={"X-Exhibit-OS-Action":"open-cadcraft"})
        assert r.status_code == 200, r.text
        result = r.json()
        assert result["requested"] and not result["approved"]
        assert result["cadcraft_read"]["entity_count"] == 7
        assert len(calls) == 1 and calls[0].is_file()
        assert calls[0].parent == tmp_path / "cadcraft_exports"
        assert app.model == prior
        repeat = client.post("/api/general/candidates/GEN-01/cadcraft/open",
                             headers={"X-Exhibit-OS-Action":"open-cadcraft"})
        assert repeat.status_code == 200
        assert len(list((tmp_path / "cadcraft_exports").glob("*.dxf"))) == 1
    finally:
        app._general_cache = old_cache


def test_ui_exposes_cadcraft_button():
    client = TestClient(app.app)
    html = client.get("/general")
    js = client.get("/general/workbench.js")
    assert html.status_code == js.status_code == 200
    assert "/general/workbench.js" in html.text
    assert 'id="cadcraftOpen"' in js.text
    assert "$('cadcraftOpen').onclick=openInCadcraft" in js.text
    assert "X-Exhibit-OS-Action" in html.text
