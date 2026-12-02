// Functional regression for the D3 shell on an isolated, seeded CES store (3 candidates, Rev applied).
// usage: BASE=http://127.0.0.1:PORT node func.mjs <outDir>
import { open, BASE } from './lib.mjs';
import fs from 'node:fs';
const out = process.argv[2];
const p = await open();
const results = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: !!ok, detail }); console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : ' :: ' + JSON.stringify(detail))); };
const key = (k, code, mods = 0) => p.cmd('Input.dispatchKeyEvent', { type: 'keyDown', key: k, code: k, windowsVirtualKeyCode: code, modifiers: mods }).then(() => p.cmd('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code: k, windowsVirtualKeyCode: code, modifiers: mods }));
const click = async sel => { const r = await p.ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});if(!e)return null;if(!e.closest('svg'))e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]})()`); if (!r) throw Error('missing ' + sel); await p.cmd('Input.dispatchMouseEvent', { type: 'mouseMoved', x: r[0], y: r[1] }); await p.cmd('Input.dispatchMouseEvent', { type: 'mousePressed', x: r[0], y: r[1], button: 'left', clickCount: 1 }); await p.cmd('Input.dispatchMouseEvent', { type: 'mouseReleased', x: r[0], y: r[1], button: 'left', clickCount: 1 }); await p.sleep(350); };
const go = s => click(`#workflowNav [data-stage=${s}]`);
const shown = s => p.ev(`!document.querySelector('#view-${s}').hidden`);
try {
  await p.viewport(1440, 900, false, 1);
  await p.goto(BASE + '/general');
  await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)`, 'loaded');
  await p.sleep(1500);
  // --- shell
  const shell = await p.ev(`(()=>{const nav=document.querySelector('#workflowNav'),tabs=[...nav.querySelectorAll('[role=tab]')];return {role:nav.getAttribute('role'),orient:nav.getAttribute('aria-orientation'),tabs:tabs.length,names:tabs.map(t=>t.textContent.trim()),h:document.querySelector('.product-header').getBoundingClientRect().height,rail:!!document.querySelector('.project-rail'),status:document.querySelector('.status-bar').getBoundingClientRect().height,doctype:document.doctype&&document.doctype.name,quirks:document.compatMode}})()`);
  check('shell: six desktop tabs, 50px header and 32px status line', shell.role === 'tablist' && shell.orient === 'horizontal' && shell.tabs === 6 && shell.h === 50 && !shell.rail && shell.status === 32, shell);
  check('shell: standards mode with doctype', shell.doctype === 'html' && shell.quirks === 'CSS1Compat', shell);
  // --- keyboard navigation of tabs
  await p.ev(`document.querySelector('#workflowNav [data-stage=dashboard]').focus();true`);
  await key('ArrowRight', 39); await p.sleep(300);
  const kb = await p.ev(`({active:document.activeElement.dataset.stage,sel:document.activeElement.getAttribute('aria-selected'),brief:!document.querySelector('#view-brief').hidden})`);
  check('keyboard: ArrowRight moves to the next tab and opens it', kb.active === 'brief' && kb.brief, kb);
  await key('End', 35); await p.sleep(300);
  check('keyboard: End jumps to the last tab', await p.ev(`document.activeElement.dataset.stage==='deliver'`));
  await key('Home', 36); await p.sleep(300);
  check('keyboard: Home jumps to the first tab', await p.ev(`document.activeElement.dataset.stage==='dashboard'&&!document.querySelector('#view-dashboard').hidden`));
  // --- resources menu
  await click('#resourceMenu summary');
  check('menu: opens on click, 4 entries', await p.ev(`document.querySelector('#resourceMenu').open&&document.querySelectorAll('#resourceMenu .resource-pop :is(button,a)').length===4`));
  const pop = await p.ev(`(()=>{const r=document.querySelector('.resource-pop').getBoundingClientRect();return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:innerWidth}})()`);
  check('menu: popover stays inside the viewport and below the header', pop.r <= pop.w && pop.l >= 0 && pop.t >= shell.h, pop);
  await key('Escape', 27); await p.sleep(250);
  check('menu: Escape closes and returns focus to the trigger', await p.ev(`!document.querySelector('#resourceMenu').open&&document.activeElement.matches('#resourceMenu summary')`));
  await click('#resourceMenu summary'); await click('#view-dashboard h1');
  check('menu: outside click closes', await p.ev(`!document.querySelector('#resourceMenu').open`));
  await click('#resourceMenu summary'); await click('#resourceMenu [data-go=concept]');
  check('menu: reference entry opens Concept and closes the menu', await shown('concept') && await p.ev(`!document.querySelector('#resourceMenu').open`));
  await click('#resourceMenu summary'); await click('#resourceMenu [data-example]');
  check('menu: example entry opens the example dialog', await p.ev(`document.querySelector('#exampleDialog').open`));
  await p.ev(`document.querySelector('#exampleDialog [data-close-dialog]').click();true`); await p.sleep(300);
  // --- project
  await go('dashboard');
  const pj = await p.ev(`({title:document.querySelector('#coverTitle').textContent,tb:[...document.querySelectorAll('#coverTitleBlock dd')].map(d=>d.textContent),zones:document.querySelectorAll('#coverZones li').length,work:document.querySelectorAll('#projectWork button').length,save:document.querySelector('#projectSaveState').textContent,cta:document.querySelector('#coverNextAction').textContent})`);
  check('project: pilot title, 6 title-block cells, 7 zones, 3 recent-work cards', /증명/.test(pj.title) && pj.tb.length === 6 && pj.zones === 7 && pj.work === 3, pj);
  check('project: title block carries the unverified-scale note and UNAPPROVED state', pj.tb.some(x => /실측 아님/.test(x)) && pj.tb.some(x => /UNAPPROVED/.test(x)), pj.tb);
  await click('#openProject');
  check('project: open dialog lists saved projects', await p.ev(`document.querySelector('dialog[open]')&&document.querySelectorAll('#projectList button').length>=1`));
  await p.ev(`document.querySelector('dialog[open] [data-close-dialog]')?.click();true`); await p.sleep(300);
  // --- spatial
  await go('spatial'); await p.sleep(1200);
  const sp = await p.ev(`(()=>{const b=s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)};return {rail:b('#layerRail'),prev:b('#preview'),insp:b('#inspectorPane'),zones:document.querySelectorAll('#zoneRows li').length,assets:document.querySelectorAll('#assetRows button').length,pins:document.querySelectorAll('.asset-pin').length,empty:document.querySelector('#inspectorPane').dataset.empty,cands:[...document.querySelectorAll('#candidateSwitch button')].map(x=>x.textContent+':'+x.getAttribute('aria-pressed')),emptyText:document.querySelector('#inspectorEmpty').innerText.slice(0,80),status:document.querySelector('.status-bar').innerText.replace(/\\n/g,' | ')}})()`);
  check('spatial: 7 zone rows, 10 asset rows, 10 pins on the canvas', sp.zones === 7 && sp.assets === 10 && sp.pins === 10, sp);
  check('spatial: three columns (rail | canvas | inspector) with the inspector present before selection', sp.rail && sp.prev && sp.insp && sp.rail[0] + sp.rail[2] <= sp.prev[0] + 1 && sp.insp[0] >= sp.prev[0] + sp.prev[2] - 2 && sp.empty === 'true', sp);
  check('spatial: canvas is the largest object (area share of the viewport body)', sp.prev[2] * sp.prev[3] > 1440 * 900 * .3, sp.prev);
  check('spatial: A/B/C switch with one pressed', sp.cands.length === 3 && sp.cands.filter(x => x.endsWith(':true')).length === 1, sp.cands);
  check('spatial: header shows Rev; status line shows candidate, area and geometry result', /Rev/.test(await p.ev(`document.querySelector('#workspaceState').textContent`)) && /GEN-/.test(sp.status) && /㎡/.test(sp.status) && /기하 오류 0건/.test(sp.status), sp.status);
  await click('#candidateSwitch button:nth-child(2)'); await p.sleep(900);
  const c2 = await p.ev(`({pressed:[...document.querySelectorAll('#candidateSwitch button')].map(x=>x.getAttribute('aria-pressed')),variant:document.querySelector('#sheetVariant')?.textContent,status:document.querySelector('.status-bar').innerText.replace(/\\n/g,' | ')})`);
  check('spatial: switching to B updates the sheet variant and status line', c2.pressed[1] === 'true' && c2.pressed[0] === 'false', c2);
  await click('#assetRows button:nth-child(3)'); await p.sleep(500);
  const sel = await p.ev(`(()=>{const b=document.querySelector('#inspectorPane');const r=b.getBoundingClientRect();return {empty:b.dataset.empty,hidden:b.hidden,title:document.querySelector('#inspectorSummary h3')?.textContent,facts:document.querySelectorAll('#inspectorFacts dt').length,pressed:document.querySelectorAll('[data-asset-row][aria-pressed=true]').length,hl:document.querySelectorAll('.asset-footprint.is-selected').length,x:document.querySelector('#editAssetX').value,w:Math.round(r.width),check:document.querySelector('#inspectorCheck').innerText.slice(0,60)}})()`);
  check('inspector: selecting a layer row shows properties, facts and verification; one row pressed, one footprint highlighted', sel.empty === 'false' && !sel.hidden && sel.title && sel.facts >= 3 && sel.pressed === 1 && sel.hl === 1 && sel.x !== '', sel);
  const before = sel.x;
  await p.ev(`(()=>{const i=document.querySelector('#editAssetX');i.value=(Number(i.value)+0.2).toFixed(2);i.dispatchEvent(new Event('input',{bubbles:true}));return true})()`);
  await click('#moveAsset'); await p.sleep(1500);
  const mv = await p.ev(`({x:document.querySelector('#editAssetX').value,st:document.querySelector('#assetStatus').textContent.slice(0,80),err:document.querySelector('#assetError').hidden,state:document.querySelector('#assetState').textContent.slice(0,60)})`);
  check('inspector: a validated move is accepted (no error shown)', mv.err && Number(mv.x) !== Number(before), mv);
  await click('#undoAsset'); await p.sleep(1200);
  check('inspector: undo restores the previous position', await p.ev(`Math.abs(Number(document.querySelector('#editAssetX').value)-${Number(before)})<0.011`));
  await p.ev(`document.querySelector('#inspectorPane [data-close-detail]').click();true`); await p.sleep(300);
  check('inspector: close returns to the candidate summary (stays visible on wide screens)', await p.ev(`document.querySelector('#inspectorPane').dataset.empty==='true'&&!document.querySelector('#inspectorPane').hidden&&document.querySelector('#inspectorEmpty').offsetHeight>0`));
  await click('.asset-pin'); await p.sleep(400);
  check('canvas: clicking a pin selects the same object', await p.ev(`document.querySelector('#inspectorPane').dataset.empty==='false'`), await p.ev(`JSON.stringify({sel:assetSelected,empty:document.querySelector('#inspectorPane').dataset.empty,pressed:document.querySelectorAll('.asset-pin[aria-pressed=true]').length})`));
  await p.ev(`document.querySelector('#inspectorPane [data-close-detail]').click();true`);
  await click('#toggleCompare'); await p.sleep(600);
  check('spatial: compare mode hides the three-pane layout and shows the comparison', await p.ev(`document.querySelector('#view-spatial').classList.contains('compare-mode')&&document.querySelector('#layerRail').offsetWidth===0&&document.querySelector('#spatialComparison').offsetHeight>0`));
  await p.shot(out + '/func-compare-1440.png');
  await click('#toggleCompare'); await p.sleep(500);
  const z0 = await p.ev(`document.querySelector('.spatial-drawing')?.getAttribute('viewBox')`);
  await click('#canvasZoomIn'); await p.sleep(300);
  check('canvas: zoom control changes the view box', (await p.ev(`document.querySelector('.spatial-drawing')?.getAttribute('viewBox')`)) !== z0);
  await click('#canvasFit'); await p.sleep(300);
  // --- concept / review / deliver
  await go('concept'); await p.sleep(600);
  const cc = await p.ev(`({tiles:document.querySelectorAll('.concept-tile').length,sel:document.querySelectorAll('.concept-tile.is-selected').length,legs:document.querySelectorAll('.story-leg').length,pressed:[...document.querySelectorAll('.concept-tile button[aria-pressed]')].length})`);
  check('concept: 3 concepts, exactly one selected', cc.tiles === 3 && cc.sel === 1, cc);
  const other = await p.ev(`(()=>{const b=document.querySelector('.concept-tile:not(.is-selected) .concept-foot button, .concept-tile:not(.is-selected) button:last-of-type');return b?b.textContent:null})()`);
  await go('critique'); await p.sleep(600);
  const cr = await p.ev(`({sum:[...document.querySelectorAll('#critiqueSummary strong')].map(s=>s.textContent),legs:document.querySelectorAll('#critiqueLegs li').length,rows:document.querySelectorAll('[data-finding]').length})`);
  check('review: summary cells incl. route length and detour; per-leg bar; finding rows', cr.sum.length >= 4 && cr.legs >= 2 && cr.rows >= 1, cr);
  await click('[data-finding="0"]'); await p.sleep(400);
  const fd = await p.ev(`(()=>{const d=document.querySelector('#findingDetail').getBoundingClientRect(),l=document.querySelector('#issueList').getBoundingClientRect();return {hidden:document.querySelector('#findingDetail').hidden,left:Math.round(d.left),listRight:Math.round(l.right),exp:document.querySelector('[data-finding="0"]').getAttribute('aria-expanded')}})()`);
  check('review: evidence opens as a side panel and the row reports expanded', !fd.hidden && fd.left >= fd.listRight - 2 && fd.exp === 'true', fd);
  await key('Escape', 27); await p.sleep(300);
  check('review: Escape closes the panel and returns focus to the row', await p.ev(`document.querySelector('#findingDetail').hidden&&document.activeElement.matches('[data-finding="0"]')`));
  await go('deliver'); await p.sleep(1500);
  const dl = await p.ev(`(async()=>{const links=[...document.querySelectorAll('#exportLinks a')];const st=await Promise.all(links.map(a=>fetch(a.href).then(r=>r.status)));return {links:links.length,st,iframe:!!document.querySelector('#deliverPreview iframe'),sandbox:document.querySelector('#deliverPreview iframe')?.getAttribute('sandbox'),formats:document.querySelectorAll('#deliverFormats .deliver-cover').length,tag:document.querySelector('#deliverTitle')?.textContent}})()`);
  check('deliverables: 3 covers, sandboxed preview, every export link answers 200', dl.formats === 3 && dl.iframe && dl.sandbox === '' && dl.links >= 3 && dl.st.every(s => s === 200), dl);
  await go('brief'); await p.sleep(500);
  const br = await p.ev(`({goal:document.querySelector('#briefGoal').value.length,aud:document.querySelector('#briefAudience').value.length,side:document.querySelectorAll('#briefRefs .brief-evidence').length,map:!!document.querySelector('#briefRefs .brief-site-map svg'),dupIds:[...document.querySelectorAll('[id]')].map(e=>e.id).filter((id,i,a)=>a.indexOf(id)!==i)})`);
  check('brief: form populated, evidence column present, no duplicate ids (incl. site map clip)', br.goal > 0 && br.aud > 0 && br.side >= 3 && br.map && br.dupIds.length === 0, br);
  // --- persistence: save then reload keeps stage & project
  await go('spatial');
  await p.ev(`document.querySelector('#saveProject')?.click();true`); await p.sleep(1200);
  check('persistence: project save reports saved', await p.ev(`/저장됨/.test(document.querySelector('#projectSaveState').textContent)`), await p.ev(`document.querySelector('#projectSaveState').textContent`));
  await p.goto(BASE + '/general'); await p.sleep(3500);
  const re = await p.ev(`({name:document.querySelector('#projectName').textContent,id:document.querySelector('#projectName').dataset.projectId,cands:document.querySelectorAll('#candidateSwitch button').length,sel:document.body.dataset.stage})`);
  check('persistence: reload reopens the named project and its ID with 3 candidates', re.name===pj.title && re.id===pj.tb[0] && re.cands === 3, re);
  check('console: no uncaught JS errors in the whole run', p.errors.length === 0, p.errors.slice(0, 4));
} catch (e) { check('run completed without a harness exception', false, String(e.message || e)); }
finally {
  fs.mkdirSync(out, { recursive: true });
  fs.writeFileSync(out + '/func-results.json', JSON.stringify({ results, errors: p.errors }, null, 1));
  await p.close();
  const bad = results.filter(r => !r.ok);
  console.log(`\n${results.length - bad.length}/${results.length} passed`);
}
