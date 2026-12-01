"""Read-only verification of actual final production UI exports and saved projects."""
import hashlib,json,struct,sys,urllib.request
from pathlib import Path
from urllib.parse import urlparse
P=Path(__file__).resolve().parent
ROOT=P.parents[3]
sys.path.insert(0,str(ROOT))
from route_selection import route_usage
A=P/'final-artifacts';A.mkdir(exist_ok=True)
BASE='http://127.0.0.1:8765'
def read_json(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def png_size(data):
 assert data[:8]==b'\x89PNG\r\n\x1a\n'
 return list(struct.unpack('>II',data[16:24]))
def get(url):
 with urllib.request.urlopen(url,timeout=60) as r:return r.read(),{k.lower():v for k,v in r.headers.items()}
checks=[]
def check(name,passed,detail=None):checks.append({'name':name,'passed':bool(passed),'detail':detail})
S=read_json(P/'p2-08-production-screens.json')
R=read_json(P/'p2-08-production-render.json')
created=read_json(P/'p2-08-production-project.json')
last=next(x['value'] for x in S['steps'] if x['type']=='read' and x.get('value',{}).get('phase')=='final-project')
responses=[r for r in R['network'] if r['url'].endswith('/drawing-set') and r['status']==200]
assert len(responses)==1,responses
M=read_json(P/responses[0]['bodyFile'])
(A/'drawing-set-manifest.json').write_text(json.dumps(M,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
check('actual_ui_completed_without_javascript_errors',S.get('ok') and R.get('ok') and not S.get('errors') and not R.get('errors'))
bad=[{'path':urlparse(n['url']).path,'status':n['status']} for log in (S,R) for n in log['network'] if n['status']>=400]
check('actual_ui_without_failed_http_responses',not bad,bad)
reads=[x['value'] for x in S['steps'] if x['type']=='read']
overflow=[v for v in reads if v.get('overflow')]
check('six_screens_at_five_widths_without_page_overflow',len([v for v in reads if 'overflow' in v])==31 and not overflow,{'inspections':len([v for v in reads if 'overflow' in v]),'failures':overflow})
check('editor_open_close_does_not_create_false_draft',not last['pending'])
before_render=next(x['value'] for x in R['steps'] if x['type']=='read' and x.get('value',{}).get('phase')=='before-render')
check('fresh_window_after_server_restart_restores_same_case',before_render['project']['id']==created['project']['id'] and before_render['candidate']==created['candidate'] and before_render['snapshot']==created['snapshot'] and before_render['revision']==2)
offline=read_json(P/'p2-08-offline-html.json')
orows={x['value']['phase']:x['value'] for x in offline['steps'] if x['type']=='read'}
check('offline_html_navigation_mobile_and_print',offline['ok'] and not offline['errors'] and orows['offline-slide-first']['visibleSlides']==1 and orows['offline-slide-next']['index']=='2 / 9' and orows['presentation-print']['visibleSlides']==orows['presentation-print']['slides']==9 and orows['presentation-print']['clipped']==0 and orows['proposal-print']['hiddenSections']==0 and all(not v.get('overflow',False) for v in orows.values()))
shots=[]
for label in ('project','brief','concept','spatial','critique','deliverables'):
 for width,height in ((1440,900),(390,844)):
  name=f'final-{label}-{width}.png';actual=png_size((P/name).read_bytes());shots.append({'file':name,'dimensions':actual,'passed':actual==[width,height]})
shots.append({'file':'final-editor-390.png','dimensions':png_size((P/'final-editor-390.png').read_bytes()),'passed':png_size((P/'final-editor-390.png').read_bytes())==[390,844]})
check('thirteen_actual_ui_png_dimensions',all(x['passed'] for x in shots),shots)
exports=[];current=None
for link in last['links']:
 url=link['href'];name=urlparse(url).path.rsplit('/',1)[-1]
 if name not in ('proposal.html','presentation.html','plan.svg','data.json'):continue
 data,headers=get(url);(A/name).write_bytes(data)
 entry={'file':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'snapshot_header':headers.get('x-exhibit-snapshot'),'revision_header':headers.get('x-exhibit-candidate-revision')}
 exports.append(entry)
 if name=='data.json':current=json.loads(data)
 if name.endswith('.html'):
  txt=data.decode('utf-8');check(name+'_title_and_unapproved',all(x in txt for x in ('움직임을 증명하다','질문에서 경험과 근거로','미승인','시공용 아님','ENTRY-MAIN','EXIT-PUBLIC')))
check('four_primary_exports_bound_to_current_snapshot',len(exports)==4 and all(e['snapshot_header']==last['snapshot'] for e in exports),exports)
check('primary_json_byte_sha_equals_current_snapshot',next(e['sha256'] for e in exports if e['file']=='data.json')==last['snapshot'])
check('plain_and_styled_blend_reopen_verified',M['blend_check']['total']==155 and M['blend_check']['failed']==0 and M['render']['styled_check']['total']==155 and M['render']['styled_check']['failed']==0,{'plain':M['blend_check'],'styled':M['render']['styled_check']})
check('source_objects_unchanged',M['render']['source_unchanged'] and M['render']['source_objects_checked']==22)
check('unknown_height_and_unapproved_preserved',M['render']['height_note']=='unconfirmed' and M['approved'] is False)
files=[];source=None
for f in M['files']:
 data,headers=get(BASE+f['url']);digest=hashlib.sha256(data).hexdigest()
 (A/f['filename']).write_bytes(data)
 entry={'kind':f['kind'],'file':f['filename'],'bytes':len(data),'sha256':digest,'manifest_match':digest==f['sha256'] and len(data)==f['bytes'],'same_source':f['derived_from_spatial_json_sha256']==M['spatial_json']['sha256'],'header_match':headers.get('x-content-sha256')==digest and headers.get('x-spatial-json-sha256')==M['spatial_json']['sha256']}
 if f['media_type']=='image/png':
  entry['dimensions']=png_size(data);(P/('final-'+f['kind'].replace('_','-')+'.png')).write_bytes(data)
 if f['kind']=='spatial_json':source=json.loads(data)
 files.append(entry)
check('all_ten_set_downloads_match_manifest_and_headers',len(files)==10 and all(x['manifest_match'] and x['header_match'] for x in files),files)
check('all_downloads_share_current_spatial_source',all(x['same_source'] for x in files) and M['spatial_json']['sha256']==last['snapshot'] and source==current)
render_files=[x for x in files if x['kind'].startswith('render_')]
check('four_real_renders_1280x720',len(render_files)==4 and all(x.get('dimensions')==[1280,720] for x in render_files))
entrance=next(v for v in M['render']['views'] if v['id']=='entrance')
check('entrance_camera_uses_exact_selected_main_entrance',entrance['from_entrance']=='ENTRY-MAIN' and entrance['anchor_basis']=='explicit',{'from_entrance':entrance['from_entrance'],'anchor_basis':entrance['anchor_basis']})
usage=route_usage(source)
check('selected_pair_and_unused_portals_preserved',usage['status']=='computed_pair' and usage['route_selection']=={'entrance_id':'ENTRY-MAIN','exit_id':'EXIT-PUBLIC'} and set(usage['unused_ids'])=={'ENTRY-PARTNER','EXIT-PARTNER'},usage)
legend={v['source_id']:v for v in M['render']['label_legend']}
layout=[]
for view in M['render']['views']:
 lay=view['annotation_layout']
 layout.append({'view':view['id'],'label_overlaps':lay['label_overlaps'],'labels_inside_frame':lay['labels_inside_frame'],'contrast_min':lay['label_contrast_min'],'label_text_px':lay['label_text_px'],'hidden':lay['labels_hidden'],'legend_matches':all(k in legend and v['display_text']==legend[k]['display_text'] for k,v in lay['labels'].items()),'hidden_reasons':all(v.get('hidden_reason') for v in lay['labels'].values() if v.get('hidden'))})
check('render_annotations_nonoverlap_readable_and_traceable',all(v['label_overlaps']==0 and v['labels_inside_frame'] and v['contrast_min']>=7 and 18<=v['label_text_px']<=22 and v['legend_matches'] and v['hidden_reasons'] for v in layout),layout)
occluded={k:v for k,v in entrance['annotation_layout']['labels'].items() if v.get('hidden_reason')=='occluded_by_source'}
check('render_occlusion_metadata_is_traceable',bool(occluded) and all(v.get('occluded_by') and k in legend for k,v in occluded.items()),{k:{'hidden_reason':v['hidden_reason'],'occluded_by':v['occluded_by']} for k,v in occluded.items()})
catalog=read_json(ROOT/'workspace/workbench_projects.json')
original=catalog['projects'][created['original_project_id']]
check('original_project_record_unchanged',sha(original)==created['original_record_sha256'] and sha(original['model'])==created['original_model_sha256'])
check('new_case_project_identity_and_content',last['project']['id']==created['project']['id'] and len(source['zones'])==7 and len(source['assets'])==10 and source['selected_concept_id']=='CON-FLOW' and source['brief']['title']=='움직임을 증명하다')
out={'passed':all(c['passed'] for c in checks),'project':last['project'],'candidate':last['candidate'],'source_revision':last['sourceRevision'],'candidate_revision':last['modelRevision'],'snapshot':last['snapshot'],'checks':checks}
(P/'p2-08-final-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps({'passed':out['passed'],'checks':[{k:v for k,v in c.items() if k!='detail'} for c in checks],'project':out['project'],'snapshot':out['snapshot']},ensure_ascii=False))
raise SystemExit(0 if out['passed'] else 1)