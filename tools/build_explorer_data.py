#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the explorer's search index and teaching guides from the graph data.

Reads data/, extensions/sparks/search-aliases.json and extensions/sparks/guide-review.json.
Writes explorer/data/index.js and explorer/data/guides/gNN.js. Output is deterministic:
the same inputs always give byte-identical files.

Every file uses one container format so that a browser can load it with a plain <script>
tag (including from a file:// page) and Python or Node can read it without running code:

    line 1  // comment
    line 2  SparksGraphData.receive(
    line 3  {...JSON...}
    line 4  );
"""
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHARDS = 256
FORMAT = 'sparks-graph-explorer/1'

sys.path.insert(0, str(ROOT / 'explorer' / 'python'))
from sparks_graph import normalize, stem, tokens, shard_of as _shard  # noqa: E402  one tokenizer for index and search

# Field weights: name, reviewed alias, prompt, activity title, description and evidence, misconception.
FIELDS = ['name', 'alias', 'prompt', 'activity', 'text', 'misconception']

# Keep the established starting choices stable. This broad filter is not a resource label.
START_CAUTION = re.compile(r'\b(drag|drags|dragging|tap|taps|click|clicks|screen|on-screen|onscreen|slider|sliders|'
                    r'simulation|simulator|interactive|virtual|button|buttons)\b', re.I)
# Label digital instructions, not isolated terms such as drag, virtual, tap or screen.
DIGITAL = re.compile(
    r'\b(?:on-?screen|touchscreen|draggable|tappable|clickable|tap-to-reveal|click-to-reveal|drag-and-drop|'
    r'tablet computer|(?:approved|digital) tablet|(?:virtual|interactive) (?:model|lab|map|diagram|game)|'
    r'(?:tap|click) [^.!?;]{1,48} to (?:reveal|display|unlock)|'
    r'(?:use|open|run|launch|using|in) (?:the |an? )?(?:online |digital |interactive )?'
    r'(?:simulation|simulator|app|software|browser)|'
    r'(?:drag|move|adjust) (?:the |an? )?(?:slider|dial|[a-z]+ dial)|'
    r'(?:tap|click) (?:on )?(?:the |an? )?(?:button|icon|link))\b', re.I)


def mentions_digital_tool(words):
    # An optional interactive version may describe several steps after the main task.
    main = re.split(r'\boptional interactive version\b', words, maxsplit=1, flags=re.I)[0]
    return any(DIGITAL.search(part) and not re.search(
        r'\b(?:optional(?:ly)?|instead of|without|not required|no need to|do not|if available)\b', part, re.I)
        for part in re.split(r'[.!?;\n]', main))


def file_warning(activities):
    missing = sum(a['missing'] for a in activities)
    if not missing:
        return None
    who = 'All activities' if missing == len(activities) else 'Some activities'
    return who + ' refer to files that are not included. Check the instructions before you begin.'


# Learner actions that point at files or study cards which are not part of the graph.
MISSING = re.compile(r'(\b[\w./-]+\.(json|svg|html|png|pdf|csv)\b|\breports/)', re.I)
# Learner actions that need models, cases or results an adult prepares first.
PREPARED = re.compile(r'\b(supplied|provided)\b', re.I)


def field(*texts):
    seen, out = set(), []
    for text in texts:
        for t in tokens(text):
            if t not in seen:
                seen.add(t)
                out.append(t)
    return ' '.join(out)


def shard_of(topic_id):
    return _shard(topic_id, SHARDS)


def learner_text(prompt):
    text = re.sub(r"\{\{\s*name\s*\}\}['’]s", 'your learner’s', prompt or '')
    return re.sub(r'\{\{\s*name\s*\}\}', 'your learner', text)


def fill_names(value):
    """Teaching records address the learner as {{name}}; a printed guide says “your learner”."""
    if isinstance(value, str):
        return learner_text(value)
    if isinstance(value, list):
        return [fill_names(v) for v in value]
    if isinstance(value, dict):
        return {k: fill_names(v) for k, v in value.items()}
    return value


SLUG = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)+$')


def container(comment, payload):
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return f'// {comment}\nSparksGraphData.receive(\n{body}\n);\n'


def read_container(path):
    lines = pathlib.Path(path).read_text().split('\n')
    if len(lines) < 4 or lines[1] != 'SparksGraphData.receive(' or lines[3] != ');':
        raise ValueError('Not a SparksGraphData file: ' + str(path))
    return json.loads(lines[2])


def load(root):
    read = lambda name: json.loads((root / name).read_text())
    return {
        'topics': read('data/topics.json')['topics'],
        'edges': read('data/dependencies.json')['dependencies'],
        'research': read('data/teaching-research.json')['records'],
        'manifest': read('data/manifest.json'),
        'release': read('RELEASE-MANIFEST.json'),
        'aliases': read('extensions/sparks/search-aliases.json')['aliases'],
        'review': read('extensions/sparks/guide-review.json'),
        'additions': {t['id'] for t in read('extensions/sparks/additions.json')['topics']},
    }


def dataset_version(root):
    h = hashlib.sha256()
    for name in ['data/topics.json', 'data/dependencies.json', 'data/teaching-research.json',
                 'extensions/sparks/search-aliases.json', 'extensions/sparks/guide-review.json',
                 'tools/build_explorer_data.py', 'explorer/python/sparks_graph.py']:
        h.update(name.encode() + b'\0' + (root / name).read_bytes())
    return h.hexdigest()[:12]


def build(root=ROOT, out=None):
    root = pathlib.Path(root)
    out = pathlib.Path(out) if out else root / 'explorer' / 'data'
    g = load(root)
    topics = {t['id']: t for t in g['topics']}
    research = {r['topicId']: r for r in g['research']}
    aliases = {}
    for a in g['aliases']:
        if a['topicId'] not in topics:
            raise ValueError('Search alias for unknown topic: ' + a['topicId'])
        aliases.setdefault(a['topicId'], []).extend(a['phrases'])
    reviews = {r['topicId']: r for r in g['review']['topics']}
    for tid, r in reviews.items():
        if tid not in topics:
            raise ValueError('Guide review for unknown topic: ' + tid)
        ids = {a['id'] for a in research[tid]['learn']['activities']}
        if r.get('startActivityId') and r['startActivityId'] not in ids:
            raise ValueError('Guide review names an unknown activity: ' + r['startActivityId'])
    pre, nxt = {i: [] for i in topics}, {i: [] for i in topics}
    for e in g['edges']:
        pre[e['topicId']].append(e)
        nxt[e['prerequisiteId']].append(e)
    version = {
        'format': FORMAT,
        'graph': g['release']['version'],
        'dataset': dataset_version(root),
        'counts': {'topics': len(topics), 'connections': len(g['edges'])},
    }
    attribution = ('Sparks Learning Graph, built on Marble Skill Taxonomy (v1), © Generative Spark, Inc. (Marble). '
                   'Database: ODbL 1.0. Learning content: CC BY-SA 4.0. Extended by Sparks & Sprockets; '
                   'not endorsed by Marble.')

    index_topics, edges = [], []
    for tid in sorted(topics):
        t, r = topics[tid], research[tid]
        acts = r['learn']['activities']
        misc = [e['pattern'] for e in r['assess']['errorPatterns']] + list(r['pedagogy'].get('commonMisconceptions') or [])
        index_topics.append({
            'id': tid, 'n': t['name'], 's': t['subject'], 'd': t['domain'],
            'a': [t.get('ageRangeStart'), t.get('ageRangeEnd')],
            'sp': tid in g['additions'], 'c': bool(pre[tid] or nxt[tid]),
            'f': [field(t['name']), field(*aliases.get(tid, [])), field(learner_text(t.get('assessmentPrompt'))),
                  field(*[a['title'] for a in acts]), field(t['description'], *t.get('evidence', [])), field(*misc)],
            'ph': [normalize(t['name'])] + [normalize(p) for p in aliases.get(tid, [])],
            'at': sorted({normalize(a['title']) for a in acts}),
        })
    for e in sorted(g['edges'], key=lambda e: (e['topicId'], e['prerequisiteId'])):
        edges.append([e['topicId'], e['prerequisiteId'], 'h' if e['strength'] == 'hard' else 's', e.get('reason', '')])
    index = {'version': version, 'attribution': attribution, 'shards': SHARDS, 'fields': FIELDS,
             'subjects': sorted({t['subject'] for t in topics.values()}), 'topics': index_topics, 'edges': edges}

    shards = {}
    stats = {'flagged': 0, 'noStart': 0, 'reviewed': 0}
    for tid in sorted(topics):
        guide = make_guide(topics[tid], research[tid], pre[tid], nxt[tid], topics, reviews.get(tid), tid in g['additions'],
                           related(tid, pre, nxt, topics))
        stats['flagged'] += bool(guide['flags'])
        stats['noStart'] += guide['start'] is None
        stats['reviewed'] += bool(guide['review'])
        shards.setdefault(shard_of(tid), {})[tid] = guide

    (out / 'guides').mkdir(parents=True, exist_ok=True)
    for old in (out / 'guides').glob('g*.js'):
        old.unlink()
    files = {'index.js': container('Sparks Learning Graph search index. Generated by tools/build_explorer_data.py; do not edit.', index)}
    for n in range(SHARDS):
        files[f'guides/g{n:03d}.js'] = container(f'Sparks Learning Graph teaching guides, shard {n}. Generated; do not edit.',
                                                 {'version': version, 'shard': n, 'guides': shards.get(n, {})})
    for name, text in files.items():
        (out / name).write_text(text)
    return {'version': version, 'stats': stats, 'files': len(files)}


def plain(text):
    """Teaching records are mostly plain text; some inherited summaries use light Markdown."""
    return re.sub(r'\*\*(.+?)\*\*', r'\1', str(text or '')).strip()


def related(tid, pre, nxt, topics, limit=6):
    """Topics that build on the same background, for guides with no recorded next step.

    These are siblings in the graph, not recommendations: the guide labels them as sharing background.
    """
    if nxt[tid]:
        return []
    shared = {}
    own = {e['prerequisiteId'] for e in pre[tid]}
    for e in pre[tid]:
        for d in nxt[e['prerequisiteId']]:
            if d['topicId'] != tid and d['topicId'] not in own:
                shared.setdefault(d['topicId'], []).append(e['prerequisiteId'])
    subject = topics[tid]['subject']
    ranked = sorted(shared, key=lambda i: (-len(shared[i]), topics[i]['subject'] != subject, topics[i]['name'], i))[:limit]
    return [{'id': i, 'name': topics[i]['name'], 'subject': topics[i]['subject'], 'strength': 'related',
             'reason': 'Also builds on ' + ' and '.join(sorted(topics[p]['name'] for p in shared[i])[:2]) + '.'} for i in ranked]


def make_guide(t, r, pre, nxt, topics, review, sparks, related_ideas=()):
    flags = []
    acts = []
    usable = []
    slugs = []
    for a in r['learn']['activities']:
        words = ' '.join(a['learnerActions']) + ' ' + a['title']
        title = a['title']
        if SLUG.match(title):
            # A few inherited records use an internal identifier as the title; show it as words.
            title = title.replace('-', ' ').capitalize()
            slugs.append(a['id'])
        acts.append({
            'id': a['id'], 'title': title, 'steps': a['learnerActions'],
            'insight': a.get('intendedInsight', ''), 'feedback': a.get('feedback', []),
            'sources': a.get('sourceIds', []), 'screen': mentions_digital_tool(words),
            'missing': bool(MISSING.search(words)), 'prepared': bool(PREPARED.search(words)),
        })
        if not START_CAUTION.search(words) and not acts[-1]['missing']:
            usable.append(acts[-1])
    start = None
    if review and review.get('startActivityId'):
        start = review['startActivityId']
    elif usable:
        start = sorted(usable, key=lambda a: a['prepared'])[0]['id']
    if slugs:
        flags.append({'code': 'internal-activity-title',
                      'note': 'Some activity titles in this record were internal labels and are shown here as plain words. Check the wording before printing.'})
    warning = file_warning(acts)
    if warning:
        flags.append({'code': 'refers-to-missing-material', 'note': warning})
    if not start:
        flags.append({'code': 'discussion-start',
                      'note': 'Start with a discussion or choose an activity below.'})
    if r.get('confidence') == 'low':
        flags.append({'code': 'low-confidence', 'note': 'The source record is marked low confidence. Check the explanation before teaching it.'})
    a = r['assess']
    errors = []
    for e in a['errorPatterns']:
        reteach = e.get('reteachPrerequisiteId')
        errors.append({
            'id': e['id'], 'kind': e.get('kind'), 'pattern': e['pattern'], 'revealedBy': e.get('revealedBy'),
            'response': e.get('nextMove'),
            'revisit': {'id': reteach, 'name': topics[reteach]['name']} if reteach in topics else None,
        })
    covered = {normalize(e['pattern']) for e in a['errorPatterns']}
    others = [m for m in (r['pedagogy'].get('commonMisconceptions') or []) if normalize(m) not in covered]

    def link(e, other):
        o = topics[e[other]]
        return {'id': o['id'], 'name': o['name'], 'subject': o['subject'],
                'strength': 'needed' if e['strength'] == 'hard' else 'helpful', 'reason': e.get('reason', '')}
    order = lambda l: (l['strength'] != 'needed', l['name'], l['id'])
    background = sorted((link(e, 'prerequisiteId') for e in pre), key=order)
    after = sorted((link(e, 'topicId') for e in nxt), key=order)
    poe = a.get('poeTask') or None
    return fill_names({
        'id': t['id'], 'name': t['name'], 'subject': t['subject'], 'domain': t['domain'],
        'ages': [t.get('ageRangeStart'), t.get('ageRangeEnd')], 'sparks': sparks,
        'description': t['description'], 'evidence': t.get('evidence', []),
        'question': learner_text(t.get('assessmentPrompt')),
        'summary': plain(r['learn'].get('summary') or r['pedagogy'].get('summary')),
        'tips': r['pedagogy'].get('bestPractices', []),
        'activities': acts, 'start': start,
        'predict': poe,
        'misconceptions': errors, 'otherMisconceptions': others,
        'check': {'task': a.get('diagnosticPrompt'), 'answer': a.get('correctAnswer'),
                  'why': a.get('whatMakesItDiscriminate'), 'probe': a.get('probeDeeper', []),
                  'levels': a.get('responseLevels')},
        'background': background, 'next': after, 'related': list(related_ideas),
        'limits': r['learn'].get('constraints', []), 'notes': r['learn'].get('reviewNotes', []),
        'sources': [{'id': s['id'], 'title': s.get('source'), 'url': s.get('url'), 'claim': s.get('claim')} for s in r['sources']],
        'confidence': r.get('confidence'), 'credit': (r.get('authorship') or {}).get('attribution'),
        'flags': flags, 'review': review and {k: review[k] for k in sorted(review) if k != 'topicId'},
    })


if __name__ == '__main__':
    result = build(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
    print(json.dumps(result, sort_keys=True))
