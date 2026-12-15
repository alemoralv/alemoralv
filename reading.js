/* ==============================================================
   reading.js — the reader's instruments for Thinking in Measures

   A note is several thousand pixels of mathematics inside a
   disclosure. This gives each one an address, a table of contents,
   a way out at the bottom, and a line of progress under the index.
   It never edits a note's words: headings are read, not rewritten,
   and every control is added around the text.

   Depends on the page's own loader (window.__timPostsReady,
   window.__timMathReady) and on toggleBlog from chalkboard.js.
   ============================================================== */
(function () {
  'use strict';

  var container = document.getElementById('tim-posts-container');
  if (!container) return;

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  var progress = null;
  var ticking = false;

  function cards() {
    return Array.prototype.slice.call(container.querySelectorAll('.blog-card'));
  }

  function titleOf(card) {
    var span = card.querySelector('.blog-toggle-btn > span');
    return span ? span.textContent.trim() : '';
  }

  /* -----------------------------------------------------------
     Opening and closing

     toggleBlog owns the state. These wrap it so a note can be
     opened from an address and closed from its last line without
     leaving the reader somewhere arbitrary on the page.
     ----------------------------------------------------------- */

  function sync() {
    if (typeof window.syncReadingDisclosures === 'function') window.syncReadingDisclosures();
  }

  function setOpen(card, open) {
    var button = card.querySelector('.blog-toggle-btn');
    if (!button || card.classList.contains('expanded') === open) return;
    if (typeof window.toggleBlog === 'function') window.toggleBlog(button);
    sync();
  }

  function setAddress(id) {
    if (!window.history || !history.replaceState) return;
    var url = location.pathname + location.search + (id ? '#' + id : '');
    history.replaceState(null, '', url);
  }

  function closeFromInside(card) {
    /* Bring the title to the top first: the note then folds away
       beneath it and the reader stays where the title is. */
    card.scrollIntoView({ block: 'start', behavior: 'instant' });
    setOpen(card, false);
    if (location.hash === '#' + card.id) setAddress('');
    var button = card.querySelector('.blog-toggle-btn');
    if (button) button.focus({ preventScroll: true });
    /* If anything moved the page while the note folded, put the
       title back where the reader was left. */
    setTimeout(function () {
      var top = card.getBoundingClientRect().top;
      if (top < 0 || top > window.innerHeight * 0.5) {
        card.scrollIntoView({ block: 'start', behavior: 'instant' });
      }
      schedule();
    }, 420);
  }

  /* -----------------------------------------------------------
     Headings and contents
     ----------------------------------------------------------- */

  function headingsOf(body) {
    var found = [];
    var kids = body.children;
    for (var i = 0; i < kids.length; i++) {
      var el = kids[i];
      var sub = false;
      if (el.classList.contains('blog-section-title')) {
        sub = false;
      } else if (el.classList.contains('blog-subsection-title')) {
        sub = true;
      } else if (
        el.tagName === 'P' && el.children.length === 1 &&
        el.firstElementChild.tagName === 'STRONG' &&
        el.textContent.trim() === el.firstElementChild.textContent.trim()
      ) {
        /* A paragraph that is one bold line is a heading in all but
           markup. "1.2 ..." sits under "1. ...". */
        sub = /^\d+\.\d+/.test(el.textContent.trim());
        el.classList.add('note-heading');
        if (sub) el.classList.add('note-heading--sub');
        el.setAttribute('role', 'heading');
        el.setAttribute('aria-level', sub ? '4' : '3');
      } else {
        continue;
      }
      found.push({ el: el, sub: sub });
    }
    return found;
  }

  function buildContents(card, body) {
    var headings = headingsOf(body);
    if (headings.length < 3) return;

    var nav = document.createElement('nav');
    nav.className = 'note-contents';
    nav.setAttribute('aria-label', 'Contents of ' + titleOf(card));

    var label = document.createElement('p');
    label.className = 'note-contents-title';
    label.textContent = 'In this note';
    nav.appendChild(label);

    var list = document.createElement('ol');
    headings.forEach(function (h, index) {
      h.el.id = card.id + '-s' + (index + 1);
      h.el.classList.add('note-anchor');
      var item = document.createElement('li');
      if (h.sub) item.className = 'is-sub';
      var link = document.createElement('a');
      link.href = '#' + h.el.id;
      link.textContent = h.el.textContent.trim().replace(/\.$/, '');
      item.appendChild(link);
      list.appendChild(item);
    });
    nav.appendChild(list);
    body.insertBefore(nav, body.firstChild);
  }

  /* -----------------------------------------------------------
     The end of a note: copy its address, or close it
     ----------------------------------------------------------- */

  function tool(text) {
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'note-tool';
    button.textContent = text;
    return button;
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      var field = document.createElement('textarea');
      field.value = text;
      field.setAttribute('readonly', '');
      field.style.position = 'fixed';
      field.style.opacity = '0';
      document.body.appendChild(field);
      field.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(field);
      if (ok) resolve(); else reject(new Error('copy failed'));
    });
  }

  function buildEnd(card, body) {
    var end = document.createElement('div');
    end.className = 'note-end';

    var copy = tool('Copy link to this note');
    var status = document.createElement('span');
    status.className = 'note-status';
    status.setAttribute('role', 'status');
    copy.addEventListener('click', function () {
      var url = location.origin + location.pathname + '#' + card.id;
      copyText(url).then(function () {
        copy.dataset.state = 'done';
        copy.textContent = 'Link copied';
        status.textContent = 'Link copied';
      }, function () {
        /* No clipboard: put the address in the bar to be copied by hand. */
        setAddress(card.id);
        copy.textContent = 'Link is in the address bar';
        status.textContent = 'Link is in the address bar';
      }).then(function () {
        setTimeout(function () {
          delete copy.dataset.state;
          copy.textContent = 'Copy link to this note';
          status.textContent = '';
        }, 2400);
      });
    });

    var close = tool('Close note');
    close.addEventListener('click', function () { closeFromInside(card); });

    end.appendChild(close);
    end.appendChild(copy);
    end.appendChild(status);
    body.appendChild(end);
  }

  /* -----------------------------------------------------------
     Equations wider than the column scroll in place. Make that
     reachable from the keyboard as well as by touch.
     ----------------------------------------------------------- */

  function markScrollable() {
    var boxes = document.querySelectorAll('.blog-equation:not(.theorem), .theorem-eq');
    for (var i = 0; i < boxes.length; i++) {
      var box = boxes[i];
      var wide = box.scrollWidth > box.clientWidth + 1;
      box.classList.toggle('is-scrollable', wide);
      if (wide) {
        box.tabIndex = 0;
        box.setAttribute('role', 'group');
        box.setAttribute('aria-label', 'Equation, scrolls sideways');
      } else {
        box.removeAttribute('tabindex');
        box.removeAttribute('role');
        box.removeAttribute('aria-label');
      }
    }
  }

  /* -----------------------------------------------------------
     Progress through whichever open note is under the index
     ----------------------------------------------------------- */

  function buildProgress() {
    var index = document.querySelector('nav.index');
    if (!index) return;
    progress = document.createElement('div');
    progress.className = 'reading-progress';
    progress.setAttribute('aria-hidden', 'true');
    var bar = document.createElement('span');
    bar.className = 'reading-progress-bar';
    progress.appendChild(bar);
    index.appendChild(progress);
  }

  function update() {
    ticking = false;
    if (!progress) return;
    var line = window.innerHeight * 0.3;
    var open = container.querySelectorAll('.blog-card.expanded');
    var active = false;
    for (var i = 0; i < open.length; i++) {
      var rect = open[i].getBoundingClientRect();
      if (rect.top <= line && rect.bottom > line) {
        var span = rect.height - (window.innerHeight - line);
        var done = span > 0 ? (line - rect.top) / span : 1;
        progress.style.setProperty('--progress', Math.max(0, Math.min(1, done)).toFixed(4));
        active = true;
        break;
      }
    }
    progress.classList.toggle('is-active', active);
  }

  function schedule() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(update);
  }

  /* -----------------------------------------------------------
     Addresses: #note opens that note; #note-s3 opens it at a section
     ----------------------------------------------------------- */

  function follow(hash, instant) {
    if (!hash || hash.length < 2) return false;
    var target;
    try { target = document.getElementById(decodeURIComponent(hash.slice(1))); } catch (e) { return false; }
    if (!target) return false;
    var card = target.closest('.blog-card');
    if (!card || !container.contains(card)) return false;

    var wasOpen = card.classList.contains('expanded');
    setOpen(card, true);
    var go = function (behavior) {
      target.scrollIntoView({ block: 'start', behavior: behavior });
      schedule();
    };
    if (wasOpen) {
      go(instant || reduceMotion.matches ? 'instant' : 'smooth');
    } else {
      /* A note that is still unfolding has no settled offsets yet:
         go once it has opened, and once more after the board has been
         re-measured against it. */
      setTimeout(function () { go('instant'); }, 540);
      setTimeout(function () { go('instant'); }, 900);
    }
    return true;
  }

  /* -----------------------------------------------------------
     Boot
     ----------------------------------------------------------- */

  function prepare() {
    cards().forEach(function (card) {
      if (card.dataset.readingReady || !card.id) return;
      var body = card.querySelector('.blog-body') || card.querySelector('.blog-content');
      if (!body) return;
      card.dataset.readingReady = 'true';
      buildContents(card, body);
      buildEnd(card, body);
    });
  }

  container.addEventListener('click', function (event) {
    var link = event.target.closest('.note-contents a');
    if (link) {
      event.preventDefault();
      var hash = link.getAttribute('href');
      setAddress(hash.slice(1));
      follow(hash, false);
      return;
    }

    var button = event.target.closest('.blog-toggle-btn');
    if (!button) return;
    /* The inline handler has already toggled the note. */
    var card = button.closest('.blog-card');
    if (!card || !card.id) return;
    if (card.classList.contains('expanded')) {
      setAddress(card.id);
    } else if (location.hash.indexOf('#' + card.id) === 0) {
      setAddress('');
    }
    setTimeout(function () { markScrollable(); schedule(); }, 600);
  });

  window.addEventListener('hashchange', function () { follow(location.hash, false); });
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', function () { markScrollable(); schedule(); });

  buildProgress();

  Promise.resolve(window.__timPostsReady).then(function () {
    /* chalkboard.js wraps each note body on its refresh; build after it. */
    if (window.__chalkRefresh) window.__chalkRefresh();
    prepare();
    sync();
    var wait = window.__timMathReady || new Promise(function (resolve) {
      var tries = 0;
      (function poll() {
        if (window.__timMathReady || ++tries > 80) resolve(window.__timMathReady);
        else setTimeout(poll, 100);
      })();
    });
    /* Offsets only settle once the mathematics is typeset. If MathJax
       never arrives, the address is still honoured. */
    var settled = false;
    var arrive = function () {
      if (settled) return;
      settled = true;
      markScrollable();
      follow(location.hash, true);
      schedule();
    };
    Promise.resolve(wait).then(arrive, arrive);
    setTimeout(arrive, 9000);
  });
})();
