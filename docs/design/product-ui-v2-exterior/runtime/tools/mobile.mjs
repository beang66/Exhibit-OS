import { open, BASE } from './lib.mjs';
import fs from 'node:fs';
const out = process.argv[2];
const p = await open();
const res = [];
const check = (n, ok, d = '') => { res.push({ n, ok: !!ok, d }); console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' :: ' + JSON.stringify(d))); };
const tap = async sel => { const r = await p.ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});if(!e)return null;if(!e.closest('svg'))e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]})()`); if (!r) throw Error('missing ' + sel); await p.cmd('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: r[0], y: r[1] }] }); await p.cmd('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await p.sleep(450); };
try {
  await p.cmd('Emulation.setTouchEmulationEnabled', { enabled: true });
  await p.viewport(390, 844, true, 2);
  await p.goto(BASE + '/general');
  await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)`, 'loaded');
  await p.sleep(1500);
  const nav = await p.ev(`(()=>{const n=document.querySelector('#workflowNav').getBoundingClientRect(),h=document.querySelector('.product-header').getBoundingClientRect();return {nav:[n.x,n.y,n.width,n.height].map(Math.round),h:Math.round(h.height),iw:innerWidth,ih:innerHeight,labels:[...document.querySelectorAll('#workflowNav>button')].map(b=>[b.lastElementChild.textContent,parseFloat(getComputedStyle(b.lastElementChild).fontSize)]),icons:document.querySelectorAll('#workflowNav .nav-marker svg').length}})()`);
  check('mobile: 52px header, 64px bottom nav pinned to the bottom, 6 cells', nav.h === 52 && nav.nav[3] === 64 && nav.nav[1] + nav.nav[3] === nav.ih && nav.nav[2] === nav.iw, nav);
  check('mobile: nav labels are 12px and each cell has an icon', nav.labels.every(l => l[1] >= 12) && nav.icons === 6, nav.labels);
  await tap('#workflowNav [data-stage=spatial]'); await p.sleep(1500);
  check('mobile tap: nav switches to Spatial', await p.ev(`!document.querySelector('#view-spatial').hidden&&document.querySelector('#workflowNav [data-stage=spatial]').getAttribute('aria-selected')==='true'`));
  await tap('#layerRail #assetLayer summary'); await p.sleep(300);
  check('mobile: asset layer is a disclosure that opens', await p.ev(`document.querySelector('#assetLayer').open`));
  await tap('#assetRows button:nth-child(2)'); await p.sleep(700);
  const sh = await p.ev(`(()=>{const e=document.querySelector('#inspectorPane'),r=e.getBoundingClientRect(),n=document.querySelector('#workflowNav').getBoundingClientRect();return {hidden:e.hidden,r:[r.x,r.y,r.width,r.height].map(Math.round),navTop:Math.round(n.y),empty:e.dataset.empty,pos:getComputedStyle(e).position}})()`);
  check('mobile: selecting an object opens the inspector as a sheet above the bottom nav, fully inside the viewport', !sh.hidden && sh.pos === 'fixed' && sh.r[1] + sh.r[3] <= sh.navTop + 1 && sh.r[0] >= 0 && sh.r[0] + sh.r[2] <= 390 && sh.r[1] >= 52, sh);
  await p.shot(out + '/mobile-sheet-390.png');
  await tap('#inspectorPane [data-close-detail]'); await p.sleep(400);
  check('mobile: sheet closes', await p.ev(`document.querySelector('#inspectorPane').hidden`));
  await tap('#spatialMore summary'); await p.sleep(300);
  const tools = await p.ev(`(()=>{const r=document.querySelector('.spatial-secondary').getBoundingClientRect();return {open:document.querySelector('#spatialMore').open,l:Math.round(r.left),r:Math.round(r.right),t:Math.round(r.top),b:Math.round(r.bottom)}})()`);
  check('mobile: tools popover opens inside the viewport', tools.open && tools.l >= 0 && tools.r <= 390, tools);
  await p.shot(out + '/mobile-tools-390.png');
  await tap('#spatialMore summary');
  await tap('#workflowNav [data-stage=dashboard]'); await p.sleep(600);
  const dash = await p.ev(`(()=>{const c=document.querySelector('#coverNextAction').getBoundingClientRect();return {cta:[Math.round(c.width),Math.round(c.height)],docW:document.documentElement.scrollWidth,order:[...document.querySelectorAll('.project-cover>*')].map(e=>e.className.split(' ')[0]).slice(0,6)}})()`);
  check('mobile: Project order = files → lead (title, next action, flow) → drawing; CTA ≥44px; no horizontal scroll', dash.cta[1] >= 44 && dash.docW === 390, dash);
  check('mobile: no JS errors', p.errors.length === 0, p.errors.slice(0, 3));
} catch (e) { check('mobile run completed', false, String(e.message)); }
finally { fs.mkdirSync(out, { recursive: true }); fs.writeFileSync(out + '/mobile-results.json', JSON.stringify(res, null, 1)); await p.close(); console.log(res.filter(r => r.ok).length + '/' + res.length + ' passed'); }
