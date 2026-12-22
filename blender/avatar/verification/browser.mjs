// Shared by make_poster.mjs and verify.mjs: system Chrome with real WebGL.
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const here = path.dirname(fileURLToPath(import.meta.url));
export const repo = path.resolve(here, '../../..');
export const site = process.env.SITE || 'http://127.0.0.1:4520/';   // any static server for the repo root

const require = createRequire(path.join(repo, 'scrollcraft/builds/daylight/package.json'));
const { chromium } = require('playwright-core');

export const launch = (args = []) => chromium.launch({
  channel: 'chrome', headless: process.env.HEADED !== '1',
  args: args.length ? args : ['--use-angle=' + (process.env.ANGLE || 'd3d11'), '--ignore-gpu-blocklist'],
});
export const ready = page => page.waitForFunction(() => document.querySelector('[data-avatar-stage].is-live')?.portrait, null, { timeout: 40000 });
