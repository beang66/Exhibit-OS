from pathlib import Path
import json, struct
root=Path(__file__).resolve().parent
def read(name): return json.loads((root/name).read_text(encoding='utf-8-sig'))
def phase(report,name): return next(s['value'] for s in report['steps'] if s['type']=='read' and s.get('value',{}).get('phase')==name)
checks=[]
def check(name,value,detail=None):
    checks.append(dict(name=name,passed=bool(value),detail=detail))
opening=read('p1-07-authoring-open-v2.json')
pre=read('p1-07-before-geometry-v2.json')
first=read('p1-07-ces-authoring.json')
ces=read('p1-07-ces-authoring-v2.json')
base=phase(first,'baseline')['program']; edited=phase(first,'edited')['program']
generated=phase(ces,'generated'); reopened=phase(ces,'reopened')
check('saved-candidate editor selection and reload',opening['ok'])
check('pre-spatial concepts and incomplete numeric draft recovery',pre['ok'])
check('CES edited concept generation and reload',ces['ok'])
for key in ['site','zones','assets','references','visitor_sequence','route_width_m']:
    check('preserve input '+key,base[key]==edited[key])
check('proposal title persisted',generated['program']['brief']['title']==reopened['title']=='움직임을 증명하다')
check('authored concept persisted',generated['concept']==reopened['concept'] and reopened['concept']['title']=='질문에서 경험과 근거로')
check('same candidate snapshot reopened',generated['snapshot']==reopened['snapshot'])
check('explicit route pair connected',generated['route']==reopened['route'] and generated['route']['entrance_id']=='ENTRY-MAIN' and generated['route']['exit_id']=='EXIT-PUBLIC')
check('applied draft cleared',phase(first,'edited')['pending'] is False and reopened['pending'] is False)
check('no javascript exceptions',all(not r['errors'] for r in [opening,pre,first,ces]))
check('no API failures in successful runs',all(n['status']<400 for r in [opening,pre,ces] for n in r['network'] if '/api/' in n['url']))
for size in ['tablet','mobile']:
    value=phase(first,size)
    check(size+' editor overflow',not value['overflow'] and not value.get('dialogOverflow',False))
for name,size in [('p1-07-ces-assets-editor-1440.png',(1440,900)),('p1-07-ces-assets-editor-960.png',(960,900)),('p1-07-ces-assets-editor-390.png',(390,844)),('p1-07-ces-authored-concept-1440.png',(1440,900))]:
    b=(root/name).read_bytes(); actual=struct.unpack('>II',b[16:24])
    check('screenshot '+name,actual==size,{'actual':actual,'expected':size})
result={'checks':checks,'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),
'candidate':generated['candidate'],'snapshot':generated['snapshot'],'selected_concept':generated['selectedConcept'],
'visitor_distance_m':generated['experience']['itinerary_length_m'],
'notes':['Original CES run captured editor fields and responsive states, but fast tab-to-button automated click issued no generation request. Continued with a fresh actual button click; v2 generated in 3.936 seconds and reopened the identical snapshot.','Real BX planner usability evaluation: not conducted. Brand, site and statutory approval: not conducted.']}
(root/'p1-07-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
raise SystemExit(1 if result['failed'] else 0)
