// SPDX-License-Identifier: MIT
// Quick start: turn a family's question into a graph topic, an activity and next steps.
//   node examples/quickstart.mjs "Why do boats float?"
// Offline, no packages. examples/quickstart.py prints exactly the same thing.
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const SparksGraph = createRequire(import.meta.url)('../explorer/sparks-graph.js');
const question = process.argv[2] || 'Why do boats float?';
const graph = SparksGraph.openFolder(join(here, '..', 'explorer', 'data'));
const v = graph.version;
console.log(`Sparks Learning Graph ${v.graph} · data ${v.dataset} · ${graph.size} topics`);
console.log(`\nQuestion: ${question}`);

const found = graph.search(question, { limit: 3 });
if (found.note) console.log('Note:', found.note);
if (!found.results.length) {
  console.log('No match.', found.suggestions.length ? `Did you mean: ${found.suggestions.join(', ')}?` : '');
  process.exit(1);
}
found.results.forEach((r, i) => {
  const why = r.reasons.slice(0, 2).map((x) => `${x.field} “${x.term}”`).join(', ');
  console.log(`${i + 1}. ${r.name} (${r.id}) · ages ${r.ages[0]}–${r.ages[1]} · matched ${why}`);
});

const topic = found.results[0].id; // from here on, use the stable ID
const start = (await graph.activities(topic)).find((a) => a.start);
console.log(`\nStart with: ${start.title}`);
for (const step of start.steps) console.log('  -', step);
const mix = (await graph.misconceptions(topic))[0];
console.log(`\nIf they say “${mix.pattern}”\n  try: ${mix.response}`);
console.log('\nBuilds on:');
for (const link of graph.prerequisites(topic)) console.log(`  ${link.name} [${link.strength}]: ${link.reason}`);
console.log('Try next (suggestions):');
for (const link of graph.whatNext(topic) || []) console.log(`  ${link.name} [${link.strength}]`);
const source = (await graph.guide(topic)).sources[0];
console.log(`\nSource: ${source.title}\n  ${source.url}`);

// Your own lessons attach by topic ID. This one is a fictional format example.
const dir = join(here, 'activities');
for (const name of readdirSync(dir).sort()) {
  const file = join(dir, name, 'activity.json');
  if (!existsSync(file)) continue;
  const lesson = JSON.parse(readFileSync(file, 'utf8'));
  if (lesson.concepts.some((c) => c.id === topic)) {
    console.log(`\nAttached lesson: ${lesson.id} ${lesson.title}${lesson.fictional ? ' (fictional example)' : ''}`);
  }
}
