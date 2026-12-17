// Albuminator - Lupa web editor helpers for the built-in browser (browser_repl).
// Usage: open the book in online-v3.lupa.co.il (user signed in), then paste this file
// into a browser_repl call once; afterwards call e.g. await processSpread(5, ['1201121202']).
// Times are MMDDhhmmss strings from the photo's EXIF time (Lupa creationDate).
// Tested with viewport {width:1400,height:900}; set it back to null before the user clicks.

var tab = await browser.tabs.getActive();
var P = tab.page;
await P.setViewportSize({ width: 1400, height: 900 });
var k = (await tab.screenshot({ scale: 0.1 }), 1372 / 1400); // screenshot px per css px

// ---------- album data ----------
await P.evaluate(() => {
  const img = [...document.querySelectorAll('img')].find(i => i.src.includes('photos.lupa.co.il') || i.src.startsWith('blob:'));
  const key = Object.keys(img).find(k => k.startsWith('__reactFiber')); let f = img[key];
  for (let d = 0; f && d < 60; d++, f = f.return) { const p = f.memoizedProps; if (p && p.value && p.value.currentAlbum) { window.__ca = p.value.currentAlbum; return; } }
});
var ALB = await P.evaluate(() => window.__ca.images.map(i => ({
  id: i.imageId, t: i.creationDate ? i.creationDate.slice(5, 19).replace(/[-T:]/g, '') : '9999999999',
  o: i.imageOriginalWidth > i.imageOriginalHeight ? 'H' : 'V', mw: i.imageMediumWidth, mh: i.imageMediumHeight,
  f: (() => { try { return JSON.parse(i.facesVision || '[]').map(o => [o.m_x, o.m_y, o.m_width, o.m_height]); } catch (e) { return []; } })()
})));
var TIME = {}, ORI = {}, FACES = {}, T2ID = {};
for (const a of ALB) { TIME[a.id] = a.t; ORI[a.id] = a.o; FACES[a.id] = a; (T2ID[a.t] = T2ID[a.t] || []).push(a.id); }
var nfaces = id => (FACES[id] && FACES[id].f.filter(f => f[2] > 18).length) || 0;

// ---------- panels ----------
var openPanel = async name => {
  const open = await P.evaluate(n => [...document.querySelectorAll('*')].some(e => e.children.length === 0 && (e.textContent || '').trim() === n && e.getBoundingClientRect().top < 120 && e.getBoundingClientRect().left > 800), name);
  if (!open) { await P.getByRole('button', { name }).click(); await P.waitForTimeout(600); }
};
var scrollPanel = async (top) => P.evaluate(t => { const sc = [...document.querySelectorAll('*')].filter(e => e.scrollHeight > e.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(e).overflowY) && e.getBoundingClientRect().left > 700); if (sc[0]) { if (t === 0) sc[0].scrollTop = 0; else sc[0].scrollTop += 350; } }, top);
var sideIds = async i => P.evaluate(i => { const e = document.querySelector(`[data-testid="sidebar-album-page-${i}"]`); if (!e) return null; const key = Object.keys(e).find(k => k.startsWith('__reactFiber')); let f = e[key];
  for (let d = 0; f && d < 8; d++, f = f.return) { const p = f.memoizedProps; if (p && p.imagesMap) return Object.values(p.imagesMap).map(im => im.m_image_name.replace('.jpg', '')); } return null; }, i);
var gotoSpread = async i => {
  await openPanel('סידור עמודים'); const th = P.locator(`[data-testid="sidebar-album-page-${i}"]`).first();
  for (const start of [false, true]) { if (start) await scrollPanel(0); for (let s = 0; s < 40 && !(await th.count()); s++) { await scrollPanel(); await P.waitForTimeout(120); } if (await th.count()) break; }
  await th.scrollIntoViewIfNeeded(); await th.click(); await P.waitForTimeout(900); return sideIds(i);
};

// ---------- frames on the open spread ----------
var frames = async () => P.evaluate(() => {
  const els = [...document.querySelectorAll('[data-testid^="drop-zone-editor-"]')].filter(e => !/add-image|drop-zone-editor-drop/.test(e.getAttribute('data-testid')));
  const out = [];
  for (const e of els) { const r = e.getBoundingClientRect(); if (r.width < 20 || r.left > 930) continue; let dd = null;
    for (const img of e.querySelectorAll('img')) { const key = Object.keys(img).find(k => k.startsWith('__reactFiber')); let f = img[key];
      for (let d = 0; f && d < 25 && !dd; d++, f = f.return) { const p = f.memoizedProps; if (!p) continue; for (const k of ['draggableData', 'data']) { const q = p[k]; if (q && q.image_name) { dd = q; break; } } } if (dd) break; }
    out.push({ id: dd ? dd.image_name.replace('.jpg', '') : null, crop: dd && dd.crop, x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height, l: r.left, t: r.top }); }
  return out; });
var spreadBox = async () => P.evaluate(() => { const b = document.querySelector('[data-testid^="drop-zone-editor-drop-"]').getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; });
// RTL reading order: right page first, then rows top to bottom, then right to left.
var readingOrder = (fs, box) => { const cx = box.x + box.w / 2; return fs.slice().sort((p, q) => {
  const pp = p.x > cx ? 0 : 1, qp = q.x > cx ? 0 : 1; if (pp !== qp) return pp - qp;
  const pr = Math.round((p.t - box.y) / (box.h * 0.2)), qr = Math.round((q.t - box.y) / (box.h * 0.2)); if (pr !== qr) return pr - qr; return q.x - p.x; }); };
var crossesFold = (f, gx) => f.l < gx - 2 && f.l + f.w > gx + 2;
var report = async () => { const box = await spreadBox(); return readingOrder(await frames(), box).map(f => TIME[f.id].slice(4, 8) + ORI[f.id] + '/' + (f.w > f.h * 1.05 ? 'h' : (f.h > f.w * 1.05 ? 'v' : 's'))).join(' '); };

// ---------- actions ----------
var swapIds = async (a1, b1) => { const fs = await frames(); const p = fs.find(f => f.id === a1), q = fs.find(f => f.id === b1); if (!p || !q) return 'nf'; await tab.drag(p.x * k, p.y * k, q.x * k, q.y * k); await P.waitForTimeout(800); return 'ok'; };
var removeById = async id => { const f = (await frames()).find(x => x.id === id); if (!f) return 'nf';
  await tab.hover(f.x * k, f.y * k); await P.waitForTimeout(350);
  const x = await P.evaluate(f => { const c = [...document.querySelectorAll('*')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 6 && b.width < 30 && b.height > 6 && b.height < 30 && b.left > f.l + f.w - 45 && b.left < f.l + f.w && b.top > f.t && b.top < f.t + 40; }); const last = c.sort((a, b) => b.getBoundingClientRect().left - a.getBoundingClientRect().left)[0]; if (!last) return null; const b = last.getBoundingClientRect(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; }, f);
  if (!x) return 'nox'; await tab.click(x.x * k, x.y * k); await P.waitForTimeout(800); return 'ok'; };
var thumbPos = async id => P.evaluate(id => { for (const img of [...document.querySelectorAll('img')].filter(i => i.src.includes('photos.lupa.co.il'))) { const key = Object.keys(img).find(k => k.startsWith('__reactFiber')); let f = img[key];
  for (let d = 0; f && d < 14; d++, f = f.return) { const p = f.memoizedProps; const im = p && (p.image || p.data); const iid = im && (im.imageId || (im.image_name || '').replace('.jpg', '')); if (iid) { if (iid === id) { if (img.getBoundingClientRect().left < 760) break; img.scrollIntoView({ block: 'center' }); const r = img.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; } break; } } } return null; }, id);
// Add from temporary storage: needs step-by-step pointer events so the add zone appears.
var addById = async id => { await openPanel('אחסון זמני'); const q = await thumbPos(id); if (!q) return 'no thumb';
  return P.evaluate(async ({ sx, sy }) => {
    const el = document.elementFromPoint(sx, sy); const sleep = ms => new Promise(r => setTimeout(r, ms));
    const opt = (x, y, up) => ({ bubbles: true, cancelable: true, composed: true, clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', isPrimary: true, button: 0, buttons: up ? 0 : 1 });
    el.dispatchEvent(new PointerEvent('pointerdown', opt(sx, sy))); let x = sx, y = sy;
    const mv = async (tx, ty, n) => { for (let i = 1; i <= n; i++) { document.dispatchEvent(new PointerEvent('pointermove', opt(x + (tx - x) * i / n, y + (ty - y) * i / n))); await sleep(25); } x = tx; y = ty; };
    await mv(450, 620, 20); await sleep(300);
    const z = document.querySelector('[data-testid^="drop-zone-add-image-editor-"]');
    if (!z) { document.dispatchEvent(new PointerEvent('pointerup', opt(x, y, true))); return 'no zone'; }
    const b = z.getBoundingClientRect(); await mv(b.x + b.width / 2, b.y + b.height / 2, 10); await sleep(300);
    document.dispatchEvent(new PointerEvent('pointerup', opt(x, y, true))); await sleep(600); return 'added'; }, { sx: q.x, sy: q.y }); };
var deleteSpread = async (i, check) => { const ids = await sideIds(i); if (!ids || !ids.every(id => check(TIME[id]))) return 'skip';
  const th = P.locator(`[data-testid="sidebar-album-page-${i}"]`).first(); await th.scrollIntoViewIfNeeded(); await th.hover(); await P.waitForTimeout(400);
  const r = await th.evaluate(e => { const b = e.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; });
  const pt = await P.evaluate(r => { const e = [...document.querySelectorAll('[aria-label="delete_icon"],[data-testid="delete_icon"]')].find(e => { const b = e.getBoundingClientRect(); return b.top > r.y && b.top < r.y + r.h + 40 && b.left > r.x - 5 && b.left < r.x + r.w; }); if (!e) return null; const b = e.getBoundingClientRect(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; }, r);
  if (!pt) return 'no icon'; await tab.click(pt.x * k, pt.y * k); await P.getByText('אוקיי, תמחקו').click({ timeout: 4000 }); await P.waitForTimeout(1200); return 'deleted'; };

// ---------- layout choice ----------
var pickerLayouts = async () => P.evaluate(() => { const res = [], seen = new Set(); for (const e of document.querySelectorAll('div')) { const key = Object.keys(e).find(k => k.startsWith('__reactFiber')); const f = e[key] && e[key].return; const p = f && f.memoizedProps; if (!p || !p.item || !p.item.m_containers || seen.has(p.item.m_ID)) continue; seen.add(p.item.m_ID);
  res.push({ id: p.item.m_ID, cs: p.item.m_containers.filter(c => c.family === 'IMAGE').map(c => ({ x: c.x, y: c.y, w: c.width, h: c.height, r: c.width / c.height })) }); } return res; });
var scoreLayout = (L, oris) => { const ord = readingOrder(L.cs.map(c => ({ x: c.x, t: c.y - c.h / 2, r: c.r, w: c.w, l: c.x - c.w / 2 })), { x: 0, y: 0, w: 7087, h: 2551 });
  let s = 0; ord.forEach((f, j) => { const o = oris[j];
    if (o === 'V') { if (f.r > 1.4) s += 4; else if (f.r > 1.05) s += 2; else if (f.r >= 0.95) s += 1; } else { if (f.r < 0.95) s += 4; else if (f.r <= 1.05) s += 1; else if (f.r > 2.2) s += 1; }
    if (f.l < 3543 - 60 && f.l + f.w > 3543 + 60) { const rel = (3543 - f.l) / f.w; s += (rel > 0.2 && rel < 0.8) ? 5 : 1; } }); return s; };
var clickLayout = async id => P.evaluate(id => { for (const e of document.querySelectorAll('div')) { const key = Object.keys(e).find(k => k.startsWith('__reactFiber')); const f = e[key] && e[key].return; const p = f && f.memoizedProps; if (p && p.item && p.item.m_ID === id && p.item.m_containers) { e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; } } return null; }, id);
var bestLayout = async () => { const ids = (await frames()).map(f => f.id).filter(Boolean).sort((p, q) => TIME[p] < TIME[q] ? -1 : 1); const oris = ids.map(id => ORI[id]);
  await openPanel('סידור תמונות'); const sc = (await pickerLayouts()).filter(l => l.cs.length === ids.length).map(l => ({ l, s: scoreLayout(l, oris) })).sort((p, q) => p.s - q.s); return sc[0] && sc[0].l.id; };
var applyLayout = async id => { await openPanel('סידור תמונות'); const p = await clickLayout(id); await tab.click(p.x * k, p.y * k); await P.waitForTimeout(1200); };

// ---------- ordering, family photo, fold check ----------
var arrange = async pin => { for (let it = 0; it < 14; it++) { const box = await spreadBox(); const ord = readingOrder((await frames()).filter(f => f.id), box).filter(f => f.id !== pin);
  const want = ord.map(f => f.id).sort((p, q) => TIME[p] < TIME[q] ? -1 : (TIME[p] > TIME[q] ? 1 : 0)); const j = ord.findIndex((f, j) => f.id !== want[j]); if (j < 0) return 'sorted';
  const src = ord.find(f => f.id === want[j]); await tab.drag(src.x * k, src.y * k, ord[j].x * k, ord[j].y * k); await P.waitForTimeout(800); } return 'gave up'; };
var familyBig = async () => { const fs = (await frames()).filter(f => f.id); const box = await spreadBox(); const gx = box.x + box.w / 2;
  const areas = fs.map(f => f.w * f.h).sort((p, q) => p - q); const med = areas[Math.floor(areas.length / 2)];
  const big = fs.filter(f => !crossesFold(f, gx)).sort((p, q) => q.w * q.h - p.w * p.h)[0]; if (!big || big.w * big.h < 1.5 * med) return null;
  if (nfaces(big.id) >= 3) return big.id; const fr = big.w / big.h; const ok = o => fr > 1.05 ? o === 'H' : (fr < 0.95 ? o === 'V' : true);
  const c = fs.filter(f => f.id !== big.id && nfaces(f.id) >= 3 && ok(ORI[f.id])).sort((p, q) => Math.abs(+TIME[p.id] - +TIME[big.id]) - Math.abs(+TIME[q.id] - +TIME[big.id]))[0];
  if (!c) return null; await swapIds(c.id, big.id); return c.id; };
var faceHits = async () => { const fs = await frames(); const box = await spreadBox(); const gx = box.x + box.w / 2; const hits = [];
  for (const f of fs) { if (!f.id || !f.crop || !crossesFold(f, gx)) continue; const F = FACES[f.id]; const sc = 900 / Math.min(F.mw, F.mh);
    for (const [x, y, w] of F.f) { const rel = ((x + w / 2) * sc - f.crop.x) / f.crop.width; if (rel < -0.05 || rel > 1.05) continue;
      const sx = f.l + rel * f.w, sw = w * sc / f.crop.width * f.w; if (Math.abs(sx - gx) < sw + 10) hits.push(f.id); } } return hits; };
var fixFold = async pin => { for (let round = 0; round < 3; round++) { const hits = await faceHits(); if (!hits.length) return 'clean';
  const hid = hits[0]; const box = await spreadBox(); const gx = box.x + box.w / 2;
  const cands = (await frames()).filter(f => f.id && f.id !== hid && f.id !== pin && !crossesFold(f, gx)).sort((p, q) => Math.abs(+TIME[p.id] - +TIME[hid]) - Math.abs(+TIME[q.id] - +TIME[hid]));
  let fixed = false; for (const c of cands.slice(0, 7)) { await swapIds(hid, c.id); if (!(await faceHits()).length) { fixed = true; break; } await swapIds(hid, c.id); }
  if (!fixed) return 'FACE ON FOLD ' + TIME[hid]; } return 'clean'; };

// ---------- one spread end to end ----------
var processSpread = async (i, removeTimes = []) => { const ids = await gotoSpread(i); const log = ['S' + i + ' n' + ids.length];
  for (const t of removeTimes) { const id = (T2ID[t] || []).find(x => ids.includes(x)); log.push(t.slice(4) + ':' + (id ? await removeById(id) : 'notin')); }
  const L = await bestLayout(); if (L) await applyLayout(L);
  log.push(await arrange()); const pin = await familyBig(); if (pin) log.push('family big ' + await arrange(pin));
  log.push(await fixFold(pin)); log.push(await report()); return log.join(' | '); };
console.log('albuminator lupa helpers loaded');
