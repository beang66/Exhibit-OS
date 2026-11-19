"""Exhibit OS v0.7: conservative semantic CAD inspection + explicit geometric door review.

Only named closed footprint layers are understood. No wall/door/fire classification,
structural modification authorization or code compliance is inferred from DXF data.
"""
from __future__ import annotations

import copy
import io
from pathlib import Path

import ezdxf
from shapely.geometry import Polygon
from shapely.ops import unary_union

from dxf_io import DXFImportError, _vertices, parse_dxf_bytes

SEMANTIC_LAYERS = {"WALL", "COLUMN", "DOOR_OPENING"}


def _read(data: bytes):
    for codec in ("utf-8-sig", "cp1252"):
        try:
            return ezdxf.read(io.StringIO("\n".join(data.decode(codec).splitlines()) + "\n"))
        except (UnicodeDecodeError, ezdxf.DXFError):
            continue
    raise DXFImportError("Could not parse ASCII DXF; unsupported binary/encoding")


def _local(poly, origin, factor):
    return [[round((x - origin[0]) * factor, 7),
             round((y - origin[1]) * factor, 7)] for x, y in poly]


def inspect_cad_semantics(data: bytes, filename: str, units_override=None) -> dict:
    base = parse_dxf_bytes(data, filename=filename, units_override=units_override)
    doc = _read(data)
    site = Polygon(base["boundary"])
    origin = base["cad_origin"]
    factor = base["meters_per_dxf_unit"]
    walls, columns, doors = [], [], []
    for entity in doc.modelspace():
        layer = str(entity.dxf.layer).upper()
        if layer not in SEMANTIC_LAYERS:
            continue
        try:
            points = _local(_vertices(entity), origin, factor)
        except DXFImportError as exc:
            raise DXFImportError(f"{layer}: unsupported or open outline; expected a closed 2D polyline") from exc
        polygon = Polygon(points)
        if not polygon.is_valid or polygon.area < 0.0001 or len(polygon.interiors):
            raise DXFImportError(f"{layer}: invalid footprint")
        if not site.buffer(0.00001).covers(polygon):
            raise DXFImportError(f"{layer}: footprint lies outside site")
        if layer == "WALL":
            walls.append({"id": f"WALL-{len(walls)+1:03d}", "polygon": points})
        elif layer == "COLUMN":
            columns.append({"id": f"COL-{len(columns)+1:03d}", "polygon": points})
        else:
            doors.append({"id": f"OPEN-{len(doors)+1:03d}", "polygon": points})
    other = copy.deepcopy(base["obstacles"]) + columns
    solids = [(ob["id"], Polygon(ob["polygon"])) for ob in other + walls]
    for i, (aid, a) in enumerate(solids):
        for bid, b in solids[i+1:]:
            if a.intersection(b).area > 0.00001:
                raise DXFImportError(f"Overlapping blocking objects {aid} / {bid}; clean CAD footprints")
    candidates = []
    for door in doors:
        shape = Polygon(door["polygon"])
        owners = [w for w in walls if Polygon(w["polygon"]).intersection(shape).area > 0.00001]
        status = "ready_for_human_review"
        width = None
        owner = None
        reason = "Directly derived geometry, NOT an approved/usable door."
        if len(owners) != 1:
            status = "ambiguous_or_unmatched"
            reason = f"Door footprint intersects {len(owners)} wall footprints; revise layers"
        else:
            wall = owners[0]
            owner = wall["id"]
            solid = Polygon(wall["polygon"])
            cut = solid.difference(shape)
            # Splitting the wall into at least two pieces is a necessary condition
            # for a pass-through opening in our supported rectangular footprint case.
            bb = solid.bounds
            horizontal = (bb[2]-bb[0]) >= (bb[3]-bb[1])
            dbb = shape.bounds
            width = round((dbb[2]-dbb[0]) if horizontal else (dbb[3]-dbb[1]), 3)
            if (cut.geom_type != "MultiPolygon" or len(cut.geoms) < 2
                or not all(p.area > 0.00001 for p in cut.geoms)):
                status = "blocked_incomplete_cut"
                reason = "Opening does not cut through the entire wall thickness; redraw."
            elif width < 0.4:
                status = "narrow_unverified"
                reason = "Extracted conceptual opening width below 0.4m; redraw/check scale."
        candidates.append({
            "id": door["id"], "polygon": door["polygon"],
            "wall_id": owner, "estimated_clear_width_m": width,
            "status": status, "reason": reason,
            "human_accepted": False,
        })
    result = base | {
        "cad_semantics_version": "0.7",
        "walls": walls,
        "columns": columns,
        "door_candidates": candidates,
        "base_obstacles": other,
        "obstacles": other + walls,
        "review_required": True,
        "review_status": "pending_human_geometry_review",
        "unsupported_semantics": [
            "BLOCK/INSERT door symbols, swing arcs, wall LINE centerlines, BIM elements",
            "physical door swing, fire rating, structural wall, accessibility and legal egress",
        ],
        "note": "All wall footprints initially BLOCK circulation. Door cuts are only applied after explicit human geometrical review.",
    }
    return result


def finalize_cad_semantics(candidate: dict, accepted_door_ids: list[str]) -> dict:
    """Return a non-approved, corrected site candidate; do not change saved project."""
    choices = set(accepted_door_ids)
    if len(choices) != len(accepted_door_ids):
        raise DXFImportError("Duplicate selected door ID")
    available = {d["id"]: d for d in candidate["door_candidates"]}
    if any(x not in available for x in choices):
        raise DXFImportError("Unknown reviewed door ID")
    for did in choices:
        if available[did]["status"] != "ready_for_human_review":
            raise DXFImportError(f"{did}: door geometry cannot be accepted; redraw CAD")
    pieces = []
    for wall in candidate["walls"]:
        shape = Polygon(wall["polygon"])
        cuts = [Polygon(d["polygon"]) for d in candidate["door_candidates"]
                if d["id"] in choices and d["wall_id"] == wall["id"]]
        difference = shape.difference(unary_union(cuts)) if cuts else shape
        fragments = [difference] if difference.geom_type == "Polygon" else (
            list(difference.geoms) if difference.geom_type == "MultiPolygon" else [])
        if not fragments or any(not p.is_valid or p.area <= 0.00001 or len(p.interiors) for p in fragments):
            raise DXFImportError(f"{wall['id']}: invalid residual wall after reviewed openings")
        for n, fragment in enumerate(fragments, 1):
            pieces.append({"id": f"{wall['id']}-P{n:02d}",
                           "polygon": [[round(x,7),round(y,7)] for x,y in
                                       list(fragment.exterior.coords)[:-1]]})
    obstacles = copy.deepcopy(candidate["base_obstacles"]) + pieces
    result = {k: copy.deepcopy(candidate[k]) for k in (
        "format","filename","source_units","meters_per_dxf_unit","cad_origin",
        "boundary","area_m2","entrances","exits","layer_counts","verification_status")}
    result["obstacles"] = obstacles
    result["cad_review"] = {
        "version": "0.7", "state": "manually_reviewed_geometry_not_surveyed",
        "accepted_door_ids": sorted(choices),
        "rejected_door_ids": sorted(set(available) - choices),
        "wall_footprints": len(candidate["walls"]),
        "resulting_wall_fragments": len(pieces),
        "unsupported_semantics": copy.deepcopy(candidate["unsupported_semantics"]),
        "note": "Reviewer accepted only CAD footprint cuts, not legal clearance, fire rating, physical door or construction approval."
    }
    result["note"] = "DXF semantic footprints manually reviewed. Site remains unverified."
    return result
