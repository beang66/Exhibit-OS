"""v0.7: editable geometric door-opening review from hypothetical CAD layers."""
from __future__ import annotations

import copy
from pathlib import Path

import ezdxf
import pytest
from fastapi.testclient import TestClient
from shapely.geometry import Polygon

import app
from cad_semantics import inspect_cad_semantics, finalize_cad_semantics
from dxf_io import DXFImportError


def fixture(tmp_path: Path, *, incomplete=False, unsupported=False, offset=100000):
    doc=ezdxf.new("R2010")
    doc.header["$INSUNITS"]=4  # mm
    for layer in ["SITE_BOUNDARY","WALL","COLUMN","DOOR_OPENING","ENTRANCE","EXIT"]:
        doc.layers.new(layer)
    ms=doc.modelspace()
    ox=offset;oy=offset*2
    def points(seq): return [(ox+x*1000,oy+y*1000) for x,y in seq]
    def closed(layer,coords):
        ms.add_lwpolyline(points(coords),close=True,dxfattribs={"layer":layer})
    closed("SITE_BOUNDARY",[[0,0],[12,0],[12,10],[0,10]])
    if unsupported:
        ms.add_line(points([[0,4.8]])[0],points([[12,4.8]])[0],dxfattribs={"layer":"WALL"})
    else:
        closed("WALL",[[0,4.8],[12,4.8],[12,5.2],[0,5.2]])
    closed("COLUMN",[[2,2],[2.5,2],[2.5,2.5],[2,2.5]])
    dy1,dy2=(4.9,5.1) if incomplete else (4.7,5.3)
    closed("DOOR_OPENING",[[5.2,dy1],[6.8,dy1],[6.8,dy2],[5.2,dy2]])
    ms.add_point(points([[0,2]])[0],dxfattribs={"layer":"ENTRANCE"})
    ms.add_point(points([[12,8]])[0],dxfattribs={"layer":"EXIT"})
    path=tmp_path/"synthetic_wall_door.dxf"
    doc.saveas(path)
    return path.read_bytes()


def test_wall_stays_blocking_until_door_explicitly_accepted(tmp_path):
    candidate=inspect_cad_semantics(fixture(tmp_path),"fictional.dxf")
    assert candidate["area_m2"]==120
    assert candidate["cad_origin"]==[100000,200000]
    assert len(candidate["walls"])==1
    assert len(candidate["columns"])==1
    assert candidate["door_candidates"][0]["status"]=="ready_for_human_review"
    assert candidate["door_candidates"][0]["estimated_clear_width_m"]==1.6
    assert len(candidate["obstacles"])==2 # column + intact wall
    closed=finalize_cad_semantics(candidate,[])
    assert len(closed["obstacles"])==2
    assert closed["cad_review"]["accepted_door_ids"]==[]
    opened=finalize_cad_semantics(candidate,["OPEN-001"])
    assert len(opened["obstacles"])==3
    assert len(opened["cad_review"]["accepted_door_ids"])==1
    before=Polygon(candidate["walls"][0]["polygon"]).area
    after=sum(Polygon(x["polygon"]).area for x in opened["obstacles"] if x["id"].startswith("WALL"))
    assert after == pytest.approx(before - 1.6*0.4,abs=1e-4)
    assert candidate["door_candidates"][0]["human_accepted"] is False
    assert candidate["verification_status"]=="drawing_imported_unverified"


def test_partial_width_door_remains_an_unpassable_wall(tmp_path):
    result=inspect_cad_semantics(fixture(tmp_path,incomplete=True),"fictional.dxf")
    assert result["door_candidates"][0]["status"]=="blocked_incomplete_cut"
    with pytest.raises(DXFImportError,match="cannot be accepted"):
        finalize_cad_semantics(result,["OPEN-001"])
    closed=finalize_cad_semantics(result,[])
    assert any(item["id"].startswith("WALL") for item in closed["obstacles"])


def test_unknown_or_duplicate_review_selection_is_rejected(tmp_path):
    result=inspect_cad_semantics(fixture(tmp_path),"fixture.dxf")
    for ids in [["NO-SUCH-OPENING"],["OPEN-001","OPEN-001"]]:
        with pytest.raises(DXFImportError):
            finalize_cad_semantics(result,ids)


def test_do_not_silently_skip_unsupported_wall_layer_entity(tmp_path):
    with pytest.raises(DXFImportError,match="WALL"):
        inspect_cad_semantics(fixture(tmp_path,unsupported=True),"fixture.dxf")


def test_api_two_step_inspection_and_review_never_mutate_project(tmp_path,monkeypatch):
    client=TestClient(app.app)
    snapshot=copy.deepcopy(app.model)
    raw=fixture(tmp_path)
    result=client.post("/api/general/dxf/inspect",files={"file":("fictional.dxf",raw,"application/dxf")},data={"units":"auto"})
    assert result.status_code==200,result.text
    inspected=result.json()
    assert inspected["approved"] is False
    assert inspected["candidate"]["door_candidates"][0]["human_accepted"] is False
    assert app.model==snapshot
    bad=client.post("/api/general/dxf/review",json={"token":"a"*64,"accepted_door_ids":["OPEN-001"]})
    assert bad.status_code==409
    ok=client.post("/api/general/dxf/review",json={"token":inspected["token"],"accepted_door_ids":["OPEN-001"]})
    assert ok.status_code==200,ok.text
    assert ok.json()["approved"] is False
    assert ok.json()["project_modified"] is False
    assert ok.json()["candidate"]["cad_review"]["accepted_door_ids"]==["OPEN-001"]
    assert len(ok.json()["candidate"]["obstacles"])==3
    assert app.model==snapshot
    page=client.get("/general").text
    assert "acceptCadReview" in page
    assert "cadReviewPanel" in page


def test_legacy_dxf_without_semantic_layers_needs_no_invented_doors():
    path=Path(app.__file__).parent/"examples"/"lshape_216_sample.dxf"
    inspected=inspect_cad_semantics(path.read_bytes(),path.name)
    assert inspected["walls"]==[]
    assert inspected["door_candidates"]==[]
    assert len(finalize_cad_semantics(inspected,[])["obstacles"])==2

def test_closed_wall_blocks_routes_but_reviewed_opening_allows_plans(tmp_path):
    import json
    from general_layout import FeasibilityError, generate_layouts
    spec=json.loads((Path(app.__file__).parent/"examples"/"rectangle_120.json").read_text(encoding="utf-8"))
    source=inspect_cad_semantics(fixture(tmp_path),"synthetic.dxf")
    blocked=finalize_cad_semantics(source,[])
    spec["site"].update({k:blocked[k] for k in ("boundary","obstacles","entrances","exits")})
    with pytest.raises(FeasibilityError) as err:
        generate_layouts(spec, count=1)
    assert err.value.code=="NO_FEASIBLE_LAYOUT"
    assert any(item["code"] in ("PATH_DISCONNECTED","ZONE_INACCESSIBLE","NO_WALKABLE_SPACE")
               for item in err.value.details["rejected"])
    opened=finalize_cad_semantics(source,["OPEN-001"])
    spec["site"].update({k:opened[k] for k in ("boundary","obstacles","entrances","exits")})
    planned=generate_layouts(spec,count=2)
    assert len(planned["candidates"])==2
    assert all(x["report"]["valid"] for x in planned["candidates"])

def test_legacy_endpoint_must_not_silently_ignore_wall_and_door_layers(tmp_path):
    client=TestClient(app.app)
    response=client.post("/api/site/dxf/inspect",
        files={"file":("wall_example.dxf",fixture(tmp_path),"application/dxf")},
        data={"units":"auto"})
    assert response.status_code==409
    assert "CAD review" in response.text
    assert app.site_candidate is None

def test_review_evidence_remains_visible_in_html_proposal(tmp_path):
    import json
    from general_layout import generate_layouts
    from html_export import report_html
    spec=json.loads((Path(app.__file__).parent/"examples"/"rectangle_120.json").read_text(encoding="utf-8"))
    raw=inspect_cad_semantics(fixture(tmp_path),"synthetic.dxf")
    reviewed=finalize_cad_semantics(raw,["OPEN-001"])
    spec["site"].update({k:reviewed[k] for k in ("boundary","obstacles","entrances","exits")})
    spec["site"]["cad_review"]=reviewed["cad_review"]
    spec["site"]["evidence"]="synthetic.dxf; reviewed geometry only"
    result=generate_layouts(spec,count=1)
    model=result["candidates"][0]["model"]
    html=report_html(model)
    assert "CAD 벽·개구부 검토 이력" in html
    assert "OPEN-001" in html
    assert "synthetic.dxf" in html
    assert "피난" in html
