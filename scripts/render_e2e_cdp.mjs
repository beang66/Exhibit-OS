/* PJT-011 E4 browser E2E (Chrome DevTools protocol, no extra dependency).
   Start the app + a headless Chrome first, e.g.
     python -m uvicorn app:app --port 8791
     chrome --headless=new --remote-debugging-port=9334 --user-data-dir=<scratch> about:blank
   then: BASE=http://127.0.0.1:8791 CDP=http://127.0.0.1:9334 OUT=<scratch dir> node scripts/render_e2e_cdp.mjs
   Flow: generate a candidate -> default drawing set (no render, existing 4 + JSON) -> same set with render on ->
   thumbnails load -> real download clicks -> SHA-256 of every file equals what the panel shows. Synthetic example only. */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const base = process.env.BASE || 'http://127.0.0.1:8791';
const root = process.env.CDP || 'http://127.0.0.1:9334';
const out = process.env.OUT || '.';
const PRESET = process.env.PRESET || 'draft';  // draft = Workbench 1280x720, standard = EEVEE 1920x1080
const SIZE = PRESET === 'draft' ? [1280, 720] : [1920, 1080];
const dl = path.join(out, 'downloads');
fs.mkdirSync(dl, { recursive: true });
const tabs = await (await fetch(root + '/json/list')).json();
const page = tabs.find(t => t.url === 'about:blank' && t.webSocketDebuggerUrl) ||
  await (await fetch(root + '/json/new?about:blank', { method: 'PUT' })).json();
const socket = new WebSocket(page.webSocketDebuggerUrl);
const pending = new Map(); let serial = 0; const errors = [];
socket.addEventListener('message', event => {
  const msg = JSON.parse(event.data);
  if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails?.exception?.description || JSON.stringify(msg.params.exceptionDetails));
  if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') errors.push('console.error: ' + msg.params.args.map(a => a.value ?? a.description).join(' '));
  if (msg.id && pending.has(msg.id)) { const { resolve, reject } = pending.get(msg.id); pending.delete(msg.id); msg.error ? reject(Error(msg.error.message)) : resolve(msg.result); }
});
await new Promise((resolve, reject) => { socket.addEventListener('open', resolve, { once: true }); socket.addEventListener('error', reject, { once: true }); });
const cmd = (method, params = {}) => new Promise((resolve, reject) => { const id = ++serial; pending.set(id, { resolve, reject }); socket.send(JSON.stringify({ id, method, params })); });
const evaljs = async expression => {
  const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result?.value;
};
async function wait(assertion, label, timeout = 90000) {
  const start = Date.now();
  while (Date.now() - start < timeout) { let ok = false; try { ok = await evaljs(assertion); } catch { } if (ok) return ok; await new Promise(r => setTimeout(r, 200)); }
  throw Error('UI timeout: ' + label + ' / ' + JSON.stringify(errors));
}
const assert = (p, m) => { if (!p) throw Error(m); };
const shot = async name => { fs.writeFileSync(path.join(out, name), Buffer.from((await cmd('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false })).data, 'base64')); };
const sha = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
// Evidence screenshots must show the panel they are named after: scroll the element to the top of the viewport, require it to be
// (mostly) inside the viewport, then shoot. A second, clipped shot of just that element is always taken as well.
const shotOf = async (name, selector, label, minVisible = 0.6, tall = 0) => {
  if (tall) await cmd('Emulation.setDeviceMetricsOverride', { width: 1440, height: tall, deviceScaleFactor: 1, mobile: false });  // tall viewport: whole panel incl. thumbnails in one screenshot
  // The workbench re-parents the export panel asynchronously and may keep a hidden twin: always pick the first *visible* match and
  // retry until the box is stable and in view (instead of shooting a stale layout).
  const probe = `(()=>{const e=[...document.querySelectorAll(${JSON.stringify(selector)})].find(x=>x.getClientRects().length&&x.getBoundingClientRect().width>8);if(!e)return null;
    e.scrollIntoView({block:'start'});for(const s of [document.scrollingElement,...document.querySelectorAll('*')])if(s.scrollTop>12&&s.scrollHeight>s.clientHeight)s.scrollTop-=12;
    const r=e.getBoundingClientRect();return {top:Math.round(r.top),bottom:Math.round(r.bottom),height:Math.round(r.height),width:Math.round(r.width),viewportH:innerHeight,
      x:Math.max(0,r.left+scrollX),y:Math.max(0,r.top+scrollY),visibleFrac:Math.max(0,Math.min(r.bottom,innerHeight)-Math.max(r.top,0))/Math.max(1,Math.min(r.height,innerHeight))}})()`;
  let place = null, last = '';
  for (let i = 0; i < 12; i++) {
    await evaljs("(()=>{const v=document.querySelector('#view-deliver');if(v&&v.hidden&&typeof showWorkbench==='function')showWorkbench('deliver');return true})()");  // the workbench may have navigated back to Spatial after generation
    place = await evaljs(probe);
    const key = JSON.stringify(place);
    if (place && place.visibleFrac > minVisible && key === last) break;  // same box twice in a row => layout settled
    last = key; await new Promise(r => setTimeout(r, 350));
  }
  assert(place && place.visibleFrac > minVisible, `${label}: ${selector} is not in the viewport for the screenshot: ${JSON.stringify(place)}`);
  // thumbnails must be decoded and painted before the shot (a screenshot taken right after layout can show empty boxes)
  const thumbs = await evaljs(`(async()=>{const imgs=[...document.querySelectorAll('img.drawing-set-thumb')];
    await Promise.all(imgs.map(i=>i.decode().catch(()=>null)));await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    return imgs.map(i=>{const r=i.getBoundingClientRect();return {complete:i.complete,w:i.naturalWidth,h:i.naturalHeight,top:Math.round(r.top),bottom:Math.round(r.bottom),
      inView:r.bottom>0&&r.top<innerHeight,rendered:Math.round(r.width)+'x'+Math.round(r.height)}})})()`);
  await new Promise(r => setTimeout(r, 300));
  await shot(name);
  const rect = { x: place.x, y: place.y, width: Math.min(place.width, 4000), height: Math.min(place.height, 4000) };
  assert(rect.width > 8 && rect.height > 8, `${label}: ${selector} has no box to clip: ${JSON.stringify(rect)}`);
  const clipName = name.replace(/\.png$/, '-panel.png');
  fs.writeFileSync(path.join(out, clipName), Buffer.from((await cmd('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { ...rect, scale: 1 } })).data, 'base64'));
  results.shots = results.shots || {};
  if (tall) await cmd('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  results.shots[name] = { selector, label, tallViewport: tall || null, place, thumbs, clip: clipName, sha256: sha(path.join(out, name)), clipSha256: sha(path.join(out, clipName)) };
};
const results = { steps: [] };
const step = (name, extra = {}) => { results.steps.push({ name, ...extra }); console.log('STEP', name, JSON.stringify(extra)); };
try {
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Page.bringToFront');
  await cmd('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: path.resolve(dl) });
  await cmd('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await cmd('Page.navigate', { url: base + '/general' });
  await wait("document.querySelector('#view-dashboard') && document.querySelector('#view-dashboard').hidden===false", 'workbench loaded');
  await evaljs("document.querySelector('[data-overview-go=brief]').click();true");
  await wait("document.querySelector('#view-brief').hidden===false", 'brief workspace opened');
  await evaljs("document.querySelector('#example').value='compact_72_brief';document.querySelector('#loadExample').click();true");
  await wait("document.querySelector('#program').value.includes('brief')", 'sample loaded');
  await evaljs("document.querySelector('#quickGenerate').click();true");
  await wait("typeof plan!=='undefined'&&plan&&plan.valid_count>=1", 'candidates generated');
  await new Promise(r => setTimeout(r, 1500));  // let the post-generation navigation settle, then open Deliver (the drawing-set panel lives there)
  await evaljs("showWorkbench('deliver');true");
  await wait("document.querySelector('#drawingSheetForm')&&!document.querySelector('#drawingSheetForm fieldset').disabled", 'drawing form enabled');
  // Present is not enough: the form and the render option must actually be visible (the workbench finishes moving the
  // export panel into the Deliver view asynchronously right after generation, so poll instead of asserting once).
  try {
    await wait("(()=>{const v=document.querySelector('#view-deliver');if(v&&v.hidden)showWorkbench('deliver');return document.querySelector('#drawingSheetForm').offsetParent!==null&&document.querySelector('[data-render-toggle]').offsetParent!==null})()", 'drawing form visible in Deliver view', 15000);
  } catch (err) {
    throw Error(err.message + ' ' + JSON.stringify(await evaljs(`(()=>{let e=document.querySelector('[data-render-toggle]'),why=[];for(;e;e=e.parentElement){const cs=getComputedStyle(e);if(cs.display==='none'||e.hidden)why.push(e.tagName+'#'+e.id+'.'+e.className+' display='+cs.display+' hidden='+e.hidden)}
      return {why,views:[...document.querySelectorAll('[id^=view-]')].map(v=>v.id+':'+(v.hidden?'hidden':'shown')),w:innerWidth,h:innerHeight}})()`)));
  }
  for (const [n, v] of [['ax', 0], ['ay', 4], ['bx', 9], ['by', 4]]) await evaljs(`(()=>{const e=document.querySelector('#drawing-${n}');e.value='${v}';e.dispatchEvent(new Event('input',{bubbles:true}));return true})()`);
  await wait("document.querySelector('[data-blender-status]').textContent.includes('Blender 사용 가능')", 'blender status');
  await wait("document.querySelector('[data-render-preset]').options.length>=2&&!document.querySelector('[data-render-preset]').disabled", 'render presets loaded');
  const ui = await evaljs(`(()=>{const t=document.querySelector('[data-render-toggle]'),s=document.querySelector('[data-render-preset]');
    return {checked:t.checked,options:[...s.options].map(o=>o.value+':'+o.textContent),selected:s.value,
      labelFor:document.querySelector('label[for=drawingRenderToggle]')!==null,presetLabel:document.querySelector('label[for=drawingRenderPreset]')!==null}})()`);
  assert(ui.checked === false && ui.selected === 'draft' && ui.options.length === 2 && ui.labelFor && ui.presetLabel, 'render option defaults wrong: ' + JSON.stringify(ui));
  step('render option default off, presets loaded from API', ui);
  await shotOf('01-form-render-option-1440.png', '#drawingSheetForm', 'drawing-set form with render option (Deliver)');

  // 1) default flow must be exactly the pre-existing 4 + JSON, no render rows
  await evaljs("document.querySelector('[data-drawing-set-run=full]').click();true");
  await wait("document.querySelector('[data-drawing-set-result]')&&!document.querySelector('[data-drawing-set-result]').hidden&&document.querySelectorAll('[data-drawing-set-result] .drawing-set-files li').length>0", 'default set done');
  const base4 = await evaljs("[...document.querySelectorAll('[data-drawing-set-result] .drawing-set-files li b')].map(b=>b.textContent)");
  assert(base4.length === 4 && !base4.some(x => x.includes('렌더')), 'default set must keep 4 files without render: ' + JSON.stringify(base4));
  assert(await evaljs("document.querySelectorAll('.drawing-set-thumb').length===0&&!document.querySelector('[data-drawing-set-result]').textContent.includes('원본 객체 불변')"), 'no render summary expected');
  step('default drawing set unchanged (4 files, no render)', { files: base4 });
  await shotOf('02-default-set-1440.png', '[data-drawing-set-result]', 'default drawing set, 4 files, no render');

  // 2) render on
  await evaljs("document.querySelector('[data-render-toggle]').click();true");
  if (PRESET !== 'draft') await evaljs(`(()=>{const s=document.querySelector('[data-render-preset]');s.value='${PRESET}';s.dispatchEvent(new Event('change',{bubbles:true}));return s.value})()`);
  assert(await evaljs("document.querySelector('[data-render-preset]').value") === PRESET, 'render preset not selected: ' + PRESET);
  assert(await evaljs("document.querySelector('[data-render-toggle]').checked"), 'toggle did not check');
  const t0 = Date.now();
  await evaljs("document.querySelector('[data-drawing-set-run=full]').click();true");
  await wait("document.querySelector('[data-drawing-set-status]').textContent.includes('렌더 4장')||document.querySelector('[data-drawing-set-result]').textContent.includes('원본 객체 불변')", 'render started');
  await wait("document.querySelector('[data-drawing-set-result]').textContent.includes('원본 객체 불변')&&document.querySelectorAll('.drawing-set-thumb').length===4", 'render set done', 180000);
  const seconds = (Date.now() - t0) / 1000;
  await evaljs("document.querySelector('.drawing-set-thumb').scrollIntoView({block:'center'});true");
  try {
    await wait(`[...document.querySelectorAll('.drawing-set-thumb')].every(i=>i.complete&&i.naturalWidth===${SIZE[0]}&&i.naturalHeight===${SIZE[1]})`, 'thumbnails loaded '+SIZE.join('x'), 20000);
  } catch (err) {
    throw Error(err.message + ' states=' + JSON.stringify(await evaljs("[...document.querySelectorAll('.drawing-set-thumb')].map(i=>({c:i.complete,w:i.naturalWidth,src:i.currentSrc,attr:i.getAttribute('src'),top:Math.round(i.getBoundingClientRect().top),disp:getComputedStyle(i).display,parent:i.parentElement.outerHTML.slice(0,200),resultHidden:document.querySelector('[data-drawing-set-result]').hidden,hiddenAncestor:(()=>{for(let e=i;e;e=e.parentElement){const cs=getComputedStyle(e);if(cs.display==='none'||e.hidden)return e.tagName+'#'+e.id+'.'+e.className+' display='+cs.display+' hidden='+e.hidden}return null})(),activeView:[...document.querySelectorAll('[id^=view-]')].filter(v=>!v.hidden).map(v=>v.id)}))")));
  }
  const panel = await evaljs(`(()=>{const r=document.querySelector('[data-drawing-set-result]');
    return {text:r.innerText,files:[...r.querySelectorAll('.drawing-set-files li')].map(li=>({label:li.querySelector('b').textContent,
      name:li.querySelector('.filename').textContent,sha:li.querySelector('code.sha').textContent,href:li.querySelector('a.btn').getAttribute('href'),
      dl:li.querySelector('a.btn').getAttribute('download'),thumb:!!li.querySelector('img.drawing-set-thumb'),alt:li.querySelector('img')?.alt||''})),
      overflowX:document.documentElement.scrollWidth>innerWidth}})()`);
  assert(panel.files.length === 9, 'expected 9 non-source files (4 base + 4 render + styled blend): ' + panel.files.length);
  assert(PRESET === 'draft' ? (panel.text.includes('Workbench') || panel.text.includes('초안')) : (panel.text.includes('EEVEE') || panel.text.includes('표준')), 'render summary missing preset ' + PRESET);
  assert(panel.text.includes('원본 객체 불변') && panel.text.includes('✓') && panel.text.includes('평면'), 'immutability/flat statement missing');
  assert(panel.text.includes('승인 아님'), 'approval notice missing');
  assert(panel.files.filter(f => f.thumb).length === 4 && panel.files.filter(f => f.thumb).every(f => f.alt.includes('미리보기')), 'thumbnail alt text missing');
  assert(!panel.overflowX, 'horizontal overflow at 1440');
  step('render set generated in UI', { seconds, files: panel.files.map(f => f.label) });
  await evaljs("document.querySelector('[data-drawing-set-result]').scrollIntoView({block:'start'});true");
  await shotOf('03-render-result-1440.png', '[data-drawing-set-result]', 'render result with 4 thumbnails', 0.6, 2600);

  // 3) real downloads of every file via the visible links + SHA-256 compare with the panel
  const got = [];
  for (const f of panel.files) {
    const before = new Set(fs.readdirSync(dl));
    await evaljs(`[...document.querySelectorAll('[data-drawing-set-result] a.btn')].find(a=>a.getAttribute('href')==='${f.href}').click();true`);
    let file = null;
    for (let i = 0; i < 150 && !file; i++) {
      await new Promise(r => setTimeout(r, 200));
      file = fs.readdirSync(dl).find(n => !before.has(n) && !n.endsWith('.crdownload'));
    }
    assert(file, 'download did not land: ' + f.label);
    const actual = sha(path.join(dl, file));
    assert(file === f.dl, `filename mismatch ${file} vs ${f.dl}`);
    assert(actual === f.sha, `SHA mismatch for ${f.label}: ${actual} vs ${f.sha}`);
    got.push({ label: f.label, file, sha256: actual, bytes: fs.statSync(path.join(dl, file)).size });
  }
  const pngs = got.filter(g => g.file.endsWith('.png'));
  assert(pngs.length === 4 && pngs.every(g => fs.readFileSync(path.join(dl, g.file)).subarray(0, 8).toString('hex') === '89504e470d0a1a0a'), 'PNG signature');
  step('9 files downloaded by clicking the visible links; SHA-256 equals panel', { got });

  // 4) narrow viewport: layout and no overflow
  await cmd('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await new Promise(r => setTimeout(r, 400));
  await evaljs("document.querySelector('[data-render-options]').scrollIntoView({block:'start'});true");
  const narrow = await evaljs(`(()=>({overflowX:document.documentElement.scrollWidth>innerWidth,thumbMax:Math.max(...[...document.querySelectorAll('.drawing-set-thumb')].map(i=>i.getBoundingClientRect().right)),vw:innerWidth}))()`);
  assert(!narrow.overflowX && narrow.thumbMax <= narrow.vw, 'narrow layout overflow: ' + JSON.stringify(narrow));
  await shotOf('04-form-render-option-390.png', '[data-render-options]', 'render option block 390px', 0.25);
  await evaljs("document.querySelector('[data-drawing-set-result]').scrollIntoView({block:'start'});true");
  await shotOf('05-render-result-390.png', '[data-drawing-set-result]', 'render result 390px (tall panel: top part in view, whole panel in the clipped shot)', 0.25);
  step('390px layout without horizontal overflow', narrow);
  await cmd('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

  // 5) API refusal surfaces readable in UI? (render without blend is not reachable from UI; check the API directly from the page)
  const refuse = await evaljs(`(async()=>{const v=document.querySelector('#drawingSheetForm [name=version]').value;const id=selected;
    const r=await fetch('/api/general/candidates/'+encodeURIComponent(id)+'/drawing-set',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({version:v,ax:0,ay:4,bx:9,by:4,include_blend:false,include_render:true})});return {status:r.status,body:await r.json()}})()`);
  assert(refuse.status === 422 && refuse.body.detail.code === 'RENDER_NEEDS_BLEND', 'render without blend must be refused');
  step('render without BLEND refused with 422 RENDER_NEEDS_BLEND');
  assert(errors.length === 0, 'browser errors: ' + JSON.stringify(errors));
  const s2 = results.shots['02-default-set-1440.png'], s3 = results.shots['03-render-result-1440.png'];
  assert(s2.sha256 !== s3.sha256 && s2.clipSha256 !== s3.clipSha256, '02 (default set) and 03 (render result) screenshots must differ: ' + JSON.stringify({ s2: s2.sha256, s3: s3.sha256 }));
  assert(s3.place.height > s2.place.height, 'render result panel must be taller than the default set panel (thumbnails + 5 more rows)');
  results.activeViews = await evaljs("[...document.querySelectorAll('[id^=view-]')].filter(v=>!v.hidden).map(v=>v.id)");
  results.errors = errors.length; results.downloads = got; results.render_seconds_ui = seconds;
  fs.writeFileSync(path.join(out, 'e2e-result.json'), JSON.stringify(results, null, 2));
  console.log('RENDER_E2E_OK ' + JSON.stringify({ steps: results.steps.length, errors: errors.length, seconds }));
} finally {
  await cmd('Page.close').catch(() => { });
  socket.close();
}
