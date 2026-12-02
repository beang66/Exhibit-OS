// D5 API-level end-to-end on isolated store. usage: BASE=... OUTJSON=... node api_e2e.mjs
import fs from 'node:fs';
const BASE = process.env.BASE;
const out = [];
const ok = (n, c, d = '') => { out.push({ n, ok: !!c }); console.log((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : ' :: ' + JSON.stringify(d).slice(0, 500))); };
let token = null;
const call = async (m, p, body, tok = token) => {
  const h = { Accept: '*/*' }; if (tok) h['X-Exhibit-Workspace'] = tok; if (body) h['Content-Type'] = 'application/json';
  const r = await fetch(BASE + p, { method: m, headers: h, body: body ? JSON.stringify(body) : undefined });
  const t = await r.text(); let j = t; try { j = JSON.parse(t); } catch {}
  if (m === 'POST' && r.status === 200 && j && j.workspace_token && tok === token && tok !== 'bogus') token = j.workspace_token;
  return { s: r.status, j, t, r };
};
const ws = async () => { const r = await call('GET', '/api/general/workspace', null, null); token = r.j.workspace_token; return r.j; };
let w = await ws();
const origId = w.project.id;
const id = w.selected; const rev = w.source_revision;
const dj = async () => (await call('GET', `/api/general/candidates/${id}/data.json`)).j;
// concept select
const d0 = await dj(); const copts = d0.concept_options;
ok('concept: >=2 options', copts.length >= 2, copts.length);
for (const o of [copts[1], copts[copts.length - 1], copts[0]]) {
  const s = await call('POST', `/api/general/candidates/${id}/concepts/select`, { source_revision: rev, concept_id: o.id });
  ok(`concept: select ${o.id} -> selected, unapproved, project untouched`, s.s === 200 && s.j.selected_concept_id === o.id && s.j.approved === false && s.j.project_modified === false, [s.s, s.j]);
  const dd = await dj(); ok(`concept: data.json selected_concept_id==${o.id}`, dd.selected_concept_id === o.id, dd.selected_concept_id);
}
ok('concept: unknown option 404', (await call('POST', `/api/general/candidates/${id}/concepts/select`, { source_revision: rev, concept_id: 'NOPE' })).s === 404);
ok('concept: stale revision 409', (await call('POST', `/api/general/candidates/${id}/concepts/select`, { source_revision: rev - 1, concept_id: copts[0].id })).s === 409);
// placement
const dpost = await dj(); const a = dpost.assets[0]; const [x0, y0] = a.position;
console.log('OBS: asset0 position before concept selects', d0.assets[0].position.join(), 'after', a.position.join());
const bad = await call('POST', `/api/general/candidates/${id}/assets/move`, { source_revision: rev, asset_id: a.id, x_m: -500, y_m: -500 });
ok('placement: out-of-site rejected 422', bad.s === 422, [bad.s, bad.t.slice(0, 200)]);
ok('placement: out-of-site left position unchanged', JSON.stringify((await dj()).assets[0].position.slice(0,2)) === JSON.stringify([x0, y0]));
ok('placement: zero move 422', (await call('POST', `/api/general/candidates/${id}/assets/move`, { source_revision: rev, asset_id: a.id, x_m: x0, y_m: y0 })).s === 422);
ok('placement: unknown asset 404', (await call('POST', `/api/general/candidates/${id}/assets/move`, { source_revision: rev, asset_id: 'NOPE', x_m: 1, y_m: 1 })).s === 404);
let moved = null;
for (const [dx, dy] of [[0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5], [1, 0], [0, 1]]) {
  const m = await call('POST', `/api/general/candidates/${id}/assets/move`, { source_revision: rev, asset_id: a.id, x_m: x0 + dx, y_m: y0 + dy });
  if (m.s === 200) { moved = m; break; }
}
ok('placement: valid move accepted (unapproved, project unmodified, valid)', moved && moved.j.moved && moved.j.approved === false && moved.j.project_modified === false && moved.j.validation.valid, moved && moved.j);
const dm = await dj();
ok('placement: position changed', JSON.stringify(dm.assets[0].position) !== JSON.stringify([x0, y0]), dm.assets[0].position);
// same-revision exports of the moved candidate
w = await ws();
const sha = w.plan.source_sha256; const snap = w.plan.snapshots[id];
ok('exports: workspace snapshot == move response snapshot', snap === moved.j.candidate_snapshot, [snap, moved.j.candidate_snapshot]);
const q = `source_revision=${w.source_revision}&source_sha256=${sha}&snapshot=${snap}`;
const ex = {};
for (const art of ['proposal.html', 'presentation.html', 'plan.svg', 'data.json']) {
  const r = await call('GET', `/general/output/${id}/${art}?${q}`); ex[art] = r;
  ok(`exports: ${art} 200 with same revision/snapshot headers`, r.s === 200 && r.r.headers.get('x-exhibit-source-revision') === String(w.source_revision) && r.r.headers.get('x-exhibit-snapshot') === snap, [r.s, r.r.headers.get('x-exhibit-snapshot')]);
}
const pos = JSON.stringify(dm.assets[0].position);
ok('exports: data.json contains moved position', JSON.parse(ex['data.json'].t).assets[0].position.join() === dm.assets[0].position.join());
ok('exports: svg is svg, html is html', /<svg/.test(ex['plan.svg'].t) && /<html/i.test(ex['proposal.html'].t) && /<html/i.test(ex['presentation.html'].t));
ok('exports: HTML not PPT (no pptx content-type)', !/presentationml/.test(ex['presentation.html'].r.headers.get('content-type') || ''));
ok('exports: wrong snapshot -> 409', (await call('GET', `/general/output/${id}/plan.svg?source_revision=${w.source_revision}&source_sha256=${sha}&snapshot=deadbeef`)).s === 409);
ok('exports: wrong sha -> 409', (await call('GET', `/general/output/${id}/plan.svg?source_revision=${w.source_revision}&source_sha256=00&snapshot=${snap}`)).s === 409);
fs.writeFileSync(process.env.OUTJSON + '.svg', ex['plan.svg'].t); fs.writeFileSync(process.env.OUTJSON + '.data.json', ex['data.json'].t);
// undo
const undo = await call('POST', `/api/general/candidates/${id}/undo`, { source_revision: rev });
ok('undo: 200', undo.s === 200, undo.t.slice(0, 200));
ok('undo: position restored', JSON.stringify((await dj()).assets[0].position.slice(0,2)) === JSON.stringify([x0, y0]));
ok('undo: empty stack 409', (await call('POST', `/api/general/candidates/${id}/undo`, { source_revision: rev })).s === 409);
ok('stale export after undo: old snapshot 409', (await call('GET', `/general/output/${id}/plan.svg?${q}`)).s === 409);
// stale/cross-tab
ok('stale: move on old revision 409', (await call('POST', `/api/general/candidates/${id}/assets/move`, { source_revision: rev - 1, asset_id: a.id, x_m: x0 + 0.5, y_m: y0 })).s === 409);
let ver = (await ws()).workspace_version;
const s1 = await call('POST', '/api/general/workspace/save', { draft: { stage: 'brief' }, expected_version: ver });
ok('draft save with current version 200', s1.s === 200, s1.t.slice(0, 200));
ok('cross-tab: second save w/ old version 409', (await call('POST', '/api/general/workspace/save', { draft: { stage: 'concept' }, expected_version: ver })).s === 409);
ok('cross-tab: wrong token 409', (await call('POST', '/api/general/workspace/save', { draft: { stage: 'concept' }, expected_version: s1.j.workspace_version }, 'bogus')).s === 409);
ok('cross-tab: tokenless write 409', (await call('POST', '/api/general/workspace/save', { draft: { stage: 'concept' } }, '')).s === 409);
// new project / reopen
const w3 = await ws();
const np = await call('POST', '/api/general/projects/new', { title: 'D5 격리 신규', expected_version: w3.workspace_version });
ok('new project: 200, active, blank (no plan)', np.s === 200 && np.j.project.title === 'D5 격리 신규' && !np.j.plan, [np.s, np.t.slice(0, 200)]);
token = np.j.workspace_token;
const sv = await call('POST', '/api/general/workspace/save', { draft: { stage: 'brief', brief: { goal: 'D5 초안 표식' } }, expected_version: np.j.workspace_version });
ok('new project: draft saved', sv.s === 200, sv.t.slice(0, 200));
const reop = await call('POST', `/api/general/projects/${origId}/open`, { expected_version: sv.j.workspace_version });
ok('reopen original project: title/plan/3 candidates preserved', reop.s === 200 && reop.j.project.id === origId && reop.j.plan && reop.j.plan.candidates.length === 3, [reop.s, reop.t.slice(0, 200)]);
token = reop.j.workspace_token;
const list = (await call('GET', '/api/general/projects', null, null)).j;
const ids = JSON.stringify(list);
const newProj = (Array.isArray(list) ? list : list.projects).find(p => p.title === 'D5 격리 신규');
ok('project list has both projects', !!newProj && ids.includes(origId), ids.slice(0, 200));
const back = await call('POST', `/api/general/projects/${newProj.id}/open`, { expected_version: reop.j.workspace_version });
ok('reopen new project: saved draft persists', back.s === 200 && JSON.stringify(back.j.draft).includes('D5 초안 표식'), back.j.draft);
// compare
const cmp = await call('GET', '/api/general/compare');
console.log('compare status', cmp.s, String(cmp.t).slice(0, 160));
const failed = out.filter(x => !x.ok).length;
console.log(`\n${out.length - failed}/${out.length} passed`);
fs.writeFileSync(process.env.OUTJSON, JSON.stringify(out, null, 1));
