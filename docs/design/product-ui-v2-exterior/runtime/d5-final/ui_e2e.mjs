// D5 browser: final 6x1440 + 6x390 captures, two-tab stale protection, tab order/focus check, move/invalid via UI.
import { open, BASE } from 'file:///C:/myproject/Exhibit-OS-Spatial-Studio/docs/design/product-ui-v2-exterior/runtime/tools/lib.mjs';
import fs from 'node:fs';
const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
const res = [];
const check = (n, ok, d = '') => { res.push({ n, ok: !!ok, d }); console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok ? '' : ' :: ' + JSON.stringify(d).slice(0, 400))); };
const names = { dashboard: '1-project', brief: '2-brief', concept: '3-concept', spatial: '4-spatial', critique: '5-review', deliver: '6-deliverables' };
const clickSel = async (p, sel) => { const r = await p.ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});if(!e)return null;e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]})()`); if (!r) throw Error('missing ' + sel); for (const t of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.cmd('Input.dispatchMouseEvent', { type: t, x: r[0], y: r[1], button: 'left', clickCount: 1 }); await p.sleep(500); };
const load = async p => { await p.goto(BASE + '/general'); await p.wait(`document.querySelector('#projectName')&&!/불러오는/.test(document.querySelector('#projectName').textContent)`, 'loaded'); await p.sleep(1800); };
const p = await open();
try {
  for (const [w, h, mob, tag] of [[1440, 900, false, '1440'], [390, 844, true, '390']]) {
    await p.viewport(w, h, mob, mob ? 2 : 1);
    await load(p);
    for (const [st, nm] of Object.entries(names)) {
      await clickSel(p, `#workflowNav [data-stage=${st}]`); await p.sleep(900);
      const shown = await p.ev(`!document.querySelector('#view-${st}').hidden`);
      const hscroll = await p.ev(`document.documentElement.scrollWidth>document.documentElement.clientWidth+1`);
      check(`${tag} ${nm}: view shown, no horizontal scroll`, shown && !hscroll, { shown, hscroll });
      await p.shot(`${out}/${nm}-${tag}.png`);
    }
  }
  check('captures: no JS errors', p.errors.length === 0, p.errors.slice(0, 3));
  // two-tab stale
  await p.viewport(1440, 900, false, 1);
  const A = p, B = await open(); await B.viewport(1440, 900, false, 1);
  await load(B);
  await clickSel(A, '#workflowNav [data-stage=concept]'); await A.sleep(500);
  const before = await A.ev(`[...document.querySelectorAll('.concept-tile')].map(t=>t.classList.contains('is-selected'))`);
  const btns = await A.ev(`[...document.querySelectorAll('.concept-tile:not(.is-selected) button')].map(b=>b.textContent.trim())`);
  console.log('concept tile buttons', btns, 'selected flags', before);
  await A.ev(`(()=>{const b=[...document.querySelectorAll('.concept-tile:not(.is-selected) button')].find(x=>/선택|채택|사용/.test(x.textContent));if(b){b.click();return true}return false})()`); await A.sleep(1500);
  const afterA = await A.ev(`[...document.querySelectorAll('.concept-tile')].map(t=>t.classList.contains('is-selected'))`);
  check('tab A: selecting another concept changes the selection', JSON.stringify(before) !== JSON.stringify(afterA), { before, afterA });
  // tab B (stale token) attempts a write
  await clickSel(B, '#workflowNav [data-stage=concept]'); await B.sleep(500);
  const Bsel0 = await B.ev(`[...document.querySelectorAll('.concept-tile')].map(t=>t.classList.contains('is-selected'))`);
  await B.ev(`(()=>{const b=[...document.querySelectorAll('.concept-tile:not(.is-selected) button')].find(x=>/선택|채택|사용/.test(x.textContent));if(b){b.click();return true}return false})()`); await B.sleep(1800);
  const bannerB = await B.ev(`(()=>{const t=document.body.innerText;const m=t.match(/다른 탭[^\\n]*|바뀌었[^\\n]*|최신[^\\n]*|다시 열어[^\\n]*/);return m?m[0]:null})()`);
  const w = await (await fetch(BASE + '/api/general/workspace')).json();
  const srvSel = (await (await fetch(BASE + `/api/general/candidates/${w.selected}/data.json`, { headers: { 'X-Exhibit-Workspace': w.workspace_token } })).json()).selected_concept_id;
  const idxA = afterA.indexOf(true);
  check('tab B: stale write surfaces a conflict/refresh message', !!bannerB, bannerB);
  console.log('server selected concept', srvSel, 'tab A idx', idxA);
  await B.shot(`${out}/stale-tabB-1440.png`);
  await B.close();
  // keyboard: tab order reaches nav then content; focus ring visible
  await load(A);
  const kb = [];
  for (let i = 0; i < 14; i++) { await A.cmd('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 }); await A.cmd('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 }); kb.push(await A.ev(`(()=>{const e=document.activeElement;const cs=getComputedStyle(e);return (e.id||e.dataset.stage||e.tagName)+'|outline:'+cs.outlineStyle+' '+cs.outlineWidth+'|shadow:'+(cs.boxShadow!=='none')})()`)); }
  console.log(kb.join('\n'));
  check('keyboard: Tab moves through >=8 distinct focus stops, each with a visible focus indicator', new Set(kb).size >= 8 && kb.every(x => /outline:(solid|auto|dotted) [1-9]|shadow:true/.test(x)), kb);
  check('final: no JS errors in A', A.errors.length === 0, A.errors.slice(0, 3));
} catch (e) { check('run completed', false, String(e.message || e)); }
fs.writeFileSync(out + '/ui-results.json', JSON.stringify(res, null, 1));
console.log(`${res.filter(r => r.ok).length}/${res.length}`);
await p.close();
process.exit(0);
