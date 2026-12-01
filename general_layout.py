"""Exhibit OS v0.5: geometry-first, brief-driven spatial planning for arbitrary simple 2D site polygons.

This is a deterministic CONCEPT generator, not a building-code or life-safety planner.
Works with explicitly supplied site footprints (JSON or vetted DXF candidate), obstacles,
entrance/exit markers, zone program and exhibit footprints. Does not invent surveyed facts.
"""
from __future__ import annotations
import copy
from collections import deque
from functools import lru_cache
import heapq
import math
import random
from dataclasses import dataclass
from typing import Any

from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

from engine import (asset_shape, render_svg, validate, service_envelope,
                    covered_with_tolerance, overlaps_above_tolerance)
from experience_review import evaluate_itinerary
from ai_engine import BRIEF_FIELDS, normalize_brief, offline_general_concepts
from planning_evidence import normalize_references, planning_review
from visitor_scope import visitor_zone_sequence, zone_role, sync_story_scenes
from route_selection import normalized_portals, resolve_route_selection, RouteSelectionError
from program_authoring import AuthoringError, concept_drafts_for_program, require_confirmed_minimums

MAX_ZONES=25
MAX_AREA=10000
EPS=1e-5

class FeasibilityError(ValueError):
    def __init__(self, code: str, message: str, details: dict | None=None):
        super().__init__(message)
        self.code=code
        self.details=details or {}
    def as_dict(self):
        return {'code':self.code,'message':str(self),'details':self.details}


def _poly(coords: list, label: str):
    try: p=Polygon(coords)
    except Exception as exc:raise FeasibilityError('GEOMETRY',f'{label}: invalid coordinates') from exc
    if not p.is_valid or p.area<EPS or len(p.interiors):
        raise FeasibilityError('GEOMETRY',f'{label}: requires one simple closed 2D polygon (no holes/self-crossing)')
    return p


def _bounds_site(site):
    shape=_poly(site.get('boundary',[]),'site')
    if shape.area>MAX_AREA:
        raise FeasibilityError('SITE_TOO_LARGE',f'Concept engine limited to {MAX_AREA}m² per site for interactive computation')
    obstacles=[]
    for ob in site.get('obstacles',[]):
        p=_poly(ob['polygon'],ob.get('id','obstacle'))
        if not shape.covers(p):raise FeasibilityError('OBSTACLE_OUTSIDE','Obstacle outside site')
        obstacles.append(p)
    for i,a in enumerate(obstacles):
        for b in obstacles[i+1:]:
            if a.intersection(b).area>EPS:
                raise FeasibilityError('OBSTACLE_OVERLAP','Obstacles must not overlap')
    try: portals=normalized_portals(site)
    except RouteSelectionError as exc:raise FeasibilityError(exc.code,str(exc),exc.details) from exc
    for typ,points in portals.items():
        for pt in points:
            if not shape.buffer(0.02).covers(Point(pt['point'])):
                raise FeasibilityError('PORTAL_OUTSIDE',f'{typ} marker {pt.get("id")} is outside site')
    return shape,obstacles


def _normalize_program(program: dict):
    if not isinstance(program,dict):raise FeasibilityError('INVALID_PROGRAM','Expected JSON object')
    try:
        require_confirmed_minimums(program)
        concept_drafts_for_program(program)
    except AuthoringError as exc:
        raise FeasibilityError(exc.code,str(exc),{'issues':exc.issues}) from exc
    if not isinstance(program.get('site'),dict):raise FeasibilityError('INVALID_SITE','Missing site JSON')
    if program.get('geometry_unit','m')!='m':
        raise FeasibilityError('GEOMETRY_UNIT','Program JSON uses metres. Resolve the source unit before generating layouts.')
    height=program['site'].get('height_m')
    if height is not None and (type(height) not in (float,int) or not 0<height<math.inf):
        raise FeasibilityError('SITE_HEIGHT','site.height_m must be a positive finite metre value or omitted if unknown')
    if 'brief' in program:
        if not isinstance(program['brief'],dict):
            raise FeasibilityError('BRIEF','Brief must be an object')
        unknown=set(program['brief'])-set(BRIEF_FIELDS)
        if unknown:raise FeasibilityError('BRIEF','Unknown brief fields: '+', '.join(sorted(unknown)))
        try: normalize_brief(program['brief'],{'site':program['site']})
        except ValueError as exc: raise FeasibilityError('BRIEF',str(exc)) from exc
    if 'references' in program and 'brief' not in program:
        raise FeasibilityError('REFERENCES','A source list requires a project brief')
    site,obs=_bounds_site(program['site'])
    try: resolve_route_selection(program['site'],program.get('route_selection'))
    except RouteSelectionError as exc:raise FeasibilityError(exc.code,str(exc),exc.details) from exc
    zones=program.get('zones') or []
    if not 2<=len(zones)<=MAX_ZONES:
        raise FeasibilityError('ZONE_COUNT',f'Please supply 2–{MAX_ZONES} zones')
    ids=[x.get('id') for x in zones]
    if len(ids)!=len(set(ids)) or not all(isinstance(x,str) and x for x in ids):
        raise FeasibilityError('ZONE_IDS','Zone IDs must be nonempty and unique')
    try: visitor_zone_sequence(zones)
    except ValueError as exc:raise FeasibilityError('ZONE_ROLE_INPUT',str(exc)) from exc
    net=site.area-unary_union(obs).area if obs else site.area
    minima=[];targets=[]
    for z in zones:
        try:
            a=float(z.get('target_area_m2',0));m=float(z.get('min_area_m2',0))
        except (TypeError,ValueError,OverflowError):
            raise FeasibilityError('ZONE_AREA_INPUT',f'{z["id"]}: target and minimum must be finite numbers')
        if (type(z.get('target_area_m2')) is bool or type(z.get('min_area_m2')) is bool
                or not math.isfinite(a) or not math.isfinite(m) or not 0<a<=MAX_AREA or not 0<=m<=a):
            raise FeasibilityError('ZONE_AREA_INPUT',f'{z["id"]}: target area must be positive and ≥ minimum')
        minima.append(m);targets.append(a)
    # Explicit must-touch constraints: absence or invalid references must not be ignored.
    known=set(ids)
    try: normalize_references(program.get('references'),known)
    except ValueError as exc:raise FeasibilityError('REFERENCES',str(exc)) from exc
    seq=program.get('visitor_sequence')
    if seq is not None:
        if (not isinstance(seq,list) or len(seq)<2 or len(seq)>len(ids)
            or not all(isinstance(v,str) and v in known for v in seq)
            or len(seq)!=len(set(seq))):
            raise FeasibilityError('VISITOR_SEQUENCE',
                'visitor_sequence requires 2 or more distinct zone IDs known to this program')
        try: visitor_zone_sequence(zones,seq)
        except ValueError as exc:raise FeasibilityError('VISITOR_SEQUENCE',str(exc)) from exc
    for z in zones:
        required=z.get('adjacent_to',[])
        if not isinstance(required,list) or any(not isinstance(ref,str) for ref in required):
            raise FeasibilityError('ZONE_ADJACENCY_INPUT',f'{z["id"]}: adjacent_to must be an array of zone IDs')
        if z['id'] in required or any(ref not in known for ref in required):
            raise FeasibilityError('ZONE_ADJACENCY_REFERENCE',f'{z["id"]}: unknown zone or self-reference in adjacent_to')
        min_shared=float(z.get('min_shared_boundary_m',0.05))
        if not 0<min_shared<=50:
            raise FeasibilityError('ZONE_ADJACENCY_INPUT',f'{z["id"]}: min_shared_boundary_m must be within (0,50]m')
    if sum(minima)>net+EPS:
        raise FeasibilityError('INSUFFICIENT_AREA',
            f'Minimum usable areas {sum(minima):.1f}㎡ exceed site net area {net:.1f}㎡',
            {'net_area_m2':round(net,3),'minima_m2':round(sum(minima),3)})
    width=float(program.get('route_width_m',1.2))
    if not 0.4<=width<=4.0:raise FeasibilityError('PATH_WIDTH','Concept route width must be 0.4–4m')
    for asset in program.get('assets',[]):
        if asset.get('zone_id') not in ids:
            raise FeasibilityError('ASSET_ZONE',f'{asset.get("id")}: unknown zone')
        dims=asset.get('dimensions_m',[])
        try:
            valid_dims=isinstance(dims,(list,tuple)) and len(dims)==3 and all(type(x) is not bool and 0<float(x)<100 for x in dims)
        except (TypeError,ValueError,OverflowError):
            valid_dims=False
        if not valid_dims:
            raise FeasibilityError('ASSET_DIMENSIONS','Provide exhibit width, depth and height in metres; missing values are not estimated')
        if float(asset.get('service_clearance_m',0))<0:raise FeasibilityError('ASSET_CLEARANCE','Negative clearance')
    return site,obs,zones,targets,minima,net,width


def _halfplane_clip(poly:Polygon, angle:float, fraction:float):
    """Return connected left/right polygons whose areas match a target fraction."""
    n=(math.cos(angle),math.sin(angle)); t=(-n[1],n[0]); coords=list(poly.exterior.coords)
    pp=[p[0]*n[0]+p[1]*n[1] for p in coords]
    qq=[p[0]*t[0]+p[1]*t[1] for p in coords]
    span=max(poly.bounds[2]-poly.bounds[0],poly.bounds[3]-poly.bounds[1],1)
    low=min(pp)-3*span; high=max(pp)+3*span
    qlo=min(qq)-3*span;qhi=max(qq)+3*span
    def half(x):
        return Polygon([(n[0]*v+t[0]*w,n[1]*v+t[1]*w) for v,w in [(low,qlo),(x,qlo),(x,qhi),(low,qhi)]])
    target=poly.area*fraction
    l=min(pp);h=max(pp)
    for _ in range(33):
        mid=(l+h)/2
        if poly.intersection(half(mid)).area<target:l=mid
        else:h=mid
    piece=poly.intersection(half((l+h)/2))
    other=poly.difference(half((l+h)/2))
    if piece.geom_type!='Polygon' or other.geom_type!='Polygon' or any([len(piece.interiors),len(other.interiors)]):
        return None
    if not piece.is_valid or not other.is_valid or min(piece.area,other.area)<EPS:return None
    if abs(piece.area-target)>2e-5:return None
    return piece,other


def _shape_cost(p):
    """Weak perimeter-to-area compactness penalty; not an aesthetic judgement."""
    minx,miny,maxx,maxy=p.bounds
    narrow=min(maxx-minx,maxy-miny)
    return p.length/(math.sqrt(p.area)+EPS)+ (0 if narrow>.8 else 4*(.8-narrow))


def _partition(poly, zone_rows, targets, variant:int, depth:int=0):
    if len(zone_rows)==1:return {zone_rows[0]['id']:poly}
    target_sum=sum(targets)
    s=0;best_k=1;err=float('inf')
    for k in range(1,len(targets)):
        s+=targets[k-1]
        delta=abs(s-target_sum/2)
        if delta<err:err=delta;best_k=k
    cutoff=sum(targets[:best_k])/target_sum
    # Vary preferred orientation; stop if no connected partition is geometrically possible.
    rotations=[0,math.pi/2,math.pi/4,3*math.pi/4]
    preference=rotations[variant%len(rotations):]+rotations[:variant%len(rotations)]
    possibilities=[]
    for rank,angle in enumerate(preference):
        halves=_halfplane_clip(poly,angle,cutoff)
        if halves is None:continue
        a,b=halves
        cost=.38*(_shape_cost(a)+_shape_cost(b)) + rank*(1.5 if depth==0 else .16)
        possibilities.append((cost,rank,a,b))
    if not possibilities:raise FeasibilityError('PARTITION_IMPOSSIBLE','Cannot split concave boundary into contiguous polygon zones with available straight cuts')
    possibilities.sort(key=lambda p:(p[0],p[1]))
    for _,__,a,b in possibilities:
        try:
            x=_partition(a,zone_rows[:best_k],targets[:best_k],variant,depth+1)
            y=_partition(b,zone_rows[best_k:],targets[best_k:],variant,depth+1)
            return x|y
        except FeasibilityError:pass
    raise FeasibilityError('PARTITION_IMPOSSIBLE','No contiguous partition fulfills zone program')


def _coords(poly):
    return [[round(x,8),round(y,8)] for x,y in list(poly.exterior.coords)[:-1]]


def _place_assets(site,obstacles,zones_dict,asset_spec,seed:int,variant:int,site_height):
    used=[];result=[]
    rng=random.Random(seed)
    sorted_assets=sorted(asset_spec,key=lambda a:float(a['dimensions_m'][0])*float(a['dimensions_m'][1]),reverse=True)
    for a in sorted_assets:
        region=zones_dict[a['zone_id']]
        w,d,h=[float(x) for x in a['dimensions_m']]
        if site_height is not None and float(a.get('z_m',0))+h>site_height:
            raise FeasibilityError('HEIGHT_INSUFFICIENT',f'{a["id"]}: exhibit exceeds height')
        clearance=float(a.get('service_clearance_m',0))
        minx,miny,maxx,maxy=region.bounds
        step=max(.24,min(.55,min(w,d)/3))
        xs=[minx+(i+.5)*(maxx-minx)/max(1,math.ceil((maxx-minx)/step)) for i in range(max(1,math.ceil((maxx-minx)/step)))]
        ys=[miny+(j+.5)*(maxy-miny)/max(1,math.ceil((maxy-miny)/step)) for j in range(max(1,math.ceil((maxy-miny)/step)))]
        rp=region.representative_point()
        candidates=[(rp.x,rp.y)] + [(x,y) for x in xs for y in ys]
        best=None
        for x,y in candidates:
            # Evaluate the coordinates that the candidate actually stores.
            x,y=round(x,8),round(y,8)
            for rot in [0,90]:
                shape=translate(rotate(box(-w/2,-d/2,w/2,d/2),rot,origin=(0,0)),xoff=x,yoff=y)
                envelope=service_envelope(shape,clearance)
                if not covered_with_tolerance(region,envelope):
                    continue
                if any(overlaps_above_tolerance(ob,envelope) for ob in obstacles):continue
                if any(overlaps_above_tolerance(sh,envelope) for sh in used):continue
                compact_dist=math.hypot(x-region.centroid.x,y-region.centroid.y)
                # Alternate placements between variants; deterministic results with stable IDs.
                score=compact_dist + (0 if rot==(variant%2)*90 else .035)+ rng.random()*.018
                if best is None or score<best[0]:best=(score,x,y,rot,envelope)
        if best is None:
            raise FeasibilityError('ASSET_NOT_FIT',f'{a["id"]} cannot fit within zone {a["zone_id"]} with clearance',
              {'entity':a['id'],'zone_id':a['zone_id'],'dimensions_m':[w,d,h],'clearance_m':clearance})
        _,x,y,rot,envelope=best
        used.append(envelope)
        result.append({'id':a['id'],'name':a.get('name',a['id']),'zone_id':a['zone_id'],
           'type':a.get('type','concept_exhibit'),'position':[round(x,8),round(y,8),float(a.get('z_m',0))],
           'rotation_deg':rot,'dimensions_m':[w,d,h],'service_clearance_m':clearance,
           'status':'concept_unapproved','evidence':'Auto-placed hypothetical footprint; verify supplier specifications, load and safety'})
    return result


def _routing(site,obstacles,zones,assets,siteinfo,width,resolution,visitor_sequence=None,route_selection=None):
    """4-neighbour path search on true free-space geometry, including object clearances."""
    try: entrance,exit_,selection_source=resolve_route_selection(siteinfo,route_selection)
    except RouteSelectionError as exc:raise FeasibilityError(exc.code,str(exc),exc.details) from exc
    clearance=width/2+0.01
    free=site.buffer(-clearance)
    blockers=[p.buffer(clearance) for p in obstacles]+[asset_shape(a).buffer(clearance) for a in assets]
    if blockers:free=free.difference(unary_union(blockers))
    if free.is_empty:raise FeasibilityError('NO_WALKABLE_SPACE','No space remains after applying route width and blockers')
    minx,miny,maxx,maxy=site.bounds
    nx=math.ceil((maxx-minx)/resolution);ny=math.ceil((maxy-miny)/resolution)
    if nx*ny>15000:
        raise FeasibilityError('ROUTING_GRID_LIMIT','Floorplan grid exceeds interactive limit; increase route grid resolution to 0.75–1.5m')
    prepared=prep(free)
    coords={}
    for i in range(nx):
        x=minx+(i+.5)*(maxx-minx)/nx
        for j in range(ny):
            y=miny+(j+.5)*(maxy-miny)/ny
            if prepared.covers(Point(x,y)):coords[(i,j)]=(round(x,7),round(y,7))
    if not coords:raise FeasibilityError('NO_ROUTE_GRID','No path grid fits corridor width')
    adjacency={}
    for key,p in coords.items():
        ne=[]
        for q in [(key[0]+1,key[1]),(key[0]-1,key[1]),(key[0],key[1]+1),(key[0],key[1]-1)]:
            if q in coords and prepared.covers(LineString([p,coords[q]])):ne.append(q)
        adjacency[key]=ne
    def portal(marker):
        point=marker['point']
        near=sorted(coords,key=lambda k:math.dist(coords[k],point))[:100]
        for k in near:
            p=coords[k]
            line=LineString([point,p])
            if math.dist(point,p)>max(2.8,width*3):continue
            if not site.buffer(1e-5).covers(line):continue
            path=line.buffer(width/2,cap_style=2)
            if any(path.intersection(o).area>1e-5 for o in obstacles):continue
            if any(path.intersection(asset_shape(a)).area>1e-5 for a in assets):continue
            return k
        raise FeasibilityError('PORTAL_BLOCKED',f'{marker.get("id","PORTAL")}: no safe concept route connection from entry/exit marker',
                               {'entity':marker.get('id','PORTAL')})
    start=portal(entrance);end=portal(exit_)
    # Global reachable component and shortest path from entrance to exit.
    pred={start:None};queue=deque([start])
    while queue:
        key=queue.popleft()
        for nbr in adjacency[key]:
            if nbr not in pred:pred[nbr]=key;queue.append(nbr)
    if end not in pred:
        raise FeasibilityError('PATH_DISCONNECTED','Entrance and exit are separated by walls, obstructions or required corridor width')
    base_path=[];p=end
    while p is not None:base_path.append(p);p=pred[p]
    base_path=base_path[::-1]
    active_nodes=set(base_path)
    active_edges={tuple(sorted((a,b))) for a,b in zip(base_path,base_path[1:])}
    anchors={};snapshots=[]
    for zone in zones:
        zp=Polygon(zone['polygon']);center=zp.representative_point()
        # Find a reachable point in a real zone polygon, not in an obstacle.
        options=[key for key in pred if zp.buffer(1e-8).covers(Point(coords[key]))]
        if not options:
            raise FeasibilityError('ZONE_INACCESSIBLE',f'{zone["id"]} has no route-width-compatible reachable location')
        # BFS from the already-built route tree to this zone. Use multi-source Voronoi expansion.
        near=dict((k,None) for k in active_nodes)
        distance={k:0 for k in active_nodes}
        q=deque(active_nodes)
        while q:
            p=q.popleft()
            for n in adjacency[p]:
                if n in pred and n not in near:
                    near[n]=p;distance[n]=distance[p]+math.dist(coords[p],coords[n]);q.append(n)
        eligible=[key for key in options if key in near and key not in anchors.values()]
        if not eligible:raise FeasibilityError('ZONE_INACCESSIBLE',f'Could not attach route to {zone["id"]}')
        anchor=min(eligible,key=lambda k:(.38*math.dist(coords[k],(center.x,center.y))+
                                 .62*distance[k],
                                 math.dist(coords[k],(center.x,center.y))))
        anchors[zone['id']]=anchor
        p=anchor
        while p not in active_nodes:
            nxt=near[p]
            if nxt is None:break
            active_nodes.add(p);active_edges.add(tuple(sorted((p,nxt))));p=nxt
        active_nodes.add(anchor)
    # shortcut: shortest visitor legs are gridded corridors, not an approved egress plan.
    # Keep the connected base tree; add only genuinely shorter safe free-space links.
    if visitor_sequence:
        def route_path(source, target, tree_only=False):
            frontier=[(0.0, source)]
            cost={source:0.0}
            parent={source:None}
            tree_adj={}
            if tree_only:
                for a,b in active_edges:
                    tree_adj.setdefault(a,[]).append(b)
                    tree_adj.setdefault(b,[]).append(a)
            while frontier:
                distance,key=heapq.heappop(frontier)
                if distance>cost[key]+1e-8:continue
                if key==target:
                    result=[]
                    while key is not None:result.append(key);key=parent[key]
                    return distance,result[::-1]
                for nxt in (tree_adj.get(key,[]) if tree_only else adjacency[key]):
                    new=distance+math.dist(coords[key],coords[nxt])
                    if new<cost.get(nxt,math.inf)-1e-8:
                        cost[nxt]=new;parent[nxt]=key
                        heapq.heappush(frontier,(new,nxt))
            return math.inf,[]

        stops=[start]+[anchors[z] for z in visitor_sequence]+[end]
        for src,dst in zip(stops,stops[1:]):
            current,_=route_path(src,dst,tree_only=True)
            optimal,new_path=route_path(src,dst)
            if optimal+.1<current:
                active_nodes.update(new_path)
                active_edges.update(tuple(sorted((a,b))) for a,b in zip(new_path,new_path[1:]))

    # Translate grid keys to stable nodes + meaningful access points.
    for zoneid,k in anchors.items():
        if sum(1 for x in anchors.values() if x==k)>1:
            raise FeasibilityError('ROUTE_NODES','Duplicate zone access anchor')
    key_ids={}
    for key in sorted(active_nodes):key_ids[key]=f'G{key[0]:03d}-{key[1]:03d}'
    for zoneid,k in anchors.items():key_ids[k]=f'A-{zoneid}'
    node_list=[{'id':'ENT','point':copy.deepcopy(entrance['point'])},{'id':'EXIT','point':copy.deepcopy(exit_['point'])}]
    node_list.extend({'id':key_ids[k],'point':list(coords[k])} for k in sorted(active_nodes))
    edge_list=[]
    def edge(u,v):
        edge_list.append({'id':f'PATH-{len(edge_list)+1:04d}','from':u,'to':v,
             'width_m':width,'status':'concept_route_not_code_checked'})
    edge('ENT',key_ids[start]);edge('EXIT',key_ids[end])
    for a,b in sorted(active_edges):edge(key_ids[a],key_ids[b])
    return {'nodes':node_list,'edges':edge_list,'entrance_node_id':'ENT','exit_node_id':'EXIT',
            'route_selection':{'entrance_id':entrance['id'],'exit_id':exit_['id']},
            'route_selection_source':selection_source},anchors


def _model_from_parts(program,shapes,assets,circulation,anchors,variant:int):
    site=copy.deepcopy(program['site'])
    p=_poly(site['boundary'],'site')
    # A new generated concept keeps source evidence state, never claims surveyed approval.
    site.setdefault('id','SITE-001')
    site.setdefault('obstacles',[])
    site['nominal_area_m2']=round(p.area,8)
    if site.get('height_m') is None:site.pop('height_m',None)
    site['status']='drawing_imported_unverified' if site.get('source_format')=='dxf' else site.get('status','assumed_not_surveyed')
    if site['status']=='surveyed_approved':site['status']='surveyed_unapproved'
    site.setdefault('evidence','Supplied site geometry; not independently verified')
    for kind in ['entrances','exits']:
        for idx,a in enumerate(site[kind]):
            a.setdefault('id',f'{kind.upper()}-{idx+1}')
            a.setdefault('status','input_not_professionally_verified')
    zs=[];ss=[]
    sequence=visitor_zone_sequence(program['zones'],program.get('visitor_sequence'))
    sequence_index={zone_id:index+1 for index,zone_id in enumerate(sequence)}
    for idx,z in enumerate(program['zones']):
        pid=z['id'];shp=shapes[pid]
        scid=f'SC-{pid}'
        zs.append({'id':pid,'name':z.get('name',pid),'code':z.get('code','ZN-EXP'),'role':zone_role(z),
          'intended_area_m2':round(shp.area,8),'polygon':_coords(shp),
          'message':z.get('message',f'Unspecified exhibit purpose for {pid}'),
          'evidence_status':'concept_computed_not_approved','access_node_id':f'A-{pid}',
          'scene_ids':[scid] if pid in sequence_index else []})
        if pid in sequence_index:
            ss.append({'id':scid,'zone_id':pid,'order':sequence_index[pid],'purpose':z.get('message',f'Unspecified {pid}'),
                'asset_ids':[a['id'] for a in assets if a['zone_id']==pid]})
    names=[x['id'] for x in zs]
    did='OUT-PROPOSAL'
    ds=[{'id':'OUT-PLAN','label':'concept_plan.svg','depends_on':[site['id']]+names+[a['id'] for a in assets],
           'source_revision':1,'status':'draft'},
        {'id':did,'label':'proposal.html','depends_on':[site['id']]+names+[s['id'] for s in ss]+[a['id'] for a in assets],
           'source_revision':1,'status':'draft'}]
    return {'schema_version':'0.8.2','project_id':program.get('project_id','PJT-GENERAL'),
      'case_id':program.get('case_id','CASE-GENERAL'),'revision':1,'lifecycle':'concept_unapproved',
      'geometry_unit':'m','coordinate_system':'local_xy_m_z_up',
      'source_data':{'notion_db':'','record_count':len(zs),'verified_fields':[],
                      'source_date':'unverified_input'},
      'site':site,'zones':zs,'scenes':ss,'assets':assets,'circulation':circulation,
      'visitor_sequence':copy.deepcopy(program.get('visitor_sequence')),
      'rules':[{'id':'GEN-AREA','kind':'area_conservation','level':'error','source':'planar partition'},
               {'id':'GEN-PATH','kind':'route_obstruction','level':'error','source':'geometry path search'}],
      'deliverables':ds,'revisions':[{'revision':1,'kind':'algorithm_generated_concept',
           'reason':f'Generic layout algorithm variant {variant}; human approval required',
           'approval':'unapproved'}],
      'risk_register':[{'id':'RK-SITE','severity':'review',
         'message':'CAD/drawing dimensions, obstacles, accesses and emergency routes require on-site professional verification'},
        {'id':'RK-CODES','severity':'review','message':'Concept route widths are not evidence of legal egress or accessibility compliance'}]}


def generate_layout(program:dict,variant:int=0,resolution:float=.5):
    """Generate one full concept spatial model; fail closed when hard constraints cannot be met."""
    site,obstacles,zs,target,minimum,net,width=_normalize_program(program)
    # Preserve explicitly requested area shares; constraints are validated on usable floor separately.
    gross_targets=[site.area*v/sum(target) for v in target]
    # Versioned deterministic partition: source polygons, not hardcoded CASE-001 coordinates.
    shapes=_partition(site,zs,gross_targets,variant)
    # Only continuous shared boundaries count: touching at one corner does not.
    for z in zs:
        for neighbor in z.get('adjacent_to',[]):
            shared=shapes[z['id']].boundary.intersection(shapes[neighbor].boundary).length
            threshold=float(z.get('min_shared_boundary_m',0.05))
            if shared+EPS<threshold:
                raise FeasibilityError('ZONE_ADJACENCY',
                    f'{z["id"]} must touch {neighbor} along ≥{threshold:.2f}m, generated {shared:.2f}m',
                    {'zone_id':z['id'],'adjacent_to':neighbor,'actual_shared_m':round(shared,4),'required_m':threshold})
    metrics={}
    for z,m in zip(zs,minimum):
        poly=shapes[z['id']]
        used=sum(poly.intersection(o).area for o in obstacles)
        usable=poly.area-used
        metrics[z['id']]={'gross_area_m2':round(poly.area,3),'net_area_m2':round(usable,3),
                 'minimum_net_m2':m,'target_share_area_m2':round(gross_targets[zs.index(z)],3)}
        if usable+1e-4<m:
            raise FeasibilityError('ZONE_NET_AREA',f'{z["id"]}: usable {usable:.2f}㎡ below minimum {m:.2f}㎡')
    exhibits=_place_assets(site,obstacles,shapes,program.get('assets',[]),seed=variant+21,variant=variant,
                          site_height=program['site'].get('height_m'))
    circulation,anchors=_routing(site,obstacles,[{'id':z['id'],'polygon':_coords(shapes[z['id']])} for z in zs],
               exhibits,program['site'],width,resolution,program.get('visitor_sequence'),program.get('route_selection'))
    doc=_model_from_parts(program,shapes,exhibits,circulation,anchors,variant)
    if 'brief' in program:
        doc['brief']=normalize_brief(program['brief'],doc)
        doc['reference_evidence']=normalize_references(program.get('references'),{z['id'] for z in doc['zones']})
        drafts=concept_drafts_for_program(program)
        if drafts is None:
            doc['concept_options']=offline_general_concepts(doc,program.get('visitor_sequence'))
            doc['selected_concept_id']=None
        else:
            doc['concept_options']=[dict(option,source_revision=doc['revision']) for option in drafts['options']]
            doc['selected_concept_id']=drafts['selected_id']
            if drafts['selected_id']:
                option=next(option for option in doc['concept_options'] if option['id']==drafts['selected_id'])
                sync_story_scenes(doc,option['sequence'])
    report=validate(doc)
    if report['errors']:
        raise FeasibilityError('MODEL_INVALID','Generated concept failed hard geometry validation',
            {'issues':[i for i in report['issues'] if i['severity']=='error'][:7]})
    metrics['route_length_m']=round(sum(math.dist(next(n['point'] for n in circulation['nodes'] if n['id']==e['from']),
                     next(n['point'] for n in circulation['nodes'] if n['id']==e['to'])) for e in circulation['edges']),2)
    metrics['site_area_m2']=round(site.area,3)
    metrics['net_site_area_m2']=round(net,3)
    metrics['obstacle_area_m2']=round(site.area-net,3)
    metrics['geometry_errors']=report['errors']
    metrics['route_width_m']=width
    return {'id':f'GEN-{variant+1:02d}','label':(['균형형','수평 집중형','대각 연계형','수직 분절형'][variant%4]),
       'model':doc,'report':report,'metrics':metrics,'generator':'deterministic partition + grid route search',
       'approval':'unapproved_concept'}


def generate_layouts(program:dict,count:int=3,resolution:float=.5):
    if not 1<=count<=4:raise FeasibilityError('OPTIONS','Generate 1–4 alternatives')
    # Validate impossible global inputs before alternative search; preserve specific diagnostics.
    _normalize_program(program)
    results=[];rejected=[];signatures=set()
    for variant in range(10):
        if len(results)>=count:break
        try:
            r=generate_layout(program,variant,resolution)
            signature=tuple((z['id'],tuple(map(tuple,z['polygon']))) for z in r['model']['zones'])
            if signature in signatures:continue
            signatures.add(signature)
            selected=next((option for option in r['model'].get('concept_options',[])
                           if option['id']==r['model'].get('selected_concept_id')),None)
            r['experience']=evaluate_itinerary(r['model'],selected['sequence'] if selected else program.get('visitor_sequence'))
            r['model']['experience_review']=copy.deepcopy(r['experience'])
            if 'brief' in r['model']:
                r['model']['planning_review']=planning_review(r['model'])
            results.append(r)
        except FeasibilityError as exc:
            rejected.append(exc.as_dict()|{'variant':variant})
    if not results:
        raise FeasibilityError('NO_FEASIBLE_LAYOUT','No placement satisfies every implemented geometry constraint',
          {'rejected':rejected[:8]})
    if program.get('visitor_sequence'):
        # Rank a geometric journey proxy only, NEVER claim design/creative quality.
        results.sort(key=lambda item:(item['experience'].get('status')!='computed_proxy',
                                      item['experience'].get('itinerary_length_m',float('inf'))))
        for rank,item in enumerate(results,1):
            item['experience']['journey_distance_rank']=rank
    return {'source':'input_site_and_program','valid_count':len(results),'requested_count':count,
        'candidates':results,'rejected':rejected,
        'limitations':'No building codes, fire exits, wheelchair reachability, cost, structural load, visitor crowd flow or real supplier verification'}


def apply_generated_layout(current:dict,candidate:dict,reason:str='User selected general concept plan'):
    """Accept unapproved generated solution; never imply certified status."""
    next_model=copy.deepcopy(candidate['model'])
    next_model['revision']=current.get('revision',1)+1
    for option in next_model.get('concept_options',[]):
        option['source_revision']=next_model['revision']
    for key in ('human_source_reviews','expert_reviews'):
        for review in next_model.get(key,[]):
            review['source_revision']=next_model['revision']
    if next_model.get('planning_review'):
        next_model['planning_review']=planning_review(next_model)
    for d in next_model['deliverables']:
        d['status']='stale'
        d['source_revision']=current.get('revision',1)
    next_model['revisions']=copy.deepcopy(current.get('revisions',[]))+[{'revision':next_model['revision'],'kind':'generic_site_layout_selection',
        'previous_project_id':current.get('project_id'),'previous_case_id':current.get('case_id'),
        'reason':reason,'approval':'unapproved','candidate_id':candidate['id'],
        'impacted_outputs':[d['id'] for d in next_model['deliverables']]}]
    return next_model
