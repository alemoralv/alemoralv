/* ==============================================================
   mobile.js — behaviour for the phone composition (mobile.css)

   - the bar tucks its first row away while you scroll down
   - the section strip keeps the current section in view and fades
     only the edges that hide more
   - the project row shows where you are in it
   - long module lists fold behind a "Show all" button
   - a window's sheet can be pulled down to close it
   Nothing here changes the page above the phone width.
   ============================================================== */
(function () {
  'use strict';

  var phone = window.matchMedia('(max-width: 760px)');
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  var nav = document.querySelector('nav.index');
  var strip = nav && nav.querySelector('.index-list');

  function chevron() {
    return '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  }

  /* -----------------------------------------------------------
     The bar
     ----------------------------------------------------------- */

  function measureTuck() {
    if (!nav || !strip) return;
    var top = strip.getBoundingClientRect().top - nav.getBoundingClientRect().top;
    nav.style.setProperty('--m-tuck', Math.max(0, Math.round(top)) + 'px');
  }

  function windowOpen() {
    return !!document.querySelector('dialog.note-window[open]');
  }

  if (nav) {
    var lastY = window.scrollY;
    var ticking = false;
    var onScroll = function () {
      ticking = false;
      var y = window.scrollY;
      if (!phone.matches || windowOpen()) { lastY = y; return; }
      nav.classList.toggle('is-lifted', y > 4);
      if (y < 120) nav.classList.remove('is-tucked');
      else if (y > lastY + 8) nav.classList.add('is-tucked');
      else if (y < lastY - 8) nav.classList.remove('is-tucked');
      if (Math.abs(y - lastY) > 8 || y < 120) lastY = y;
    };
    window.addEventListener('scroll', function () {
      if (!ticking) { ticking = true; requestAnimationFrame(onScroll); }
    }, { passive: true });
    /* Reaching for the bar brings it back. */
    nav.addEventListener('focusin', function () { nav.classList.remove('is-tucked'); });
    window.addEventListener('resize', measureTuck);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(measureTuck);
    measureTuck();
  }

  /* -----------------------------------------------------------
     The section strip
     ----------------------------------------------------------- */

  if (strip) {
    var edges = function () {
      var max = strip.scrollWidth - strip.clientWidth;
      strip.classList.toggle('has-more-left', strip.scrollLeft > 2);
      strip.classList.toggle('has-more-right', strip.scrollLeft < max - 2);
    };
    strip.addEventListener('scroll', edges, { passive: true });
    window.addEventListener('resize', edges);
    edges();

    var centre = function (link) {
      if (!phone.matches) return;
      var box = strip.getBoundingClientRect();
      var at = link.getBoundingClientRect();
      var left = strip.scrollLeft + (at.left - box.left) - (box.width - at.width) / 2;
      strip.scrollTo({ left: Math.max(0, left), behavior: reduceMotion.matches ? 'auto' : 'smooth' });
    };
    var watcher = new MutationObserver(function (changes) {
      changes.forEach(function (change) {
        var link = change.target;
        if (link.classList.contains('is-here') && change.oldValue && change.oldValue.indexOf('is-here') === -1) centre(link);
      });
    });
    Array.prototype.forEach.call(strip.querySelectorAll('.index-link'), function (link) {
      watcher.observe(link, { attributes: true, attributeFilter: ['class'], attributeOldValue: true });
    });
  }

  /* -----------------------------------------------------------
     The project row
     ----------------------------------------------------------- */

  var grid = document.querySelector('.project-grid');
  if (grid) {
    var cards = grid.children;
    var rail = document.createElement('div');
    rail.className = 'm-rail';
    rail.setAttribute('aria-hidden', 'true');
    rail.innerHTML = '<span class="m-rail-count"></span><span class="m-rail-track"><span class="m-rail-fill"></span></span>';
    grid.parentNode.insertBefore(rail, grid.nextSibling);
    var count = rail.querySelector('.m-rail-count');
    var fill = rail.querySelector('.m-rail-fill');

    var place = function () {
      var max = grid.scrollWidth - grid.clientWidth;
      var span = grid.scrollWidth ? Math.min(1, grid.clientWidth / grid.scrollWidth) : 1;
      var progress = max > 0 ? grid.scrollLeft / max : 0;
      fill.style.setProperty('--m-span', (span * 100).toFixed(2) + '%');
      fill.style.setProperty('--m-at', (span < 1 ? progress * (1 - span) / span * 100 : 0).toFixed(2) + '%');
      var step = cards.length > 1 ? cards[1].offsetLeft - cards[0].offsetLeft : 1;
      var first = Math.round(grid.scrollLeft / (step || 1)) + 1;
      if (max > 0 && grid.scrollLeft >= max - 2) first = cards.length;
      count.textContent = Math.min(cards.length, first) + ' / ' + cards.length;
    };
    var placing = false;
    grid.addEventListener('scroll', function () {
      if (!placing) { placing = true; requestAnimationFrame(function () { placing = false; place(); }); }
    }, { passive: true });
    window.addEventListener('resize', place);
    place();
  }

  /* -----------------------------------------------------------
     Long records, folded
     ----------------------------------------------------------- */

  function fold(list, items, keep, noun, after) {
    if (items.length <= keep + 2) return;
    list.classList.add('m-fold');
    items.forEach(function (item, i) { if (i >= keep) item.classList.add('m-extra'); });
    list.setAttribute('data-m-folded', 'true');

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'm-more';
    button.setAttribute('aria-expanded', 'false');
    var label = function () {
      var open = list.getAttribute('data-m-folded') !== 'true';
      button.innerHTML = '<span>' + (open ? 'Show fewer' : 'Show all ' + items.length + ' ' + noun) + '</span>' + chevron();
      button.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    label();
    button.addEventListener('click', function () {
      /* Keep the button under the finger while the list changes
         height above or below it. */
      var before = button.getBoundingClientRect().top;
      var folded = list.getAttribute('data-m-folded') === 'true';
      list.setAttribute('data-m-folded', folded ? 'false' : 'true');
      label();
      if (folded) {
        var firstNew = items[keep];
        if (firstNew) {
          var focusable = firstNew.matches('button, a') ? firstNew : firstNew.querySelector('button, a');
          if (focusable) focusable.focus({ preventScroll: true });
        }
      } else {
        var after2 = button.getBoundingClientRect().top;
        window.scrollBy(0, after2 - before);
      }
    });
    after.parentNode.insertBefore(button, after.nextSibling);
  }

  Array.prototype.forEach.call(document.querySelectorAll('.academic-list-container'), function (box) {
    var ul = box.querySelector('ul');
    if (!ul) return;
    fold(ul, Array.prototype.slice.call(ul.children), 6, 'modules', box);
  });
  var modules = document.querySelector('.modules-grid');
  if (modules) {
    fold(modules, Array.prototype.slice.call(modules.querySelectorAll(':scope > .module-item')), 8, 'modules', modules);
  }

  /* -----------------------------------------------------------
     Windows: pull the sheet down to close it
     ----------------------------------------------------------- */

  var drag = null;

  document.addEventListener('pointerdown', function (event) {
    if (!phone.matches || event.button) return;
    var bar = event.target.closest && event.target.closest('dialog.note-window .note-window-bar');
    if (!bar || event.target.closest('button, a')) return;
    var dialog = bar.closest('dialog');
    if (!dialog.classList.contains('is-open')) return;
    drag = { dialog: dialog, bar: bar, id: event.pointerId, y: event.clientY, t: event.timeStamp, dy: 0, lastY: event.clientY, lastT: event.timeStamp, v: 0 };
    try { bar.setPointerCapture(event.pointerId); } catch (e) { /* ignore */ }
  });

  document.addEventListener('pointermove', function (event) {
    if (!drag || event.pointerId !== drag.id) return;
    var dy = event.clientY - drag.y;
    /* Upward pull meets resistance; downward follows the finger. */
    var shown = dy >= 0 ? dy : -Math.pow(-dy, 0.7);
    if (Math.abs(dy) > 3) drag.dialog.classList.add('is-dragging');
    drag.dialog.style.transform = 'translateY(' + shown.toFixed(1) + 'px)';
    var dt = event.timeStamp - drag.lastT;
    if (dt > 0) drag.v = 0.8 * ((event.clientY - drag.lastY) / dt) + 0.2 * drag.v;
    drag.lastY = event.clientY;
    drag.lastT = event.timeStamp;
    drag.dy = dy;
  });

  function release(event) {
    if (!drag || event.pointerId !== drag.id) return;
    var d = drag;
    drag = null;
    var height = d.dialog.offsetHeight || window.innerHeight;
    var dismiss = d.dy > height * 0.28 || (d.dy > 48 && d.v > 0.55);
    d.dialog.classList.remove('is-dragging');
    d.dialog.style.transform = '';
    if (dismiss) {
      var close = d.dialog.querySelector('.note-window-close');
      if (close) close.click();
    }
  }
  document.addEventListener('pointerup', release);
  document.addEventListener('pointercancel', release);
})();
