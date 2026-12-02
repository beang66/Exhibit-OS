import { open, BASE } from './lib.mjs';
const p = await open();
const q = `(()=>{
 const sets={header:'.product-header>*:not([hidden])',toolbar:'#view-spatial .canvas-toolbar>*, #view-spatial .canvas-actions>*, .spatial-secondary>*',tabs:'#workflowNav>button',filebar:'.project-filebar>*'};
 const res=[];
 for(const [name,sel] of Object.entries(sets)){
  const els=[...document.querySelectorAll(sel)].filter(e=>{const r=e.getBoundingClientRect(),cs=getComputedStyle(e);return r.width>1&&r.height>1&&cs.display!=='none'&&!e.closest('details:not([open])>:not(summary)')&&cs.position!=='absolute'});
  for(let i=0;i<els.length;i++)for(let j=i+1;j<els.length;j++){
   const a=els[i].getBoundingClientRect(),b=els[j].getBoundingClientRect();
   const ox=Math.min(a.right,b.right)-Math.max(a.left,b.left),oy=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);
   if(ox>1.5&&oy>1.5&&!els[i].contains(els[j])&&!els[j].contains(els[i]))res.push(name+': '+(els[i].id||els[i].className||els[i].tagName).toString().slice(0,24)+' x '+(els[j].id||els[j].className||els[j].tagName).toString().slice(0,24)+' ('+Math.round(ox)+'x'+Math.round(oy)+')');
  }
 }
 const h=document.querySelector('.product-header');const hr=h.getBoundingClientRect();
 const kids=[...h.children].filter(e=>e.getBoundingClientRect().width>1&&getComputedStyle(e).position!=='absolute').map(e=>e.getBoundingClientRect());
 const outside=kids.filter(r=>r.right>hr.right+1||r.left<hr.left-1).length;
 return {overlaps:res,outside};
})()`;
try {
  for (const [w, h] of [[320, 568], [390, 844], [768, 1024], [960, 768], [1101, 800], [1180, 800], [1280, 800], [1440, 900], [1920, 1080]]) {
    await p.viewport(w, h, w <= 760, 1);
    await p.goto(BASE + '/general');
    await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)`, 'loaded');
    await p.sleep(1200);
    for (const s of ['dashboard', 'spatial']) {
      await p.ev(`document.querySelector('#workflowNav [data-stage=${s}]').click();true`); await p.sleep(s === 'spatial' ? 1500 : 700);
      const r = await p.ev(q);
      console.log(`${w}x${h} ${s}: overlaps=${r.overlaps.length} headerOutside=${r.outside}`, r.overlaps.slice(0, 4).join(' | '));
    }
  }
  console.log('errors', p.errors.length);
} finally { await p.close(); }
