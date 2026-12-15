/* ==============================================================
   reading.js — Thinking in Measures as a blog

   The notes live in tim-posts/ as head-less fragments. This reads
   them and builds two things from each, without changing a word:

   a PREVIEW   one card in a three-across grid: subject, title, the
               note's first paragraph and its first equation.
   a WINDOW    the whole note in a <dialog> that opens over the page
               from the card that was pressed, and closes back to it.

   A note keeps its file name as its address, so
   thinking-in-measures.html#fyodorov-bouchaud-formula opens that
   note, Back closes it, and a section is #…-s3.

   Motion follows three rules. It starts on the press, not after it.
   It can be reversed at any moment, because open and closed are two
   states of one transition rather than two animations. And a window
   leaves the way it came.
   ============================================================== */
(function () {
  'use strict';

  var container = document.getElementById('tim-posts-container');
  if (!container) return;

  var ready = window.__timPostsResolve || function () {};
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  var notes = {};
  var order = [];
  var current = null;
  var closeTimer = 0;
  var CLOSE_MS = 300;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  /* -----------------------------------------------------------
     Reading a fragment
     ----------------------------------------------------------- */

  function read(html, path) {
    var holder = document.createElement('template');
    holder.innerHTML = html;
    var source = holder.content.querySelector('.blog-card');
    var content = source && source.querySelector('.blog-content');
    if (!content) return null;

    var titleEl = source.querySelector('.blog-toggle-btn > span');
    var metaEl = content.querySelector('.blog-meta');
    var meta = metaEl ? metaEl.textContent.trim() : '';
    var cut = meta.indexOf(' - ');

    /* The preview takes the first real paragraph, not the line that
       only links the PDF. */
    var lead = null;
    for (var i = 0; i < content.children.length; i++) {
      var child = content.children[i];
      if (child.tagName === 'P' && child !== metaEl && child.textContent.trim().length > 120) {
        lead = child;
        break;
      }
    }
    var equation = content.querySelector('.blog-equation');

    return {
      id: path.split('/').pop().replace(/\.html$/, ''),
      title: titleEl ? titleEl.textContent.trim() : '',
      meta: meta,
      time: cut > -1 ? meta.slice(0, cut) : meta,
      topics: cut > -1 ? meta.slice(cut + 3) : '',
      leadHTML: lead ? lead.innerHTML : '',
      equationTeX: equation ? equation.textContent : '',
      metaEl: metaEl,
      content: content
    };
  }

  /* -----------------------------------------------------------
     The preview
     ----------------------------------------------------------- */

  function buildCard(note) {
    var item = el('li', 'note-grid-item');
    var card = el('a', 'note-card');
    card.href = '#' + note.id;
    card.setAttribute('aria-haspopup', 'dialog');

    if (note.equationTeX) {
      var figure = el('span', 'note-card-figure');
      figure.setAttribute('aria-hidden', 'true');
      figure.textContent = note.equationTeX;
      card.appendChild(figure);
    }

    var text = el('span', 'note-card-text');
    if (note.topics) text.appendChild(el('span', 'note-card-topics', note.topics));
    text.appendChild(el('span', 'note-card-title', note.title));
    if (note.leadHTML) {
      var excerpt = el('span', 'note-card-excerpt');
      excerpt.innerHTML = note.leadHTML;
      text.appendChild(excerpt);
    }
    var foot = el('span', 'note-card-foot');
    foot.appendChild(el('span', 'note-card-time', note.time));
    var more = el('span', 'note-card-more', 'Read');
    more.setAttribute('aria-hidden', 'true');
    foot.appendChild(more);
    text.appendChild(foot);
    card.appendChild(text);

    card.addEventListener('click', function (event) {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button) return;
      event.preventDefault();
      open(note.id);
      history.pushState({ note: note.id }, '', '#' + note.id);
    });

    item.appendChild(card);
    note.card = card;
    return item;
  }

  /* -----------------------------------------------------------
     Headings and contents
     ----------------------------------------------------------- */

  function headingsOf(body) {
    var found = [];
    for (var i = 0; i < body.children.length; i++) {
      var node = body.children[i];
      var sub = false;
      if (node.classList.contains('blog-section-title')) {
        sub = false;
      } else if (node.classList.contains('blog-subsection-title')) {
        sub = true;
      } else if (
        node.tagName === 'P' && node.children.length === 1 &&
        node.firstElementChild.tagName === 'STRONG' &&
        node.textContent.trim() === node.firstElementChild.textContent.trim()
      ) {
        /* A paragraph that is one bold line is a heading in all but
           markup. "1.2 ..." sits under "1. ...". */
        sub = /^\d+\.\d+/.test(node.textContent.trim());
        node.classList.add('note-heading');
        if (sub) node.classList.add('note-heading--sub');
        node.setAttribute('role', 'heading');
        node.setAttribute('aria-level', sub ? '4' : '3');
      } else {
        continue;
      }
      found.push({ node: node, sub: sub });
    }
    return found;
  }

  function buildContents(note, body) {
    var headings = headingsOf(body);
    if (headings.length < 3) return null;

    var nav = el('nav', 'note-contents');
    nav.setAttribute('aria-label', 'Contents of ' + note.title);
    nav.appendChild(el('p', 'note-contents-title', 'In this note'));

    var list = el('ol');
    headings.forEach(function (heading, index) {
      heading.node.id = note.id + '-s' + (index + 1);
      var item = el('li', heading.sub ? 'is-sub' : '');
      var link = el('a', '', heading.node.textContent.trim().replace(/\.$/, ''));
      link.href = '#' + heading.node.id;
      link.addEventListener('click', function (event) {
        event.preventDefault();
        reveal(note, heading.node, reduceMotion.matches ? 'instant' : 'smooth');
        history.replaceState(history.state, '', '#' + heading.node.id);
      });
      item.appendChild(link);
      list.appendChild(item);
    });
    nav.appendChild(list);
    return nav;
  }

  /* -----------------------------------------------------------
     The window
     ----------------------------------------------------------- */

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return Promise.reject(new Error('no clipboard'));
  }

  function buildWindow(note) {
    var dialog = el('dialog', 'note-window');
    dialog.id = note.id;
    dialog.setAttribute('aria-labelledby', note.id + '-title');

    var bar = el('div', 'note-window-bar');
    bar.appendChild(el('span', 'note-window-where', 'Thinking in Measures'));
    var close = el('button', 'note-window-close');
    close.type = 'button';
    close.setAttribute('aria-label', 'Close note');
    close.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    close.addEventListener('click', requestClose);
    bar.appendChild(close);
    var progress = el('span', 'note-window-progress');
    progress.setAttribute('aria-hidden', 'true');
    bar.appendChild(progress);

    var scroller = el('div', 'note-window-scroll');
    var article = el('article', 'note-article');

    var head = el('header', 'note-article-head');
    if (note.topics) head.appendChild(el('p', 'note-article-topics', note.topics));
    var title = el('h2', 'note-article-title', note.title);
    title.id = note.id + '-title';
    head.appendChild(title);
    head.appendChild(el('p', 'note-article-time', note.time));
    article.appendChild(head);

    /* The note itself, moved in whole. Only its subject line is left
       out, because the header above already carries those words. */
    var body = el('div', 'blog-body');
    while (note.content.firstChild) {
      var node = note.content.firstChild;
      if (node === note.metaEl) note.content.removeChild(node);
      else body.appendChild(node);
    }
    var contents = buildContents(note, body);
    if (contents) body.insertBefore(contents, body.firstChild);
    article.appendChild(body);

    var end = el('footer', 'note-end');
    var done = el('button', 'note-tool', 'Close note');
    done.type = 'button';
    done.addEventListener('click', requestClose);
    var copy = el('button', 'note-tool', 'Copy link to this note');
    copy.type = 'button';
    var status = el('span', 'note-status');
    status.setAttribute('role', 'status');
    copy.addEventListener('click', function () {
      var url = location.origin + location.pathname + '#' + note.id;
      var say = function (message, state) {
        copy.textContent = message;
        status.textContent = message;
        if (state) copy.dataset.state = state;
        setTimeout(function () {
          delete copy.dataset.state;
          copy.textContent = 'Copy link to this note';
          status.textContent = '';
        }, 2400);
      };
      copyText(url).then(
        function () { say('Link copied', 'done'); },
        function () { say('Link is in the address bar'); }
      );
    });
    end.appendChild(done);
    end.appendChild(copy);
    end.appendChild(status);
    article.appendChild(end);

    scroller.appendChild(article);
    dialog.appendChild(bar);
    dialog.appendChild(scroller);

    /* Escape and a press outside both ask to close; neither is allowed
       to skip the way out. */
    dialog.addEventListener('cancel', function (event) {
      event.preventDefault();
      requestClose();
    });
    dialog.addEventListener('click', function (event) {
      if (event.target === dialog) requestClose();
    });

    var ticking = false;
    scroller.addEventListener('scroll', function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        ticking = false;
        var span = scroller.scrollHeight - scroller.clientHeight;
        var done = span > 0 ? scroller.scrollTop / span : 0;
        dialog.style.setProperty('--progress', Math.max(0, Math.min(1, done)).toFixed(4));
        dialog.classList.toggle('is-scrolled', scroller.scrollTop > 8);
      });
    }, { passive: true });

    note.dialog = dialog;
    note.scroller = scroller;
    return dialog;
  }

  /* Equations wider than the column scroll in place. Make that
     reachable from the keyboard as well as by touch. */
  function markScrollable(root) {
    var boxes = root.querySelectorAll('.blog-equation:not(.theorem), .theorem-eq');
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
     Opening and closing
     ----------------------------------------------------------- */

  /* Bring a section to just below the floating bar. Only the note's
     own scroller moves; the page behind it stays where it is. */
  function reveal(note, target, behavior) {
    var scroller = note.scroller;
    var offset = target.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
    scroller.scrollTo({ top: Math.max(0, scroller.scrollTop + offset - 80), behavior: behavior });
  }

  /* The window grows out of the card that was pressed. */
  function anchor(note) {
    var dialog = note.dialog;
    var card = note.card.getBoundingClientRect();
    var left = (window.innerWidth - dialog.offsetWidth) / 2;
    var top = (window.innerHeight - dialog.offsetHeight) / 2;
    var x = Math.max(0, Math.min(dialog.offsetWidth, card.left + card.width / 2 - left));
    var y = Math.max(0, Math.min(dialog.offsetHeight, card.top + card.height / 2 - top));
    dialog.style.transformOrigin = x.toFixed(1) + 'px ' + y.toFixed(1) + 'px';
  }

  function settle(note) {
    clearTimeout(closeTimer);
    closeTimer = 0;
    note.dialog.classList.remove('is-open');
    if (note.dialog.open) note.dialog.close();
    if (current === note) current = null;
  }

  function open(id, section) {
    var note = notes[id];
    if (!note) return;
    if (current && current !== note) settle(current);

    /* Reopening a window that is on its way out reverses it from
       where it is; nothing restarts. */
    clearTimeout(closeTimer);
    closeTimer = 0;

    var fresh = !note.dialog.open;
    if (fresh) {
      note.dialog.showModal();
      note.scroller.scrollTop = 0;
      note.dialog.style.setProperty('--progress', '0');
      note.dialog.classList.remove('is-scrolled');
      anchor(note);
      markScrollable(note.dialog);
      /* Read a layout value so the closed state is committed before
         the open one is set, and the transition has a start. */
      void note.dialog.offsetWidth;
    }
    note.dialog.classList.add('is-open');
    current = note;

    if (section) {
      var target = document.getElementById(section);
      if (target && note.dialog.contains(target)) {
        /* A window shown for the first time may still be loading the
           italic and mathematical fonts it uses, which moves every
           offset. Land now, and again once the type has settled. */
        var land = function () { if (current === note) reveal(note, target, 'instant'); };
        land();
        if (document.fonts && document.fonts.ready) document.fonts.ready.then(land);
        setTimeout(land, 400);
        setTimeout(land, 1200);
      }
    }
  }

  function close(note) {
    if (!note || !note.dialog.open) return;
    anchor(note);
    note.dialog.classList.remove('is-open');
    clearTimeout(closeTimer);
    closeTimer = setTimeout(function () { settle(note); }, reduceMotion.matches ? 160 : CLOSE_MS);
  }

  /* Closing goes through the address: if this page put the note
     there, Back takes it away again and the note follows. */
  function requestClose() {
    if (!current) return;
    if (history.state && history.state.note) {
      history.back();
    } else {
      close(current);
      history.replaceState(null, '', location.pathname + location.search);
    }
  }

  function follow() {
    var hash = '';
    try { hash = decodeURIComponent(location.hash.slice(1)); } catch (e) { hash = ''; }
    var id = '';
    for (var i = 0; i < order.length; i++) {
      if (hash === order[i] || hash.indexOf(order[i] + '-s') === 0) { id = order[i]; break; }
    }
    if (id) open(id, hash !== id ? hash : '');
    else if (current) close(current);
  }

  /* -----------------------------------------------------------
     Boot
     ----------------------------------------------------------- */

  function build(paths, parts) {
    var grid = el('ul', 'note-grid');
    var windows = document.createDocumentFragment();
    parts.forEach(function (html, index) {
      var note = read(html, paths[index]);
      if (!note) return;
      notes[note.id] = note;
      order.push(note.id);
      grid.appendChild(buildCard(note));
      windows.appendChild(buildWindow(note));
    });
    if (!order.length) throw new Error('No notes could be read.');
    container.textContent = '';
    container.appendChild(grid);
    document.body.appendChild(windows);
  }

  function load() {
    return fetch('tim-posts/posts.json')
      .then(function (response) {
        if (!response.ok) throw new Error('The note index could not be loaded.');
        return response.json();
      })
      .then(function (paths) {
        return Promise.all(paths.map(function (path) {
          return fetch(path).then(function (response) {
            if (!response.ok) throw new Error('A note could not be loaded: ' + path);
            return response.text();
          });
        })).then(function (parts) { build(paths, parts); });
      })
      .catch(function (error) {
        var message = el('p', 'reading-error', 'The notes could not be opened here. The original files are available below.');
        container.insertBefore(message, container.firstChild);
        console.error('Failed to load Thinking in Measures posts:', error);
      });
  }

  window.addEventListener('popstate', follow);
  window.addEventListener('resize', function () {
    if (current) markScrollable(current.dialog);
  });

  load().then(function () {
    ready();
    if (window.__chalkRefresh) window.__chalkRefresh();

    /* An address is honoured once the mathematics is set, so a section
       is where the link says it is. If MathJax never arrives, the note
       still opens. */
    var arrived = false;
    var arrive = function () {
      if (arrived) return;
      arrived = true;
      markScrollable(document);
      follow();
    };
    var tries = 0;
    (function wait() {
      if (window.__timMathReady) Promise.resolve(window.__timMathReady).then(arrive, arrive);
      else if (++tries > 60) arrive();
      else setTimeout(wait, 100);
    })();
  });
})();
