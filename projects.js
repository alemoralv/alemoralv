/* ==============================================================
   projects.js — projects as cards that open a window

   The homepage lists each project as a title and its documents.
   This turns every entry into a card; pressing one opens a window
   that shows the document itself, with a tab per document.

   Nothing is invented: titles, labels and links are read from the
   list already in the page, which stays as it is without JavaScript.
   A document that has not been published says so instead of failing.
   ============================================================== */
(function () {
  'use strict';

  var list = document.querySelector('#projects ul.project-list');
  if (!list || !window.HTMLDialogElement) return;

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  /* A phone shows a PDF better in its own viewer than in a frame. */
  var roomy = window.matchMedia('(min-width: 760px)');
  var projects = {};
  var order = [];
  var current = null;
  var closeTimer = 0;
  var known = {};

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function slug(text) {
    return 'project-' + text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  }

  function read(item) {
    var title = item.querySelector('strong');
    if (!title) return null;
    var docs = Array.prototype.map.call(item.querySelectorAll('a[href]'), function (link) {
      return { label: link.textContent.trim().replace(/^\[|\]$/g, ''), href: link.getAttribute('href') };
    });
    if (!docs.length) return null;
    var name = title.textContent.trim();
    return { id: slug(name), title: name, docs: docs };
  }

  /* -----------------------------------------------------------
     The card
     ----------------------------------------------------------- */

  function buildCard(project) {
    var item = el('li', 'project-grid-item');
    var card = el('a', 'project-card');
    card.href = '#' + project.id;
    card.setAttribute('aria-haspopup', 'dialog');
    card.appendChild(el('span', 'project-card-title', project.title));
    var foot = el('span', 'project-card-foot');
    foot.appendChild(el('span', 'project-card-docs', project.docs.map(function (doc) { return doc.label; }).join(' · ')));
    var more = el('span', 'project-card-more');
    more.setAttribute('aria-hidden', 'true');
    foot.appendChild(more);
    card.appendChild(foot);
    card.addEventListener('click', function (event) {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button) return;
      event.preventDefault();
      open(project.id);
      history.pushState({ project: project.id }, '', '#' + project.id);
    });
    item.appendChild(card);
    project.card = card;
    return item;
  }

  /* -----------------------------------------------------------
     The window
     ----------------------------------------------------------- */

  function available(href) {
    if (!(href in known)) {
      known[href] = fetch(href, { method: 'HEAD' }).then(
        function (response) {
          var type = response.headers.get('content-type') || '';
          return response.ok && type.indexOf('text/html') === -1;
        },
        function () { return true; }
      );
    }
    return known[href];
  }

  function show(project, index) {
    var doc = project.docs[index];
    project.shown = index;
    project.tabs.forEach(function (tab, i) {
      tab.setAttribute('aria-selected', i === index ? 'true' : 'false');
      tab.tabIndex = i === index ? 0 : -1;
    });
    project.openLink.href = doc.href;
    project.openLink.hidden = true;
    project.stage.textContent = '';
    project.stage.classList.remove('is-missing');

    available(doc.href).then(function (ok) {
      if (project.shown !== index || !project.dialog.open) return;
      if (!ok) {
        project.stage.classList.add('is-missing');
        project.stage.appendChild(el('p', 'project-missing-title', 'This document is not published yet.'));
        project.stage.appendChild(el('p', 'project-missing-text', project.title + ' (' + doc.label + ') will appear here once it is uploaded.'));
        return;
      }
      project.openLink.hidden = false;
      if (roomy.matches) {
        var frame = el('iframe', 'project-frame');
        frame.title = project.title + ', ' + doc.label;
        frame.src = doc.href + '#view=FitH';
        project.stage.appendChild(frame);
      } else {
        var big = el('a', 'project-open-big', 'Open ' + doc.label + ' (PDF)');
        big.href = doc.href;
        big.target = '_blank';
        big.rel = 'noopener';
        project.stage.appendChild(big);
      }
    });
  }

  function buildWindow(project) {
    var dialog = el('dialog', 'note-window project-window');
    dialog.id = project.id;
    dialog.setAttribute('aria-labelledby', project.id + '-title');

    var bar = el('div', 'note-window-bar');
    bar.appendChild(el('span', 'note-window-where', 'Projects'));
    var close = el('button', 'note-window-close');
    close.type = 'button';
    close.setAttribute('aria-label', 'Close project');
    close.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    close.addEventListener('click', requestClose);
    bar.appendChild(close);

    var body = el('div', 'project-window-body');
    var head = el('header', 'project-window-head');
    var title = el('h2', 'project-window-title', project.title);
    title.id = project.id + '-title';
    head.appendChild(title);

    var controls = el('div', 'project-window-controls');
    var tablist = el('div', 'project-tabs');
    tablist.setAttribute('role', 'tablist');
    tablist.setAttribute('aria-label', 'Documents');
    project.tabs = project.docs.map(function (doc, index) {
      var tab = el('button', 'project-tab', doc.label);
      tab.type = 'button';
      tab.setAttribute('role', 'tab');
      tab.addEventListener('click', function () { show(project, index); });
      tab.addEventListener('keydown', function (event) {
        var step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
        if (!step) return;
        var next = (index + step + project.docs.length) % project.docs.length;
        show(project, next);
        project.tabs[next].focus();
      });
      tablist.appendChild(tab);
      return tab;
    });
    controls.appendChild(tablist);
    var openLink = el('a', 'project-open', 'Open in a new tab');
    openLink.target = '_blank';
    openLink.rel = 'noopener';
    controls.appendChild(openLink);
    head.appendChild(controls);
    body.appendChild(head);

    var stage = el('div', 'project-stage');
    stage.setAttribute('role', 'tabpanel');
    body.appendChild(stage);

    dialog.appendChild(bar);
    dialog.appendChild(body);

    dialog.addEventListener('cancel', function (event) {
      event.preventDefault();
      requestClose();
    });
    dialog.addEventListener('click', function (event) {
      if (event.target === dialog) requestClose();
    });

    project.dialog = dialog;
    project.stage = stage;
    project.openLink = openLink;
    return dialog;
  }

  /* -----------------------------------------------------------
     Opening and closing: the same rules as a note's window
     ----------------------------------------------------------- */

  function anchor(project) {
    var dialog = project.dialog;
    var card = project.card.getBoundingClientRect();
    var left = (window.innerWidth - dialog.offsetWidth) / 2;
    var top = (window.innerHeight - dialog.offsetHeight) / 2;
    var x = Math.max(0, Math.min(dialog.offsetWidth, card.left + card.width / 2 - left));
    var y = Math.max(0, Math.min(dialog.offsetHeight, card.top + card.height / 2 - top));
    dialog.style.transformOrigin = x.toFixed(1) + 'px ' + y.toFixed(1) + 'px';
  }

  function settle(project) {
    clearTimeout(closeTimer);
    closeTimer = 0;
    project.dialog.classList.remove('is-open');
    if (project.dialog.open) project.dialog.close();
    project.stage.textContent = '';
    if (current === project) current = null;
  }

  function open(id) {
    var project = projects[id];
    if (!project) return;
    if (current && current !== project) settle(current);
    clearTimeout(closeTimer);
    closeTimer = 0;
    if (!project.dialog.open) {
      project.dialog.showModal();
      anchor(project);
      show(project, 0);
      void project.dialog.offsetWidth;
    }
    project.dialog.classList.add('is-open');
    current = project;
  }

  function close(project) {
    if (!project || !project.dialog.open) return;
    anchor(project);
    project.dialog.classList.remove('is-open');
    clearTimeout(closeTimer);
    closeTimer = setTimeout(function () { settle(project); }, reduceMotion.matches ? 160 : 300);
  }

  function requestClose() {
    if (!current) return;
    if (history.state && history.state.project) {
      history.back();
    } else {
      close(current);
      history.replaceState(null, '', location.pathname + location.search);
    }
  }

  function follow() {
    var id = '';
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (e) { id = ''; }
    if (projects[id]) open(id);
    else if (current) close(current);
  }

  /* -----------------------------------------------------------
     Boot
     ----------------------------------------------------------- */

  var grid = el('ul', 'project-grid');
  var windows = document.createDocumentFragment();
  Array.prototype.forEach.call(list.children, function (item) {
    var project = read(item);
    if (!project || projects[project.id]) return;
    projects[project.id] = project;
    order.push(project.id);
    grid.appendChild(buildCard(project));
    windows.appendChild(buildWindow(project));
  });
  if (!order.length) return;

  list.hidden = true;
  list.parentNode.insertBefore(grid, list);
  document.body.appendChild(windows);

  window.addEventListener('popstate', follow);
  if (projects[location.hash.slice(1)]) follow();
  if (window.__chalkRefresh) window.__chalkRefresh();
})();
