// Responsive sweep on the isolated seeded store: overflow, header/nav geometry, touch targets, tiny text, reachability of the last content.
import { open, BASE } from './lib.mjs';
import fs from 'node:fs';
const out = process.argv[2]; const widths = (process.argv[3] || '320x568,390x844,768x1024,960x768,1100x800,1101x800,1280x800,1440x900,1920x1080,720x450').split(',').map(s => s.split('x').map(Number));
const stages = ['dashboard', 'brief', 'concept', 'spatial', 'critique', 'deliver'];
const p = await open();
const rows = [];
const probe = `(()=>{
 const vw=document.documentElement.clientWidth,vh=innerHeight,narrow=vw<=760;
 const vis=e=>{const r=e.getBoundingClientRect(),cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'&&!e.closest('details:not([open])>:not(summary)')&&!e.closest('[hidden]')&&!e.closest('svg')};
 const over=[...document.querySelectorAll('body *')].filter(e=>vis(e)&&e.getBoundingClientRect().right>vw+1&&!e.closest('.resource-pop')).slice(0,5).map(e=>(e.id?'#'+e.id:e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0])+':'+Math.round(e.getBoundingClientRect().right));
 const small=narrow?[...document.querySelectorAll('button,a[href],summary,select,input:not([type=hidden])')].filter(e=>vis(e)&&!e.closest('.selection-detail[hidden]')).filter(e=>{const r=e.getBoundingClientRect();return Math.min(r.width,r.height)<43.5}).slice(0,6).map(e=>(e.id?'#'+e.id:e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0])+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)):[];
 const tiny=[...document.querySelectorAll('.workspace *, .product-header *, .status-bar *')].filter(e=>vis(e)&&e.childNodes.length&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())).filter(e=>parseFloat(getComputedStyle(e).fontSize)<11.5).slice(0,5).map(e=>e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0]+':'+getComputedStyle(e).fontSize);
 const h=document.querySelector('.product-header').getBoundingClientRect(),n=document.querySelector('#workflowNav').getBoundingClientRect();
 const ws=document.querySelector('.workspace');const lastEl=[...ws.querySelectorAll('.workbench-view:not([hidden]) *')].filter(vis).reduce((m,e)=>Math.max(m,e.getBoundingClientRect().bottom+scrollY),0);
 const tabs=[...document.querySelectorAll('#workflowNav>button')].map(b=>{const r=b.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]});
 const cut=[...document.querySelectorAll('.product-header :is(button,summary,b,span,strong):not(.nav-marker)')].filter(e=>vis(e)&&e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).textOverflow!=='ellipsis'&&!e.closest('svg')&&e.children.length===0&&getComputedStyle(e).position!=='absolute').slice(0,4).map(e=>(e.id||e.className||e.tagName)+':'+e.scrollWidth+'>'+e.clientWidth);
 const navLabels=[...document.querySelectorAll('#workflowNav>button')].map(b=>{const l=b.lastElementChild;return l.scrollWidth>l.clientWidth+1||b.getBoundingClientRect().width<l.getBoundingClientRect().width});
 return {vw,docW:document.documentElement.scrollWidth,header:Math.round(h.height),nav:[Math.round(n.x),Math.round(n.y),Math.round(n.width),Math.round(n.height)],tabs:tabs.length?tabs[0]:null,navClipped:navLabels.some(Boolean),over,small,tiny,cut,docH:document.documentElement.scrollHeight,lastBottom:Math.round(lastEl),navTop:Math.round(n.y),status:document.querySelector('.status-bar').getBoundingClientRect().height,statusShown:getComputedStyle(document.querySelector('.status-bar')).display!=='none'};
})()`;
try {
  for (const [w, h] of widths) {
    await p.viewport(w, h, w <= 760, 1);
    await p.goto(BASE + '/general');
    await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)`, 'loaded');
    await p.sleep(1500);
    for (const s of stages) {
      await p.ev(`document.querySelector('#workflowNav [data-stage=${s}]').click();true`);
      await p.sleep(s === 'spatial' ? 1700 : 1000);
      const r = await p.ev(probe);
      rows.push({ w, h, stage: s, ...r });
      if (['1-dashboard', '4-spatial'].includes(`${stages.indexOf(s) + 1}-${s}`) || w === 320) await p.shot(`${out}/r${w}-${s}.png`);
    }
  }
} finally { fs.mkdirSync(out, { recursive: true }); fs.writeFileSync(out + '/resp.json', JSON.stringify({ rows, errors: p.errors }, null, 1)); await p.close(); }
let bad = 0;
for (const r of rows) {
  const issues = [];
  if (r.docW > r.vw) issues.push('H-SCROLL docW=' + r.docW);
  if (r.over.length) issues.push('over:' + r.over.join(','));
  if (r.small.length) issues.push('small:' + r.small.join(','));
  if (r.tiny.length) issues.push('tiny:' + r.tiny.join(','));
  if (r.cut.length) issues.push('cut:' + r.cut.join(','));
  if (r.navClipped) issues.push('nav-label-clipped');
  if (r.w <= 1100 && r.lastBottom > r.navTop && r.docH - 0 < r.lastBottom + 10) issues.push('last content under nav');
  if (issues.length) { bad++; console.log(`${r.w}x${r.h} ${r.stage}: ${issues.join(' | ')}`); }
}
console.log('rows', rows.length, 'with-issues', bad, 'js-errors', p.errors.length, p.errors.slice(0, 3));
console.log(JSON.stringify(rows.filter(r => r.stage === 'dashboard').map(r => [r.w, r.header, r.nav.join('/'), r.tabs && r.tabs.join('x'), r.status, r.statusShown])));
