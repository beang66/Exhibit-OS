"""Read-only verification of actual P1-06 UI exports; no generation/mutation."""
import json,hashlib,struct,pathlib,urllib.request,urllib.parse

def png_size(data):
 assert data[:8]==b'\x89PNG\r\n\x1a\n'
 return struct.unpack('>II',data[16:24])
P=pathlib.Path(__file__).resolve().parent
M=json.loads((P/'p1-06-drawing-set-response-15.json').read_text(encoding='utf-8'))
R=json.loads((P/'p1-06-drawing-set.json').read_text(encoding='utf-8'))
checks=[]
def check(name,passed,detail=None):
 checks.append({'name':name,'passed':bool(passed),'detail':detail})
check('actual_ui_completed_without_javascript_errors',R.get('ok') and not R.get('errors'))
reads=[s['value'] for s in R['steps'] if s['type']=='read']
check('svg_only_is_user_choice',any('선택에 따라 BLEND를 제외' in v.get('svgOnly','') for v in reads))
check('plain_and_styled_reopen_verified',M['blend_check']['total']==155 and M['blend_check']['failed']==0 and M['render']['styled_check']['total']==155 and M['render']['styled_check']['failed']==0)
check('source_objects_unchanged',M['render']['source_unchanged'] and M['render']['source_objects_checked']==22)
check('unknown_height_and_unapproved_preserved',M['render']['height_note']=='unconfirmed' and M['approved'] is False)
files=[];source=None
for f in M['files']:
 with urllib.request.urlopen('http://127.0.0.1:8766'+f['url'],timeout=20) as response: data=response.read()
 digest=hashlib.sha256(data).hexdigest()
 entry={'kind':f['kind'],'bytes':len(data),'sha256':digest,'manifest_match':digest==f['sha256'] and len(data)==f['bytes'],'same_source':f['derived_from_spatial_json_sha256']==M['spatial_json']['sha256']}
 if f['media_type']=='image/png':
  entry['dimensions']=list(png_size(data))
  (P/('p1-06-'+f['kind'].replace('_','-')+'.png')).write_bytes(data)
 if f['kind']=='spatial_json': source=json.loads(data)
 files.append(entry)
check('all_ten_downloads_match_manifest',len(files)==10 and all(x['manifest_match'] for x in files),files)
check('all_downloads_share_spatial_source',all(x['same_source'] for x in files))
render_files=[x for x in files if x['kind'].startswith('render_')]
check('four_real_renders_1280x720',len(render_files)==4 and all(x.get('dimensions')==[1280,720] for x in render_files))
workspace=json.loads((P/'p1-06-drawing-set-response-6.json').read_text(encoding='utf-8'))
query=urllib.parse.urlencode({'source_revision':workspace['plan']['source_revision'],'source_sha256':workspace['plan']['source_sha256'],'details':'true'})
req=urllib.request.Request('http://127.0.0.1:8766/general/spatial?'+query,headers={'X-Exhibit-Workspace':workspace['workspace_token']})
with urllib.request.urlopen(req,timeout=20) as response: bundle=json.load(response)
check('download_source_equals_current_candidate',source==bundle['models'][M['candidate_id']])
inspects=[]
for s in R['steps']:
 if s['type']=='inspect':
  v=s['value']; inspects.append({k:val for k,val in v.items() if k not in ('text','controls','headings','links')})
shots=[]
for name,size in [('p1-06-verified-blend-and-render-result.png',(1440,900)),('p1-06-export-result-mobile.png',(390,844))]:
 actual=png_size((P/name).read_bytes());shots.append({'file':name,'dimensions':list(actual),'expected':list(size)})
check('screenshots_actual_dimensions',all(s['dimensions']==s['expected'] for s in shots),shots)
out={'passed':all(c['passed'] for c in checks),'checks':checks,'inspection':inspects,'snapshot':M['spatial_json']['sha256'],'candidate':M['candidate_id'],'source_revision':M['source_revision'],'candidate_revision':M['revision'],'render_camera_origin_followup':'P2: entrance render currently chooses alphabetic entrance; explicit P1-05 pair is preserved in source and drawings.'}
(P/'p1-06-ui-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps({'passed':out['passed'],'checks':[{k:v for k,v in c.items() if k!='detail'} for c in checks],'inspection':inspects},ensure_ascii=False))
