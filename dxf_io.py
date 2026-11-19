"""Conservative CAD ingestion for Exhibit OS.

Reads simple closed 2D polylines from named layers; imports never imply site survey,
code compliance or permission to overwrite the current spatial design.
"""
from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import ezdxf
from shapely.geometry import Polygon

from engine import validate, impacted_outputs
import copy

METERS_PER_UNIT = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0, 14: 0.1}
NAME_TO_METERS = {"m": 1.0, "mm": 0.001, "cm": 0.01, "ft": 0.3048, "in": 0.0254, "dm": 0.1}
MAX_DXF_BYTES = 8_000_000

class DXFImportError(ValueError):
    pass


def _vertices(entity: Any) -> list[list[float]]:
    if entity.dxftype() == "LWPOLYLINE":
        if not entity.closed:
            raise DXFImportError(f"Open polyline on layer {entity.dxf.layer}; close its outline")
        return [[float(p[0]), float(p[1])] for p in entity.get_points("xy")]
    if entity.dxftype() == "POLYLINE" and entity.is_2d_polyline:
        if not entity.is_closed:
            raise DXFImportError(f"Open polyline on layer {entity.dxf.layer}; close its outline")
        return [[float(v.dxf.location.x), float(v.dxf.location.y)] for v in entity.vertices]
    raise DXFImportError(f"Unsupported outline entity {entity.dxftype()} (use closed 2D LWPOLYLINE)")


def _point(entity: Any) -> list[float]:
    kind = entity.dxftype()
    if kind == "POINT":
        p = entity.dxf.location
    elif kind == "CIRCLE":
        p = entity.dxf.center
    elif kind == "INSERT":
        p = entity.dxf.insert
    else:
        raise DXFImportError(f"Marker must be POINT, CIRCLE or INSERT; got {kind}")
    return [float(p.x), float(p.y)]


def parse_dxf_bytes(data: bytes, *, filename: str = "uploaded.dxf", units_override: str | None = None) -> dict:
    if len(data) > MAX_DXF_BYTES:
        raise DXFImportError("File exceeds the 8 MB prototype safety limit")
    try:
        doc = ezdxf.read(io.StringIO("\n".join(data.decode("utf-8-sig").splitlines()) + "\n"))
    except (UnicodeDecodeError, ezdxf.DXFError) as ex:
        # Many older DXFs are CP949/CP1252; only use a conservative fallback.
        try:
            doc = ezdxf.read(io.StringIO("\n".join(data.decode("cp1252").splitlines()) + "\n"))
        except Exception as second:
            raise DXFImportError(f"Could not read ASCII DXF: {ex}") from second
    units_code = int(doc.header.get("$INSUNITS", 0))
    if units_override is not None:
        if units_override not in NAME_TO_METERS:
            raise DXFImportError("Unit override must be one of m, mm, cm, dm, ft, in")
        factor = NAME_TO_METERS[units_override]
        unit_source = f"override {units_override}"
    else:
        if units_code not in METERS_PER_UNIT:
            raise DXFImportError(f"DXF $INSUNITS={units_code} unsupported/undefined; specify units explicitly")
        factor = METERS_PER_UNIT[units_code]
        unit_source = f"DXF $INSUNITS={units_code}"

    boundaries, obstacles, entrances, exits = [], [], [], []
    layer_count: dict[str,int] = {}
    for ent in doc.modelspace():
        name = ent.dxf.layer.upper()
        layer_count[name] = layer_count.get(name,0)+1
        if name == "SITE_BOUNDARY":
            boundaries.append(_vertices(ent))
        elif name == "OBSTACLE":
            obstacles.append(_vertices(ent))
        elif name == "ENTRANCE":
            entrances.append(_point(ent))
        elif name == "EXIT":
            exits.append(_point(ent))
    if len(boundaries) != 1:
        raise DXFImportError(f"Exactly one closed SITE_BOUNDARY polyline is required; found {len(boundaries)}")
    if not entrances or not exits:
        raise DXFImportError("At least one ENTRANCE marker and one EXIT marker required")

    source_boundary = Polygon(boundaries[0])
    if not source_boundary.is_valid or source_boundary.area <= 0:
        raise DXFImportError("Site outline is self-intersecting or has zero area")
    minx,miny,maxx,maxy = source_boundary.bounds
    # Keep local coordinates stable regardless of the CAD global project origin.
    def transform(points):
        return [[round((x-minx)*factor, 6), round((y-miny)*factor,6)] for x,y in points]
    boundary=transform(boundaries[0])
    site=Polygon(boundary)
    obs=[]
    for n,poly in enumerate(obstacles,1):
        shp=Polygon(transform(poly))
        if not shp.is_valid or shp.area <= 0 or not site.covers(shp):
            raise DXFImportError(f"Obstacle {n} invalid or outside site boundary")
        obs.append({"id":f"OBS-DXF-{n:03d}","polygon":transform(poly)})
    def markers(points,prefix):
        result=[]
        for i,p in enumerate(points,1):
            t=transform([p])[0]
            from shapely.geometry import Point
            if not site.buffer(0.001).covers(Point(t)):
                raise DXFImportError(f"{prefix} marker outside site boundary")
            result.append({"id":f"{prefix}-DXF-{i:03d}","point":t,"status":"drawing_imported_unverified"})
        return result
    return {
        "format":"exhibit-os-dxf-site-candidate/0.3",
        "filename":Path(filename).name,
        "source_units":unit_source,
        "meters_per_dxf_unit":factor,
        "cad_origin":[round(minx,6),round(miny,6)],
        "boundary":boundary,
        "area_m2":round(site.area,6),
        "obstacles":obs,
        "entrances":markers(entrances,"ENT"),
        "exits":markers(exits,"EXIT"),
        "layer_counts":layer_count,
        "verification_status":"drawing_imported_unverified",
        "note":"CAD geometry imported; still requires scale, survey, access and professional safety verification",
    }


def apply_site_candidate(model: dict, candidate: dict, reason: str) -> tuple[dict,dict]:
    if candidate.get("format") != "exhibit-os-dxf-site-candidate/0.3":
        raise DXFImportError("Unsupported or missing site candidate format")
    new=copy.deepcopy(model)
    before=new["site"]
    site=new["site"]
    site["boundary"] = candidate["boundary"]
    site["nominal_area_m2"] = candidate["area_m2"]
    site["obstacles"] = candidate["obstacles"]
    site["entrances"] = candidate["entrances"]
    site["exits"] = candidate["exits"]
    site["status"] = "drawing_imported_unverified"
    site["evidence"] = "DXF geometry imported, not survey-approved: " + candidate["filename"]
    new["lifecycle"] = "concept_unapproved"
    new["revision"] += 1
    # A changed site may invalidate every space-dependent output, even if its
    # dependency declarations did not explicitly list SITE-001.
    impacted=sorted(d["id"] for d in new["deliverables"])
    for delivery in new["deliverables"]:
        if delivery["id"] in impacted:
            delivery["status"]="stale"
    new["revisions"].append({"revision":new["revision"],"kind":"dxf_import", "reason":reason,
                             "before_site_status":before["status"],"filename":candidate["filename"],
                             "impacted_outputs":impacted,"approval":"unapproved"})
    # Import never blindly approves old zones; gaps and collisions will be reported.
    report=validate(new)
    return new,{"revision":new["revision"],"stale_outputs":impacted,
                "new_area_m2":candidate["area_m2"],"validation":report}


def make_example_dxf(target: Path):
    """An explicitly fictional geometry fixture for import regression tests."""
    doc=ezdxf.new("R2010",setup=True)
    doc.header["$INSUNITS"]=4  # millimeters
    for name in ["SITE_BOUNDARY","OBSTACLE","ENTRANCE","EXIT"]:
        doc.layers.new(name)
    m=doc.modelspace()
    ox,oy=130000,330000
    def xy(a): return [(ox+x*1000,oy+y*1000) for x,y in a]
    m.add_lwpolyline(xy([[0,0],[20,0],[20,15],[0,15]]),close=True,dxfattribs={"layer":"SITE_BOUNDARY"})
    m.add_lwpolyline(xy([[4.6,12.3],[5.1,12.3],[5.1,12.8],[4.6,12.8]]),close=True,dxfattribs={"layer":"OBSTACLE"})
    m.add_point((ox,oy+7500),dxfattribs={"layer":"ENTRANCE"})
    m.add_point((ox+20000,oy+7500),dxfattribs={"layer":"EXIT"})
    doc.saveas(target)
    return target

if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("dxf",nargs="?")
    cli.add_argument("--units",choices=list(NAME_TO_METERS))
    cli.add_argument("--out",default="site_candidate.json")
    cli.add_argument("--sample",action="store_true")
    a=cli.parse_args()
    if a.sample:
        path=make_example_dxf(Path(a.dxf or "example_assumed_site.dxf"))
        print(f"Created synthetic test fixture: {path}")
    else:
        if not a.dxf:cli.error("Provide a DXF filename")
        candidate=parse_dxf_bytes(Path(a.dxf).read_bytes(),filename=a.dxf,units_override=a.units)
        Path(a.out).write_text(json.dumps(candidate,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps({"site_area_m2":candidate["area_m2"],"obstacles":len(candidate["obstacles"]),"out":a.out},ensure_ascii=False))
