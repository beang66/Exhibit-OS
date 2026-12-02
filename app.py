"""Local single-user Exhibit OS v0.3 web workspace, with Shapely truth in backend."""
from __future__ import annotations
import json
import sys
import copy
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from threading import RLock
from io import BytesIO
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from exhibit_font import FONT_FILE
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
from candidate_comparison import canonical_sha, compare_candidates
import blend_export
import drawing_routes
from engine import change_asset
from planning_evidence import planning_review
from visitor_scope import validate_concept_scope, sync_story_scenes
from review_workflow import reference_review, expert_review, AXES
import os
import re
import project_store
from program_authoring import (AuthoringError, preview_concepts, validate_authored_program,
    protect_minimum_provenance, require_confirmed_minimums, restoration_notice)

BASE=Path(__file__).resolve().parent
STORE=BASE/'workspace'
SAVEFILE=STORE/'current_model.json'
LOCK=RLock()
model=load(SAVEFILE if SAVEFILE.exists() else BASE/'case001_spatial.json')
site_candidate: dict | None = None
_layout_cache:dict|None=None
_concept_cache:dict|None=None
_general_cache:dict|None=None
_cad_cache:dict|None=None
_workspace_state:dict|None=None
_workspace_path:Path|None=None
_request_workspace_token=ContextVar('exhibit_workspace_token',default=None)
_request_workspace_write=ContextVar('exhibit_workspace_write',default=False)
app=FastAPI(title="Exhibit OS · Spatial Studio",version="0.9.2",docs_url="/api/docs",redoc_url=None)

@app.middleware('http')
async def workspace_identity(request:Request,call_next):
    # Browser fetches and native download/form URLs use the same ownership guard.
    token=_request_workspace_token.set(request.headers.get('X-Exhibit-Workspace')
                                       or request.query_params.get('workspace_token'))
    write=_request_workspace_write.set(request.method not in ('GET','HEAD','OPTIONS'))
    try:return await call_next(request)
    finally:
        _request_workspace_token.reset(token)
        _request_workspace_write.reset(write)


def _legacy_workspace_mutation(fn):
    """Keep the still-linked legacy editor in the active project's history."""
    @wraps(fn)
    def durable(*args,**kwargs):
        global model,_general_cache,_layout_cache,_concept_cache,site_candidate
        with LOCK:
            _check_workspace_token()
            if not _workspace_active():return fn(*args,**kwargs)
            prior=(model,_general_cache,_layout_cache,_concept_cache,site_candidate)
            prior_file=SAVEFILE.read_bytes() if fn.__name__=='save' and SAVEFILE.exists() else None
            response=None
            try:
                response=fn(*args,**kwargs)
                if (isinstance(response,Response) and response.status_code>=400
                        or isinstance(response,dict) and response.get('accepted') is False):return response
                _commit_legacy_workspace_change()
            except Exception:
                model,_general_cache,_layout_cache,_concept_cache,site_candidate=prior
                if fn.__name__=='save' and response is not None:
                    try:
                        if prior_file is None:SAVEFILE.unlink(missing_ok=True)
                        else:project_store.atomic_write_bytes(SAVEFILE,prior_file)
                    except OSError as rollback:
                        raise HTTPException(500,{'code':'WORKSPACE_SAVE_ROLLBACK_FAILED',
                            'message':'저장 파일 복구에 실패했습니다. 이전 프로젝트 카탈로그는 보존되어 있습니다.'}) from rollback
                raise
            if isinstance(response,dict):
                response.update(_workspace_version_fields())
                response['workspace_source_changed']=True
            return response
    return durable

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
        _check_workspace_token()
        return {'model':model,'report':validate(model),'critique':critique(model),**_workspace_version_fields()}

@app.get('/api/plan.svg')
def plan_svg():
    with LOCK:
        _check_workspace_token()
        return Response(render_svg(model,validate(model)),media_type='image/svg+xml')

@app.get('/api/example.dxf')
def example_dxf():
    return FileResponse(BASE/'example_assumed_site.dxf',media_type='application/dxf',filename='example_assumed_site.dxf')

@app.get('/api/proposal.md')
def proposal():
    with LOCK:
        _check_workspace_token()
        return PlainTextResponse(proposal_markdown(model),headers={'Content-Disposition':'attachment; filename="exhibit-os-concept-proposal.md"'})

@app.get('/api/export.json')
def json_export():
    with LOCK:
        _check_workspace_token()
        return Response(json.dumps(model,ensure_ascii=False,indent=2)+'\n',media_type="application/json",headers={"Content-Disposition":"attachment; filename=exhibit-os-spatial-revision.json"})

@app.post('/api/revision/move')
@_legacy_workspace_mutation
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
@_legacy_workspace_mutation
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
    with LOCK:
        _check_workspace_token()
        site_candidate=candidate
    return {'candidate':candidate,'applied':False,'message':'Preview candidate only; current model is unchanged'}

@app.post('/api/site/dxf/apply')
@_legacy_workspace_mutation
def apply_dxf(req:SiteApply):
    global model,site_candidate
    with LOCK:
        if site_candidate is None:raise HTTPException(400,'Inspect a DXF before applying')
        model,info=apply_site_candidate(model,site_candidate,req.reason)
        site_candidate=None
        return {'accepted':True,'delta':info,'model':model,'report':validate(model),'critique':critique(model)}

@app.post('/api/save')
@_legacy_workspace_mutation
def save():
    with LOCK:
        SAVEFILE.parent.mkdir(parents=True,exist_ok=True)
        p=SAVEFILE.with_suffix('.tmp')
        p.write_text(json.dumps(model,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        p.replace(SAVEFILE)
        return {'saved':True,'path':'workspace/current_model.json','revision':model['revision'],
                'validation':validate(model)}

@app.post('/api/reset')
@_legacy_workspace_mutation
def reset():
    global model,site_candidate
    with LOCK:
        model=load(BASE/'case001_spatial.json');site_candidate=None
        return {'model':model,'report':validate(model),'critique':critique(model),
                'note':('현재 프로젝트의 원본을 예시 모델로 초기화하고 프로젝트 저장본에 반영했습니다. 이전 후보와 작성 중인 입력은 미적용 상태로 보존했습니다.'
                        if _workspace_active() else 'Reset in-memory state to original seed; saved workspace file is unchanged until Save')}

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
        _check_workspace_token()
        result=_layouts()
        return {k:v for k,v in result.items() if k!='candidates'}|{
          'candidates':[{k:v for k,v in c.items() if k not in ('model','report')}|{
            'errors':c['report']['errors'],'warnings':c['report']['warnings']}
            for c in result['candidates']]}

@app.get('/api/layouts/{candidate_id}/plan.svg')
def candidate_plan(candidate_id:str):
    with LOCK:
        _check_workspace_token()
        c=next((x for x in _layouts()['candidates'] if x['id']==candidate_id),None)
        if c is None:raise HTTPException(404,'Unknown layout option')
        return Response(render_svg(c['model'],c['report']),media_type='image/svg+xml',
          headers={'Cache-Control':'no-store'})

@app.post('/api/layouts/apply')
@_legacy_workspace_mutation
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
    with LOCK:
        _check_workspace_token()
        return {'brief':model.get('brief') or basic_brief(model),'revision':model['revision']}

@app.post('/api/brief')
@_legacy_workspace_mutation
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
        _check_workspace_token()
        source_model=model
        snapshot=json.loads(json.dumps(model))
        rev=snapshot['revision']
    if req.mode=='offline':
        try:options=offline_concepts(snapshot)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    else:
        if not os.environ.get('OPENAI_API_KEY'):
            raise HTTPException(503,'OpenAI API key not configured; use offline templates')
        try:options=ai_concepts(snapshot)
        except RuntimeError as exc:raise HTTPException(502,str(exc)) from exc
    with LOCK:
        _check_workspace_token()
        if model is not source_model or model['revision']!=rev:raise HTTPException(409,'Project changed during concept generation; retry')
        _concept_cache={'revision':rev,'mode':req.mode,'options':options}
    return {'source_revision':rev,'mode':req.mode,'options':options,
      'status':'unapproved_generation_only','external_data_sent':req.mode=='ai'}

@app.post('/api/concepts/accept')
@_legacy_workspace_mutation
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
        try:
            sequence=validate_concept_scope(proposed,chosen)
            sync_story_scenes(proposed,sequence)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
        proposed['concept_options']=copy.deepcopy(_concept_cache['options'])
        proposed['selected_concept_id']=req.concept_id
        proposed['concept_review_required']=False
        proposed['revision']+=1
        for option in proposed['concept_options']:
            option['source_revision']=proposed['revision']
        proposed['experience_review']=evaluate_itinerary(proposed,sequence)
        proposed['planning_review']=planning_review(proposed)
        for d in proposed['deliverables']:
            if d['id']=='OUT-PROPOSAL':d['status']='stale'
        proposed['revisions'].append({'revision':proposed['revision'],'kind':'concept_direction_selected',
           'reason':req.reason,'concept_id':req.concept_id,'approval':'unapproved',
           'impacted_outputs':['OUT-PROPOSAL']})
        chosen=next(option for option in proposed['concept_options'] if option['id']==req.concept_id)
        model=proposed
        return {'accepted':True,'selected_concept':chosen,'model':model,
            'report':validate(model),'critique':critique(model)}

@app.post('/api/ai/critique')
async def critique_with_ai(image:UploadFile|None=File(None)):
    global model,_general_cache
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
        _check_workspace_token()
        source_model=model
        snapshot=json.loads(json.dumps(model));rev=snapshot['revision']
    try:review=ai_critique(snapshot,raw,mime)
    except (ValueError,RuntimeError) as exc:raise HTTPException(502,str(exc)) from exc
    with LOCK:
        _check_workspace_token()
        if model is not source_model or model['revision']!=rev:raise HTTPException(409,'Project changed while AI reviewed it')
        previous_cache=_general_cache
        model=copy.deepcopy(model)
        model.setdefault('ai_reviews',[]).append(review)
        try:_commit_legacy_workspace_change()
        except Exception:
            model=source_model;_general_cache=previous_cache
            raise
        return {'ai_review':review,'source_revision':rev,'mode':'AI opinion, not certified validation',
                **_workspace_version_fields()}

@app.get('/api/proposal.html',response_class=HTMLResponse)
def proposal_print():
    with LOCK:
        _check_workspace_token()
        snapshot=json.loads(json.dumps(model))
    return HTMLResponse(report_html(snapshot),headers={'Cache-Control':'no-store'})

@app.get('/api/presentation.html',response_class=HTMLResponse)
def presentation():
    with LOCK:
        _check_workspace_token()
        snapshot=json.loads(json.dumps(model))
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

class AuthoringDraft(BaseModel):
    base_program_text:str=Field(max_length=2_000_000)
    program:dict
    section:str=Field(default='site',max_length=40)
    min_area_confirmations:dict=Field(default_factory=dict)
    form_state:dict=Field(default_factory=dict)

class WorkspaceDraft(BaseModel):
    program_text:str|None=Field(default=None,max_length=2_000_000)
    brief:dict|None=None
    stage:str|None=Field(default=None,max_length=40)
    option_count:int|None=Field(default=None,ge=1,le=4)
    resolution:float|None=Field(default=None,ge=.3,le=1.5,allow_inf_nan=False)
    authoring:AuthoringDraft|None=None

class WorkspaceSave(BaseModel):
    program:dict|None=None
    draft:WorkspaceDraft|None=None
    selected:str|None=None
    title:str|None=Field(default=None,min_length=1,max_length=200)
    expected_version:int|None=Field(default=None,ge=1)
    authoring_base_program_text:str|None=Field(default=None,max_length=2_000_000)
    min_area_confirmations:dict|None=None

class ConceptsPreview(BaseModel):
    program:dict
    options:list|None=None

class WorkspaceNew(BaseModel):
    title:str=Field(default='새 프로젝트',min_length=1,max_length=200)
    program:dict|None=None
    expected_version:int|None=Field(default=None,ge=1)

class WorkspaceOpen(BaseModel):
    expected_version:int|None=Field(default=None,ge=1)


def _project_store_path():
    # Tests and the isolated pilot server replace SAVEFILE after importing app.
    return SAVEFILE.parent.resolve()/'workbench_projects.json'


def _workspace_active():
    return _workspace_state is not None and _workspace_path==_project_store_path()


def _check_workspace_token():
    # A legacy tab may be the first request after restarting the server. Recover
    # the durable active project before any old endpoint can touch the seed model.
    if not _workspace_active() and _project_store_path().exists():_initialize_workspace()
    supplied=_request_workspace_token.get()
    if _workspace_active() and _request_workspace_write.get() and not supplied:
        raise HTTPException(409,{'code':'WORKSPACE_TOKEN_REQUIRED',
            'message':'현재 프로젝트 정보를 먼저 불러와 주세요. 이전 탭의 저장 요청은 반영하지 않았습니다.'})
    if supplied and (not _workspace_active() or supplied!=_workspace_state['workspace_token']):
        raise HTTPException(409,{'code':'WORKSPACE_CHANGED',
            'message':'다른 탭에서 프로젝트가 바뀌었습니다. 현재 프로젝트를 다시 열어 주세요.'})


def _workspace_record():
    return _workspace_state['projects'][_workspace_state['active_id']]


def _check_workspace_version(expected):
    if expected is not None and expected!=_workspace_record()['version']:
        raise HTTPException(409,{'code':'WORKSPACE_VERSION_CONFLICT',
            'message':'다른 탭에서 작업이 저장되었습니다. 최신 작업을 다시 열어 주세요.',
            'workspace_version':_workspace_record()['version']})


def _serializable_cache(cache):
    # Restore the alias only after verifying the source hash; never serialize it as a second truth.
    return copy.deepcopy({k:v for k,v in cache.items() if k!='source_model'}) if cache else None


def _write_workspace(state):
    global _workspace_state,_workspace_path
    try:project_store.atomic_write_json(_project_store_path(),state)
    except (OSError,ValueError,TypeError) as exc:
        raise HTTPException(500,{'code':'WORKSPACE_SAVE_FAILED',
            'message':'프로젝트를 저장하지 못했습니다. 이전 저장본과 현재 입력을 유지합니다.'}) from exc
    _workspace_state=state
    _workspace_path=_project_store_path()


def _restore_workspace_runtime(record):
    global model,_general_cache,_cad_cache,_layout_cache,_concept_cache,site_candidate
    model=copy.deepcopy(record['model'])
    _general_cache=copy.deepcopy(record.get('cache'))
    if _general_cache:
        matches=(not _general_cache.get('stale_source') and _general_cache.get('source_revision')==model.get('revision')
                 and _general_cache.get('source_model_sha')==canonical_sha(model))
        _general_cache['source_model']=model if matches else None
    _cad_cache=copy.deepcopy(record.get('cad_cache'))
    _layout_cache=None;_concept_cache=None;site_candidate=None


def _initialize_workspace():
    """Import the legacy saved model once; never replace it with a bundled sample."""
    global _workspace_state,_workspace_path
    if _workspace_active():return
    path=_project_store_path()
    if path.exists():
        try:
            state=project_store.read_catalog(path)
            state,migrated=project_store.migrate_restored_inputs(state,canonical_sha)
        except (OSError,ValueError,TypeError,KeyError) as exc:
            raise HTTPException(500,{'code':'WORKSPACE_RECOVERY_FAILED',
                'message':'프로젝트 저장본을 읽지 못했습니다. 저장 파일을 보존한 채 복구가 필요합니다.'}) from exc
        if migrated:_write_workspace(state)
        else:_workspace_state=state;_workspace_path=path
        _restore_workspace_runtime(_workspace_record())
        return
    key=project_store.project_id()
    checked=validate(model)
    cache=None
    notice=None
    if _general_cache and _general_cache.get('source_model') is model:
        program=copy.deepcopy(_general_cache['program'])
        cache=_serializable_cache(_general_cache)
    elif checked['valid']:
        program=project_store.program_from_model(model)
        cache={'source_revision':model['revision'],'source_model_sha':canonical_sha(model),
            'program':copy.deepcopy(program),'program_sha':canonical_sha(program),
            'drawing_unit_source':'geometry_unit=m' if model.get('geometry_unit')=='m' else None,
            'result':project_store.restored_result(model,checked,program)}
        notice=restoration_notice(program)
    else:
        program=project_store.blank_program()
        notice='저장된 모델은 보존했지만 유효한 후보로 열 수 없습니다. 공간 입력을 확인해 주세요.'
    record={'id':key,'title':model.get('project_id') or model.get('case_id') or '복구한 프로젝트',
        'saved_at':project_store.now(),'version':1,'program':program,
        'draft':{'program_text':json.dumps(program,ensure_ascii=False,indent=2),'brief':copy.deepcopy(program.get('brief',{})),
                 'stage':'project'},'selected':cache['result']['candidates'][0]['id'] if cache and cache['result']['candidates'] else None,
        'model':copy.deepcopy(model),'cache':cache,'cad_cache':copy.deepcopy(_cad_cache),
        'restoration_notice':notice}
    _write_workspace({'schema_version':1,'active_id':key,'workspace_token':project_store.project_id(),'projects':{key:record}})
    _restore_workspace_runtime(record)


def _persist_workspace(program=None,selected=None,rotate_token=False,source_changed=False,preserve_draft=False):
    """Commit complete runtime state; callers hold LOCK and restore memory on failure."""
    if not _workspace_active():return
    state=copy.deepcopy(_workspace_state)
    record=state['projects'][state['active_id']]
    record.update(model=copy.deepcopy(model),cache=_serializable_cache(_general_cache),
                  cad_cache=copy.deepcopy(_cad_cache),saved_at=project_store.now(),version=record['version']+1)
    if program is not None:
        previous=record['program']
        record['program']=copy.deepcopy(program)
        try:raw_matches=project_store.same_program(json.loads(record['draft'].get('program_text','')),previous)
        except (ValueError,TypeError):raw_matches=False
        if not preserve_draft or raw_matches:
            record['draft']['program_text']=json.dumps(program,ensure_ascii=False,indent=2)
        if not preserve_draft or project_store.same_program(record['draft'].get('brief'),previous.get('brief',{})):
            record['draft']['brief']=copy.deepcopy(program.get('brief',{}))
        record['restoration_notice']=restoration_notice(program)
        record['source_changed']=False
    if program is not None or selected is not None:record['selected']=selected
    if rotate_token:state['workspace_token']=project_store.project_id()
    if source_changed:
        record['source_changed']=True
        record['restoration_notice']='기존 편집 화면에서 원본 프로젝트가 변경되었습니다. 작성 중인 입력과 이전 후보는 보존했습니다. 원본 변경을 확인하고 공간 입력을 다시 적용해 주세요.'
    _write_workspace(state)


def _commit_legacy_workspace_change():
    global _general_cache,_layout_cache,_concept_cache
    if not _workspace_active():return
    if _general_cache:
        _general_cache=copy.deepcopy(_general_cache)
        _general_cache['source_model']=None
        _general_cache['stale_source']=True
    _persist_workspace(rotate_token=True,source_changed=True)
    _layout_cache=None;_concept_cache=None


def _workspace_version_fields():
    if not _workspace_active():return {}
    return {'workspace_version':_workspace_record()['version'],'version':_workspace_record()['version'],
            'workspace_token':_workspace_state['workspace_token']}


def _workspace_mutation(fn):
    """Short candidate mutations form one in-memory/disk transaction under the lock."""
    @wraps(fn)
    def durable(*args,**kwargs):
        global _general_cache,_cad_cache
        with LOCK:
            _check_workspace_token()
            before_cache=copy.deepcopy(_general_cache)
            if before_cache is not None:
                before_cache['source_model']=_general_cache.get('source_model')
            before_cad=copy.deepcopy(_cad_cache)
            try:
                response=fn(*args,**kwargs)
                changed_program=(_general_cache['program'] if _general_cache and before_cache
                    and not project_store.same_program(_general_cache['program'],before_cache['program']) else None)
                _persist_workspace(program=changed_program,
                    selected=_workspace_record().get('selected') if _workspace_active() else None,
                    rotate_token=True,preserve_draft=True)
            except Exception:
                _general_cache=before_cache;_cad_cache=before_cad
                raise
            if isinstance(response,dict):
                response.update(_workspace_version_fields())
                if changed_program is not None and _workspace_active():response['workspace']=_workspace_payload()
            return response
    return durable


def _has_unapplied_input(record):
    if record.get('source_changed'):return True
    draft=record.get('draft',{})
    if draft.get('authoring') is not None:return True
    raw=draft.get('program_text')
    if raw is not None:
        try:
            if not project_store.same_program(json.loads(raw),record['program']):return True
        except (ValueError,TypeError):return True
    return not project_store.same_program(draft.get('brief',record['program'].get('brief',{})),record['program'].get('brief',{}))


def _current_plan_available():
    return bool(_general_cache and not _general_cache.get('stale_source') and _general_cache.get('source_model') is model
        and _general_cache['source_revision']==model['revision']
        and (not _workspace_active() or project_store.same_program(_workspace_record()['program'],_general_cache['program'])))


def _workspace_payload():
    record=_workspace_record()
    return {'project':{key:record[key] for key in ('id','title','saved_at')},
        'workspace_token':_workspace_state['workspace_token'],**_workspace_version_fields(),
        'program':copy.deepcopy(record['program']),'draft':copy.deepcopy(record.get('draft',{})),
        'plan':_general_plan_summary() if _current_plan_available() else None,
        'undo_available':[c['id'] for c in (_general_cache or {}).get('result',{}).get('candidates',[])
                          if c.get('undo_stack') and _current_plan_available()],
        'undo_counts':{c['id']:len(c.get('undo_stack',[]))
                       for c in (_general_cache or {}).get('result',{}).get('candidates',[])
                       if _current_plan_available()},
        'selected':record.get('selected'),'source_revision':model['revision'],'dirty':False,
        'source_changed':bool(record.get('source_changed')),
        'has_unapplied_input':_has_unapplied_input(record),'restoration_notice':record.get('restoration_notice')}


@app.get('/api/general/workspace')
def general_workspace():
    with LOCK:
        _initialize_workspace()
        return JSONResponse(_workspace_payload(),headers={'Cache-Control':'no-store'})


@app.get('/api/general/projects')
def general_projects():
    with LOCK:
        _initialize_workspace()
        return {'active_id':_workspace_state['active_id'],'projects':[
            {key:r[key] for key in ('id','title','saved_at','version')}|{
                'has_candidate':bool(r.get('cache')),'selected':r.get('selected'),
                'source_revision':r['model']['revision']}
            for r in sorted(_workspace_state['projects'].values(),
                            key=lambda r:r.get('opened_at',r['saved_at']),reverse=True)]}


@app.post('/api/general/workspace/save')
def general_workspace_save(req:WorkspaceSave):
    with LOCK:
        _initialize_workspace();_check_workspace_token();_check_workspace_version(req.expected_version)
        state=copy.deepcopy(_workspace_state)
        record=state['projects'][state['active_id']]
        if req.authoring_base_program_text is not None:
            try:base=json.loads(req.authoring_base_program_text)
            except (ValueError,TypeError):base=None
            if req.program is None or req.expected_version is None:
                raise HTTPException(422,{'code':'AUTHORING_APPLY_INPUT','message':'반영할 입력과 저장 버전을 함께 보내 주세요.'})
            if not project_store.same_program(base,record['program']):
                raise HTTPException(409,{'code':'AUTHORING_BASE_CHANGED',
                    'message':'편집을 시작한 이후 공간 입력이 바뀌었습니다. 작성한 초안을 보존한 채 최신 입력을 확인해 주세요.'})
        if req.min_area_confirmations is not None and (req.program is None or req.expected_version is None):
            raise HTTPException(422,{'code':'MIN_AREA_CONFIRMATION','message':'확인한 입력과 저장 버전을 함께 보내 주세요.'})
        if req.program is not None:
            try:
                program=protect_minimum_provenance(req.program,record['program'],req.min_area_confirmations)
                if req.authoring_base_program_text is not None:validate_authored_program(program)
            except AuthoringError as exc:raise HTTPException(422,exc.as_dict()) from exc
            record['program']=program
            record['restoration_notice']=restoration_notice(program)
            record['draft'].update(program_text=json.dumps(program,ensure_ascii=False,indent=2),
                                   brief=copy.deepcopy(program.get('brief',{})))
        if req.draft is not None:
            record['draft'].update(req.draft.model_dump(exclude_unset=True,exclude_none=True))
            if 'authoring' in req.draft.model_fields_set and req.draft.authoring is None:
                record['draft'].pop('authoring',None)
        if req.program is not None:
            try:raw_matches=project_store.same_program(json.loads(record['draft'].get('program_text','')),req.program)
            except (ValueError,TypeError):raw_matches=False
            if (req.authoring_base_program_text is not None or raw_matches
                    and not project_store.same_program(req.program,record['program'])):
                # The submitted raw JSON predates server-owned recovery confirmations.
                # Preserve separate unfinished text, but never reintroduce resolved metadata.
                record['draft']['program_text']=json.dumps(record['program'],ensure_ascii=False,indent=2)
        if req.title is not None:
            if not req.title.strip():raise HTTPException(422,'프로젝트 이름을 입력해 주세요.')
            record['title']=req.title.strip()
        if 'selected' in req.model_fields_set:
            candidates=(_general_cache or {}).get('result',{}).get('candidates',[])
            if req.selected is not None and not any(c['id']==req.selected for c in candidates):
                raise HTTPException(422,'선택한 배치안을 찾을 수 없습니다.')
            record['selected']=req.selected
        record.update(model=copy.deepcopy(model),cache=_serializable_cache(_general_cache),
                      cad_cache=copy.deepcopy(_cad_cache),saved_at=project_store.now(),version=record['version']+1)
        _write_workspace(state)
        return _workspace_payload()


@app.post('/api/general/projects/new')
def general_project_new(req:WorkspaceNew):
    with LOCK:
        _initialize_workspace();_check_workspace_token();_check_workspace_version(req.expected_version)
        title=req.title.strip()
        if not title:raise HTTPException(422,'프로젝트 이름을 입력해 주세요.')
        key=project_store.project_id()
        program=copy.deepcopy(req.program) if req.program is not None else project_store.blank_program()
        record={'id':key,'title':title,'saved_at':project_store.now(),'version':1,'program':program,
            'draft':{'program_text':json.dumps(program,ensure_ascii=False,indent=2),
                     'brief':copy.deepcopy(program.get('brief',{})),'stage':'brief'},
            'selected':None,'model':project_store.blank_model(program),'cache':None,'cad_cache':None,
            'restoration_notice':None}
        state=copy.deepcopy(_workspace_state)
        state['projects'][key]=record;state['active_id']=key;state['workspace_token']=project_store.project_id()
        _write_workspace(state)
        _restore_workspace_runtime(record)
        return _workspace_payload()


@app.post('/api/general/projects/{project_id}/open')
def general_project_open(project_id:str,req:WorkspaceOpen):
    with LOCK:
        _initialize_workspace();_check_workspace_token();_check_workspace_version(req.expected_version)
        if not project_store.valid_id(project_id) or project_id not in _workspace_state['projects']:
            raise HTTPException(404,'저장한 프로젝트를 찾을 수 없습니다.')
        state=copy.deepcopy(_workspace_state)
        state['active_id']=project_id;state['workspace_token']=project_store.project_id()
        state['projects'][project_id]['opened_at']=project_store.now()
        _write_workspace(state)
        _restore_workspace_runtime(_workspace_record())
        return _workspace_payload()

@app.get('/general/fonts/pretendard-v1.3.9.woff2')
def workbench_font():
    return FileResponse(FONT_FILE, media_type='font/woff2', headers={'Cache-Control': 'public, max-age=31536000, immutable'})

@app.get('/general/workbench.css')
def workbench_stylesheet():
    return Response((BASE/'workbench_ui.css').read_text(encoding='utf-8'),
                    media_type='text/css',headers={'Cache-Control':'no-store'})

@app.get('/general/workbench.js')
def workbench_javascript():
    return Response((BASE/'workbench_ui.js').read_text(encoding='utf-8'),
                    media_type='application/javascript',headers={'Cache-Control':'no-store'})

@app.get('/general/authoring.js')
def authoring_javascript():
    return Response((BASE/'workbench_authoring.js').read_text(encoding='utf-8'),
                    media_type='text/javascript',headers={'Cache-Control':'no-store'})

@app.post('/api/general/concepts/preview')
def general_concepts_preview(req:ConceptsPreview):
    # Intentionally no workspace lookup: a pre-geometry draft is a pure input operation.
    try:return preview_concepts(req.program,req.options,options_supplied='options' in req.model_fields_set)
    except AuthoringError as exc:raise HTTPException(422,exc.as_dict()) from exc

@app.get('/general/refinement.css')
def refinement_stylesheet():
    return Response((BASE/'workbench_refinement.css').read_text(encoding='utf-8'),media_type='text/css',headers={'Cache-Control':'no-store'})

@app.get('/general/refinement.js')
def refinement_javascript():
    return Response((BASE/'workbench_refinement.js').read_text(encoding='utf-8'),media_type='application/javascript',headers={'Cache-Control':'no-store'})

@app.get('/general',response_class=HTMLResponse)
def general_studio():
    return (BASE/'general_studio.html').read_text(encoding='utf-8')

def _general_model_json(model):
    return json.dumps(model, ensure_ascii=False, indent=2)

def _general_snapshot(data):
    return hashlib.sha256(data.encode('utf-8')).hexdigest()

def _general_snapshot_map(candidates):
    return {c['id']: _general_snapshot(_general_model_json(c['model'])) for c in candidates}

def _general_plan_summary():
    result=_general_cache['result']
    cands=result['candidates']
    return {'source_revision':_general_cache['source_revision'],
      'source_sha256':canonical_sha(_general_cache['program']),
      'snapshots':_general_snapshot_map(cands),'valid_count':len(cands),
      'requested_count':result.get('requested_count',len(cands)),
      'candidates':[{'id':x['id'],'label':x['label'],'metrics':x['metrics'],
           'errors':x['report']['errors'],'warnings':x['report']['warnings'],
           'review_items':x['report'].get('review_items',0),
           'zone_count':len(x['model']['zones']),'asset_count':len(x['model']['assets']),
           'experience':x.get('experience',{}),
           'selected_concept_id':x['model'].get('selected_concept_id'),
           'concepts':x['model'].get('concept_options',[]),
           'planning_review':x['model'].get('planning_review'),
           'reference_evidence':x['model'].get('reference_evidence',[]),
           'human_source_reviews':x['model'].get('human_source_reviews',[]),
           'expert_reviews':x['model'].get('expert_reviews',[])} for x in cands],
      'concepts':cands[0]['model'].get('concept_options',[]) if cands else [],
      'rejected':result.get('rejected',[]),'limitations':result.get('limitations',''),
      'approved':False,**_workspace_version_fields()}

def _workbench_source_matches(source_revision, source_sha256):
    _check_workspace_token()
    return (_current_plan_available() and model['revision'] == source_revision
            and _general_cache['source_revision'] == source_revision
            and canonical_sha(_general_cache['program']) == source_sha256)

@app.get('/general/spatial')
def workbench_spatial(source_revision: int, source_sha256: str, details: bool = False):
    """Read one locked snapshot for model drawings, thumbnails and comparison metrics."""
    with LOCK:
        if _general_cache is None or not _workbench_source_matches(source_revision, source_sha256):
            raise HTTPException(409, '공간 입력이 바뀌었습니다. 배치안을 다시 생성하세요.')
        candidates = _general_cache['result']['candidates']
        result = {'snapshots': _general_snapshot_map(candidates)}
        if details:
            result['models'] = {c['id']: c['model'] for c in candidates}
            result['comparison'] = compare_candidates(_general_cache['program'], candidates, source_revision)
        return JSONResponse(result, headers={'Cache-Control':'no-store'})

@app.get('/general/output/{candidate_id}/{artifact}')
def workbench_output(candidate_id: str, artifact: Literal['proposal.html','presentation.html','plan.svg','data.json'],
                     source_revision: int, source_sha256: str, snapshot: str, preview: bool = False):
    """Workbench previews/exports may never silently read a reused GEN id."""
    with LOCK:
        if not _workbench_source_matches(source_revision, source_sha256):
            raise HTTPException(409, '원본과 다릅니다. 배치안을 다시 생성한 뒤 내보내세요.')
        candidate = _general_candidate(candidate_id)
        current, report = candidate['model'], candidate['report']
        data = _general_model_json(current)
        if _general_snapshot(data) != snapshot:
            raise HTTPException(409, '후보가 바뀌었습니다. 현재 후보에서 산출물을 다시 여세요.')
        headers = {'Cache-Control':'no-store','X-Exhibit-Source-Revision':str(source_revision),
                   'X-Exhibit-Candidate-Revision':str(current['revision']),'X-Exhibit-Snapshot':snapshot}
        if artifact == 'data.json':
            version = _drawing_version(candidate)
            if version is not None:
                headers['X-Drawing-Version'] = version
                headers['X-Drawing-Unit-Status'] = 'confirmed' if _general_cache.get('drawing_unit_source') else 'unconfirmed'
            headers['Content-Disposition'] = 'attachment; filename="exhibit-os-general-concept.json"'
            return Response(data, media_type='application/json', headers=headers)
        if artifact == 'plan.svg':
            return Response(render_svg(current,report), media_type='image/svg+xml', headers=headers)
        html = (report_html if artifact == 'proposal.html' else presentation_html)(current)
        if preview:
            # Embedded HTML is read-only; standalone exports retain navigation and print.
            headers['Content-Security-Policy'] = "sandbox; script-src 'none'; frame-ancestors 'self'"
            if artifact == 'presentation.html':
                html = html.replace('<script>', '<script type="text/plain">', 1)
            html = html.replace('</head>', '''<style>
header button,#controls{display:none}
.slide:first-child{display:flex;width:100%;min-height:260px;max-height:none;overflow:visible;overflow-wrap:anywhere}
.slide h1,.hero h1{font-size:clamp(24px,6vw,54px);overflow-wrap:anywhere}
.hero .tag{white-space:normal}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
</style></head>''', 1)
        return HTMLResponse(html, headers=headers)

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
        _check_workspace_token()
        before=_cad_cache
        _cad_cache={'token':token,'candidate':result}
        try:_persist_workspace(rotate_token=True)
        except Exception:
            _cad_cache=before
            raise
    return {'candidate':result,'token':token,'approved':False,
       **_workspace_version_fields(),
       'guidance':'Confirm extracted wall solids and geometrical openings. Nothing is automatically site-approved or applied.'}

@app.post('/api/general/dxf/review')
@_workspace_mutation
def review_general_dxf(req:CadDoorReview):
    with LOCK:
        if not _cad_cache or req.token!=_cad_cache['token']:
            raise HTTPException(409,'CAD preview is stale; inspect the DXF again')
        try: reviewed=finalize_cad_semantics(_cad_cache['candidate'],req.accepted_door_ids)
        except DXFImportError as exc:raise HTTPException(422,{'code':'CAD_REVIEW','message':str(exc)}) from exc
        _cad_cache['reviewed']=reviewed
    return {'candidate':reviewed,'approved':False,'project_modified':False,
       'guidance':'Geometry review complete. Inspect and manually save the draft program JSON before generating alternatives.'}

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
        _check_workspace_token()
        source_model=model
        base_revision=model['revision']
        starting_version=_workspace_record()['version'] if _workspace_active() else None
        try:
            program=protect_minimum_provenance(req.program,_workspace_record()['program'] if _workspace_active() else None)
            require_confirmed_minimums(program)
        except AuthoringError as exc:raise HTTPException(422,exc.as_dict()) from exc
    try:result=generate_layouts(program,req.count,req.resolution)
    except FeasibilityError as exc:raise HTTPException(422,exc.as_dict()) from exc
    with LOCK:
        _check_workspace_token()
        if model is not source_model or model['revision']!=base_revision:
            raise HTTPException(409,'Source project changed while generating layouts; retry')
        if starting_version is not None:_check_workspace_version(starting_version)
        previous_cache=_general_cache
        _general_cache={'source_revision':base_revision,'program':json.loads(json.dumps(program)),
                        'source_model':source_model,'source_model_sha':canonical_sha(source_model),
                        'program_sha':canonical_sha(program),'drawing_unit_source':_drawing_unit_source(program),
                        'result':result}
        cands=result['candidates']
        try:_persist_workspace(program=program,selected=cands[0]['id'] if cands else None,rotate_token=True)
        except Exception:
            _general_cache=previous_cache
            raise
        return _general_plan_summary()

@app.get('/api/general/compare')
def general_compare():
    with LOCK:
        _check_workspace_token()
        if _general_cache is None:
            raise HTTPException(404,'Generate plans before comparing')
        if not _current_plan_available():
            raise HTTPException(409,'Current project revision changed; regenerate plans')
        return compare_candidates(_general_cache['program'],
                                  _general_cache['result']['candidates'],
                                  _general_cache['source_revision'])


def _general_candidate(cid):
    _check_workspace_token()
    if _general_cache is None:raise HTTPException(404,'Generate plans first')
    if _workspace_active() and not _current_plan_available():
        raise HTTPException(409,'저장한 공간 입력이 후보와 다릅니다. 배치안을 다시 생성해 주세요.')
    c=next((v for v in _general_cache['result']['candidates'] if v['id']==cid),None)
    if c is None:raise HTTPException(404,'Unknown candidate')
    return c

@app.post('/api/general/candidates/{candidate_id}/concepts/select')
@_workspace_mutation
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
        proposed=copy.deepcopy(c['model'])
        proposed['visitor_sequence']=copy.deepcopy(_general_cache['program'].get('visitor_sequence'))
        try:
            sequence=validate_concept_scope(proposed,option)
            sync_story_scenes(proposed,sequence)
        except ValueError as exc:
            raise HTTPException(422,{'code':'CONCEPT_VISITOR_SCOPE','message':str(exc)}) from exc
        proposed['selected_concept_id']=option['id']
        journey=evaluate_itinerary(proposed,sequence)
        proposed['experience_review']=journey
        proposed['planning_review']=planning_review(proposed)
        c['model']=proposed
        c['experience']=journey
        try:
            drafts=preview_concepts(_general_cache['program'],proposed.get('concept_options',[]),options_supplied=True)
        except AuthoringError as exc:raise HTTPException(422,exc.as_dict()) from exc
        _general_cache['program']['concept_drafts']={'input_fingerprint':drafts['input_fingerprint'],
            'options':drafts['options'],'selected_id':option['id']}
        _general_cache['program_sha']=canonical_sha(_general_cache['program'])
        return {'selected_concept_id':option['id'],'experience':journey,
                'candidate_snapshot':_general_snapshot(_general_model_json(c['model'])),
                'planning_review':c['model']['planning_review'],
                'source_sha256':_general_cache['program_sha'],'approved':False,'project_modified':False,
                'note':'Offline planning hypothesis selected for this preview; site geometry unchanged'}


@app.post('/api/general/candidates/{candidate_id}/source-review')
@_workspace_mutation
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
                'candidate_snapshot':_general_snapshot(_general_model_json(c['model'])),
                'approved':False,'project_modified':False}


@app.post('/api/general/candidates/{candidate_id}/expert-review')
@_workspace_mutation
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
                'candidate_snapshot':_general_snapshot(_general_model_json(c['model'])),
                'approved':False,'project_modified':False}


@app.post('/api/general/candidates/{candidate_id}/assets/move')
@_workspace_mutation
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
                'candidate_snapshot':_general_snapshot(_general_model_json(proposed)),
                'stale_outputs':delta['stale_outputs'],
                'asset':next(a for a in proposed['assets'] if a['id']==req.asset_id),
                'validation':report,'approved':False,'project_modified':False}


@app.post('/api/general/candidates/{candidate_id}/undo')
@_workspace_mutation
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
                'candidate_snapshot':_general_snapshot(_general_model_json(restored)),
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
    return _general_model_json(candidate['model']).encode('utf-8')


def _drawing_version(candidate):
    cache=_general_cache
    if (cache is None or cache.get('source_model') is not model
            or cache['source_revision']!=model['revision']):
        return None
    return canonical_sha([cache['source_model_sha'],cache['program_sha'],cache['drawing_unit_source'],
                          candidate['id'],candidate['model']])


_drawing_sets:dict={}
_DRAWING_SET_LIMIT=8

@app.get('/api/general/blender/status')
def general_blender_status():
    return blend_export.blender_status()

# drawing-set / render routes live in drawing_routes.py (APIRouter); shared state stays here and is read live via bind()
drawing_routes.bind(sys.modules[__name__])
app.include_router(drawing_routes.router)

@app.post('/api/general/apply')
def general_apply(req:GeneralApply):
    global model,_general_cache,_layout_cache,_concept_cache
    with LOCK:
        _check_workspace_token()
        if req.source_revision!=model['revision']:raise HTTPException(409,'Source project changed; regenerate proposals')
        c=_general_candidate(req.candidate_id)
        proposed=apply_generated_layout(model,c,req.reason)
        previous_tag=re.sub(r'[^A-Za-z0-9_-]','_',str(model.get('case_id','prior')))[:40]
        backup_dir=SAVEFILE.parent/'backups'
        if _workspace_active():backup_dir=backup_dir/_workspace_state['active_id']
        backup=backup_dir/f'{previous_tag}_revision_{model["revision"]}.json'
        backup_label='workspace/'+backup.relative_to(SAVEFILE.parent).as_posix()
        proposed['revisions'][-1]['previous_snapshot_file']=backup_label
        check=validate(proposed)
        if not check['valid']:raise HTTPException(422,{'code':'INVALID_CANDIDATE','issues':check['issues']})
        # Catalog is the workbench commit record. Roll back its legacy model mirror
        # if that commit fails; a partial write must not acknowledge a saved revision.
        previous_model=model;previous_cache=_general_cache
        previous_file=None
        replaced=False
        try:
            previous_file=SAVEFILE.read_bytes() if SAVEFILE.exists() else None
            project_store.atomic_write_json(backup,model)
            project_store.atomic_write_json(SAVEFILE,proposed)
            replaced=True
            model=proposed
            if _workspace_active():
                _general_cache=copy.deepcopy(previous_cache)
                _general_cache.update(source_revision=model['revision'],source_model=model,
                                      source_model_sha=canonical_sha(model))
                accepted=next(x for x in _general_cache['result']['candidates'] if x['id']==req.candidate_id)
                accepted.update(model=copy.deepcopy(model),report=check,
                                experience=copy.deepcopy(model.get('experience_review',{})))
                _persist_workspace(selected=req.candidate_id,rotate_token=True)
            else:_general_cache=None
        except (OSError,ValueError,TypeError,HTTPException) as exc:
            model=previous_model;_general_cache=previous_cache
            if replaced:
                try:
                    if previous_file is None:SAVEFILE.unlink(missing_ok=True)
                    else:project_store.atomic_write_bytes(SAVEFILE,previous_file)
                except OSError as rollback:
                    raise HTTPException(500,{'code':'WORKSPACE_SAVE_ROLLBACK_FAILED',
                        'message':'저장 실패 후 모델 파일 복구에도 실패했습니다. 이전 프로젝트 카탈로그와 백업은 보존되어 있습니다.'}) from rollback
            if isinstance(exc,HTTPException):raise
            raise HTTPException(500,'Could not persist accepted layout; project unchanged') from exc
        _layout_cache=None;_concept_cache=None
        return {'accepted':True,'revision':model['revision'],'report':check,
           'model':model,'stale_outputs':[d['id'] for d in model['deliverables']],
           'approved':False,'saved_path':'workspace/current_model.json',
           'previous_snapshot':backup_label,**_workspace_version_fields(),
           **({'workspace':_workspace_payload()} if _workspace_active() else {}),
           'message':'Unapproved concept persisted as new revision; not surveyed or certified'}

if __name__=='__main__':
    import uvicorn
    print('Exhibit OS Spatial Studio available at http://127.0.0.1:8765')
    uvicorn.run(app,host='127.0.0.1',port=8765)
