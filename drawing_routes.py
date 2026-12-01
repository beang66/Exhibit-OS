"""Drawing-set and render routes (PJT-011), split out of ``app.py`` without behaviour change (gate 2).

URLs, request/response schemas, file names and hash rules are exactly the ones ``app.py`` served before. The shared mutable
state (``model``, ``LOCK``, ``_general_cache``, ``_drawing_sets``, ``_DRAWING_SET_LIMIT``) and the helpers that the Spatial
JSON download route shares (``_drawing_version``, ``_candidate_json_bytes``) stay in ``app.py``; this module reads them at
request time through the application module handed to :func:`bind`, so globals that ``app.py`` rebinds (``_general_cache``)
and values tests replace (``_drawing_sets``) are always seen live. ``bind`` takes the module object instead of importing
``app`` so that ``python app.py`` (module name ``__main__``) and ``uvicorn app:app`` behave the same.
"""
import hashlib
import json
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

import blend_export
from drawing_sheet import make_sheet
from scripts.benchmark_baseline_v09 import canonical_sha

router = APIRouter()
S = None  # the application module (app.py); set once by bind() before the router is included


def bind(state):
    global S
    S = state


DRAWING_UNIT_REQUIRED='도면 단위 미확인. 원본 좌표가 미터인지 확인한 뒤 JSON에 "geometry_unit": "m"을 명시하거나 DXF 도면을 다시 검토하고 배치안을 생성하세요.'

@router.get('/api/general/candidates/{candidate_id}/drawing-sheet.{drawing_format}')
def general_drawing_sheet(candidate_id:str,drawing_format:Literal['html','svg'],
                          version:str=Query(pattern=r'^[0-9a-f]{64}$'),
                          ax:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False),
                          ay:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False),
                          bx:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False),
                          by:float=Query(ge=-1e7,le=1e7,allow_inf_nan=False)):
    headers={'Cache-Control':'no-store',
             'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'"}
    with S.LOCK:
        cache=S._general_cache
        candidate=next((c for c in cache['result']['candidates'] if c['id']==candidate_id),None) if cache else None
        if cache is None or candidate is None or S._drawing_version(candidate)!=version:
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
_BLEND_LOCK=Lock()

def _sha256(data):return hashlib.sha256(data).hexdigest()

@router.get('/api/general/render/presets')
def general_render_presets():
    """Render presets/views the drawing-set request may name (data: blender_scripts/render_presets.json)."""
    return JSONResponse(blend_export.render_presets_public(),headers={'Cache-Control':'no-store'})

@router.post('/api/general/candidates/{candidate_id}/drawing-set')
def general_drawing_set(candidate_id:str,req:DrawingSetRequest):
    """One request -> plan, elevation, section and .blend of the same candidate Revision, all derived from one
    Spatial JSON (hashed once; the hash is stamped into every file and the response)."""
    if req.include_render and not req.include_blend:
        raise HTTPException(422,{'code':'RENDER_NEEDS_BLEND','message':'렌더는 BLEND에서 만들어집니다. include_blend=true와 함께 요청하세요.'})
    if req.include_render and req.render_preset not in blend_export.load_render_presets()['presets']:
        raise HTTPException(422,{'code':'RENDER_PRESET_UNKNOWN','message':f'알 수 없는 렌더 프리셋입니다: {req.render_preset}',
                                 'available':sorted(blend_export.load_render_presets()['presets'])})
    with S.LOCK:
        cache=S._general_cache
        candidate=next((c for c in cache['result']['candidates'] if c['id']==candidate_id),None) if cache else None
        if cache is None or candidate is None or S._drawing_version(candidate)!=req.version:
            raise HTTPException(409,{'code':'DRAWING_STALE','message':'후보 또는 원본 리비전이 변경되었습니다. 배치안을 다시 생성하세요.'})
        unit_source=cache['drawing_unit_source']
        if unit_source is None:
            raise HTTPException(422,{'code':'DRAWING_UNIT_REQUIRED','message':DRAWING_UNIT_REQUIRED})
        spatial=S._candidate_json_bytes(candidate)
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
                    'views':[{'id':v,'label':r['label'],'sha256':r['sha256'],'seconds':r['seconds'],'camera':r['camera']['type'],'stats':r['stats'],
                              'from_entrance':r['camera'].get('from_entrance'),'anchor_basis':r['camera'].get('anchor_basis'),
                              'annotation_layout':r.get('layout',{})} for v,r in job['views'].items()],
                    'label_legend':job.get('label_legend',[]),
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
    with S.LOCK:
        S._drawing_sets.pop(set_id,None)
        S._drawing_sets[set_id]={'manifest':manifest,'payloads':payloads}
        while len(S._drawing_sets)>S._DRAWING_SET_LIMIT:S._drawing_sets.pop(next(iter(S._drawing_sets)))
    return JSONResponse(manifest,headers={'Cache-Control':'no-store'})

def _drawing_set(set_id):
    with S.LOCK:record=S._drawing_sets.get(set_id)
    if record is None:raise HTTPException(404,{'code':'DRAWING_SET_UNKNOWN','message':'생성 세트를 찾을 수 없습니다. 서버가 다시 시작됐거나 오래된 세트입니다. 다시 생성하세요.'})
    return record

@router.get('/api/general/drawing-sets/{set_id}')
def general_drawing_set_manifest(set_id:str):
    return JSONResponse(_drawing_set(set_id)['manifest'],headers={'Cache-Control':'no-store'})

@router.get('/api/general/drawing-sets/{set_id}/files/{kind}')
def general_drawing_set_file(set_id:str,kind:Literal['plan','elevation','section','blend','spatial_json','render_iso','render_top','render_front','render_entrance','blend_styled']):
    record=_drawing_set(set_id)
    row=next((r for r in record['manifest']['files'] if r['kind']==kind),None)
    if row is None:raise HTTPException(404,{'code':'DRAWING_SET_FILE_ABSENT','message':'이 세트에는 해당 파일이 없습니다(BLEND 없이 생성된 세트).'})
    return Response(record['payloads'][kind],media_type=row['media_type'],headers={
        'Content-Disposition':f'attachment; filename="{row["filename"]}"','Cache-Control':'no-store',
        'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; sandbox",
        'X-Content-SHA256':row['sha256'],'X-Spatial-JSON-SHA256':row['derived_from_spatial_json_sha256'],
        'X-Sheet-Id':row['sheet_id'],'X-Revision':str(row['revision'])})
