/* Captures the stills of the hero portrait from the page itself. Run it again
   whenever assets/avatar/alex-points.glb or avatar-scene.js changes:

     node blender/avatar/verification/make_poster.mjs

   Needs a static server for the repo root (SITE, default http://127.0.0.1:4520/).
   Writes the finished figure to assets/avatar/, at twice the size of the canvas
   he stands on, so that the still and the live figure fall on the same place:
     poster.webp        measured at 1440 x 900
     poster-phone.webp  measured at 390 x 844
   They stand in when there is no WebGL, no script, or the model does not load.
   If the sizes printed here change, change them in index.html as well.        */
import fs from 'node:fs/promises';
import path from 'node:path';
import { launch, ready, repo, site } from './browser.mjs';

const stills = [
  { file: 'poster.webp', screen: { width: 1440, height: 900 }, scroll: 0 },
  { file: 'poster-phone.webp', screen: { width: 390, height: 844 }, scroll: 300 },
];
const browser = await launch();
try {
  for (const s of stills) {
    const page = await (await browser.newContext({ viewport: s.screen })).newPage();
    await page.goto(site, { waitUntil: 'load' });
    await page.evaluate(y => scrollTo({ top: y, behavior: 'instant' }), s.scroll);
    await ready(page);
    const { url, size } = await page.evaluate(async () => {
      const { portrait } = document.querySelector('[data-avatar-stage]'), { clientWidth: w, clientHeight: h } = portrait.canvas;
      const image = new Image(); image.src = portrait.still(1, 1, w * 2, h * 2, { wide: w }); await image.decode();
      const out = Object.assign(document.createElement('canvas'), { width: w * 2, height: h * 2 }), pen = out.getContext('2d');
      pen.drawImage(image, 0, 0);
      // WebP keeps transparency without loss, which is most of the file: nine steps of it look the same.
      const pixels = pen.getImageData(0, 0, out.width, out.height), d = pixels.data;
      for (let i = 3; i < d.length; i += 4) d[i] = Math.round(d[i] / 32) * 32;
      pen.putImageData(pixels, 0, 0);
      return { url: out.toDataURL('image/webp', 0.6), size: [out.width, out.height] };
    });
    const data = Buffer.from(url.split(',')[1], 'base64');
    await fs.writeFile(path.join(repo, 'assets/avatar', s.file), data);
    console.log(s.file, size.join('x'), Math.round(data.length / 1024) + ' KB');
    await page.context().close();
  }
} finally { await browser.close(); }
