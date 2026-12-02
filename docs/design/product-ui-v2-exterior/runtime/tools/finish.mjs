// Read-only final checks on an isolated, restored CES candidate B (not a live store).
import assert from 'node:assert/strict';
import {open, BASE} from './lib.mjs';
const p=await open(),out=process.argv[2];
const go=async s=>{await p.ev(`document.querySelector('#workflowNav [data-stage=${s}]').click()`);await p.wait(`document.body.dataset.stage==='${s}'`,s);await p.sleep(400)};
try{
 for(const width of [1440,1280]){
  await p.viewport(width,900,false,1);await p.goto(BASE+'/general');await p.wait(`document.querySelector('#candidateSwitch')?.children.length===3`,'restore');
  const stages=['dashboard','brief','concept','spatial','critique','deliver'],names=['project','brief','concept','spatial','review','deliverables'];
  for(const [i,s] of stages.entries()){
   await go(s);assert.equal(await p.ev(`document.documentElement.scrollWidth<=document.documentElement.clientWidth`),true);
   if(s==='dashboard'){
    assert.equal(await p.ev(`document.querySelector('#projectName').textContent===document.querySelector('#coverTitle').textContent && document.querySelector('#projectName').dataset.projectId===document.querySelector('#coverTitleBlock dd').textContent`),true);
    await p.ev(`document.querySelector('#resourceMenu summary').click()`);
    assert.equal(await p.ev(`document.querySelector('.resource-pop').getBoundingClientRect().top>=document.querySelector('.product-header').getBoundingClientRect().bottom`),true);
    await p.ev(`document.querySelector('#resourceMenu summary').click()`);
   }
   if(s==='concept')assert.equal(await p.ev(`document.querySelectorAll('.concept-gallery article').length===3 && document.querySelector('.concept-gallery article').classList.contains('is-selected')`),true);
   if(s==='spatial')assert.equal(await p.ev(`document.querySelectorAll('.asset-pin').length===10 && document.querySelectorAll('.portal-label').length>=4`),true);
   if(s==='deliver')await p.sleep(900);
   if(width===1440)await p.shot(`${out}/${i+1}-${names[i]}-1440.png`);
  }
  console.log(width+': six restored screens; named identity/ID, menu bounds, concept order, pins/portals, document width OK');
 }
 assert.deepEqual(p.errors,[]);
}finally{await p.close()}
