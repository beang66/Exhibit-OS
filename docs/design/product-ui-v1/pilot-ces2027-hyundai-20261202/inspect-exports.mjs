import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const dir=path.dirname(fileURLToPath(import.meta.url));
const targets=[
['hyundai-ces2027-proposal.html','28-hyundai-export-proposal-1440'],
['hyundai-ces2027-presentation.html','29-hyundai-export-presentation-1440'],
['hyundai-ces2027-plan.svg','30-hyundai-export-plan-1440'],
['hyundai-ces2027-elevation.svg','31-hyundai-export-elevation-1440']
];
const logs=[];
for(const [filename,name] of targets){
 const tab=await(await fetch('http://127.0.0.1:9225/json/new?about:blank',{method:'PUT'})).json();
 const ws=new WebSocket(tab.webSocketDebuggerUrl);let next=0;const pending=new Map(),errors=[];
 ws.addEventListener('message',ev=>{const m=JSON.parse(ev.data);if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result);}if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails?.text)});
 await new Promise((ok,bad)=>{ws.addEventListener('open',ok,{once:true});ws.addEventListener('error',bad,{once:true})});
 const cmd=(method,params={})=>new Promise((resolve,reject)=>{const id=++next;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
 const read=async expression=>{const r=await cmd('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result?.value;};
 await cmd('Page.enable');await cmd('Runtime.enable');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 const url=pathToFileURL(path.join(dir,filename)).href;
 await cmd('Page.navigate',{url});
 for(let i=0;i<80;i++){if(await read('document.readyState==="complete"&&(!!document.querySelector("svg")||document.body?.innerText.length>100)'))break;await new Promise(r=>setTimeout(r,100));}
 await read('document.fonts.ready');await new Promise(r=>setTimeout(r,250));
 const shot=await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
 fs.writeFileSync(path.join(dir,name+'.png'),Buffer.from(shot.data,'base64'));
 const dom=await read('({title:document.title,text:document.body?.innerText?.slice(0,18000),headings:[...document.querySelectorAll("h1,h2,h3")].map(e=>({tag:e.tagName,text:e.innerText})),overflow:document.documentElement.scrollWidth>innerWidth,documentHeight:document.documentElement.scrollHeight})');
 logs.push({filename,url,tabId:tab.id,capture:name+'.png',...dom,errors});ws.close();
}
fs.writeFileSync(path.join(dir,'export-visual-inspection.json'),JSON.stringify(logs,null,2));
console.log(JSON.stringify(logs.map(x=>({filename:x.filename,title:x.title,headings:x.headings,overflow:x.overflow,documentHeight:x.documentHeight,errors:x.errors}))));
