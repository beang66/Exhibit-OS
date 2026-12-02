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

from jsonschema import Draft202012Validator
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box
from exhibit_font import portable_font_css
from route_selection import resolve_route_selection, RouteSelectionError, route_usage, route_notes
from svg_annotations import (Labels, display_number, entity_numbers, fit_text, legend_only,
    plan_candidates, text as svg_text, wrap_text, zone_candidates, zone_display_ids)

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

def zone_fill(zone):
    return {'partner': '#cbbda6', 'operational': '#c7c7c3'}.get(zone.get('role'), '#e8e3d8')


def render_svg(model:dict, report:dict, *, standalone=True) -> str:
    """A readable display of the same model; labels never become geometry inputs."""
    site = Polygon(model["site"]["boundary"])
    left,bottom,right,top = site.bounds
    scale = min(41.5, 760 / (right-left), 580 / (top-bottom))
    ox,oy=60,70
    def xy(p): return ox+(p[0]-left)*scale, oy+(top-p[1])*scale
    def shape_points(points): return " ".join(f"{x:.1f},{y:.1f}" for x,y in map(xy,points))
    def screen_shape(shape): return Polygon([xy(point) for point in shape.exterior.coords])
    def accessible(row):
        return row['id'] + (' · ' + row['name'] if row.get('name') and row['name'] != row['id'] else '')
    def entity_polygon(points, row, kind, attrs):
        name=html_escape(accessible(row),quote=True)
        return (f'<polygon points="{shape_points(points)}" data-entity="{html_escape(row["id"],quote=True)}" '
                f'data-kind="{kind}" role="img" aria-label="{name}" {attrs}><title>{name}</title></polygon>')

    obstacles=model["site"].get("obstacles",[])
    entities=[(row,Polygon(row['polygon']),'obstacle') for row in obstacles]
    entities += [(row,asset_shape(row),'asset') for row in model['assets']]
    numbers=entity_numbers([row['id'] for row,_,_ in entities])
    numbered=list(zip(numbers,entities))
    aliases=zone_display_ids(model['zones'])
    labels=Labels((18,66,895,668),size=16,text_class='annotation')
    geometry=[]
    for zone in model["zones"]:
        geometry.append(entity_polygon(zone['polygon'],zone,'zone',
            f'fill="{zone_fill(zone)}" fill-opacity="0.68" stroke="#918b7e" stroke-width="1.5"'))
    coords={node['id']:node['point'] for node in model['circulation']['nodes']}
    for edge in model['circulation']['edges']:
        x1,y1=xy(coords[edge['from']]);x2,y2=xy(coords[edge['to']])
        geometry.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                        'stroke="#5b564a" stroke-opacity="0.82" stroke-width="2.5" stroke-dasharray="8 6"/>')
    rects={}
    for number,(row,shape,kind) in numbered:
        attrs=(f'fill="#a89b82" fill-opacity=".72" stroke="#746650" stroke-width="2"' if kind=='obstacle'
               else 'fill="#292925" fill-opacity=".9" stroke="#393831" stroke-width="2"')
        geometry.append(entity_polygon(shape.exterior.coords[:-1],row,kind,
                                       attrs+f' data-entity-number="{number:02d}"'))
        rects[number]=screen_shape(shape).bounds
    geometry.append(f'<polygon points="{shape_points(model["site"]["boundary"])}" '
                    'fill="none" data-kind="boundary" stroke="#393831" stroke-width="3"/>')
    usage=route_usage(model)
    for kind,color in [("entrances","#24634f"),("exits","#965c38")]:
        for index,portal in enumerate(model["site"].get(kind,[])):
            xx,yy=xy(portal["point"])
            portal_id=portal.get('id',f'{kind.upper()}-{index+1}')
            state=usage['marker_status'].get(portal_id,'unknown')
            label={'computed':'경로망 반영','not_computed':'미계산','unknown':'계산 범위 미확인'}[state]
            fill=color if state=='computed' else '#f5f2eb'
            dash='' if state=='computed' else ' stroke-dasharray="3 2"'
            name=html_escape(portal_id+' · '+label,quote=True)
            geometry.append(f'<g data-portal-id="{html_escape(portal_id,quote=True)}" data-route-calculation="{state}" '
                            f'role="img" aria-label="{name}"><title>{name}</title>'
                            f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="6" fill="{fill}" stroke="{color}" stroke-width="2"{dash}/></g>')
            labels.reserve((xx-8,yy-8,xx+8,yy+8))
            if state=='unknown':
                geometry.append(svg_text(xx+10,yy+4,'?',cls='sub'))
                labels.reserve_text(xx+10,yy+4,'?',anchor='start')

    unplaced=set()
    for number,(row,shape,kind) in sorted(numbered,key=lambda pair:pair[0]):
        center=xy(shape.representative_point().coords[0])
        placed=labels.place(f'{number:02d}',plan_candidates(rects[number],center,f'{number:02d}',size=16),
            name=row['id'],number=number,full_label=accessible(row),allow_crowded=False,
            avoid=[rect for key,rect in rects.items() if key!=number])
        if not placed:
            unplaced.add(row['id'])
            geometry.append(legend_only(row['id'],accessible(row)))
    for zone in model['zones']:
        shape=screen_shape(Polygon(zone['polygon']))
        center=shape.representative_point().coords[0]
        alias=aliases[zone['id']]
        full=accessible(zone)+' · '+display_number(zone['intended_area_m2'])+'㎡'
        candidates=zone_candidates(center,dx=160,dy=100,step=10)
        placed=False
        for label in (alias+' · '+display_number(zone['intended_area_m2'])+'㎡',alias):
            placed=labels.place(label,candidates,name=zone['id'],full_label=full,
                inside=shape,avoid=list(rects.values()),allow_crowded=False)
            if placed:break
        if not placed:
            placed=labels.place(alias,plan_candidates(shape.bounds,center,alias,size=16),name=zone['id'],
                full_label=full,avoid=list(rects.values()),allow_crowded=False)
        if not placed:
            unplaced.add(zone['id'])
            geometry.append(legend_only(zone['id'],full))

    # Full source IDs remain visible in the legend and in accessible entity titles.
    zone_rows=[];cursor=136
    for zone in model['zones']:
        key=zone['id'];alias=aliases[key]
        raw_name=zone.get('name',key)
        heading=alias+' · '+raw_name if alias!=raw_name else alias
        zone_rows.append(f'<g data-legend-for="{html_escape(key,quote=True)}"><title>{html_escape(accessible(zone))}</title>'
                         f'<rect x="949" y="{cursor-12}" width="12" height="12" rx="2" fill="{zone_fill(zone)}"/>'
                         +svg_text(973,cursor,fit_text(heading,274,size=14),cls='legend'))
        cursor+=18
        if alias!=key:
            for segment in wrap_text(key,274,size=12):
                zone_rows.append(svg_text(973,cursor,segment,cls='sub'))
                cursor+=16
        suffix=' · 범례에서 확인' if key in unplaced else ''
        zone_rows.append(svg_text(973,cursor,display_number(zone['intended_area_m2'])+'㎡'+suffix,cls='sub')+'</g>')
        cursor+=28
    panel_bottom=max(196,cursor+28)
    zone_legend=(f'<rect x="925" y="70" width="340" height="{panel_bottom-70}" rx="10" fill="#ece8de" stroke="#c8c2b4"/>'
        +svg_text(949,106,f'존 구성 · {len(model["zones"])}개',cls='heading')+''.join(zone_rows)
        +svg_text(949,panel_bottom-17,f'기하 오류 {report["errors"]} · 추가 검토 {report.get("review_items",0)}',cls='sub'))
    cursor=max(704,panel_bottom+30)
    entity_legend=[]
    if numbered:
        entity_legend.append(svg_text(56,cursor,'전시품·장애물 · 번호는 전체 ID순',cls='heading'))
        cursor+=28
        ordered=sorted(numbered,key=lambda pair:pair[0])
        for index in range(0,len(ordered),2):
            row_bottom=cursor
            for column,(number,(row,shape,kind)) in enumerate(ordered[index:index+2]):
                x=56+column*628
                name=row.get('name') or ('전시품' if kind=='asset' else '장애물')
                entity_legend.append(f'<g data-legend-for="{html_escape(row["id"],quote=True)}" data-entity-number="{number:02d}">'
                    f'<title>{html_escape(accessible(row))}</title>'
                    +svg_text(x,cursor,fit_text(f'{number:02d} · {name}',578,size=14),cls='legend'))
                y=cursor+19
                for segment in wrap_text(row['id'],578,size=12):
                    entity_legend.append(svg_text(x,y,segment,cls='sub'))
                    y+=16
                if kind=='asset':
                    size_label=' × '.join(display_number(value) for value in row['dimensions_m'])+'m'
                    entity_legend.append(svg_text(x,y,size_label,cls='sub'))
                    y+=16
                if row['id'] in unplaced:
                    entity_legend.append(svg_text(x,y,'도형 주변 라벨 공간 부족 · 이 범례에서 확인',cls='sub'))
                    y+=16
                entity_legend.append('</g>')
                row_bottom=max(row_bottom,y+14)
            cursor=row_bottom
    scope=[]
    for note in route_notes(model):
        for segment in wrap_text(note,1208,size=12):
            cursor+=17
            scope.append(svg_text(56,cursor,segment,cls='sub'))
    cursor+=31
    scope.append(svg_text(56,cursor,'미승인 개념 설계 · 시공용 아님 · 실측·안전·법규·장비 조건 별도 확인',cls='notice'))
    height=max(770,cursor+28)
    title='전시 공간 배치 · '+str((model.get('brief') or {}).get('title') or model['case_id'])
    caption=html_escape(title+' · Revision '+str(model['revision']),quote=True)
    style=('text{font-family:ExhibitPretendard,NanumSquare,NotoSansCJK,AppleSDGothicNeo,MalgunGothic,sans-serif;font-variant-numeric:tabular-nums}'
        '.title{fill:#22221f;font-size:23px;font-weight:700}.heading{fill:#2b2a25;font-size:18px;font-weight:700}'
        '.legend{fill:#302f29;font-size:14px;font-weight:600}.sub{fill:#58574f;font-size:12px}'
        '.annotation{fill:#24231f;font-size:16px;font-weight:600;paint-order:stroke;stroke:#f5f2eb;stroke-width:3;stroke-linejoin:round}'
        '.leader{stroke:#918b7e;stroke-width:1;fill:none}.anchor{fill:#918b7e}.notice{fill:#695c41;font-size:13px}')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xml:lang="ko" width="1320" height="{height}" viewBox="0 0 1320 {height}" '
        f'role="img" aria-label="{caption}"><title>{caption}</title>'
        '<desc>번호와 짧은 표시는 전체 ID 범례에 연결됩니다. 표시 숫자는 소수 둘째 자리까지 반올림하며 원본 JSON은 유지됩니다.</desc>'
        f'<rect width="1320" height="{height}" fill="#f5f2eb"/><style>{html_escape(portable_font_css()) if standalone else ""}{style}</style>'
        +svg_text(55,38,fit_text(title,850,size=23),cls='title')
        +svg_text(1260,37,f'미승인 · Revision {model["revision"]}',cls='notice',anchor='end')
        +'<g data-layer="geometry">'+''.join(geometry)+'</g>'
        +'<g data-layer="labels">'+labels.svg()+'</g>'
        +'<g data-layer="legend">'+zone_legend+''.join(entity_legend)+''.join(scope)+'</g></svg>')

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
