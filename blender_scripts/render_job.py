"""Style + render a verified Exhibit OS .blend (runs inside Blender's Python).

blender --background --factory-startup --python-exit-code 1 SOURCE.blend --python render_job.py -- \
        --presets render_presets.json --preset draft --out-dir DIR --stem STEM --report REPORT.json \
        [--save-styled STYLED.blend] [--views iso,top,front,entrance] [--sha256 SPATIAL_JSON_SHA256] \
        [--entrance-id SOURCE_ID --entrance-basis explicit|legacy_first_pair|legacy_graph_match]

Non-destructive: SOURCE.blend is only read. Source objects (everything that already exists in the file) keep their
name, location, rotation, scale, dimensions, mesh vertices and ``src_*`` custom properties; this job proves it by
comparing a before/after snapshot (exit 4 on any difference). It only adds
  * materials (data-driven: ``material_rules`` in the presets file; unmatched objects stay unstyled),
  * ``RIG_*`` objects: ground plane, entrance/exit markers, ID labels, lights, cameras, caption text,
  * scene render settings.
Heights that the Spatial JSON does not state are never filled in: flat objects stay flat (z = 0).

Exit codes: 0 ok · 2 bad arguments/preset · 4 source object changed · 5 a render failed.
"""
import hashlib
import json
import math
import os
import sys
import time

import bpy
import numpy as np  # bundled with Blender
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

RIG = "RIG_"
EXIT_ARGS, EXIT_SOURCE_CHANGED, EXIT_RENDER = 2, 4, 5
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
args = {A[i].lstrip("-"): A[i + 1] for i in range(0, len(A) - 1, 2)}


def fail(code, message):
    print("RENDER_FAILED " + json.dumps({"exit": code, "message": message}, ensure_ascii=False))
    sys.exit(code)


for needed in ("presets", "out-dir", "report"):
    if needed not in args:
        fail(EXIT_ARGS, "missing --%s" % needed)
raw_presets = open(args["presets"], "rb").read()
P = json.loads(raw_presets.decode("utf-8"))
preset_name = args.get("preset") or P["default_preset"]
if preset_name not in P["presets"]:
    fail(EXIT_ARGS, "unknown preset %r (have %s)" % (preset_name, sorted(P["presets"])))
PRESET = P["presets"][preset_name]
stem = args.get("stem", "render")
out_dir = args["out-dir"]
os.makedirs(out_dir, exist_ok=True)
scene = bpy.context.scene
src_blend = bpy.data.filepath
if not src_blend:
    fail(EXIT_ARGS, "open a .blend (pass it before --python)")


# ----------------------------------------------------------------------------- source snapshot
def _r(values, n=6):
    return [round(float(v), n) for v in values]


def _props(idblock):
    return json.dumps({k: (idblock[k] if isinstance(idblock[k], (int, float, str)) else str(idblock[k]))
                       for k in sorted(idblock.keys())}, sort_keys=True, ensure_ascii=False)


def snapshot():
    out = {}
    for obj in bpy.data.objects:
        if obj.name.startswith(RIG):
            continue
        verts = ""
        if obj.type == "MESH":
            verts = hashlib.sha256(json.dumps([_r(v.co) for v in obj.data.vertices]).encode()).hexdigest()
        out[obj.name] = {"type": obj.type, "location": _r(obj.location), "rotation": _r(obj.rotation_euler),
                         "scale": _r(obj.scale), "dimensions": _r(obj.dimensions), "mesh_vertices_sha256": verts,
                         "parent": obj.parent.name if obj.parent else None,
                         "modifiers": len(obj.modifiers), "src_props_sha256": hashlib.sha256(_props(obj).encode()).hexdigest()}
    return out, hashlib.sha256(_props(scene).encode()).hexdigest()


bpy.context.view_layer.update()
before, scene_props_before = snapshot()
source_names = sorted(before)
if not source_names:
    fail(EXIT_ARGS, "the .blend has no objects")
src_objs = [bpy.data.objects[n] for n in source_names]
scene_props = {k: scene[k] for k in scene.keys() if isinstance(scene[k], (int, float, str))}
revision = scene_props.get("src_revision", 0)
candidate = scene_props.get("src_candidate_id", "")
sheet = scene_props.get("src_sheet_id", "")
sha_full = args.get("sha256") or scene_props.get("src_data_sha256", "")


# ----------------------------------------------------------------------------- geometry helpers
def world_points(obj):
    mw = obj.matrix_world
    if obj.type == "MESH" and len(obj.data.vertices):
        return [mw @ v.co for v in obj.data.vertices]
    return [mw.translation.copy()]


all_pts = [p for o in src_objs for p in world_points(o)]
bb_min = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
bb_max = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
center = (bb_min + bb_max) / 2.0
site_obj = next((o for o in src_objs if o.get("src_kind") == "site"), None)
if site_obj is not None:
    sp = world_points(site_obj)
    site_center = Vector((sum(p.x for p in sp) / len(sp), sum(p.y for p in sp) / len(sp), 0.0))
    site_min = Vector((min(p.x for p in sp), min(p.y for p in sp), 0.0))
    site_max = Vector((max(p.x for p in sp), max(p.y for p in sp), 0.0))
else:
    site_center, site_min, site_max = Vector((center.x, center.y, 0.0)), bb_min.copy(), bb_max.copy()
diag = (bb_max - bb_min).length or 1.0
site_h = site_obj.get("src_height_m") if site_obj is not None else None
height_text = ("%.2f m declared_unverified" % float(site_h)) if site_h is not None else "unconfirmed"

rig_col = bpy.data.collections.new("RIG")
scene.collection.children.link(rig_col)
rig_objects = []


def link(obj, **flags):
    rig_col.objects.link(obj)
    for k, v in flags.items():
        obj[k] = v
    obj["rig_note"] = "render rig only; not a source entity"
    rig_objects.append(obj.name)
    return obj


# ----------------------------------------------------------------------------- materials (data driven)
MATS = {}


def material(key):
    if key in MATS:
        return MATS[key]
    spec = P["materials"][key]
    mat = bpy.data.materials.new(RIG + "MAT_" + key)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get("Principled BSDF")
    if spec.get("emissive"):
        # Annotation materials (label plates/text, caption band): unlit emission, so scene lights, shadows and the
        # exposure of the light rig can never wash them out or tint them. Same colour in Workbench via diffuse_color.
        nt = mat.node_tree
        nt.nodes.clear()
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = spec["color"]
        emit.inputs["Strength"].default_value = 1.0
        # Object.visible_shadow is insufficient for EEVEE. A camera-facing annotation is a graphic overlay, so it
        # must pass shadow rays through rather than print a ghost plate/word onto the exhibition floor.
        light_path = nt.nodes.new("ShaderNodeLightPath")
        transparent = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(light_path.outputs["Is Shadow Ray"], mix.inputs[0])
        nt.links.new(emit.outputs["Emission"], mix.inputs[1])
        nt.links.new(transparent.outputs["BSDF"], mix.inputs[2])
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        if hasattr(mat, "use_transparent_shadow"):
            mat.use_transparent_shadow = True
    elif node is not None:
        node.inputs["Base Color"].default_value = spec["color"]
        node.inputs["Roughness"].default_value = spec["roughness"]
        node.inputs["Metallic"].default_value = spec["metallic"]
    mat.diffuse_color = spec["color"]  # what Workbench draws
    mat.roughness = spec["roughness"]
    mat.metallic = spec["metallic"]
    MATS[key] = mat
    return mat


def rule_for(obj):
    for rule in P["material_rules"]:
        if all(obj.get(k) == v for k, v in rule["match"].items()):
            return rule["material"]
    return None


assigned = {}
for obj in src_objs:
    if obj.type != "MESH" or obj.get("src_kind") in ("site", "derived_reference"):
        continue  # site boundary + height reference stay as wire display, unstyled
    key = rule_for(obj)
    if key is None:
        continue
    obj.data.materials.clear()
    obj.data.materials.append(material(key))
    assigned[obj.name] = key

# ground, markers (flat, derived from site extents / entrance points; no heights invented)
g = P["ground"]
gx0, gx1 = site_min.x - g["margin_m"], site_max.x + g["margin_m"]
gy0, gy1 = site_min.y - g["margin_m"], site_max.y + g["margin_m"]
gmesh = bpy.data.meshes.new(RIG + "GROUND")
gmesh.from_pydata([(gx0, gy0, g["z_m"]), (gx1, gy0, g["z_m"]), (gx1, gy1, g["z_m"]), (gx0, gy1, g["z_m"])], [], [(0, 1, 2, 3)])
gmesh.materials.append(material(g["material"]))
link(bpy.data.objects.new(RIG + "GROUND", gmesh), rig_kind="ground")

# The site boundary is a wire-display face in the .blend; Workbench/EEVEE draw it as an opaque sheet over the zones.
# Hide it for rendering only (a render flag, not geometry) and draw the outline as thin RIG strips instead.
flags_changed = []
if site_obj is not None and site_obj.type == "MESH" and P.get("site_edge"):
    se = P["site_edge"]
    ring = [site_obj.matrix_world @ v.co for v in site_obj.data.vertices]
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        d = (b - a)
        if d.length < 1e-9:
            continue
        n = Vector((-d.y, d.x, 0.0)).normalized() * (se["width_m"] / 2)
        z = se["lift_m"]
        quad = [(a.x - n.x, a.y - n.y, z), (b.x - n.x, b.y - n.y, z), (b.x + n.x, b.y + n.y, z), (a.x + n.x, a.y + n.y, z)]
        mesh = bpy.data.meshes.new(RIG + "SITE_EDGE_%d" % i)
        mesh.from_pydata(quad, [], [(0, 1, 2, 3)])
        mesh.materials.append(material(se["material"]))
        link(bpy.data.objects.new(RIG + "SITE_EDGE_%d" % i, mesh), rig_kind="site_edge", rig_for=site_obj.name)
    site_obj.hide_render = True
    flags_changed.append(site_obj.name + ".hide_render=True")

for obj in src_objs:
    kind = obj.get("src_kind")
    if kind not in P["markers"] or obj.type != "EMPTY":
        continue
    m = P["markers"][kind]
    pts = [(m["radius_m"] * math.cos(2 * math.pi * i / 24), m["radius_m"] * math.sin(2 * math.pi * i / 24), 0.0) for i in range(24)]
    mesh = bpy.data.meshes.new(RIG + "MARK_" + obj.name)
    mesh.from_pydata(pts, [], [tuple(range(24))])
    mesh.materials.append(material(m["material"]))
    mk = bpy.data.objects.new(RIG + "MARK_" + obj.name, mesh)
    mk.location = (obj.location.x, obj.location.y, m["lift_m"])
    link(mk, rig_kind="marker", rig_for=obj.name)
    assigned[mk.name] = m["material"]

# ----------------------------------------------------------------------------- lights + world
def direction(az_deg, el_deg):
    """Unit vector from the target towards the eye. az 0 = south (-Y), +az turns towards +X; el 0 = horizon, 90 = zenith."""
    az, el = math.radians(az_deg), math.radians(el_deg)
    return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


def _look(d, up):
    """Euler rotation whose -Z axis points along ``d`` with +Y as close to ``up`` as possible (camera/light aim)."""
    z = (-d).normalized()
    x = up.cross(z)
    if x.length < 1e-6:  # looking straight along ``up``
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    return Matrix(((x.x, y.x, z.x), (x.y, y.y, z.y), (x.z, y.z, z.z))).to_euler()


def aim(obj, eye, target):
    d = target - eye
    if d.length > 1e-9:
        obj.rotation_euler = _look(d, Vector((0, 0, 1)))


world = bpy.data.worlds.new(RIG + "WORLD")
world.use_nodes = True
world.color = P["world"]["color"]
bg = world.node_tree.nodes.get("Background")
if bg is not None:
    bg.inputs["Color"].default_value = list(P["world"]["color"]) + [1.0]
    bg.inputs["Strength"].default_value = P["world"]["strength"]
scene.world = world

lights_made = []
for spec in P["lights"]:
    data = bpy.data.lights.new(RIG + "LIGHT_" + spec["name"], spec["type"])
    data.energy, data.color = spec["energy"], spec["color"]
    if spec["type"] == "SUN":
        data.angle = math.radians(spec.get("angle_deg", 5))
    else:
        data.shape = "RECTANGLE"
        data.size = data.size_y = diag * spec.get("size_factor", 0.5)
    dist = diag * spec.get("distance_factor", 1.5)
    eye = center + direction(spec["azimuth_deg"], spec["elevation_deg"]) * dist
    lo = bpy.data.objects.new(RIG + "LIGHT_" + spec["name"], data)
    lo.location = eye
    aim(lo, eye, center)
    link(lo, rig_kind="light")
    lights_made.append({"name": lo.name, "type": spec["type"], "energy": spec["energy"], "location": _r(eye, 3)})

# ----------------------------------------------------------------------------- cameras
res_x, res_y = PRESET["resolution"]
aspect = res_x / res_y
corners = [Vector((x, y, z)) for x in (bb_min.x, bb_max.x) for y in (bb_min.y, bb_max.y) for z in (bb_min.z, bb_max.z)]


def make_camera(view, spec):
    """Returns (camera object, info) or (None, reason)."""
    cam_data = bpy.data.cameras.new(RIG + "CAM_" + view.upper())
    cam_data.clip_start, cam_data.clip_end = 0.05, max(500.0, diag * 20)
    # Keep the bottom caption band free: slide the frame down so the scene sits in the remaining upper part
    # (lens shift is a fraction of the frame's longer side; frame height = longer side / aspect).
    band = P["caption"].get("band_frac", 0.14)
    cam_data.shift_y = spec.get("shift_y", -(band / 2) / aspect)
    cam = bpy.data.objects.new(RIG + "CAM_" + view.upper(), cam_data)
    if spec["type"] == "ORTHO":
        cam_data.type = "ORTHO"
        d = direction(spec["azimuth_deg"], spec["elevation_deg"])
        eye = center + d * diag * 2.0
        cam.location = eye
        if spec["elevation_deg"] >= 89.9:
            cam.rotation_euler = Euler((0.0, 0.0, 0.0))
            cam.location = Vector((center.x, center.y, bb_max.z + diag))
        else:
            cam.rotation_euler = _look(center - eye, Vector((0, 0, 1)))
        link(cam, rig_kind="camera", rig_view=view)  # must be in the scene before matrix_world is meaningful
        bpy.context.view_layer.update()
        inv = cam.matrix_world.inverted()
        local = [inv @ c for c in corners]
        half_w = max(abs(p.x) for p in local)
        half_h = max(abs(p.y) for p in local)
        cam_data.ortho_scale = max(2 * half_w, 2 * half_h * aspect / (1.0 - band)) * spec.get("margin", 1.2)
        return cam, {"type": "ORTHO", "location": _r(cam.location, 3), "rotation_deg": _r([math.degrees(a) for a in cam.rotation_euler], 3),
                     "ortho_scale": round(cam_data.ortho_scale, 3)}
    # The host checks this pair against the same source JSON/route graph. Never infer an alphabetic entrance.
    ents = [o for o in src_objs if o.get("src_kind") == "entrance"]
    if not ents:
        bpy.data.cameras.remove(cam_data)
        return None, "no entrance in the Spatial JSON"
    requested, basis = args.get("entrance-id"), args.get("entrance-basis")
    if not requested or basis not in ("explicit", "legacy_first_pair", "legacy_graph_match"):
        bpy.data.cameras.remove(cam_data)
        return None, "calculated entrance/exit pair is unconfirmed; entrance camera skipped"
    matched = [o for o in ents if o.get("src_id", o.name) == requested]
    if len(matched) != 1:
        bpy.data.cameras.remove(cam_data)
        return None, "confirmed entrance %s is missing or ambiguous in the BLEND; no substitute used" % requested
    ent = matched[0]
    base = Vector((ent.location.x, ent.location.y, 0.0))
    inward = (site_center - base)
    inward = inward.normalized() if inward.length > 1e-9 else Vector((1, 0, 0))
    eye = base + inward * spec["inset_m"] + Vector((0, 0, spec["eye_height_m"]))
    target = Vector((site_center.x, site_center.y, spec["eye_height_m"] * spec.get("look_height_frac", 0.8)))
    cam_data.type = "PERSP"
    cam_data.lens_unit = "FOV"
    cam_data.angle = math.radians(spec["fov_deg"])
    cam.location = eye
    cam.rotation_euler = _look(target - eye, Vector((0, 0, 1)))
    link(cam, rig_kind="camera", rig_view=view, rig_for=ent.name)
    return cam, {"type": "PERSP", "from_entrance": requested, "anchor_basis": basis,
                 "location": _r(eye, 3), "target": _r(target, 3),
                 "fov_deg": spec["fov_deg"], "eye_height_m": spec["eye_height_m"],
                 "note": "eye height is a camera setting from the preset, not a modelled dimension"}


wanted = [v for v in (args.get("views") or ",".join(P["cameras"])).split(",") if v]
unknown = [v for v in wanted if v not in P["cameras"]]
if unknown:
    fail(EXIT_ARGS, "unknown views %s (have %s)" % (unknown, sorted(P["cameras"])))
cameras, skipped = {}, {}
for view in wanted:
    cam, info = make_camera(view, P["cameras"][view])
    if cam is None:
        skipped[view] = info
    else:
        cameras[view] = (cam, info)

# ----------------------------------------------------------------------------- labels + caption
# Label placement and caption layout live in render_layout.py (same folder). Blender runs this file through --python, which
# does not put the script folder on sys.path for imports: add it explicitly.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_layout  # noqa: E402

font, font_path = render_layout.load_font(P["caption"])
annotations = render_layout.AnnotationLayout(
    P, RIG=RIG, material=material, link=link, font=font, rig_col=rig_col, res_x=res_x, res_y=res_y,
    candidate=candidate, sheet=sheet, revision=revision, height_text=height_text, sha_full=sha_full)
annotations.build_labels(src_objs, world_points, site_min)
place_for_camera = annotations.place_for_camera


# ----------------------------------------------------------------------------- render settings
r = scene.render
try:  # the RNA enum list is incomplete in background mode (Workbench/Cycles are registered lazily): just try to set it
    r.engine = PRESET["engine"]
except TypeError as exc:
    fail(EXIT_ARGS, "engine %s not available in this Blender: %s" % (PRESET["engine"], exc))
r.resolution_x, r.resolution_y, r.resolution_percentage = res_x, res_y, 100
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.color_depth = "8"
r.image_settings.compression = 15
r.film_transparent = False
r.use_stamp = False
for attr in dir(r):  # date/time/render-time/host/memory would be embedded in the PNG and break byte-for-byte reproducibility
    if attr.startswith("use_stamp"):
        setattr(r, attr, False)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
if PRESET["engine"] == "BLENDER_WORKBENCH":
    sh = scene.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_object_outline, sh.show_cavity, sh.show_shadows = True, False, False
    sh.show_specular_highlight = bool(PRESET.get("specular", False))  # studio spec washes flat floors to grey
    sh.object_outline_color = (0.0, 0.0, 0.0)
    scene.display.render_aa = str(PRESET.get("aa_samples", 8))
else:
    scene.eevee.taa_render_samples = int(PRESET.get("samples", 16))

# ----------------------------------------------------------------------------- verify source untouched, then render
bpy.context.view_layer.update()
after, scene_props_after = snapshot()
changed = sorted(n for n in set(before) | set(after) if before.get(n) != after.get(n))
if changed or scene_props_before != scene_props_after:
    fail(EXIT_SOURCE_CHANGED, "source objects changed while styling: %s" % changed[:10])

results = {}
t_all = time.time()
for view, (cam, info) in cameras.items():
    layout = place_for_camera(view, cam)
    scene.camera = cam
    path = os.path.join(out_dir, "%s_%s.png" % (stem, view))
    r.filepath = path
    t0 = time.time()
    try:
        bpy.ops.render.render(write_still=True)
    except Exception as exc:  # noqa: BLE001
        fail(EXIT_RENDER, "render %s failed: %s: %s" % (view, type(exc).__name__, exc))
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        fail(EXIT_RENDER, "render %s wrote no file" % view)
    raw_png = open(path, "rb").read()
    # cheap exposure sanity so a washed-out/black preset is caught by tests instead of by eye
    chk = bpy.data.images.load(path)
    buf = np.empty(chk.size[0] * chk.size[1] * 4, dtype=np.float32)
    chk.pixels.foreach_get(buf)
    rgb = buf.reshape(-1, 4)[:, :3]
    q8 = (rgb * 255).round().astype(np.uint32)
    stats = {"saturated_fraction": round(float((rgb.min(axis=1) > 0.99).mean()), 4), "mean_luma": round(float(rgb.mean()), 3),
             "distinct_colours": int(len(np.unique((q8[:, 0] << 16) | (q8[:, 1] << 8) | q8[:, 2])))}
    # Legibility measured on the written PNG (see render_layout.measure_contrast).
    img = buf.reshape(res_y, res_x, 4)[::-1, :, :3]  # top row first; Image.pixels are sRGB-encoded -> linearise first
    img = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4)
    lum = 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]
    render_layout.measure_contrast(layout, lum)
    bpy.data.images.remove(chk)
    anchors = {}  # where each source object's centre lands in this image (pixels, origin top-left): lets a reviewer match IDs
    for obj in src_objs:
        pts = world_points(obj)
        c = Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), sum(p.z for p in pts) / len(pts)))
        u, v, depth = world_to_camera_view(scene, cam, c)
        anchors[obj.name] = {"px": [round(u * res_x), round((1 - v) * res_y)], "in_frame": bool(0 <= u <= 1 and 0 <= v <= 1 and depth > 0)}
    results[view] = {"file": os.path.basename(path), "bytes": len(raw_png), "sha256": hashlib.sha256(raw_png).hexdigest(),
                     "seconds": round(time.time() - t0, 2), "label": P["cameras"][view]["label"], "camera": info,
                     "stats": stats, "object_anchors_px": anchors, "layout": layout}

# the caption belongs to the last camera; drop it from the saved styled scene (labels/rig stay)
annotations.drop_caption_objects()

styled = None
if args.get("save-styled"):
    annotations.reset_label_billboards()
    if cameras:
        scene.camera = next(iter(cameras.values()))[0]
    bpy.ops.wm.save_as_mainfile(filepath=args["save-styled"], check_existing=False, copy=False)
    styled = args["save-styled"]

report = {
    "tool": "exhibit-os render_job 1", "blender_version": bpy.app.version_string, "source_blend": src_blend,
    "preset": preset_name, "preset_label": PRESET["label"], "engine": PRESET["engine"], "resolution": [res_x, res_y],
    "presets_file_sha256": hashlib.sha256(raw_presets).hexdigest(),
    "revision": revision, "candidate_id": candidate, "sheet_id": sheet, "spatial_json_sha256": sha_full,
    "source_objects": source_names, "source_unchanged": True, "source_objects_checked": len(before),
    "source_render_flags_changed": flags_changed,
    "materials_assigned": assigned, "rig_objects": sorted(rig_objects), "lights": lights_made,
    "views": results, "views_skipped": skipped, "caption_font": font_path or "(none: ASCII caption)",
    "label_legend": annotations.label_legend,
    "height_text": height_text, "styled_blend": styled, "render_seconds_total": round(time.time() - t_all, 2),
}
json.dump(report, open(args["report"], "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("RENDER_RESULT " + json.dumps({"views": sorted(results), "skipped": skipped, "engine": PRESET["engine"]}, ensure_ascii=False))
