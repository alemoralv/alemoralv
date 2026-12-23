/* Verification of the hero portrait. From the repository root, with a static
   server for it running (SITE, default http://127.0.0.1:4520/):

     node blender/avatar/verification/verify.mjs

   System Chrome with real WebGL (ANGLE D3D11). Writes shots/ and report.json
   beside this file and exits 1 if any check fails. */
import fs from 'node:fs';
import path from 'node:path';
import { here, launch, ready, site } from './browser.mjs';

const shots = path.join(here, 'shots');
fs.mkdirSync(shots, { recursive: true });
for (const f of fs.readdirSync(shots)) if (f.endsWith('.png')) fs.unlinkSync(path.join(shots, f));

const report = { date: new Date().toISOString(), site, checks: [], layout: {}, frames: {} };
let failed = 0;
const check = (name, ok, detail = '') => { report.checks.push({ name, ok: Boolean(ok), detail }); if (!ok) failed++; console.log((ok ? 'ok    ' : 'FAIL  ') + name + (detail !== '' ? '  ' + (typeof detail === 'string' ? detail : JSON.stringify(detail)) : '')); };
const round = (v, n = 2) => +v.toFixed(n);
const BUILT = 560;                                            // 1440 x 900: he is whole and the opening is still held

const noise = /X4122|GL Driver Message|GPU stall/;            // driver chatter, not the page
async function open(browser, { width, height, ...more }, setup) {
  const phone = width <= 760;
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: phone ? 2 : 1, isMobile: phone, hasTouch: phone, ...more });
  const page = await context.newPage();
  page.problems = [];
  page.on('console', m => { if (m.type() === 'error' || (m.type() === 'warning' && !noise.test(m.text()))) page.problems.push(m.type() + ': ' + m.text().slice(0, 200)); });
  page.files = [];
  page.on('request', r => { if (/\.(glb|webp)/.test(r.url())) page.files.push(r.url().split('/').pop().split('?')[0]); });
  page.on('pageerror', e => page.problems.push('pageerror: ' + e.message));
  if (setup) await setup(page, context);
  return page;
}
const probe = page => page.evaluate(() => document.querySelector('[data-avatar-stage]').portrait?.probe() || null);
const scroll = (page, y) => page.evaluate(y => new Promise(done => { scrollTo({ top: y, behavior: 'instant' }); requestAnimationFrame(() => requestAnimationFrame(() => done(scrollY))); }), y);
const boxes = page => page.evaluate(() => {
  const q = s => { const r = document.querySelector(s)?.getBoundingClientRect(); return r && { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
  return { nav: q('nav.index'), hero: q('.masthead'), run: q('[data-avatar-run]'), stage: q('[data-avatar-stage]'), canvas: q('.avatar-canvas'), lead: q('.masthead-lead'), about: q('#about'), caption: q('.masthead-plate figcaption'),
    y: scrollY, page: document.documentElement.scrollHeight, sideways: document.documentElement.scrollWidth - document.documentElement.clientWidth };
});
/* Every line of text, link and button outside the nav that the canvas box touches.
   Text is measured by its own lines, not by its block. */
const touching = page => page.evaluate(() => {
  const c = document.querySelector('.avatar-canvas').getBoundingClientRect(), out = [];
  const hit = (r, what) => { if (r.width > 0.5 && r.height > 0.5 && r.left < c.right - 0.5 && r.right > c.left + 0.5 && r.top < c.bottom - 0.5 && r.bottom > c.top + 0.5) out.push(what); };
  for (const el of document.querySelectorAll('[data-avatar-run] a, [data-avatar-run] button, .region a, .region button')) hit(el.getBoundingClientRect(), 'control ' + (el.textContent.trim() || el.getAttribute('aria-label') || '').slice(0, 30));
  for (const root of document.querySelectorAll('[data-avatar-run], .region')) {
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), range = document.createRange();
    for (let n; (n = walk.nextNode());) if (n.data.trim() && !n.parentElement.closest('[aria-hidden="true"], script, style')) { range.selectNodeContents(n); for (const r of range.getClientRects()) hit(r, 'text ' + n.data.trim().slice(0, 30)); }
  }
  return [...new Set(out)];
});
/* The scroll position at which the page asks for a given share of the build (0) or of his leaving (1). */
async function find(page, index, target, high) {
  let a = 0, b = high;
  for (let i = 0; i < 14; i++) { const m = (a + b) / 2; await scroll(page, m); ((await probe(page)).want[index] < target) ? a = m : b = m; }
  return Math.ceil(b);
}

const browser = await launch();

/* ---------------------------------------------------- choreography, layout */
for (const [width, height] of [[1440, 900], [1024, 768], [1920, 1080], [390, 844], [800, 1100], [1366, 640]]) {
  const size = width + 'x' + height, keep = width !== 800 && width !== 1366;
  const page = await open(browser, { width, height }, p => p.addInitScript(() => {
    window.__shift = 0; new PerformanceObserver(l => l.getEntries().forEach(e => { window.__shift += e.value; })).observe({ type: 'layout-shift', buffered: true });
  }));
  await page.goto(site, { waitUntil: 'load' });
  await ready(page); await page.waitForTimeout(900);
  const shift = await page.evaluate(() => window.__shift);
  check(size + ' nothing moves when he arrives', shift < 0.02, 'layout shift ' + round(shift, 4));

  const top = await boxes(page), limit = top.run.h + 200;
  const at = {};
  for (const [name, index, target] of [['start', 0, 0.002], ['b25', 0, 0.25], ['b50', 0, 0.5], ['b75', 0, 0.75], ['built', 0, 0.999]]) at[name] = await find(page, index, target, limit);
  const list = [['0', 0], ['25', at.b25], ['50', at.b50], ['75', at.b75], ['100', at.built], ['released', at.built + Math.round(height * 0.45)]];
  const inside = [], hits = [], shares = [];
  for (const [name, y] of list) {
    await scroll(page, y); await page.waitForTimeout(1100);
    const b = await boxes(page), p = await probe(page);
    shares.push(name + ':' + round(p.build) + '/' + round(p.leave) + ' ' + p.drawn);
    hits.push(...(await touching(page)).map(h => name + ' ' + h));
    inside.push(b.canvas.t >= b.hero.t - 0.5 && b.canvas.b <= b.hero.b + 0.5 && b.canvas.b <= b.about.t && b.sideways <= 0);
    if (keep) await page.screenshot({ path: path.join(shots, `${width}-${name}.png`) });
  }
  check(size + ' canvas never meets text, links or buttons', !hits.length, hits.slice(0, 4).join(' | '));
  check(size + ' canvas stays inside the opening', inside.every(Boolean));
  const b0 = await (await scroll(page, 0), boxes(page));
  check(size + ' stage and buttons fit under the nav', width <= 760 || (b0.stage.t >= b0.nav.b && b0.caption.b <= height), { stage: [round(b0.stage.w, 0), round(b0.stage.h, 0)], captionBottom: round(b0.caption.b, 0) });

  // About Me in view: the canvas has ended above it, wherever that is.
  await page.evaluate(() => { const a = document.querySelector('#about').getBoundingClientRect(); scrollTo({ top: a.top + scrollY - innerHeight * 0.5, behavior: 'instant' }); });
  await page.waitForTimeout(250);
  await page.waitForTimeout(500);
  const mid = await boxes(page), dust = await probe(page);
  check(size + ' he is not drawn over About Me', mid.canvas.b <= mid.about.t, { canvasBottom: round(mid.canvas.b, 0), aboutTop: round(mid.about.t, 0) });
  const last = await find(page, 1, 0.999, limit + height), gone = await boxes(page);
  check(size + ' he is dust again before the stage has left', gone.stage.b > gone.nav.b, { scroll: last, stageLeft: round(gone.stage.b - gone.nav.b, 0), withAboutHalfUp: round(dust.leave) });

  // The way back: the same height on the page gives the same figure.
  await scroll(page, at.b50); await page.waitForTimeout(1300);
  const back = await probe(page);
  await scroll(page, 0); await page.waitForTimeout(1500);
  const none = await probe(page);
  check(size + ' scrolling back un-makes him', Math.abs(back.build - 0.5) < 0.03 && back.leave === 0 && none.build < 0.001, { half: round(back.build), top: round(none.build) });
  report.layout[size] = { nav: b0.nav.h, hero: b0.hero.h, pin: b0.run.h - b0.hero.h, stage: [b0.stage.w, b0.stage.h], canvas: [b0.canvas.w, b0.canvas.h], stageTop: b0.stage.t, aboutTop: b0.about.t, page: b0.page, scroll: at, shares };
  check(size + ' only the points are downloaded', page.files.filter(f => f.endsWith('.glb')).join() === 'alex-points.glb', page.files.join(', '));
  check(size + ' no console errors', !page.problems.length, page.problems.join(' | '));
  await page.context().close();
}

/* ---------------------------------------- anchors, storm, context, pausing */
{
  const page = await open(browser, { width: 1440, height: 900 });
  await page.goto(site, { waitUntil: 'load' }); await ready(page);
  const settled = async () => { let y = -1; for (let i = 0; i < 60; i++) { await page.waitForTimeout(100); const n = await page.evaluate(() => scrollY); if (n === y) return; y = n; } };
  const landing = id => page.evaluate(id => { const e = document.getElementById(id), pad = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0, own = parseFloat(getComputedStyle(e).scrollMarginTop) || 0; return { top: Math.round(e.getBoundingClientRect().top), want: Math.round(pad + own), nav: document.querySelector('nav.index').offsetHeight }; }, id);
  const ids = await page.evaluate(() => [...document.querySelectorAll('nav.index a[href^="#"]')].map(a => a.getAttribute('href').slice(1)).filter(id => id !== 'home' && document.getElementById(id)));
  for (const id of ids) {
    await page.click(`nav.index a[href="#${id}"]`); await page.waitForTimeout(150); await settled();
    const l = await landing(id), end = await page.evaluate(() => scrollY + innerHeight >= document.documentElement.scrollHeight - 2);
    check('#' + id + ' lands', end || Math.abs(l.top - l.want) <= 3, l);
  }
  await page.click('nav.index a[href="#home"]'); await page.waitForTimeout(150); await settled();
  check('#home returns to the top', await page.evaluate(() => scrollY) <= 1);

  const far = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  for (let i = 0; i < 200; i++) await page.evaluate(y => scrollTo({ top: y, behavior: 'instant' }), i % 5 === 4 ? Math.random() * far : Math.random() * 1100);
  await scroll(page, BUILT); await page.waitForTimeout(1800);
  const a = await probe(page); await page.waitForTimeout(400); const b = await probe(page);
  check('200-step scroll storm leaves the renderer alive', !b.lost && b.frames > a.frames && b.build === 1, { build: b.build, frames: b.frames - a.frames });

  await page.evaluate(() => { window.__old = document.querySelector('.avatar-canvas'); __old.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext(); });
  await page.waitForTimeout(120);
  const gap = await page.evaluate(() => { const i = document.querySelector('.avatar-still'), c = getComputedStyle(i); return { still: c.display, live: document.querySelector('[data-avatar-stage]').classList.contains('is-live') }; });
  await page.waitForFunction(() => document.querySelector('.avatar-canvas') && document.querySelector('.avatar-canvas') !== window.__old && document.querySelector('[data-avatar-stage].is-live'), null, { timeout: 20000 }).catch(() => {});
  await page.waitForTimeout(1800);
  const c = await probe(page);
  check('a lost context recovers, with the finished still in between', c && !c.lost && c.build === 1 && gap.still === 'block' && !gap.live && await page.locator('.avatar-canvas').count() === 1, { gap, build: c?.build });

  await scroll(page, far); await page.waitForTimeout(300);
  const off1 = await probe(page); await page.waitForTimeout(700); const off2 = await probe(page);
  check('nothing is drawn while he is off screen', !off2.active && off1.frames === off2.frames);
  await scroll(page, 300); await page.waitForTimeout(500);
  await page.evaluate(() => { Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
  const h1 = await probe(page); await page.waitForTimeout(600); const h2 = await probe(page);
  await page.evaluate(() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); });
  await page.waitForTimeout(400); const h3 = await probe(page);
  check('nothing is drawn in a hidden tab, and it resumes', h1.frames === h2.frames && h3.frames > h2.frames);

  await scroll(page, BUILT); await page.reload({ waitUntil: 'load' }); await ready(page); await page.waitForTimeout(2500);
  const r = await probe(page), y = await page.evaluate(() => scrollY);
  check('reload part-way down shows him made to that point', y > BUILT - 40 && r.build > 0.95, { y, build: round(r.build) });
  check('no console errors in this run', !page.problems.filter(p => !/context/i.test(p)).length, page.problems.join(' | '));
  await page.context().close();
}

/* ------------------------------------------------------------ interaction */
{
  const page = await open(browser, { width: 1440, height: 900 });
  await page.goto(site, { waitUntil: 'load' }); await ready(page);
  await scroll(page, BUILT); await page.waitForTimeout(1800);
  const s = (await boxes(page)).stage, cx = s.l + s.w / 2, cy = s.t + s.h / 2;
  const clip = { x: s.l - 70, y: s.t - 20, width: s.w + 140, height: s.h + 40 };
  const shot = name => page.screenshot({ path: path.join(shots, 'act-' + name + '.png'), clip });
  await page.mouse.move(160, 420, { steps: 6 }); await page.waitForTimeout(1100); const left = await probe(page); await shot('look-left');
  await page.mouse.move(1425, 860, { steps: 6 }); await page.waitForTimeout(1100); const right = await probe(page); await shot('look-right');
  check('his head follows the pointer', left.look[0] < -0.6 && right.look[0] > 0.5 && right.look[1] > 0.4, { left: left.look.map(v => round(v)), right: right.look.map(v => round(v)) });
  await page.mouse.move(cx - 150, cy + 60); await page.mouse.move(cx + 60, cy - 60, { steps: 14 }); const parted = await probe(page); await shot('disturbed');
  await page.waitForTimeout(3000); const healed = await probe(page);
  check('the pointer parts the points, and they close again under it', parted.stir > 0.4 && healed.stir < 0.02, { moving: round(parted.stir), resting: round(healed.stir, 3) });
  await page.evaluate(() => document.documentElement.dispatchEvent(new PointerEvent('pointerleave'))); await page.waitForTimeout(1800);
  check('and eases back when it leaves', Math.abs((await probe(page)).look[0]) < 0.05);

  await page.mouse.move(cx - 60, cy); await page.mouse.down(); await page.mouse.move(cx + 90, cy, { steps: 10 });
  const drag = await probe(page); await page.mouse.move(cx + 120, cy, { steps: 3 }); await page.mouse.up();   // let go while still moving
  const loose = await probe(page); await page.waitForTimeout(350);
  const coast = await probe(page); await shot('drag'); await page.waitForTimeout(6200); const home = await probe(page);
  check('dragging turns him, he coasts, then faces front again', drag.turn > 0.8 && coast.turn > loose.turn + 0.1 && home.turn === 0 && home.plays === 0, { drag: round(drag.turn), released: round(loose.turn), coast: round(coast.turn), home: home.turn });

  const played = [];
  for (let i = 0; i < 3; i++) { await page.mouse.click(cx, cy); await page.waitForTimeout(1600); played.push((await probe(page)).playing); await shot('gesture-' + (i + 1)); }
  check('each click plays the next gesture', new Set(played).size === 3 && played.every(Boolean), played.join(', '));
  await page.waitForTimeout(10500);
  check('and he returns to the idle', (await probe(page)).playing === null);

  await page.mouse.move(20, 20); await page.evaluate(() => document.activeElement.blur());
  await page.focus('.masthead-lead a:last-of-type'); for (let i = 0; i < 8 && !await page.evaluate(() => document.activeElement.matches('[data-avatar-stage]')); i++) await page.keyboard.press('Tab');
  const focus = await page.evaluate(() => { const e = document.activeElement, c = getComputedStyle(e); return { stage: e.matches('[data-avatar-stage]'), outline: c.outlineStyle + ' ' + c.outlineWidth, name: e.getAttribute('aria-label') }; });
  await page.keyboard.press('ArrowRight'); await page.waitForTimeout(350); const k1 = await probe(page); await shot('keyboard');
  await page.keyboard.press('Enter'); await page.waitForTimeout(300); const k2 = await probe(page); const y0 = await page.evaluate(() => scrollY);
  await page.keyboard.press('Space'); await page.waitForTimeout(500); const k3 = await probe(page);
  check('Tab reaches him with a visible ring', focus.stage && focus.outline === 'solid 3px', focus);
  check('arrows turn him; Enter and Space play a gesture without scrolling', k1.turn > 0.1 && k2.plays === 4 && k3.plays === 5 && await page.evaluate(() => scrollY) === y0);
  await page.keyboard.press('Tab');
  check('the canvas is not a tab stop', await page.evaluate(() => document.activeElement.textContent.trim()) === "Master's Thesis");
  await page.context().close();
}
{
  const page = await open(browser, { width: 390, height: 844 });
  await page.goto(site, { waitUntil: 'load' }); await ready(page);
  await scroll(page, 480); await page.waitForTimeout(1500);
  const s = (await boxes(page)).stage, cx = s.l + s.w / 2, cy = s.t + s.h / 2;
  await page.touchscreen.tap(cx, cy); await page.waitForTimeout(500);
  const tapped = await probe(page), cdp = await page.context().newCDPSession(page);
  const swipe = async (x, y, dy) => {
    const from = await page.evaluate(() => scrollY);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
    for (let i = 1; i <= 12; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y: y + dy * i / 12 }] }); await page.waitForTimeout(16); }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await page.waitForTimeout(600);
    return Math.round(await page.evaluate(() => scrollY) - from);
  };
  const onHim = await swipe(cx, cy, -120), p = await probe(page);
  await scroll(page, 0); await page.waitForTimeout(300); const onText = await swipe(150, 300, -120);
  check('phone: a tap plays a gesture', tapped.plays === 1);
  check('phone: a vertical swipe on him scrolls the page and does nothing else', onHim > 80 && Math.abs(onHim - onText) < 12 && p.plays === 1 && Math.abs(p.turn) < 0.02, { onHim, onText });
  await scroll(page, 480); await page.waitForTimeout(400);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: cx - 70, y: cy }] });
  for (let i = 1; i <= 8; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: cx - 70 + i * 17, y: cy }] }); await page.waitForTimeout(16); }
  const swiped = await probe(page); await page.screenshot({ path: path.join(shots, 'act-finger.png') }); await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  check('phone: a sideways swipe turns him', swiped.turn > 0.5, { turn: round(swiped.turn) });
  check('phone: and disturbs the points under the finger', swiped.stir > 0.05, { stir: round(swiped.stir) });
  await page.context().close();
}

/* ------------------------------------------------------------- frame time */
for (const [width, height] of [[1440, 900], [390, 844]]) {
  const page = await open(browser, { width, height });
  await page.goto(site, { waitUntil: 'load' }); await ready(page); await page.waitForTimeout(800);
  const t = await page.evaluate(() => new Promise(done => {
    const out = [], span = document.querySelector('[data-avatar-run]').offsetHeight - innerHeight * 0.6; let first = 0, last = 0;
    requestAnimationFrame(function go(now) { first ||= now; if (last) out.push(now - last); last = now; const k = (now - first) / 4000; if (k >= 1) return done(out); scrollTo({ top: span * (0.5 - 0.5 * Math.cos(k * Math.PI * 4)), behavior: 'instant' }); requestAnimationFrame(go); });
  }));
  t.sort((a, b) => a - b);
  const f = { median: round(t[t.length >> 1], 1), p95: round(t[Math.floor(t.length * 0.95)], 1), worst: round(t[t.length - 1], 1), frames: t.length };
  report.frames[width + 'x' + height] = f;
  check(width + 'x' + height + ' frame time while scrubbing', f.median < 20 && f.p95 < 34, f);
  await page.context().close();
}

/* ---------------------------------------------- reduced motion, fallbacks */
{
  const page = await open(browser, { width: 1440, height: 900, reducedMotion: 'reduce' });
  await page.goto(site, { waitUntil: 'load' }); await ready(page); await page.waitForTimeout(2500);
  const b = await boxes(page), p = await probe(page); await page.waitForTimeout(700); const q = await probe(page);
  await page.screenshot({ path: path.join(shots, 'reduced-motion.png') });
  check('reduced motion: complete, still, not held', p.build === 1 && p.leave === 0 && p.frames === q.frames && Math.abs(b.run.h - b.hero.h) < 1, { frames: q.frames - p.frames, pin: b.run.h - b.hero.h });
  await page.mouse.click(b.stage.l + b.stage.w / 2, b.stage.t + b.stage.h / 2); await page.waitForTimeout(900);
  check('reduced motion: he still answers a click', (await probe(page)).playing !== null);
  check('reduced motion: no console errors', !page.problems.length, page.problems.join(' | '));
  await page.context().close();
}
const posterState = page => page.evaluate(() => { const i = document.querySelector('.avatar-still'), r = i.getBoundingClientRect(), c = getComputedStyle(i), run = document.querySelector('[data-avatar-run]'); return { shown: c.display !== 'none' && c.opacity === '1' && c.visibility === 'visible' && i.complete && i.naturalWidth > 0 && r.height > 300, file: i.currentSrc.split('/').pop(), canvas: document.querySelectorAll('.avatar-canvas').length, pin: Math.round(run.offsetHeight - run.querySelector('.masthead').offsetHeight), focusable: document.querySelector('[data-avatar-stage]').hasAttribute('tabindex') }; });
const posterIs = (s, file) => s.shown && s.canvas === 0 && s.pin === 0 && !s.focusable && s.file === file;
{
  const plain = await launch(['--disable-gpu', '--disable-3d-apis', '--disable-software-rasterizer']);
  for (const [width, height, file] of [[1440, 900, 'poster.webp'], [390, 844, 'poster-phone.webp']]) {
    const page = await open(plain, { width, height });
    await page.goto(site, { waitUntil: 'load' }); await page.waitForTimeout(1500);
    if (width < 761) { await scroll(page, 480); await page.waitForTimeout(700); }
    const s = await posterState(page);
    await page.screenshot({ path: path.join(shots, `no-webgl-${width}.png`) });
    check(width + 'px without WebGL: the poster', posterIs(s, file), s);
    await page.context().close();
  }
  await plain.close();
}
{
  const page = await open(browser, { width: 1440, height: 900 }, p => p.route('**/alex-points.glb*', r => r.abort()));
  await page.goto(site, { waitUntil: 'load' });
  await scroll(page, 1500); const y = await page.evaluate(() => document.querySelector('#about').getBoundingClientRect().top);
  await page.waitForFunction(() => !document.documentElement.classList.contains('avatar-scrub'), null, { timeout: 20000 }); await page.waitForTimeout(300);
  const y2 = await page.evaluate(() => document.querySelector('#about').getBoundingClientRect().top);
  await scroll(page, 0); await page.waitForTimeout(900);
  const s = await posterState(page);
  check('model fails to load: the poster, and the reader keeps their place', posterIs(s, 'poster.webp') && Math.abs(y - y2) < 2, { ...s, moved: round(y2 - y, 1) });
  await page.context().close();
}
{
  const page = await open(browser, { width: 1440, height: 900, javaScriptEnabled: false });
  await page.goto(site, { waitUntil: 'load' }); await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(shots, 'no-script.png') });
  const img = page.locator('.avatar-still');
  check('without script: the poster', await img.isVisible());
  await page.context().close();
}

/* -------------------------------------------------------------- neighbours */
{
  const page = await open(browser, { width: 1440, height: 900 });
  await page.goto(new URL('thinking-in-measures.html', site).href, { waitUntil: 'load' }); await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(shots, 'thinking-in-measures.png') });
  check('thinking-in-measures.html is untouched', await page.evaluate(() => getComputedStyle(document.querySelector('.masthead')).position !== 'sticky' && !document.querySelector('.avatar-canvas')) && !page.problems.length, page.problems.join(' | '));
  await page.goto(new URL('index.html#about', site).href, { waitUntil: 'load' }); await ready(page); await page.waitForTimeout(1500);
  const l = await page.evaluate(() => [document.querySelector('#about').getBoundingClientRect().top, parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)]);
  check('arriving from another page at index.html#about lands', Math.abs(l[0] - l[1]) <= 3, l.map(v => round(v, 0)));
  await page.context().close();
}

await browser.close();
report.failed = failed;
fs.writeFileSync(path.join(here, 'report.json'), JSON.stringify(report, null, 1));
console.log(failed ? failed + ' failed' : 'all ' + report.checks.length + ' checks passed');
process.exit(failed ? 1 : 0);
