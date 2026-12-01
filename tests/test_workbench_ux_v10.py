"""P0 route shortcuts and Notion-11 Workbench: backend edit/reject/undo contract."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from fastapi.testclient import TestClient
import app
from engine import validate
from general_layout import generate_layouts
from experience_review import evaluate_itinerary

ROOT=Path(__file__).resolve().parents[1]

def example(key):
    return json.loads((ROOT/"examples"/(key+".json")).read_text(encoding="utf-8"))


def test_realistic_grid_shortcut_removes_measured_p0_detour_without_breaking_hard_rules():
    p=example("irregular_420")
    p["visitor_sequence"]=[z["id"] for z in p["zones"]]
    generated=generate_layouts(p,3)
    candidate=next(c for c in generated["candidates"] if c["id"]=="GEN-02")
    assert validate(candidate["model"])["valid"]
    measured=evaluate_itinerary(candidate["model"],p["visitor_sequence"])
    assert measured["itinerary_length_m"]<=99.1
    assert measured["itinerary_length_m"]>0
    assert len(measured["route_edge_ids"])>=2
    assert candidate["metrics"]["route_width_m"]>0


def test_candidate_asset_move_validates_and_undo_preserves_original_project():
    client=TestClient(app.app)
    original=deepcopy(app.model)
    old_cache=app._general_cache
    try:
        p=example("compact_72")
        result=client.post("/api/general/generate",json={"program":p,"count":1})
        assert result.status_code==200,result.text
        data=result.json()
        cid=data["candidates"][0]["id"]
        url=f"/api/general/candidates/{cid}"
        candidate=client.get(url+"/data.json").json()
        before_asset=candidate["assets"][0]
        x,y=before_asset["position"][:2]
        def move(px,py):
            return client.post(url+"/assets/move",json={
              "source_revision":data["source_revision"],"asset_id":before_asset["id"],
              "x_m":px,"y_m":py})
        unchanged=move(x,y)
        assert unchanged.status_code==422
        invalid=move(9000,9000)
        assert invalid.status_code==422
        assert client.get(url+"/data.json").json()==candidate
        valid=None
        for dx,dy in ((.1,0),(-.1,0),(0,.1),(0,-.1),(.2,0),(-.2,0)):
            r=move(x+dx,y+dy)
            if r.status_code==200:
                valid=r;break
        assert valid is not None,"No feasible local edit in compact fixture"
        moved=valid.json()
        assert moved["approved"] is False and moved["project_modified"] is False
        assert moved["stale_outputs"]
        assert moved["candidate_revision"]==candidate["revision"]+1
        changed=client.get(url+"/data.json").json()
        assert changed["assets"][0]["position"] != candidate["assets"][0]["position"]
        assert validate(changed)["valid"]
        assert any(o["status"]=="stale" for o in changed["deliverables"])
        undo=client.post(url+"/undo",json={"source_revision":data["source_revision"]})
        assert undo.status_code==200,undo.text
        assert client.get(url+"/data.json").json()==candidate
        assert client.post(url+"/undo",json={"source_revision":data["source_revision"]}).status_code==409
        assert app.model==original
    finally:
        app.model=original
        app._general_cache=old_cache


def test_workbench_assets_and_navigation_sources_are_served_as_files():
    client=TestClient(app.app)
    html=client.get("/general")
    css=client.get("/general/workbench.css")
    js=client.get("/general/workbench.js")
    assert html.status_code==css.status_code==js.status_code==200
    assert 'id="workflowNav"' in html.text
    assert 'data-stage="brief"' in html.text and 'data-stage="deliver"' in html.text
    assert "workbench_ui" not in html.text  # routes are stable, file paths stay server-local
    assert "asset-pin" in css.text
    assert "showWorkbench" in js.text
    assert "refreshAssetOverlay" in js.text
    assert "submitAssetEdit" in js.text


def test_workbench_exports_reject_old_snapshot_even_with_same_candidate_revision(monkeypatch):
    client = TestClient(app.app)
    monkeypatch.setattr(app, "_general_cache", None)
    generated = client.post("/api/general/generate", json={"program": example("compact_72_brief"), "count": 1}).json()
    cand = generated["candidates"][0]
    cid, rev = cand["id"], generated["source_revision"]
    raw = client.get(f"/api/general/candidates/{cid}/data.json")
    comp = client.get("/api/general/compare").json()
    binding = {"source_revision": rev, "source_sha256": comp["source_sha256"], "snapshot": sha256(raw.content).hexdigest()}
    spatial = {"source_revision": rev, "source_sha256": generated["source_sha256"]}
    bundle = client.get("/general/spatial", params={**spatial, "details": True})
    assert bundle.status_code == 200 and bundle.headers["Cache-Control"] == "no-store"
    assert bundle.json() == {"snapshots": {cid: binding["snapshot"]}, "models": {cid: raw.json()}, "comparison": comp}
    assert generated["snapshots"] == bundle.json()["snapshots"]
    for name in ("proposal.html", "presentation.html", "plan.svg", "data.json"):
        artifact = client.get(f"/general/output/{cid}/{name}", params=binding)
        assert artifact.status_code == 200
        assert artifact.headers["X-Exhibit-Snapshot"] == binding["snapshot"]
        assert artifact.headers["X-Exhibit-Candidate-Revision"] == str(raw.json()["revision"])
        assert artifact.headers["X-Exhibit-Source-Revision"] == str(rev)
        if name.endswith(".html"):
            preview = client.get(f"/general/output/{cid}/{name}", params={**binding, "preview": 1})
            assert preview.status_code == 200
            assert all(preview.headers[key] == artifact.headers[key] for key in (
                "X-Exhibit-Source-Revision", "X-Exhibit-Candidate-Revision", "X-Exhibit-Snapshot"))
            assert preview.headers["Content-Security-Policy"] == "sandbox; script-src 'none'; frame-ancestors 'self'"
            assert "Content-Security-Policy" not in artifact.headers and "window.print()" in artifact.text
    changed = client.post(f"/api/general/candidates/{cid}/concepts/select", json={"source_revision": rev, "concept_id": cand["concepts"][0]["id"]})
    assert changed.status_code == 200
    selected_model = client.get(f"/api/general/candidates/{cid}/data.json").json()
    assert selected_model["revision"] == raw.json()["revision"]
    assert all(selected_model[key] == raw.json()[key] for key in ("site", "zones", "assets", "circulation"))
    # P107 persists the selected concept in program.concept_drafts. That changes
    # the input binding even though this candidate's geometry/revision is unchanged.
    current_spatial = {**spatial, "source_sha256": changed.json()["source_sha256"]}
    assert current_spatial["source_sha256"] != spatial["source_sha256"]
    assert client.get("/general/spatial", params=spatial).status_code == 409
    response = client.get("/general/spatial", params=current_spatial)
    assert response.status_code == 200, response.text
    current = response.json()
    assert current == {"snapshots": {cid: changed.json()["candidate_snapshot"]}}
    assert current["snapshots"] != generated["snapshots"]
    assert client.get(f"/general/output/{cid}/proposal.html", params=binding).status_code == 409
    assert client.get(f"/general/output/{cid}/presentation.html", params={**binding, "preview": 1}).status_code == 409
    current_binding = {**current_spatial, "snapshot": current["snapshots"][cid]}
    for name in ("proposal.html", "presentation.html", "plan.svg", "data.json"):
        # A fresh input binding must not allow an old candidate snapshot through.
        assert client.get(f"/general/output/{cid}/{name}",
                          params={**current_spatial, "snapshot": binding["snapshot"]}).status_code == 409
        artifact = client.get(f"/general/output/{cid}/{name}", params=current_binding)
        assert artifact.status_code == 200, artifact.text
        assert artifact.headers["X-Exhibit-Snapshot"] == current_binding["snapshot"]
        assert artifact.headers["X-Exhibit-Candidate-Revision"] == str(raw.json()["revision"])
        assert artifact.headers["X-Exhibit-Source-Revision"] == str(rev)
    replaced = client.post("/api/general/generate", json={"program": example("lshape_216"), "count": 1}).json()
    assert replaced["source_revision"] == rev and replaced["source_sha256"] != spatial["source_sha256"]
    assert client.get("/general/spatial", params={**spatial, "details": True}).status_code == 409
    assert client.get("/general/spatial", params={**current_spatial, "details": True}).status_code == 409


def test_human_bx_review_does_not_follow_stale_candidate_revision():
    from review_workflow import expert_review, AXES
    from planning_evidence import planning_review
    p=example("compact_72_brief")
    model=generate_layouts(p,1)["candidates"][0]["model"]
    scores={axis:3 for axis in AXES}
    reasons={axis:"Synthesized QA evidence only and not a real expert review." for axis in AXES}
    expert_review(model,"CON-FLOW","QA reviewer",scores,reasons,
                  "Re-review the changed spatial zone configuration in person.")
    model["selected_concept_id"]="CON-FLOW"
    assert "HUMAN_BX_ASSESSMENT_ONLY" in {x["code"] for x in planning_review(model)["findings"]}
    model["revision"]+=1
    assert "BX_REVIEW_PENDING" in {x["code"] for x in planning_review(model)["findings"]}
