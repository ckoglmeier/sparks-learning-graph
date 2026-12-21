#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Quick start: turn a family's question into a graph topic, an activity and next steps.

  python3 examples/quickstart.py "Why do boats float?"

Offline, standard library only. examples/quickstart.mjs prints exactly the same thing.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'explorer' / 'python'))
import sparks_graph  # noqa: E402

question = sys.argv[1] if len(sys.argv) > 1 else 'Why do boats float?'
graph = sparks_graph.open_folder(HERE.parent / 'explorer' / 'data')
v = graph.index['version']
print(f"Sparks Learning Graph {v['graph']} · data {v['dataset']} · {len(graph)} topics")
print(f'\nQuestion: {question}')

found = graph.search(question, limit=3)
if found['note']:
    print('Note:', found['note'])
if not found['results']:
    print('No match.', ('Did you mean: ' + ', '.join(found['suggestions']) + '?') if found['suggestions'] else '')
    sys.exit(1)
for i, r in enumerate(found['results'], 1):
    why = ', '.join(f"{x['field']} “{x['term']}”" for x in r['reasons'][:2])
    print(f"{i}. {r['name']} ({r['id']}) · ages {r['ages'][0]}–{r['ages'][1]} · matched {why}")

topic = found['results'][0]['id']  # from here on, use the stable ID
start = next(a for a in graph.activities(topic) if a['start'])
print(f"\nStart with: {start['title']}")
for step in start['steps']:
    print('  -', step)
mix = graph.misconceptions(topic)[0]
print(f"\nIf they say “{mix['pattern']}”\n  try: {mix['response']}")
print('\nBuilds on:')
for link in graph.prerequisites(topic):
    print(f"  {link['name']} [{link['strength']}]: {link['reason']}")
print('Try next (suggestions):')
for link in graph.what_next(topic) or []:
    print(f"  {link['name']} [{link['strength']}]")
source = graph.guide(topic)['sources'][0]
print(f"\nSource: {source['title']}\n  {source['url']}")

# Your own lessons attach by topic ID. This one is a fictional format example.
for path in sorted((HERE / 'activities').glob('*/activity.json')):
    lesson = json.loads(path.read_text(encoding='utf-8'))
    if any(c['id'] == topic for c in lesson['concepts']):
        label = ' (fictional example)' if lesson.get('fictional') else ''
        print(f"\nAttached lesson: {lesson['id']} {lesson['title']}{label}")
