/* VQ-01..03 regression: real Chrome CDP, read-only UI navigation and sample data. */
import fs from 'node:fs';
import path from 'node:path';
const root=process.env.EXO_CDP_URL||'http://127.0.0.1:9222';
const studio=process.env.EXO_STUDIO_URL||'http://127.0.0.1:8765/general';
const targets=await(await fetch(root+'/json/list')).json();
const page=targets.find(x=>x.url==='about:blank'&&x.webSocketDebuggerUrl)||
  await(await fetch(root+'/json/new?about:blank',{method:'PUT'})).json();
const socket=new WebSocket(page.webSocketDebuggerUrl);
const pending=new Map(),errors=[];let id=0;
socket.addEventListener('message',e=>{
 const m=JSON.parse(e.data);
 if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails?.text||'uncaught exception');
 if(m.id&&pending.has(m.id)){const r=pending.get(m.id);pending.delete(m.id);m.error?r.reject(Error(m.error.message)):r.resolve(m.result)}
});
await new Promise((resolve,reject)=>{socket.addEventListener('open',resolve,{once:true});socket.addEventListener('error',reject,{once:true})});
function cmd(method,params={}){return new Promise((resolve,reject)=>{const seq=++id;pending.set(seq,{resolve,reject});socket.send(JSON.stringify({id:seq,method,params}))})}
async function evaluate(expression){
 const r=await cmd('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
 if(r.exceptionDetails)throw Error(r.exceptionDetails.text||JSON.stringify(r.exceptionDetails));
 return r.result.value;
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function wait(expr,name,timeout=12000){
 const start=Date.now();while(Date.now()-start<timeout){if(await evaluate(expr).catch(()=>false))return;await sleep(120)}
 throw Error('TIMEOUT '+name);
}
const assert=(ok,message)=>{if(!ok)throw Error(message)};
const dir=process.env.EXO_QA_OUTPUT||'workspace';
fs.mkdirSync(dir,{recursive:true});
const screenshots=path.join(dir,'qa-p1-');
const results={viewports:[],navKeyboard:false,invalidJson:false,errors:0};
try{
 await cmd('Page.enable');await cmd('Runtime.enable');
 for(const [width,height] of [[1440,900],[1280,800],[1024,768],[960,768],[390,844]]){
  await cmd('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});
  await cmd('Page.navigate',{url:studio});
  await wait("document.querySelector('#projectName')&&document.querySelector('#program')&&document.querySelector('#view-dashboard')&&!document.querySelector('#view-dashboard').hidden",'page load');
  await wait("document.querySelector('#program').value.includes('project_id')&&document.querySelector('#projectName').dataset.projectId",'project sync');
  const initial=await evaluate("({name:document.querySelector('#projectName').textContent,meta:document.querySelector('#projectContext small').textContent,id:JSON.parse(document.querySelector('#program').value).project_id,area:Number(document.querySelector('#projectName').dataset.siteArea),selected:document.querySelector('#example').value})");
  assert(initial.name.includes(initial.id),'Initial header project ID diverges @'+width+': '+JSON.stringify(initial));
  assert(initial.meta.includes(initial.area+'㎡'),'Initial header site area diverges @'+width+': '+JSON.stringify(initial));
  if(width===1440||width===390){
   fs.writeFileSync(screenshots+'default-120-'+width+'.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
  }
  await evaluate("document.querySelector('.project-utilities [data-example]').click();document.querySelector('#example').value='compact_72_brief';document.querySelector('#loadExample').click();true");
  await wait("document.querySelector('#projectName').dataset.projectId==='PJT-BRIEF-DEMO'&&document.querySelector('#projectName').dataset.siteArea==='72'",'72m2 loaded');
  const context=await evaluate("({name:document.querySelector('#projectName').textContent,meta:document.querySelector('#projectContext small').textContent,id:document.querySelector('#projectName').dataset.projectId,area:document.querySelector('#projectName').dataset.siteArea,program:JSON.parse(document.querySelector('#program').value).project_id})");
  assert(context.meta.includes('72㎡')&&context.name.includes(context.id),'Loaded header mismatch @'+width+': '+JSON.stringify(context));
  await evaluate("showWorkbench('dashboard');true");
  await sleep(100);
  fs.writeFileSync(screenshots+'project-'+width+'.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
  if(width===1440||width===390){
    await evaluate("showWorkbench('brief');document.querySelector('#quickGenerate').click();true");
    await wait("typeof plan!=='undefined'&&plan&&plan.valid_count>=3",'generated 3 plans '+width,25000);
    await wait("typeof loading!=='undefined'&&!loading&&document.body.dataset.stage==='spatial'",'generator completed and workbench navigated '+width,15000);
    await evaluate("showWorkbench('dashboard');true");await sleep(180);
    fs.writeFileSync(screenshots+'project-generated-'+width+'.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
  }
  await evaluate("showWorkbench('deliver');true");
  await sleep(120);
  const nav=await evaluate("(()=>{const bar=document.querySelector('#workflowNav');const tab=bar.querySelector('[data-stage=deliver]');const b=bar.getBoundingClientRect(),t=tab.getBoundingClientRect();const progress=document.querySelector('#workflowProgress');const p=progress.getBoundingClientRect();return {active:tab.getAttribute('aria-selected'),left:t.left,right:t.right,barLeft:b.left,barRight:b.right,progressLeft:p.left,progress:progress.textContent,scroll:bar.scrollLeft,scrollWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,innerWidth:innerWidth}})()");
  assert(nav.active==='true','Deliverable tab not selected @'+width);
  assert(nav.left>=nav.barLeft-2&&nav.right<=nav.barRight+3,'Deliverable tab obscured @'+width+': '+JSON.stringify(nav));
  assert(nav.scrollWidth===nav.clientWidth,'Page overflow @'+width+': '+JSON.stringify(nav));
  if(width===390)assert(nav.progress==='현재 단계 2 컨셉','Progress should reflect project, not viewing tab '+JSON.stringify(nav));
  fs.writeFileSync(screenshots+'deliver-'+width+'.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
  const record={width,height,header:context.name+' / '+context.meta,lastTabVisible:true,navScroll:nav.scroll};
  if(width===390){
    const dock=await evaluate("(()=>{const d=document.querySelector('#workflowNav').getBoundingClientRect();return {top:d.top,bottom:d.bottom,left:d.left,right:d.right,controls:[...document.querySelectorAll('#workflowNav [role=tab]')].map(el=>({text:el.lastElementChild.textContent.trim(),size:parseFloat(getComputedStyle(el).fontSize),width:el.getBoundingClientRect().width}))}})()");
    assert(dock.left>=0&&dock.right<=width,'Dock horizontal overflow '+JSON.stringify(dock));
    assert(dock.controls.length===6&&dock.controls.every(x=>x.size>=12&&x.width>=44&&x.text),'Six readable dock controls not visible '+JSON.stringify(dock));
    await evaluate("showWorkbench('brief');document.querySelector('#saveBrief').scrollIntoView({block:'end',behavior:'instant'});true");
    await sleep(150);
    const scroll=await evaluate("(()=>{const b=document.querySelector('#saveBrief').getBoundingClientRect(),dock=document.querySelector('#workflowNav').getBoundingClientRect();return {buttonBottom:b.bottom,buttonTop:b.top,dockTop:dock.top,scrollY,scrollHeight:document.documentElement.scrollHeight,viewport:innerHeight}})()");
    assert(scroll.buttonBottom<scroll.dockTop-2,'Brief save button obscured by dock '+JSON.stringify(scroll));
    fs.writeFileSync(screenshots+'brief-scrolled-390.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
    record.dock=dock;record.briefScroll=scroll;
  }
  results.viewports.push(record);
 }
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await evaluate("showWorkbench('brief');document.querySelector('#workflowNav [data-stage=brief]').focus();true");
 await evaluate("document.querySelector('#workflowNav [data-stage=brief]').dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));true");
 assert(await evaluate("document.querySelector('#workflowNav [data-stage=deliver]').getAttribute('aria-selected')==='true'"),'ARIA End keyboard navigation failed');
 results.navKeyboard=true;
 await evaluate("document.querySelector('#program').value='{broken';document.querySelector('#program').dispatchEvent(new Event('input',{bubbles:true}));true");
 results.invalidJson=(await evaluate("document.querySelector('#projectName').textContent.includes('입력 오류')"))===true;
 assert(results.invalidJson,'Invalid JSON did not invalidate stale project header');
 assert(!errors.length,'Uncaught browser script errors '+errors.join(';'));
 results.errors=errors.length;
 console.log('EXHIBIT_P1_BROWSER_QA '+JSON.stringify(results));
}finally{
 await cmd('Page.close').catch(()=>{});
 socket.close();
}
