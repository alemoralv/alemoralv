// Screenshots of the hero at chosen scroll positions, for judging framing and light by eye.
//   node blender/avatar/verification/look.mjs [outdir] [width] [height] [y,y,y]
import path from 'node:path';
import fs from 'node:fs';
import { launch, ready, site, here } from './browser.mjs';

const out = path.resolve(process.argv[2] || path.join(here, 'look'));
const width = +process.argv[3] || 1440, height = +process.argv[4] || 900;
const stops = (process.argv[5] || '0,300,600,700').split(',').map(Number);
fs.mkdirSync(out, { recursive: true });

const browser = await launch();
const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
page.on('console', m => { if (m.type() === 'error') console.log('console error:', m.text()); });
await page.goto(site, { waitUntil: 'load' });
await ready(page);
for (const y of stops) {
  await page.evaluate(y => window.scrollTo(0, y), y);
  await page.waitForTimeout(1600);
  const file = path.join(out, `${width}-${y}.png`);
  await page.screenshot({ path: file });
  const box = await page.evaluate(() => { const r = document.querySelector('[data-avatar-stage]').getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; });
  if (box.width > 0 && box.y + box.height > 0 && box.y < innerHeightOf(height))
    await page.screenshot({ path: path.join(out, `${width}-${y}-stage.png`), clip: { x: Math.max(0, box.x), y: Math.max(0, box.y), width: box.width, height: Math.min(box.height, height - Math.max(0, box.y)) } }).catch(() => {});
  console.log(file);
}
await browser.close();
function innerHeightOf(h) { return h; }
