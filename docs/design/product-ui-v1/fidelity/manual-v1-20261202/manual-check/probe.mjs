/* No extra browser dependency: Chrome's built-in local DevTools protocol. */
import fs from 'node:fs';
import path from 'node:path';
const root=process.env.EXO_CDP_URL||'http://127.0.0.1:9222';
const studio=process.env.EXO_STUDIO_URL;
if(!studio)throw Error('Set EXO_STUDIO_URL to an isolated QA server before running this probe.');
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
async function sample(key){
 await wait("!sampleLoading&&document.querySelector('#program').value.includes('project_id')",'initial program');
 await go('dashboard');await click('.project-utilities [data-example]');
 await evaljs(`document.querySelector('#example').value=${JSON.stringify(key)};true`);await click('#loadExample');
 await wait(`!sampleLoading&&!document.querySelector('#exampleDialog').open&&document.querySelector('#program').value.includes('project_id')`,'loaded '+key);
}
await cmd('Runtime.enable');await cmd('Page.enable');
await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
await cmd('Page.navigate',{url:studio});
await wait("document.querySelector('#coverTitle')&&!sampleLoading&&document.querySelector('#program').value.includes('project_id')",'initial');
await capture('first-load-1440');
await sample('compact_72_brief');await go('spatial');await click('#spatialGenerate');
await wait('!loading&&!candidateBusy&&assetModel','generated');

const report={environment:{...await cmd('Browser.getVersion'),...await evaljs("({os:navigator.platform,dpr:devicePixelRatio,at:new Date().toISOString(),fixture:'compact_72_brief'})")},layouts:[],viewport:[],text:[],spacing:[],pins:[]};
await go('brief');
report.controls=await evaljs("(()=>{const c=getComputedStyle(document.querySelector('#briefGoal'));return {border:c.borderColor,background:c.backgroundColor,type:c.fontSize,label:getComputedStyle(document.querySelector('label[for=briefGoal]')).fontSize}})()");
await go('concept');await click('#conceptGallery .concept-tile:nth-child(2) button');
await wait("!candidateBusy&&assetModel?.selected_concept_id==='CON-HERO'",'second concept selected');
await click('#conceptDetail [data-close-detail]');
await wait("getComputedStyle(document.querySelector('#view-concept')).opacity==='1'",'settled concept');
await capture('concept-selected-1440');
report.selection=await evaljs("({label:document.querySelector('#conceptSelection').textContent,marks:document.querySelectorAll('.concept-selected').length,pressed:document.querySelectorAll('[data-workbench-concept][aria-pressed=true]').length})");
await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
await go('spatial');await wait("getComputedStyle(document.querySelector('#view-spatial')).opacity==='1'",'settled spatial');
const modelBefore=await evaljs("JSON.stringify(assetModel)"),fit=await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')");
for(let i=0;i<3;i++){
 report.pins.push(await evaljs("(()=>{const dot=document.querySelector('.asset-dot').getBoundingClientRect(),hit=document.querySelector('.asset-hit').getBoundingClientRect();return {dot:dot.width,hit:hit.width,viewBox:document.querySelector('.spatial-drawing').getAttribute('viewBox')}})()"));
 await click('#canvasZoomIn');
}
await click('#canvasPan summary');
const panBefore=await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')");
await click('[data-canvas-pan=\"1,0\"]');
report.pan={changed:await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")!==panBefore,modelPreserved:await evaljs("JSON.stringify(assetModel)")===modelBefore};
await capture('spatial-pan-390');
await click('#canvasPan summary');await click('#canvasFit');
report.pan.fitRestored=await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")===fit;
await click('#sheetDetails summary');
await wait("document.querySelector('[data-title-block=scale] .scale-mark')?.getBoundingClientRect().width>0",'expanded scale');
report.sheet=await evaljs("(()=>{const e=document.querySelector('[data-title-block=scale]');return {open:document.querySelector('#sheetDetails').open,bar:e.querySelector('.scale-mark').getBoundingClientRect().width,expected:+e.dataset.pxPerMeter*parseFloat(e.querySelector('b').textContent),text:document.querySelector('#sheetSummary').textContent}})()");
await capture('spatial-sheet-details-390');await click('#sheetDetails summary');
await click('#spatialSettings');
await evaljs("document.querySelector('#optionCount').value='4';document.querySelector('#optionCount').dispatchEvent(new Event('change',{bubbles:true}));true");
await click('#inputPane [data-close-dialog]');await click('#spatialGenerate');
await wait('!loading&&!candidateBusy&&assetModel&&plan.candidates.length===4','four candidates');
const scenes=['dashboard','brief','concept','spatial','critique','deliver'];
async function inspect(){
 return evaljs("(()=>{const scope=document.querySelector('#view-'+workbenchStage),elements=[...document.querySelectorAll('.product-header button,#workflowNav button'),...scope.querySelectorAll('button,input,textarea,select,summary')].filter(e=>e.checkVisibility()&&!e.closest('svg'));return {stage:workbenchStage,width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth,clipped:elements.filter(e=>{const r=e.getBoundingClientRect();return r.left<-.5||r.right>innerWidth+.5}).map(e=>({id:e.id,text:e.textContent.slice(0,40),x:e.getBoundingClientRect().x,width:e.getBoundingClientRect().width})),cutButtons:elements.filter(e=>e.tagName==='BUTTON'&&(e.scrollWidth>e.clientWidth+2||e.scrollHeight>e.clientHeight+2)).map(e=>({id:e.id,text:e.textContent.slice(0,40),size:[e.clientWidth,e.clientHeight,e.scrollWidth,e.scrollHeight]}))}})()");
}
for(const width of [320,960,1280]){
 await cmd('Emulation.setDeviceMetricsOverride',{width,height:width===320?844:900,deviceScaleFactor:1,mobile:width===320});
 for(const stage of scenes){
  await go(stage);await wait("getComputedStyle(document.querySelector('#view-'+workbenchStage)).opacity==='1'",'layout settled');
  report.layouts.push(await inspect());
  if(width===320&&stage==='spatial'){await capture('spatial-four-options-320');await click('#spatialMore summary');report.viewport.push(await inspect());await capture('spatial-four-tools-320');await click('#spatialMore summary');}
 }
}
for(const mode of ['text','spacing']){
 await cmd('Emulation.setDeviceMetricsOverride',{width:mode==='text'?1280:390,height:mode==='text'?900:844,deviceScaleFactor:1,mobile:mode==='spacing'});
 for(const stage of scenes){
  await go(stage);await wait("getComputedStyle(document.querySelector('#view-'+workbenchStage)).opacity==='1'",'type settled');
  if(mode==='text')await evaljs("window.qaFontStyles=[...document.querySelectorAll('html,body,body *')].filter(e=>!(e instanceof SVGElement)&&!e.closest('svg')&&!['SCRIPT','STYLE'].includes(e.tagName)).map(e=>[e,e.style.getPropertyValue('font-size'),e.style.getPropertyPriority('font-size'),parseFloat(getComputedStyle(e).fontSize)]);qaFontStyles.forEach(([e,v,p,n])=>e.style.setProperty('font-size',n*2+'px','important'));true");
  else await evaljs("(()=>{const s=document.createElement('style');s.id='qa-spacing';s.textContent='body *:not(svg,svg *){line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}';document.head.append(s);return true})()");
  await new Promise(r=>setTimeout(r,200));
  report[mode].push(await inspect());await capture(mode+'-'+stage);
  if(mode==='text')await evaljs("qaFontStyles.forEach(([e,v,p])=>v?e.style.setProperty('font-size',v,p):e.style.removeProperty('font-size'));delete window.qaFontStyles;true");
  else await evaljs("document.querySelector('#qa-spacing').remove();true");
 }
}
report.errors=errors;
fs.writeFileSync(path.join(after,'manual-probe.json'),JSON.stringify(report,null,2));
console.log('MANUAL_PROBE '+JSON.stringify(report));
socket.close();
