"""Build fully local HTML/SVG/JSON concept reviews from any supported site program.
Examples:
  python general_cli.py --program examples/lshape_216.json --out output/demo
  python general_cli.py --program examples/lshape_216.json --dxf my-site.dxf --out output/my-site
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from html import escape
from general_layout import generate_layouts,FeasibilityError
from engine import render_svg
from html_export import report_html,presentation_html
from dxf_io import parse_dxf_bytes,DXFImportError
from cad_semantics import inspect_cad_semantics,finalize_cad_semantics


def build(program,output:Path,count=3,resolution=.5):
    result=generate_layouts(program,count,resolution)
    output.mkdir(parents=True,exist_ok=True)
    tabs=[]
    for c in result['candidates']:
        cid=c['id']
        (output/f'{cid}.svg').write_text(render_svg(c['model'],c['report']),encoding='utf-8')
        (output/f'{cid}-proposal.html').write_text(report_html(c['model']),encoding='utf-8')
        (output/f'{cid}-presentation.html').write_text(presentation_html(c['model']),encoding='utf-8')
        (output/f'{cid}.json').write_text(json.dumps(c['model'],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        m=c['metrics']
        tabs.append(f'''<article><img loading="lazy" src="{cid}.svg" alt="{escape(c['label'])} 공간 배치"><div class="inner"><h2>{escape(c['label'])}</h2>
          <p>총 {m['site_area_m2']}㎡ · 실제 가용 {m['net_site_area_m2']}㎡ · 존 {len(c['model']['zones'])}개 · 전시품 {len(c['model']['assets'])}개<br>
          경로총합 {m['route_length_m']}m · 개념 기하 오류 {c['report']['errors']}건 · 승인 전</p>
          <a href="{cid}-proposal.html">HTML 기획서</a><a href="{cid}-presentation.html">HTML 발표자료</a><a href="{cid}.svg">SVG</a><a href="{cid}.json">JSON</a></div></article>''')
    manifest={'generator':'Exhibit OS general space layout v0.6','requested':count,'generated':len(result['candidates']),
         'rejected':result['rejected'],'limitations':result['limitations'],
         'candidates':[{'id':c['id'],'label':c['label'],'metrics':c['metrics'],'experience':c['experience'],'geometry_errors':c['report']['errors'],
              'review_items':c['report'].get('review_items',0)} for c in result['candidates']]}
    (output/'summary.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    html='''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exhibit OS · Spatial options</title><style>
*{box-sizing:border-box}body{background:#101c2a;color:#e8f3f2;margin:0;font:15px/1.65 system-ui,'Malgun Gothic',sans-serif}header{padding:42px 7vw;border-bottom:1px solid #365060}h1{font:600 clamp(30px,4vw,52px)/1.2 Georgia,serif}h2{font-size:20px;margin:0 0 6px}p{color:#afc5d1}.tag{background:#40311f;border:1px solid #785c3c;border-radius:20px;color:#e7c39a;padding:5px 12px;font-size:11px}.container{display:grid;grid-template-columns:repeat(auto-fit,minmax(350px,1fr));gap:22px;max-width:1500px;margin:35px auto;padding:0 20px}article{border:1px solid #355364;border-radius:16px;overflow:hidden;background:#192b3a}article img{display:block;width:100%;background:#071322}article .inner{padding:22px}a{display:inline-block;border:1px solid #548c8a;color:#aee9df;text-decoration:none;border-radius:8px;padding:9px 12px;margin:4px 7px 0 0}.notice{margin:30px 7vw;color:#d9b587;font-size:12px}@media print{body{background:white;color:black}article{break-inside:avoid}a{display:none}}</style></head><body><header><span class="tag">CONCEPT ONLY · NOT FOR CONSTRUCTION</span><h1>Space-first exhibition alternatives</h1><p>임의의 공간 경계·존 목표 면적·장애물·전시품과 동선 폭에서 파생된 기획용 대안</p></header><main class="container">'''+''.join(tabs)+'''</main><footer class="notice">이 출력은 기하 검증과 면적 계산 범위만 보고합니다. 법규·피난·구조·접근성·현장 실측과 라이선스는 별도 확인해야 합니다. 원본 산출물은 HTML입니다.</footer></body></html>'''
    (output/'index.html').write_text(html,encoding='utf-8')
    return manifest


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--program',required=True,help='space-program JSON file')
    a.add_argument('--dxf',help='optional vector CAD source with configured layers')
    a.add_argument('--review-cad',action='store_true',help='confirm inspection of WALL and DOOR_OPENING layers; unselected doors remain blocked')
    a.add_argument('--accept-opening',action='append',default=[],help='human-reviewed OPEN-001 etc; requires --review-cad')
    a.add_argument('--units',choices=['mm','cm','m','ft','in','dm'])
    a.add_argument('--count',type=int,default=3)
    a.add_argument('--resolution',type=float,default=.5)
    a.add_argument('--out',default='output/general')
    args=a.parse_args()
    program=json.loads(Path(args.program).read_text(encoding='utf-8'))
    if args.dxf:
        candidate=inspect_cad_semantics(Path(args.dxf).read_bytes(),filename=Path(args.dxf).name,units_override=args.units)
        if (candidate['walls'] or candidate['door_candidates']) and not args.review_cad:
            raise DXFImportError('CAD wall/opening geometry requires explicit review; use --review-cad and optionally --accept-opening OPEN-001 (or the browser review panel)')
        candidate=finalize_cad_semantics(candidate,args.accept_opening)
        program['site'].update({k:candidate[k] for k in ['boundary','obstacles','entrances','exits']})
        program['site']['cad_review']=candidate['cad_review']
        program['site']['source_format']='dxf'
        program['site']['status']='drawing_imported_unverified'
        program['site']['evidence']=f'Imported DXF {candidate["filename"]} ({candidate["source_units"]}); NOT surveyed/approved'
    try:
        result=build(program,Path(args.out),args.count,args.resolution)
        print(json.dumps({'output':args.out,'generated':result['generated'],'rejected':len(result['rejected'])},ensure_ascii=False))
    except (FeasibilityError,DXFImportError) as exc:
        print(json.dumps(exc.as_dict() if isinstance(exc,FeasibilityError) else {'code':'DXF_IMPORT','message':str(exc)},ensure_ascii=False))
        raise SystemExit(2) from exc

if __name__=='__main__':main()
