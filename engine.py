"""Exhibit OS spatial concept validation, change tracking and SVG rendering.

NOT a building code compliance, accessibility, robotics safety, or construction tool.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from collections import defaultdict, deque
from pathlib import Path
from html import escape as html_escape
from textwrap import wrap

from jsonschema import Draft202012Validator
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box
from route_selection import resolve_route_selection, RouteSelectionError, route_usage, route_notes

BASE = Path(__file__).resolve().parent
EPS = 1e-5


def load(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def unique_ids(items, label: str, emit):
    seen = set()
    for item in items:
        key = item.get("id")
        if key in seen:
            emit("DUPLICATE_ID", "error", key, f"Duplicate {label} id")
        seen.add(key)
    return seen


def asset_shape(asset):
    w, d, _ = asset["dimensions_m"]
    shape = box(-w/2, -d/2, w/2, d/2)
    shape = rotate(shape, asset["rotation_deg"], origin=(0, 0), use_radians=False)
    x, y, _ = asset["position"]
    return translate(shape, xoff=x, yoff=y)


def service_envelope(footprint, clearance_m):
    """Required service footprint, including the square corners of a rotated asset."""
    return footprint.buffer(clearance_m, cap_style=3, join_style=2)


def covered_with_tolerance(container, footprint):
    """Containment uses the existing EPS metre tolerance, including boundary contact."""
    return container.buffer(EPS).covers(footprint)


def overlaps_above_tolerance(first, second):
    """Contact alone is allowed; intersection greater than EPS square metres is not."""
    return first.intersection(second).area > EPS


def validate(model: dict) -> dict:
    issues = []
    def emit(code, level, entity, message):
        issues.append(dict(code=code, severity=level, entity=entity, message=message))

    schema = load(BASE/"spatial.schema.json")
    structural = sorted(Draft202012Validator(schema).iter_errors(model), key=lambda e: str(e.path))
    for e in structural:
        emit("SCHEMA", "error", "/".join(map(str,e.path)), e.message)
    if structural:
        return dict(valid=False, errors=len(structural), warnings=0, issues=issues,
                    scope="schema only, further geometry checks skipped")

    site = Polygon(model["site"]["boundary"])
    if not site.is_valid or site.area <= 0:
        emit("SITE_POLYGON", "error", "SITE-001", "Site boundary must be valid and nonzero")
        return dict(valid=False, errors=1, warnings=0, issues=issues)
    if abs(site.area-model["site"]["nominal_area_m2"]) > EPS:
        emit("SITE_AREA", "error", "SITE-001", f"Site area {site.area:.3f} differs from nominal")

    zone_ids = unique_ids(model["zones"], "zone", emit)
    asset_ids = unique_ids(model["assets"], "asset", emit)
    scene_ids = unique_ids(model["scenes"], "scene", emit)
    unique_ids(model["deliverables"], "deliverable", emit)
    zone_shapes = {}
    zone_area = 0.0
    for zone in model["zones"]:
        pid = zone["id"]
        shape = Polygon(zone["polygon"])
        if not shape.is_valid or shape.area <= EPS:
            emit("ZONE_POLYGON", "error", pid, "Invalid or zero-area polygon")
            continue
        zone_shapes[pid] = shape
        zone_area += shape.area
        if abs(shape.area-zone["intended_area_m2"]) > EPS:
            emit("ZONE_AREA", "error", pid, f"Actual {shape.area:.3f}㎡ != registered {zone['intended_area_m2']:.3f}㎡")
        if not site.buffer(EPS).covers(shape):
            emit("OUT_OF_SITE", "error", pid, "Zone polygon extends beyond site")
    if abs(zone_area-site.area) > EPS:
        emit("AREA_SUM", "error", "SITE-001", f"Zone total {zone_area:.3f}㎡ != site {site.area:.3f}㎡")

    pairs = list(zone_shapes.items())
    for n, (a, ashape) in enumerate(pairs):
        for b, bshape in pairs[n+1:]:
            overlap = ashape.intersection(bshape).area
            if overlap > EPS:
                emit("ZONE_OVERLAP", "error", f"{a}+{b}", f"Overlapping {overlap:.3f}㎡")
    if zone_shapes:
        from shapely.ops import unary_union
        gap = site.difference(unary_union(list(zone_shapes.values()))).area
        if gap > EPS:
            emit("UNASSIGNED_AREA", "error", "SITE-001", f"Unassigned {gap:.3f}㎡")

    for sc in model["scenes"]:
        if sc["zone_id"] not in zone_ids:
            emit("SCENE_ZONE_REF", "error", sc["id"], "Scene references nonexisting zone")
        for aid in sc["asset_ids"]:
            if aid not in asset_ids:
                emit("SCENE_ASSET_REF", "error", sc["id"], f"Scene references missing asset {aid}")
    for z in model["zones"]:
        for sid in z["scene_ids"]:
            if sid not in scene_ids:
                emit("ZONE_SCENE_REF", "error", z["id"], f"Zone references missing scene {sid}")

    site_height = model["site"].get("height_m")
    if site_height is None:
        emit("SITE_HEIGHT_UNKNOWN", "review", model["site"]["id"], "Site height not supplied; overhead clearance was not evaluated")
    for asset in model["assets"]:
        aid = asset["id"]
        if asset["zone_id"] not in zone_shapes:
            emit("ASSET_ZONE_REF", "error", aid, f"Unknown zone {asset['zone_id']}")
            continue
        obj = asset_shape(asset)
        if not covered_with_tolerance(zone_shapes[asset["zone_id"]], obj):
            emit("ASSET_OUT_OF_ZONE", "error", aid, "Asset footprint leaves associated zone")
        clearance = service_envelope(obj, asset["service_clearance_m"])
        if not covered_with_tolerance(zone_shapes[asset["zone_id"]], clearance):
            emit("SERVICE_CLEARANCE", "error", aid, "Required service-clearance buffer leaves assigned zone; cannot accept this footprint")
        if site_height is not None and asset["position"][2]+asset["dimensions_m"][2] > site_height+EPS:
            emit("ASSET_HEIGHT", "error", aid, "Asset exceeds assumed site height")
    for idx, a in enumerate(model["assets"]):
        for b in model["assets"][idx+1:]:
            if overlaps_above_tolerance(asset_shape(a), asset_shape(b)):
                emit("ASSET_COLLISION", "error", f"{a['id']}+{b['id']}", "Asset footprints intersect")
            elif overlaps_above_tolerance(service_envelope(asset_shape(a), a["service_clearance_m"]),
                                          service_envelope(asset_shape(b), b["service_clearance_m"])):
                emit("ASSET_SERVICE_CLEARANCE", "error", f"{a['id']}+{b['id']}", "Required service-clearance footprints overlap")

    # Site obstacles overlay zone polygons; they are NOT additional assignable floor area.
    obstacle_shapes = []
    unique_ids(model["site"]["obstacles"], "obstacle", emit)
    for obst in model["site"]["obstacles"]:
        shp = Polygon(obst["polygon"])
        if not shp.is_valid or shp.area <= EPS:
            emit("OBSTACLE_POLYGON", "error", obst["id"], "Invalid obstacle footprint")
            continue
        if not site.buffer(EPS).covers(shp):
            emit("OBSTACLE_OUTSIDE", "error", obst["id"], "Obstacle leaves site")
        obstacle_shapes.append((obst["id"],shp))
        for asset in model["assets"]:
            shape=asset_shape(asset)
            if overlaps_above_tolerance(shp, shape):
                emit("OBSTACLE_ASSET_COLLISION", "error", f"{obst['id']}+{asset['id']}", "Fixed obstacle intersects display footprint")
            elif overlaps_above_tolerance(shp, service_envelope(shape, asset["service_clearance_m"])):
                emit("OBSTACLE_SERVICE_CLEARANCE", "error", f"{obst['id']}+{asset['id']}", "Fixed obstacle intersects required service clearance")

    nodes = model["circulation"]["nodes"]
    node_ids = unique_ids(nodes, "path node", emit)
    point_by_id = {n["id"]: n["point"] for n in nodes}
    graph = defaultdict(set)
    for node in nodes:
        if not site.buffer(EPS).covers(Point(node["point"])):
            emit("PATH_NODE_OUTSIDE", "error", node["id"], "Route node lies outside site")
    for edge in model["circulation"]["edges"]:
        src, dst = edge["from"], edge["to"]
        if src not in node_ids or dst not in node_ids:
            emit("PATH_EDGE_REF", "error", edge["id"], "Route edge references missing node")
            continue
        if src == dst:
            emit("PATH_SELF_LOOP", "error", edge["id"], "Route edge cannot be self-loop")
        segment = LineString([point_by_id[src],point_by_id[dst]])
        if not site.buffer(EPS).covers(segment):
            emit("PATH_OUTSIDE", "error", edge["id"], "Route line leaves site")
        # A width-bearing route is a corridor, not merely a topology line.
        # Collision checks use the proposed width, but do NOT imply legal egress approval.
        corridor = segment.buffer(edge["width_m"] / 2, cap_style=2, join_style=2)
        for asset in model["assets"]:
            if corridor.intersection(asset_shape(asset)).area > EPS:
                emit("PATH_ASSET_COLLISION", "error", f"{edge['id']}+{asset['id']}", "Proposed route corridor overlaps asset footprint")
        for oid, obstacle in obstacle_shapes:
            if corridor.intersection(obstacle).area > EPS:
                emit("PATH_OBSTACLE_COLLISION", "error", f"{edge['id']}+{oid}", "Proposed route corridor overlaps fixed obstacle")
        graph[src].add(dst)
        graph[dst].add(src)
    entrance = model["circulation"]["entrance_node_id"]
    exit_ = model["circulation"]["exit_node_id"]
    if 'route_selection' in model['circulation']:
        try:
            selected_entrance,selected_exit,_=resolve_route_selection(model['site'],model['circulation']['route_selection'])
            for marker,node_id in ((selected_entrance,entrance),(selected_exit,exit_)):
                if node_id not in point_by_id or math.dist(marker['point'],point_by_id[node_id])>EPS:
                    emit('ROUTE_SELECTION_ENDPOINT','error',marker['id'],
                         f'Selected portal must match circulation node {node_id}')
        except RouteSelectionError as exc:
            emit(exc.code,'error',exc.details.get('entity','SITE-001'),str(exc))
    reached = {entrance}
    q = deque([entrance])
    while q:
        current = q.popleft()
        for neighbor in graph[current]:
            if neighbor not in reached:
                reached.add(neighbor); q.append(neighbor)
    if entrance not in node_ids or exit_ not in reached:
        emit("PATH_DISCONNECTED", "error", "SITE-001", "Exit not connected to entrance")
    for z in model["zones"]:
        nid = z["access_node_id"]
        if nid not in reached:
            emit("ZONE_PATH_DISCONNECTED", "error", z["id"], f"Zone access node {nid} unreachable")
        elif z["id"] in zone_shapes and not zone_shapes[z["id"]].buffer(EPS).covers(Point(point_by_id[nid])):
            emit("ACCESS_POINT_OUTSIDE", "error", z["id"], "Access node not inside its zone")

    known_ids = zone_ids | asset_ids | scene_ids | {model["site"]["id"]} | {d["id"] for d in model["deliverables"]}
    for d in model["deliverables"]:
        for dep in d["depends_on"]:
            if dep not in known_ids:
                emit("DELIVERABLE_REF", "error", d["id"], f"Unknown dependency {dep}")
        if d["source_revision"] > model["revision"]:
            emit("REVISION_AHEAD", "error", d["id"], "Deliverable from a future revision")
        if d["status"] == "approved" and d["source_revision"] != model["revision"]:
            emit("REVISION_STALE", "error", d["id"], "Approved deliverable does not match revision")
    if model["site"]["status"] != "surveyed_approved":
        emit("SITE_UNVERIFIED", "review", "SITE-001", "Site geometry and dimensions are concept assumptions; no measured data")
    for r in model["risk_register"]:
        emit("OPEN_RISK", "review", r["id"], r["message"])
    errors = sum(i["severity"] == "error" for i in issues)
    warnings = sum(i["severity"] == "warning" for i in issues)
    return {"valid": errors == 0,"errors":errors,"warnings":warnings,
            "review_items":sum(i["severity"] == "review" for i in issues),
            "metrics":{"site_area_m2":site.area,"allocated_zone_area_m2":zone_area,
                       "zones":len(model["zones"]),"assets":len(model["assets"]),
                       "path_nodes":len(nodes),"path_edges":len(model["circulation"]["edges"]),
                       "revision":model["revision"]},
            "scope":"Geometric concept validation ONLY. No code compliance or site approval.",
            "issues":issues}


def impacted_outputs(model:dict, changed_id:str) -> list[str]:
    """Conservative transitive dependency closure, used to mark stale artifacts."""
    impacted = {changed_id}
    changed = True
    while changed:
        changed = False
        for d in model["deliverables"]:
            if d["id"] not in impacted and any(ref in impacted for ref in d["depends_on"]):
                impacted.add(d["id"]); changed = True
    return sorted(d["id"] for d in model["deliverables"] if d["id"] in impacted)


def change_asset(model:dict, asset_id:str, dx:float, dy:float, reason:str) -> tuple[dict,dict]:
    new = copy.deepcopy(model)
    asset = next((a for a in new["assets"] if a["id"] == asset_id), None)
    if asset is None:
        raise ValueError(f"Missing asset {asset_id}")
    before = list(asset["position"])
    asset["position"][0] += dx
    asset["position"][1] += dy
    new["revision"] += 1
    impacted = impacted_outputs(new, asset_id)
    for d in new["deliverables"]:
        if d["id"] in impacted:
            d["status"] = "stale"
    new["revisions"].append({"revision":new["revision"],"kind":"asset_move","reason":reason,
                            "asset_id":asset_id,"before":before,"after":asset["position"],
                            "impacted_outputs":impacted,"approval":"unapproved"})
    return new,{"asset":asset_id,"from":before,"to":asset["position"],
                "revision":new["revision"],"stale_outputs":impacted}

COLORS = ["#286589","#427b8f","#536d85","#537b9c","#d7a15e","#41857b","#7b7099","#817c8e","#907168","#25485c","#4a5162"]

def render_svg(model:dict, report:dict) -> str:
    site = Polygon(model["site"]["boundary"])
    left,bottom,right,top = site.bounds
    scale = min(41.5, 760 / (right-left), 580 / (top-bottom))
    ox,oy=60,70
    def xy(p): return ox+(p[0]-left)*scale, oy+(top-p[1])*scale
    def shape_points(points): return " ".join(f"{xy(p)[0]:.1f},{xy(p)[1]:.1f}" for p in points)
    usage=route_usage(model)
    scope_lines=[line for note in route_notes(model) for line in wrap(note,100)]
    height=max(770,745+17*len(scope_lines))
    items=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="{height}" viewBox="0 0 1320 {height}">',
           f'<rect width="1320" height="{height}" fill="#0c1420"/>',
           '<style>text{font-family:NanumSquare,NotoSansCJK,AppleSDGothicNeo,MalgunGothic,sans-serif} .title{fill:#e6edf4;font-size:25px;font-weight:700}.label{fill:#d7eaf6;font-size:13px;font-weight:600}.sub{fill:#a9bbc8;font-size:12px}</style>',
           f'<text x="55" y="38" class="title">EXHIBIT OS / {html_escape(model["case_id"])} / Spatial Model v{html_escape(model["schema_version"])}</text>',
           f'<text x="1260" y="37" fill="#ebaf70" text-anchor="end" font-size="13">CONCEPT ONLY · REV {model["revision"]} · {html_escape(model["site"]["status"])}</text>']
    for i,z in enumerate(model["zones"]):
        points=shape_points(z["polygon"])
        shape=Polygon(z["polygon"]); rp=shape.representative_point();tx,ty=xy([rp.x,rp.y])
        color = COLORS[i%len(COLORS)]
        items += [f'<polygon points="{points}" fill="{color}" fill-opacity="0.68" stroke="#c2d0dd" stroke-width="1.5"/>',
                  f'<text x="{tx:.1f}" y="{ty-4:.1f}" text-anchor="middle" class="label">{html_escape(z["id"])}</text>',
                  f'<text x="{tx:.1f}" y="{ty+15:.1f}" text-anchor="middle" class="sub">{z["intended_area_m2"]} m²</text>']
    coords={n['id']:n['point'] for n in model['circulation']['nodes']}
    for e in model['circulation']['edges']:
        x1,y1=xy(coords[e['from']]);x2,y2=xy(coords[e['to']])
        items.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#e1dd9e" stroke-opacity="0.82" stroke-width="2.5" stroke-dasharray="8 6"/>')
    for obst in model["site"].get("obstacles",[]):
        items.append(f'<polygon points="{shape_points(obst["polygon"])}" fill="#ee755a" fill-opacity=".72" stroke="#ffcfb6" stroke-width="2"/>')
    for a in model['assets']:
        s=asset_shape(a)
        x,y=xy(a['position']);
        items.append(f'<polygon points="{shape_points(s.exterior.coords[:-1])}" fill="#edf0ef" fill-opacity="0.9" stroke="#172f40" stroke-width="2"/>')
        items.append(f'<text x="{x:.1f}" y="{y-12:.1f}" text-anchor="middle" fill="#ffffff" font-size="11">{html_escape(a["id"])}</text>')
    items.append(f'<polygon points="{shape_points(model["site"]["boundary"])}" fill="none" stroke="#79cde5" stroke-width="4"/>')
    for kind,color in [("entrances","#81dfb4"),("exits","#ffd07f")]:
        for index,portal in enumerate(model["site"].get(kind,[])):
            xx,yy=xy(portal["point"])
            portal_id=portal.get('id',f'{kind.upper()}-{index+1}')
            state=usage['marker_status'].get(portal_id,'unknown')
            label={'computed':'경로망 반영','not_computed':'미계산','unknown':'계산 범위 미확인'}[state]
            fill=color if state=='computed' else '#0c1420'
            dash='' if state=='computed' else ' stroke-dasharray="3 2"'
            items.append(f'<g data-portal-id="{html_escape(portal_id,quote=True)}" data-route-calculation="{state}">'
                         f'<title>{html_escape(portal_id)} · {label}</title>'
                         f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="6" fill="{fill}" stroke="{color}" stroke-width="2"{dash}/></g>')
            if state=='unknown':
                items.append(f'<text x="{xx+10:.1f}" y="{yy+4:.1f}" class="sub">?</text>')
    items+=['<rect x="925" y="70" width="340" height="613" rx="14" fill="#162435" stroke="#344459"/>',
            '<text x="949" y="108" fill="#dbe9f3" font-size="20" font-weight="700">ZONE PROGRAM</text>']
    for i,z in enumerate(model['zones']):
        y=145+i*41
        label=html_escape(z['name'])
        if len(label)>23:label=label[:22]+'…'
        items.append(f'<rect x="949" y="{y-11}" width="12" height="12" rx="2" fill="{COLORS[i%len(COLORS)]}"/>')
        items.append(f'<text x="973" y="{y}" class="label">{z["id"]} · {label}</text>')
        items.append(f'<text x="1239" y="{y+17}" fill="#a9bbc8" text-anchor="end" font-size="11">{z["intended_area_m2"]}㎡</text>')
    items.append(f'<text x="948" y="635" fill="#74d4b5" font-size="14">Geometry errors: {report["errors"]} · open reviews: {report.get("review_items",0)}</text>')
    for i,line in enumerate(scope_lines):
        items.append(f'<text x="56" y="{706+17*i}" class="sub">{html_escape(line)}</text>')
    items.append(f'<text x="56" y="{height-28}" fill="#d2a97c" font-size="13">NOT FOR CONSTRUCTION · dimensions/access, building codes and equipment safety UNVERIFIED</text>')
    items.append('</svg>')
    return '\n'.join(items)


def main():
    ap=argparse.ArgumentParser(description="EXHIBIT OS / CASE-001 spatial concept engine")
    sub=ap.add_subparsers(dest="cmd",required=True)
    val=sub.add_parser('validate',help='validate JSON Schema and geometry')
    val.add_argument('--input',default=str(BASE/'case001_spatial.json'))
    val.add_argument('--report',default=str(BASE/'validation_report.json'))
    val.add_argument('--svg',default=str(BASE/'case001_plan.svg'))
    ch=sub.add_parser('move-asset',help='make a new unapproved revision, mark dependent outputs stale')
    ch.add_argument('--input',default=str(BASE/'case001_spatial.json'))
    ch.add_argument('--asset',default='PLC-ATLAS')
    ch.add_argument('--dx',type=float,default=0.5)
    ch.add_argument('--dy',type=float,default=0)
    ch.add_argument('--reason',default='Concept layout exploration')
    ch.add_argument('--out',default=str(BASE/'case001_changed.json'))
    args=ap.parse_args()
    if args.cmd=='validate':
        model=load(args.input);report=validate(model)
        Path(args.report).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        if 'metrics' in report:
            Path(args.svg).write_text(render_svg(model,report),encoding='utf-8')
        print(json.dumps({'valid':report['valid'],'errors':report['errors'],'warnings':report['warnings'],
                          'reviews':report.get('review_items',0),'metrics':report.get('metrics')},ensure_ascii=False))
        raise SystemExit(0 if report['valid'] else 2)
    elif args.cmd=='move-asset':
        model=load(args.input)
        changed,delta=change_asset(model,args.asset,args.dx,args.dy,args.reason)
        Path(args.out).write_text(json.dumps(changed,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(delta,ensure_ascii=False))

if __name__=='__main__': main()
