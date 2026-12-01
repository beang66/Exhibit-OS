import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const dir=path.dirname(fileURLToPath(import.meta.url));
const plan=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const endpoint='http://127.0.0.1:9225',app=plan.app||'http://127.0.0.1:8766/general';
if(!/^http:\/\/127\.0\.0\.1:876[56]\/general$/.test(app))throw Error('Unexpected QA app');
const appOrigin=new URL(app).origin;
const all=await(await fetch(endpoint+'/json/list')).json();
const stored=fs.existsSync(path.join(dir,'browser-tab.json'))?JSON.parse(fs.readFileSync(path.join(dir,'browser-tab.json'),'utf8')):null;
let tab=plan.tabId?all.find(t=>t.id===plan.tabId):!plan.newTab&&stored?all.find(t=>t.id===stored.id):null;
let fresh=false;
if(!tab){tab=await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();fresh=true;if(!plan.newTab)fs.writeFileSync(path.join(dir,'browser-tab.json'),JSON.stringify({id:tab.id}));}
const ws=new WebSocket(tab.webSocketDebuggerUrl);
let n=0;const dialogs=[];const pending=new Map(),errors=[],net=[],requests=new Map();
ws.addEventListener('message',ev=>{
 const m=JSON.parse(ev.data);
 if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result);}
 if(m.method==='Page.javascriptDialogOpening'){const accepted=m.params.type==='confirm'&&plan.acceptDialogText===m.params.message;dialogs.push({type:m.params.type,message:m.params.message,accepted});cmd('Page.handleJavaScriptDialog',{accept:accepted}).catch(e=>errors.push(e.message));}
 if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails?.exception?.description||m.params.exceptionDetails.text);
 if(m.method==='Network.requestWillBeSent')requests.set(m.params.requestId,m.params.timestamp);
 if(m.method==='Network.responseReceived'&&m.params.response.url.startsWith(appOrigin))net.push({requestId:m.params.requestId,url:m.params.response.url,status:m.params.response.status,timestamp:m.params.timestamp,elapsedMs:requests.has(m.params.requestId)?Math.round((m.params.timestamp-requests.get(m.params.requestId))*1000):null});
});
await new Promise((ok,bad)=>{ws.addEventListener('open',ok,{once:true});ws.addEventListener('error',bad,{once:true})});
const cmd=(method,params={})=>new Promise((resolve,reject)=>{const id=++n;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
const read=async expression=>{const r=await cmd('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result?.value;};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function wait(expression,timeout=20000){const t=Date.now();while(Date.now()-t<timeout){try{if(await read(expression))return Date.now()-t;}catch{}await sleep(150);}throw Error('UI wait timed out: '+expression);}
async function click(selector){const box=await read('(()=>{const e=document.querySelector('+JSON.stringify(selector)+');if(!e)throw Error("Missing control");e.scrollIntoView({block:"center",behavior:"instant"});const r=e.getBoundingClientRect();const s=getComputedStyle(e);if(!r.width||!r.height||s.visibility==="hidden"||s.display==="none"||e.disabled)throw Error("Control unavailable");return {x:r.x+r.width/2,y:r.y+r.height/2}})()');await cmd('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...box});await cmd('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...box});}
async function press(key,modifiers=0){const codes={Enter:13,Escape:27,Tab:9,a:65};await cmd('Input.dispatchKeyEvent',{type:'rawKeyDown',key,modifiers,windowsVirtualKeyCode:codes[key]||0});await cmd('Input.dispatchKeyEvent',{type:'keyUp',key,modifiers,windowsVirtualKeyCode:codes[key]||0});}
const capture=async name=>{if(!/^[a-z0-9_-]+$/.test(name))throw Error('Invalid capture name');await read('document.fonts.ready');await sleep(250);const r=await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(dir,name+'.png'),Buffer.from(r.data,'base64'));};
const inspect=()=>read('(()=>{const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width&&r.height&&s.visibility!=="hidden"&&s.display!=="none"};return {url:location.href,viewport:{width:innerWidth,height:innerHeight,dpr:devicePixelRatio},title:document.title,text:document.body.innerText.slice(0,18000),headings:[...document.querySelectorAll("h1,h2,h3")].filter(visible).map(e=>e.innerText),controls:[...document.querySelectorAll("button,input,textarea,select,summary,a")].filter(visible).map(e=>({tag:e.tagName,id:e.id,text:(e.innerText||e.getAttribute("aria-label")||e.getAttribute("title")||"").slice(0,180),value:("value" in e?String(e.value):"").slice(0,350),disabled:e.disabled||false,href:e.getAttribute("href"),data:Object.fromEntries(Object.entries(e.dataset))})),overflow:document.documentElement.scrollWidth>innerWidth}})()');
await cmd('Runtime.enable');await cmd('Page.enable');await cmd('Network.enable');
await cmd('Emulation.setDeviceMetricsOverride',{width:plan.viewport?.width||1440,height:plan.viewport?.height||900,deviceScaleFactor:1,mobile:false});
if(fresh){await cmd('Emulation.setDeviceMetricsOverride',{width:plan.viewport?.width||1440,height:plan.viewport?.height||900,deviceScaleFactor:1,mobile:false});await cmd('Page.navigate',{url:app});await wait('document.querySelector("#program")?.value.includes("project_id")&&document.querySelector("#coverTitle")');}
const log={at:new Date().toISOString(),tabId:tab.id,scenario:plan.name,steps:[]};
try{
 for(const a of plan.actions||[]){
  const started=Date.now();let value;
  if(a.type==='click')await click(a.selector);
  else if(a.type==='fill'){await click(a.selector);await press('a',2);const text=a.file?fs.readFileSync(path.join(dir,a.file),'utf8'):a.text;await cmd('Input.insertText',{text});}
  else if(a.type==='select'){value=await read('(()=>{const e=document.querySelector('+JSON.stringify(a.selector)+');if(!e||!e.getBoundingClientRect().height)throw Error("Missing visible select");if(![...e.options].some(o=>o.value==='+JSON.stringify(a.value)+'))throw Error("Unknown option");e.value='+JSON.stringify(a.value)+';e.dispatchEvent(new Event("change",{bubbles:true}));return e.value})()');}
  else if(a.type==='press')await press(a.key,a.modifiers||0);
  else if(a.type==='wait')value=await wait(a.expression,a.timeout||20000);
  else if(a.type==='capture'){await capture(a.name);value=a.name+'.png';}
  else if(a.type==='inspect')value=await inspect();
  else if(a.type==='read')value=await read(a.expression);
  else if(a.type==='navigate'){const target=new URL(a.url,app);if(target.origin!==appOrigin)throw Error('Unexpected QA navigation');await cmd('Page.navigate',{url:target.href});await wait('document.readyState === "complete"');}
  else if(a.type==='exportFile'){if(!['proposal.html','presentation.html'].includes(a.file))throw Error('Unexpected export file');await cmd('Page.navigate',{url:pathToFileURL(path.join(dir,'final-artifacts',a.file)).href});await wait('document.readyState === "complete"');}
  else if(a.type==='media')await cmd('Emulation.setEmulatedMedia',{media:a.media||''});
  else if(a.type==='viewport')await cmd('Emulation.setDeviceMetricsOverride',{width:a.width,height:a.height,deviceScaleFactor:1,mobile:false});
  else if(a.type==='reload'){await cmd('Page.reload',{ignoreCache:true});await wait('document.querySelector("#program")?.value.includes("project_id")&&document.querySelector("#coverTitle")');}
  else throw Error('Unknown action '+a.type);
  log.steps.push({type:a.type,selector:a.selector,name:a.name,elapsedMs:Date.now()-started,value});
 }
 log.ok=true;
}catch(error){log.ok=false;log.error=error.message;try{await capture('error-'+Date.now());log.failureState=await inspect()}catch{}}
log.errors=errors;log.dialogs=dialogs;log.network=net;
for(let i=0;i<net.length;i++){const r=net[i];if(r.url.includes('/api/general/')){try{const body=await cmd('Network.getResponseBody',{requestId:r.requestId});const name=(plan.name||'step')+'-response-'+i+'.json';fs.writeFileSync(path.join(dir,name),body.base64Encoded?Buffer.from(body.body,'base64'):body.body);r.bodyFile=name;}catch{}}}
const logName=(plan.name||'step')+'.json';
fs.writeFileSync(path.join(dir,logName),JSON.stringify(log,null,2));
fs.appendFileSync(path.join(dir,'interaction-index.ndjson'),JSON.stringify({at:log.at,scenario:log.scenario,ok:log.ok,log:logName,steps:log.steps.length,error:log.error})+'\n');
console.log(JSON.stringify({at:log.at,scenario:log.scenario,ok:log.ok,error:log.error,steps:log.steps.map(s=>s.type==='inspect'?{type:s.type,viewport:s.value.viewport,text:s.value.text,controls:s.value.controls.filter(c=>c.id||Object.keys(c.data).length),overflow:s.value.overflow}:s),failure:log.failureState,errors:log.errors,network:log.network}));
ws.close();if(!log.ok)process.exitCode=1;