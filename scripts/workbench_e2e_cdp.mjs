/* No extra browser dependency: Chrome's built-in local DevTools protocol. */
import fs from 'node:fs';
const root='http://127.0.0.1:9222';
const tabs=await (await fetch(root+'/json/list')).json();
const page=tabs.find(t=>t.url==='about:blank'&&t.webSocketDebuggerUrl)||
 await (await fetch(root+'/json/new?about:blank',{method:'PUT'})).json();
if(!page.webSocketDebuggerUrl)throw new Error('No temporary QA page');
const socket=new WebSocket(page.webSocketDebuggerUrl);
const pending=new Map();let serial=0,errors=[];
socket.addEventListener('message',event=>{
 const msg=JSON.parse(event.data);
 if(msg.method==='Runtime.exceptionThrown')errors.push(msg.params.exceptionDetails?.exception?.description||JSON.stringify(msg.params.exceptionDetails));
 if(msg.id&&pending.has(msg.id)){
  const {resolve,reject}=pending.get(msg.id);pending.delete(msg.id);
  msg.error?reject(Error(msg.error.message)):resolve(msg.result);
 }
});
await new Promise((resolve,reject)=>{socket.addEventListener('open',resolve,{once:true});socket.addEventListener('error',reject,{once:true})});
const cmd=(method,params={})=>new Promise((resolve,reject)=>{
 const id=++serial;pending.set(id,{resolve,reject});
 socket.send(JSON.stringify({id,method,params}));
});
const evaljs=async(expression)=>{
 const r=await cmd('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
 if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
 return r.result?.value;
};
async function wait(assertion,label,timeout=18000){
 const start=Date.now();
 while(Date.now()-start<timeout){
  let ok=false;try{ok=await evaljs(assertion)}catch{}
  if(ok)return ok;
  await new Promise(r=>setTimeout(r,150));
 }
 throw Error('UI timeout: '+label+' / '+JSON.stringify(errors));
}
const assert=(p,m)=>{if(!p)throw Error(m)};
try{
 await cmd('Page.enable');await cmd('Runtime.enable');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await cmd('Page.navigate',{url:'http://127.0.0.1:8765/general'});
 await wait("document.querySelector('#view-dashboard') && document.querySelector('#view-dashboard').hidden===false",'workbench loaded');
 await evaljs("document.querySelector('[data-overview-go=brief]').click();true");
 await wait("document.querySelector('#view-brief').hidden===false",'brief workspace opened');
 const tabCount=await evaljs("document.querySelectorAll('#workflowNav [role=tab]').length");
 assert(tabCount===6,'Expected Overview+5 tabs');
 await evaljs("document.querySelector('#example').value='compact_72_brief';document.querySelector('#loadExample').click();true");
 await wait("document.querySelector('#program').value.includes('brief')",'brief sample loaded');
 const brief=await evaljs("document.querySelector('#briefGoal').value.length>0&&document.querySelector('#briefAudience').value.length>0");
 assert(brief,'Notion Brief fields not populated');
 await wait("document.querySelector('.main') && document.querySelector('.sidebar.left')",'input panel accessible on desktop');
 await evaljs("document.querySelector('#quickGenerate').click();true");
 await wait("typeof plan!=='undefined'&&plan&&plan.valid_count>=1 && comparison && comparison.candidates.length>=1",'plans and comparison');
 const count=await evaljs("plan.valid_count"),compare=await evaljs("document.querySelector('#comparisonPanel').textContent.includes('파레토 비교')");
 assert(compare,'comparison table missing');
 const summaryContrast=await evaljs("(()=>{const el=document.querySelector('#comparisonPanel details summary'),a=getComputedStyle(el).color,b=getComputedStyle(document.querySelector('#comparisonPanel')).backgroundColor;const lum=s=>{const rgb=s.match(/[\\d.]+/g).slice(0,3).map(v=>Number(v)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]};const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)})()");
 assert(summaryContrast>=4.5,'Metrics evidence summary contrast must meet 4.5:1: '+summaryContrast);
 assert(await evaljs("document.querySelectorAll('#spatialComparison .compare-table thead th').length===4"),'Spatial must compare 3 alternatives side by side');
 assert(await evaljs("[...document.querySelectorAll('#spatialComparison tbody td')].every(td=>!/\\d+\\.\\d{3,}/.test(td.textContent))"),'Comparison table must show at most 2 decimal places');
 await wait("[...document.querySelectorAll('#candidates img[data-select]')].length===3 && [...document.querySelectorAll('#candidates img[data-select]')].every(x=>x.src.startsWith('data:image/svg+xml'))",'light vector thumbnails');
 await evaljs("showWorkbench('spatial');true");
 assert(await evaljs("getComputedStyle(document.querySelector('#spatialComparison')).display==='none'"),'Canvas mode must not duplicate comparison table');
 await evaljs("document.querySelector('#toggleCompare').click();true");
 assert(await evaljs("document.querySelector('#view-spatial').classList.contains('compare-mode') && document.querySelector('#toggleCompare').getAttribute('aria-pressed')==='true'"),'Compare mode toggle missing');
 await new Promise(r=>setTimeout(r,150));
 fs.writeFileSync('workspace/workbench-compare-review.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 await evaljs("document.querySelector('#toggleCompare').click();true");
 assert(!await evaljs("document.querySelector('#view-spatial').classList.contains('compare-mode')"),'Compare mode did not return to canvas');
 await evaljs("showWorkbench('concept');true");
 const concepts=await evaljs("document.querySelectorAll('#conceptGallery .concept-tile').length");
 assert(concepts===3,'concept gallery expected 3 cards');
 await evaljs("document.querySelector('#conceptGallery button[data-workbench-concept]').click();true");
 await wait("plan.candidates.find(c=>c.id===selected).selected_concept_id!==null",'concept selected');
 await evaljs("showWorkbench('spatial');true");
 await wait("document.querySelectorAll('.asset-pin').length>=1",'asset pins rendered');
 assert(await evaljs("document.querySelector('.spatial-drawing')?.tagName.toLowerCase()==='svg'"),'Native model vector canvas missing');
 const originalVB=await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')");
 await evaljs("document.querySelector('#canvasZoomIn').click();true");
 assert(await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")!==originalVB,'Zoom must change viewbox');
 await evaljs("document.querySelector('#canvasFit').click();true");
 assert(await evaljs("document.querySelector('.spatial-drawing').getAttribute('viewBox')")===originalVB,'Fit must restore viewbox');
 const inputWasClosed=await evaljs("document.querySelector('.main').classList.contains('input-collapsed')");
 await evaljs("document.querySelector('#toggleInput').click();true");
 assert(await evaljs("document.querySelector('.main').classList.contains('input-collapsed')")!==inputWasClosed,'Data panel toggle failed');
 await evaljs("document.querySelector('#toggleInput').click();true");
 fs.writeFileSync('workspace/workbench-spatial-review.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 const original=await evaljs("assetModel.assets[0].position.slice(0,2)");
 await evaljs("document.querySelector('.asset-pin').dispatchEvent(new MouseEvent('click',{bubbles:true}));true");
 let chosen=await evaljs("document.querySelector('#editAssetId').value");
 assert(!!chosen,'asset inspector selection missing');
 assert(await evaljs("/^[-]?\\d+\\.\\d{2}$/.test(document.querySelector('#editAssetX').value) && /^[-]?\\d+\\.\\d{2}$/.test(document.querySelector('#editAssetY').value)"),'Inspector coordinate display must be rounded to 2 decimals');
 await evaljs("document.querySelector('#editAssetX').value='50';document.querySelector('#moveAsset').click();true");
 await wait("document.querySelector('#assetError').hidden===false",'invalid move explanation'); assert(await evaljs("document.querySelector('#assetError').textContent.length>5 && document.querySelector('#editAssetX').getAttribute('aria-invalid')==='true'"),'Invalid move must be localized and accessible');
 assert(await evaljs("document.querySelector('#editAssetX').value!== '50' && assetModel.revision===1"),'Rejected edit must restore coordinate and preserve revision');
 assert(!await evaljs("document.querySelector('#feedback').textContent.includes('GEOMETRY_CONSTRAINT')"),'Raw English JSON must not appear in feedback');
 fs.writeFileSync('workspace/workbench-rejected-move-review.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 assert(await evaljs("(()=>{const e=new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:130});document.querySelector('.spatial-drawing').dispatchEvent(e);return !e.defaultPrevented})()"),'Canvas must not trap ordinary wheel scrolling');
 await evaljs("document.querySelector('#editAssetX').value=(Number(document.querySelector('#editAssetX').value)+0.1).toFixed(3);document.querySelector('#moveAsset').click();true");
 await wait("assetModel && assetModel.revision>1",'asset move applied or rejected',12000);
 const moved=await evaljs("assetModel.revision");
 assert(moved===2,'expected candidate draft revision increment');
 await evaljs("document.querySelector('#undoAsset').click();true");
 await wait("assetModel&&assetModel.revision===1",'undo restored');
 await evaljs("showWorkbench('critique');true");
 fs.writeFileSync('workspace/workbench-critique-review.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 assert(await evaljs("document.querySelector('#view-critique').hidden===false"),'critique tab hidden');
 await evaljs("showWorkbench('deliver');true");
 const links=await evaljs("document.querySelectorAll('#exportLinks a[href]').length");
 assert(links>=3,'deliverable links missing');
 await evaljs("document.querySelector('#example').value='compact_72';document.querySelector('#loadExample').click();true");
 await wait("plan===null && !JSON.parse(document.querySelector('#program').value).brief",'sample without narrative loaded');
 await evaljs("showWorkbench('spatial');true");
 await evaljs("document.querySelector('#quickGenerate').click();true");
 await wait("plan && plan.valid_count>=1 && comparison",'no-visit-order comparison');
 assert(await evaljs("[...document.querySelectorAll('#candidates .inside p')].every(p=>!p.textContent.includes('미평가m'))"),'Unmeasured distance must not append m');
 await cmd('Emulation.setDeviceMetricsOverride',{width:1280,height:800,deviceScaleFactor:1,mobile:false});
 await evaljs("showWorkbench('spatial');true");
 assert(await evaljs("(()=>{const w=document.querySelector('.workspace').getBoundingClientRect(),i=document.querySelector('.sidebar.right').getBoundingClientRect();return Math.abs(i.top-w.top)<8&&i.width>=250})()"),'1280px Inspector must remain beside canvas');
 fs.writeFileSync('workspace/workbench-1280-inspector.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 await cmd('Emulation.setDeviceMetricsOverride',{width:960,height:768,deviceScaleFactor:1,mobile:false});
 assert(await evaljs("(()=>{const s=document.querySelector('#workspaceState'),r=s.getBoundingClientRect();return getComputedStyle(s).display!=='none'&&r.right<=innerWidth&&r.left>=0})()"),'960px Revision state must be visible in header');
 fs.writeFileSync('workspace/workbench-960-status.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 await cmd('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await cmd('Page.reload',{ignoreCache:true});
 await wait("document.querySelector('#view-dashboard') && document.querySelector('#view-dashboard').hidden===false",'mobile dashboard');
 await evaljs("document.querySelector('#example').value='compact_72_brief';document.querySelector('#loadExample').click();true");
 await wait("document.querySelector('#program').value.includes('brief')",'mobile brief');
 await evaljs("showWorkbench('brief');true");
 await evaljs("document.querySelector('#quickGenerate').click();true");
 await wait("typeof plan!=='undefined'&&plan&&plan.valid_count>=1",'mobile candidates');
 await evaljs("showWorkbench('spatial');true");
 const mobileCTA=await evaljs("(()=>{const r=document.querySelector('#quickGenerate').getBoundingClientRect();return r.width>=90&&r.left>=0&&r.right<=innerWidth&&r.bottom<=innerHeight})()");
 assert(mobileCTA,'Mobile generate action must remain reachable');
 assert(await evaljs("document.documentElement.scrollWidth===innerWidth"),'Mobile page must not overflow horizontally');
 await wait("(()=>{const vb=document.querySelector('.spatial-drawing')?.viewBox?.baseVal;return vb&&vb.width<1000})()",'Mobile viewport must fit site, not 1000-unit empty canvas');
 await new Promise(r=>setTimeout(r,150));
 fs.writeFileSync('workspace/workbench-mobile-review.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 for(const [vw,vh] of [[1440,900],[390,844]]){
  await cmd('Emulation.setDeviceMetricsOverride',{width:vw,height:vh,deviceScaleFactor:1,mobile:vw===390});
  for(const view of ['dashboard','brief','concept','spatial','critique','deliver']){
   await evaljs("showWorkbench('"+view+"');true");
   await new Promise(r=>setTimeout(r,90));
   fs.writeFileSync('workspace/design-'+view+'-'+vw+'.png',Buffer.from((await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})).data,'base64'));
  }
 }
 await cmd('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 assert(!errors.length,'Uncaught browser script error: '+JSON.stringify(errors));
 const results={browser:'Chrome headless',tabs:tabCount,brief_inputs:true,generated_candidates:count,
  concept_cards:concepts,spatial_compare:true,vector_thumbnails:true,asset_pin:true,asset_move_revision:moved,
  asset_undo:true,mobile_generate_visible:mobileCTA,deliverable_links:links,uncaught_js_errors:errors.length};
 console.log('BROWSER_WORKBENCH_E2E '+JSON.stringify(results));
}finally{
 await cmd('Page.close').catch(()=>{});
 socket.close();
}
