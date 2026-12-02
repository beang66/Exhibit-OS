// usage: node probe.mjs <outDir> [widthxheight,...]  — layout probe + screenshots of the 6 stages (isolated CES project)
import { open, BASE } from './lib.mjs';
import fs from 'node:fs';
const out = process.argv[2];
const sizes = (process.argv[3] || '1440x900,390x844').split(',').map(s => s.split('x').map(Number));
const stages = ['dashboard', 'brief', 'concept', 'spatial', 'critique', 'deliver'];
const names = { dashboard: '1-project', brief: '2-brief', concept: '3-concept', spatial: '4-spatial', critique: '5-review', deliver: '6-deliverables' };
const p = await open();
const report = {};
const probe = `(()=>{
 const vw=document.documentElement.clientWidth, vh=innerHeight;
 const R=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)};
 const over=[];
 for(const e of document.querySelectorAll('body *')){
  const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;
  const cs=getComputedStyle(e);if(cs.visibility==='hidden'||cs.display==='none')continue;
  if(e.closest('svg')&&e.tagName!=='svg')continue;if(e.closest('details:not([open])')&&!e.matches('summary')&&e.parentElement.tagName!=='DETAILS')continue;
  if(r.right>vw+1&&!e.closest('.workspace-nav')){ if(over.length<8)over.push((e.id?'#'+e.id:e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0])+' r='+Math.round(r.right)); }
 }
 const clipped=[];
 for(const e of document.querySelectorAll('.product-header *, .workspace button, .workspace h1, .workspace h2, .workspace h3, .status-bar span')){
  const cs=getComputedStyle(e);if(cs.display==='none'||!e.getClientRects().length)continue;
  if(e.scrollWidth>e.clientWidth+1&&cs.textOverflow!=='ellipsis'&&cs.overflow!=='visible'&&e.children.length===0&&clipped.length<8)clipped.push((e.id||e.className||e.tagName)+':'+e.scrollWidth+'>'+e.clientWidth+' '+(e.textContent||'').trim().slice(0,24));
 }
 return {stage:document.body.dataset.stage,vw,vh,docW:document.documentElement.scrollWidth,docH:document.documentElement.scrollHeight,
  header:R('.product-header'),nav:R('#workflowNav'),status:R('.status-bar'),workspace:R('.workspace'),
  layout:R('#spatialLayout'),rail:R('#layerRail'),preview:R('#preview'),inspector:R('#inspectorPane'),sheet:R('#sheetBlock'),toolbar:R('#view-spatial .canvas-toolbar'),
  cover:{lead:R('.project-lead'),sheet:R('.project-sheet'),plan:R('.project-plan'),tb:R('#coverTitleBlock'),work:R('#projectWork'),next:R('.cover-next-card')},
  overflowRight:over,clipped};
})()`;
try {
  for (const [w, h] of sizes) {
    const mobile = w <= 760;
    await p.viewport(w, h, mobile, 1);
    await p.goto(BASE + '/general');
    await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)&&document.querySelector('#workflowNav')`, 'project loaded');
    await p.sleep(1500);
    for (const s of stages) {
      await p.ev(`document.querySelector('#workflowNav [data-stage=${s}]').click();true`);
      await p.sleep(1300);
      if (s === 'spatial') await p.sleep(800);
      report[`${names[s]}-${w}`] = await p.ev(probe);
      await p.shot(`${out}/${names[s]}-${w}.png`);await p.shot(`${out}/full/${names[s]}-${w}-full.png`,true);
    }
  }
} finally { fs.writeFileSync(`${out}/probe.json`, JSON.stringify({ report, errors: p.errors }, null, 1)); await p.close(); }
for (const [k, v] of Object.entries(report)) console.log(k, JSON.stringify({ h: v.header, nav: v.nav, st: v.status, ws: v.workspace, docW: v.docW, docH: v.docH, of: v.overflowRight, clip: v.clipped }));
console.log('errors', p.errors.length, p.errors.slice(0, 5));
