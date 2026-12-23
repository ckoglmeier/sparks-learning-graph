// SPDX-License-Identifier: MIT
// Sparks Learning Graph explorer: search, browse and print a teaching guide for any topic.
// Plain script, no build step and no network: open index.html from disk, or mount it in your own page:
//
//   <link rel="stylesheet" href="explorer/explorer.css">
//   <div id="graph"></div>
//   <script src="explorer/sparks-graph.js"></script>
//   <script src="explorer/explorer.js"></script>
//   <script>SparksGraphExplorer.mount(document.getElementById('graph'), { data: 'explorer/data/' });</script>
//
// Options: data (folder with index.js and guides/), topic (open this topic first), syncUrl (keep ?topic= and
// ?q= in the address bar; default true for a full page), topicHref (build links to topics), heading (level for
// the guide title, default 2), onGuide(element, guide) (called after each guide is drawn, to add your own
// content such as a lesson you attach to that topic ID).
(function (root) {
  'use strict';
  const SG = root.SparksGraph;
  const esc = SG.escapeHtml;
  let uid = 0;

  function mount(el, { data = 'data/', topic = null, syncUrl = true, topicHref = null, heading = 2, graph: given = null, onGuide = null } = {}) {
    const id = 'sgx' + (++uid);
    el.classList.add('sgx');
    el.innerHTML = `<div class="sgx-loading" role="status">Loading the learning graph…</div>`;
    const ready = given ? Promise.resolve(given) : SG.openBrowser(data);
    return ready.then((graph) => start(graph), (err) => {
      el.innerHTML = `<p class="sgx-error" role="alert">The learning graph could not load from <code>${esc(data)}</code>. Check that the data folder sits next to this page. (${esc(err.message)})</p>`;
      throw err;
    });

    function start(graph) {
      const ages = []; for (let a = 3; a <= 14; a++) ages.push(a);
      el.innerHTML = `
      <form class="sgx-search" role="search" aria-label="Search the learning graph">
        <label class="sgx-q-label" for="${id}-q">Search ${graph.size.toLocaleString('en-US')} topics by idea, question or activity</label>
        <div class="sgx-row">
          <input id="${id}-q" name="q" type="search" autocomplete="off" spellcheck="true" placeholder="Try “Why do boats float?” or “fair test”" aria-describedby="${id}-status">
          <button class="sg-btn" type="submit">Search</button>
        </div>
        <div class="sgx-row sgx-filters">
          <label>Subject <select name="subject"><option value="">Any subject</option>${graph.subjects.map((s) => `<option>${esc(s)}</option>`).join('')}</select></label>
          <label>Age <select name="age"><option value="">Any age</option>${ages.map((a) => `<option value="${a}">${a}</option>`).join('')}</select></label>
          <span class="sgx-hint">Ages are guidance.</span>
        </div>
        <p class="sgx-status" id="${id}-status" role="status" aria-live="polite"></p>
      </form>
      <div class="sgx-body">
        <nav class="sgx-results" aria-label="Search results"></nav>
        <div class="sgx-guide" tabindex="-1"></div>
      </div>`;
      const form = el.querySelector('form'), input = form.q, status = el.querySelector('.sgx-status');
      const resultsEl = el.querySelector('.sgx-results'), guideEl = el.querySelector('.sgx-guide');
      const href = topicHref || ((tid) => { const u = new URL(location.href); u.search = ''; u.hash = ''; u.searchParams.set('topic', tid); return u.href; });
      let current = null, selectedActivity = null;

      function setUrl(params) {
        if (!syncUrl) return;
        const u = new URL(location.href);
        for (const k of ['topic', 'q', 'activity', 'subject', 'age']) u.searchParams.delete(k);
        for (const [k, v] of Object.entries(params)) if (v) u.searchParams.set(k, v);
        try { history.replaceState(null, '', u); } catch { /* some file:// pages refuse */ }
      }
      function filters() { return { subject: form.subject.value || null, age: form.age.value ? Number(form.age.value) : null }; }

      function showResults() {
        const q = input.value.trim(), f = filters();
        if (!q) { resultsEl.innerHTML = browse(); status.textContent = ''; return; }
        const r = graph.search(q, { ...f, limit: 12 });
        const lines = [];
        if (r.results.length) lines.push(`${r.results.length === 12 ? 'Top 12' : r.results.length} result${r.results.length > 1 ? 's' : ''} for “${esc(q)}”.`);
        if (r.note) lines.push(esc(r.note));
        status.innerHTML = lines.join(' ');
        if (!r.results.length) {
          const tries = r.suggestions.map((s) => `<li><button type="button" class="sgx-try" data-q="${esc(s)}">Search for “${esc(s)}”</button></li>`).join('');
          resultsEl.innerHTML = `<div class="sgx-empty"><p><strong>No matching topic.</strong></p><ul>${tries}${(f.subject || f.age) ? '<li><button type="button" class="sgx-try" data-clear>Clear the subject and age filters</button></li>' : ''}<li>Try a single everyday word, such as “float”, “magnet” or “fractions”.</li><li><button type="button" class="sgx-try" data-q="">Browse every topic by subject</button></li></ul></div>`;
          return;
        }
        resultsEl.innerHTML = `<ol class="sgx-list">${r.results.map(item).join('')}</ol>`;
      }
      function item(t) {
        const why = t.reasons && t.reasons.length ? t.reasons[0].field : '';
        return `<li><a class="sgx-item${t.id === current ? ' is-current' : ''}" href="${esc(href(t.id))}" data-topic="${esc(t.id)}"${t.id === current ? ' aria-current="true"' : ''}>
          <span class="sgx-name">${esc(t.name)}</span>
          <span class="sgx-meta">${esc(t.subject)} · ${t.ages && t.ages[0] != null ? `ages ${t.ages[0]}–${t.ages[1]}` : ''}${t.connected === false ? ' · no connections yet' : ''}${why === 'activity title' ? ' · activity title' : ''}</span></a></li>`;
      }
      function browse() {
        const f = filters();
        const all = graph.topics().filter((t) => (!f.subject || t.subject === f.subject) && (f.age == null || (t.ages[0] <= f.age && f.age <= t.ages[1])));
        const bySubject = new Map();
        for (const t of all.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))) {
          if (!bySubject.has(t.subject)) bySubject.set(t.subject, []);
          bySubject.get(t.subject).push(t);
        }
        // Collapsed while a guide is open, so on a phone the guide is not pushed below a long list.
        return `<details class="sgx-browse sgx-browse-all"${current ? '' : ' open'}><summary>Browse ${all.length.toLocaleString('en-US')} topics${f.subject || f.age ? ' matching the filters' : ''}</summary>${[...bySubject].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([s, list]) => `<details${bySubject.size === 1 ? ' open' : ''}><summary>${esc(s)} <span class="sgx-count">${list.length}</span></summary><ol class="sgx-list">${list.map(item).join('')}</ol></details>`).join('')}</details>`;
      }

      async function open(tid, { focus = true, act = null } = {}) {
        if (!graph.topic(tid)) { guideEl.innerHTML = `<p class="sgx-error" role="alert">No topic has the ID <code>${esc(tid)}</code>. It may have been renamed in a newer version of the graph. Search for it by name instead.</p>`; return; }
        current = tid;
        guideEl.innerHTML = `<p class="sgx-loading" role="status">Loading the teaching guide…</p>`;
        let g;
        try { g = await graph.guide(tid); } catch (err) {
          guideEl.innerHTML = `<p class="sgx-error" role="alert">This teaching guide could not load. (${esc(err.message)})</p>`; return;
        }
        if (current !== tid) return;
        const browseAll = resultsEl.querySelector('.sgx-browse-all');
        if (browseAll && !input.value.trim()) browseAll.open = false;
        draw(g, act);
        el.querySelectorAll('.sgx-item').forEach((a) => { const on = a.dataset.topic === tid; a.classList.toggle('is-current', on); if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
        if (focus) guideEl.querySelector('.sg-title')?.focus();
        if (focus && guideEl.getBoundingClientRect().top < 0) guideEl.scrollIntoView({ block: 'start' });
      }
      function draw(g, requested) {
        // Only a non-default choice belonging to this guide needs a URL parameter.
        const activity = requested && requested !== g.start && g.activities.some(a => a.id === requested)
          ? requested : null;
        selectedActivity = activity;
        setUrl({ q: input.value.trim(), subject: form.subject.value, age: form.age.value, topic: g.id, activity });
        guideEl.innerHTML = SG.renderGuide(g, { activityId: activity, topicHref: href, shareUrl: syncUrl || topicHref ? href(g.id) + (activity ? '&activity=' + encodeURIComponent(activity) : '') : '', version: graph.version, h: heading });
        guideEl.dataset.topic = g.id;
        if (onGuide) { try { onGuide(guideEl, g); } catch (err) { console.warn('onGuide failed:', err); } }
      }
      SG.bindGuide(guideEl, {
        onActivity: async (act) => {
          const g = await graph.guide(current);
          if (g.id !== current) return;
          draw(g, act);
          guideEl.querySelector('[data-activity]')?.focus();
        },
        onTopic: (tid) => open(tid),
      });

      form.addEventListener('submit', (e) => {
        e.preventDefault();
        showResults();
        const first = resultsEl.querySelector('.sgx-item');
        if (first) open(first.dataset.topic);
        else setUrl({ q: input.value.trim(), subject: form.subject.value, age: form.age.value,
          topic: current, activity: selectedActivity });
      });
      let timer = null;
      input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(showResults, 120); });
      form.subject.addEventListener('change', showResults);
      form.age.addEventListener('change', showResults);
      resultsEl.addEventListener('click', (e) => {
        const a = e.target.closest('[data-topic]');
        if (a && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); open(a.dataset.topic); return; }
        const t = e.target.closest('.sgx-try');
        if (t) { if ('clear' in t.dataset) { form.subject.value = ''; form.age.value = ''; } else input.value = t.dataset.q; showResults(); input.focus(); }
      });
      input.addEventListener('keydown', (e) => { if (e.key === 'ArrowDown') { const a = resultsEl.querySelector('.sgx-item'); if (a) { e.preventDefault(); a.focus(); } } });
      resultsEl.addEventListener('keydown', (e) => {
        const all = [...resultsEl.querySelectorAll('.sgx-item')].filter((a) => a.offsetParent), i = all.indexOf(document.activeElement);
        if (e.key === 'ArrowDown' && i >= 0 && i < all.length - 1) { e.preventDefault(); all[i + 1].focus(); }
        if (e.key === 'ArrowUp' && i >= 0) { e.preventDefault(); (i > 0 ? all[i - 1] : input).focus(); }
      });
      // Closed sections would print empty; open the useful ones while printing.
      const opened = [];
      root.addEventListener('beforeprint', () => { el.querySelectorAll('.sg-answer:not([open]), .sg-sources:not([open]), .sg-errors details:not([open])').forEach((d) => { d.open = true; opened.push(d); }); });
      root.addEventListener('afterprint', () => { while (opened.length) opened.pop().open = false; });

      const params = syncUrl ? new URLSearchParams(location.search) : new URLSearchParams();
      if (params.get('subject')) form.subject.value = params.get('subject');
      if (params.get('age')) form.age.value = params.get('age');
      if (params.get('q')) input.value = params.get('q');
      showResults();
      const first = params.get('topic') || topic || (params.get('q') ? graph.resolve(params.get('q'), filters()) : null);
      if (first) open(first, { focus: false, act: params.get('activity') });
      else guideEl.innerHTML = `<div class="sgx-welcome"><p class="sg-label">Start with a question</p><p>Search for an everyday question, such as <button type="button" class="sgx-try sgx-inline" data-q="Why do boats float?">Why do boats float?</button>, a topic, or an activity. Each topic has an activity to try, what to listen for, a common mix-up and how to respond, a fresh check and ideas for what to do next. Print or share any guide.</p></div>`;
      guideEl.addEventListener('click', (e) => { const t = e.target.closest('.sgx-try'); if (t) { input.value = t.dataset.q; form.requestSubmit(); } });
      return { graph, open, search: (q) => { input.value = q; showResults(); } };
    }
  }

  root.SparksGraphExplorer = { mount };
})(typeof globalThis !== 'undefined' ? globalThis : this);
