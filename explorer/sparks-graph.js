// SPDX-License-Identifier: MIT
// Sparks Learning Graph toolkit: search, prerequisites, activities, misconceptions and what to try next,
// plus a printable teaching guide. No network, account or build step.
//
// Works three ways:
//   <script src="sparks-graph.js"></script>          browser, including a page opened from disk
//   await import('./sparks-graph.js')               browser module (the file sets globalThis.SparksGraph)
//   const SparksGraph = require('./sparks-graph.js') Node
//
// explorer/python/sparks_graph.py implements the same search; the shared cases in explorer/tests keep them equal.
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.SparksGraph = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const FORMAT = 'sparks-graph-explorer/1';
  const WEIGHTS = [10, 9, 3, 4, 2, 1.5]; // name, alias, prompt, activity, text, misconception
  const FIELDS = ['name', 'alias', 'prompt', 'activity', 'text', 'misconception'];
  const STOPWORDS = new Set(`a about after an and any are as at be because been being but by can could did do does doing
for from get gets had has have how i if in into is it its me my of on or our should so some than that the their
them then there these they thing things this those to us was we were what when where which who why will with
would you your child children kid kids learner learners student students teach teaching learn learning
make makes made idea ideas`.split(/\s+/));

  // ---------- text ----------
  function normalize(text) {
    return String(text ?? '').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-z0-9]+/g, ' ').trim();
  }
  function stem(w) {
    if (w === 'caring' || w === 'cared') return 'care'; // not “car”
    if (w.length <= 3) return w;
    if (w.endsWith('ies') && w.length > 4) return w.slice(0, -3) + 'y';
    for (const suf of ['ing', 'ed']) {
      if (w.endsWith(suf) && w.length - suf.length >= 3) {
        w = w.slice(0, -suf.length);
        if (w.length >= 4 && w[w.length - 1] === w[w.length - 2] && !'lsz'.includes(w[w.length - 1])) w = w.slice(0, -1);
        return w;
      }
    }
    for (const suf of ['sses', 'shes', 'ches', 'xes', 'zes']) if (w.endsWith(suf)) return w.slice(0, -2);
    if (w.endsWith('s') && !w.endsWith('ss') && !w.endsWith('us') && !w.endsWith('is')) return w.slice(0, -1);
    return w;
  }
  function tokens(text) {
    return normalize(text).split(' ').filter((w) => w.length > 1 && !STOPWORDS.has(w)).map(stem);
  }
  function shardOf(id, shards = 256) {
    let h = 0x811c9dc5;
    for (const b of new TextEncoder().encode(id)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; }
    return h % shards;
  }
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  const round3 = (x) => Math.floor(x * 1000 + 0.5) / 1000;
  function distance(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return max + 1;
    let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = cur;
    }
    return prev[b.length];
  }

  // Read the one-line JSON payload of a SparksGraphData file (see tools/build_explorer_data.py).
  function parseContainer(text) {
    const lines = String(text).split('\n');
    if (lines.length < 4 || lines[1] !== 'SparksGraphData.receive(' || lines[3] !== ');') throw new Error('Not a SparksGraphData file');
    return JSON.parse(lines[2]);
  }

  // ---------- the graph ----------
  function create(index, { loadShard } = {}) {
    if (!index || index.version?.format !== FORMAT) throw new Error('Unsupported index format: ' + index?.version?.format);
    const topics = new Map(), pre = new Map(), next = new Map(), df = new Map();
    for (const t of index.topics) {
      const sets = t.f.map((f) => new Set(f ? f.split(' ') : []));
      const entry = { ...t, sets, phrases: t.ph.slice(1).map((p) => [...new Set(tokens(p))]) };
      topics.set(t.id, entry); pre.set(t.id, []); next.set(t.id, []);
      for (const w of new Set(sets.flatMap((s) => [...s]))) df.set(w, (df.get(w) || 0) + 1);
    }
    for (const [to, from, strength, reason] of index.edges) {
      const e = { to, from, strength: strength === 'h' ? 'needed' : 'helpful', reason };
      pre.get(to).push(e); next.get(from).push(e);
    }
    const shardCache = new Map();
    const version = index.version;

    function brief(t) {
      return { id: t.id, name: t.n, subject: t.s, domain: t.d, ages: t.a, connected: t.c, sparks: t.sp };
    }
    function topic(id) { const t = topics.get(id); return t ? brief(t) : null; }
    function linkList(list, key) {
      return list.map((e) => ({ id: e[key], name: topics.get(e[key]).n, strength: e.strength, reason: e.reason }))
        .sort((a, b) => cmp(a.strength !== 'needed', b.strength !== 'needed') || cmp(a.name, b.name) || cmp(a.id, b.id));
    }
    const prerequisites = (id) => (pre.has(id) ? linkList(pre.get(id), 'from') : null);
    const whatNext = (id) => (next.has(id) ? linkList(next.get(id), 'to') : null);

    function suggest(qt) {
      const out = [];
      for (const q of qt) {
        if (df.has(q)) { out.push(q); continue; }
        const max = q.length >= 6 ? 2 : 1;
        let best = null;
        for (const [w, n] of df) {
          if (w.length < 3) continue;
          const d = distance(q, w, max);
          if (d <= max && (!best || d < best.d || (d === best.d && (n > best.n || (n === best.n && w < best.w))))) best = { w, d, n };
        }
        out.push(best ? best.w : null);
      }
      return out.some((w, i) => w && w !== qt[i]) ? [out.filter(Boolean).join(' ')] : [];
    }

    // search(query, {subject, age, limit}) → {query, terms, results, note, suggestions, version}
    function search(query, { subject = null, age = null, limit = 10 } = {}) {
      const norm = normalize(query);
      const qt = [...new Set(tokens(query))];
      const base = { query: String(query ?? ''), terms: qt, results: [], ambiguous: false, note: null, suggestions: [], version: version.dataset };
      if (!qt.length) return { ...base, note: norm ? 'Every word in that search is very common. Add the idea you are looking for, such as “floating” or “fair test”.' : 'Type a word or a question.' };
      const weights = qt.map((q) => 1 + 50 / ((df.get(q) || 0) + 5));
      let total = 0;
      for (const w of weights) total += w;
      const hits = [];
      const hitTerms = new Set();
      for (const t of topics.values()) {
        if (subject && t.s !== subject) continue;
        if (age != null && !(t.a[0] <= age && age <= t.a[1])) continue;
        let matched = 0, score = 0, named = 0, namedWords = 0;
        const reasons = [];
        // A reviewed phrase names the topic only when all its words are in the search: “rolling dice” is not “rolling stops”.
        const phraseWords = new Set(t.phrases.filter((p) => p.every((w) => qt.includes(w))).flat());
        qt.forEach((q, i) => {
          let best = 0, field = -1;
          for (let f = 0; f < 6; f++) {
            const words = t.sets[f];
            let w = 0;
            if (words.has(q)) w = WEIGHTS[f];
            else if (q.length >= 4) { for (const x of words) if (x.length >= 4 && (x.startsWith(q) || q.startsWith(x))) { w = WEIGHTS[f] * 0.5; break; } }
            if (w > best) { best = w; field = f; }
          }
          if (best > 0) { matched++; score += best * weights[i]; if (field === 0 || phraseWords.has(q)) { named += weights[i]; namedWords++; } reasons.push({ term: q, field: FIELDS[field] }); hitTerms.add(q); }
        });
        let bonus = 0, exact = false;
        if (norm === t.ph[0]) { bonus = 1000; exact = true; reasons.unshift({ term: norm, field: 'exact name' }); }
        else if (t.ph.indexOf(norm, 1) > 0) { bonus = 500; reasons.unshift({ term: norm, field: 'reviewed phrase' }); }
        else if (t.at.includes(norm)) { bonus = 300; reasons.unshift({ term: norm, field: 'activity title' }); }
        else if (norm.includes(' ') && t.ph[0].includes(norm)) bonus = 50;
        else if (norm.includes(' ') && t.ph.slice(1).some((p) => p.includes(norm))) bonus = 40;
        if (!matched && !bonus) continue;
        if (bonus >= 300) matched = qt.length;
        // Direct: the topic's name or reviewed phrases cover half the words of the search, or a third of it by how
        // telling each word is. One common word is not enough: “slow” alone does not make a question about a bike
        // slowing down a question about Fast & Slow Earth Changes.
        const direct = bonus > 0 || namedWords * 2 >= qt.length || named * 3 >= total;
        hits.push({ t, matched, score: score + bonus, reasons, exact, strong: bonus >= 300, direct, named: bonus > 0 || reasons.some((r) => r.field === 'name' || r.field === 'alias') });
      }
      // When some topics are named for the search, leave out ones that only mention part of it in passing.
      if (hits.some((h) => h.direct)) for (let i = hits.length - 1; i >= 0; i--) if (!hits[i].named && hits[i].matched < qt.length) hits.splice(i, 1);
      hits.sort((a, b) => b.direct - a.direct || b.matched - a.matched || b.score - a.score || a.t.a[0] - b.t.a[0] || cmp(a.t.n, b.t.n) || cmp(a.t.id, b.t.id));
      const results = hits.slice(0, limit).map((h) => ({ ...brief(h.t), score: round3(h.score), matched: h.matched, of: qt.length, exact: h.exact, direct: h.direct, reasons: h.reasons }));
      const out = { ...base, results };
      if (!results.length) {
        out.suggestions = suggest(qt);
        out.note = (subject || age != null) ? 'Nothing matches with these filters. Try clearing the subject or age.' : 'No topic matches that search.';
      } else {
        const missed = qt.filter((q) => !hitTerms.has(q));
        if (missed.length) out.note = `No topic mentions “${missed.join('”, “')}”. Showing matches for the other words.`;
        const [a, b] = hits;
        if (b && !a.strong && a.direct === b.direct && a.matched === b.matched && b.score >= 0.85 * a.score && a.t.s !== b.t.s) {
          out.ambiguous = true;
          out.note = (out.note ? out.note + ' ' : '') + `This matches ideas in ${a.t.s} and ${b.t.s}. Choose the one you mean, or filter by subject.`;
        }
      }
      return out;
    }
    function resolve(query, opts) { const r = search(query, { ...opts, limit: 1 }).results[0]; return r ? r.id : null; }

    async function guide(id) {
      if (!topics.has(id)) return null;
      const n = shardOf(id, index.shards);
      if (!shardCache.has(n)) {
        if (!loadShard) throw new Error('No loadShard function: guides need the files in data/guides/');
        shardCache.set(n, Promise.resolve(loadShard(n)).catch((e) => { shardCache.delete(n); throw e; }));
      }
      const shard = await shardCache.get(n);
      return shard.guides[id] || null;
    }
    async function activities(id) {
      const g = await guide(id);
      return g && g.activities.map((a) => ({ ...a, start: a.id === g.start }));
    }
    async function misconceptions(id) { const g = await guide(id); return g && g.misconceptions; }

    return { version, attribution: index.attribution, subjects: index.subjects, size: topics.size,
      topic, topics: () => [...topics.values()].map(brief), search, resolve, prerequisites, whatNext,
      guide, activities, misconceptions };
  }

  // ---------- loading ----------
  // Browser: each data file calls SparksGraphData.receive(payload) when its <script> runs.
  function scriptLoader(base) {
    const g = typeof globalThis !== 'undefined' ? globalThis : window;
    const queue = [];
    g.SparksGraphData = g.SparksGraphData || {};
    g.SparksGraphData.receive = (payload) => { const w = queue.shift(); if (w) w.resolve(payload); };
    let chain = Promise.resolve();
    return (path) => (chain = chain.then(() => new Promise((resolve, reject) => {
      const s = document.createElement('script');
      const waiter = { resolve: (p) => { s.remove(); resolve(p); } };
      queue.push(waiter);
      s.src = base + path; s.async = true;
      s.onerror = () => { queue.splice(queue.indexOf(waiter), 1); s.remove(); reject(new Error('Could not load ' + base + path)); };
      document.head.append(s);
    })));
  }
  async function openBrowser(base) {
    base = base.endsWith('/') ? base : base + '/';
    const load = scriptLoader(base);
    const index = await load('index.js');
    return create(index, { loadShard: (n) => load(`guides/g${String(n).padStart(3, '0')}.js`) });
  }
  // Node: openFolder('path/to/explorer/data')
  function openFolder(dir) {
    // Works whether this file was loaded with require() or import (a package with "type": "module").
    const load = (m) => (typeof require === 'function' ? require(m) : process.getBuiltinModule(m));
    const fs = load('fs'), path = load('path');
    const read = (p) => parseContainer(fs.readFileSync(path.join(dir, p), 'utf8'));
    return create(read('index.js'), { loadShard: (n) => read(`guides/g${String(n).padStart(3, '0')}.js`) });
  }

  // ---------- teaching guide ----------
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const agesText = (a) => (a && a[0] != null ? `Suggested ages ${a[0]}–${a[1]}` : '');
  const list = (items, cls = '') => (items && items.length ? `<ul${cls ? ` class="${cls}"` : ''}>${items.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '');

  // Source steps, assessment prompts and probes mix directions with answers.
  // Only independently worded questions go on the learner's sheet. Keep the
  // complete original lesson together on the adult pages, including in print.
  const paperDrop = 'activity_32b968dacf242c464eaff780';
  const activityQuestions = new Map([
    [paperDrop, 'If you drop two identical sheets of paper from the same height, one flat and one crumpled into a ball, could they land together? Which do you think will land first, if either? Explain your guess before trying it.'],
    ['activity_108be9895bac5c6d49605364', 'If you widen the falling object in the simulation, what do you think will happen to the arrows as it falls? Sketch your prediction, then run the simulation.'],
    ['activity_53006d6ac35d2927ac9bfe98', 'Which parachute do you think will take longest to land? Put them in order and draw an arrow to show which way the air pushes.'],
    ['activity_b72eec7389162ecbc8e4b1e1', 'How would you change a parachute to slow a fall? Would the same change help on the Moon? Explain why.'],
    ['activity_56a1511768c0391d8f96ab99', 'How would you simplify 4a − b + 2a? Circle the terms you would combine. How could you check that your new expression has the same value?'],
    ['activity_97977192d4bc3b36826de182', 'Draw the missing wing of a butterfly on squared paper. Where should the other wingtip go? How could you check your drawing with a fold?'],
    ['activity_bc7016b97a604d9e', 'Which of the models do you think can tilt farther before it tips? Sketch your choice and explain how you would compare them.'],
    ['activity_dc2bdb5f448b4cd3', 'Two ramps reach the same height. Which do you think will need a harder push? Which way will you travel farther?'],
    ['activity_f5ace8024b884fca', 'Compare a machine that controls its depth with a door sensor that plays a tune. What does each measure, and what happens to that measurement after the machine acts?'],
    ['activity_58d6ae97f4893fba1bdb0c4e', 'How could you tell whether a toy car rolls farther on a rough or a smooth ramp? Plan two runs and mark what you will keep the same.'],
    ['activity_aab213a4e34722fc', 'You have ten tokens. The trip out costs two, the job three and the trip home three. Can you keep two spare? What if the trip home costs four? Show both plans.'],
    ['activity_714f35f64865683b', 'Your adult will shape the same piece of material into a lump and then a bowl. What do you think each shape will do in water? Draw both guesses before you watch.'],
    ['activity_e62607791926323c', 'Does every bowl float? How could you test your idea?']
  ]);
  const reflection = new Map([
    ['Science', ['What do you expect to observe? Draw or describe it before you try.', 'Record what you noticed. What could you change to test your idea again?']],
    ['Mathematics', ['What would you try first? Sketch a model or make an estimate.', 'Show your working. How could you check your result a different way?']],
    ['English', ['What idea do you want to share? Choose words or a picture to show it.', 'Which words helped you most? Try explaining the idea another way.']],
    ['History', ['What do you think happened? Name one clue you could look for.', 'Which clue supports your idea? What would you still like to find out?']],
    ['Geography', ['What pattern do you expect to find? Draw or describe it.', 'Which features helped you decide? Compare two places.']],
    ['Computing', ['What do you think will happen if you follow the steps in order?', 'Trace what happened. Change one step and predict the result.']],
    ['Personal & Social Development', ['Think of a made-up situation. What choices might someone have?', 'How might each choice affect someone else? You can use imaginary people.']]
  ]);

  // renderGuide(guide, {activityId, topicHref(id), shareUrl, version, headingLevel}) → HTML string.
  // Learner-facing material comes first; answers and adult notes sit in a separate section that prints on its own page.
  function renderGuide(g, { activityId = null, topicHref = (id) => '?topic=' + encodeURIComponent(id), shareUrl = '', version = null, controls = true, h = 2 } = {}) {
    const H = (n) => `h${Math.min(6, h + n)}`;
    const acts = g.activities;
    const act = acts.find((a) => a.id === activityId) || acts.find((a) => a.id === g.start) || null;
    const [before, after] = reflection.get(g.subject) || [
      'What would you like to find out? Show your first idea with words or a drawing.',
      'What did you try? Show one thing you would do again or change.'
    ];
    const prompt = activityQuestions.get(act?.id) || before;
    const sourceName = new Map(g.sources.map((s, i) => [s.id, i + 1]));
    const link = (l) => `<li><a href="${esc(topicHref(l.id))}" data-topic="${esc(l.id)}">${esc(l.name)}</a> <span class="sg-tag sg-${l.strength}">${{ needed: 'Needed first', helpful: 'Helpful', related: 'Related' }[l.strength] || 'Helpful'}</span>${l.reason ? `<span class="sg-reason">${esc(l.reason)}</span>` : ''}</li>`;
    const tags = (a) => [a.screen && 'Mentions a digital tool', a.missing && 'Refers to files not included', a.prepared && 'Adult prepares materials first'].filter(Boolean)
      .map((t) => `<span class="sg-tag sg-warn">${t}</span>`).join(' ');
    const notes = [];
    if (g.review) notes.push(`<div class="sg-review"><p class="sg-label">Reviewed starting point</p><p>${esc(g.review.note)}</p></div>`);
    for (const f of g.flags) notes.push(`<p class="sg-flag" data-flag="${esc(f.code)}">${esc(f.note)}</p>`);
    const discussion = !g.start ? `<option value=""${act ? '' : ' selected'}>Discussion</option>` : '';
    const switcher = controls && (acts.length > 1 || (acts.length === 1 && !g.start)) ? `<label class="sg-switch no-print">Choose an activity <select data-activity>${discussion}${acts.map((a, i) => `<option value="${esc(a.id)}"${act && a.id === act.id ? ' selected' : ''}>${i + 1}. ${esc(a.title)}${a.screen ? ' (digital tool)' : ''}${a.missing ? ' (files not included)' : ''}</option>`).join('')}</select></label>` : '';
    const mainErr = g.misconceptions[0];
    const actions = controls ? `<div class="sg-actions no-print"><button type="button" class="sg-btn" data-guide-print>Print this guide</button> ${shareUrl ? `<button type="button" class="sg-btn sg-quiet" data-guide-share data-url="${esc(shareUrl)}">Share link</button>` : ''} <span class="sg-status" role="status" aria-live="polite"></span></div>` : '';

    return `<article class="sg-guide" data-topic-id="${esc(g.id)}">
<div class="sg-head">
  <p class="sg-eyebrow">${esc(g.subject)} · ${esc(g.domain)}${agesText(g.ages) ? ` · <span title="Ages are guidance, not a requirement">${agesText(g.ages)}</span>` : ''}</p>
  <${H(0)} class="sg-title" tabindex="-1">${esc(g.name)}</${H(0)}>
  ${actions}
</div>
<section class="sg-learner" aria-labelledby="sg-try-${esc(g.id)}">
  <${H(1)} id="sg-try-${esc(g.id)}">Try it together</${H(1)}>
  <p>Ask an adult to introduce ${act ? `activity ${acts.indexOf(act)+1}` : 'the topic'} from the adult guide. Write or draw your first idea here.</p>
  <div class="sg-ask"><p class="sg-label">Before you start</p>
    <p>${esc(prompt)}</p></div>
  <div class="sg-writing" aria-hidden="true"></div>
  <p class="sg-label">After you try</p>
  <p>${esc(after)}</p>
  <div class="sg-writing" aria-hidden="true"></div>
</section>
<section class="sg-adult" aria-labelledby="sg-adult-${esc(g.id)}">
  <${H(1)} id="sg-adult-${esc(g.id)}">For the adult</${H(1)}>
  <p class="sg-desc">${esc(g.description)}</p>
  ${notes.join('\n')}
  ${switcher}
  ${act ? `<div class="sg-activity" data-activity-id="${esc(act.id)}">
    <p class="sg-label">Activity ${acts.indexOf(act)+1}</p>
    <${H(2)}>${esc(act.title)}</${H(2)}> ${tags(act)}
    <p>Read through the steps first. Give the learner the task in your own words and save explanations until they have tried it.</p>
    <ol>${act.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>
  </div>` : '<div class="sg-discussion"><p class="sg-label">Discussion</p><p>Start with a conversation about the topic. Ask what the learner already knows and what they would like to find out.</p></div>'}
  ${g.predict ? `<div class="sg-prediction"><p class="sg-label">${g.id === 'mt_Y9k86G8BBT' && act?.id !== paperDrop ? 'Optional paper comparison' : 'Discuss their prediction'}</p><p>${esc(g.predict)}</p></div>` : ''}
  ${g.question ? `<p class="sg-label">Learning goal</p><p>${esc(g.question)}</p>` : ''}
  ${g.check.probe.length ? `<p class="sg-label">Questions and coaching notes</p>${list(g.check.probe)}` : ''}
  ${act ? `<${H(2)}>What to listen for</${H(2)}><p>${esc(act.insight)}</p>` : ''}
  ${g.evidence.length ? `<p class="sg-label">Signs they understand</p>${list(g.evidence)}` : ''}
  ${act && act.feedback.length ? `<p class="sg-label">How to respond during the activity</p>${list(act.feedback)}` : ''}
  ${g.misconceptions.length ? `<${H(2)}>If they say…</${H(2)}><dl class="sg-errors">${g.misconceptions.map((e, i) => `<div class="sg-error${i ? ' sg-more' : ''}"><dt>“${esc(e.pattern)}”</dt>${e.revealedBy ? `<dd><span class="sg-label">You might notice</span> ${esc(e.revealedBy)}</dd>` : ''}<dd><span class="sg-label">Try</span> ${esc(e.response)}</dd>${e.revisit ? `<dd><span class="sg-label">Revisit</span> <a href="${esc(topicHref(e.revisit.id))}" data-topic="${esc(e.revisit.id)}">${esc(e.revisit.name)}</a></dd>` : ''}</div>`).join('')}</dl>` : ''}
  ${g.otherMisconceptions.length ? `<details class="sg-details"><summary>Other ideas children often have</summary>${list(g.otherMisconceptions)}</details>` : ''}
  <${H(2)}>Check with a fresh task</${H(2)}>
  <p>${esc(g.check.task)}</p>
  <details class="sg-details sg-answer" open><summary>Answer guide</summary><p>${esc(g.check.answer)}</p>${g.check.why ? `<p class="sg-muted">${esc(g.check.why)}</p>` : ''}${g.check.levels ? `<dl class="sg-levels">${['gap', 'partial', 'full'].filter((k) => g.check.levels[k]).map((k) => `<dt>${{ gap: 'Not yet', partial: 'Getting there', full: 'Secure' }[k]}</dt><dd>${esc(g.check.levels[k])}</dd>`).join('')}</dl>` : ''}</details>
  <${H(2)}>What it builds on</${H(2)}>
  ${g.background.length ? `<ul class="sg-links">${g.background.map(link).join('')}</ul>` : '<p class="sg-muted">No earlier ideas are recorded for this topic.</p>'}
  <${H(2)}>What to try next</${H(2)}>
  ${g.next.length ? `<p class="sg-muted">Suggestions, not a fixed order.</p><ul class="sg-links">${g.next.slice(0, 6).map(link).join('')}</ul>${g.next.length > 6 ? `<details class="sg-details"><summary>${g.next.length - 6} more</summary><ul class="sg-links">${g.next.slice(6).map(link).join('')}</ul></details>` : ''}` : (g.related && g.related.length ? `<p class="sg-muted">No next step is recorded for this idea yet. These ideas build on the same background, so they are good neighbours to explore:</p><ul class="sg-links">${g.related.map(link).join('')}</ul>` : '<p class="sg-muted">No follow-on ideas are recorded yet.</p>')}
  ${acts.length > 1 ? `<details class="sg-details sg-other-acts"><summary>All ${acts.length} recorded activities</summary><ol>${acts.map((a) => `<li><strong>${esc(a.title)}</strong> ${tags(a)}${list(a.steps)}</li>`).join('')}</ol></details>` : ''}
  ${g.tips.length ? `<details class="sg-details"><summary>Teaching tips</summary>${list(g.tips)}</details>` : ''}
  <details class="sg-details sg-sources"><summary>Limits, sources and credit</summary>
    ${g.limits.length ? `<p class="sg-label">Limits</p>${list(g.limits)}` : ''}
    ${g.notes.length ? `<p class="sg-label">Review notes</p>${list(g.notes)}` : ''}
    <p class="sg-label">Sources</p><ol>${g.sources.map((s) => `<li>${s.url ? `<a href="${esc(s.url)}" rel="noopener">${esc(s.title)}</a>` : esc(s.title)}${s.claim ? `<span class="sg-reason">${esc(s.claim)}</span>` : ''}</li>`).join('')}</ol>
    <p class="sg-muted">Record confidence: ${esc(g.confidence || 'not stated')}. ${g.credit ? esc(g.credit) + '. ' : ''}${g.sparks ? 'Sparks &amp; Sprockets addition.' : 'From Marble Skill Taxonomy.'} Ages are guidance. A completed activity shows what a learner did, not that they have mastered the idea.</p>
  </details>
</section>
<footer class="sg-foot"><p>Sparks Learning Graph${version ? ` · data ${esc(version.dataset)}` : ''} · topic <code>${esc(g.id)}</code>. Built on Marble Skill Taxonomy (v1), © Generative Spark, Inc. (Marble). Database ODbL 1.0, learning content CC BY-SA 4.0. Extended by Sparks &amp; Sprockets; not endorsed by Marble.${shareUrl ? ` <span class="sg-print-url">${esc(shareUrl)}</span>` : ''}</p></footer>
</article>`;
  }

  // Wire the guide's buttons (print, share, activity choice) inside a container. onActivity(id) re-renders.
  function bindGuide(container, { onActivity, onTopic } = {}) {
    container.addEventListener('change', (e) => { if (e.target.matches('[data-activity]')) onActivity?.(e.target.value); });
    container.addEventListener('click', async (e) => {
      // The guide container also carries data-topic. Only intercept its topic links.
      const t = e.target.closest('a[data-topic]');
      if (t && onTopic && !e.defaultPrevented && e.button === 0 && !e.altKey && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); onTopic(t.dataset.topic); return; }
      if (e.target.closest('[data-guide-print]')) { window.print(); return; }
      const share = e.target.closest('[data-guide-share]');
      if (share) {
        const url = new URL(share.dataset.url || location.href, document.baseURI).href, status = container.querySelector('.sg-status');
        const title = container.querySelector('.sg-title')?.textContent || document.title;
        try {
          if (navigator.share && matchMedia('(pointer: coarse)').matches) { await navigator.share({ title, url }); return; }
          await navigator.clipboard.writeText(url);
          if (status) status.textContent = 'Link copied.';
        } catch { if (status) status.textContent = 'Copy this link: ' + url; }
      }
    });
  }

  return { FORMAT, FIELDS, normalize, stem, tokens, shardOf, parseContainer, create, openBrowser, openFolder, renderGuide, bindGuide, escapeHtml: esc };
});
