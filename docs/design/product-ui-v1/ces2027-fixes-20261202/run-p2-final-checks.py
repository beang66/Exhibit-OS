from pathlib import Path
import json,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
checks=[]
commands=[
('ui_inline',[sys.executable,'scripts/check_ui_syntax.py']),
('ui_main',['node','--check','workbench_ui.js']),
('ui_canvas',['node','--check','workbench_refinement.js']),
('ui_authoring',['node','--check','workbench_authoring.js']),
('full_pytest',[sys.executable,'-m','pytest','-q'])
]
for name,command in commands:
    began=time.monotonic()
    result=subprocess.run(command,cwd=ROOT,text=True,encoding='utf-8',errors='replace',stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (OUT/('p2-08-'+name+'.txt')).write_text(result.stdout,encoding='utf-8')
    item={'name':name,'exit_code':result.returncode,'seconds':round(time.monotonic()-began,2),'output_tail':result.stdout.splitlines()[-12:]}
    checks.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
    (OUT/'p2-08-code-verification.json').write_text(json.dumps({'checks':checks,'passed':all(x['exit_code']==0 for x in checks)},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if result.returncode:raise SystemExit(result.returncode)
