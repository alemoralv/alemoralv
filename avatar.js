/* The page side of the live portrait. avatar-scene.js draws him; this file
   decides when to load it, how far the visitor has scrolled the making of him,
   and when to stop drawing.

   Wide screens: the opening is held still (position: sticky, avatar.css) for a
   short extra distance and that distance is the timeline. He is seen whole the
   whole time: nothing zooms. Phones: nothing is
   held; the timeline is the stage's own way up through the screen. Either way
   he lives inside the opening and leaves with it.

   <html> carries one of these, set before first paint by the inline script in
   index.html: avatar-scrub (the timeline runs), avatar-calm (reduced motion: he
   is simply there), or nothing (a still image). If the live figure cannot be
   shown after all, avatar-scrub is removed and the still stands in. */

const MODEL = 'assets/avatar/alex-points.glb?v=20261223b';   // bump with every new export
const SCENE = './avatar-scene.js?v=20261223b';

const BUILD = [0.03, 0.92];                           // share of the held distance (wide); the rest he simply stands
const PHONE = { seen: 0.6, rest: 74, build: [0, 0.77] };   // from 60% of him in view to 74px under the top (phone)
const LEAVE = [0.10, 0.62];                           // shares of him gone over the top: he is dust again before he is out of sight
const TRIES = 3;

const root = document.documentElement;
const stage = document.querySelector('[data-avatar-stage]');
const run = document.querySelector('[data-avatar-run]');
const hero = run && run.querySelector('.masthead');
const nav = document.querySelector('nav.index');
const phone = matchMedia('(max-width: 760px)');
const fine = matchMedia('(hover: hover) and (pointer: fine)');

const between = (range, x) => Math.max(0, Math.min(1, (x - range[0]) / (range[1] - range[0])));

if (stage && hero && (root.classList.contains('avatar-scrub') || root.classList.contains('avatar-calm'))) {
  const calm = root.classList.contains('avatar-calm');
  let live = null, loading = false, tries = 0, onscreen = false, frame = 0, retry = 0, since = 0;
  const page = { end: 1, top: 0, height: 1, screen: innerHeight, width: 0 };

  /* One probe, released at once: a probe per scroll would pile up contexts
     until the browser dropped the one in use. */
  function webgl() {
    try {
      const gl = document.createElement('canvas').getContext('webgl2', { failIfMajorPerformanceCaveat: true });
      gl?.getExtension('WEBGL_lose_context')?.loseContext();
      return Boolean(gl);
    } catch { return false; }
  }

  const held = () => nav ? nav.offsetHeight : 0;
  function measure() {
    const bar = held();
    root.style.setProperty('--avatar-nav', bar + 'px');
    // A phone's address bar comes and goes; that is not a new layout.
    if (!phone.matches || innerWidth !== page.width || Math.abs(innerHeight - page.screen) > 140) page.screen = innerHeight;
    page.width = innerWidth;
    const tall = hero.offsetHeight, rest = Math.min(bar, page.screen - tall);
    root.style.setProperty('--avatar-rest', rest + 'px');
    const runTop = run.getBoundingClientRect().top + scrollY;
    page.end = Math.max(1, runTop - rest + (run.offsetHeight - tall));
    const box = stage.getBoundingClientRect();
    page.top = box.top + scrollY; page.height = box.height;
    live?.resize();
    paint();
  }

  function progress() {
    if (calm) return [1, 0];
    const gone = between(LEAVE, (held() - (stage.getBoundingClientRect().top)) / page.height);
    if (phone.matches) {
      // The front starts at his feet, so it waits until most of him is above the fold.
      const from = page.screen - page.height * PHONE.seen, at = (from - (page.top - scrollY)) / Math.max(120, from - PHONE.rest);
      return [between(PHONE.build, at), gone];
    }
    const at = scrollY / page.end;
    return [between(BUILD, at), gone];
  }
  function paint() {
    frame = 0;
    if (!live) return;
    live.setProgress(...progress());
  }
  const schedule = () => { if (!frame) frame = requestAnimationFrame(paint); };
  let measuring = 0;
  const remeasure = () => { if (!measuring) measuring = requestAnimationFrame(() => { measuring = 0; measure(); }); };

  function sync() { live?.setActive(onscreen && !document.hidden); }

  /* The still takes over for good. The held distance goes with the timeline, so
     whatever the visitor is reading is kept where it is. */
  function giveUp() {
    const extra = run.offsetHeight - hero.offsetHeight, y = scrollY;
    root.classList.remove('avatar-scrub', 'avatar-calm');
    stage.classList.remove('is-live');
    for (const name of ['tabindex', 'role', 'aria-label', 'aria-description']) stage.removeAttribute(name);
    if (extra > 1 && y > 0) scrollTo({ top: Math.max(0, y - extra), behavior: 'instant' });
  }

  // Until he is live: nothing yet at the top of the page, the finished still further down.
  const pickStill = () => stage.classList.toggle('is-made', progress()[0] > 0.5);

  function fail(error) {
    if (error) console.warn('Portrait: ' + error.message);
    live?.dispose(); live = null;
    pickStill();
    stage.classList.remove('is-live');
    if (performance.now() - since > 60000) tries = 0;
    if (tries >= TRIES) { giveUp(); return; }
    clearTimeout(retry);
    retry = setTimeout(start, 400 + 900 * tries);
  }

  async function start() {
    if (live || loading) return;
    loading = true; tries++; since = performance.now();
    try {
      const { createAvatar } = await import(SCENE);
      live = await createAvatar(stage, { url: MODEL, calm, onLost: () => fail(Error('the graphics context was lost')) });
      measure();
      const now = progress();
      if (calm || now[0] === 0) live.setProgress(...now, true);   // otherwise he is made up to here, in one go
      stage.tabIndex = 0;
      stage.setAttribute('role', 'application');
      stage.setAttribute('aria-label', 'Alejandro Morera Alvarez, 3D portrait');
      stage.setAttribute('aria-description', 'Left and right arrow keys turn him, Enter plays a gesture.');
      sync();
      requestAnimationFrame(() => stage.classList.add('is-live'));
      Object.defineProperty(stage, 'portrait', { value: live, configurable: true });   // for the checks in blender/avatar/verification
    } catch (error) { live = null; loading = false; fail(error); return; }
    loading = false;
  }

  measure();
  pickStill();
  if (!webgl()) giveUp();
  else {
    addEventListener('scroll', schedule, { passive: true });
    addEventListener('resize', remeasure, { passive: true });
    if (window.ResizeObserver) { const seen = new ResizeObserver(remeasure); seen.observe(hero); if (nav) seen.observe(nav); }
    document.fonts?.ready.then(remeasure);
    addEventListener('load', remeasure, { once: true });
    document.addEventListener('visibilitychange', sync);
    new IntersectionObserver(entries => { onscreen = entries[entries.length - 1].isIntersecting; sync(); }, { rootMargin: '60px 0px' }).observe(stage);

    // He notices the pointer anywhere on the page, not only over the stage.
    addEventListener('pointermove', e => { if (live && onscreen && fine.matches && e.pointerType !== 'touch') live.gaze(e.clientX, e.clientY); }, { passive: true });
    root.addEventListener('pointerleave', () => live?.gaze());
    addEventListener('blur', () => live?.gaze());

    const begin = () => (window.requestIdleCallback || (f => setTimeout(f, 200)))(start, { timeout: 1500 });
    if (document.readyState === 'complete') begin(); else addEventListener('load', begin, { once: true });
  }
}
