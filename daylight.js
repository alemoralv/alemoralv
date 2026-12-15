/* Daylight: a small, progressive enhancement of the original notebook.
   The vendored Scroll Craft engine remains unchanged. No network/API calls. */
(function () {
  'use strict';

  var hero = document.querySelector('.daylight .masthead');
  if (!hero) return;
  var reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  var fine = window.matchMedia('(hover: hover) and (pointer: fine)');
  var frame = 0;
  var pointerFrame = 0;
  var heroHeight = 1;
  var heroTop = 0;
  var viewportHeight = window.innerHeight;

  if (window.ScrollCraft) window.ScrollCraft.mount(document.body);

  function clamp(value, low, high) { return Math.max(low, Math.min(high, value)); }

  function measure() {
    var rect = hero.getBoundingClientRect();
    heroHeight = rect.height;
    heroTop = rect.top + window.scrollY;
    viewportHeight = window.innerHeight;
    schedule();
  }

  function paint() {
    frame = 0;
    var progress = reduced.matches ? 0 : clamp((window.scrollY - heroTop) / heroHeight, 0, 1);
    hero.style.setProperty('--hero-p', progress.toFixed(4));
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(paint);
  }

  function clearPointer() {
    if (pointerFrame) cancelAnimationFrame(pointerFrame);
    pointerFrame = 0;
    hero.style.setProperty('--pointer-x', '0');
    hero.style.setProperty('--pointer-y', '0');
  }

  hero.addEventListener('pointermove', function (event) {
    if (reduced.matches || !fine.matches || event.pointerType === 'touch') return;
    var x = clamp(event.clientX / window.innerWidth - 0.5, -0.5, 0.5);
    var y = clamp((event.clientY + window.scrollY - heroTop) / heroHeight - 0.5, -0.5, 0.5);
    if (pointerFrame) cancelAnimationFrame(pointerFrame);
    pointerFrame = requestAnimationFrame(function () {
      pointerFrame = 0;
      hero.style.setProperty('--pointer-x', x.toFixed(3));
      hero.style.setProperty('--pointer-y', y.toFixed(3));
    });
  }, { passive: true });
  hero.addEventListener('pointerleave', clearPointer);
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', measure, { passive: true });
  reduced.addEventListener('change', function () {
    clearPointer();
    measure();
  });
  fine.addEventListener('change', clearPointer);
  if (window.ResizeObserver) new ResizeObserver(measure).observe(hero);
  // Clear the inherited section highlight on the return to the introduction.
  // The original observer only watches reference sections, so otherwise the
  // last visited section remains highlighted while the portrait is in view.
  if (window.IntersectionObserver) {
    new IntersectionObserver(function (entries) {
      if (!entries[0].isIntersecting) return;
      document.querySelectorAll('.index-link.is-here').forEach(function (link) {
        link.classList.remove('is-here');
      });
    }, { rootMargin: '-45% 0px -50% 0px' }).observe(hero);
  }
  if (document.fonts) document.fonts.ready.then(measure);
  measure();
})();
