// SPDX-License-Identifier: MIT
// Run: node --test explorer/tests/
const test = require('node:test');
const assert = require('node:assert');
const path = require('path');
const SparksGraph = require('../sparks-graph.js');

const graph = SparksGraph.openFolder(path.join(__dirname, '..', 'data'));
const { cases } = require('./search-cases.json');

test('shared search cases', () => {
  for (const c of cases) {
    const r = graph.search(c.query, { subject: c.subject || null, age: c.age ?? null });
    const ids = r.results.map((x) => x.id);
    if (c.empty) { assert.deepStrictEqual(ids, [], c.query); assert.ok(r.note, c.query); }
    if (c.first) assert.strictEqual(ids[0], c.first, c.query);
    if (c.top) assert.deepStrictEqual(ids.slice(0, c.top.length), c.top, c.query);
    for (const a of c.absent || []) assert.ok(!ids.includes(a), c.query);
    if (c.suggestion) assert.ok(r.suggestions.includes(c.suggestion), c.query);
    if (c.noteIncludes) assert.ok(r.note.includes(c.noteIncludes), c.query);
    if (c.notAmbiguous) assert.strictEqual(r.ambiguous, false, c.query);
    if ('connected' in c) assert.strictEqual(r.results[0].connected, c.connected, c.query);
  }
});

test('every topic is found by its own name; unique names come first', () => {
  const count = new Map();
  const key = (t) => SparksGraph.normalize(t.name);
  for (const t of graph.topics()) count.set(key(t), (count.get(key(t)) || 0) + 1);
  const misses = graph.topics().filter((t) => {
    const r = graph.search(t.name, { limit: 20 }).results;
    return count.get(key(t)) === 1 ? r[0]?.id !== t.id : !r.slice(0, count.get(key(t))).some((x) => x.id === t.id && x.exact);
  }).map((t) => t.name);
  assert.deepStrictEqual(misses, []);
  // Topics that share a name are told apart by age or subject in the results.
  assert.ok([...count.values()].some((n) => n > 1));
});

// A tiny index, so the rule is checked apart from the graph's own words and reviewed phrases.
// tools/test_explorer.py runs the same check in Python.
const tiny = require('./ranking-index.json');
test('one shared word in a name does not outrank a topic that matches the whole question', () => {
  const g = SparksGraph.create(tiny);
  assert.strictEqual(g.search('What slows my bike down?').results[0].id, 'mt_bike');
  assert.strictEqual(g.search('slow changes').results[0].id, 'mt_earth');
  assert.strictEqual(g.search('slow').results[0].id, 'mt_earth');
});

test('results explain themselves and carry the data version', () => {
  const r = graph.search('Why do boats float?');
  assert.strictEqual(r.version, graph.version.dataset);
  assert.ok(r.results[0].reasons.some((x) => x.field === 'reviewed phrase'));
  assert.deepStrictEqual(r.terms, ['boat', 'float']);
});

test('prerequisites and next steps agree with the guide and mark strength', async () => {
  const id = 'mt_0124c7499b7c49de';
  const g = await graph.guide(id);
  assert.deepStrictEqual(graph.prerequisites(id).map((x) => x.id), g.background.map((x) => x.id));
  assert.deepStrictEqual(graph.whatNext(id).map((x) => x.id), g.next.map((x) => x.id));
  assert.ok(graph.prerequisites(id).every((x) => ['needed', 'helpful'].includes(x.strength) && x.reason));
  assert.strictEqual(graph.prerequisites('mt_missing'), null);
});

test('activities mark the starting one; misconceptions carry responses', async () => {
  const acts = await graph.activities('mt_0df627589564d732');
  assert.strictEqual(acts.filter((a) => a.start).length, 1);
  assert.strictEqual(acts.find((a) => a.start).title, 'Change only the shape');
  const errs = await graph.misconceptions('mt_84988393c9e342de');
  assert.ok(errs.some((e) => e.pattern === 'Any sensor makes a feedback loop.' && e.response));
});

test('every guide renders with answers kept out of the learner section', async () => {
  const leaks = [];
  for (const t of graph.topics()) {
    const g = await graph.guide(t.id);
    const html = SparksGraph.renderGuide(g, { version: graph.version });
    const learner = html.slice(html.indexOf('<section class="sg-learner"'), html.indexOf('<section class="sg-adult"'));
    assert.ok(learner.length > 0, t.id);
    const esc = SparksGraph.escapeHtml;
    const adult = html.slice(html.indexOf('<section class="sg-adult"'));
    assert.doesNotMatch(html, /Draft for CK review/);
    if (g.predict) {
      assert.ok(adult.includes(esc(g.predict)), t.id);
      assert.ok(!learner.includes(esc(g.predict)), t.id);
    }
    if (t.id === 'mt_Y9k86G8BBT') {
      assert.match(learner, /Which do you think/);
      assert.doesNotMatch(learner, /diagnostic tell/);
    }
    const secrets = [g.check.answer, ...g.activities.map((a) => a.insight)].filter((s) => s && s.length > 30);
    if (secrets.some((s) => learner.includes(esc(s)))) leaks.push(t.id);
  }
  assert.deepStrictEqual(leaks, []);
});

test('guide text is escaped', async () => {
  const g = JSON.parse(JSON.stringify(await graph.guide('mt_0df627589564d732')));
  g.name = '<img src=x onerror=alert(1)>';
  g.activities[1].steps[0] = '<script>alert(1)</script>';
  const html = SparksGraph.renderGuide(g, {});
  assert.ok(!html.includes('<img src=x') && !html.includes('<script>'));
});

test('a missing data file fails clearly', () => {
  assert.throws(() => SparksGraph.openFolder(path.join(__dirname, 'no-such-folder')), /ENOENT/);
  assert.throws(() => SparksGraph.parseContainer('{}'), /Not a SparksGraphData file/);
});

test('prediction guidance is visible without opening details on adult print pages', async () => {
  for (const t of graph.topics()) {
    const g = await graph.guide(t.id);
    if (!g.predict) continue;
    const html = SparksGraph.renderGuide(g);
    const [front, adult] = html.split('<section class="sg-adult"');
    const prediction = SparksGraph.escapeHtml(g.predict);
    assert.ok(!front.includes(prediction), t.id);
    assert.equal(adult.split(prediction).length - 1, 1, t.id);
    assert.ok(adult.replace(/<details\b[^>]*>[\s\S]*?<\/details>/g, '').includes(prediction), t.id);
  }
});

test('mixed source fields stay on the adult side for every activity and fallback', async () => {
  const esc = SparksGraph.escapeHtml;
  for (const t of graph.topics()) {
    const g = await graph.guide(t.id);
    for (const a of [null, ...g.activities]) {
      const [front, adult] = SparksGraph.renderGuide(g, {activityId:a?.id}).split('<section class="sg-adult"');
      const selected = a || g.activities.find(x=>x.id===g.start);
      assert.doesNotMatch(front, /listen for|answer:|diagnostic tell|6a − b|equal perpendicular distance/i, t.id);
      for (const text of [g.question, g.description, ...g.check.probe, ...(selected?.steps || [])]) {
        if (!text) continue;
        assert.ok(adult.includes(esc(text)), t.id + ' missing adult instructions');
        if (text.length > 32) assert.ok(!front.includes(esc(text)), t.id + ' leaked: ' + text);
      }
    }
  }
});

test('each Air Resistance choice asks its own question before the experiment', async () => {
  const g = await graph.guide('mt_Y9k86G8BBT');
  const prompts = new Set();
  for (const a of g.activities) {
    const html = SparksGraph.renderGuide(g, {activityId:a.id});
    const learner = html.split('<section class="sg-learner"')[1].split('</section>')[0];
    if (a.id === 'activity_32b968dacf242c464eaff780') {
      assert.match(learner, /If you drop/);
      assert.match(learner, /two identical sheets/);
    } else assert.doesNotMatch(learner, /crumpled|flat sheet/i);
    const prompt = learner.match(/Before you start<\/p>\s*<p>(.*?)<\/p>/)[1];
    assert.match(prompt, /\?/);
    prompts.add(prompt);
  }
  assert.equal(prompts.size, 4);
});

test('guide routing handles only unmodified topic links inside the topic container', async () => {
  const listeners = {}, visits = [];
  const container = {dataset: {topic: 'current'}, addEventListener(type, fn) { listeners[type] = fn; }};
  SparksGraph.bindGuide(container, {onTopic: id => visits.push(id)});
  const anchor = {dataset: {topic: 'next'}};
  async function click(link, options = {}) {
    let cancelled = false;
    const target = {closest(selector) {
      if (selector === '[data-topic]') return link || container;
      return selector === 'a[data-topic]' ? link : null;
    }};
    await listeners.click({target, button: 0, preventDefault() { cancelled = true; }, ...options});
    return cancelled;
  }
  assert.equal(await click(null), false);
  for (const options of [{button: 1}, {altKey: true}, {shiftKey: true}, {metaKey: true}, {ctrlKey: true}, {defaultPrevented: true}])
    assert.equal(await click(anchor, options), false);
  assert.equal(await click(anchor), true);
  assert.deepEqual(visits, ['next']);
});

test('discussion is a real choice even with one activity and retains resource warnings', async () => {
  let count = 0;
  for (const t of graph.topics()) {
    const g = await graph.guide(t.id);
    if (g.start) continue;
    count++;
    for (const id of [null, 'unknown', ...g.activities.map(a => a.id)]) {
      const html = SparksGraph.renderGuide(g, {activityId: id});
      const options = [...html.matchAll(/<option value="([^"]*)"( selected)?>(.*?)<\/option>/g)];
      assert.equal(options.length, g.activities.length + 1, t.id);
      assert.equal(options[0][3], 'Discussion');
      const act = g.activities.find(a => a.id === id);
      assert.deepEqual(options.filter(m => m[2]).map(m => m[1]), [act?.id || '']);
      if (act) {
        assert.ok(html.includes('data-activity-id="' + id + '"'));
        // The collapsed list also describes other activities and their own requirements.
        const active = html.split('<div class="sg-activity"')[1].split('</div>')[0];
        assert.equal(active.includes('Mentions a digital tool'), act.screen);
        assert.equal(active.includes('Refers to files not included'), act.missing);
        assert.doesNotMatch(html, /Every recorded activity uses a screen/);
      } else {
        assert.doesNotMatch(html, /data-activity-id=/);
        assert.match(html, /class="sg-discussion"/);
      }
    }
  }
  assert.equal(count, 6);
});
