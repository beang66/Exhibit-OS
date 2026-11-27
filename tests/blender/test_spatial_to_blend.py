"""Module unit checks. blender --background --factory-startup --python test_spatial_to_blend.py -- --json DATA.json"""
import copy
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blender_scripts"))
import spatial_to_blend as s2b  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
doc, sha = s2b.load_spatial(A[A.index("--json") + 1] if "--json" in A else A[1])
results = []


def case(name):
    def deco(fn):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            fn()
            results.append((name, True, ""))
        except Exception as exc:  # noqa: BLE001
            results.append((name, False, "%s: %s" % (type(exc).__name__, exc)))
        return fn
    return deco


def expect_raises(exc_type, d):
    try:
        s2b.build_scene(d, sha)
    except exc_type:
        assert len(bpy.data.objects) == 0, "partial scene left behind"
        return
    raise AssertionError("expected %s" % exc_type.__name__)


@case("builds 14 objects (13 source entities + 1 derived height ref)")
def _():
    made = s2b.build_scene(doc, sha, {"candidate_id": "GEN-01", "sheet_id": "X"})
    assert len(made) == 14 and len(bpy.data.objects) == 14, len(bpy.data.objects)


@case("object name == source id, every object has src_id/src_revision/src_unit")
def _():
    made = s2b.build_scene(doc, sha)
    for k, o in made.items():
        assert o.name == k and o["src_id"] == k and o["src_revision"] == doc["revision"] and o["src_unit"] == "m"


@case("missing geometry_unit -> SpatialUnitError, nothing built")
def _():
    d = copy.deepcopy(doc)
    d.pop("geometry_unit")
    expect_raises(s2b.SpatialUnitError, d)


@case("geometry_unit mm refused (no silent rescale)")
def _():
    d = copy.deepcopy(doc)
    d["geometry_unit"] = "mm"
    expect_raises(s2b.SpatialUnitError, d)


@case("duplicate ids refused")
def _():
    d = copy.deepcopy(doc)
    d["zones"][1]["id"] = d["zones"][0]["id"]
    expect_raises(s2b.SpatialError, d)


@case("obstacle height never invented")
def _():
    made = s2b.build_scene(doc, sha)
    for oid in ("COL-001", "WALL-001-P01", "WALL-001-P02"):
        o = made[oid]
        assert "src_height_m" not in o.keys() and o["src_height_status"] == "unconfirmed" and o.dimensions.z == 0.0


@case("site.height_m absent -> unconfirmed, no height-ref object, no default")
def _():
    d = copy.deepcopy(doc)
    d["site"].pop("height_m")
    made = s2b.build_scene(d, sha)
    assert len(made) == 13 and "SITE-001__HEIGHT_REF" not in made
    assert made["SITE-001"]["src_height_status"] == "unconfirmed" and "src_height_m" not in made["SITE-001"].keys()


@case("clockwise polygon keeps source vertex order, face points +Z")
def _():
    made = s2b.build_scene(doc, sha)
    bpy.context.view_layer.update()  # matrix_world is stale until the depsgraph runs
    z = made["Z01"]
    src = doc["zones"][0]["polygon"]
    got = [tuple(z.matrix_world @ v.co)[:2] for v in z.data.vertices]
    assert all(abs(g[0] - s[0]) < 1e-5 and abs(g[1] - s[1]) < 1e-5 for g, s in zip(got, src))
    assert z.data.polygons[0].normal.z > 0


@case("scene units metric / metre / 1.0")
def _():
    s2b.build_scene(doc, sha)
    u = bpy.context.scene.unit_settings
    assert (u.system, u.length_unit, u.scale_length) == ("METRIC", "METERS", 1.0)


bad = [r for r in results if not r[1]]
for n, ok, d in results:
    print("UNIT", "PASS" if ok else "FAIL", n, d)
print("UNIT_SUMMARY total=%d failed=%d" % (len(results), len(bad)))
sys.exit(1 if bad else 0)
