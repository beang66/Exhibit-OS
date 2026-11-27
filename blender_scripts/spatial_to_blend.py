"""Spatial JSON (geometry_unit m, local_xy_m_z_up) -> editable Blender scene.

Runs inside Blender's bundled Python (``import bpy``). No add-ons, no materials,
no lights, no cameras, no render settings: geometry + provenance only.

Rules
- Blender unit == metre, scale_length 1.0; coordinates are copied, never rescaled.
- One Blender object per source entity, object name == source id. Plain meshes /
  empties, scale 1, no modifiers, so every object is editable on its own.
- Provenance is stored as custom properties on every object and on the scene
  (src_id, src_kind, src_revision, src_unit, src_data_sha256, ...).
- Unconfirmed values are not invented: obstacles carry no height in the source,
  so they are flat footprints with ``src_height_status = "unconfirmed"`` and no
  ``src_height_m`` property.
"""
import hashlib
import json
import math

import bpy

MODULE_VERSION = "1.0"
HEIGHT_REF_SUFFIX = "__HEIGHT_REF"

COLORS = {
    "site": (0.55, 0.55, 0.55, 1.0),
    "site_height_ref": (0.55, 0.55, 0.55, 1.0),
    "obstacle": (0.15, 0.15, 0.15, 1.0),
    "zone": {"Z01": (0.55, 0.75, 0.95, 1.0), "Z02": (0.60, 0.88, 0.65, 1.0),
             "Z03": (0.98, 0.80, 0.50, 1.0), "Z04": (0.85, 0.70, 0.95, 1.0),
             "Z05": (0.95, 0.65, 0.65, 1.0)},
    "asset": (0.90, 0.30, 0.20, 1.0),
    "entrance": (0.10, 0.70, 0.20, 1.0),
    "exit": (0.10, 0.30, 0.90, 1.0),
}


class SpatialError(ValueError):
    pass


class SpatialUnitError(SpatialError):
    pass


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_spatial(path):
    """Return (document, sha256-of-raw-bytes)."""
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def validate_document(doc):
    if doc.get("geometry_unit") != "m":
        raise SpatialUnitError(
            "geometry_unit must be exactly 'm' (got %r); refusing to guess a unit" % doc.get("geometry_unit"))
    if doc.get("coordinate_system") != "local_xy_m_z_up":
        raise SpatialError("coordinate_system must be 'local_xy_m_z_up' (got %r)" % doc.get("coordinate_system"))
    rev = doc.get("revision")
    if not isinstance(rev, int) or isinstance(rev, bool) or rev < 1:
        raise SpatialError("revision must be a positive integer (got %r)" % (rev,))
    site = doc.get("site") or {}
    if len(site.get("boundary") or []) < 3:
        raise SpatialError("site.boundary needs at least 3 points")
    ids = [site.get("id")]
    ids += [o["id"] for o in site.get("obstacles", [])]
    ids += [o["id"] for o in site.get("entrances", [])]
    ids += [o["id"] for o in site.get("exits", [])]
    ids += [z["id"] for z in doc.get("zones", [])]
    ids += [a["id"] for a in doc.get("assets", [])]
    if any(not i for i in ids):
        raise SpatialError("every entity needs an id")
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise SpatialError("duplicate entity ids: %s" % dup)
    for a in doc.get("assets", []):
        if len(a.get("dimensions_m") or []) != 3 or len(a.get("position") or []) != 3:
            raise SpatialError("asset %s needs 3-component position and dimensions_m" % a["id"])
        if any(float(d) <= 0 for d in a["dimensions_m"]):
            raise SpatialError("asset %s has non-positive dimension" % a["id"])


def _prop(obj, key, value):
    if isinstance(value, (dict, list, tuple)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    obj[key] = value


def _provenance(obj, ctx, kind, src_id, **extra):
    base = {
        "src_id": src_id,
        "src_kind": kind,
        "src_revision": ctx["revision"],
        "src_revision_label": "R%d" % ctx["revision"],
        "src_unit": "m",
        "src_coordinate_system": ctx["doc"]["coordinate_system"],
        "src_schema_version": str(ctx["doc"].get("schema_version", "")),
        "src_lifecycle": str(ctx["doc"].get("lifecycle", "")),
        "src_project_id": str(ctx["doc"].get("project_id", "")),
        "src_case_id": str(ctx["doc"].get("case_id", "")),
        "src_data_sha256": ctx["sha256"],
        "src_candidate_id": ctx["meta"].get("candidate_id", ""),
        "src_sheet_id": ctx["meta"].get("sheet_id", ""),
        "src_approval": "unapproved synthetic concept; not survey / permit / construction approval",
    }
    base.update(extra)
    for k, v in base.items():
        _prop(obj, k, v)


def _collection(scene, name):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if col.name not in scene.collection.children:
        scene.collection.children.link(col)
    return col


def _polygon_object(name, pts, col, color, z=0.0, wire=False, in_front=False):
    xs = [float(p[0]) for p in pts]
    ys = [float(p[1]) for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    verts = [(float(p[0]) - cx, float(p[1]) - cy, 0.0) for p in pts]
    area2 = sum(xs[i] * ys[(i + 1) % len(pts)] - xs[(i + 1) % len(pts)] * ys[i] for i in range(len(pts)))
    face = list(range(len(pts)))
    if area2 < 0:  # keep vertex order identical to source; only orient the face up
        face.reverse()
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], [face])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (cx, cy, z)
    obj.color = color
    if wire:
        obj.display_type = "WIRE"
    obj.show_in_front = in_front
    col.objects.link(obj)
    return obj, abs(area2) / 2.0


def _box_object(name, w, d, h, loc, rot_deg, col, color):
    verts = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),
             (-w / 2, -d / 2, h), (w / 2, -d / 2, h), (w / 2, d / 2, h), (-w / 2, d / 2, h)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = (0.0, 0.0, math.radians(rot_deg))
    obj.color = color
    col.objects.link(obj)
    return obj


def _empty(name, point, col, color, display="PLAIN_AXES", size=0.5):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = display
    obj.empty_display_size = size
    obj.location = (float(point[0]), float(point[1]), 0.0)
    obj.color = color
    col.objects.link(obj)
    return obj


def setup_scene_units(scene):
    us = scene.unit_settings
    us.system = "METRIC"
    us.length_unit = "METERS"
    us.scale_length = 1.0


def build_scene(doc, sha256, meta=None, scene=None):
    """Create all objects in `scene` (default: bpy.context.scene). Returns {id: object}."""
    validate_document(doc)
    meta = dict(meta or {})
    scene = scene or bpy.context.scene
    setup_scene_units(scene)
    ctx = {"doc": doc, "revision": doc["revision"], "sha256": sha256, "meta": meta}
    site = doc["site"]
    made = {}

    c_site = _collection(scene, "SITE")
    c_obs = _collection(scene, "OBSTACLES")
    c_zone = _collection(scene, "ZONES")
    c_asset = _collection(scene, "ASSETS")
    c_pts = _collection(scene, "ENTRANCES_EXITS")

    # --- site boundary (wire so coplanar zone faces do not z-fight)
    obj, area = _polygon_object(site["id"], site["boundary"], c_site, COLORS["site"], wire=True)
    height = site.get("height_m")
    _provenance(obj, ctx, "site", site["id"],
                src_polygon=site["boundary"], src_area_m2=area,
                src_nominal_area_m2=site.get("nominal_area_m2", 0.0),
                src_site_status=str(site.get("status", "")), src_evidence=str(site.get("evidence", "")),
                src_height_status=("declared_unverified" if height is not None else "unconfirmed"))
    if height is not None:
        _prop(obj, "src_height_m", float(height))
    made[site["id"]] = obj

    # --- derived height reference (only when the source states height_m)
    if height is not None:
        name = site["id"] + HEIGHT_REF_SUFFIX
        xs = [p[0] for p in site["boundary"]]
        ys = [p[1] for p in site["boundary"]]
        x0, x1, y0, y1, h = min(xs), max(xs), min(ys), max(ys), float(height)
        verts = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0), (x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
                                 (0, 4), (1, 5), (2, 6), (3, 7)], [])
        mesh.update()
        ref = bpy.data.objects.new(name, mesh)
        ref.color = COLORS["site_height_ref"]
        c_site.objects.link(ref)
        _provenance(ref, ctx, "derived_reference", name, src_derived_from=site["id"] + ".height_m",
                    src_height_m=h, src_height_status="declared_unverified",
                    src_note="wire envelope = bounding box of boundary x site.height_m; not a modelled ceiling")
        made[name] = ref

    # --- obstacles (no height in source -> flat footprint, height unconfirmed)
    for ob in site.get("obstacles", []):
        obj, area = _polygon_object(ob["id"], ob["polygon"], c_obs, COLORS["obstacle"], in_front=True)
        _provenance(obj, ctx, "obstacle", ob["id"], src_polygon=ob["polygon"], src_area_m2=area,
                    src_height_status="unconfirmed",
                    src_note="source gives footprint only; height not stated and not filled in")
        made[ob["id"]] = obj

    # --- entrances / exits
    for kind, key in (("entrance", "entrances"), ("exit", "exits")):
        for row in site.get(key, []):
            obj = _empty(row["id"], row["point"], c_pts, COLORS[kind], display="SPHERE" if kind == "entrance" else "CUBE")
            _provenance(obj, ctx, kind, row["id"], src_point=row["point"], src_status=str(row.get("status", "")),
                        src_height_status="not_applicable_point")
            made[row["id"]] = obj

    # --- zones (flat floor areas)
    for z in doc.get("zones", []):
        obj, area = _polygon_object(z["id"], z["polygon"], c_zone, COLORS["zone"].get(z["id"], (0.7, 0.7, 0.7, 1.0)))
        _provenance(obj, ctx, "zone", z["id"], src_polygon=z["polygon"], src_area_m2=area,
                    src_intended_area_m2=float(z.get("intended_area_m2", 0.0)), src_name=str(z.get("name", "")),
                    src_code=str(z.get("code", "")), src_message=str(z.get("message", "")),
                    src_evidence_status=str(z.get("evidence_status", "")), src_height_status="not_applicable_floor_area")
        made[z["id"]] = obj

    # --- assets (boxes: base centre at position, rotation about Z, size dimensions_m)
    for a in doc.get("assets", []):
        w, d, h = (float(v) for v in a["dimensions_m"])
        loc = tuple(float(v) for v in a["position"])
        obj = _box_object(a["id"], w, d, h, loc, float(a.get("rotation_deg", 0)), c_asset, COLORS["asset"])
        _provenance(obj, ctx, "asset", a["id"], src_position=list(loc), src_rotation_deg=float(a.get("rotation_deg", 0)),
                    src_dimensions_m=[w, d, h], src_height_m=h, src_height_status="stated_by_source",
                    src_name=str(a.get("name", "")), src_zone_id=str(a.get("zone_id", "")),
                    src_type=str(a.get("type", "")), src_status=str(a.get("status", "")),
                    src_service_clearance_m=float(a.get("service_clearance_m", 0.0)),
                    src_evidence=str(a.get("evidence", "")))
        made[a["id"]] = obj

    # --- scene-level provenance
    for k, v in (("src_revision", doc["revision"]), ("src_revision_label", "R%d" % doc["revision"]),
                 ("src_unit", "m"), ("src_data_sha256", sha256), ("src_project_id", str(doc.get("project_id", ""))),
                 ("src_case_id", str(doc.get("case_id", ""))), ("src_candidate_id", meta.get("candidate_id", "")),
                 ("src_sheet_id", meta.get("sheet_id", "")), ("src_schema_version", str(doc.get("schema_version", ""))),
                 ("src_lifecycle", str(doc.get("lifecycle", ""))), ("converter", "spatial_to_blend %s" % MODULE_VERSION),
                 ("src_entity_count", len(made)),
                 ("src_not_modelled", "circulation nodes/edges, materials, lights, camera, render"),
                 ("src_approval", "unapproved synthetic concept; not survey / permit / construction approval")):
        _prop(scene, k, v)
    return made


def setup_view3d_defaults():
    """Best effort: solid shading by object colour + oblique view framing the 12x10 m site. Returns bool."""
    applied = False
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            for space in area.spaces:
                if space.type != "VIEW_3D":
                    continue
                space.shading.type = "SOLID"
                space.shading.color_type = "OBJECT"
                space.overlay.show_floor = False
                r3d = space.region_3d
                r3d.view_perspective = "PERSP"
                from mathutils import Euler
                r3d.view_rotation = Euler((math.radians(58), 0.0, math.radians(-28)), "XYZ").to_quaternion()
                r3d.view_location = (6.0, 5.0, 0.5)
                r3d.view_distance = 24.0
                applied = True
    return applied


def build_blend(json_path, out_blend, meta=None):
    """Fresh empty scene -> build -> save. Returns summary dict."""
    doc, sha = load_spatial(json_path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = build_scene(doc, sha, meta)
    view = setup_view3d_defaults()
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), check_existing=False)
    return {"objects": sorted(made), "view3d_defaults_applied": view, "data_sha256": sha,
            "revision": doc["revision"], "blend": str(out_blend)}
