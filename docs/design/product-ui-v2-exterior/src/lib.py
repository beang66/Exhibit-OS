# -*- coding: utf-8 -*-
"""Data + drawing helpers for product-ui-v2-exterior. Reads the CES final-artifacts data.json (read-only)."""
import json, math, os
from html import escape as E

ROOT = r"C:\myproject\Exhibit-OS-Spatial-Studio"
ART = ROOT + r"\docs\design\product-ui-v1\ces2027-fixes-20261202\final-artifacts"
D = json.load(open(ART + r"\data.json", encoding="utf8"))
SITE_W, SITE_H = 40.0, 30.0
ZONES = D["zones"]
ASSETS = D["assets"]
NODES = {n["id"]: n["point"] for n in D["circulation"]["nodes"]}
EDGES = {e["id"]: e for e in D["circulation"]["edges"]}
ROUTE_IDS = D["experience_review"]["route_edge_ids"]
ZNAME = {z["id"]: z["name"] for z in ZONES}
ZAREA = {z["id"]: round(z["intended_area_m2"]) for z in ZONES}
ZROLE = {z["id"]: z["role"] for z in ZONES}
LEGS = D["experience_review"]["legs"]
SEQ = D["concept_options"][0]["sequence"]


def short(a):
    return a["name"].split(" · ")[0]


def fsize(name):
    p = os.path.join(ART, name)
    return os.path.getsize(p) if os.path.exists(p) else None


# ---------- geometry helpers ----------
def Y(y):
    return SITE_H - y


def poly_edge_dist(px, py, poly):
    best = 1e9
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
        best = min(best, math.hypot(px - (x1 + t * dx), py - (y1 + t * dy)))
    return best


def inside(px, py, poly):
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def label_point(zone, avoid=True):
    poly = zone["polygon"]
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    best, bp = -1e9, (sum(xs) / len(xs), sum(ys) / len(ys))
    x = min(xs)
    while x <= max(xs):
        y = min(ys)
        while y <= max(ys):
            if inside(x, y, poly):
                s = poly_edge_dist(x, y, poly)
                if avoid:
                    for a in ASSETS:
                        d = math.hypot(x - a["position"][0], y - a["position"][1])
                        s = min(s, d - 1.6)
                if s > best:
                    best, bp = s, (x, y)
            y += 0.25
        x += 0.25
    return bp


LABEL_PT = {z["id"]: label_point(z) for z in ZONES}
CENTER_PT = {z["id"]: label_point(z, avoid=False) for z in ZONES}


# ---------- plan svg ----------
def plan_svg(W, H, *, sel=None, names=True, ids=True, assets=True, pins=True, route=True,
             dims=True, order=False, portal_labels=True, vb=(-6, -4, 52, 38), grid=True,
             fs=12, pin_px=11, hero=None, clearance=True, zone_ids_only=False, hl=None, cls="plan"):
    vx, vy, vw, vh = vb
    sc = min(W / vw, H / vh)
    px = lambda p: p / sc  # screen px -> units
    o = []
    o.append(f'<svg class="{cls}" viewBox="{vx} {vy} {vw} {vh}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="CES 2027 배치도 · GEN-04 · Revision 2 · 미승인 개념안">')
    o.append(f'<defs><pattern id="hat" width="{px(7):.3f}" height="{px(7):.3f}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="{px(7):.3f}" height="{px(7):.3f}" fill="#e4e4e7"/><line x1="0" y1="0" x2="0" y2="{px(7):.3f}" stroke="#a1a1aa" stroke-width="{px(1):.3f}"/></pattern></defs>')
    o.append(f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" fill="#f4f4f5"/>')
    # zones
    for z in ZONES:
        pts = " ".join(f"{x:.2f},{Y(y):.2f}" for x, y in z["polygon"])
        role = z["role"]
        fill = {"public": "#e9e7e3", "partner": "#ddd4c5", "operational": "url(#hat)"}[role]
        stroke = "#71717a"
        sw = 1
        if hero and z["id"] == hero:
            fill = "#c3b9a5"
        if hl and z["id"] in hl:
            sw = 2
            stroke = "#18181b"
        o.append(f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>')
    if grid:
        g = []
        for gx in range(0, 41, 5):
            g.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="30" vector-effect="non-scaling-stroke"/>')
        for gy in range(0, 31, 5):
            g.append(f'<line x1="0" y1="{gy}" x2="40" y2="{gy}" vector-effect="non-scaling-stroke"/>')
        o.append(f'<g stroke="#71717a" stroke-opacity=".16" stroke-width="1" vector-effect="non-scaling-stroke" style="vector-effect:non-scaling-stroke">{"".join(g)}</g>')
    o.append(f'<rect x="0" y="0" width="40" height="30" fill="none" stroke="#18181b" stroke-width="2.2" vector-effect="non-scaling-stroke"/>')
    # route
    if route:
        seen = set()
        for eid in ROUTE_IDS:
            e = EDGES[eid]
            a, b = NODES[e["from"]], NODES[e["to"]]
            k = tuple(sorted([tuple(a), tuple(b)]))
            if k in seen:
                continue
            seen.add(k)
            o.append(f'<line x1="{a[0]}" y1="{Y(a[1])}" x2="{b[0]}" y2="{Y(b[1])}" stroke="#234f58" stroke-width="2" stroke-dasharray="6 4" vector-effect="non-scaling-stroke" stroke-linecap="round"/>')
    # assets
    if assets:
        for i, a in enumerate(ASSETS, 1):
            x, y, _ = a["position"]
            w, d, _h = a["dimensions_m"]
            rot = a["rotation_deg"]
            issel = sel == a["id"]
            if issel and clearance:
                c = a["service_clearance_m"]
                o.append(f'<rect x="{-(w/2+c):.2f}" y="{-(d/2+c):.2f}" width="{w+2*c:.2f}" height="{d+2*c:.2f}" transform="translate({x:.2f},{Y(y):.2f}) rotate({-rot})" fill="#b45a36" fill-opacity=".06" stroke="#b45a36" stroke-width="1.2" stroke-dasharray="4 3" vector-effect="non-scaling-stroke"/>')
            fill = "#18181b" if issel else "#3f3f46"
            o.append(f'<rect x="{-w/2:.2f}" y="{-d/2:.2f}" width="{w:.2f}" height="{d:.2f}" transform="translate({x:.2f},{Y(y):.2f}) rotate({-rot})" fill="{fill}" stroke="{"#b45a36" if issel else "#18181b"}" stroke-width="{3 if issel else 1}" vector-effect="non-scaling-stroke"/>')
    # zone labels
    for z in ZONES:
        lx, ly = LABEL_PT[z["id"]]
        zid = z["id"]
        if zone_ids_only:
            o.append(f'<text x="{lx:.2f}" y="{Y(ly)+px(4):.2f}" text-anchor="middle" font-size="{px(fs):.3f}" font-weight="700" fill="#18181b" paint-order="stroke" stroke="#f4f4f5" stroke-width="{px(3):.3f}" stroke-opacity=".8">{zid}</text>')
            continue
        lines = []
        if names:
            lines.append((z["name"], fs + 1, 700, "#18181b", False))
        if ids:
            lines.append((f"{zid} · {ZAREA[zid]} ㎡", 12, 500, "#52525b", False))
        yy = Y(ly) - px((len(lines) - 1) * 8)
        for t, f, w_, col, mono in lines:
            o.append(f'<text x="{lx:.2f}" y="{yy+px(4):.2f}" text-anchor="middle" font-size="{px(f):.3f}" font-weight="{w_}" fill="{col}" {"font-family=\"Consolas,monospace\"" if mono else ""} paint-order="stroke" stroke="#f4f4f5" stroke-width="{px(3):.3f}" stroke-opacity=".75" stroke-linejoin="round">{E(t)}</text>')
            yy += px(f + 3)
    # order badges
    if order:
        pts = []
        for n, zid in enumerate(SEQ, 1):
            cx, cy = CENTER_PT[zid]
            pts.append((cx, Y(cy), n, zid))
        o.append('<polyline points="' + " ".join(f"{a:.2f},{b:.2f}" for a, b, _, _ in pts) + f'" fill="none" stroke="#18181b" stroke-width="1.5" stroke-dasharray="2 4" vector-effect="non-scaling-stroke"/>')
        for cx, cy, n, zid in pts:
            r = px(12)
            o.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.3f}" fill="#18181b" stroke="#fff" stroke-width="{px(2):.3f}"/><text x="{cx:.2f}" y="{cy+px(4.5):.2f}" text-anchor="middle" font-size="{px(13):.3f}" font-weight="700" fill="#fff">{n}</text>')
    # pins
    if assets and pins:
        for i, a in enumerate(ASSETS, 1):
            x, y, _ = a["position"]
            issel = sel == a["id"]
            r = px(pin_px + (2 if issel else 0))
            o.append(f'<circle cx="{x:.2f}" cy="{Y(y):.2f}" r="{r:.3f}" fill="#18181b" stroke="{"#b45a36" if issel else "#fff"}" stroke-width="{px(2.5 if issel else 1.5):.3f}"/><text x="{x:.2f}" y="{Y(y)+px(4):.2f}" text-anchor="middle" font-size="{px(12 if pin_px>=10 else 10):.3f}" font-weight="700" fill="#fff">{i}</text>')
    # portals
    ent = [("ENTRY-MAIN", (0, 8), True, "주 입구", "in"), ("ENTRY-PARTNER", (0, 22), False, "파트너 입구", "in"),
           ("EXIT-PUBLIC", (40, 3), True, "공개 출구", "out"), ("EXIT-PARTNER", (40, 22), False, "파트너 출구", "out")]
    for pid, (x, y), used, label, kind in ent:
        fill = "#18181b" if used else "#fafafa"
        o.append(f'<circle cx="{x}" cy="{Y(y)}" r="{px(6.5):.3f}" fill="{fill}" stroke="#18181b" stroke-width="{px(2):.3f}"/>')
        if portal_labels:
            right = kind == "out"
            ax = x + px(12) if right else x - px(12)
            anc = "start" if right else "end"
            st = "경로 반영" if used else "경로 미계산"
            o.append(f'<text x="{ax:.2f}" y="{Y(y)-px(1):.2f}" text-anchor="{anc}" font-size="{px(12):.3f}" font-weight="700" fill="#18181b">{label}</text>')
            o.append(f'<text x="{ax:.2f}" y="{Y(y)+px(13):.2f}" text-anchor="{anc}" font-size="{px(11):.3f}" font-weight="500" fill="{"#17664a" if used else "#52525b"}">{st}</text>')
    # dims
    if dims:
        yb = 30 + px(22)
        o.append(f'<g stroke="#52525b" stroke-width="1" vector-effect="non-scaling-stroke" fill="none"><line x1="0" y1="{yb:.2f}" x2="40" y2="{yb:.2f}" vector-effect="non-scaling-stroke"/><line x1="0" y1="{yb-px(5):.2f}" x2="0" y2="{yb+px(5):.2f}" vector-effect="non-scaling-stroke"/><line x1="40" y1="{yb-px(5):.2f}" x2="40" y2="{yb+px(5):.2f}" vector-effect="non-scaling-stroke"/></g>')
        o.append(f'<text x="20" y="{yb+px(16):.2f}" text-anchor="middle" font-size="{px(12):.3f}" font-weight="600" fill="#52525b" paint-order="stroke" stroke="#f4f4f5" stroke-width="{px(3):.3f}">40 m</text>')
        xr = 40 + px(30) if portal_labels else 40 + px(22)
        o.append(f'<g stroke="#52525b" stroke-width="1" vector-effect="non-scaling-stroke"><line x1="{xr:.2f}" y1="0" x2="{xr:.2f}" y2="30" vector-effect="non-scaling-stroke"/><line x1="{xr-px(5):.2f}" y1="0" x2="{xr+px(5):.2f}" y2="0" vector-effect="non-scaling-stroke"/><line x1="{xr-px(5):.2f}" y1="30" x2="{xr+px(5):.2f}" y2="30" vector-effect="non-scaling-stroke"/></g>')
        o.append(f'<text x="{xr+px(8):.2f}" y="{15+px(4):.2f}" text-anchor="start" font-size="{px(12):.3f}" font-weight="600" fill="#52525b">30 m</text>')
    o.append("</svg>")
    return "".join(o)


# ---------- icons (stroke 1.5, 24 grid; same family as shipped nav icons) ----------
IC = {
    "project": '<rect x="4" y="4" width="6.5" height="6.5" rx="1"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1"/>',
    "brief": '<path d="M7 3.5h7l4 4V20.5H7z"/><path d="M14 3.5v4h4M9.5 12h6M9.5 15.5h6"/>',
    "concept": '<rect x="4" y="4" width="6" height="16" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="13" y="14" width="7" height="6" rx="1"/>',
    "spatial": '<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M4 12h8M12 4v16M12 15h8"/>',
    "review": '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 12.3l2.5 2.5 4.5-5"/>',
    "out": '<path d="M7 3.5h7l4 4V20.5H7z"/><path d="M14 3.5v4h4M10 14h5M13 11.5l2.5 2.5-2.5 2.5"/>',
    "chev": '<path d="M7 10l5 5 5-5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    "fit": '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    "pan": '<path d="M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3"/>',
    "undo": '<path d="M9 7L4 12l5 5M4 12h10a6 6 0 010 8"/>',
    "more": '<circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "ext": '<path d="M9 5H5v14h14v-4M13 5h6v6M19 5l-8 8"/>',
    "dl": '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M5 20h14"/>',
    "layers": '<path d="M12 4l8 4-8 4-8-4zM4 12l8 4 8-4M4 16l8 4 8-4"/>',
}


def ic(name, size=20):
    return f'<svg class="ic" style="width:{size}px;height:{size}px" viewBox="0 0 24 24" aria-hidden="true">{IC[name]}</svg>'


NAV = [("project", "프로젝트"), ("brief", "브리프"), ("concept", "컨셉"), ("spatial", "공간"), ("review", "검토"), ("out", "산출물")]
CSS = open(os.path.join(ROOT, r"docs\design\product-ui-v2-exterior\src\v2.css"), encoding="utf8").read()


def page(body, w, h, title="", extra_css=""):
    return f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{E(title)}</title><meta name="viewport" content="width={w}"><style>{CSS}{extra_css}</style></head><body>{body}</body></html>'
