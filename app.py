"""Local single-user Exhibit OS v0.3 web workspace, with Shapely truth in backend."""
from __future__ import annotations
import json
from pathlib import Path
from threading import Lock
from io import BytesIO
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from engine import change_asset, impacted_outputs, load, render_svg, validate
from dxf_io import DXFImportError, apply_site_candidate, parse_dxf_bytes
from cad_semantics import inspect_cad_semantics, finalize_cad_semantics
from cadcraft_bridge import installed as cadcraft_installed, make_preview, inspect_preview, open_preview
import hashlib
import subprocess
from proposal import critique, proposal_markdown
from layout_engine import generate_candidates, accept_candidate
from ai_engine import (basic_brief, normalize_brief, offline_concepts, ai_concepts, ai_critique)
from html_export import report_html, presentation_html
from general_layout import generate_layouts, apply_generated_layout, FeasibilityError
from experience_review import evaluate_itinerary
from candidate_comparison import compare_candidates
import blend_export
from drawing_sheet import make_sheet
from scripts.benchmark_baseline_v09 import canonical_sha
from engine import change_asset
from planning_evidence import planning_review
from review_workflow import reference_review, expert_review, AXES
import os
import re

BASE=Path(__file__).resolve().parent
STORE=BASE/'workspace'
SAVEFILE=STORE/'current_model.json'
LOCK=Lock()
model=load(SAVEFILE if SAVEFILE.exists() else BASE/'case001_spatial.json')
site_candidate: dict | None = None
_layout_cache:dict|None=None
_concept_cache:dict|None=None
_general_cache:dict|None=None
_cad_cache:dict|None=None
app=FastAPI(title="Exhibit OS · Spatial Studio",version="0.9.2",docs_url="/api/docs",redoc_url=None)

class MoveRequest(BaseModel):
    asset_id:str
    x:float=Field(ge=-100000,le=100000)
    y:float=Field(ge=-100000,le=100000)
    reason:str="Adjust concept display location"

class MessageRequest(BaseModel):
    zone_id:str
    message:str=Field(min_length=1,max_length=1000)
    reason:str="Refine narrative message"

class SiteApply(BaseModel):
    reason:str="Adopt CAD drawing as unverified site candidate"

@app.get('/',response_class=HTMLResponse)
def home():
    return (BASE/'studio.html').read_text(encoding='utf-8')

@app.get('/api/model')
def get_model():
    with LOCK:
        return {'model':model,'report':validate(model),'critique':critique(model)}

@app.get('/api/plan.svg')
def plan_svg():
    with LOCK:
        return Response(render_svg(model,validate(model)),media_type='image/svg+xml')

@app.get('/api/example.dxf')
def example_dxf():
    return FileResponse(BASE/'example_assumed_site.dxf',media_type='application/dxf',filename='example_assumed_site.dxf')

@app.get('/api/proposal.md')
def proposal():
    with LOCK:
        return PlainTextResponse(proposal_markdown(model),headers={'Content-Disposition':'attachment; filename="exhibit-os-concept-proposal.md"'})

@app.get('/api/export.json')
def json_export():
    with LOCK:
        return Response(json.dumps(model,ensure_ascii=False,indent=2)+'\n',media_type="application/json",headers={"Content-Disposition":"attachment; filename=exhibit-os-spatial-revision.json"})

@app.post('/api/revision/move')
def move(req:MoveRequest):
    global model
    with LOCK:
        asset=next((a for a in model['assets'] if a['id']==req.asset_id),None)
        if asset is None:raise HTTPException(404,"Unknown asset ID")
        dx=req.x-asset['position'][0];dy=req.y-asset['position'][1]
        if abs(dx)<1e-7 and abs(dy)<1e-7:raise HTTPException(400,"No position change")
        proposed,delta=change_asset(model,req.asset_id,dx,dy,req.reason)
        report=validate(proposed)
        if not report['valid']:
            return JSONResponse(status_code=422,content={'accepted':False,'report':report,'message':'Rejected: would violate geometric constraints'})
        if proposed.get('selected_concept_id'):
            proposed['concept_review_required']=True
        model=proposed
        return {'accepted':True,'delta':delta,'model':model,'report':report,'critique':critique(model)}

@app.post('/api/revision/message')
def edit_message(req:MessageRequest):
    global model
    with LOCK:
        zone=next((z for z in model['zones'] if z['id']==req.zone_id),None)
        if zone is None:raise HTTPException(404,"Unknown zone")
        if zone['message']==req.message:raise HTTPException(400,"No change")
        import copy
        nxt=copy.deepcopy(model)
        z=next(z for z in nxt['zones'] if z['id']==req.zone_id)
        old=z['message'];z['message']=req.message
        refs={z['id']}
        for sc in nxt['scenes']:
            if sc['zone_id']==z['id']:
                sc['purpose']=req.message
                refs.add(sc['id'])
        impacted=set()
        for r in refs:impacted.update(impacted_outputs(nxt,r))
        for d in nxt['deliverables']:
            if d['id'] in impacted:d['status']='stale'
        if nxt.get('selected_concept_id'):
            nxt['concept_review_required']=True
        nxt['revision']+=1
        nxt['revisions'].append({'revision':nxt['revision'],'kind':'zone_message_edit',
            'zone_id':z['id'],'before':old,'after':req.message,'reason':req.reason,
            'impacted_outputs':sorted(impacted),'approval':'unapproved'})
        model=nxt
        return {'accepted':True,'delta':{'revision':model['revision'],'stale_outputs':sorted(impacted)},
                'model':model,'report':validate(model),'critique':critique(model)}

@app.post('/api/site/dxf/inspect')
async def inspect_dxf(file:UploadFile=File(...),units:str=Form('auto')):
    global site_candidate
    if not (file.filename or '').lower().endswith('.dxf'):
        raise HTTPException(400,'Only ASCII .dxf is supported in this version')
    raw=await file.read(8_000_001)
    try:
        inspected=inspect_cad_semantics(raw,filename=file.filename or 'plan.dxf',units_override=None if units=='auto' else units)
    except DXFImportError as ex:
        raise HTTPException(400,str(ex)) from ex
    if inspected['walls'] or inspected['door_candidates']:
        with LOCK:site_candidate=None
        raise HTTPException(409,'WALL or DOOR_OPENING layers require the /general CAD review workflow; legacy import cannot ignore physical walls')
    candidate=inspected
    with LOCK:site_candidate=candidate
    return {'candidate':candidate,'applied':False,'message':'Preview candidate only; current model is unchanged'}

@app.post('/api/site/dxf/apply')
def apply_dxf(req:SiteApply):
    global model,site_candidate
    with LOCK:
        if site_candidate is None:raise HTTPException(400,'Inspect a DXF before applying')
        model,info=apply_site_candidate(model,site_candidate,req.reason)
        site_candidate=None
        return {'accepted':True,'delta':info,'model':model,'report':validate(model),'critique':critique(model)}

@app.post('/api/save')
def save():
    with LOCK:
        SAVEFILE.parent.mkdir(parents=True,exist_ok=True)
        p=SAVEFILE.with_suffix('.tmp')
        p.write_text(json.dumps(model,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        p.replace(SAVEFILE)
        return {'saved':True,'path':'workspace/current_model.json','revision':model['revision'],
                'validation':validate(model)}

@app.post('/api/reset')
def reset():
    global model,site_candidate
    with LOCK:
        model=load(BASE/'case001_spatial.json');site_candidate=None
        return {'model':model,'report':validate(model),'critique':critique(model),
                'note':'Reset in-memory state to original seed; saved workspace file is unchanged until Save'}

# --- legacy v0.4: layout alternatives, brief, concept decisions and optional AI critique ---
class LayoutApply(BaseModel):
    candidate_id:str
    source_revision:int
    reason:str="User selected constrained layout option"

class BriefRequest(BaseModel):
    brief:dict
    reason:str="Update project brief"

class ConceptGenerate(BaseModel):
    mode:Literal['offline','ai']='offline'

class ConceptSelect(BaseModel):
    concept_id:str
    source_revision:int
    reason:str="User selected proposal direction"


def _layouts():
    global _layout_cache
    if not _layout_cache or _layout_cache['source_revision']!=model['revision']:
        _layout_cache=generate_candidates(model)
    return _layout_cache

@app.get('/api/capabilities')
def capabilities():
    return {'version':'0.9.2','ai_api_configured':bool(os.environ.get('OPENAI_API_KEY')),
      'ai_model':os.environ.get('EXHIBIT_OS_AI_MODEL','gpt-4.1-mini'),
      'external_ai_only_after_user_action':True,
      'private_data_notice':'Explicit AI calls send summarized project data and optional image to OpenAI API.'}

@app.get('/api/layouts')
def layouts():
    with LOCK:
        result=_layouts()
        return {k:v for k,v in result.items() if k!='candidates'}|{
          'candidates':[{k:v for k,v in c.items() if k not in ('model','report')}|{
            'errors':c['report']['errors'],'warnings':c['report']['warnings']}
            for c in result['candidates']]}

@app.get('/api/layouts/{candidate_id}/plan.svg')
def candidate_plan(candidate_id:str):
    with LOCK:
        c=next((x for x in _layouts()['candidates'] if x['id']==candidate_id),None)
        if c is None:raise HTTPException(404,'Unknown layout option')
        return Response(render_svg(c['model'],c['report']),media_type='image/svg+xml',
          headers={'Cache-Control':'no-store'})

@app.post('/api/layouts/apply')
def layout_apply(req:LayoutApply):
    global model
    with LOCK:
        if req.source_revision!=model['revision']:
            raise HTTPException(409,'Layout option is stale; refresh candidates')
        c=next((x for x in _layouts()['candidates'] if x['id']==req.candidate_id),None)
        if c is None:raise HTTPException(404,'Unknown layout option')
        try:
            proposed,delta=accept_candidate(model,c,req.reason)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
        # Selected concept must be reconfirmed after spatial rearrangement.
        if proposed.get('selected_concept_id'):
            proposed['concept_review_required']=True
        model=proposed
        return {'accepted':True,'delta':delta,'model':model,'report':validate(model),'critique':critique(model)}

@app.get('/api/brief')
def current_brief():
    with LOCK:return {'brief':model.get('brief') or basic_brief(model),'revision':model['revision']}

@app.post('/api/brief')
def brief_update(req:BriefRequest):
    global model
    with LOCK:
        try:b=normalize_brief(req.brief,model)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
        original=model.get('brief') or basic_brief(model)
        if b==original:return {'accepted':False,'message':'Brief unchanged','model':model,'report':validate(model),'critique':critique(model)}
        import copy
        proposed=copy.deepcopy(model)
        proposed['brief']=b
        proposed['selected_concept_id']=None
        proposed['concept_review_required']=True
        proposed['revision']+=1
        for d in proposed['deliverables']:
            if d['id']=='OUT-PROPOSAL':d['status']='stale'
        proposed['revisions'].append({'revision':proposed['revision'],'kind':'brief_update',
          'reason':req.reason,'approval':'unapproved','affected':'selected concept + proposal',
          'impacted_outputs':['OUT-PROPOSAL']})
        model=proposed
        return {'accepted':True,'model':model,'report':validate(model),'critique':critique(model)}

@app.post('/api/concepts/generate')
def generate_concepts(req:ConceptGenerate):
    global _concept_cache
    with LOCK:
        snapshot=json.loads(json.dumps(model))
        rev=snapshot['revision']
    if req.mode=='offline':
        options=offline_concepts(snapshot)
    else:
        if not os.environ.get('OPENAI_API_KEY'):
            raise HTTPException(503,'OpenAI API key not configured; use offline templates')
        try:options=ai_concepts(snapshot)
        except RuntimeError as exc:raise HTTPException(502,str(exc)) from exc
    with LOCK:
        if model['revision']!=rev:raise HTTPException(409,'Project changed during concept generation; retry')
        _concept_cache={'revision':rev,'mode':req.mode,'options':options}
    return {'source_revision':rev,'mode':req.mode,'options':options,
      'status':'unapproved_generation_only','external_data_sent':req.mode=='ai'}

@app.post('/api/concepts/accept')
def select_concept(req:ConceptSelect):
    global model
    with LOCK:
        if req.source_revision!=model['revision']:raise HTTPException(409,'Concept options are stale')
        if not _concept_cache or _concept_cache['revision']!=model['revision']:
            raise HTTPException(409,'Generate concept options before choosing')
        chosen=next((x for x in _concept_cache['options'] if x['id']==req.concept_id),None)
        if not chosen:raise HTTPException(404,'Unknown concept ID')
        import copy
        proposed=copy.deepcopy(model)
        proposed['concept_options']=copy.deepcopy(_concept_cache['options'])
        proposed['selected_concept_id']=req.concept_id
        proposed['concept_review_required']=False
        proposed['revision']+=1
        for d in proposed['deliverables']:
            if d['id']=='OUT-PROPOSAL':d['status']='stale'
        proposed['revisions'].append({'revision':proposed['revision'],'kind':'concept_direction_selected',
           'reason':req.reason,'concept_id':req.concept_id,'approval':'unapproved',
           'impacted_outputs':['OUT-PROPOSAL']})
        model=proposed
        return {'accepted':True,'selected_concept':chosen,'model':model,
            'report':validate(model),'critique':critique(model)}

@app.post('/api/ai/critique')
async def critique_with_ai(image:UploadFile|None=File(None)):
    global model
    if not os.environ.get('OPENAI_API_KEY'):
        raise HTTPException(503,'OpenAI API key not configured; deterministic critique remains available')
    raw=None;mime=None
    if image and image.filename:
        mime=image.content_type
        if mime not in ('image/png','image/jpeg','image/webp'):
            raise HTTPException(400,'Optional critique image must be PNG/JPEG/WEBP')
        raw=await image.read(3_000_001)
        if len(raw)>3_000_000:raise HTTPException(413,'Image exceeds 3MB')
    with LOCK:
        snapshot=json.loads(json.dumps(model));rev=snapshot['revision']
    try:review=ai_critique(snapshot,raw,mime)
    except (ValueError,RuntimeError) as exc:raise HTTPException(502,str(exc)) from exc
    with LOCK:
        if model['revision']!=rev:raise HTTPException(409,'Project changed while AI reviewed it')
        model.setdefault('ai_reviews',[]).append(review)
        return {'ai_review':review,'source_revision':rev,'mode':'AI opinion, not certified validation'}

@app.get('/api/proposal.html',response_class=HTMLResponse)
def proposal_print():
    with LOCK:snapshot=json.loads(json.dumps(model))
    return HTMLResponse(report_html(snapshot),headers={'Cache-Control':'no-store'})

@app.get('/api/presentation.html',response_class=HTMLResponse)
def presentation():
    with LOCK:snapshot=json.loads(json.dumps(model))
    return HTMLResponse(presentation_html(snapshot),headers={'Cache-Control':'no-store'})

# v0.5: generic space briefs / arbitrary polygon geometry, vector DXF source
class GeneralGenerate(BaseModel):
    program:dict
    count:int=Field(default=3,ge=1,le=4)
    resolution:float=Field(default=.5,ge=.3,le=1.5)

class CadDoorReview(BaseModel):
    token:str=Field(min_length=64,max_length=64)
    accepted_door_ids:list[str]=Field(default_factory=list,max_length=100)

class GeneralConceptPick(BaseModel):
    source_revision:int
    concept_id:str

class SourceReviewRequest(BaseModel):
    source_revision:int
    reference_id:str
    verdict:str
    rights_status:str
    reviewer:str
    rationale:str

class ExpertReviewRequest(BaseModel):
    source_revision:int
    concept_id:str
    reviewer:str
    scores:dict
    rationales:dict
    next_action:str

class CandidateAssetMove(BaseModel):
    source_revision:int
    asset_id:str
    x_m:float=Field(ge=-10000,le=10000,allow_inf_nan=False)
    y_m:float=Field(ge=-10000,le=10000,allow_inf_nan=False)

class CandidateUndo(BaseModel):
    source_revision:int

class GeneralApply(BaseModel):
    candidate_id:str
    source_revision:int
    reason:str='User accepted a generic layout as unapproved concept'

@app.get('/general/workbench.css')
def workbench_stylesheet():
    return Response((BASE/'workbench_ui.css').read_text(encoding='utf-8'),
                    media_type='text/css',headers={'Cache-Control':'no-store'})

@app.get('/general/workbench.js')
def workbench_javascript():
    return Response((BASE/'workbench_ui.js').read_text(encoding='utf-8'),
                    media_type='application/javascript',headers={'Cache-Control':'no-store'})

@app.get('/general/refinement.css')
def refinement_stylesheet():
    return Response((BASE/'workbench_refinement.css').read_text(encoding='utf-8'),media_type='text/css',headers={'Cache-Control':'no-store'})

@app.get('/general/refinement.js')
def refinement_javascript():
    return Response((BASE/'workbench_refinement.js').read_text(encoding='utf-8'),media_type='application/javascript',headers={'Cache-Control':'no-store'})

@app.get('/general',response_class=HTMLResponse)
def general_studio():
    return (BASE/'general_studio.html').read_text(encoding='utf-8')

@app.get('/api/general/examples')
def general_examples():
    return {'examples':[{'id':p.stem,'title':{'rectangle_120':'120㎡ 직사각형','lshape_216':'216㎡ L자형 + 2개 장애물',
             'compact_72':'72㎡ 소형 전시공간',
             'compact_72_brief':'72㎡ 브리프·컨셉 3안 검증',
             'compact_72_public_references':'72㎡ 공식 공개 레퍼런스 검토 연습'}.get(p.stem,p.stem)} for p in sorted((BASE/'examples').glob('*.json'))]}

@app.get('/api/general/examples/{key}')
def general_example(key:str):
    if not key.replace('_','').isalnum():raise HTTPException(400,'Invalid example key')
    p=BASE/'examples'/f'{key}.json'
    if not p.is_file():raise HTTPException(404,'Unknown sample geometry')
    return JSONResponse(json.loads(p.read_text(encoding='utf-8')))

@app.post('/api/general/dxf/inspect')
async def inspect_general_dxf(file:UploadFile=File(...),units:str=Form('auto')):
    if not (file.filename or '').lower().endswith('.dxf'):
        raise HTTPException(400,'Supply a vector DXF file; image tracing is not supported here')
    raw=await file.read(8_000_001)
    if len(raw)>8_000_000:raise HTTPException(413,'DXF exceeds 8MB')
    try:result=inspect_cad_semantics(raw,filename=file.filename or 'site.dxf',units_override=None if units=='auto' else units)
    except DXFImportError as exc:raise HTTPException(422,{'code':'DXF_IMPORT','message':str(exc)}) from exc
    token=hashlib.sha256(raw+(file.filename or '').encode('utf-8')+units.encode('ascii')).hexdigest()
    global _cad_cache
    with LOCK:
        _cad_cache={'token':token,'candidate':result}
    return {'candidate':result,'token':token,'approved':False,
       'guidance':'Confirm extracted wall solids and geometrical openings. Nothing is automatically site-approved or applied.'}

@app.post('/api/general/dxf/review')
def review_general_dxf(req:CadDoorReview):
    with LOCK:
        if not _cad_cache or req.token!=_cad_cache['token']:
            raise HTTPException(409,'CAD preview is stale; inspect the DXF again')
        try: reviewed=finalize_cad_semantics(_cad_cache['candidate'],req.accepted_door_ids)
        except DXFImportError as exc:raise HTTPException(422,{'code':'CAD_REVIEW','message':str(exc)}) from exc
        _cad_cache['reviewed']=reviewed
    return {'candidate':reviewed,'approved':False,'project_modified':False,
       'guidance':'Geometry review complete. Inspect and manually save the draft program JSON before generating alternatives.'}

DRAWING_UNIT_REQUIRED='도면 단위 미확인. 원본 좌표가 미터인지 확인한 뒤 JSON에 "geometry_unit": "m"을 명시하거나 DXF 도면을 다시 검토하고 배치안을 생성하세요.'

def _drawing_unit_source(program):
    # Use the reviewed, normalized coordinates, not a CAD claim in the editable JSON.
    site=program['site']
    reviewed=_cad_cache.get('reviewed') if _cad_cache else None
    if (reviewed and site.get('source_format')=='dxf'
            and all(site.get(key)==reviewed[key] for key in ('boundary','obstacles','entrances','exits','cad_review'))):
        return reviewed['source_units']
    return 'geometry_unit=m' if program.get('geometry_unit')=='m' else None

@app.post('/api/general/generate')
def general_generate(req:GeneralGenerate):
    global _general_cache
    with LOCK:
        source_model=model
        base_revision=model['revision']
    try:result=generate_layouts(req.program,req.count,req.resolution)
    except FeasibilityError as exc:raise HTTPException(422,exc.as_dict()) from exc
    with LOCK:
        if model is not source_model or model['revision']!=base_revision:
            raise HTTPException(409,'Source project changed while generating layouts; retry')
        _general_cache={'source_revision':base_revision,'program':json.loads(json.dumps(req.program)),
                        'source_model':source_model,'source_model_sha':canonical_sha(source_model),
                        'program_sha':canonical_sha(req.program),'drawing_unit_source':_drawing_unit_source(req.program),
                        'result':result}
        cands=result['candidates']
        return {'source_revision':base_revision,'valid_count':len(cands),'requested_count':req.count,
          'candidates':[{'id':x['id'],'label':x['label'],'metrics':x['metrics'],
               'errors':x['report']['errors'],'warnings':x['report']['warnings'],
               'review_items':x['report'].get('review_items',0),
               'zone_count':len(x['model']['zones']),'asset_count':len(x['model']['assets']),
               'experience':x['experience'],
               'selected_concept_id':x['model'].get('selected_concept_id'),
               'concepts':x['model'].get('concept_options',[]),
               'planning_review':x['model'].get('planning_review'),
               'reference_evidence':x['model'].get('reference_evidence',[]),
               'human_source_reviews':x['model'].get('human_source_reviews',[]),
               'expert_reviews':x['model'].get('expert_reviews',[])} for x in cands],
          'concepts':cands[0]['model'].get('concept_options',[]) if cands else [],
          'rejected':result['rejected'],'limitations':result['limitations'],'approved':False}

@app.get('/api/general/compare')
def general_compare():
    with LOCK:
        if _general_cache is None:
            raise HTTPException(404,'Generate plans before comparing')
        if _general_cache['source_revision']!=model['revision']:
            raise HTTPException(409,'Current project revision changed; regenerate plans')
        return compare_candidates(_general_cache['program'],
                                  _general_cache['result']['candidates'],
                                  _general_cache['source_revision'])


def _general_candidate(cid):
    if _general_cache is None:raise HTTPException(404,'Generate plans first')
    c=next((v for v in _general_cache['result']['candidates'] if v['id']==cid),None)
    if c is None:raise HTTPException(404,'Unknown candidate')
    return c

@app.post('/api/general/candidates/{candidate_id}/concepts/select')
def general_concept_select(candidate_id:str,req:GeneralConceptPick):
    with LOCK:
        if (_general_cache is None or _general_cache['source_revision']!=req.source_revision
                or model['revision']!=req.source_revision):
            raise HTTPException(409,'Candidate plans are stale; regenerate before choosing a concept')
        c=_general_candidate(candidate_id)
        option=next((o for o in c['model'].get('concept_options',[])
                     if o['id']==req.concept_id),None)
        if option is None:
            raise HTTPException(404,'Unknown concept option for this program')
        c['model']['selected_concept_id']=option['id']
        sequence_index={zone_id:i+1 for i,zone_id in enumerate(option['sequence'])}
        for scene in c['model']['scenes']:
            scene['order']=sequence_index[scene['zone_id']]
        journey=evaluate_itinerary(c['model'],option['sequence'])
        c['model']['experience_review']=journey
        c['experience']=journey
        c['model']['planning_review']=planning_review(c['model'])
        return {'selected_concept_id':option['id'],'experience':journey,
                'planning_review':c['model']['planning_review'],
                'approved':False,'project_modified':False,
                'note':'Offline planning hypothesis selected for this preview; site geometry unchanged'}


@app.post('/api/general/candidates/{candidate_id}/source-review')
def general_source_review(candidate_id:str,req:SourceReviewRequest):
    with LOCK:
        if (_general_cache is None or _general_cache['source_revision']!=req.source_revision
                or model['revision']!=req.source_revision):
            raise HTTPException(409,'Candidate is stale; regenerate before recording a review')
        c=_general_candidate(candidate_id)
        try:
            entry=reference_review(c['model'],req.reference_id,req.verdict,
                                   req.rights_status,req.reviewer,req.rationale)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        c['model']['planning_review']=planning_review(c['model'])
        return {'source_review':entry,'planning_review':c['model']['planning_review'],
                'approved':False,'project_modified':False}


@app.post('/api/general/candidates/{candidate_id}/expert-review')
def general_expert_review(candidate_id:str,req:ExpertReviewRequest):
    with LOCK:
        if (_general_cache is None or _general_cache['source_revision']!=req.source_revision
                or model['revision']!=req.source_revision):
            raise HTTPException(409,'Candidate is stale; regenerate before recording a review')
        c=_general_candidate(candidate_id)
        try:
            entry=expert_review(c['model'],req.concept_id,req.reviewer,
                                req.scores,req.rationales,req.next_action)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        c['model']['planning_review']=planning_review(c['model'])
        return {'expert_review':entry,'planning_review':c['model']['planning_review'],
                'approved':False,'project_modified':False}


@app.post('/api/general/candidates/{candidate_id}/assets/move')
def general_move_asset(candidate_id:str,req:CandidateAssetMove):
    with LOCK:
        if (_general_cache is None or _general_cache['source_revision']!=req.source_revision
                or model['revision']!=req.source_revision):
            raise HTTPException(409,'Candidate is stale; regenerate before editing')
        c=_general_candidate(candidate_id)
        old=c['model']
        asset=next((a for a in old['assets'] if a['id']==req.asset_id),None)
        if asset is None:raise HTTPException(404,'Unknown exhibit asset')
        previous_position=asset['position']
        if abs(req.x_m-previous_position[0])+abs(req.y_m-previous_position[1])<1e-7:
            raise HTTPException(422,'Asset has not moved')
        try:
            proposed,delta=change_asset(old,req.asset_id,
                req.x_m-previous_position[0],req.y_m-previous_position[1],
                'User edited an unapproved candidate footprint in Spatial Workbench')
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        report=validate(proposed)
        if not report['valid']:
            raise HTTPException(422,{'code':'GEOMETRY_CONSTRAINT',
                                     'issues':[x for x in report['issues'] if x['severity']=='error']})
        for option in proposed.get('concept_options',[]):
            option['source_revision']=proposed['revision']
        if proposed.get('planning_review'):
            proposed['planning_review']=planning_review(proposed)
        c.setdefault('undo_stack',[]).append(old)
        if len(c['undo_stack'])>10:c['undo_stack'].pop(0)
        c['model']=proposed
        c['report']=report
        return {'moved':True,'candidate_revision':proposed['revision'],
                'stale_outputs':delta['stale_outputs'],
                'asset':next(a for a in proposed['assets'] if a['id']==req.asset_id),
                'validation':report,'approved':False,'project_modified':False}


@app.post('/api/general/candidates/{candidate_id}/undo')
def general_undo_asset(candidate_id:str,req:CandidateUndo):
    with LOCK:
        if (_general_cache is None or _general_cache['source_revision']!=req.source_revision
                or model['revision']!=req.source_revision):
            raise HTTPException(409,'Candidate is stale; regenerate before undo')
        c=_general_candidate(candidate_id)
        if not c.get('undo_stack'):raise HTTPException(409,'No candidate edit to undo')
        restored=c['undo_stack'].pop()
        report=validate(restored)
        if not report['valid']:raise HTTPException(422,'Previous candidate is no longer valid')
        c['model']=restored;c['report']=report
        return {'undone':True,'candidate_revision':restored['revision'],
                'approved':False,'project_modified':False}


@app.get('/api/cadcraft/status')
def cadcraft_status():
    return {'installed':cadcraft_installed(),'mode':'verified_copy_only',
            'source_files_modified':False,
            'notice':'Generated concept previews only; CADCraft DWG/DXF write-back is not enabled'}


@app.post('/api/general/candidates/{candidate_id}/cadcraft/open')
def general_open_in_cadcraft(candidate_id:str,request:Request):
    if request.headers.get('X-Exhibit-OS-Action')!='open-cadcraft':
        raise HTTPException(403,'Explicit CADCraft open action required')
    if len(candidate_id)!=6 or not candidate_id.startswith('GEN-') or not candidate_id[4:].isdigit():
        raise HTTPException(400,'Invalid generated candidate identifier')
    with LOCK:
        c=_general_candidate(candidate_id)
        snapshot=json.loads(json.dumps(c['model']))
    if not cadcraft_installed():
        raise HTTPException(503,'CADCraft desktop/CLI is not installed on this computer')
    digest=hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest()[:12]
    path=STORE/'cadcraft_exports'/f'{candidate_id}-{digest}.dxf'
    try:
        if not path.exists():
            make_preview(snapshot,path)
        evidence=inspect_preview(path)
        pid=open_preview(path)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        raise HTTPException(502,f'CADCraft preview could not be verified or opened: {type(exc).__name__}') from exc
    return {'requested':True,'approved':False,'pid':pid,
            'preview_file':'workspace/'+path.relative_to(STORE).as_posix(),
            'cadcraft_read':evidence,
            'notice':'Opened a separate, unapproved concept DXF copy. Project and source CAD are unchanged.'}


@app.get('/api/general/candidates/{candidate_id}/plan.svg')
def general_candidate_svg(candidate_id:str):
    with LOCK:
        c=_general_candidate(candidate_id)
        return Response(render_svg(c['model'],c['report']),media_type='image/svg+xml',headers={'Cache-Control':'no-store'})

@app.get('/api/general/candidates/{candidate_id}/proposal.html')
def general_candidate_html(candidate_id:str):
    with LOCK:c=_general_candidate(candidate_id)
    return HTMLResponse(report_html(c['model']),headers={'Cache-Control':'no-store'})

@app.get('/api/general/candidates/{candidate_id}/presentation.html')
def general_candidate_presentation(candidate_id:str):
    with LOCK:c=_general_candidate(candidate_id)
    return HTMLResponse(presentation_html(c['model']),headers={'Cache-Control':'no-store'})


@app.get('/api/general/candidates/{candidate_id}/data.json')
def general_candidate_json(candidate_id:str):
    with LOCK:
        c=_general_candidate(candidate_id)
        version=_drawing_version(c)
        unit_source=_general_cache.get('drawing_unit_source') if _general_cache else None
        payload=_candidate_json_bytes(c)
    headers={'Content-Disposition':'attachment; filename="exhibit-os-general-concept.json"',
             'Cache-Control':'no-store'}
    if version is not None:
        headers['X-Drawing-Version']=version
        headers['X-Drawing-Unit-Status']='confirmed' if unit_source else 'unconfirmed'
    return Response(payload,media_type='application/json',headers=headers)


def _candidate_json_bytes(candidate):
    """The exact Spatial JSON bytes of data.json; the drawing set hashes and converts these same bytes."""
    return json.dumps(candidate['model'],ensure_ascii=False,indent=2).encode('utf-8')


def _drawing_version(candidate):
    cache=_general_cache
    if (cache is None or cache.get('source_model') is not model
            or cache['source_revision']!=model['revision']):
        return None
    return canonical_sha([cache['source_model_sha'],cache['program_sha'],cache['drawing_unit_source'],
                          candidate['id'],candidate['model']])


@app.get('/api/general/candidates/{candidate_id}/drawing-sheet.{drawing_format}')
def general_drawing_sheet(candidate_id:str,drawing_format:Literal['html','svg'],
                          version:str=Query(pattern=r'^[0-9a-f]{64}$'),
                          ax:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False),
                          ay:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False),
                          bx:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False),
                          by:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False)):
    headers={'Cache-Control':'no-store',
             'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'"}
    with LOCK:
        cache=_general_cache
        candidate=next((c for c in cache['result']['candidates'] if c['id']==candidate_id),None) if cache else None
        if cache is None or candidate is None or _drawing_version(candidate)!=version:
            return PlainTextResponse('이 도면 링크의 후보 또는 원본 리비전이 변경되었습니다. 산출물에서 시트를 다시 여세요.',
                                     status_code=409,headers=headers)
        unit_source=cache['drawing_unit_source']
        if unit_source is None:
            return PlainTextResponse(DRAWING_UNIT_REQUIRED,status_code=422,headers=headers)
        snapshot=json.loads(json.dumps(candidate['model']))
        source=(cache['source_model']['project_id'],cache['source_revision'],cache['source_model_sha'])
        program_sha=cache['program_sha']
    try:sheet=make_sheet(snapshot,candidate_id,source,program_sha,version,(ax,ay),(bx,by),unit_source=unit_source)
    except ValueError as exc:
        return PlainTextResponse(str(exc),status_code=422,headers=headers)
    if drawing_format=='svg':
        return Response(sheet.svg(),media_type='image/svg+xml',headers=headers)
    return HTMLResponse(sheet.html(),headers=headers)

class DrawingSetRequest(BaseModel):
    version:str=Field(pattern=r'^[0-9a-f]{64}$')
    ax:float=Field(ge=-1e7,le=1e7,allow_inf_nan=False)
    ay:float=Field(ge=-1e7,le=1e7,allow_inf_nan=False)
    bx:float=Field(ge=-1e7,le=1e7,allow_inf_nan=False)
    by:float=Field(ge=-1e7,le=1e7,allow_inf_nan=False)
    include_blend:bool=True  # False: SVG 3 sheets + source JSON only (Blender is neither required nor started)
    include_render:bool=False  # True: also materials + light rig + 4 cameras -> PNG per view + styled BLEND (needs include_blend)
    render_preset:str=Field(default='draft',pattern=r'^[a-z][a-z0-9_]{0,31}$')  # id from GET /api/general/render/presets

# kind -> (view suffix in the sheet or None, label, media type, extension)
DRAWING_SET_KINDS={'plan':('P01','평면도 P01','image/svg+xml','svg'),
                   'elevation':('E01','입면도 E01','image/svg+xml','svg'),
                   'section':('S01','단면도 S01 (A–A′)','image/svg+xml','svg'),
                   'blend':(None,'Blender 모델 (.blend)','application/octet-stream','blend'),
                   # opt-in render set (include_render): never part of the default 4 + JSON flow
                   'render_iso':(None,'렌더 · 아이소','image/png','png'),
                   'render_top':(None,'렌더 · 탑','image/png','png'),
                   'render_front':(None,'렌더 · 정면','image/png','png'),
                   'render_entrance':(None,'렌더 · 입구 시점','image/png','png'),
                   'blend_styled':(None,'Blender 모델 · 재질·조명·카메라 포함 (.blend)','application/octet-stream','blend')}
DRAWING_SET_KIND_ROLES={'render_iso':'render','render_top':'render','render_front':'render','render_entrance':'render','blend_styled':'model'}
DRAWING_SET_NOTICE='미승인 개념 설계 · 합성/예제 입력일 수 있음 · 시공용·법규·안전 승인 아님'
_drawing_sets:dict={}
_DRAWING_SET_LIMIT=8
_BLEND_LOCK=Lock()

def _sha256(data):return hashlib.sha256(data).hexdigest()

@app.get('/api/general/blender/status')
def general_blender_status():
    return blend_export.blender_status()

@app.get('/api/general/render/presets')
def general_render_presets():
    """Render presets/views the drawing-set request may name (data: blender_scripts/render_presets.json)."""
    return JSONResponse(blend_export.render_presets_public(),headers={'Cache-Control':'no-store'})

@app.post('/api/general/candidates/{candidate_id}/drawing-set')
def general_drawing_set(candidate_id:str,req:DrawingSetRequest):
    """One request -> plan, elevation, section and .blend of the same candidate Revision, all derived from one
    Spatial JSON (hashed once; the hash is stamped into every file and the response)."""
    if req.include_render and not req.include_blend:
        raise HTTPException(422,{'code':'RENDER_NEEDS_BLEND','message':'렌더는 BLEND에서 만들어집니다. include_blend=true와 함께 요청하세요.'})
    if req.include_render and req.render_preset not in blend_export.load_render_presets()['presets']:
        raise HTTPException(422,{'code':'RENDER_PRESET_UNKNOWN','message':f'알 수 없는 렌더 프리셋입니다: {req.render_preset}',
                                 'available':sorted(blend_export.load_render_presets()['presets'])})
    with LOCK:
        cache=_general_cache
        candidate=next((c for c in cache['result']['candidates'] if c['id']==candidate_id),None) if cache else None
        if cache is None or candidate is None or _drawing_version(candidate)!=req.version:
            raise HTTPException(409,{'code':'DRAWING_STALE','message':'후보 또는 원본 리비전이 변경되었습니다. 배치안을 다시 생성하세요.'})
        unit_source=cache['drawing_unit_source']
        if unit_source is None:
            raise HTTPException(422,{'code':'DRAWING_UNIT_REQUIRED','message':DRAWING_UNIT_REQUIRED})
        spatial=_candidate_json_bytes(candidate)
        snapshot=json.loads(spatial.decode('utf-8'))
        source=(cache['source_model']['project_id'],cache['source_revision'],cache['source_model_sha'])
        program_sha=cache['program_sha']
    spatial_sha=_sha256(spatial)
    try:sheet=make_sheet(snapshot,candidate_id,source,program_sha,req.version,(req.ax,req.ay),(req.bx,req.by),unit_source=unit_source)
    except ValueError as exc:
        raise HTTPException(422,{'code':'DRAWING_CUT','message':str(exc)}) from exc
    revision=snapshot['revision']
    stem=f'{sheet.sheet_id}_R{revision}'
    payloads={k:sheet.view_svg(v[0],spatial_sha).encode('utf-8') for k,v in DRAWING_SET_KINDS.items() if v[0]}
    check=None
    render=made=None
    if req.include_blend:
        # Blender is slow and single-process: serialise jobs, never hold the project lock while it runs.
        with _BLEND_LOCK:
            try:
                if req.include_render:
                    blend,_,check,made=blend_export.make_blend_with_render(spatial,candidate_id=candidate_id,sheet_id=sheet.sheet_id,
                                                                           stem=stem,preset=req.render_preset)
                else:blend,_,check=blend_export.make_blend(spatial,candidate_id=candidate_id,sheet_id=sheet.sheet_id,stem=stem)
            except blend_export.BlendExportError as exc:
                raise HTTPException(exc.status,exc.detail) from exc
        payloads['blend']=blend
        if req.include_render:
            for view,png in made['pngs'].items():payloads['render_'+view]=png
            payloads['blend_styled']=made['styled_blend']
            job=made['job']
            render={'preset':job['preset'],'preset_label':job['preset_label'],'engine':job['engine'],'resolution':job['resolution'],
                    'views':[{'id':v,'label':r['label'],'sha256':r['sha256'],'seconds':r['seconds'],'camera':r['camera']['type'],'stats':r['stats']} for v,r in job['views'].items()],
                    'views_skipped':job['views_skipped'],'source_objects_checked':job['source_objects_checked'],'source_unchanged':job['source_unchanged'],
                    'lights':[l['name'] for l in job['lights']],'materials_assigned':job['materials_assigned'],'styled_check':made['styled_check'],
                    'render_seconds_total':job['render_seconds_total'],'presets_file_sha256':job['presets_file_sha256'],
                    'blender_version':job['blender_version'],'height_note':job['height_text']}
    rows=[]
    for kind,data in payloads.items():
        _,label,media,ext=DRAWING_SET_KINDS[kind]
        digest=_sha256(data)
        rows.append({'kind':kind,'label':label,'role':DRAWING_SET_KIND_ROLES.get(kind,'drawing' if ext=='svg' else 'model'),'filename':f'{stem}_{kind}_{digest[:12]}.{ext}',
                     'media_type':media,'bytes':len(data),'sha256':digest,'sheet_id':sheet.sheet_id,'revision':revision,
                     'derived_from_spatial_json_sha256':spatial_sha})
    digest=_sha256(spatial)
    rows.append({'kind':'spatial_json','label':'원본 Spatial JSON','role':'source','filename':f'{stem}_spatial_{digest[:12]}.json',
                 'media_type':'application/json','bytes':len(spatial),'sha256':digest,'sheet_id':sheet.sheet_id,'revision':revision,
                 'derived_from_spatial_json_sha256':spatial_sha})
    payloads['spatial_json']=spatial
    set_id=canonical_sha([spatial_sha,sheet.sheet_id,[r['sha256'] for r in rows]])[:16]
    for r in rows:r['url']=f'/api/general/drawing-sets/{set_id}/files/{r["kind"]}'
    manifest={'set_id':set_id,'candidate_id':candidate_id,'sheet_id':sheet.sheet_id,'revision':revision,
              'source_project_id':source[0],'source_revision':source[1],'drawing_version':req.version,
              'cut':{'ax':req.ax,'ay':req.ay,'bx':req.bx,'by':req.by},
              'spatial_json':{'sha256':spatial_sha,'bytes':len(spatial),'url':next(r['url'] for r in rows if r['kind']=='spatial_json')},
              'same_spatial_json':all(r['derived_from_spatial_json_sha256']==spatial_sha for r in rows),
              'program_sha256':program_sha,'source_model_sha256':source[2],'unit_source':unit_source,
              'includes_blend':req.include_blend,'includes_render':req.include_render,'render':render,
              'files':rows,'blend_check':check,'approved':False,'notice':DRAWING_SET_NOTICE}
    with LOCK:
        _drawing_sets.pop(set_id,None)
        _drawing_sets[set_id]={'manifest':manifest,'payloads':payloads}
        while len(_drawing_sets)>_DRAWING_SET_LIMIT:_drawing_sets.pop(next(iter(_drawing_sets)))
    return JSONResponse(manifest,headers={'Cache-Control':'no-store'})

def _drawing_set(set_id):
    with LOCK:record=_drawing_sets.get(set_id)
    if record is None:raise HTTPException(404,{'code':'DRAWING_SET_UNKNOWN','message':'생성 세트를 찾을 수 없습니다. 서버가 다시 시작됐거나 오래된 세트입니다. 다시 생성하세요.'})
    return record

@app.get('/api/general/drawing-sets/{set_id}')
def general_drawing_set_manifest(set_id:str):
    return JSONResponse(_drawing_set(set_id)['manifest'],headers={'Cache-Control':'no-store'})

@app.get('/api/general/drawing-sets/{set_id}/files/{kind}')
def general_drawing_set_file(set_id:str,kind:Literal['plan','elevation','section','blend','spatial_json','render_iso','render_top','render_front','render_entrance','blend_styled']):
    record=_drawing_set(set_id)
    row=next((r for r in record['manifest']['files'] if r['kind']==kind),None)
    if row is None:raise HTTPException(404,{'code':'DRAWING_SET_FILE_ABSENT','message':'이 세트에는 해당 파일이 없습니다(BLEND 없이 생성된 세트).'})
    return Response(record['payloads'][kind],media_type=row['media_type'],headers={
        'Content-Disposition':f'attachment; filename="{row["filename"]}"','Cache-Control':'no-store',
        'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; sandbox",
        'X-Content-SHA256':row['sha256'],'X-Spatial-JSON-SHA256':row['derived_from_spatial_json_sha256'],
        'X-Sheet-Id':row['sheet_id'],'X-Revision':str(row['revision'])})

@app.post('/api/general/apply')
def general_apply(req:GeneralApply):
    global model,_general_cache,_layout_cache,_concept_cache
    with LOCK:
        if req.source_revision!=model['revision']:raise HTTPException(409,'Source project changed; regenerate proposals')
        c=_general_candidate(req.candidate_id)
        proposed=apply_generated_layout(model,c,req.reason)
        previous_tag=re.sub(r'[^A-Za-z0-9_-]','_',str(model.get('case_id','prior')))[:40]
        backup=SAVEFILE.parent/'backups'/f'{previous_tag}_revision_{model["revision"]}.json'
        proposed['revisions'][-1]['previous_snapshot_file']='workspace/backups/'+backup.name
        check=validate(proposed)
        if not check['valid']:raise HTTPException(422,{'code':'INVALID_CANDIDATE','issues':check['issues']})
        # User explicitly selected the concept: persist atomically so a restart keeps it.
        try:
            SAVEFILE.parent.mkdir(parents=True,exist_ok=True)
            backup.parent.mkdir(parents=True,exist_ok=True)
            backup_tmp=backup.with_suffix('.tmp')
            backup_tmp.write_text(json.dumps(model,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            backup_tmp.replace(backup)
            temp=SAVEFILE.with_suffix('.tmp')
            temp.write_text(json.dumps(proposed,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            temp.replace(SAVEFILE)
        except OSError as exc:
            raise HTTPException(500,'Could not persist accepted layout; project unchanged') from exc
        model=proposed
        _general_cache=None;_layout_cache=None;_concept_cache=None
        return {'accepted':True,'revision':model['revision'],'report':check,
           'model':model,'stale_outputs':[d['id'] for d in model['deliverables']],
           'approved':False,'saved_path':'workspace/current_model.json',
           'previous_snapshot':'workspace/backups/'+backup.name,
           'message':'Unapproved concept persisted as new revision; not surveyed or certified'}

if __name__=='__main__':
    import uvicorn
    print('Exhibit OS Spatial Studio available at http://127.0.0.1:8765')
    uvicorn.run(app,host='127.0.0.1',port=8765)
