"""Build a shareable, token-free package of the final tested CES case."""
from pathlib import Path
import hashlib,json,zipfile
from urllib.parse import urlparse,parse_qs
P=Path(__file__).resolve().parent
OUT=P/'exhibit-os-ces2027-priority-improvements.zip'
def j(name):return json.loads((P/name).read_text(encoding='utf-8'))
ui=j('p2-08-production-screens.json')
offline=j('p2-08-offline-html.json')
sanitized={'ui':{'ok':ui['ok'],'errors':ui['errors'],'checks':[s['value'] for s in ui['steps'] if s['type']=='read' and 'overflow' in (s.get('value') or {})]},'offline_html':{'ok':offline['ok'],'errors':offline['errors'],'checks':[{k:v for k,v in s['value'].items() if k not in ('url','text')} for s in offline['steps'] if s['type']=='read']}}
(P/'p2-08-browser-checks-summary.json').write_text(json.dumps(sanitized,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
entries=[('README-PRIORITY-RESULTS.md','README.md'),
 ('p2-08-final-verification.json','checks/final-verification.json'),
 ('p2-08-code-verification.json','checks/code-verification.json'),
 ('p2-08-full_pytest.txt','checks/full-pytest.txt'),
 ('p2-08-served-source-verification.json','checks/served-source-verification.json'),
 ('p2-08-browser-checks-summary.json','checks/browser-checks.json'),
 ('p2-08-visual-review.md','checks/ui-visual-review.md'),
 ('p2-08-render-visibility-review.md','checks/render-visibility-review.md'),
 ('p2-08-final-case-summary.json','checks/case-summary.json')]
for name in ('project','brief','concept','spatial','critique','deliverables'):
 for width in (1440,390):entries.append((f'final-{name}-{width}.png',f'screens/{name}-{width}.png'))
for name in ('editor-390','drawing-result-1440','drawing-result-390','proposal-1440','proposal-390','presentation-1440','presentation-390','plan-1440'):
 entries.append((f'final-{name}.png',f'screens/{name}.png'))
for f in sorted((P/'final-artifacts').iterdir()):
 if f.is_file():entries.append((str(f.relative_to(P)),'outputs/'+f.name))
manifest=[]
tokens={v for log in (ui,offline) for row in log.get('network',[]) for v in parse_qs(urlparse(row['url']).query).get('workspace_token',[])}
leaked_tokens=[]
with zipfile.ZipFile(OUT,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
 for source,name in entries:
  data=(P/source).read_bytes()
  if any(token.encode() in data for token in tokens):leaked_tokens.append(name)
  archive.writestr(name,data);manifest.append({'file':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
 archive.writestr('manifest.json',json.dumps({'source_snapshot':j('p2-08-final-verification.json')['snapshot'],'files':manifest},ensure_ascii=False,indent=2))
result={'file':OUT.name,'bytes':OUT.stat().st_size,'sha256':hashlib.sha256(OUT.read_bytes()).hexdigest(),'files':len(manifest),'all_checks_passed':j('p2-08-final-verification.json')['passed'] and j('p2-08-code-verification.json')['passed'],'contains_raw_workspace_tokens':bool(leaked_tokens)}
assert result['all_checks_passed']
assert not leaked_tokens,leaked_tokens
assert result['bytes']<=20*1024*1024
(P/'p2-08-review-package.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))