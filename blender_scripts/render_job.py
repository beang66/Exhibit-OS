"""Style + render a verified Exhibit OS .blend (runs inside Blender's Python).

blender --background --factory-startup --python-exit-code 1 SOURCE.blend --python render_job.py -- \
        --presets render_presets.json --preset draft --out-dir DIR --stem STEM --report REPORT.json \
        [--save-styled STYLED.blend] [--views iso,top,front,entrance] [--sha256 SPATIAL_JSON_SHA256]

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
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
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
    # perspective: stand at the first entrance (nudged towards the site centre) at eye height, look at the site centre
    ents = sorted((o for o in src_objs if o.get("src_kind") == "entrance"), key=lambda o: o.name)
    if not ents:
        bpy.data.cameras.remove(cam_data)
        return None, "no entrance in the Spatial JSON"
    ent = ents[0]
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
    return cam, {"type": "PERSP", "from_entrance": ent.name, "location": _r(eye, 3), "target": _r(target, 3),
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
font, font_path = None, ""
for path in P["caption"]["fonts"]:
    if os.path.isfile(path):
        try:
            font, font_path = bpy.data.fonts.load(path), path
            break
        except Exception:  # noqa: BLE001 - unreadable font: fall through to the ASCII caption
            font = None


def no_shadow(obj):
    """Annotations (labels, leaders, caption) must not cast shadows: in EEVEE they showed up as blurred ghost text."""
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    return obj


def text_obj(name, body, mat_key, align_x="CENTER", align_y="CENTER", ascii_only=False):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.size = 1.0
    curve.align_x, curve.align_y = align_x, align_y
    if font is not None and not ascii_only:
        curve.font = font
    curve.materials.append(material(mat_key))
    return no_shadow(bpy.data.objects.new(name, curve))


def flat_quad(name, x0, y0, x1, y1, mat_key):
    """Flat rectangle in its own XY plane (billboarded by rotating the object like the camera)."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)], [], [(0, 1, 2, 3)])
    mesh.materials.append(material(mat_key))
    return no_shadow(bpy.data.objects.new(name, mesh))


def flat_segment(name, a, b, width, mat_key):
    d = Vector((b[0] - a[0], b[1] - a[1]))
    if d.length < 1e-9:
        return None
    n = Vector((-d.y, d.x)).normalized() * (width / 2)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(a[0] - n.x, a[1] - n.y, 0.0), (b[0] - n.x, b[1] - n.y, 0.0), (b[0] + n.x, b[1] + n.y, 0.0),
                      (a[0] + n.x, a[1] + n.y, 0.0)], [], [(0, 1, 2, 3)])
    mesh.materials.append(material(mat_key))
    return no_shadow(bpy.data.objects.new(name, mesh))


labels = []  # (anchor in world space, text object, source object name)
skip_kinds = set(P["labels"]["skip_kinds"])
for obj in src_objs:
    if obj.get("src_kind") in skip_kinds:
        continue
    pts = world_points(obj)
    top = max(p.z for p in pts)
    if obj.get("src_kind") == "site":
        pos = Vector((site_min.x + 0.2, site_min.y + 0.45, P["labels"]["lift_m"]))
    elif obj.type == "EMPTY":
        pos = Vector((obj.location.x, obj.location.y, P["labels"]["lift_m"] + 0.35))
    else:
        pos = Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), top + P["labels"]["lift_m"]))
    main = text_obj(RIG + "LABEL_" + obj.name, obj.name, "label_text", ascii_only=True)
    main.location = pos
    link(main, rig_kind="label", rig_for=obj.name)
    labels.append((pos, main, obj.name))

ascii_caption = font is None
caption_lines = P["caption"]["lines_ascii" if ascii_caption else "lines_ko"]
caption_objs = []  # per-view objects (plates, leaders, caption): rebuilt for every camera and dropped afterwards

bpy.context.view_layer.update()
label_dims = {}  # text size at scale 1 (width, height) so plates can hug the text
for _pos, _main, _name in labels:
    d = _main.dimensions
    label_dims[_name] = (d.x if d.x > 1e-6 else 0.62 * len(_name), d.y if d.y > 1e-6 else 0.72)

src_pts = [p for o in src_objs for p in world_points(o)]


def fill(line, view):
    return line.format(candidate=candidate, sheet=sheet, revision=revision, view_label=P["cameras"][view]["label"],
                       view_id=view.upper(), height_text=height_text, sha12=sha_full[:12])


def _overlap(a, b, gap):
    """True when two (cx, cy, half_w, half_h) rectangles are closer than ``gap``."""
    return abs(a[0] - b[0]) < a[2] + b[2] + gap and abs(a[1] - b[1]) < a[3] + b[3] + gap


def place_for_camera(view, cam):
    """Lay the ID labels and the caption out for one camera; returns a layout report (pixel rectangles).

    Labels are flat billboards (dark text on an outlined white plate: readable on any floor or zone colour, unlit so the
    light rig cannot wash them out) that sit on a plane in front of all source geometry, so they are never hidden by an
    exhibit and need no depth tricks. They are moved apart where they collide, kept inside the frame, and tied to their
    object by a thin leader line when they had to move. The caption is a dark band with light text below the picture."""
    for old in list(caption_objs):
        bpy.data.objects.remove(old, do_unlink=True)
    caption_objs.clear()
    bpy.context.view_layer.update()
    L, C = P["labels"], P["caption"]
    cd = cam.data
    ortho = cd.type == "ORTHO"
    quat = cam.matrix_world.to_quaternion()
    loc = cam.matrix_world.translation.copy()
    right, up, fwd = quat @ Vector((1, 0, 0)), quat @ Vector((0, 1, 0)), quat @ Vector((0, 0, -1))
    band = C["band_frac"]
    depths = [(p - loc).dot(fwd) for p in src_pts]
    ahead = [d for d in depths if d > 0.05]
    nearest = min(ahead) if ahead else 1.0
    cap_dz = 0.2  # caption plane: right in front of the lens, nearer than anything else in the scene
    plane_d = max(0.5 * nearest if ortho else 0.8 * nearest, 0.3)
    fw = float(cd.ortho_scale) if ortho else 2 * plane_d * math.tan(cd.angle / 2)
    fh = fw / aspect
    vmax = (1.0 - band) * fh / 2  # picture area is centred on the optical axis; the caption band sits below it
    s = fw * max(L["size_frac"], L.get("min_text_px", 0) / res_x)  # never smaller than min_text_px (draft is only 1280 wide)
    e = s * 0.05  # tiny depth steps between leader < outline < plate < text
    gap, edge = s * L["gap_frac"], s * L["edge_pad_frac"]
    rig_rot = cam.rotation_euler

    def world(u, v, depth):
        return loc + right * u + up * v + fwd * depth

    # -- 1. anchors in plane coordinates, 2. sizes
    items = []
    for pos, main, name in labels:
        rel = pos - loc
        da = rel.dot(fwd)
        if not ortho and da < 0.1:
            u = v = None
        elif ortho:
            u, v = rel.dot(right), rel.dot(up)
        else:
            u, v = rel.dot(right) * plane_d / da, rel.dot(up) * plane_d / da
        w0, h0 = label_dims[name]
        pad, ol = s * L["pad_frac"], s * L["outline_frac"]
        items.append({"name": name, "text": main, "u": u, "v": v, "w0": w0, "h0": h0,
                      "hw": w0 * s / 2 + pad + ol, "hh": max(h0, 0.7) * s / 2 + pad + ol, "ol": ol, "pad": pad})
    # -- 3. greedy collision-free placement (fixed order => reproducible)
    placed, order = [], sorted(items, key=lambda it: (it["name"] == "SITE-001", it["name"]))
    for it in order:
        hw, hh = it["hw"], it["hh"]
        it["hidden"] = it["u"] is None or max(abs(it["u"]) - fw / 2, abs(it["v"]) - vmax, 0.0) > L["hide_beyond_frac"] * 2 * hh
        if it["hidden"]:
            continue
        step_x, step_y = hw + gap, hh * 2 + gap
        offsets = [(0, 0)] + [(dx * k * step_x, dy * k * step_y) for k in range(1, 12)
                              for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1))]
        best, best_cost = None, None
        for ox, oy in offsets:
            cu = min(max(it["u"] + ox, -fw / 2 + hw + edge), fw / 2 - hw - edge)
            cv = min(max(it["v"] + oy, -vmax + hh + edge), vmax - hh - edge)
            rect = (cu, cv, hw, hh)
            clashes = sum(1 for q in placed if _overlap(rect, q, gap))
            cost = (clashes, math.hypot(cu - it["u"], cv - it["v"]))
            if best is None or cost < best_cost:
                best, best_cost = rect, cost
            if clashes == 0:
                break
        it["rect"], it["clashes"] = best, best_cost[0]
        placed.append(best)
    # -- 4. build plates, leaders, text
    layout = {}
    for it in order:
        t = it["text"]
        if it["hidden"]:
            t.hide_render = True
            layout[it["name"]] = {"hidden": True}
            continue
        cu, cv, hw, hh = it["rect"]
        shift = math.hypot(cu - it["u"], cv - it["v"])
        leader = shift > L["leader_min_shift_frac"] * 2 * hh
        if leader:
            seg = flat_segment(RIG + "LEADER_" + it["name"], (it["u"], it["v"]), (cu, cv), s * L["leader_width_frac"], "label_leader")
            dot = flat_quad(RIG + "LEADER_DOT_" + it["name"], -s * 0.2, -s * 0.2, s * 0.2, s * 0.2, "label_leader")
            for o, (x, y), z in ((seg, (0.0, 0.0), 3 * e), (dot, (it["u"], it["v"]), 3 * e)):
                if o is None:
                    continue
                o.rotation_euler = rig_rot
                o.location = world(x, y, plane_d + z) if o is dot else world(0.0, 0.0, plane_d + z)
                rig_col.objects.link(o)
                caption_objs.append(o)
        outline = flat_quad(RIG + "PLATE_EDGE_" + it["name"], -hw, -hh, hw, hh, "label_outline")
        plate = flat_quad(RIG + "PLATE_" + it["name"], -hw + it["ol"], -hh + it["ol"], hw - it["ol"], hh - it["ol"], "label_plate")
        for o, z in ((outline, 2 * e), (plate, e)):
            o.rotation_euler = rig_rot
            o.location = world(cu, cv, plane_d + z)
            rig_col.objects.link(o)
            caption_objs.append(o)
        t.rotation_euler = rig_rot
        t.scale = (s, s, s)
        t.location = world(cu, cv, plane_d)
        t.hide_render = False
        px = lambda uu: (uu / fw + 0.5) * res_x  # noqa: E731
        py = lambda vv: (fh * (1 - band) / 2 - vv) / fh * res_y  # noqa: E731
        layout[it["name"]] = {"hidden": False, "displaced": shift > 1e-9, "leader": leader, "clashes": it["clashes"],
                              "rect_px": [round(px(cu - hw)), round(py(cv + hh)), round(px(cu + hw)), round(py(cv - hh))]}
    shown = [it["rect"] for it in order if not it["hidden"]]
    overlaps = sum(1 for i in range(len(shown)) for j in range(i + 1, len(shown)) if _overlap(shown[i], shown[j], 0.0))
    inside = all(abs(r[0]) + r[2] <= fw / 2 + 1e-6 and abs(r[1]) + r[3] <= vmax + 1e-6 for r in shown)

    # -- 5. caption: dark band along the bottom edge of the image, light text, parented to the camera
    fwc = float(cd.ortho_scale) if ortho else 2 * cap_dz * math.tan(cd.angle / 2)
    fhc = fwc / aspect
    band_h = band * fhc
    v_bottom = -(1 + band) / 2 * fhc  # image bottom edge in camera space (lens shift moves the image, not the optical axis)
    bar = flat_quad(RIG + "CAPTION_BAND", -fwc / 2 * 1.02, v_bottom - fhc * 0.02, fwc / 2 * 1.02, v_bottom + band_h, "caption_band")
    bar.parent = cam
    bar.location = (0.0, 0.0, -cap_dz)
    rig_col.objects.link(bar)
    caption_objs.append(bar)
    lines = [fill(line, view) for line in caption_lines]
    texts = []
    for i, body in enumerate(lines):
        t = text_obj(RIG + "CAPTION_%d" % i, body, "caption_text", align_x="LEFT", align_y="CENTER", ascii_only=ascii_caption)
        t.parent = cam
        rig_col.objects.link(t)
        caption_objs.append(t)
        texts.append(t)
    bpy.context.view_layer.update()
    widths = [max(t.dimensions.x, 1e-6) for t in texts]
    n = len(texts)
    pad_x = fwc * C["pad_x_frac"]
    size = min(fwc * max(C["size_frac"], C.get("min_text_px", 0) / res_x), band_h / (n * 1.5), (fwc - 2 * pad_x) / max(widths))  # shrink to fit width/band
    pitch = size * 1.45
    vc = v_bottom + band_h / 2
    for k, t in enumerate(texts):
        t.scale = (size, size, size)
        t.location = (-fwc / 2 + pad_x, vc + ((n - 1) / 2 - k) * pitch, -cap_dz + 0.0015)
    caption = {"lines": lines, "text_size_px": round(size / fwc * res_x, 1), "band_px": [0, round(res_y * (1 - band)), res_x, res_y],
               "widest_line_px": round(max(widths) * size / fwc * res_x), "fits_width": bool(max(widths) * size + 2 * pad_x <= fwc + 1e-9)}
    return {"labels": layout, "label_overlaps": overlaps, "labels_inside_frame": bool(inside),
            "labels_hidden": sorted(k for k, v in layout.items() if v["hidden"]),
            "labels_displaced": sorted(k for k, v in layout.items() if v.get("displaced")),
            "label_text_px": round(s / fw * res_x, 1), "caption": caption}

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
    # Legibility measured on the written PNG (WCAG contrast ratio of linear relative luminance): label text vs its plate,
    # caption text vs the dark band. A reviewer can then see "readable" as a number as well as by eye.
    img = buf.reshape(res_y, res_x, 4)[::-1, :, :3]  # top row first; Image.pixels are sRGB-encoded -> linearise first
    img = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4)
    lum = 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]
    for row in layout["labels"].values():
        if row.get("hidden"):
            continue
        x0, y0, x1, y1 = row["rect_px"]
        sub = lum[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)]
        row["contrast"] = round(float((np.percentile(sub, 90) + 0.05) / (np.percentile(sub, 2) + 0.05)), 1) if sub.size else 0.0
    shown_contrast = [row["contrast"] for row in layout["labels"].values() if not row.get("hidden")]
    layout["label_contrast_min"] = min(shown_contrast) if shown_contrast else 0.0
    band_px = layout["caption"]["band_px"]
    band_lum = lum[band_px[1]:band_px[3], band_px[0]:band_px[2]]
    layout["caption"]["contrast"] = round(float((np.percentile(band_lum, 99.8) + 0.05) / (np.percentile(band_lum, 50) + 0.05)), 1)
    layout["caption"]["band_median_luminance"] = round(float(np.percentile(band_lum, 50)), 4)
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
for old in list(caption_objs):
    bpy.data.objects.remove(old, do_unlink=True)
caption_objs.clear()

styled = None
if args.get("save-styled"):
    for pos, main, _n in labels:  # reset billboards to their anchors so the saved scene is tidy
        main.rotation_euler = (0, 0, 0)
        main.scale = (1, 1, 1)
        main.location = pos
        main.hide_render = False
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
    "height_text": height_text, "styled_blend": styled, "render_seconds_total": round(time.time() - t_all, 2),
}
json.dump(report, open(args["report"], "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("RENDER_RESULT " + json.dumps({"views": sorted(results), "skipped": skipped, "engine": PRESET["engine"]}, ensure_ascii=False))
