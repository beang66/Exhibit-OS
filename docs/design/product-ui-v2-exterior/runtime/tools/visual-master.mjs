// Capture only the local design master in the dedicated Edge QA profile.
import {open,CDP} from './lib.mjs';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
if(CDP!=='http://127.0.0.1:9333')throw Error('Dedicated QA Edge required');
const out=process.argv[2];if(!out)throw Error('Specify scratch output directory');
const master=new URL('../../html/desktop-master.html',import.meta.url);
const p=await open();try{await p.viewport(1440,900,false,1);for(const stage of ['project','spatial']){await p.goto(master.href+'#'+stage);await p.wait(`document.querySelector('#${stage}').offsetWidth>0`,'visible master');await p.shot(join(out,`master-${stage}.png`));}console.log(fileURLToPath(master));}finally{await p.close()}
