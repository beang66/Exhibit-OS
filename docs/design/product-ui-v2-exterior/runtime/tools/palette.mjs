// Palette audit: every colour actually used by visible elements (CSS + SVG paint) vs the locked token set.
import { open, BASE } from './lib.mjs';
import fs from 'node:fs';
const out = process.argv[2];
const p = await open();
const stages = ['dashboard', 'brief', 'concept', 'spatial', 'critique', 'deliver'];
const audit = `(()=>{
 const root=getComputedStyle(document.documentElement);
 const toks={};
 const probe=document.createElement('i');document.body.append(probe);
 const norm=v=>{probe.style.color='';probe.style.color=v;return getComputedStyle(probe).color};
 for(const sheet of document.styleSheets){let rules;try{rules=sheet.cssRules}catch{continue}for(const r of rules){if(r.selectorText===':root'){for(const n of r.style){if(n.startsWith('--color-')||n.startsWith('--zone')){const v=r.style.getPropertyValue(n).trim();if(/^#|^rgb|^color-mix/.test(v))toks[n]=norm(v)}}}}}
 probe.remove();
 const allowed=new Set(Object.values(toks));
 const used={};
 const add=(c,e,k)=>{if(!c||c==='none'||c==='transparent'||c==='rgba(0, 0, 0, 0)'||c==='currentcolor')return;const key=c;(used[key]=used[key]||{n:0,ex:[]});used[key].n++;if(used[key].ex.length<3)used[key].ex.push(k+' '+(e.id?'#'+e.id:e.tagName.toLowerCase()+'.'+String(e.className?.baseVal??e.className).split(' ')[0]))};
 for(const e of document.querySelectorAll('body *')){
  const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;const cs=getComputedStyle(e);if(cs.display==='none'||cs.visibility==='hidden')continue;
  if(e instanceof SVGElement&&e.tagName!=='svg'){add(cs.fill,e,'fill');add(cs.stroke,e,'stroke');continue}
  if(e.tagName==='svg')continue;
  if(e.childNodes&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))add(cs.color,e,'color');
  add(cs.backgroundColor,e,'bg');
  for(const side of ['Top','Right','Bottom','Left']){if(parseFloat(cs['border'+side+'Width'])>0&&cs['border'+side+'Style']!=='none')add(cs['border'+side+'Color'],e,'border')}
 }
 const stray=Object.entries(used).filter(([c])=>!allowed.has(c)).map(([c,v])=>[c,v.n,v.ex.join(' ; ')]);
 const hue=c=>{const mm=c.match(/[\\d.]+/g);if(!mm)return "neutral";const m=mm.map(Number);const [r,g,b]=m;const mx=Math.max(r,g,b),mn=Math.min(r,g,b);if(mx===mn)return 'neutral';const d=mx-mn;let h=mx===r?((g-b)/d)%6:mx===g?(b-r)/d+2:(r-g)/d+4;h=Math.round(h*60);return (h+360)%360};
 const blueish=Object.entries(used).filter(([c])=>{const h=hue(c);return h!=='neutral'&&h>=190&&h<=290&&true}).map(([c,v])=>[c,v.n,v.ex.join(' ; ')]);
 return {tokens:Object.keys(toks).length,distinct:Object.keys(used).length,stray,blueish};
})()`;
const res = {};
try {
  for (const [w, h] of [[1440, 900], [390, 844]]) {
    await p.viewport(w, h, w < 760, 1);
    await p.goto(BASE + '/general');
    await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)`, 'loaded');
    await p.sleep(1500);
    for (const s of stages) {
      await p.ev(`document.querySelector('#workflowNav [data-stage=${s}]').click();true`); await p.sleep(s === 'spatial' ? 1700 : 900);
      res[`${s}-${w}`] = await p.ev(audit);
    }
  }
} finally { fs.mkdirSync(out, { recursive: true }); fs.writeFileSync(out + '/palette.json', JSON.stringify(res, null, 1)); await p.close(); }
for (const [k, v] of Object.entries(res)) console.log(k, 'tokens', v.tokens, 'distinct', v.distinct, 'stray', JSON.stringify(v.stray), 'blueish', JSON.stringify(v.blueish));
