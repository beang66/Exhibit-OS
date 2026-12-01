"""Re-open a saved .blend in a NEW Blender process and compare it with the source Spatial JSON.

blender --background FILE.blend --python-exit-code 1 --python verify_blend.py -- \
        --json DATA.json --candidate-id GEN-01 --sheet-id DS-GEN-01-xxxxxxxxxxxx --report REPORT.json

Generalised copy of the verified PJT-011 t_72f28044 checker (same checks, same tolerances); the GEN-01 literals
became arguments. Expectations are recomputed straight from the JSON, independent of the converter module.
Exit 1 when any check fails.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from footprint_check import compare_corners

EPS = 1e-5  # Blender stores vertex/location floats as float32 (~1e-6 at 10 m)
A = sys.argv[sys.argv.index("--") + 1:]
args = {A[i].lstrip("-"): A[i + 1] for i in range(0, len(A) - 1, 2)}
raw = open(args["json"], "rb").read()
doc = json.loads(raw.decode("utf-8"))
sha = hashlib.sha256(raw).hexdigest()
candidate_id = args.get("candidate-id", "")
sheet_id = args.get("sheet-id", "")

rows = []


def check(name, ok, detail="", **evidence):
    rows.append({"check": name, "ok": bool(ok), "detail": str(detail), **evidence})


def close(a, b, eps=EPS):
    return all(abs(x - y) <= eps for x, y in zip(a, b)) and len(a) == len(b)


bpy.context.view_layer.update()
scene = bpy.context.scene
check("scene unit system METRIC / METERS / scale 1.0",
      scene.unit_settings.system == "METRIC" and scene.unit_settings.length_unit == "METERS"
      and scene.unit_settings.scale_length == 1.0,
      "%s %s %s" % (scene.unit_settings.system, scene.unit_settings.length_unit, scene.unit_settings.scale_length))
check("scene src_revision == doc.revision (%s)" % doc["revision"], scene.get("src_revision") == doc["revision"], scene.get("src_revision"))
check("scene src_revision_label R%d" % doc["revision"], scene.get("src_revision_label") == "R%d" % doc["revision"], scene.get("src_revision_label"))
check("scene src_unit m", scene.get("src_unit") == "m")
check("scene src_data_sha256 == sha256(spatial json)", scene.get("src_data_sha256") == sha, sha)
check("scene src_candidate_id %s" % candidate_id, scene.get("src_candidate_id") == candidate_id, scene.get("src_candidate_id"))
check("scene src_sheet_id %s" % sheet_id, scene.get("src_sheet_id") == sheet_id, scene.get("src_sheet_id"))

site = doc["site"]
expected = {}  # id -> kind
expected[site["id"]] = "site"
for o in site["obstacles"]:
    expected[o["id"]] = "obstacle"
for o in site["entrances"]:
    expected[o["id"]] = "entrance"
for o in site["exits"]:
    expected[o["id"]] = "exit"
for z in doc["zones"]:
    expected[z["id"]] = "zone"
for a in doc["assets"]:
    expected[a["id"]] = "asset"
derived = {site["id"] + "__HEIGHT_REF"} if site.get("height_m") is not None else set()

ignore = args.get("ignore-prefix", "")  # a styled/rendered copy adds RIG_* objects (ground, lights, cameras, labels); sources must still match exactly
names = {o.name for o in bpy.data.objects if not (ignore and o.name.startswith(ignore))}
check("object set == source ids (+ derived height ref)", names == set(expected) | derived,
      "missing=%s extra=%s" % (sorted((set(expected) | derived) - names), sorted(names - set(expected) - derived)))


def world_xy(obj):
    return [tuple(round(c, 9) for c in (obj.matrix_world @ v.co)[:3]) for v in obj.data.vertices]


for sid, kind in expected.items():
    obj = bpy.data.objects.get(sid)
    if obj is None:
        check("%s exists" % sid, False, "source object is missing", object_id=sid)
        continue
    if kind in ("site", "obstacle", "zone", "asset") and obj.type != "MESH":
        check("%s is a mesh" % sid, False, obj.type, object_id=sid)
        continue
    p = {k: obj.get(k) for k in ("src_id", "src_kind", "src_revision", "src_unit", "src_data_sha256", "src_sheet_id")}
    check("%s provenance (id/kind/R%d/m/sha/sheet)" % (sid, doc["revision"]),
          p == {"src_id": sid, "src_kind": kind, "src_revision": doc["revision"], "src_unit": "m",
                "src_data_sha256": sha, "src_sheet_id": sheet_id}, p)
    check("%s scale == 1 and no modifiers" % sid, close(tuple(obj.scale), (1, 1, 1)) and len(obj.modifiers) == 0)
    if kind in ("site", "obstacle", "zone"):
        poly = (site["boundary"] if kind == "site" else
                next(o["polygon"] for o in site["obstacles"] if o["id"] == sid) if kind == "obstacle" else
                next(z["polygon"] for z in doc["zones"] if z["id"] == sid))
        got = world_xy(obj)
        ok = len(got) == len(poly) and all(close(g, (p[0], p[1], 0.0)) for g, p in zip(got, poly))
        check("%s world vertex coords == source polygon (m, z=0)" % sid, ok, "%s vs %s" % (got, poly))
        if kind == "obstacle":
            check("%s height unconfirmed, not invented (flat, no src_height_m)" % sid,
                  obj.get("src_height_status") == "unconfirmed" and "src_height_m" not in obj.keys()
                  and abs(obj.dimensions.z) < EPS, "dim.z=%s status=%s" % (obj.dimensions.z, obj.get("src_height_status")))
        if kind == "zone":
            zz = next(z for z in doc["zones"] if z["id"] == sid)
            check("%s intended_area_m2 preserved" % sid, abs(obj.get("src_intended_area_m2") - zz["intended_area_m2"]) < EPS)
    elif kind in ("entrance", "exit"):
        pt = next(o["point"] for o in site["entrances" if kind == "entrance" else "exits"] if o["id"] == sid)
        check("%s empty location == source point" % sid, obj.type == "EMPTY" and close(tuple(obj.location), (pt[0], pt[1], 0.0)),
              tuple(obj.location))
    elif kind == "asset":
        a = next(a for a in doc["assets"] if a["id"] == sid)
        w, d, h = a["dimensions_m"]
        check("%s location == position" % sid, close(tuple(obj.location), tuple(a["position"])), tuple(obj.location))
        check("%s rotation_z_deg == rotation_deg" % sid, abs(math.degrees(obj.rotation_euler.z) - a["rotation_deg"]) < 1e-5,
              math.degrees(obj.rotation_euler.z))
        check("%s dimensions == dimensions_m" % sid, close(tuple(obj.dimensions), (w, d, h)), tuple(obj.dimensions))
        vertices = world_xy(obj)
        check("%s mesh vertex count == 8" % sid, len(vertices) == 8, len(vertices), object_id=sid)
        check("%s finite world vertex coords" % sid,
              all(math.isfinite(c) for vertex in vertices for c in vertex), object_id=sid)
        zs = [v[2] for v in vertices]
        check("%s z span == [position.z, position.z+h]" % sid,
              bool(zs) and abs(min(zs) - a["position"][2]) < EPS and abs(max(zs) - a["position"][2] - h) < EPS,
              (min(zs), max(zs)) if zs else "empty mesh", object_id=sid)
        r = math.radians(a["rotation_deg"])
        corners = [(a["position"][0] + cx * math.cos(r) - cy * math.sin(r),
                          a["position"][1] + cx * math.sin(r) + cy * math.cos(r))
                         for cx in (-w / 2, w / 2) for cy in (-d / 2, d / 2)]
        got = list(dict.fromkeys((v[0], v[1]) for v in vertices))
        comparison = compare_corners(got, corners, EPS)
        ok = comparison.pop('ok')
        check("%s world footprint corners == source footprint (tol %g)" % (sid, EPS),
              ok, "%s vs %s" % (got, corners), object_id=sid, **comparison)
        check("%s src_dimensions_m / src_position props" % sid,
              json.loads(obj["src_dimensions_m"]) == [w, d, h] and json.loads(obj["src_position"]) == a["position"])

if derived:
    ref = bpy.data.objects.get(site["id"] + "__HEIGHT_REF")
    check("height ref wire spans z 0..site.height_m and is flagged derived",
          ref is not None and ref.get("src_kind") == "derived_reference" and abs(ref.dimensions.z - site["height_m"]) < EPS and ref.get("src_height_status") == "declared_unverified",
          "dim.z=%s" % ref.dimensions.z if ref else "derived height reference is missing")

# --- editability (in memory only; file is never saved) — needs at least one asset
editability = "not_required" if not doc["assets"] else "not_run_source_mismatch"
if doc["assets"] and all(row['ok'] for row in rows):
    editability = "checked"
    first = doc["assets"][0]
    a0 = bpy.data.objects[first["id"]]
    others = [a for a in doc["assets"][1:]]
    before = world_xy(a0)
    a0.location.x += 1.0
    bpy.context.view_layer.update()
    after = world_xy(a0)
    check("object-mode move edits %s only" % first["id"],
          all(abs(b[0] + 1 - c[0]) < EPS for b, c in zip(before, after))
          and all(close(tuple(bpy.data.objects[o["id"]].location), tuple(o["position"])) for o in others))
    check("provenance survives edit", a0.get("src_id") == first["id"] and a0.get("src_revision") == doc["revision"])
    a0.scale = (2, 1, 1)
    bpy.context.view_layer.update()
    check("scale edit changes dimensions (x doubles)", abs(a0.dimensions.x - 2 * first["dimensions_m"][0]) < EPS, a0.dimensions.x)
    bpy.context.view_layer.objects.active = a0
    a0.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(a0.data)
    bm.verts.ensure_lookup_table()
    z0 = bm.verts[4].co.z
    bm.verts[4].co.z += 0.5
    bmesh.update_edit_mesh(a0.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    check("edit-mode vertex edit applied", abs(a0.data.vertices[4].co.z - (z0 + 0.5)) < EPS, a0.data.vertices[4].co.z)

failed = [r for r in rows if not r["ok"]]
report = {"blender_version": bpy.app.version_string, "blend_file": bpy.data.filepath,
          "blend_sha256": hashlib.sha256(open(bpy.data.filepath, "rb").read()).hexdigest(),
          "data_json_sha256": sha, "total": len(rows), "failed": len(failed), "rows": rows,
          "editability": editability}
json.dump(report, open(args["report"], "w", encoding="utf-8"), ensure_ascii=False, indent=2, allow_nan=False)
print("VERIFY total=%d failed=%d" % (len(rows), len(failed)))
for r in failed:
    print("FAIL", r["check"], r["detail"])
sys.exit(1 if failed else 0)
