"""ID-label placement and caption layout for ``render_job.py`` (runs inside Blender's Python).

Split out of ``render_job.py`` without behaviour change (PJT-011 gate 2): the statements, their order and every number
are the ones that were inline there, so the written PNGs stay byte-identical. ``render_job.py`` makes this module importable
from the ``--python`` execution path by putting its own folder on ``sys.path`` before ``import render_layout``.

``AnnotationLayout`` owns the per-render label objects and the per-camera plates / leaders / caption. It is handed the pieces
of render_job state it needs (presets ``P``, ``material``/``link`` helpers, the RIG collection, resolution and the
Revision/Candidate/Sheet/SHA strings used by the caption) instead of reading module globals.
"""
import math
import os

import bpy
import numpy as np  # bundled with Blender
from mathutils import Vector


def load_font(caption_presets):
    """First readable font of ``caption.fonts`` -> (font datablock or None, path or '')."""
    font, font_path = None, ""
    for path in caption_presets["fonts"]:
        if os.path.isfile(path):
            try:
                font, font_path = bpy.data.fonts.load(path), path
                break
            except Exception:  # noqa: BLE001 - unreadable font: fall through to the ASCII caption
                font = None
    return font, font_path


def no_shadow(obj):
    """Annotations (labels, leaders, caption) must not cast shadows: in EEVEE they showed up as blurred ghost text."""
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    return obj


def _overlap(a, b, gap):
    """True when two (cx, cy, half_w, half_h) rectangles are closer than ``gap``."""
    return abs(a[0] - b[0]) < a[2] + b[2] + gap and abs(a[1] - b[1]) < a[3] + b[3] + gap


def measure_contrast(layout, lum):
    """Legibility measured on the written PNG (WCAG contrast ratio of linear relative luminance): label text vs its plate,
    caption text vs the dark band. ``lum`` is the linear luminance image (top row first). Writes into ``layout``."""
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


class AnnotationLayout:
    def __init__(self, P, *, RIG, material, link, font, rig_col, res_x, res_y, candidate, sheet, revision, height_text, sha_full):
        self.P, self.RIG, self.material, self.link, self.font, self.rig_col = P, RIG, material, link, font, rig_col
        self.res_x, self.res_y, self.aspect = res_x, res_y, res_x / res_y
        self.candidate, self.sheet, self.revision = candidate, sheet, revision
        self.height_text, self.sha_full = height_text, sha_full
        self.labels = []  # (anchor in world space, text object, source object name)
        self.caption_objs = []  # per-view objects (plates, leaders, caption): rebuilt for every camera and dropped afterwards
        self.ascii_caption = font is None
        self.caption_lines = P["caption"]["lines_ascii" if self.ascii_caption else "lines_ko"]
        self.label_dims = {}  # text size at scale 1 (width, height) so plates can hug the text
        self.src_pts = []

    # ------------------------------------------------------------------------- annotation primitives
    def text_obj(self, name, body, mat_key, align_x="CENTER", align_y="CENTER", ascii_only=False):
        curve = bpy.data.curves.new(name, "FONT")
        curve.body = body
        curve.size = 1.0
        curve.align_x, curve.align_y = align_x, align_y
        if self.font is not None and not ascii_only:
            curve.font = self.font
        curve.materials.append(self.material(mat_key))
        return no_shadow(bpy.data.objects.new(name, curve))

    def flat_quad(self, name, x0, y0, x1, y1, mat_key):
        """Flat rectangle in its own XY plane (billboarded by rotating the object like the camera)."""
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)], [], [(0, 1, 2, 3)])
        mesh.materials.append(self.material(mat_key))
        return no_shadow(bpy.data.objects.new(name, mesh))

    def flat_segment(self, name, a, b, width, mat_key):
        d = Vector((b[0] - a[0], b[1] - a[1]))
        if d.length < 1e-9:
            return None
        n = Vector((-d.y, d.x)).normalized() * (width / 2)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(a[0] - n.x, a[1] - n.y, 0.0), (b[0] - n.x, b[1] - n.y, 0.0), (b[0] + n.x, b[1] + n.y, 0.0),
                          (a[0] + n.x, a[1] + n.y, 0.0)], [], [(0, 1, 2, 3)])
        mesh.materials.append(self.material(mat_key))
        return no_shadow(bpy.data.objects.new(name, mesh))

    # ------------------------------------------------------------------------- labels
    def build_labels(self, src_objs, world_points, site_min):
        """One ID label per source object (except ``labels.skip_kinds``), then measure their text size at scale 1."""
        P = self.P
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
            main = self.text_obj(self.RIG + "LABEL_" + obj.name, obj.name, "label_text", ascii_only=True)
            main.location = pos
            self.link(main, rig_kind="label", rig_for=obj.name)
            self.labels.append((pos, main, obj.name))

        bpy.context.view_layer.update()
        for _pos, _main, _name in self.labels:
            d = _main.dimensions
            self.label_dims[_name] = (d.x if d.x > 1e-6 else 0.62 * len(_name), d.y if d.y > 1e-6 else 0.72)
        self.src_pts = [p for o in src_objs for p in world_points(o)]

    def fill(self, line, view):
        return line.format(candidate=self.candidate, sheet=self.sheet, revision=self.revision,
                           view_label=self.P["cameras"][view]["label"], view_id=view.upper(),
                           height_text=self.height_text, sha12=self.sha_full[:12])

    # ------------------------------------------------------------------------- per-camera layout
    def place_for_camera(self, view, cam):
        """Lay the ID labels and the caption out for one camera; returns a layout report (pixel rectangles).

        Labels are flat billboards (dark text on an outlined white plate: readable on any floor or zone colour, unlit so the
        light rig cannot wash them out) that sit on a plane in front of all source geometry, so they are never hidden by an
        exhibit and need no depth tricks. They are moved apart where they collide, kept inside the frame, and tied to their
        object by a thin leader line when they had to move. The caption is a dark band with light text below the picture."""
        P, labels, caption_objs, rig_col = self.P, self.labels, self.caption_objs, self.rig_col
        res_x, res_y, aspect = self.res_x, self.res_y, self.aspect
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
        depths = [(p - loc).dot(fwd) for p in self.src_pts]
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
            w0, h0 = self.label_dims[name]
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
                seg = self.flat_segment(self.RIG + "LEADER_" + it["name"], (it["u"], it["v"]), (cu, cv), s * L["leader_width_frac"], "label_leader")
                dot = self.flat_quad(self.RIG + "LEADER_DOT_" + it["name"], -s * 0.2, -s * 0.2, s * 0.2, s * 0.2, "label_leader")
                for o, (x, y), z in ((seg, (0.0, 0.0), 3 * e), (dot, (it["u"], it["v"]), 3 * e)):
                    if o is None:
                        continue
                    o.rotation_euler = rig_rot
                    o.location = world(x, y, plane_d + z) if o is dot else world(0.0, 0.0, plane_d + z)
                    rig_col.objects.link(o)
                    caption_objs.append(o)
            outline = self.flat_quad(self.RIG + "PLATE_EDGE_" + it["name"], -hw, -hh, hw, hh, "label_outline")
            plate = self.flat_quad(self.RIG + "PLATE_" + it["name"], -hw + it["ol"], -hh + it["ol"], hw - it["ol"], hh - it["ol"], "label_plate")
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
        bar = self.flat_quad(self.RIG + "CAPTION_BAND", -fwc / 2 * 1.02, v_bottom - fhc * 0.02, fwc / 2 * 1.02, v_bottom + band_h, "caption_band")
        bar.parent = cam
        bar.location = (0.0, 0.0, -cap_dz)
        rig_col.objects.link(bar)
        caption_objs.append(bar)
        lines = [self.fill(line, view) for line in self.caption_lines]
        texts = []
        for i, body in enumerate(lines):
            t = self.text_obj(self.RIG + "CAPTION_%d" % i, body, "caption_text", align_x="LEFT", align_y="CENTER", ascii_only=self.ascii_caption)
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

    # ------------------------------------------------------------------------- clean-up
    def drop_caption_objects(self):
        """The caption belongs to the last camera; drop it from the saved styled scene (labels/rig stay)."""
        for old in list(self.caption_objs):
            bpy.data.objects.remove(old, do_unlink=True)
        self.caption_objs.clear()

    def reset_label_billboards(self):
        """Reset billboards to their anchors so the saved scene is tidy."""
        for pos, main, _n in self.labels:
            main.rotation_euler = (0, 0, 0)
            main.scale = (1, 1, 1)
            main.location = pos
            main.hide_render = False
