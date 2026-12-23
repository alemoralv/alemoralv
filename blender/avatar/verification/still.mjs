// Stills of chosen states straight from the live scene, for judging the figure by eye.
//   node blender/avatar/verification/still.mjs <outdir> [build,yaw;build,yaw...] [w] [h]
import path from 'node:path';
import fs from 'node:fs';
import { launch, ready, site } from './browser.mjs';

const out = path.resolve(process.argv[2]);
const states = (process.argv[3] || '1,0').split(';').map(s => s.split(',').map(Number));
const w = +process.argv[4] || 900, h = +process.argv[5] || 1500;
fs.mkdirSync(out, { recursive: true });
const browser = await launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
page.on('console', m => { if (m.type() === 'error') console.log('console error:', m.text()); });
await page.goto(site, { waitUntil: 'load' });
await ready(page);
for (const [b, yaw = 0] of states) {
  const url = await page.evaluate(([b, yaw, w, h]) => document.querySelector('[data-avatar-stage]').portrait.still(b, w, h, { wide: w / 2, yaw }), [b, yaw, w, h]);
  const file = path.join(out, `still-b${b}-y${yaw}.png`);
  fs.writeFileSync(file, Buffer.from(url.split(',')[1], 'base64'));
  console.log(file);
}
await browser.close();
