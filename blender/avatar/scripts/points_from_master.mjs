/* Turns the detailed avatar into the stippled one the site draws.

     GLTF_TRANSFORM=<folder with @gltf-transform installed> \
       node blender/avatar/scripts/points_from_master.mjs <master.glb> <out.glb> [--seed 7] [--report out.json] [--light cache.bin]

   --light keeps the slow part, the ray casting, for the next run on the same master.
   No Blender, no hand edits: every threshold is measured on the model it is given.
   Same master, same seed, same file.

   How it works
   1. Light. Every vertex gathers soft daylight over its hemisphere by ray casting
      against the whole figure, so the jaw shades the neck and the brow the eyes.
   2. Tone. Light x base colour, with the small features of the face sharpened, is
      turned into one number per surface point: how much ink belongs there. Hair is
      a dark mass with streaks of light along the way it is combed, which is read
      off the ribbons it is made of; parts of it inside the skull are left out.
   3. Points. Darts are thrown at the surface with a radius that shrinks step by
      step. A dart that lands is kept with the radius it landed at, its "spacing".
      Taking every point down to some spacing is therefore always an even stipple
      of that spacing, and the page can choose, per point and per frame, how fine
      to go: finer where it is dark, at the outline, and as the camera comes in.
   4. A small closed skin of the figure goes along. It hides the points that are
      behind him and lays a little of the page's paper under the ones in front.

   In the file: node "Points" (POINTS; POSITION, _NORMAL, _DATA, _BONES, _WEIGHTS), node
   "Proxy" (a skinned mesh), the skeleton and the clips. Points are ordered from
   coarse to fine, so a prefix is a thinner version of the same drawing.
     _DATA  = ink 0..31, spacing (log scale, see extras), kind, spacing of full ink there (same scale)
     _BONES, _WEIGHTS = four joints and their shares, in 63rds; _NORMAL in 12ths
     kind   = 0 skin and cloth, 1 hair, 2 glasses, 3 floor shadow */
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import os from 'node:os';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

/* Daylight at a vertex: shared by the main thread and its helpers. */
const KEY = [-0.52, 0.60, 0.61];               // the window: high on his right, the page's left
const sky = (x, y, z) => 0.22 + 0.56 * (0.5 + 0.5 * y) ** 1.4 + 0.16 * Math.max(0, z) + 2.5 * Math.max(0, x * KEY[0] + y * KEY[1] + z * KEY[2]) ** 5;
if (!isMainThread) {
  // A cosine fan over the hemisphere of a surface; for hair, which has no surface, the whole sphere.
  const w = workerData, fans = new Map(), fan = n => Array.from({ length: Math.abs(n) }, (_, i) => { const u = (i + 0.5) / Math.abs(n), a = i * 2.399963229728653, z = n < 0 ? 1 - 2 * u : Math.sqrt(1 - u), r = Math.sqrt(1 - z * z); return [r * Math.cos(a), r * Math.sin(a), z]; });
  for (;;) {
    const from = Atomics.add(w.next, 0, 256); if (from >= w.count) break;
    for (let i = from; i < Math.min(w.count, from + 256); i++) {
      const o = i * 7, n = w.spots[o + 6]; if (!fans.has(n)) fans.set(n, fan(n));
      const [e, open, x, y, z] = daylight(w, w.spots[o], w.spots[o + 1], w.spots[o + 2], w.spots[o + 3], w.spots[o + 4], w.spots[o + 5], fans.get(n), (i * 0.754877666) % 1 * 6.2831853);
      w.light[i] = e; w.open[i] = open; w.bent.set([x, y, z], i * 3);
    }
  }
  parentPort.postMessage('done');
  process.exit(0);
}

const args = process.argv.slice(2), flag = (n, d) => { const i = args.indexOf('--' + n); return i < 0 ? d : args.splice(i, 2)[1]; };
const seed = +flag('seed', 7), reportPath = flag('report', ''), lightPath = flag('light', '');
const [input, output] = args.map(a => path.resolve(a));
if (!input || !output || !process.env.GLTF_TRANSFORM) { console.error('usage: GLTF_TRANSFORM=<dir> node points_from_master.mjs <master.glb> <out.glb> [--seed n]'); process.exit(2); }
const from = createRequire(path.join(process.env.GLTF_TRANSFORM, 'package.json'));
const load = async name => import(pathToFileURL(from.resolve(name)).href);
const { NodeIO } = await load('@gltf-transform/core');
const { ALL_EXTENSIONS, EXTMeshoptCompression, KHRMeshQuantization } = await load('@gltf-transform/extensions');
const { prune, resample } = await load('@gltf-transform/functions');
const { MeshoptEncoder, MeshoptDecoder, MeshoptSimplifier } = await load('meshoptimizer');
const sharp = from('sharp');
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready, MeshoptSimplifier.ready]);

/* The knobs that are taste. Lengths in metres. */
const FINE = { eyes: 0.00070, head: 0.00105, hair: 0.00125, chest: 0.00138, body: 0.0034 };   // spacing of full ink
const COARSE = 0.045, STEP = 0.95;
const SPREAD = 9;                 // darts thrown for every one that will land
const RAYS = 256, REACH = 0.7;
const SPACING = { lo: 0.0006, hi: 0.06 };

let state = (seed * 2654435761) >>> 0;
const rnd = () => { state = (state + 0x6D2B79F5) | 0; let t = Math.imul(state ^ (state >>> 15), 1 | state); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;
const clock = (t => label => { const n = Date.now(); console.log(label.padEnd(44), ((n - t) / 1000).toFixed(1) + ' s'); t = n; })(Date.now());

/* Vertices that differ only in texture or normal, as one. */
function weld(p) { const key = new Map(), same = new Uint32Array(p.n); for (let i = 0; i < p.n; i++) { const k = [0, 1, 2].map(a => Math.round(p.pos[i * 3 + a] * 2e4)).join(); if (!key.has(k)) key.set(k, key.size); same[i] = key.get(k); } return same; }

/* --------------------------------------------------------------- the model */
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(input), root = doc.getRoot();
const skin = root.listSkins()[0], joints = skin.listJoints(), jointNames = joints.map(j => j.getName());
if (joints.length > 60) throw Error('Too many joints for the page: ' + joints.length);
const J = name => jointNames.indexOf(name);

const pictures = new Map();
async function picture(texture, scale = 1) {
  if (!texture) return null;
  if (!pictures.has(texture)) {
    const { data, info } = await sharp(Buffer.from(texture.getImage())).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    pictures.set(texture, { data, w: info.width, h: info.height });
  }
  return pictures.get(texture);
}
const toLinear = new Float32Array(256).map((_, i) => { const c = i / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
function texel(pic, u, v, channel) {           // bilinear, repeating
  const x = (u - Math.floor(u)) * pic.w - 0.5, y = (v - Math.floor(v)) * pic.h - 0.5, x0 = Math.floor(x), y0 = Math.floor(y), fx = x - x0, fy = y - y0;
  const at = (i, j) => pic.data[(((j + pic.h) % pic.h) * pic.w + ((i + pic.w) % pic.w)) * 4 + channel];
  return (at(x0, y0) * (1 - fx) + at(x0 + 1, y0) * fx) * (1 - fy) + (at(x0, y0 + 1) * (1 - fx) + at(x0 + 1, y0 + 1) * fx) * fy;
}

const parts = [];
for (const node of root.listNodes()) {
  const mesh = node.getMesh(); if (!mesh) continue;
  for (const p of mesh.listPrimitives()) {
    if (p.getMode() !== 4) continue;
    const m = p.getMaterial(), get = s => p.getAttribute(s), n = get('POSITION').getCount();
    const read = (s, size) => { const a = get(s); if (!a) return null; const out = new Float32Array(n * size), e = []; for (let i = 0; i < n; i++) { a.getElement(i, e); for (let k = 0; k < size; k++) out[i * size + k] = e[k] ?? 0; } return out; };
    const index = p.getIndices() ? Uint32Array.from(p.getIndices().getArray()) : Uint32Array.from({ length: n }, (_, i) => i);
    const name = (m?.getName() || '') + ' ' + node.getName(), mode = m?.getAlphaMode() || 'OPAQUE';
    const lens = mode === 'BLEND' && (m.getAlpha() < 0.6 || /lens|glass/i.test(m.getName()));
    const glasses = !lens && /glass|frame|acetate|temple/i.test(name);
    const hair = !lens && !glasses && (mode !== 'OPAQUE' || /hair|brow|beard|lash|strand|stubble|moustache/i.test(m?.getName() || ''));
    const uvSet = 'TEXCOORD_' + (m?.getBaseColorTextureInfo()?.getTexCoord() ?? 0);
    parts.push({ name: m?.getName() || node.getName(), n, index, lens, glasses, hair, cut: mode !== 'OPAQUE' ? (mode === 'MASK' ? m.getAlphaCutoff() : 0.4) : 0,
      tint: read('COLOR_0', 3), pos: read('POSITION', 3), nor: read('NORMAL', 3), uv: read(uvSet, 2), joint: read('JOINTS_0', 4), weight: read('WEIGHTS_0', 4),
      base: m ? m.getBaseColorFactor() : [1, 1, 1, 1], colour: await picture(m?.getBaseColorTexture()), bump: await picture(m?.getNormalTexture()), bumpScale: m?.getNormalScale() ?? 1 });
  }
}
const solid = parts.filter(p => !p.lens);
let floor = Infinity, crown = -Infinity;
for (const p of solid) for (let i = 1; i < p.pos.length; i += 3) { floor = Math.min(floor, p.pos[i]); crown = Math.max(crown, p.pos[i]); }
const tall = crown - floor;
// Which bone holds a vertex most, and the head's own box, measured on skin alone.
const headBones = new Set(['Head', 'head_end', 'headfront'].map(J)), head = { min: [9, 9, 9], max: [-9, -9, -9] };
const headness = (p, i) => { let w = 0; for (let k = 0; k < 4; k++) if (headBones.has(p.joint[i * 4 + k])) w += p.weight[i * 4 + k]; return w; };
for (const p of solid) if (!p.hair && !p.glasses) for (let i = 0; i < p.n; i++) if (headness(p, i) > 0.8) for (let k = 0; k < 3; k++) { head.min[k] = Math.min(head.min[k], p.pos[i * 3 + k]); head.max[k] = Math.max(head.max[k], p.pos[i * 3 + k]); }
const centre = [(head.min[0] + head.max[0]) / 2, lerp(head.min[1], crown, 0.56), lerp(head.min[2], head.max[2], 0.42)];
/* Brows, lashes and beard share a material with the hair of his head but not its
   rules: they lie on the skin, and keep their own colour. */
const browLine = eyesTop();
function eyesTop() { let y = -9; for (const p of parts) if (p.lens || p.glasses) for (let i = 1; i < p.pos.length; i += 3) y = Math.max(y, p.pos[i]); return (y > 0 ? y : lerp(head.min[1], crown, 0.62)) + 0.016; }
const onFace = o => o.y < browLine && o.z > centre[2] + 0.018;
console.log(parts.map(p => `${p.name}${p.lens ? ' (lens, skipped)' : p.hair ? ' (hair)' : p.glasses ? ' (glasses)' : ''}: ${p.index.length / 3} tris`).join('\n'));
clock('read');

/* ------------------------------------------------- what the rays can meet */
const triCount = solid.reduce((s, p) => s + p.index.length / 3, 0);
const T = new Float32Array(triCount * 9), owner = new Uint8Array(triCount), local = new Uint32Array(triCount);
{ let t = 0; solid.forEach((p, o) => { for (let i = 0; i < p.index.length; i += 3, t++) { owner[t] = o; local[t] = i; for (let c = 0; c < 3; c++) for (let k = 0; k < 3; k++) T[t * 9 + c * 3 + k] = p.pos[p.index[i + c] * 3 + k]; } }); }
const order = Uint32Array.from({ length: triCount }, (_, i) => i), nodes = [];
(function build(a, b) {
  const id = nodes.length, n = { min: [9, 9, 9], max: [-9, -9, -9], a, b, left: -1, right: -1 }; nodes.push(n);
  for (let i = a; i < b; i++) for (let c = 0; c < 9; c++) { const v = T[order[i] * 9 + c], k = c % 3; if (v < n.min[k]) n.min[k] = v; if (v > n.max[k]) n.max[k] = v; }
  if (b - a > 6) {
    const size = n.max.map((v, k) => v - n.min[k]), k = size.indexOf(Math.max(...size)), mid = (a + b) >> 1;
    const mids = order.slice(a, b).sort((x, y) => (T[x * 9 + k] + T[x * 9 + 3 + k] + T[x * 9 + 6 + k]) - (T[y * 9 + k] + T[y * 9 + 3 + k] + T[y * 9 + 6 + k])); order.set(mids, a);
    n.left = build(a, mid); n.right = build(mid, b);
  }
  return id;
})(0, triCount);
const NB = new Float32Array(nodes.length * 6), NI = new Int32Array(nodes.length * 4);
nodes.forEach((n, i) => { NB.set([...n.min, ...n.max], i * 6); NI.set([n.left, n.right, n.a, n.b], i * 4); });
clock(`tree over ${triCount} triangles`);

/* A broad sky, a window high on his right (the page's left) and some return from
   the front. Fixed to him, as shading in a drawing is. */
const shared = (Type, n) => new Type(new SharedArrayBuffer(n * Type.BYTES_PER_ELEMENT)), share = a => { const o = shared(a.constructor, a.length); o.set(a); return o; };
{
  const total = solid.reduce((s, p) => s + p.n, 0), spots = shared(Float32Array, total * 7); let at = 0;
  for (const p of solid) {
    p.out = new Float32Array(p.n * 3); p.first = at;
    for (let i = 0; i < p.n; i++, at++) {
      let x = p.nor[i * 3], y = p.nor[i * 3 + 1], z = p.nor[i * 3 + 2];
      if (p.hair) { x = p.pos[i * 3] - centre[0]; y = (p.pos[i * 3 + 1] - centre[1]) * 0.85; z = p.pos[i * 3 + 2] - centre[2]; }   // cards point anywhere; hair as a mass faces away from the head
      const l = Math.hypot(x, y, z) || 1, lift = p.hair ? 0.004 : 0.0006; x /= l; y /= l; z /= l; p.out.set([x, y, z], i * 3);
      spots.set([p.pos[i * 3] + x * lift, p.pos[i * 3 + 1] + y * lift, p.pos[i * 3 + 2] + z * lift, x, y, z, p.hair && !onFace({ y: p.pos[i * 3 + 1], z: p.pos[i * 3 + 2] }) ? -RAYS / 2 : !p.hair && headness(p, i) > 0.3 ? RAYS : RAYS / 2], at * 7);
    }
  }
  // The outline of each cut-out card, one texel per ray, is all the tracer needs of the textures.
  const cards = solid.map(p => { if (p.glasses) return 0; if (!p.cut || !p.colour) return null; const { data, w, h } = p.colour, mask = shared(Uint8Array, w * h); for (let i = 0; i < w * h; i++) mask[i] = data[i * 4 + 3] >= p.cut * 255 ? 1 : 0; return { mask, w, h, uv: share(p.uv), index: share(p.index) }; });
  const world = { T: share(T), order: share(order), NB: share(NB), NI: share(NI), owner: share(owner), local: share(local), cards, spots, count: total, reach: REACH, next: shared(Int32Array, 1), light: shared(Float32Array, total), bent: shared(Float32Array, total * 3), open: shared(Float32Array, total) };
  const mark = crypto.createHash('sha1').update(fs.readFileSync(input)).update(sky.toString() + KEY + RAYS + REACH).digest(), kept = lightPath && fs.existsSync(lightPath) && fs.readFileSync(lightPath);
  if (kept && kept.subarray(0, 20).equals(mark)) { const f = new Float32Array(kept.buffer.slice(kept.byteOffset + 20, kept.byteOffset + kept.length)); world.light.set(f.subarray(0, total)); world.open.set(f.subarray(total, 2 * total)); world.bent.set(f.subarray(2 * total)); }
  else {
    await Promise.all(Array.from({ length: Math.max(1, Math.min(8, os.cpus().length - 1)) }, () => new Promise((done, fail) => { const w = new Worker(fileURLToPath(import.meta.url), { workerData: world }); w.on('error', fail); w.on('exit', code => code ? fail(Error('helper ' + code)) : done()); })));
    if (lightPath) fs.writeFileSync(lightPath, Buffer.concat([mark, ...[world.light, world.open, world.bent].map(a => Buffer.from(Float32Array.from(a).buffer))]));
  }
  for (const p of solid) { p.light = world.light.slice(p.first, p.first + p.n); p.open = world.open.slice(p.first, p.first + p.n);
    // The way out of the hair, for a lock, is the way it faces.
    if (p.hair) for (let i = 0; i < p.n; i++) if (spots[(p.first + i) * 7 + 6] < 0) {
      const o = (p.first + i) * 3, v = [0, 1, 2].map(k => world.bent[o + k] * 2.4 + p.out[i * 3 + k] * 0.35), l = Math.hypot(...v) || 1; p.out.set(v.map(x => x / l), i * 3);
      p.open[i] = Math.min(1, p.open[i] * 1.8);
    }
  }
}
/* On the clothes the vertices stand a centimetre apart: an even shadow needs its light spread. */
for (const p of solid) if (!p.hair && !p.glasses) {
  const same = weld(p), n = Math.max(...same) + 1, body = new Float32Array(n), v = new Float32Array(n), c = new Float32Array(n);
  for (let i = 0; i < p.n; i++) { v[same[i]] += p.light[i]; c[same[i]]++; body[same[i]] = 1 - headness(p, i); }
  for (let i = 0; i < n; i++) v[i] /= c[i] || 1;
  for (let round = 0; round < 14; round++) {
    const sum = new Float32Array(n), many = new Float32Array(n);
    for (let i = 0; i < p.index.length; i += 3) for (let k = 0; k < 3; k++) { const a = same[p.index[i + k]], b = same[p.index[i + (k + 1) % 3]]; sum[a] += v[b]; sum[b] += v[a]; many[a]++; many[b]++; }
    for (let i = 0; i < n; i++) if (many[i]) v[i] = lerp(v[i], sum[i] / many[i], 0.6 * body[i]);
  }
  for (let i = 0; i < p.n; i++) p.light[i] = v[same[i]];
}
clock('daylight on every vertex');

/* ------------------------------------------------------------------- tone */
const lum = (r, g, b) => 0.06 * r + 0.72 * g + 0.22 * b;                     // as old orthochromatic plates saw it: lips and moles come up dark
const bright = y => y <= 0.008856 ? y * 9.033 : 1.16 * Math.cbrt(y) - 0.16;    // CIE lightness, 0..1
const dark = l => l <= 0.08 ? l / 9.033 : ((l + 0.16) / 1.16) ** 3;            // and back
/* Lightness of a part's base colour as a picture, and the same blurred by about
   4 mm on the body, so that what differs from its surroundings can be pressed. */
async function tones(p) {
  if (!p.colour) { p.flat = bright(lum(p.base[0], p.base[1], p.base[2])); return; }
  const { data, w, h } = p.colour, L = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) L[i] = 255 * clamp(bright(lum(toLinear[data[i * 4]] * p.base[0], toLinear[data[i * 4 + 1]] * p.base[1], toLinear[data[i * 4 + 2]] * p.base[2])));
  let uvArea = 0, area = 0;
  for (let i = 0; i < p.index.length; i += 3) {
    const [a, b, c] = [p.index[i], p.index[i + 1], p.index[i + 2]], q = p.pos, t = p.uv;
    uvArea += Math.abs((t[b * 2] - t[a * 2]) * (t[c * 2 + 1] - t[a * 2 + 1]) - (t[c * 2] - t[a * 2]) * (t[b * 2 + 1] - t[a * 2 + 1])) / 2;
    area += cross(q, a, b, c)[3] / 2;
  }
  p.texelsPerMetre = Math.sqrt(uvArea * w * h / area);
  const blur = async mm => (await sharp(Buffer.from(L.buffer), { raw: { width: w, height: h, channels: 1 } }).blur(clamp(mm / 1000 * p.texelsPerMetre, 0.4, 60)).toColourspace('b-w').raw().toBuffer());
  const wrap = d => ({ data: d, w, h }), one = (pic, u, v) => { const x = clamp(Math.floor((u - Math.floor(u)) * w), 0, w - 1), y = clamp(Math.floor((v - Math.floor(v)) * h), 0, h - 1); return pic.data[y * w + x] / 255; };
  const fine = wrap(await blur(0.35)), wide = wrap(await blur(4.5));
  p.L = (u, v) => [one(fine, u, v), one(wide, u, v)];
}
function cross(q, a, b, c) {
  const ax = q[b * 3] - q[a * 3], ay = q[b * 3 + 1] - q[a * 3 + 1], az = q[b * 3 + 2] - q[a * 3 + 2], bx = q[c * 3] - q[a * 3], by = q[c * 3 + 1] - q[a * 3 + 1], bz = q[c * 3 + 2] - q[a * 3 + 2];
  const x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx; return [x, y, z, Math.hypot(x, y, z)];
}
for (const p of solid) await tones(p);

/* Tangent frames, for the relief in the normal maps. */
for (const p of solid) if (p.bump) {
  p.tan = new Float32Array(p.index.length);
  for (let i = 0; i < p.index.length; i += 3) {
    const [a, b, c] = [p.index[i], p.index[i + 1], p.index[i + 2]], q = p.pos, t = p.uv, du1 = t[b * 2] - t[a * 2], dv1 = t[b * 2 + 1] - t[a * 2 + 1], du2 = t[c * 2] - t[a * 2], dv2 = t[c * 2 + 1] - t[a * 2 + 1], f = 1 / ((du1 * dv2 - du2 * dv1) || 1e-12);
    const v = [0, 1, 2].map(k => f * (dv2 * (q[b * 3 + k] - q[a * 3 + k]) - dv1 * (q[c * 3 + k] - q[a * 3 + k]))), l = Math.hypot(...v) || 1; p.tan.set(v.map(x => x / l), i);
  }
}

/* One spot on the surface: position, facing, and everything the tone needs. */
const spot = { x: 0, y: 0, z: 0, nx: 0, ny: 0, nz: 0, L: 0, wide: 0, light: 0, open: 0, relief: 0, alpha: 1 };
function look(p, i, wa, wb, wc) {
  const a = p.index[i], b = p.index[i + 1], c = p.index[i + 2], mix = (arr, k, s) => arr[a * s + k] * wa + arr[b * s + k] * wb + arr[c * s + k] * wc, o = spot;
  o.x = mix(p.pos, 0, 3); o.y = mix(p.pos, 1, 3); o.z = mix(p.pos, 2, 3);
  let x = mix(p.out, 0, 3), y = mix(p.out, 1, 3), z = mix(p.out, 2, 3), l = Math.hypot(x, y, z) || 1; x /= l; y /= l; z /= l; o.nx = x; o.ny = y; o.nz = z;
  o.light = mix(p.light, 0, 1); o.open = mix(p.open, 0, 1); o.relief = 0; o.alpha = 1;
  if (p.uv && p.colour) {
    const u = mix(p.uv, 0, 2), v = mix(p.uv, 1, 2);
    if (p.cut) o.alpha = texel(p.colour, u, v, 3) / 255;
    [o.L, o.wide] = p.L(u, v);
    if (p.bump) {                              // how the relief turns the surface towards or away from the window
      const tx = p.tan[i], ty = p.tan[i + 1], tz = p.tan[i + 2], bx = y * tz - z * ty, by = z * tx - x * tz, bz = x * ty - y * tx, mx = (texel(p.bump, u, v, 0) / 127.5 - 1) * p.bumpScale, my = (texel(p.bump, u, v, 1) / 127.5 - 1) * p.bumpScale;
      o.relief = clamp((tx * mx - bx * my) * KEY[0] + (ty * mx - by * my) * KEY[1] + (tz * mx - bz * my) * KEY[2], -0.6, 0.6);
    }
  } else o.L = o.wide = p.flat;
  if (p.tint) { const y = lum(mix(p.tint, 0, 3), mix(p.tint, 1, 3), mix(p.tint, 2, 3)); if (y < 0.995) { o.L = bright(dark(o.L) * y); o.wide = bright(dark(o.wide) * y); } }
  return o;
}

/* What counts as light and dark is read off the model: the paper-white of the
   drawing is well-lit skin on the face, whatever its actual complexion. */
const areaOf = p => { const out = new Float64Array(p.index.length / 3 + 1); for (let i = 0; i < p.index.length; i += 3) out[i / 3 + 1] = out[i / 3] + cross(p.pos, p.index[i], p.index[i + 1], p.index[i + 2])[3] / 2; return out; };
const pick = (cum, x) => { let a = 0, b = cum.length - 1; while (b - a > 1) { const m = (a + b) >> 1; cum[m] <= x ? a = m : b = m; } return a; };
for (const p of solid) p.cum = areaOf(p);
const quantile = (list, q) => { list.sort((a, b) => a - b); return list[Math.floor((list.length - 1) * q)]; };
function survey(p, keep, n = 30000) { const out = []; for (let k = 0; k < n; k++) { const t = pick(p.cum, rnd() * p.cum[p.cum.length - 1]) * 3, r1 = Math.sqrt(rnd()), r2 = rnd(), o = look(p, t, 1 - r1, r1 * (1 - r2), r1 * r2); if (o.alpha >= p.cut && keep(o, p, p.index[t])) out.push({ ...o }); } return out; }
const isFace = (o, p, i) => headness(p, i) > 0.8 && o.z > centre[2] + 0.02 && o.open > 0.35;
const face = solid.filter(p => !p.hair && !p.glasses).flatMap(p => survey(p, isFace));
const skinL = quantile(face.map(o => o.L), 0.80), skinE = quantile(face.map(o => o.light), 0.80);
for (const p of solid) if (p.hair) {          // how much its locks differ, in colour and in light
  const s = survey(p, o => o.open > 0.2 && !onFace(o), 16000); if (!s.length) { p.strand = p.glow = [0, 0.5, 1]; continue; }
  const of = f => { const v = s.map(f); return [quantile(v, 0.10), quantile(v, 0.5), quantile(v, 0.90)]; };
  p.strand = of(o => o.L - o.wide * 0.75); p.glow = of(o => o.light);
}
/* Behind each lens is an eye: the one place where the drawing needs a finer pen. */
const eyes = [];
for (const p of parts) if (p.lens) for (const left of [true, false]) {
  const b = [9, 9, -9, -9]; for (let i = 0; i < p.n; i++) if ((p.pos[i * 3] < centre[0]) === left) { b[0] = Math.min(b[0], p.pos[i * 3]); b[1] = Math.min(b[1], p.pos[i * 3 + 1]); b[2] = Math.max(b[2], p.pos[i * 3]); b[3] = Math.max(b[3], p.pos[i * 3 + 1]); }
  if (b[2] > b[0]) eyes.push([(b[0] + b[2]) / 2, lerp(b[1], b[3], 0.68), (b[2] - b[0]) / 2 * 1.22, (b[3] - b[1]) / 2 * 1.30]);
}
const eyeness = o => { let w = 0; if (o.z > centre[2]) for (const e of eyes) w = Math.max(w, 1 - smooth(0.80, 1.05, Math.hypot((o.x - e[0]) / e[2], (o.y - e[1]) / e[3]))); return w; };
clock(`tone: skin lightness ${skinL.toFixed(2)}, skin light ${skinE.toFixed(2)}`);

/* The way the hair is combed. Each lock is a ribbon whose texture runs from root
   to tip; many ribbons lie one over another, and light and dark drawn on each
   alone would cancel out. So their directions are gathered into one flow around
   the head, and streaks are drawn along it that every layer agrees on. */
const cellOf = (x, y, z, size) => Math.floor(x / size) * 73856093 ^ Math.floor(y / size) * 19349663 ^ Math.floor(z / size) * 83492791;
const scalp = new Map(), flow = new Map(), FLOW = 0.010;
for (const p of solid) if (!p.hair && !p.glasses) for (let i = 0; i < p.n; i++) if (headness(p, i) > 0.8) { const at = [p.pos[i * 3], p.pos[i * 3 + 1], p.pos[i * 3 + 2], p.nor[i * 3], p.nor[i * 3 + 1], p.nor[i * 3 + 2]], k = cellOf(at[0], at[1], at[2], 0.012); scalp.has(k) ? scalp.get(k).push(at) : scalp.set(k, [at]); }
function lift(x, y, z) {                       // how far above the skin, up to a centimetre or so; below it, less than nothing
  let best = 0.012, side = 1;
  for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (let k = -1; k < 2; k++) for (const q of scalp.get(cellOf(x + i * 0.012, y + j * 0.012, z + k * 0.012, 0.012)) || []) {
    const d = Math.hypot(x - q[0], y - q[1], z - q[2]); if (d < best) { best = d; side = (x - q[0]) * q[3] + (y - q[1]) * q[4] + (z - q[2]) * q[5] < -0.4 * d ? -1 : 1; }
  }
  return best * side;
}
/* A head of hair can have an inside: linings and roots that run through the
   skull. Whatever lies well under the hair's own surface is not drawn. */
const dome = new Map(), bearing = (x, y, z) => { const v = [x - centre[0], y - centre[1], z - centre[2]], l = Math.hypot(...v) || 1; return [...v.map(c => Math.round(c / l * 7)), l]; };
for (const p of solid) if (!p.glasses) for (let i = 0; i < p.n; i++) if (p.hair ? !onFace({ y: p.pos[i * 3 + 1], z: p.pos[i * 3 + 2] }) : headness(p, i) > 0.8) { const [a, b, c, l] = bearing(p.pos[i * 3], p.pos[i * 3 + 1], p.pos[i * 3 + 2]), k = a + ',' + b + ',' + c; dome.has(k) ? dome.get(k).push(l) : dome.set(k, [l]); }
for (const [k, v] of dome) dome.set(k, quantile(v, 0.8));
const buried = o => { const [a, b, c, l] = bearing(o.x, o.y, o.z); return l < (dome.get(a + ',' + b + ',' + c) ?? 0) - 0.018 || lift(o.x, o.y, o.z) < -0.002; };
for (const p of solid) if (p.hair && p.uv) for (let i = 0; i < p.index.length; i += 3) {
  const [a, b, c] = [p.index[i], p.index[i + 1], p.index[i + 2]], q = p.pos, t = p.uv; if (onFace({ y: q[a * 3 + 1], z: q[a * 3 + 2] })) continue;
  const du1 = t[b * 2] - t[a * 2], dv1 = t[b * 2 + 1] - t[a * 2 + 1], du2 = t[c * 2] - t[a * 2], dv2 = t[c * 2 + 1] - t[a * 2 + 1], f = Math.sign(du1 * dv2 - du2 * dv1); if (!f) continue;
  let d = [0, 1, 2].map(k => f * (du1 * (q[c * 3 + k] - q[a * 3 + k]) - du2 * (q[b * 3 + k] - q[a * 3 + k]))); const l = Math.hypot(...d); if (!(l > 1e-12)) continue; d = d.map(v => v / l);
  const m = [0, 1, 2].map(k => (q[a * 3 + k] + q[b * 3 + k] + q[c * 3 + k]) / 3), key = cellOf(...m, FLOW), w = p.cum[i / 3 + 1] - p.cum[i / 3], was = flow.get(key) || [0, 0, 0, 0, 0, 0];
  [d[0] * d[0], d[1] * d[1], d[2] * d[2], d[0] * d[1], d[0] * d[2], d[1] * d[2]].forEach((v, k) => { was[k] += v * w; }); flow.set(key, was);   // a direction without a sign
}
function along(x, y, z, d) {                   // the flow here, keeping to the heading d
  const s = [0, 0, 0, 0, 0, 0];
  for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (let k = -1; k < 2; k++) { const f = flow.get(cellOf(x + i * FLOW, y + j * FLOW, z + k * FLOW, FLOW)); if (f) for (let n = 0; n < 6; n++) s[n] += f[n]; }
  let [a, b, c] = d;
  for (let n = 0; n < 4; n++) { const e = [s[0] * a + s[3] * b + s[4] * c, s[3] * a + s[1] * b + s[5] * c, s[4] * a + s[5] * b + s[2] * c], l = Math.hypot(...e); if (l < 1e-14) return d; [a, b, c] = e.map(v => v / l); }
  return [a, b, c];
}
const speck = (i, j, k) => { let h = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(k, 2147483647 ^ 1274126177); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
function grain(x, y, z) {                      // smooth noise on a sphere around the head, the same for every layer
  const dx = x - centre[0], dy = y - centre[1], dz = z - centre[2], l = (Math.hypot(dx, dy, dz) || 1) / 0.115 * LOCK; x = dx / l; y = dy / l; z = dz / l;
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), e = v => v * v * (3 - 2 * v), u = e(x - i), v = e(y - j), w = e(z - k), at = (a, b, c) => speck(i + a, j + b, k + c);
  return lerp(lerp(lerp(at(0, 0, 0), at(1, 0, 0), u), lerp(at(0, 1, 0), at(1, 1, 0), u), v), lerp(lerp(at(0, 0, 1), at(1, 0, 1), u), lerp(at(0, 1, 1), at(1, 1, 1), u), v), w);
}
const LOCK = 0.0038, REACHES = 7, STRIDE = 0.005;   // width of a streak, and how far it runs each way
function streak(o) {
  let sum = grain(o.x, o.y, o.z), n = 1;
  for (const way of [1, -1]) {
    let q = [o.x, o.y, o.z], d = along(...q, [0.05 * way, 0.45 * way, -0.89 * way]);
    for (let i = 0; i < REACHES; i++) { q = q.map((v, k) => v + d[k] * STRIDE); sum += grain(...q); n++; d = along(...q, d); }
  }
  return sum / n;
}
for (const p of solid) if (p.hair) { const s = survey(p, o => o.open > 0.36 && !onFace(o), 9000).map(streak); p.comb = s.length ? [quantile(s, 0.08), quantile(s, 0.93)] : [0, 1]; }
clock(`hair: flow in ${flow.size} cells`);

/* Ink wanted at a spot, 0..1. */
function ink(p, o, headw) {
  const cloth = 1 - smooth(0.4, 0.8, headw); let e = clamp(lerp(o.light / skinE, 1, 0.42 * cloth), 0.52 * cloth, 1.25) * (1 + lerp(1.5, 0.9, headw) * o.relief);
  if (!p.hair && headw > 0.5 && o.y > browLine) e = Math.max(e, 0.80);      // the hair does not put his forehead in the dark
  if (p.glasses) return clamp(0.98 - 0.10 * smooth(0.7, 1.2, e));
  if (p.hair && !onFace(o)) {                  // dark as a mass, with streaks of light along the comb, and thin where it leaves the skin
    const lock = clamp((o.L - o.wide * 0.75 - p.strand[0]) / (p.strand[2] - p.strand[0] + 1e-4)), day = clamp((o.light - p.glow[0]) / (p.glow[2] - p.glow[0] + 1e-4), 0, 1.2);
    const lightness = smooth(0.40, 1, clamp((streak(o) - p.comb[0]) / (p.comb[1] - p.comb[0])) * 0.86 + lock * 0.14);
    return clamp((1 - lightness * (0.26 + 0.34 * day) - 0.08 * day) * lerp(0.5, 1, smooth(0.0005, 0.004, lift(o.x, o.y, o.z))), 0.12, 1);
  }
  // Light x colour as the eye sees it, small features of the face pressed harder than broad ones.
  const near = headw > 0.5 ? eyeness(o) : 0, L = clamp(o.L + (o.L - o.wide) * 0.6 * smooth(0.4, 0.8, headw)), d = 1 - L / skinL * clamp(e, 0.02, 1.15) ** lerp(0.42, 0.85 - 0.45 * near, headw);
  if (headw > 0.5) return clamp(0.015 + 1.02 * clamp((d - 0.02) / 0.82) ** 1.06) * (p.hair && o.y > browLine - 0.032 ? 0.86 : 1);   // brows a shade under the frames below them
  return clamp(0.03 + 0.80 * clamp((d - 0.02) / 0.92) ** 1.25, 0, 0.82);
}
/* Spacing of full ink at a height: finest on the head, easing off over the
   shoulders, coarse where the camera never comes close. */
const shoulder = head.min[1] - 0.10 * tall / 1.94;
const fine = (o, headw) => { const body = lerp(FINE.body, FINE.chest, smooth(shoulder - 0.24, shoulder - 0.02, o.y)); return lerp(lerp(body, FINE.head, smooth(0.3, 0.8, headw)), FINE.eyes, headw > 0.5 ? eyeness(o) : 0); };
const LIVE = 0.10;                             // headroom for the outline and for light that moves

/* ----------------------------------------------------------------- points */
// A collar may hang on the head bone too, but it is cloth: only skin is drawn as face.
const faceness = (p, v, o) => p.glasses || p.hair ? 1 : o.L < skinL * 0.75 && p.onBody ? 0 : headness(p, v);
for (const p of solid) { let w = 0; for (let i = 0; i < p.n; i++) w += headness(p, i); p.onBody = w / p.n < 0.4; }
function throwDarts() {
  // Estimate how many points each triangle can hold, and throw in proportion.
  const jobs = []; let hold = 0;
  for (const p of solid) for (let i = 0; i < p.index.length; i += 3) {
    const area = p.cum[i / 3 + 1] - p.cum[i / 3]; if (!(area > 0)) continue;
    const o = look(p, i, 1 / 3, 1 / 3, 1 / 3), hw = faceness(p, p.index[i], o), r = fine(o, hw), d = p.glasses || p.hair ? 1 : Math.min(1, ink(p, o, hw) + 0.3);
    hold += area * 0.7 * d / (r * r) * (p.hair ? 0.35 : 1); jobs.push([p, i, hold]);
  }
  const n = Math.round(hold * SPREAD), cum = Float64Array.from([0, ...jobs.map(j => j[2])]);
  const c = { x: new Float32Array(n), y: new Float32Array(n), z: new Float32Array(n), n: new Float32Array(n * 3), ink: new Float32Array(n), least: new Float32Array(n), fine: new Float32Array(n), m: new Float32Array(n * 3), kind: new Uint8Array(n), part: new Uint8Array(n), vert: new Uint32Array(n), tri: new Uint32Array(n), wa: new Float32Array(n), wb: new Float32Array(n) };
  let m = 0;
  for (let k = 0; k < n; k++) {
    const [p, i] = jobs[pick(cum, (k + rnd()) / n * hold)], r1 = Math.sqrt(rnd()), r2 = rnd(), wa = 1 - r1, wb = r1 * (1 - r2), wc = r1 * r2, o = look(p, i, wa, wb, wc);
    if (p.cut && o.alpha < p.cut) continue;
    if (o.open < (p.hair && !onFace(o) ? 0.36 : 0.02) || p.hair && !onFace(o) && buried(o)) continue;       // inside: never seen
    const v = p.index[i + (wa > wb ? (wa > wc ? 0 : 2) : (wb > wc ? 1 : 2))], hw = faceness(p, v, o), d = ink(p, o, hw);
    c.x[m] = o.x; c.y[m] = o.y; c.z[m] = o.z; c.n.set([o.nx, o.ny, o.nz], m * 3); c.ink[m] = d; c.kind[m] = p.hair ? 1 : p.glasses ? 2 : 0; c.part[m] = solid.indexOf(p); c.vert[m] = v; c.tri[m] = i; c.wa[m] = wa; c.wb[m] = wb;
    // Hair is many sheets, one over the other. Spacing is counted across the mass more
    // than through it, or the layers would add up to a solid black.
    if (p.hair && !onFace(o)) { const l = Math.hypot(o.x - centre[0], o.y - centre[1], o.z - centre[2]) || 1, k = (0.115 + (l - 0.115) * 0.62) / l; c.m.set([centre[0] + (o.x - centre[0]) * k, centre[1] + (o.y - centre[1]) * k, centre[2] + (o.z - centre[2]) * k + 4], m * 3); }
    else c.m.set([o.x, o.y, o.z], m * 3);
    c.fine[m] = p.hair && !onFace(o) ? FINE.hair : fine(o, p.hair || p.glasses ? 1 : hw);
    c.least[m] = c.fine[m] / Math.sqrt(clamp(d + LIVE, 0.02, 1)); m++;
  }
  return { c, m };
}
const { c, m } = throwDarts();
clock(`${m} darts`);
const shuffled = Uint32Array.from({ length: m }, (_, i) => i); for (let i = m - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)), t = shuffled[i]; shuffled[i] = shuffled[j]; shuffled[j] = t; }
const near = new Float32Array(m).fill(9), taken = [], space = [];
const HASH = 1 << 19, headOf = new Int32Array(HASH), next = new Int32Array(m);
let left = shuffled;
for (let r = COARSE; left.length && r > FINE.eyes * 0.94; r *= STEP) {
  const inv = 1 / r, cell = (x, y, z) => ((Math.imul(x, 73856093) ^ Math.imul(y, 19349663) ^ Math.imul(z, 83492791)) >>> 0) & (HASH - 1);
  headOf.fill(-1); const put = i => { const h = cell(Math.floor(c.m[i * 3] * inv), Math.floor(c.m[i * 3 + 1] * inv), Math.floor(c.m[i * 3 + 2] * inv)); next[i] = headOf[h]; headOf[h] = i; };
  taken.forEach(put);
  const keep = []; const rr = r * r;
  for (const i of left) {
    if (c.least[i] > r) continue;              // fine enough for the ink there: this dart is not needed
    if (near[i] < r) { keep.push(i); continue; }
    const M = c.m, a0 = M[i * 3], a1 = M[i * 3 + 1], a2 = M[i * 3 + 2], X = Math.floor(a0 * inv), Y = Math.floor(a1 * inv), Z = Math.floor(a2 * inv); let best = 81;
    for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (let d = -1; d < 2; d++) for (let j = headOf[cell(X + a, Y + b, Z + d)]; j >= 0; j = next[j]) { const q = (a0 - M[j * 3]) ** 2 + (a1 - M[j * 3 + 1]) ** 2 + (a2 - M[j * 3 + 2]) ** 2; if (q < best) best = q; }
    if (best < rr) { near[i] = Math.sqrt(best); keep.push(i); } else { taken.push(i); space.push(r); put(i); }
  }
  left = keep;
}
clock(`${taken.length} points`);

/* ------------------------------------------------ the shadow on the floor */
const points = [];
/* Up to four bones. Two are not enough: at the belly the hips and
   both legs pull, and dropping one of the legs tears the shirt open. */
function hold(p, verts, shares) {
  const sum = new Map(); verts.forEach((v, n) => { for (let k = 0; k < 4; k++) { const w = p.weight[v * 4 + k] * shares[n]; if (w > 0) sum.set(p.joint[v * 4 + k], (sum.get(p.joint[v * 4 + k]) || 0) + w); } });
  const best = [...sum].sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, 4), all = best.reduce((s, b) => s + b[1], 0) || 1, w = best.map(b => Math.round(b[1] / all * 63));
  w[0] += 63 - w.reduce((s, x) => s + x, 0);
  const on = best.map((b, k) => [b[0], w[k]]).filter(b => b[1] > 0); while (on.length < 4) on.push([on[0][0], 0]);
  return { j: on.map(b => b[0]), w: on.map(b => b[1]) };
}
const three3 = (p, t) => [p.index[t], p.index[t + 1], p.index[t + 2]];
taken.forEach((i, k) => points.push({ x: c.x[i], y: c.y[i], z: c.z[i], n: [c.n[i * 3], c.n[i * 3 + 1], c.n[i * 3 + 2]], ink: c.ink[i], r: space[k], fine: c.fine[i], kind: c.kind[i], b: hold(solid[c.part[i]], three3(solid[c.part[i]], c.tri[i]), [c.wa[i], c.wb[i], 1 - c.wa[i] - c.wb[i]]) }));
{
  const soles = points.filter(q => q.y < floor + 0.05), put = [];
  const spots = Array.from({ length: 1500 }, () => { const s = soles[Math.floor(rnd() * soles.length)], a = rnd() * 6.283, d = 0.012 + 0.13 * rnd() ** 1.7; return [s.x + Math.cos(a) * d, s.z + Math.sin(a) * d * 0.8, d, s.b.j[0]]; });
  for (let r = COARSE; r > 0.0045; r *= 0.93) for (const s of spots) { if (s.done) continue; if (put.every(q => (q[0] - s[0]) ** 2 + (q[1] - s[1]) ** 2 > r * r)) { s.done = true; put.push(s); points.push({ x: s[0], y: floor + 0.0005, z: s[1], n: [0, 1, 0], ink: clamp(0.62 * Math.exp(-s[2] / 0.05)), r, fine: FINE.body, kind: 3, b: { j: [s[3], s[3], s[3], s[3]], w: [63, 0, 0, 0] } }); } }
}

/* Coarse to fine; within one spacing along a space-filling curve, which is what
   makes the file small. */
const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const q of points) [q.x, q.y, q.z].forEach((v, k) => { lo[k] = Math.min(lo[k], v); hi[k] = Math.max(hi[k], v); });
const size = Math.max(...hi.map((v, k) => v - lo[k]));
const spread = v => { let x = v & 1023; x = (x | x << 16) & 0x30000ff; x = (x | x << 8) & 0x300f00f; x = (x | x << 4) & 0x30c30c3; return (x | x << 2) & 0x9249249; };
for (const q of points) q.code = spread((q.x - lo[0]) / size * 1023) | spread((q.y - lo[1]) / size * 1023) << 1 | spread((q.z - lo[2]) / size * 1023) << 2;
const levelOf = r => clamp(Math.round(255 * Math.log(r / SPACING.lo) / Math.log(SPACING.hi / SPACING.lo)), 0, 255);
// Where the pen is finer than on the rest of the head, a point counts as that much coarser.
for (const q of points) q.rank = levelOf(q.r) + Math.max(0, levelOf(FINE.head) - levelOf(q.fine));
points.sort((a, b) => b.rank - a.rank || a.code - b.code);
const N = points.length, pos = new Uint16Array(N * 4), nor = new Int8Array(N * 4), data = new Uint8Array(N * 4), bones = new Uint8Array(N * 4), weights = new Uint8Array(N * 4);
points.forEach((q, i) => {
  pos.set([q.x, q.y, q.z].map((v, k) => Math.round((v - lo[k]) / size * 8191)), i * 4);
  nor.set(q.n.map(v => Math.round(clamp(v, -1, 1) * 12)), i * 4);
  const l = levelOf(q.r); data.set([Math.round(clamp(q.ink) * 31), l, q.kind, levelOf(q.fine)], i * 4); bones.set(q.b.j, i * 4); weights.set(q.b.w, i * 4);
});

/* -------------------------------------------------------------- the proxy */
const px = [], pj = [], pw = [], pi = [];
for (const p of solid) {
  if (p.hair || p.glasses) continue;
  // Join vertices that only differ in texture or normal, or the skin would open along its seams.
  const same = weld(p), verts = [], sum = [];
  for (let i = 0; i < p.n; i++) { const id = same[i]; if (id === verts.length) { verts.push(i); sum.push([0, 0, 0]); } for (let a = 0; a < 3; a++) sum[id][a] += p.nor[i * 3 + a]; }
  const flat = Float32Array.from(verts.flatMap((v, id) => { const l = Math.hypot(...sum[id]) || 1; return [0, 1, 2].map(a => p.pos[v * 3 + a] - sum[id][a] / l * 0.0022); }));
  const idx = p.index.map(i => same[i]), onHead = verts.reduce((s, v) => s + headness(p, v), 0) / verts.length > 0.4;
  const [simple] = MeshoptSimplifier.simplify(idx, flat, 3, (onHead ? 5200 : 6500) * 3, onHead ? 0.004 : 0.004, []);
  const used = new Map();
  for (const i of simple) { if (!used.has(i)) { used.set(i, px.length / 3); px.push(flat[i * 3], flat[i * 3 + 1], flat[i * 3 + 2]); const t = hold(p, [verts[i]], [1]); pj.push(...t.j); pw.push(...t.w.map(x => x * 4 + (x ? 3 * x / 63 : 0)).map(Math.round)); } pi.push(used.get(i)); }
}
clock(`hidden skin ${pi.length / 3} tris`);

/* --------------------------------------------------------------- the file */
await doc.transform(resample());
for (const n of root.listNodes()) if (n.getMesh()) { n.setMesh(null); n.setSkin(null); if (!n.listChildren().length && !joints.includes(n)) n.dispose(); }
root.listMeshes().forEach(m => { m.listPrimitives().forEach(q => q.dispose()); m.dispose(); });
const buffer = root.listBuffers()[0], scene = root.getDefaultScene() || root.listScenes()[0], accessor = (type, array, normalized = false) => doc.createAccessor().setType(type).setArray(array).setNormalized(normalized).setBuffer(buffer);
const three = (a, s = 4) => { const out = new a.constructor(a.length / s * 3); for (let i = 0; i < out.length / 3; i++) for (let k = 0; k < 3; k++) out[i * 3 + k] = a[i * s + k]; return out; };
doc.createExtension(KHRMeshQuantization).setRequired(true);
const cloud = doc.createPrimitive().setMode(0).setAttribute('POSITION', accessor('VEC3', three(pos), true)).setAttribute('_NORMAL', accessor('VEC3', three(nor))).setAttribute('_DATA', accessor('VEC4', data)).setAttribute('_BONES', accessor('VEC4', bones)).setAttribute('_WEIGHTS', accessor('VEC4', weights));
scene.addChild(doc.createNode('Points').setMesh(doc.createMesh('Points').addPrimitive(cloud)).setTranslation(lo).setScale([size, size, size].map(v => v * 65535 / 8191)).setExtras({ spacing: SPACING, fine: FINE, tall, floor, head: { centre, min: head.min, max: head.max, crown }, seed, source: path.basename(input) }));
const veil = doc.createPrimitive().setAttribute('POSITION', accessor('VEC3', Float32Array.from(px))).setAttribute('JOINTS_0', accessor('VEC4', Uint8Array.from(pj))).setAttribute('WEIGHTS_0', accessor('VEC4', Uint8Array.from(pw), true)).setIndices(accessor('SCALAR', Uint16Array.from(pi)));
scene.addChild(doc.createNode('Proxy').setMesh(doc.createMesh('Proxy').addPrimitive(veil)).setSkin(skin));
await doc.transform(prune({ keepLeaves: true, keepAttributes: true }));
for (const a of root.listAnimations()) for (const ch of a.listChannels()) if (ch.getTargetPath() === 'rotation') { const o = ch.getSampler().getOutput(), v = o.getArray(); if (v instanceof Float32Array) o.setArray(Int16Array.from(v, x => Math.round(clamp(x, -1, 1) * 32767))).setNormalized(true); }
root.listExtensionsUsed().forEach(e => { if (![KHRMeshQuantization.EXTENSION_NAME].includes(e.extensionName)) e.dispose(); });
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
root.getAsset().generator = 'points_from_master.mjs';
fs.mkdirSync(path.dirname(output), { recursive: true });
await io.write(output, doc);
clock('written');

const count = f => points.filter(f).length, onHeadCount = count(q => q.kind === 1 || q.kind === 2 || headBones.has(q.b.j[0]));
const report = { source: path.basename(input), seed, bytes: fs.statSync(output).size, points: N, head: onHeadCount, headShare: +(onHeadCount / N).toFixed(3), hair: count(q => q.kind === 1), glasses: count(q => q.kind === 2), floor: count(q => q.kind === 3), proxyTriangles: pi.length / 3, clips: root.listAnimations().map(a => a.getName()) };
console.log(JSON.stringify(report, null, 1));
if (reportPath) fs.writeFileSync(path.resolve(reportPath), JSON.stringify(report, null, 1));

/* ------------------------------------------------------------ ray casting */
function blocked(w, ox, oy, oz, dx, dy, dz, far) {
  const { T, order, NB, NI } = w, stack = (w.stack ||= new Int32Array(128)), ix = 1 / dx, iy = 1 / dy, iz = 1 / dz; let top = 0; stack[top++] = 0;
  while (top) {
    const n = stack[--top], b = n * 6;
    let a0 = (NB[b] - ox) * ix, a1 = (NB[b + 3] - ox) * ix, lo = Math.min(a0, a1), hi = Math.max(a0, a1);
    a0 = (NB[b + 1] - oy) * iy; a1 = (NB[b + 4] - oy) * iy; lo = Math.max(lo, Math.min(a0, a1)); hi = Math.min(hi, Math.max(a0, a1));
    a0 = (NB[b + 2] - oz) * iz; a1 = (NB[b + 5] - oz) * iz; lo = Math.max(lo, Math.min(a0, a1)); hi = Math.min(hi, Math.max(a0, a1));
    if (hi < Math.max(lo, 0) || lo > far) continue;
    if (NI[n * 4] >= 0) { stack[top++] = NI[n * 4]; stack[top++] = NI[n * 4 + 1]; continue; }
    for (let i = NI[n * 4 + 2]; i < NI[n * 4 + 3]; i++) {
      const t = order[i], q = t * 9, e1x = T[q + 3] - T[q], e1y = T[q + 4] - T[q + 1], e1z = T[q + 5] - T[q + 2], e2x = T[q + 6] - T[q], e2y = T[q + 7] - T[q + 1], e2z = T[q + 8] - T[q + 2];
      const px = dy * e2z - dz * e2y, py = dz * e2x - dx * e2z, pz = dx * e2y - dy * e2x, det = e1x * px + e1y * py + e1z * pz;
      if (det > -1e-14 && det < 1e-14) continue;
      const inv = 1 / det, sx = ox - T[q], sy = oy - T[q + 1], sz = oz - T[q + 2], u = (sx * px + sy * py + sz * pz) * inv; if (u < 0 || u > 1) continue;
      const rx = sy * e1z - sz * e1y, ry = sz * e1x - sx * e1z, rz = sx * e1y - sy * e1x, v = (dx * rx + dy * ry + dz * rz) * inv; if (v < 0 || u + v > 1) continue;
      const d = (e2x * rx + e2y * ry + e2z * rz) * inv; if (d <= 1e-5 || d > far) continue;
      const c = w.cards[w.owner[t]]; if (c === 0) continue;      // spectacles: their shade would only smudge the eyes
      if (c) {
        const k = w.local[t], i0 = c.index[k] * 2, i1 = c.index[k + 1] * 2, i2 = c.index[k + 2] * 2, s = 1 - u - v, tu = c.uv[i0] * s + c.uv[i1] * u + c.uv[i2] * v, tv = c.uv[i0 + 1] * s + c.uv[i1 + 1] * u + c.uv[i2 + 1] * v;
        if (!c.mask[Math.min(c.h - 1, Math.floor((tv - Math.floor(tv)) * c.h)) * c.w + Math.min(c.w - 1, Math.floor((tu - Math.floor(tu)) * c.w))]) continue;
      }
      return true;
    }
  }
  return false;
}
function daylight(w, px, py, pz, nx, ny, nz, fan, spin) {
  const s = nz >= 0 ? 1 : -1, a = -1 / (s + nz), b = nx * ny * a, tx = 1 + s * nx * nx * a, ty = s * b, tz = -s * nx, by = s + ny * ny * a, bz = -ny;
  const cs = Math.cos(spin), sn = Math.sin(spin); let sum = 0, open = 0, mx = 0, my = 0, mz = 0;
  for (const d of fan) {
    const u = d[0] * cs - d[1] * sn, v = d[0] * sn + d[1] * cs, x = tx * u + b * v + nx * d[2], y = ty * u + by * v + ny * d[2], z = tz * u + bz * v + nz * d[2];
    if (!blocked(w, px, py, pz, x, y, z, w.reach)) { sum += sky(x, y, z); open++; mx += x; my += y; mz += z; }
  }
  return [sum / fan.length, open / fan.length, mx / fan.length, my / fan.length, mz / fan.length];
}
