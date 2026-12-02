/* No extra browser dependency: Chrome's built-in local DevTools protocol. */
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
const root=process.env.EXO_CDP_URL||'http://127.0.0.1:9222';
const studio=process.env.EXO_STUDIO_URL||'http://127.0.0.1:8765/general';
const after=process.env.EXO_QA_OUTPUT||'workspace';
fs.mkdirSync(after,{recursive:true});
const tabs=await (await fetch(root+'/json/list')).json();
const page=tabs.find(t=>t.url==='about:blank'&&t.webSocketDebuggerUrl)||
 await (await fetch(root+'/json/new?about:blank',{method:'PUT'})).json();
if(!page.webSocketDebuggerUrl)throw new Error('No temporary QA page');
const socket=new WebSocket(page.webSocketDebuggerUrl);
const pending=new Map(),frames=new Map();let serial=0,errors=[];
socket.addEventListener('message',event=>{
 const msg=JSON.parse(event.data);
 if(msg.method==='Target.attachedToTarget'&&msg.params.targetInfo.type==='iframe')frames.set(msg.params.targetInfo.targetId,msg.params.sessionId);
 if(msg.method==='Target.detachedFromTarget')for(const [id,session] of frames)if(session===msg.params.sessionId)frames.delete(id);
 if(msg.method==='Runtime.exceptionThrown')errors.push(msg.params.exceptionDetails?.exception?.description||JSON.stringify(msg.params.exceptionDetails));
 if(msg.id&&pending.has(msg.id)){
  const {resolve,reject}=pending.get(msg.id);pending.delete(msg.id);
  msg.error?reject(Error(msg.error.message)):resolve(msg.result);
 }
});
await new Promise((resolve,reject)=>{socket.addEventListener('open',resolve,{once:true});socket.addEventListener('error',reject,{once:true})});
const cmd=(method,params={},sessionId)=>new Promise((resolve,reject)=>{
 const id=++serial;pending.set(id,{resolve,reject});
 socket.send(JSON.stringify({id,method,params,sessionId}));
});
const evaljs=async(expression,sessionId,contextId)=>{
 const r=await cmd('Runtime.evaluate',{expression,contextId,awaitPromise:true,returnByValue:true},sessionId);
 if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
 return r.result?.value;
};
async function wait(assertion,label,timeout=18000,sessionId){
 const start=Date.now();
 while(Date.now()-start<timeout){
  let ok=false;try{ok=await evaljs(assertion,sessionId)}catch{}
  if(ok)return ok;
  await new Promise(r=>setTimeout(r,150));
 }
 throw Error('UI timeout: '+label+' / '+JSON.stringify(errors));
}
const assert=(p,m)=>{if(!p)throw Error(m)};
const click=sel=>evaljs(`document.querySelector(${JSON.stringify(sel)}).click();true`);
const go=stage=>click(`#workflowNav [data-stage=${stage}]`);
const capture=async name=>fs.writeFileSync(path.join(after,name+'.png'),Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
const key=async(key,windowsVirtualKeyCode)=>{
 for(const type of ['keyDown','keyUp'])await cmd('Input.dispatchKeyEvent',{type,key,code:key,windowsVirtualKeyCode,text:type==='keyDown'&&key==='Enter'?'\r':''});
};
const tap=async selector=>{
 const {x,y}=await evaljs(`(()=>{const r=document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);
 await cmd('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
 await cmd('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
};
const noToast=()=>wait("!document.querySelector('.toast')",'notification queue dismissed');
const review={},evidence={};
function recordEvidence(name,value){evidence[name]=value;console.log(name+' '+JSON.stringify(value))}
async function projectFidelity(){
 await go('dashboard');
 await evaljs("new Promise(r=>setTimeout(()=>r(true),400))");// border-color transitions settle
 const m=await evaljs(`(()=>{
  const el=s=>document.querySelector(s),box=s=>{const r=el(s).getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)};
  return {header:box('.product-header'),status:box('.status-bar'),title:box('#coverTitle'),next:box('.cover-next-card'),
   cta:box('#coverNextAction'),plan:box('.project-plan'),lead:box('.project-lead'),tb:box('#coverTitleBlock'),work:box('#projectWork'),
   type:parseFloat(getComputedStyle(el('#coverTitle')).fontSize),paper:getComputedStyle(el('.workspace')).backgroundColor,
   navInHeader:el('.product-header').contains(el('#workflowNav')),rail:!!el('.project-rail'),
   ctaInLead:el('.project-lead').contains(el('#coverNextAction')),headerBg:getComputedStyle(el('.product-header')).backgroundColor,
   activeTab:getComputedStyle(el('#workflowNav [aria-selected=true]')).borderBottomColor,cells:document.querySelectorAll('#coverTitleBlock>div').length};
 })()`);
 assert(m.header[3]===62&&m.navInHeader&&!m.rail&&m.paper==='rgb(250, 250, 250)'&&m.headerBg==='rgb(16, 16, 18)', 'Desktop: 62px ink header carries the navigation, no left rail, neutral paper: '+JSON.stringify(m));
 assert(m.status[3]===34&&m.status[1]+m.status[3]<=900&&m.activeTab==='rgb(195, 185, 165)', 'Desktop: 34px status line inside the viewport, active tab marked with the beige rule: '+JSON.stringify(m));
 assert(m.plan[0]===36&&m.type===36&&m.ctaInLead&&m.cta[3]>=44&&m.cells===6, 'D2 Project: 36px page inset, 36px title, working next action in the lead column, six-cell title block: '+JSON.stringify(m));
 assert(m.lead[0]===m.plan[0]+m.plan[2]+24&&m.plan[1]===m.lead[1]&&m.tb[1]>=m.plan[1]+m.plan[3]-2&&m.work[0]>=m.lead[0]&&m.work[1]>m.cta[1]+m.cta[3], 'D2 Project: lead column beside the drawing sheet, title block under it, recent work after: '+JSON.stringify(m));
 const numbering=await evaljs(`(()=>{
   const fixture={site:{obstacles:[{id:'같음'},{id:String.fromCodePoint(0xe000)}]},assets:[{id:String.fromCodePoint(0x10000)},{id:'같음'}]};
   const before=JSON.stringify(fixture),numbers=entityDisplayNumbers(fixture);
   return {labels:[...fixture.site.obstacles,...fixture.assets].map(row=>numbers.get(row)),unchanged:before===JSON.stringify(fixture)};
 })()`);
 assert(numbering.unchanged&&numbering.labels.join(',')==='01,03,04,02','Exhibit numbers must preserve cross-kind ties, Unicode code-point order and source arrays');
 assert(await evaljs("document.querySelector('#projectWork [data-overview-go=spatial] img').src.startsWith('data:image/svg+xml')"),'Spatial work task must use a candidate preview');
 const sheet=await evaljs(`(()=>{
   const model=structuredClone(assetModel),read=()=>new DOMParser().parseFromString(
     decodeURIComponent(candidateThumbnail(model,{detail:true,zoneLabels:'id'}).split(',')[1]),'image/svg+xml');
   model.site.status='assumed_not_surveyed';
   const dimensions=read().querySelectorAll('.plan-dimensions text').length;
   model.site.status='drawing_imported_unverified';model.zones[0].role='partner';
   const imported=read();
   return {dimensions,importedDimensions:imported.querySelectorAll('.plan-dimensions').length,
     partner:!!imported.querySelector('[data-access-role=partner]')};
 })()`);
 assert(sheet.dimensions===2&&sheet.importedDimensions===0&&sheet.partner,'Candidate sheet must derive dimensions only for an assumed site and mark explicit access roles');
 recordEvidence('PROJECT_FIDELITY',{...m,sheet});
}
async function approvedLayout(){
 await projectFidelity();
 const failures=[];
 const geometry=async(assertion,message)=>{
  if(!await evaljs(`(()=>{const box=s=>document.querySelector(s).getBoundingClientRect();return (${assertion})})()`))failures.push(message);
 };
 await go('dashboard');
 await geometry(`box('.product-header').left===0&&box('.product-header').width===document.documentElement.clientWidth&&box('#workflowNav').bottom<=box('.product-header').bottom&&box('.status-bar').height===34`, 'Desktop: header spans the width and holds the navigation; status line is 34px');
 await geometry(`box('.project-lead').left===box('.project-plan').right+24&&box('#coverTitleBlock').top>=box('.project-plan').bottom-2&&box('#projectWork').top>box('#coverNextAction').bottom`, 'D2 Project: drawing sheet beside the lead column, work below');
 await go('brief');
 await geometry(`box('#briefForm').right<=box('#briefRefs').left&&box('#briefForm').width>=560&&box('#briefRefs').width>=300&&box('#briefRefs').top<=box('#briefForm').top+8`, 'D2 Brief: working form with the evidence column beside it');
 await go('concept');
 await geometry(`box('.concept-tile.is-selected').width>box('.concept-tile:not(.is-selected)').width*1.5&&box('.concept-tile:not(.is-selected)').top>=box('.concept-tile.is-selected').bottom-2`, 'D2 Concept: selected concept first and widest, alternatives below');
 await go('spatial');
 await geometry(`box('#layerRail').width===212&&box('#layerRail').right<=box('#preview').left&&box('#inspectorPane').width===288&&box('#inspectorPane').left>=box('#preview').right-2&&box('#preview').width>box('#view-spatial').width*.55&&box('#preview').height>=420&&box('.status-bar').top>=box('#spatialLayout').bottom-1&&box('#candidates').top>box('#preview').top`, 'D2 Spatial: layers | canvas | inspector in one viewport, canvas largest, inspector present without a selection');
 await go('critique');
 await click('[data-finding="0"]');
 await geometry(`box('#findingDetail').left>=box('#issueList').right-2&&box('#findingDetail').width>=280&&box('#findingDetail').top<=box('#issueList').top+box('#issueList').height`, 'D2 Critique: evidence panel is a side column beside the list');
 await noToast();await capture('critique-detail-1440');
 await key('Escape',27);
 assert(await evaljs("document.activeElement.matches('[data-finding=\"0\"][aria-expanded=false]')&&document.querySelector('#findingDetail').hidden"),'Closing the evidence panel restores focus and expanded state');
 await click('[data-finding="0"]');await click('[data-finding="0"]');
 assert(await evaljs("document.querySelector('#findingDetail').hidden"),'Activating the expanded review row again must collapse it');
 await go('deliver');
 await geometry(`box('[data-format="proposal.html"]').right<=box('[data-format="presentation.html"]').left&&box('[data-format="presentation.html"]').right<=box('[data-format="plan.svg"]').left&&box('#deliverPreview').top>box('#deliverFormats').bottom&&box('.deliver-version').bottom<=box('#deliverPreview').top+2`, 'D2 Deliverables: format selectors and current revision/action above the preview');
 await go('spatial');
 assert(!failures.length,failures.join('\n'));
 recordEvidence('APPROVED_LAYOUT',{desktop:true,workspaces:6});
}
// Measure actual keyboard focus and hit targets, not just DOM visibility.
const viewportTarget=selector=>evaljs(`(()=>{
 const el=document.querySelector(${JSON.stringify(selector)}),r=el.getBoundingClientRect();
 const header=document.querySelector('.product-header').getBoundingClientRect(),nav=document.querySelector('#workflowNav').getBoundingClientRect();
 const inHeader=el.closest('.product-header'),top=inHeader?0:Math.max(0,header.bottom),bottom=innerWidth<=760?nav.top:innerHeight;
 const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
 return {visible:r.width>0&&r.left>=0&&r.right<=innerWidth&&r.top>=top&&r.bottom<=bottom&&el.contains(hit),
  top:r.top,bottom:r.bottom,scrollTop:scrollY,headerBottom:header.bottom,limit:bottom,hit:hit?.closest('button,input,select,summary,textarea')?.id||hit?.tagName,
  focused:el===document.activeElement,expanded:el.getAttribute('aria-expanded'),ring:el.matches(':focus-visible')};
})()`);
async function edgeReviewFocus(){
 const issues=[],samples={};
 const check=(condition,label,data)=>{if(!condition)issues.push(`${label}: ${JSON.stringify(data)}`)};
 const close='#findingDetail [data-close-detail]';
 // The compact review summary now keeps the fourth row above the mobile edge.
 // Use the last finding so this still exercises expansion at the visible lower boundary.
 for(const [width,height,title] of [[390,844,'설치·운영 조건'],[1024,768,'설치·운영 조건']]){
  await cmd('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});
  await go('critique');await click('[data-pane=critiqueIssues]');await wait('!candidateBusy','Critique snapshot ready');
  const row=await evaljs(`(()=>{
   const el=[...document.querySelectorAll('[data-finding]')].find(e=>e.querySelector('b').textContent===${JSON.stringify(title)});
   el.focus({preventScroll:true});const edge=innerWidth<=760?document.querySelector('#workflowNav').getBoundingClientRect().top:innerHeight;
   window.scrollBy({top:el.getBoundingClientRect().bottom-edge+8,behavior:'instant'});return '[data-finding="'+el.dataset.finding+'"]';
  })()`);
  const start=await viewportTarget(row);
  assert(start.visible&&start.focused&&start.limit-start.bottom<=20,'Finding begins at the visible edge: '+JSON.stringify(start));
  await key('Enter',13);
  const open=await viewportTarget(close);
  const trigger=await viewportTarget(row);
  check(open.visible&&open.focused&&open.ring&&trigger.expanded==='true',width+' visible focus immediately on expansion', {open,trigger});
  await capture('critique-edge-open-'+width);
  await key('Escape',27);
  const escape=await viewportTarget(row);
  check(escape.visible&&escape.focused&&escape.ring&&escape.expanded==='false',width+' visible row restored by Escape',escape);
  await capture('critique-edge-escape-'+width);
  await key('Enter',13);await key('Enter',13);
  const closed=await viewportTarget(row);
  check(closed.visible&&closed.focused&&closed.expanded==='false',width+' visible row restored by Close',closed);
  await key('Enter',13); // Reverse Tab back to the expanded row.
  await cmd('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9,modifiers:8});
  await cmd('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9,modifiers:8});
  const repeat=await viewportTarget(row);
  check(repeat.visible&&repeat.focused&&repeat.expanded==='true',width+' reverse Tab reaches the expanded row',repeat);
  await key('Enter',13);
  const collapsed=await viewportTarget(row);
  check(collapsed.visible&&collapsed.focused&&collapsed.expanded==='false',width+' activating the same row collapses it',collapsed);
  samples[width]={start,open,escape,closed,repeat,collapsed};
  if(width===390){
   await key('Enter',13);await key('PageDown',34);
   await wait(`scrollY>${open.scrollTop}+20`,'scroll review past the top bar');
   samples.critiqueHeader=await mobileHeader('critique-scrolled-header-390');
   check(samples.critiqueHeader.visible,'390 persistent project, progress and CTA in scrolled Critique',samples.critiqueHeader);
   await key('Escape',27);
   const deepEscape=await viewportTarget(row);
   check(deepEscape.visible&&deepEscape.focused&&deepEscape.expanded==='false','390 restores row even after scrolling the expanded detail away',deepEscape);
  }
 }
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await go('critique');await wait('!candidateBusy','Current source evidence');
 const source='#planningReview [data-ref-review]';
 await evaljs(`document.querySelector('${source}').focus();true`);await key('Enter',13);
 const fields=['#sourceReviewPanel summary','#refReviewId','#refReviewVerdict','#refReviewRights','#refReviewer','#refRationale','#recordReference'];
 for(const selector of fields){
  await key('Tab',9);
  const field=await viewportTarget(selector);
  check(field.visible&&field.focused&&field.ring,'390 Tab reaches an unobscured source review field '+selector,field);
 }
 samples.sourceSubmit=await viewportTarget('#recordReference');await capture('critique-source-keyboard-390');
 await key('Escape',27);
 const sourceReturn=await viewportTarget(source);
 check(sourceReturn.visible&&sourceReturn.focused&&sourceReturn.expanded==='false','390 Esc returns from the source form to its visible trigger',sourceReturn);
 await go('brief');await key('End',35);await wait('scrollY>100','scroll down to Brief evidence');
 samples.briefHeader=await mobileHeader('brief-evidence-header-390');
 check(samples.briefHeader.visible,'390 persistent project, progress and CTA in scrolled Brief',samples.briefHeader);
 if(samples.briefHeader.visible){
  await cmd('Emulation.setTouchEmulationEnabled',{enabled:true});await tap('#quickGenerate');await cmd('Emulation.setTouchEmulationEnabled',{enabled:false});
  await wait("document.body.dataset.stage==='concept'",'sticky CTA opens next workspace');
 }
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await go('spatial');
 recordEvidence('CRITIQUE_EDGE_FOCUS',samples);
 assert(!issues.length,issues.join('\n'));
}
async function mobileHeader(name){
 const parts=await Promise.all(['#projectName','#workflowProgress','#quickGenerate'].map(viewportTarget));
 await capture(name);
 return {visible:parts.every(el=>el.visible),scrollTop:parts[0].scrollTop,barBottom:parts[0].headerBottom};
}
async function htmlPreview(format){
 const url=await evaljs("document.querySelector('#deliverPreview iframe').src");
 const expression=`(()=>{if(location.href!==${JSON.stringify(url)})return null;const drawn=e=>e.getBoundingClientRect().width>0;
  const heading=document.querySelector('h1');
  const content=${JSON.stringify(format)}==='presentation.html'?heading?.closest('.slide'):heading?.closest('.hero');
  return content&&{heading:heading.textContent,visible:drawn(content),revision:content.textContent.match(/Revision (\\d+)/)?.[1],
   visibleSlides:[...document.querySelectorAll('.slide')].filter(drawn).length,visibleButtons:[...document.querySelectorAll('button')].filter(drawn).length};})()`;
 for(let attempt=0;attempt<30;attempt++){
  for(const sessionId of frames.values()){
   const data=await evaljs(expression,sessionId).catch(()=>null);
   if(data)return data;
  }
  const {frameTree}=await cmd('Page.getFrameTree');
  const frame=frameTree.childFrames?.find(({frame})=>frame.url===url)?.frame;
  if(frame){
   const data=await (async()=>{
    const {executionContextId}=await cmd('Page.createIsolatedWorld',{frameId:frame.id});
    return evaljs(expression,undefined,executionContextId);
   })().catch(()=>null);
   if(data)return data;
  }
  await new Promise(r=>setTimeout(r,100));
 }
 throw Error('HTML preview frame did not load: '+url);
}
async function standaloneHtml(url,isDeck){
 const {targetId}=await cmd('Target.createTarget',{url:'about:blank',background:true});
 try{
  const {sessionId}=await cmd('Target.attachToTarget',{targetId,flatten:true});
  await cmd('Page.navigate',{url},sessionId);
  for(let attempt=0;attempt<30;attempt++){
   const data=await evaljs(`(()=>{if(document.readyState!=='complete'||location.pathname!==${JSON.stringify(new URL(url).pathname)})return null;
    const idx=document.querySelector('#idx'),before=idx?.textContent;
    if(${isDeck})document.querySelector('#controls button[aria-label="다음 장표"]').click();
    let printCalls=0;window.print=()=>{printCalls++};document.querySelector('button[onclick="window.print()"]').click();
    return {before,after:idx?.textContent,printCalls};})()`,sessionId).catch(()=>null);
   if(data)return data;
   await new Promise(r=>setTimeout(r,100));
  }
  throw Error('Standalone HTML did not load: '+url);
 }finally{await cmd('Target.closeTarget',{targetId})}
}
async function sample(key){
 await wait("!sampleLoading&&document.querySelector('#program').value.includes('project_id')",'initial program');
 await go('dashboard');await click('.project-utilities [data-example]');
 await evaljs(`document.querySelector('#example').value=${JSON.stringify(key)};true`);await click('#loadExample');
 await wait(`!sampleLoading&&!document.querySelector('#exampleDialog').open&&document.querySelector('#program').value.includes('project_id')`,'loaded '+key);
}
async function spatialSnapshots(){
 const originalProject=await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))");
 const geometry="({revision:plan?.source_revision,hash:plan?.source_sha256,area:coverCandidate()?.metrics.site_area_m2,zones:assetModel?.zones.length})";
 const compareB='#spatialComparison article:nth-child(2) button[data-select]';
 const stale="!document.querySelector('#spatialStale').hidden";
 const ready='!loading&&!candidateBusy&&comparison?.candidates.length===3&&assetModel';
 await sample('compact_72_brief');await go('spatial');await click('#spatialGenerate');await wait(ready,'tab A generated');
 const a=await evaljs(geometry);
 const aProgram=await evaljs("document.querySelector('#program').value");
 await go('deliver');const oldExport=await evaljs("document.querySelector('#exportLinks a').href");
 await go('spatial');await click('#toggleCompare');
 await wait("document.querySelector('#view-spatial').classList.contains('compare-mode')",'tab A in comparison');
 const {targetId}=await cmd('Target.createTarget',{url:'about:blank',background:true});
 try{
  const {sessionId}=await cmd('Target.attachToTarget',{targetId,flatten:true});
  await cmd('Runtime.enable',{},sessionId);await cmd('Page.navigate',{url:studio},sessionId);
  const bEval=expr=>evaljs(expr,sessionId);
  const bWait=(expr,label)=>wait(expr,label,18000,sessionId);
  const bClick=selector=>bEval(`document.querySelector(${JSON.stringify(selector)}).click();true`);
  await bWait("!sampleLoading&&document.querySelector('#program').value.includes('project_id')",'tab B initial program');
  await bClick('.project-utilities [data-example]');
  await bEval("document.querySelector('#example').value='lshape_216';true");await bClick('#loadExample');
  await bWait("!sampleLoading&&!document.querySelector('#exampleDialog').open",'tab B L-shape example');
  await bClick('#workflowNav [data-stage=spatial]');await bClick('#spatialSettings');await bClick('#programSourceDetails summary');
  await bEval(`(()=>{const f=document.querySelector('#program'),p=JSON.parse(f.value);p.project_id='PJT-BRIEF-DEMO';p.case_id='CASE-BRIEF-72';f.value=JSON.stringify(p,null,2);f.dispatchEvent(new Event('input',{bubbles:true}));return true})()`);
  await bClick('#generate');await bWait(ready,'tab B generated');
  const b=await bEval(geometry);
  assert(a.revision===b.revision&&a.hash!==b.hash&&a.area===72&&b.area===216&&a.zones===3&&b.zones===6,'Two tabs must share numeric Revision and IDs, not input hash or geometry: '+JSON.stringify({a,b}));
  assert(await evaljs(`fetch(${JSON.stringify(oldExport)}).then(r=>r.status)`)===409,'Tab A previous export must return 409');
  // Do not require a focus event: the formerly visible comparison action must also fail closed.
  await evaljs(`{const button=document.querySelector('${compareB}');button?.focus();button?.click()} true`);
  await wait(`!candidateBusy&&((${stale})||(selected==='GEN-02'&&assetModel))`,'tab A resolves candidate selection and releases the action lock');
  if(!await evaljs(stale)){
   await click('#toggleCompare');
   recordEvidence('SPATIAL_SNAPSHOT_MISMATCH',await evaljs(`({geometry:${geometry},labels:[...document.querySelectorAll('.zone-label-id')].map(n=>n.textContent),applyDisabled:document.querySelector('#applyChoice').disabled})`));
  }
  assert(await evaljs(`(${stale})&&!document.querySelector('#preview .spatial-drawing,#spatialComparison article,#candidates .candidate,#comparisonPanel .compare-table')&&document.querySelector('#sheetBlock').hidden&&document.querySelector('#inspectorPane').hidden&&['toggleCompare','moveAsset','toolbarUndo','applyChoice'].every(id=>document.getElementById(id).disabled)&&!document.querySelector('#spatialGenerate').disabled`),'Tab A must hide stale drawings/metrics and block comparison, edit, Undo and apply');
  await noToast();await capture('spatial-cross-tab-stale-1440');
  await bClick('#toggleCompare');await bWait("document.querySelector('#view-spatial').classList.contains('compare-mode')&&document.querySelectorAll('#spatialComparison article img').length===3&&[...document.querySelectorAll('#spatialComparison article img')].every(i=>i.naturalWidth>0)",'tab B comparison is current');
  await bClick(compareB);await bWait(`${ready}&&selected==='GEN-02'`,'tab B can select a new candidate');
  await bClick('#toggleCompare');
  await bWait("document.querySelectorAll('.zone-label-id').length===6",'tab B draws six zones');
  await click('#spatialGenerate');await wait(ready,'tab A regenerated its own input');
  assert(await evaljs(`plan.source_sha256===${JSON.stringify(a.hash)}&&assetModel.zones.length===3&&document.querySelector('#sheetBlock').innerText.includes('72 m²')&&!document.querySelector('#applyChoice').disabled`),'Tab A recovery must restore its own matching drawing, title and actions');
  await noToast();await capture('spatial-cross-tab-recovered-1440');
  // Same input and numeric candidate Revision, but an unselected alternative changes in the other tab.
  await bEval(`(()=>{const f=document.querySelector('#program');f.value=${JSON.stringify(aProgram)};f.dispatchEvent(new Event('input',{bubbles:true}));return true})()`);
  await bClick('#spatialGenerate');await bWait(ready,'tab B regenerated identical input');
  assert(await evaljs('JSON.stringify(plan.snapshots)')===await bEval('JSON.stringify(plan.snapshots)'),'Identical generation must yield the same initial candidate snapshots');
  await click('#toggleCompare');await wait("document.querySelector('#view-spatial').classList.contains('compare-mode')",'tab A enters identical-input comparison');
  await cmd('Target.activateTarget',{targetId});
  await bClick('#candidateSwitch [data-select=GEN-02]');await bWait(`${ready}&&selected==='GEN-02'`,'tab B selects its B candidate');
  await bClick('#workflowNav [data-stage=concept]');await bClick('#conceptGallery button[data-workbench-concept]');
  await bWait('!candidateBusy&&assetModel?.selected_concept_id','tab B selects a new concept');
  const changed=await bEval("({input:plan.source_sha256,revision:assetModel.revision,snapshot:outputSnapshot})");
  assert(changed.input===a.hash&&changed.revision===1&&changed.snapshot!==await evaljs("plan.snapshots['GEN-02']"),'Tab B must change candidate content without changing input or numeric Revision');
  await cmd('Target.activateTarget',{targetId:page.id});
  await wait(stale,'tab A detects same-input candidate change on returning to tab');
  assert(await evaljs("!document.querySelector('#spatialComparison article,#preview .spatial-drawing')&&document.querySelector('#applyChoice').disabled"),'Same-input candidate change must also hide stale comparison and drawing');
  assert(originalProject===await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))"),'Cross-tab check must not change the original project');
  recordEvidence('SPATIAL_SNAPSHOTS',{a,b,oldExport:409,blocked:true,recovered:true,sameInputCandidateChangeOnFocus:true});
 }finally{await cmd('Target.closeTarget',{targetId})}
}
async function projectSnapshots({targetId,selectFlow,replaceWithHero}){
 const ready='!loading&&!candidateBusy&&assetModel';
 const candidateSummary="({heading:document.querySelector('#coverTitle').textContent,goal:document.querySelector('#coverGoal').textContent,outline:document.querySelector('#coverPlan svg').outerHTML,zones:document.querySelector('#coverZoneSum').textContent,program:document.querySelector('#program').value})";
 const status="({stage:document.body.dataset.stage,next:document.querySelector('#quickGenerate').textContent,progress:document.querySelector('#workflowProgress').textContent,concept:document.querySelector('#coverFlow [data-overview-go=concept]').innerText,conceptProgress:document.querySelector('#tab-concept').dataset.progress,coverNext:document.querySelector('#coverNextAction').textContent,warning:document.querySelector('#view-'+document.body.dataset.stage+' .stale-warning:not([hidden])')?.textContent||''})";
 const current=`(()=>{const s=${status};return s.next==='BX 평가 기록'&&s.coverNext===s.next&&s.concept.includes('메시지 흐름 중심')&&s.conceptProgress==='done'&&!s.warning})()`;
 const blockedWith=label=>`!plan&&(()=>{const s=${status};return s.next===${JSON.stringify(label)}&&s.coverNext===s.next&&s.progress==='현재 단계 3 공간'&&s.conceptProgress==='todo'&&!s.concept.includes('메시지 흐름 중심')&&s.warning.includes('사용할 수 없습니다')})()`;
 const blocked=blockedWith('배치안 생성');
 const observe=async(stage,name)=>{
  const pass=await wait(blocked,name,2500).catch(()=>false),actual=await evaljs(status);
  if(!pass)recordEvidence('PROJECT_SNAPSHOT_MISMATCH',{name,actual});
  assert(pass&&actual.stage===stage,'Stale project/Brief must show the warning and agree with the shared next action: '+JSON.stringify({name,actual}));
  await capture(name+'-1440');
 };
 const regenerate=async()=>{await go('spatial');await selectFlow('#spatialGenerate');await click('#conceptDetail [data-close-detail]')};
 const candidateToast="[...document.querySelectorAll('.toast-text')].some(el=>el.textContent.includes('미승인 후보에 반영했습니다'))";
 const checkToastCleared=async(stage)=>{
  await wait('!plan&&!!('+status+').warning','stale '+stage,4000);
  return !await evaljs(candidateToast);
 };
 await regenerate();await go('dashboard');await noToast();
 assert(await evaljs(current),'Current project must show CON-FLOW and BX as the next step');
 const input=await evaljs(candidateSummary);
 assert(await evaljs("!document.querySelector('#coverCandidateArt').hidden&&JSON.stringify([...document.querySelectorAll('#coverCandidateArt svg rect[data-asset-id]')].map(n=>n.dataset.assetId))===JSON.stringify(assetModel.assets.map(a=>a.id))&&!document.querySelector('#coverInputOutline').open"),'Current Project artwork must use the checked candidate; the separate input outline must remain available');
 await capture('project-current-cover-1440');
 await click('#coverNextAction');
 await wait(`(${status}).stage==='critique'&&!document.querySelector('#critiquePeople').hidden`,'Current cover next action opens BX review');

 // Switch workspaces without a browser focus event: B is updated in the background.
 await go('brief');const entry=await replaceWithHero();await go('dashboard');
 await observe('dashboard','project-cross-tab-stale-entry');
 assert(JSON.stringify(await evaljs(candidateSummary))===JSON.stringify(input),'Candidate invalidation must preserve the Brief, program and assumed outline');
 assert(await evaljs("document.querySelector('#coverCandidateArt').hidden&&!document.querySelector('#coverCandidateArt svg,#projectWork img')&&document.querySelector('#coverInputOutline').open"),'Stale Project must discard candidate artwork and reveal only the input outline');
 await selectFlow('#coverNextAction');await click('#conceptDetail [data-close-detail]');await go('dashboard');
 assert(await evaljs(current),'Project regeneration must restore the current cover');

 // A is already displaying the project when B changes the candidate.
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await cmd('Target.activateTarget',{targetId});await replaceWithHero();
 assert(await evaljs(candidateToast),'The previous concept success must still be visible before returning to mobile Project');
 await cmd('Target.activateTarget',{targetId:page.id});
 const mobileToastCleared=await checkToastCleared('mobile Project');
 assert(await evaljs("document.documentElement.scrollWidth===document.documentElement.clientWidth&&document.querySelector('#projectStale').getBoundingClientRect().bottom<innerHeight"),'Mobile cover must show the warning without overflow');
 await capture('project-cross-tab-stale-return-390');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await observe('dashboard','project-cross-tab-stale-return');

 await regenerate();await go('brief');
 const draft='검증용 미반영 브리프 · 관람객이 마지막 존에서 브랜드 약속을 설명합니다.';
 await evaljs("{const field=document.querySelector('#briefGoal');field.focus();field.select()}true");
 await cmd('Input.insertText',{text:draft});
 await cmd('Target.activateTarget',{targetId});const draftEntry=await replaceWithHero();
 assert(await evaljs(candidateToast),'The previous concept success must still be visible before returning to Brief');
 await cmd('Target.activateTarget',{targetId:page.id});
 const briefToastCleared=await checkToastCleared('Brief');
 const pending=`document.querySelector('#briefGoal').value===${JSON.stringify(draft)}&&!document.querySelector('#saveBrief').disabled&&document.querySelector('#program').value===${JSON.stringify(input.program)}`;
 assert(await evaljs(`document.activeElement.id==='briefGoal'&&${pending}`),'Stale Brief must preserve unsaved edits, field focus and the last applied input');
 assert(mobileToastCleared&&briefToastCleared,'Stale candidate success must be removed before showing Revision mismatch: '+JSON.stringify({mobileToastCleared,briefToastCleared}));
 const bodyRecovery="!!document.querySelector('#briefGenerate').getClientRects().length&&!document.querySelector('#briefGenerate').disabled";
 const draftBlocked=blockedWith('브리프 반영으로 이동');
 if(await evaljs(bodyRecovery)){
  await click('#briefGenerate');await wait(ready,'old action generates from previous Brief');await go('concept');
  const actual=await evaljs("({hash:plan.source_sha256,summary:document.querySelector('#conceptBrief b').textContent,edited:document.querySelector('#briefGoal').value})");
  recordEvidence('BRIEF_DRAFT_MISMATCH',{previous:draftEntry.a.input,...actual});
  throw Error('Brief recovery generated before applying the pending edit');
 }
 assert(await evaljs(`(${draftBlocked})&&document.querySelector('#briefDraftNotice:not([hidden])').textContent.includes('변경사항 반영')`),'Body and shared next action must both explain that the Brief needs applying first');
 await capture('brief-cross-tab-stale-return-1440');
 await click('#quickGenerate');
 assert(await evaljs(`document.activeElement.id==='saveBrief'&&(${draftBlocked})&&(${pending})`),'Shared action may focus Apply, but must neither save nor generate');
 await capture('brief-draft-apply-focus-1440');
 await go('spatial');await click('#spatialSettings');
 assert(await evaljs("document.querySelector('#inputPane').open&&['spatialGenerate','generate'].every(id=>document.getElementById(id).textContent==='브리프 반영으로 이동')"),'Spatial generation entry points must also identify that the Brief needs applying');
 await click('#generate');
 await wait(`!document.querySelector('#inputPane').open&&document.body.dataset.stage==='brief'&&document.activeElement.id==='saveBrief'&&(${pending})`,'settings generation directs focus to Brief Apply without touching input');
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await go('spatial');
 await tap('#quickGenerate');
 assert(await evaljs(`document.body.dataset.stage==='brief'&&document.activeElement.id==='saveBrief'&&(${pending})&&document.documentElement.scrollWidth===document.documentElement.clientWidth`),'Mobile next action must preserve the draft and reach Apply with no overflow');
 await wait("(()=>{const b=document.querySelector('#saveBrief'),r=b.getBoundingClientRect();return r.bottom<document.querySelector('#workflowNav').getBoundingClientRect().top&&r.top>document.querySelector('.product-header').getBoundingClientRect().bottom&&b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))})()",'mobile Brief Apply focus is in the unobstructed viewport');
 await capture('brief-draft-apply-focus-390');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await key('Enter',13);
 assert(await evaljs(`${bodyRecovery}&&document.querySelector('#quickGenerate').textContent==='배치안 생성'&&JSON.parse(document.querySelector('#program').value).brief.goal===${JSON.stringify(draft)}`),'Explicitly applying the Brief must restore both generation paths');
 await click('#briefGenerate');await wait(ready,'generate from the newly applied Brief');await go('concept');
 const applied=await evaljs("({hash:plan.source_sha256,comparisonHash:comparison.source_sha256,summary:document.querySelector('#conceptBrief b').textContent,cards:document.querySelectorAll('#conceptGallery .concept-tile').length,stale:!document.querySelector('#conceptStale').hidden})");
 assert(applied.hash!==draftEntry.a.input&&applied.hash===applied.comparisonHash&&applied.summary===draft&&applied.cards===3&&!applied.stale,'New candidates and Concept summary must reflect the applied Brief: '+JSON.stringify(applied));
 await noToast();await capture('concept-applied-brief-recovery-1440');
 recordEvidence('BRIEF_DRAFT_RECOVERY',{oldHash:draftEntry.a.input,newHash:applied.hash,comparisonHash:applied.comparisonHash,briefAndFocusPreserved:true,noImplicitGenerateOrSave:true,settingsAndMobileRouteToApply:true,appliedConceptGoal:applied.summary});
 await sample('compact_72_brief');
 await regenerate();await go('brief');await replaceWithHero();
 await cmd('Target.activateTarget',{targetId});await cmd('Target.activateTarget',{targetId:page.id});
 await wait(`(${blocked})&&(${bodyRecovery})`,'Unedited stale Brief still offers direct regeneration');
 await selectFlow('#briefGenerate');
 assert(await evaljs(`plan.source_sha256===${JSON.stringify(draftEntry.a.input)}`),'Unedited Brief must regenerate from the last applied input');

 // Clicking either copy of the next action must not open a stale BX review before the passive check.
 for(const [stage,button] of [['brief','#quickGenerate'],['dashboard','#coverNextAction']]){
  await regenerate();await go(stage);await replaceWithHero();
  assert(await evaljs(current),'A must still have the older next action before the keypress');
  await evaljs(`document.querySelector('${button}').focus();true`);await key('Enter',13);
  await wait(`(${blocked})&&!document.querySelector('${button}').disabled`,'stale next action check',4000);
  assert(await evaljs(`document.body.dataset.stage==='${stage}'&&document.activeElement.matches('${button}')`),'Stale next action must stay in the current workspace and keep focus on regeneration');
 }
 await regenerate();await go('deliver');
 await cmd('Target.activateTarget',{targetId});await replaceWithHero();await cmd('Target.activateTarget',{targetId:page.id});
 // Headless Chrome may resume by visibilitychange alone; exercise the focus listener as well.
 await evaljs("window.dispatchEvent(new FocusEvent('focus'));true");
 await wait("!document.querySelector('#deliverStale').hidden&&!document.querySelector('#exportLinks a')",'Returning to Deliverables clears stale exports');
 assert(!await evaljs(ready),'No stale candidate should remain in the viewport');
 recordEvidence('PROJECT_SNAPSHOTS',{entry,projectEntry:true,projectReturn:true,briefReturn:true,deliverableReturn:true,sharedAndCoverActionsBlocked:true,inputPreserved:true,unsavedBriefAndFocusPreserved:true,recovered:true,mobileWarning:true,mobileToastCleared,briefToastCleared});
}
async function conceptSnapshots(mode){
 const state="({input:plan.source_sha256,sourceRevision:plan.source_revision,revision:assetModel.revision,snapshot:outputSnapshot,concept:assetModel.selected_concept_id})";
 const original=await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))");
 const flow='#conceptGallery [data-workbench-concept=CON-FLOW]',hero='#conceptGallery [data-workbench-concept=CON-HERO]';
 const detail="!document.querySelector('#conceptDetail').hidden";
 const stale="document.querySelector('#conceptStale')?.hidden===false";
 const ready='!loading&&!candidateBusy&&assetModel';
 const staleState=`(${stale})&&!document.querySelector('#conceptGallery .is-selected,#conceptGallery [data-workbench-concept],#refs [data-ref-review]')&&!(${detail})&&document.querySelector('#quickGenerate').textContent==='배치안 생성'&&document.querySelector('#recordBXReview').disabled`;
 await sample('compact_72_brief');await go('spatial');
 const selectFlow=async(generateButton)=>{
  await click(generateButton);await wait(ready,'tab A generation');
  await go('concept');await click(flow);
  await wait(`${ready}&&assetModel.selected_concept_id==='CON-FLOW'&&(${detail})`,'tab A chooses CON-FLOW');
 };
 await selectFlow('#spatialGenerate');
 await noToast();
 assert(await evaljs("document.activeElement.matches('#conceptDetail [data-close-detail]')"),'Current concept detail must focus its close control');
 await click('#conceptDetail [data-close-detail]');
 assert(await evaljs(`!(${detail})&&document.activeElement.matches('${flow}')`),'Closing concept detail must restore focus to its card');
 await key('Enter',13);
 await wait(`(${detail})&&document.activeElement.matches('#conceptDetail [data-close-detail]')`,'reopen current concept detail with Enter');
 await capture('concept-current-detail-1440');
 await key('Escape',27);
 assert(await evaljs(`!(${detail})&&document.activeElement.matches('${flow}')`),'Escape must restore focus to the selected concept card');
 await capture('concept-detail-return-focus-1440');
 const {targetId}=await cmd('Target.createTarget',{url:'about:blank',background:true});
 try{
  const {sessionId}=await cmd('Target.attachToTarget',{targetId,flatten:true});
  await cmd('Runtime.enable',{},sessionId);await cmd('Page.navigate',{url:studio},sessionId);
  const bEval=expr=>evaljs(expr,sessionId);
  const bWait=(expr,label)=>wait(expr,label,18000,sessionId);
  const bClick=selector=>bEval(`document.querySelector(${JSON.stringify(selector)}).click();true`);
  await bWait("!sampleLoading&&document.querySelector('#program').value.includes('project_id')",'tab B initial program');
  await bClick('.project-utilities [data-example]');
  await bEval("document.querySelector('#example').value='compact_72_brief';true");await bClick('#loadExample');
  await bWait("!sampleLoading&&!document.querySelector('#exampleDialog').open",'tab B same example');
  const replaceWithHero=async()=>{
   const a=await evaljs(state);
   await bClick('#workflowNav [data-stage=spatial]');
   await bWait("document.body.dataset.stage==='spatial'&&!document.querySelector('#spatialGenerate').disabled",'tab B ready to generate');
   const version=await bEval("(()=>{const version=inputVersion;document.querySelector('#spatialGenerate').click();return inputVersion===version+1?inputVersion:null})()");
   assert(version!==null,'Tab B generation must actually start');
   try{await bWait(`${ready}&&inputVersion===${version}`,'tab B generation')}catch(e){
    throw Error(`${e.message}; ${JSON.stringify(await bEval("({loading,inputVersion,feedback:document.querySelector('#feedback').textContent,stale:stalePlan?.detail})"))}`);
   }
   await bClick('#workflowNav [data-stage=concept]');await bClick(hero);
   await bWait(`${ready}&&assetModel.selected_concept_id==='CON-HERO'`,'tab B chooses CON-HERO');
   const b=await bEval(state);
   assert(a.input===b.input&&a.sourceRevision===b.sourceRevision&&a.revision===b.revision&&a.concept==='CON-FLOW'&&b.concept==='CON-HERO'&&a.snapshot!==b.snapshot,'Same input and numeric revisions must have different concept snapshots: '+JSON.stringify({a,b}));
   return {a,b};
  };
  if(mode==='project'){
   await projectSnapshots({targetId,selectFlow,replaceWithHero});
   assert(original===await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))"),'Cross-tab regression must not persist changes to the original project');
   return;
  }
  const changed=await replaceWithHero();
  // No focus/visibility transition: opening the selected card itself must validate.
  await key('Enter',13);
  await wait(`(${stale})||(${detail})`,'tab A resolves old concept detail');
  const observed=await evaljs(`({stale:${stale},selection:document.querySelector('#conceptGallery .is-selected small')?.textContent,detail:(${detail}),next:document.querySelector('#quickGenerate').textContent})`);
  assert(await evaljs(staleState),'Tab A must not open its older concept as current: '+JSON.stringify({changed,observed}));
  assert(await evaljs("document.activeElement.id==='conceptStale'"),'Invalidating the focused concept card must move focus to the warning');
  await capture('concept-cross-tab-stale-1440');
  const recover='#conceptGallery [data-generate]';
  await selectFlow(recover);
  assert(await evaljs(`!(${stale})&&document.activeElement.matches('#conceptDetail [data-close-detail]')`),'Regeneration should restore normal concept detail and focus');
  await go('brief');await replaceWithHero();await go('concept');
  await wait(staleState,'entering Concept invalidates stale selection without a click',4000);
  await selectFlow(recover);
  // Leave the previously opened detail on tab A, change tab B, then return to A.
  await cmd('Target.activateTarget',{targetId});await replaceWithHero();
  await cmd('Target.activateTarget',{targetId:page.id});
  await wait(staleState,'returning to the tab closes stale detail without a click',4000);
  await go('spatial');assert(await evaljs("!document.querySelector('#spatialStale').hidden&&document.querySelector('#applyChoice').disabled"),'Concept invalidation must also block Spatial apply');
  await go('deliver');assert(await evaljs("!document.querySelector('#deliverStale').hidden&&!document.querySelector('#exportLinks a')"),'Concept invalidation must also block current exports');
  assert(original===await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))"),'Concept regression must not persist changes to the original project');
  recordEvidence('CONCEPT_SNAPSHOTS',{changed,openBlocked:true,entryBlocked:true,returnBlocked:true,recovered:true,focusRestored:true,originalUnchanged:true});
  if(!mode)await projectSnapshots({targetId,selectFlow,replaceWithHero});
  assert(original===await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))"),'Cross-tab regression must not persist changes to the original project');
 }finally{await cmd('Target.closeTarget',{targetId})}
}
try{
 await cmd('Page.enable');await cmd('Runtime.enable');
 await cmd('Target.setAutoAttach',{autoAttach:true,waitForDebuggerOnStart:false,flatten:true});
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await cmd('Page.navigate',{url:studio});
 await wait("document.querySelector('#view-dashboard') && document.querySelector('#view-dashboard').hidden===false",'workbench loaded');
 if(process.env.EXO_QA_CONCEPT_ONLY||process.env.EXO_QA_PROJECT_ONLY){
  await conceptSnapshots(process.env.EXO_QA_PROJECT_ONLY?'project':'concept');assert(!errors.length,'Uncaught browser script error: '+JSON.stringify(errors));
 }else if(process.env.EXO_QA_SPATIAL_ONLY){
  await spatialSnapshots();assert(!errors.length,'Uncaught browser script error: '+JSON.stringify(errors));
 }else if(process.env.EXO_QA_FIDELITY_ONLY){
  await sample('compact_72_brief');await go('spatial');await click('#spatialGenerate');
  await wait('!loading&&!candidateBusy&&assetModel','generated fidelity candidate');await projectFidelity();
  assert(!errors.length,'Uncaught browser script error: '+JSON.stringify(errors));
 }else if(process.env.EXO_QA_EDGE_ONLY){
  await sample('compact_72_brief');await go('spatial');await click('#spatialGenerate');
  await wait('!loading&&!candidateBusy&&assetModel','generated review candidate');await edgeReviewFocus();
  assert(!errors.length,'Uncaught browser script error: '+JSON.stringify(errors));
 }else{
 const originalProject=await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))");
 assert(await evaljs(`(()=>{const p=document.querySelector('#view-dashboard'),tabs=[...document.querySelectorAll('#workflowNav [role=tab]')];return p.getAttribute('role')==='tabpanel'&&tabs.length===6&&tabs.every(t=>document.getElementById(t.getAttribute('aria-controls')).getAttribute('aria-labelledby')===t.id)})()`),'Six workspaces must expose labelled tab panels');
 assert(await evaljs(`!document.querySelector('#inputPane').getBoundingClientRect().width&&!document.querySelector('#inspectorPane').getBoundingClientRect().width&&document.querySelector('#quickGenerate').getBoundingClientRect().width>0`),'Project must have no work panels but retain the next action');
 await sample('compact_72_brief');
 await click('[data-overview-go=brief]');
 await wait("document.querySelector('#view-brief').hidden===false",'brief workspace opened');
 const tabCount=await evaljs("document.querySelectorAll('#workflowNav [role=tab]').length");
 assert(tabCount===6,'Expected Overview+5 tabs');
 const brief=await evaljs("document.querySelector('#briefGoal').value.length>0&&document.querySelector('#briefAudience').value.length>0");
 assert(brief,'Notion Brief fields not populated');
 const goal=await evaljs("document.querySelector('#briefGoal').value");
 await evaljs("document.querySelector('#briefGoal').value='';true");await click('#saveBrief');
 assert(await evaljs("document.activeElement.id==='briefGoal'&&document.activeElement.getAttribute('aria-invalid')==='true'&&!document.querySelector('#briefFormError').hidden"),'Brief rejection must focus first invalid field');
 await evaljs("document.querySelector('#briefGoal').value='  ';document.querySelector('#briefGoal').dispatchEvent(new Event('input',{bubbles:true}));true");
 assert(await evaljs("document.querySelector('#briefGoal').getAttribute('aria-invalid')==='true'&&!document.querySelector('#briefFormError').hidden"),'Whitespace must not clear the required-field error');
 await evaljs(`const t=document.querySelector('#briefGoal');t.value=${JSON.stringify(goal+' · 합성 QA')};t.dispatchEvent(new Event('input',{bubbles:true}));true`);
 assert(await evaljs("!document.querySelector('#briefGoal').hasAttribute('aria-invalid')&&document.querySelector('#briefFormError').hidden"),'A valid correction must clear the required-field error');
 await click('#saveBrief');assert(await evaljs(`JSON.parse(document.querySelector('#program').value).brief.goal.endsWith('합성 QA')&&document.querySelector('.toast').textContent.includes('브리프')&&!document.querySelector('#briefSaved').hidden`),'Brief edit and toast must reflect saved input');
 const briefGenerate='#briefSaved [data-generate]';
 const briefRecoveryVisible=`!!document.querySelector('${briefGenerate}')?.getClientRects().length&&!document.querySelector('${briefGenerate}').disabled`;
 assert(await evaljs(briefRecoveryVisible),'Brief save must offer first generation');
 await capture('brief-saved-recovery-1440');
 await click(briefGenerate);
 await wait("loading&&document.querySelector('#preview[aria-busy=true] .skeleton-block')&&document.querySelector('#applyChoice').disabled",'pending generation skeleton');
 await wait("!loading&&plan?.valid_count===3&&comparison?.candidates.length===3&&assetModel",'plans and comparison');
 await approvedLayout();
 await edgeReviewFocus();
 const count=await evaljs("plan.valid_count"),compare=await evaljs("document.querySelector('#comparisonPanel').textContent.includes('파레토 비교')");
 assert(compare,'comparison table missing');
 const summaryContrast=await evaljs("(()=>{const el=document.querySelector('#comparisonPanel details summary'),a=getComputedStyle(el).color,b=getComputedStyle(document.querySelector('#comparisonPanel')).backgroundColor;const lum=s=>{const rgb=s.match(/[\\d.]+/g).slice(0,3).map(v=>Number(v)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]};const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)})()");
 assert(summaryContrast>=4.5,'Metrics evidence summary contrast must meet 4.5:1: '+summaryContrast);
 assert(await evaljs("document.querySelectorAll('#spatialComparison article').length===3&&[...document.querySelectorAll('#spatialComparison article')].every(x=>x.querySelector('svg[role=img]')&&x.querySelectorAll('dl dd').length===5&&/지배|미평가/.test(x.textContent))"),'Spatial must show all three plans with five metrics and Pareto status');
 assert(await evaljs("document.querySelectorAll('#comparisonPanel thead th').length===4&&[...document.querySelectorAll('#spatialComparison dd')].every(td=>!/\\d+\\.\\d{3,}/.test(td.textContent))"),'Critique table must retain four columns; comparison metrics display two decimals');
 await wait("[...document.querySelectorAll('#candidates img[data-select]')].length===3 && [...document.querySelectorAll('#candidates img[data-select]')].every(x=>x.src.startsWith('data:image/svg+xml'))",'light vector thumbnails');
 const thumbnailRegression=await evaljs(`(()=>{
  const original=JSON.stringify(assetModel),model=structuredClone(assetModel),asset=model.assets[0];
  if(!asset)return {fixtureHasAsset:false};
  asset.rotation_deg=37;
  const fixture=JSON.stringify(model),uri=candidateThumbnail(model,{detail:true,width:360,height:244});
  const svg=new DOMParser().parseFromString(decodeURIComponent(uri.slice(uri.indexOf(',')+1)),'image/svg+xml').documentElement;
  const rect=[...svg.querySelectorAll('rect[data-asset-id]')].find(n=>n.dataset.assetId===asset.id);
  const boundary=[...svg.children].filter(n=>n.localName==='polygon').at(-1);
  if(!rect||!boundary)return {renderedFootprint:false};
  const bounds=points=>({x:Math.min(...points.map(p=>p[0])),y:Math.min(...points.map(p=>p[1])),w:Math.max(...points.map(p=>p[0]))-Math.min(...points.map(p=>p[0])),h:Math.max(...points.map(p=>p[1]))-Math.min(...points.map(p=>p[1]))});
  const drawn=Array.from({length:boundary.points.numberOfItems},(_,i)=>{const p=boundary.points.getItem(i);return [p.x,p.y]}),source=bounds(model.site.boundary),target=bounds(drawn);
  const sx=target.w/source.w,sy=target.h/source.h,X=x=>target.x+(x-source.x)*sx,Y=y=>target.y+target.h-(y-source.y)*sy;
  const near=(a,b,t=.02)=>Math.abs(a-b)<=t,x=Number(rect.getAttribute('x')),y=Number(rect.getAttribute('y')),w=Number(rect.getAttribute('width')),h=Number(rect.getAttribute('height'));
  const matrix=rect.transform.baseVal.consolidate()?.matrix,angle=37*Math.PI/180,cx=x+w/2,cy=y+h/2;
  return {
   rotated:!!matrix&&near(matrix.a,Math.cos(angle),1e-6)&&near(matrix.b,-Math.sin(angle),1e-6)&&near(matrix.c,Math.sin(angle),1e-6)&&near(matrix.d,Math.cos(angle),1e-6)&&near(matrix.a*cx+matrix.c*cy+matrix.e,cx)&&near(matrix.b*cx+matrix.d*cy+matrix.f,cy),
   geometry:near(sx,sy,.005)&&drawn.length===model.site.boundary.length&&drawn.every((p,i)=>near(p[0],X(model.site.boundary[i][0]))&&near(p[1],Y(model.site.boundary[i][1])))&&near(cx,X(asset.position[0]))&&near(cy,Y(asset.position[1]))&&near(w,asset.dimensions_m[0]*sx)&&near(h,asset.dimensions_m[1]*sy),
   labels:svg.querySelectorAll('.zone-label').length===model.zones.length&&model.zones.every(z=>[...svg.querySelectorAll('.zone-label')].some(n=>n.dataset.zoneId===z.id&&n.getAttribute('aria-label')===z.id+' '+(z.name||z.id)&&n.querySelector('title').textContent.includes(z.name||z.id))),
   unchanged:JSON.stringify(assetModel)===original&&JSON.stringify(model)===fixture
  };
 })()`);
 assert(Object.values(thumbnailRegression).every(Boolean),'Thumbnail must rotate the cloned footprint by 37°, preserve source geometry/aspect and zone labels, and leave both models unchanged: '+JSON.stringify(thumbnailRegression));
 await evaljs("showWorkbench('spatial');true");
 assert(await evaljs("getComputedStyle(document.querySelector('#spatialComparison')).display==='none'"),'Canvas mode must not duplicate comparison table');
 await evaljs("document.querySelector('#toggleCompare').click();true");
 await wait("document.querySelector('#view-spatial').classList.contains('compare-mode') && document.querySelector('#toggleCompare').getAttribute('aria-pressed')==='true'",'compare mode toggle');
 await noToast();
 const compareChoice='#spatialComparison article:nth-child(2) button[data-select]';
 const compareId=await evaljs(`(()=>{const button=document.querySelector('${compareChoice}');button.focus();return document.activeElement===button&&button.dataset.select!==selected&&button.dataset.select})()`);
 assert(compareId,'Comparison B must be a focusable different candidate');
 await key('Enter',13);
 await wait(`!candidateBusy&&assetModel&&selected===${JSON.stringify(compareId)}`,'candidate B selection '+compareId);
 review.compareFocus=await evaljs(`document.activeElement.matches('${compareChoice}[aria-pressed=true]')`);
 await capture('spatial-compare-focus-1440');
 await key('Tab',9);
 review.compareNextTab=await evaljs("document.activeElement.matches('#spatialComparison article:nth-child(3) button[data-select]')");
 await click('#spatialComparison article:first-child button[data-select]');
 await wait('assetModel&&selected===plan.candidates[0].id','restore candidate A');
 await capture('spatial-compare-1440');
 await evaljs("document.querySelector('#toggleCompare').click();true");
 await wait("!document.querySelector('#view-spatial').classList.contains('compare-mode')",'compare mode returned to canvas');
 await evaljs("showWorkbench('concept');true");
 const concepts=await evaljs("document.querySelectorAll('#conceptGallery .concept-tile').length");
 assert(concepts===3,'concept gallery expected 3 cards');
 await evaljs("document.querySelector('#conceptGallery button[data-workbench-concept]').click();true");
 await wait("!candidateBusy&&assetModel?.selected_concept_id&&!document.querySelector('#conceptDetail').hidden",'concept selected');
 assert(await evaljs("document.querySelectorAll('.concept-selected').length===1&&document.querySelectorAll('[data-workbench-concept][aria-pressed=true]').length===1&&document.querySelector('#conceptSelection').textContent.startsWith('선택한 컨셉')"),'The actual concept choice must have one explicit selection mark and accessible pressed state');
 await evaljs("showWorkbench('spatial');true");
 await wait("document.querySelectorAll('.asset-pin').length>=1",'asset pins rendered');
 assert(await evaljs("document.querySelector('.spatial-drawing')?.tagName.toLowerCase()==='svg'"),'Native model vector canvas missing');
 const originalVB=await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')");
 await evaljs("document.querySelector('#canvasZoomIn').click();true");
 assert(await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")!==originalVB,'Zoom must change viewbox');
 await evaljs("document.querySelector('#canvasFit').click();true");
 assert(await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")===originalVB,'Fit must restore viewbox');
 const sheet=await evaljs("(()=>{const el=document.querySelector('[data-title-block=scale]'),bar=el.querySelector('.scale-mark'),canvas=document.querySelector('.spatial-drawing').getBoundingClientRect(),width=document.querySelector('#view-spatial').getBoundingClientRect().width;return {bar:bar?.getBoundingClientRect().width,pxPerM:+el.dataset.pxPerMeter,meters:parseFloat(el.querySelector('b').textContent),width:canvas.width,height:canvas.height,main:width}})()");
 assert(Math.abs(sheet.bar-sheet.pxPerM*sheet.meters)<.1&&sheet.width>=sheet.main-3,'Canvas must fill the work surface and scale bar must match SVG transform '+JSON.stringify(sheet));
 assert(await evaljs("!document.querySelector('#inputPane').open && document.querySelector('#inspectorPane').hidden && assetSelected===null"),'Spatial settings and properties must be closed by default');
 await click('#spatialSettings');assert(await evaljs("document.querySelector('#inputPane').open&&document.querySelector('#inputPane #program')&&document.querySelector('#inputPane #dxfFile')&&document.querySelector('#inputPane #resolution')"),'Advanced settings must contain original inputs');
 await click('#inputPane [data-close-dialog]');await wait("document.activeElement.id==='spatialSettings'",'return focus after settings');
 const original=await evaljs("assetModel.assets[0].position.slice(0,2)");
 await evaljs("document.querySelector('.asset-pin').dispatchEvent(new MouseEvent('click',{bubbles:true}));true");
 let chosen=await evaljs("document.querySelector('#editAssetId').value");
 assert(!!chosen&&await evaljs("!document.querySelector('#inspectorPane').hidden"),'asset inspector selection missing');
 await evaljs("document.body.dataset.editPermission='denied';updateActions();true");
 assert(await evaljs("document.querySelector('#assetState').textContent.includes('권한 없음')&&document.querySelector('#editAssetX').disabled&&document.querySelector('#moveAsset').disabled&&document.querySelector('#toolbarUndo').disabled"),'Explicit read-only permission must disable coordinates, save and undo');
 await evaljs("delete document.body.dataset.editPermission;updateActions();true");
 assert(await evaljs("/^[-]?\\d+\\.\\d{2}$/.test(document.querySelector('#editAssetX').value) && /^[-]?\\d+\\.\\d{2}$/.test(document.querySelector('#editAssetY').value)"),'Inspector coordinate display must be rounded to 2 decimals');
 await evaljs("document.querySelector('#editAssetX').value='50';document.querySelector('#moveAsset').click();true");
 await wait("document.querySelector('#assetError').hidden===false",'invalid move explanation');
 assert(await evaljs("document.querySelector('#assetError').textContent.length>5 && document.querySelector('#editAssetX').getAttribute('aria-invalid')==='true'"),'Invalid move must be localized and accessible');
 assert(await evaljs(`document.querySelector('#editAssetX').value==='50'&&assetModel.revision===1&&JSON.stringify(assetModel.assets[0].position.slice(0,2))===${JSON.stringify(JSON.stringify(original))}`),'Rejected edit must preserve the entered draft and validated model');
 await evaljs("document.querySelector('#editAssetX').value='51';document.querySelector('#editAssetX').dispatchEvent(new Event('input',{bubbles:true}));true");
 assert(await evaljs("document.querySelector('#editAssetX').getAttribute('aria-invalid')==='true'&&!document.querySelector('#assetError').hidden"),'Changing an invalid coordinate must not hide the geometry rejection');
 assert(!await evaljs("document.querySelector('#feedback').textContent.includes('GEOMETRY_CONSTRAINT')"),'Raw English JSON must not appear in feedback');
 await capture('spatial-rejected-1440');
 assert(await evaljs("(()=>{const e=new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:130});document.querySelector('.spatial-drawing').dispatchEvent(e);return !e.defaultPrevented})()"),'Canvas must not trap ordinary wheel scrolling');
 await evaljs(`document.querySelector('#editAssetX').value=${JSON.stringify((original[0]+0.1).toFixed(3))};document.querySelector('#editAssetX').dispatchEvent(new Event('input',{bubbles:true}));true`);
 assert(await evaljs("document.querySelector('#editAssetX').getAttribute('aria-invalid')==='true'&&!document.querySelector('#assetError').hidden"),'A numeric correction must retain the geometry rejection until verified');
 await click('#moveAsset');
 await wait("!candidateBusy&&assetModel&&assetModel.revision>1",'asset move applied or rejected',12000);
 assert(await evaljs("document.querySelector('#assetError').hidden&&!document.querySelector('#editAssetX').hasAttribute('aria-invalid')"),'Successful geometry validation must clear the rejection');
 const moved=await evaljs("assetModel.revision");
 assert(moved===2,'expected candidate draft revision increment');
 await evaljs("document.querySelector('#undoAsset').click();true");
 await wait("!candidateBusy&&assetModel&&assetModel.revision===1",'undo restored');
 assert(await evaljs(`JSON.stringify(assetModel.assets[0].position.slice(0,2))===${JSON.stringify(JSON.stringify(original))}`),'Undo must restore the exact original coordinates');
 await cmd('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
 assert(await evaljs("document.querySelector('#inspectorPane').hidden&&document.activeElement.matches('.asset-pin')"),'Escape must close properties and restore the pin focus');
 await go('critique');
 assert(await evaljs("document.querySelector('#view-critique').hidden===false"),'critique tab hidden');
 await click('#planningReview [data-ref-review]');
 await evaljs("document.querySelector('#refReviewer').value='합성 QA 검토자';document.querySelector('#refRationale').value='짧음';true");
 await click('#recordReference');
 await evaljs("document.querySelector('#refRationale').value='여전히 짧음';document.querySelector('#refRationale').dispatchEvent(new Event('input',{bubbles:true}));true");
 assert(await evaljs("document.querySelector('#refRationale').getAttribute('aria-invalid')==='true'&&!document.querySelector('#sourceFormError').hidden"),'A correction below 15 characters must retain the source rationale error');
 await evaljs("document.querySelector('#refRationale').value='시연 자료의 표기와 관찰 문구를 테스트 목적으로 대조했습니다.';document.querySelector('#refRationale').dispatchEvent(new Event('input',{bubbles:true}));true");
 assert(await evaljs("!document.querySelector('#refRationale').hasAttribute('aria-invalid')&&document.querySelector('#sourceFormError').hidden"),'A valid rationale must clear its error before submission');
 await click('#recordReference');await wait("!candidateBusy&&assetModel?.human_source_reviews?.length===1",'source review record');
 await click('#findingDetail [data-close-detail]');await click('[data-pane=critiquePeople]');
 await evaljs("document.querySelector('#bxReviewer').value='합성 QA 평가자';document.querySelector('#bxNextAction').value='현장에서 동선의 이해와 관람객 반응을 별도로 검토해야 합니다.';for(const e of document.querySelectorAll('[id^=reason_]'))e.value='이 입력은 브라우저 회귀용 합성 근거로 실제 평가는 아닙니다.';true");
 await click('#recordBXReview');await wait("!candidateBusy&&assetModel?.expert_reviews?.length===1",'BX review record');
 await go('deliver');
 const linkedFormats=['proposal.html','presentation.html','plan.svg','data.json'],urls=[];
 for(const format of linkedFormats){
  await click(`#deliverFormats [data-format="${format}"]`);
  const action=await evaljs("[...document.querySelectorAll('#exportLinks a[href]')].map(a=>a.href)");
  assert(action.length===1&&new URL(action[0]).pathname.endsWith('/'+format),'Single current-format action: '+format);
  urls.push(action[0]);
 }
 await click('#deliverFormats [data-format="dxf"]');
 assert(await evaljs("exportLinks.childElementCount===1&&exportLinks.firstElementChild===cadcraftOpen&&!cadcraftOpen.disabled"),'DXF uses its candidate action');
 await click('#deliverFormats [data-format="proposal.html"]');
 const output=await evaljs(`(async()=>{const links=${JSON.stringify(urls)};const responses=await Promise.all(links.map(url=>fetch(url)));const texts=await Promise.all(responses.map(r=>r.text()));const m=JSON.parse(texts[3]);const frame=document.querySelector('#deliverPreview iframe'),p=new URL(frame.src),u=new URL(links[0]);return {statuses:responses.map(r=>r.status),revision:m.revision,source:m.human_source_reviews[0].source_revision,bx:m.expert_reviews[0].source_revision,case:m.case_id,proposal:texts[0].includes(m.case_id)&&texts[0].includes('Revision '+m.revision),presentation:texts[1].includes(m.case_id)&&texts[1].includes('Revision '+m.revision),svg:texts[2].includes('<svg'),preview:frame.sandbox.length===0&&p.pathname===u.pathname&&[...u.searchParams].every(([k,v])=>p.searchParams.get(k)===v),bound:responses.every(r=>r.headers.get('X-Exhibit-Source-Revision')===String(plan.source_revision)&&r.headers.get('X-Exhibit-Candidate-Revision')===String(m.revision)&&r.headers.get('X-Exhibit-Snapshot')===outputSnapshot)}})()`);
 assert(output.statuses.every(x=>x===200)&&output.revision===output.source&&output.revision===output.bx&&output.proposal&&output.presentation&&output.svg&&output.preview&&output.bound,'Outputs do not match the reviewed candidate Revision '+JSON.stringify(output));
 const oldHref=await evaljs("document.querySelector('#exportLinks a').href");
 const oldPreview=await evaljs("document.querySelector('#deliverPreview iframe').src");
 const reviewedJson=urls[3];
 const readReview=`(async()=>{const r=await fetch(${JSON.stringify(reviewedJson)});const m=await r.json();return {status:r.status,source:r.headers.get('X-Exhibit-Source-Revision'),input:plan?.source_sha256,snapshot:r.headers.get('X-Exhibit-Snapshot'),revision:m.revision,concept:m.selected_concept_id,bx:m.expert_reviews?.length,references:m.human_source_reviews?.length,stage:document.body.dataset.stage,next:document.querySelector('#quickGenerate').textContent};})()`;
 await noToast();await go('brief');
 const beforeRecovery=await evaljs(readReview),unexpectedRecovery=await evaljs(briefRecoveryVisible);
 assert(beforeRecovery.status===200&&beforeRecovery.revision===1&&beforeRecovery.concept==='CON-FLOW'&&beforeRecovery.bx===1&&beforeRecovery.references===1&&beforeRecovery.next==='산출물 확인','Brief revisit must start with the reviewed candidate: '+JSON.stringify(beforeRecovery));
 await capture('brief-current-candidate-1440');
 // A retained/synthetic activation must not bypass the generation preflight either.
 await evaljs(`!!document.querySelector('${briefGenerate}')?.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}))`);
 await wait('!loading&&!candidateBusy','Brief recovery preflight settles');
 const afterRecovery=await evaljs(readReview);
 assert(!unexpectedRecovery&&JSON.stringify(beforeRecovery)===JSON.stringify(afterRecovery),'Current candidate must not offer regeneration or lose its reviewed JSON: '+JSON.stringify({unexpectedRecovery,beforeRecovery,afterRecovery}));
 await go('deliver');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1024,height:768,deviceScaleFactor:1,mobile:false});
 await noToast();
 const proposal=await htmlPreview('proposal.html');
 await click('#deliverFormats [data-format="presentation.html"]');
 const presentation=await htmlPreview('presentation.html');
 review.preview={proposal,presentation};
 review.previewIsolation=await evaljs(`(async()=>{const frame=document.querySelector('#deliverPreview iframe'),url=new URL(frame.src),p=await fetch(url);return frame.getAttribute('sandbox')===''&&frame.contentDocument===null&&p.headers.get('X-Exhibit-Snapshot')===outputSnapshot&&p.headers.get('X-Exhibit-Source-Revision')===String(plan.source_revision)&&p.headers.get('X-Exhibit-Candidate-Revision')===String(assetModel.revision)})()`);
 await capture('deliverables-presentation-1024');
 review.standalone={proposal:await standaloneHtml(oldHref,false),presentation:await standaloneHtml(await evaljs("document.querySelector('#exportLinks a[href*=\"presentation.html\"]').href"),true)};
 await click('#deliverFormats [data-format="proposal.html"]');
 const scenes=['dashboard','brief','concept','spatial','critique','deliver'];
 const names=['project','brief','concept','spatial','critique','deliverables'];
 for(const [width,height] of [[1440,900],[1024,768],[390,844],[320,844]]){
  await cmd('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<=760});
  for(const [i,stage] of scenes.entries()){
   await go(stage);if(stage==='concept'&&await evaljs("!document.querySelector('#conceptDetail').hidden"))await click('#conceptDetail [data-close-detail]');
   if(stage==='critique')await click('[data-pane=critiqueIssues]');
   if(stage==='deliver')await htmlPreview('proposal.html');
   await new Promise(r=>setTimeout(r,240));
   const layout=await evaljs(`({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth,width:innerWidth,active:document.querySelectorAll('.workbench-view:not([hidden])').length})`);
   assert(layout.scroll===layout.client&&layout.active===1,'Overflow or duplicate layout '+stage+' @'+width+' '+JSON.stringify(layout));
   await capture(names[i]+'-'+width);
  }
 }
 review.tablet=[];
 for(const width of [1024,960]){
  await cmd('Emulation.setDeviceMetricsOverride',{width,height:768,deviceScaleFactor:1,mobile:false});
  await go('spatial');
  await evaljs("document.querySelector('#workflowNav [data-stage=spatial]').focus();true");await key('ArrowDown',40);
  const nav=await evaljs(`(()=>{const nav=document.querySelector('#workflowNav');const tabs=[...nav.querySelectorAll('[role=tab]')];return {labels:tabs.map(t=>{const label=t.lastElementChild,r=label.getBoundingClientRect(),b=t.getBoundingClientRect();return {text:label.textContent,visible:r.width>10&&r.height>10&&getComputedStyle(label).clipPath==='none'&&r.left>=b.left&&r.right<=b.right,progress:t.dataset.progress}}),active:document.activeElement===tabs[4]&&tabs[4].getAttribute('aria-selected')==='true'&&tabs[4].tabIndex===0,roving:tabs.filter(t=>t.tabIndex===0).length,orientation:nav.getAttribute('aria-orientation')}})()`);
  const ax=(await cmd('Accessibility.getFullAXTree')).nodes.filter(n=>n.role?.value==='tab'&&!n.ignored);
  nav.names=ax.map(n=>n.name.value);
  nav.resources=false;
  review.tablet.push({width,...nav});
  const railVisible=await evaljs("document.querySelector('#resourceMenu').getBoundingClientRect().width>0");
  const openResources=async()=>{if(!await evaljs("document.querySelector('#resourceMenu').open"))await tap('#resourceMenu summary')};
  if(railVisible){
   await cmd('Emulation.setTouchEmulationEnabled',{enabled:true});
   await openResources();await tap('#resourceMenu [data-go=concept]');
   const refs=await evaljs("!document.querySelector('#view-concept').hidden&&document.activeElement.id==='refs'");
   await openResources();await tap('#resourceMenu [data-settings=dxf]');
   const dxf=await evaljs("!document.querySelector('#view-spatial').hidden&&document.querySelector('#inputPane').open&&document.querySelector('#dxfDetails').open");
   await click('#inputPane [data-close-dialog]');await openResources();await tap('#resourceMenu [data-example]');
   const example=await evaljs("document.querySelector('#exampleDialog').open&&document.activeElement.id==='example'");
   await click('#exampleDialog [data-close-dialog]');
   await go('critique');
   await tap('#workflowNav [data-stage=spatial]');
   await cmd('Emulation.setTouchEmulationEnabled',{enabled:false});
   review.tablet.at(-1).resources=refs&&dxf&&example;
   review.tablet.at(-1).touch=await evaljs("document.querySelector('#workflowNav [data-stage=spatial]').getAttribute('aria-selected')==='true'");
  }
  await go('spatial');await capture('spatial-nav-'+width);
 }
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await go('spatial');
 await wait("Math.abs(document.querySelector('.asset-hit').getBoundingClientRect().width-44)<.2",'screen-sized exhibit target');
 const beforePan=await evaljs("({model:JSON.stringify(assetModel),box:document.querySelector('.spatial-drawing').getAttribute('viewBox')})");
 await click('#canvasZoomIn');await click('#canvasPan summary');await tap('[data-canvas-pan="1,0"]');
 assert(await evaljs(`JSON.stringify(assetModel)===${JSON.stringify(beforePan.model)}&&document.querySelector('.spatial-drawing').getAttribute('viewBox')!==${JSON.stringify(beforePan.box)}&&Math.abs(document.querySelector('.asset-hit').getBoundingClientRect().width-44)<.2&&Math.abs(document.querySelector('.asset-dot').getBoundingClientRect().width-28)<.2`),'Tap panning and zoom must preserve model/Revision and readable screen-sized exhibit markers');
 await evaljs("document.querySelector('[data-canvas-pan]').focus();true");await key('Escape',27);
 assert(await evaljs("!document.querySelector('#canvasPan').open&&document.activeElement.matches('#canvasPan summary')"),'Closing pan controls must return focus to their visible disclosure');
 await click('#canvasFit');assert(await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")===beforePan.box,'Fit must restore the original drawing view after panning');
 assert(await evaljs("!document.querySelector('#sheetDetails').open&&document.querySelector('#sheetSummary').textContent.includes('미승인')"),'Mobile drawing metadata must start compact with the unapproved Revision context visible');
 await click('#sheetDetails summary');
 await wait("document.querySelector('[data-title-block=scale] .scale-mark')?.getBoundingClientRect().width>0",'scale after disclosure');
 assert(await evaljs("(()=>{const e=document.querySelector('[data-title-block=scale]');return Math.abs(e.querySelector('.scale-mark').getBoundingClientRect().width-Number(e.dataset.pxPerMeter)*parseFloat(e.querySelector('b').textContent))<.1})()"),'Expanded mobile scale must match the current SVG view');
 await click('#sheetDetails summary');
 const pin=await evaljs("(()=>{const r=document.querySelector('.asset-pin circle').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()");
 await cmd('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...pin});
 await cmd('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...pin});
 await wait("!document.querySelector('#inspectorPane').hidden",'mobile pin interaction');
 const mobileEdit=await evaljs("(()=>{const r=s=>document.querySelector(s).getBoundingClientRect().toJSON(),v=document.querySelector('#view-spatial');return {button:r('#moveAsset'),panel:r('#inspectorPane'),nav:r('#workflowNav'),transform:getComputedStyle(v).transform,position:getComputedStyle(document.querySelector('#inspectorPane')).position}})()");
 assert(mobileEdit.button.bottom<=mobileEdit.nav.top&&mobileEdit.button.top>=mobileEdit.panel.top,'Mobile edit action must sit above fixed navigation '+JSON.stringify(mobileEdit));
 await capture('spatial-selected-390');
 await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
 await evaljs("document.querySelector('#editAssetX').value=(Number(document.querySelector('#editAssetX').value)+0.1).toFixed(2);true");
 await cmd('Emulation.setTouchEmulationEnabled',{enabled:true});
 await tap('#moveAsset');
 await wait("!candidateBusy&&assetModel?.revision===2&&document.querySelector('.toast-text')?.textContent.includes('검증을 통과')",'mobile touch save success');
 const mobileToast=await evaljs(`(()=>{const toast=document.querySelector('.toast'),r=toast.getBoundingClientRect();return {reduced:getComputedStyle(toast).animationName==='none',actions:['moveAsset','undoAsset'].map(id=>{const b=document.getElementById(id),a=b.getBoundingClientRect();return !b.disabled&&b.contains(document.elementFromPoint(a.x+a.width/2,a.y+a.height/2))&&(r.bottom<=a.top||r.top>=a.bottom||r.right<=a.left||r.left>=a.right)})}})()`);
 review.mobileToast=mobileToast;
 await capture('spatial-saved-toast-390');
 if(mobileToast.actions.every(Boolean))await tap('#undoAsset');else await click('#undoAsset');
 await wait("!candidateBusy&&assetModel?.revision===1&&document.querySelector('.toast:last-child .toast-text')?.textContent.includes('되돌렸습니다')",'mobile undo');
 await tap('.toast:last-child .toast-close');
 review.mobileToast.dismissed=await evaljs("document.querySelector('.toast:last-child').classList.contains('is-leaving')");
 await cmd('Emulation.setTouchEmulationEnabled',{enabled:false});
 await click('#inspectorPane [data-close-detail]');
 await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
 await go('brief');await evaljs("window.qaGoal=document.querySelector('#briefGoal').value;document.querySelector('#briefGoal').value='';true");await click('#saveBrief');
 assert(await evaljs("document.activeElement.id==='briefGoal'&&document.activeElement.getAttribute('aria-invalid')==='true'&&getComputedStyle(document.activeElement).animationName==='none'"),'Reduced motion must preserve validation but suppress shake');
 await evaljs("document.querySelector('#briefGoal').value=window.qaGoal;document.querySelector('#briefGoal').dispatchEvent(new Event('input',{bubbles:true}));true");
 await cmd('Emulation.setEmulatedMedia',{features:[]});
 await go('brief');await click('#saveBrief');await go('deliver');
 assert(await evaljs("!document.querySelector('#deliverStale').hidden&&document.querySelector('#exportLinks a')===null&&document.querySelector('#applyChoice').disabled"),'Stale inputs must block export and apply');
 await noToast();
 await capture('deliverables-stale-390');
 await go('brief');
 assert(await evaljs(briefRecoveryVisible),'Stale Brief must offer regeneration again');
 await click(briefGenerate);
 await wait("!loading&&assetModel&&!stalePlan&&document.querySelector('#briefStale').hidden",'regeneration after Brief invalidates candidate');
 assert(!await evaljs(briefRecoveryVisible),'Successful recovery must remove the Brief generation action again');
 await sample('compact_72');
 await wait("plan===null && !JSON.parse(document.querySelector('#program').value).brief",'sample without narrative loaded');
 await go('brief');
 assert(await evaljs(`!(${briefRecoveryVisible})&&document.querySelector('#briefSaved').hidden`),'Loading a different input must not carry over an old Brief save confirmation or recovery action');
 await evaljs("showWorkbench('spatial');true");
 await click('#spatialGenerate');
 await wait("!loading&&plan&&plan.valid_count>=1&&comparison&&assetModel",'no-visit-order comparison');
 assert(await evaljs(`fetch(${JSON.stringify(oldHref)}).then(r=>r.status)`)===409,'Old export must not resolve a reused candidate ID');
 assert(await evaljs(`fetch(${JSON.stringify(oldPreview)}).then(r=>r.status)`)===409,'Old HTML preview must not resolve a reused candidate ID');
 assert(await evaljs("[...document.querySelectorAll('#candidates .inside p')].every(p=>!p.textContent.includes('미평가m'))"),'Unmeasured distance must not append m');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1280,height:800,deviceScaleFactor:1,mobile:false});
 await evaljs("showWorkbench('spatial');true");
 await evaljs("document.querySelector('.asset-pin').dispatchEvent(new MouseEvent('click',{bubbles:true}));true");
 assert(await evaljs("(()=>{const c=document.querySelector('#drawingSlot').getBoundingClientRect(),i=document.querySelector('#inspectorPane').getBoundingClientRect();return i.left>=c.right&&i.width>=250})()"),'1280px selected Inspector must remain beside canvas');
 await capture('spatial-selected-1280');await click('#inspectorPane [data-close-detail]');
 await cmd('Emulation.setDeviceMetricsOverride',{width:960,height:768,deviceScaleFactor:1,mobile:false});
 assert(await evaljs("(()=>{const s=document.querySelector('#workspaceState'),r=s.getBoundingClientRect();return getComputedStyle(s).display!=='none'&&r.right<=innerWidth&&r.left>=0})()"),'960px Revision state must be visible in header');
 await capture('spatial-960');
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await cmd('Page.reload',{ignoreCache:true});
 await wait("document.querySelector('#view-dashboard') && document.querySelector('#view-dashboard').hidden===false",'mobile dashboard');
 await sample('lshape_216');
 await go('spatial');await click('#spatialGenerate');
 await wait("!loading&&plan&&plan.valid_count>=1&&assetModel?.zones.length>0",'mobile L-shape candidates');
 const mobileCTA=await evaljs("(()=>{const r=document.querySelector('#quickGenerate').getBoundingClientRect();return r.width>=90&&r.left>=0&&r.right<=innerWidth&&r.bottom<=innerHeight})()");
 assert(mobileCTA,'Mobile generate action must remain reachable');
 assert(await evaljs("document.documentElement.scrollWidth===document.documentElement.clientWidth"),'Mobile page must not overflow horizontally');
 await wait("document.querySelectorAll('.zone-label-id').length===assetModel.zones.length",'L-shape labels');await capture('spatial-lshape-390');
 const lshape=await evaljs("({area:coverCandidate().metrics.site_area_m2,zones:assetModel.zones.length})");
 await click('#spatialSettings');await click('#dxfDetails summary');
 const dxf=await evaljs(`(async()=>{const r=await fetch('/api/example.dxf');const bytes=await r.blob();const files=new DataTransfer();files.items.add(new File([bytes],'example_assumed_site.dxf'));document.querySelector('#dxfFile').files=files.files;return {status:r.status,size:bytes.size}})()`);
 assert(dxf.status===200&&dxf.size>0,'DXF example not served');await click('#inspectDXF');
 await wait("!cadPending&&pendingCad?.approved===false&&!document.querySelector('#cadReview').classList.contains('hide')",'DXF inspect');
 await evaljs("window.qaProgram=document.querySelector('#program').value;pendingCad.token=(pendingCad.token[0]==='0'?'1':'0')+pendingCad.token.slice(1);true");
 await click('#acceptCadReview');await wait("!cadPending&&pendingCad===null&&document.querySelector('#settingsFeedback').textContent.includes('만료')",'expired DXF validation token');
 assert(await evaljs("window.qaProgram===document.querySelector('#program').value"),'Expired CAD token must not change program');
 await click('#inspectDXF');await wait("!cadPending&&pendingCad?.approved===false",'DXF inspect retry');
 await click('#acceptCadReview');await wait("!cadPending&&JSON.parse(document.querySelector('#program').value).site.status==='drawing_imported_unverified'",'DXF review apply to input only');
 assert(await evaljs("plan===null&&document.querySelector('#settingsFeedback').textContent.includes('원본에는 저장되지 않았습니다')"),'DXF should invalidate candidates without changing source');
 await click('#inputPane [data-close-dialog]');await sample('compact_72_brief');await go('spatial');
 await click('#spatialSettings');
 await evaljs("window.qaValidProgram=document.querySelector('#program').value;document.querySelector('#program').value='{';document.querySelector('#program').dispatchEvent(new Event('input',{bubbles:true}));true");
 await click('#formatJSON');
 await evaljs("document.querySelector('#program').value='{ ';document.querySelector('#program').dispatchEvent(new Event('input',{bubbles:true}));true");
 assert(await evaljs("document.querySelector('#program').getAttribute('aria-invalid')==='true'&&!!document.querySelector('#settingsFeedback .error')"),'Malformed JSON must retain its parse error while still malformed');
 await evaljs("document.querySelector('#program').value=window.qaValidProgram;document.querySelector('#program').dispatchEvent(new Event('input',{bubbles:true}));true");
 assert(await evaljs("!document.querySelector('#program').hasAttribute('aria-invalid')&&!document.querySelector('#settingsFeedback .error')"),'Valid JSON must clear its parse error without changing the saved project');
 await click('#inputPane [data-close-dialog]');
 await evaljs(`window.qaFetch=window.fetch;window.fetch=(url,opts)=>url==='/api/general/generate'?new Promise(resolve=>{window.qaRelease=()=>window.qaFetch(url,opts).then(resolve)}):window.qaFetch(url,opts);true`);
 await click('#spatialGenerate');await wait("loading&&typeof window.qaRelease==='function'",'hold generation response');
 await click('#spatialSettings');await evaljs("(()=>{const p=document.querySelector('#program');p.value=p.value.replace('PJT-BRIEF-DEMO','PJT-NEW-INPUT');p.dispatchEvent(new Event('input',{bubbles:true}));window.fetch=window.qaFetch;window.qaRelease();return true})()");
 await wait("!loading&&plan===null&&document.querySelector('#projectName').dataset.projectId==='PJT-NEW-INPUT'",'late result discarded');
 assert(await evaljs("document.querySelector('#applyChoice').disabled&&document.querySelectorAll('#exportLinks a').length===0"),'Late generation response cannot re-enable stale commands');
 await evaljs("(()=>{const p=document.querySelector('#program'),o=JSON.parse(p.value);o.site.boundary=[];p.value=JSON.stringify(o);p.dispatchEvent(new Event('input',{bubbles:true}));return true})()");
 await click('#generate');await wait("!loading&&plan===null&&document.querySelector('#preview [data-settings=json]')&&document.querySelector('#feedback .error')",'invalid spatial input recovery');
 const afterProject=await evaljs("fetch('/api/model').then(r=>r.json()).then(x=>JSON.stringify(x.model))");
 assert(originalProject===afterProject,'Browser regression must not persist changes to the original project');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await spatialSnapshots();
 await conceptSnapshots();
 assert(!errors.length,'Uncaught browser script error: '+JSON.stringify(errors));
 const failures=[
  ...Object.entries({compareFocus:review.compareFocus,compareNextTab:review.compareNextTab,
   proposal:proposal.visible&&proposal.visibleButtons===0&&proposal.revision===String(output.revision),
   presentation:presentation.visible&&presentation.visibleSlides===1&&presentation.visibleButtons===0&&presentation.revision===String(output.revision),
   previewIsolation:review.previewIsolation,
   standalone:review.standalone.proposal.printCalls===1&&review.standalone.presentation.before==='1/7'&&review.standalone.presentation.after==='2/7'&&review.standalone.presentation.printCalls===1,
   mobileToast:mobileToast.reduced&&mobileToast.actions.every(Boolean)&&mobileToast.dismissed,
   tablet:review.tablet.every(x=>x.active&&x.roving===1&&x.orientation==='vertical'&&x.resources&&x.touch&&x.labels.length===6&&x.names.length===6&&new Set(x.labels.map(t=>t.text)).size===6&&x.labels.every(t=>t.visible&&x.names.some(n=>n.startsWith(t.text)))&&x.labels.filter(t=>t.progress==='done').length>=3)
  }).filter(([,pass])=>!pass).map(([name])=>name)
 ];
 recordEvidence('DESIGNER_REVIEW_REGRESSIONS',{...review,failures});
 assert(!failures.length,'Designer review regressions: '+failures.join(', '));
 const results={browser:'Chrome headless',tabs:tabCount,brief_inputs:true,generated_candidates:count,
  brief_recovery:{first:true,current_preserved:afterRecovery,stale:true,different_input_reset:true},
  concept_cards:concepts,spatial_compare:true,vector_thumbnails:true,asset_pin:true,asset_move_revision:moved,
  asset_undo:true,mobile_next_action_visible:mobileCTA,deliverable_links:urls.length,output,lshape,dxf,sheet,mobile_edit_above_dock:true,late_result_discarded:true,reduced_motion:true,expired_dxf_rejected:true,original_unchanged:true,uncaught_js_errors:errors.length};
 recordEvidence('BROWSER_WORKBENCH_E2E',results);
 const sourceHashes=Object.fromEntries(['general_studio.html','workbench_ui.js','workbench_ui.css','workbench_refinement.js','workbench_refinement.css'].map(file=>[file,createHash('sha256').update(fs.readFileSync(new URL('../'+file,import.meta.url))).digest('hex')]));
 fs.writeFileSync(path.join(after,'browser-regression.json'),JSON.stringify({testedAt:new Date().toISOString(),browser:await cmd('Browser.getVersion'),sourceHashes,evidence},null,2));
 }
}finally{
 await cmd('Page.close').catch(()=>{});
 socket.close();
}
