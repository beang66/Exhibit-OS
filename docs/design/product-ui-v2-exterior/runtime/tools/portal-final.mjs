import assert from 'node:assert/strict';
import {open,BASE} from './lib.mjs';
const p=await open(),out=process.argv[2];
const read=`(()=>{const svg=document.querySelector('.spatial-drawing');const box=e=>{const b=e.getBoundingClientRect();return {l:b.left,r:b.right,t:b.top,b:b.bottom}};const cross=(a,b)=>Math.min(a.r,b.r)-Math.max(a.l,b.l)>0.5&&Math.min(a.b,b.b)-Math.max(a.t,b.t)>0.5;const portals=[...svg.querySelectorAll('[data-portal-id]')];const pins=[...svg.querySelectorAll('.asset-dot')].map(box);const labels=portals.map(g=>({id:g.dataset.portalId,state:g.dataset.routeState,text:g.querySelector('text')?.textContent,b:g.querySelector('text')?box(g.querySelector('text')):null,c:[g.querySelector('circle').getAttribute('cx'),g.querySelector('circle').getAttribute('cy')]}));const v=box(svg),badge=svg.parentElement.querySelector('.canvas-overlay'),overlay=box(badge),badgeVisible=getComputedStyle(badge).visibility!=='hidden';return {labels,overlayOverlaps:badgeVisible?labels.filter(a=>a.b&&cross(a.b,overlay)).map(a=>a.id):[],badgeVisible,overlaps:labels.flatMap((a,i)=>labels.slice(i+1).filter(b=>a.b&&b.b&&cross(a.b,b.b)).map(b=>[a.id,b.id])),pinOverlaps:labels.filter(a=>a.b&&pins.some(b=>cross(a.b,b))).map(a=>a.id),outside:labels.filter(a=>!a.b||a.b.l<v.l-1||a.b.r>v.r+1||a.b.t<v.t-1||a.b.b>v.b+1).map(a=>a.id),model:assetModel.project_id,geometry:JSON.stringify(assetModel.site.boundary)}})()`;
try{
 await p.viewport(1440,900,false,1);await p.goto(BASE+'/general');
 await p.wait('document.querySelector("#candidateSwitch")?.children.length===3','restore',30000);
 await p.ev('document.querySelector("#workflowNav [data-stage=spatial]").click();true');
 await p.wait('document.querySelector(".spatial-drawing .portal-label")','canvas',30000);
 await p.ev('document.querySelectorAll("#candidateSwitch button")[1].click();true');
 await p.sleep(2000);await p.wait('document.querySelectorAll(".spatial-drawing .asset-pin").length===10','B candidate');
 await p.sleep(600);
 const baseline=await p.ev(read);console.log('B',JSON.stringify(baseline));assert.equal(baseline.labels.length,4);assert.deepEqual(baseline.overlaps,[]);assert.deepEqual(baseline.pinOverlaps,[]);assert.deepEqual(baseline.outside,[]);assert.deepEqual(baseline.overlayOverlaps,[]);
 await p.shot(out+'/portal-candidate-b-1440.png');
 const fixture=`(()=>{const m=structuredClone(assetModel);m.site.entrances=[{...m.site.entrances[0],point:[5,0]}];m.site.exits=[{...m.site.exits[0],point:[10,0]}];refreshAssetOverlay(m);return true})()`;
 await p.ev(fixture);await p.sleep(300);const bottom=await p.ev(read);console.log('BOTTOM',JSON.stringify(bottom));assert.equal(bottom.labels.length,2);assert.notDeepEqual(bottom.labels[0].c,bottom.labels[1].c);assert.deepEqual(bottom.overlaps,[]);assert.deepEqual(bottom.pinOverlaps,[]);assert.deepEqual(bottom.outside,[]);assert.deepEqual(bottom.overlayOverlaps,[]);assert.deepEqual(bottom.geometry,baseline.geometry);await p.shot(out+'/portal-bottom-1440.png');
 await p.viewport(390,844,true,1);await p.sleep(600);const mobile=await p.ev(read);console.log('MOBILE',JSON.stringify(mobile));assert.deepEqual(mobile.overlaps,[]);assert.deepEqual(mobile.outside,[]);assert.deepEqual(mobile.overlayOverlaps,[]);await p.shot(out+'/portal-bottom-390.png');
 assert.deepEqual(p.errors,[]);console.log('PORTAL_REGRESSION_PASS');
}finally{await p.close()}
