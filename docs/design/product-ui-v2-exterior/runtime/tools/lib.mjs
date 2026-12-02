// Minimal CDP helper (Edge headless, no extra dependency).
import fs from 'node:fs';
import path from 'node:path';
export const CDP = process.env.CDP || 'http://127.0.0.1:9333';
export const BASE = process.env.BASE || 'http://127.0.0.1:8791';
export async function open() {
  const page = await (await fetch(CDP + '/json/new?about:blank', { method: 'PUT' })).json();
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  const pending = new Map(); let n = 0; const errors = [];
  ws.addEventListener('message', ev => {
    const m = JSON.parse(ev.data);
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails?.exception?.description || m.params.exceptionDetails?.text);
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push('console.error: ' + m.params.args.map(a => a.value ?? a.description).join(' '));
    if (m.id && pending.has(m.id)) { const { res, rej } = pending.get(m.id); pending.delete(m.id); m.error ? rej(Error(m.error.message)) : res(m.result); }
  });
  await new Promise((r, j) => { ws.addEventListener('open', r, { once: true }); ws.addEventListener('error', j, { once: true }); });
  const cmd = (method, params = {}) => new Promise((res, rej) => { const id = ++n; pending.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
  await cmd('Page.enable'); await cmd('Runtime.enable');
  const ev = async (expr) => { const r = await cmd('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result?.value; };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const wait = async (expr, label, t = 20000) => { const s = Date.now(); while (Date.now() - s < t) { let ok = false; try { ok = await ev(expr); } catch { } if (ok) return ok; await sleep(150); } throw Error('timeout: ' + label); };
  const viewport = (width, height, mobile = false, dpr = 1) => cmd('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: dpr, mobile });
  const shot = async (file, full = false) => { fs.mkdirSync(path.dirname(file), { recursive: true }); const r = await cmd('Page.captureScreenshot', { format: 'png', captureBeyondViewport: full }); fs.writeFileSync(file, Buffer.from(r.data, 'base64')); };
  const goto = async (url) => { await cmd('Page.navigate', { url }); await sleep(300); };
  const close = async () => { try { ws.close(); await fetch(CDP + '/json/close/' + page.id); } catch { } };
  return { cmd, ev, sleep, wait, viewport, shot, goto, close, errors };
}
