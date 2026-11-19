"""Constrained, reproducible spatial layout option search for CASE-001.

Demonstration only: searches deliberately limited transformations of the *assumed*
20x15 m reference plan. Do not generalize to arbitrary venue CAD geometry or
interpret a valid geometric plan as a safe, buildable, code-compliant design.
"""
from __future__ import annotations
import copy
import math
from shapely.geometry import Polygon
from engine import validate, impacted_outputs

CANDIDATE_STRATEGIES = {
    'concept_anchor': ('시작 경험 교차형', 'Z01과 Z02의 동등 면적 위치를 맞바꿔 시작 메시지의 노출 순서를 비교합니다.'),
    'robotics_network': ('네트워크 선행형', 'AI 미디어와 스마트팩토리 존의 폭을 보존하며 위치를 교환합니다.'),
    'business_return': ('후속 협의 집중형', 'Z08 비전 존과 BOH의 하단 배치를 재편해 상담·후속 접점을 비교합니다.'),
    'atlas_focal': ('Atlas 집중형', 'Atlas 목업의 후보 좌표를 충돌 검사로 탐색해 중심 장면을 조정합니다.'),
}


def _rect_signature(z):
    a=Polygon(z['polygon'])
    l,b,r,t=a.bounds
    return (l,b,r,t, round(a.area,4))


def _is_seed_topology(model):
    # Strict applicability: never blindly overwrite arbitrary imported CAD or user geometry.
    if model['site']['status']!='assumed_not_surveyed':
        return False
    site=Polygon(model['site']['boundary']);l,b,r,t=site.bounds
    if not (abs(l)<1e-4 and abs(b)<1e-4 and abs(r-20)<1e-4 and abs(t-15)<1e-4):
        return False
    return len(model['zones'])==11


def _polygon_rect(x0,y0,x1,y1):
    return [[x0,y0],[x1,y0],[x1,y1],[x0,y1]]


def _find(items, id):return next(x for x in items if x['id']==id)


def _retarget_edge(model, dst_id, new_from):
    # Keep route semantic IDs consistent and preserve connected graph.
    edge=next(e for e in model['circulation']['edges'] if e['to']==dst_id and e['from'].startswith('H'))
    edge['from']=new_from
    edge['id']=f'PATH-{new_from}-{dst_id}'


def _transform(model,strategy):
    doc=copy.deepcopy(model)
    zones={z['id']:z for z in doc['zones']}
    nodes={n['id']:n for n in doc['circulation']['nodes']}
    assets={a['id']:a for a in doc['assets']}
    if strategy=='concept_anchor':
        if not (tuple(round(v,4) for v in _rect_signature(zones['Z01']))==(0,9,2,12,6) and
                tuple(round(v,4) for v in _rect_signature(zones['Z02']))==(2,9,4,12,6)):
            return None
        zones['Z01']['polygon'],zones['Z02']['polygon']=zones['Z02']['polygon'],zones['Z01']['polygon']
        nodes['A01']['point'],nodes['A02']['point']=nodes['A02']['point'],nodes['A01']['point']
        _retarget_edge(doc,'A01','H02')
        _retarget_edge(doc,'A02','H01')
    elif strategy=='robotics_network':
        if not (tuple(round(v,4) for v in _rect_signature(zones['Z04']))==(9,9,14,15,30) and
                tuple(round(v,4) for v in _rect_signature(zones['Z06']))==(14,9,20,15,36)):
            return None
        zones['Z04']['polygon']=_polygon_rect(15,9,20,15)
        zones['Z06']['polygon']=_polygon_rect(9,9,15,15)
        nodes['A04']['point']=[round(nodes['A04']['point'][0]+6,6),nodes['A04']['point'][1]]
        nodes['A06']['point']=[round(nodes['A06']['point'][0]-5,6),nodes['A06']['point'][1]]
        assets['PLC-MEDIA']['position'][0]+=6
        _retarget_edge(doc,'A04','H07')
        _retarget_edge(doc,'A06','H05')
    elif strategy=='business_return':
        if not (tuple(round(v,4) for v in _rect_signature(zones['Z08']))==(13,0,15,3,6) and
                tuple(round(v,4) for v in _rect_signature(zones['BOH']))==(15,0,20,3,15)):
            return None
        zones['Z08']['polygon']=_polygon_rect(18,0,20,3)
        zones['BOH']['polygon']=_polygon_rect(13,0,18,3)
        nodes['A08']['point']=[19,1.5]
        nodes['ABOH']['point']=[15.5,1.5]
    else:
        return None
    return doc


def _best_atlas_position(model):
    """Small discrete search with collision rejection; deterministic, never silently edits source."""
    current=_find(model['assets'],'PLC-ATLAS')['position']
    options=[]
    # bounded search, fewer than 150 validation passes; choose visibly different candidates
    for x in [3.5,4.5,5.5,6.0,7.0,8.0,8.5,9.0,9.5]:
        for y in [2.0,2.5,3.0,3.5,4.0]:
            if math.hypot(x-current[0],y-current[1]) < 0.65:continue
            doc=copy.deepcopy(model)
            _find(doc['assets'],'PLC-ATLAS')['position'][:2]=[x,y]
            r=validate(doc)
            if not r['valid']:continue
            # Prefer visibly different view from central approach node, preserve backstage gap.
            focal=math.hypot(x-8.0,y-3.1)
            displacement=math.hypot(x-current[0],y-current[1])
            score=8.0-focal+min(displacement,2.5)*0.15
            options.append((round(score,6),-displacement,x,y,doc))
    if not options:return None
    options.sort(key=lambda v:(v[0],v[1],-v[2],-v[3]),reverse=True)
    return options[0][-1]


def _metrics(model):
    nodes={x['id']:x['point'] for x in model['circulation']['nodes']}
    path_len=sum(math.dist(nodes[e['from']],nodes[e['to']]) for e in model['circulation']['edges'])
    # Pure descriptive metrics; no unvalidated engagement/brand impact estimates.
    atlas=next(a for a in model['assets'] if a['id']=='PLC-ATLAS')
    approach=next(n for n in model['circulation']['nodes'] if n['id']=='H04')
    story_anchors=[x for x in model['zones'] if x['id'] in ['Z01','Z02','Z03','Z04','Z05','Z06','Z07','Z08','Z09']]
    return {
        'route_length_m':round(path_len,2),
        'atlas_to_hub_m':round(math.dist(atlas['position'][:2],approach['point']),2),
        'total_area_m2':round(sum(Polygon(z['polygon']).area for z in model['zones']),2),
        'story_zones':len(story_anchors),
        'heuristic_only':True,
    }


def _diff(base,option):
    zones0={z['id']:z for z in base['zones']};assets0={a['id']:a for a in base['assets']}
    nodes0={n['id']:n for n in base['circulation']['nodes']}
    edges0={e['to']:(e['from'],e['width_m']) for e in base['circulation']['edges']}
    zones=[z['id'] for z in option['zones'] if z['polygon']!=zones0[z['id']]['polygon']]
    assets=[a['id'] for a in option['assets'] if a['position']!=assets0[a['id']]['position']]
    nodes=[n['id'] for n in option['circulation']['nodes'] if n['point']!=nodes0[n['id']]['point']]
    edges=[e['id'] for e in option['circulation']['edges'] if (e['from'],e['width_m'])!=edges0[e['to']]]
    return {'zones':zones,'assets':assets,'path_nodes':nodes,'path_edges':edges}


def generate_candidates(model:dict)->dict:
    source_rev=model['revision']
    # The earlier CASE-001 layout transformations are deliberately seed-specific.
    # Other sites must be planned via /general with the new v0.5 engine.
    if not _is_seed_topology(model):
        return {'source_revision':source_rev,'baseline':{'route_length_m':0,'total_area_m2':model['site']['nominal_area_m2']},
                'candidates':[],'generated_by':'legacy CASE-001 layout templates disabled for other sites',
                'limitations':'Use /general to generate a new polygon-based concept from actual site constraints.'}
    metrics=_metrics(model)
    candidates=[]
    if _is_seed_topology(model):
        strategies=list(CANDIDATE_STRATEGIES)
    else:
        strategies=['atlas_focal']
    for strategy in strategies:
        if strategy=='atlas_focal':
            doc=_best_atlas_position(model)
        else:
            doc=_transform(model,strategy)
        if doc is None:continue
        r=validate(doc)
        if not r['valid']:continue
        diff=_diff(model,doc)
        if not any(diff.values()):continue
        after=_metrics(doc)
        title,description=CANDIDATE_STRATEGIES[strategy]
        # Compare geometric burdens only, not aesthetic quality or business impact.
        delta_route=round(after['route_length_m']-metrics['route_length_m'],2)
        # Penalize longer routes softly; no false claim of optimality.
        score=round(100 - 2.0*max(delta_route,0) - r['warnings']*1.5,2)
        candidates.append({'id':strategy,'title':title,'description':description,
            'model':doc,'diff':diff,'metrics':after,'route_delta_m':delta_route,
            'score':score,'report':r,'source_revision':source_rev})
    candidates.sort(key=lambda c:(-c['score'],c['id']))
    return {'source_revision':source_rev,'baseline':metrics,'candidates':candidates,
        'generated_by':'deterministic constrained scenario search (NOT ML/AI design)',
        'limitations':'Seed topology heuristics; no visitor behavior or building-code compliance validation.'}


def accept_candidate(model,candidate,reason='User selected alternative after review'):
    """Return a new unapproved revision, preserving source state and invalidating downstream outputs."""
    if candidate['source_revision']!=model['revision']:
        raise ValueError('Stale candidate: regenerate after edits')
    proposed=copy.deepcopy(candidate['model'])
    report=validate(proposed)
    if not report['valid']:
        raise ValueError('Candidate failed geometry validation')
    new_rev=model['revision']+1
    proposed['revision']=new_rev
    impacted={d['id'] for d in proposed['deliverables']}  # all layout-sensitive proposal outputs
    for d in proposed['deliverables']:
        d['status']='stale'
    proposed['revisions'].append({'revision':new_rev,'kind':'layout_alternative_selection',
      'reason':reason,'candidate_id':candidate['id'],'diff':candidate['diff'],
      'approval':'unapproved','impacted_outputs':sorted(impacted)})
    proposed['lifecycle']='concept_unapproved'
    return proposed,{'revision':new_rev,'candidate_id':candidate['id'],
      'changes':candidate['diff'],'stale_outputs':sorted(impacted)}
