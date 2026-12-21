#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check one contribution before you send it: an activity, an explanation, a misconception
or a connection correction. Works offline with the graph in this folder.

  python3 tools/validate_contribution.py my-activity.json
  python3 tools/validate_contribution.py my-activity.json --preview
  python3 tools/validate_contribution.py contrib/templates/misconception.json

Every problem names the field and says how to fix it. Exit code 0 means no problems
(warnings are allowed); 1 means at least one problem; 2 means the file could not be read.
Templates are in contrib/templates/. The activity format is schema/sparks-activity-1.schema.json.
"""
import argparse
import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
KINDS = ('activity', 'explanation', 'misconception', 'connection')
LICENSES = {'CC-BY-SA-4.0', 'CC-BY-4.0', 'CC0-1.0', 'ODbL-1.0', 'MIT', 'undecided'}
PLACEHOLDER = re.compile(r'<[^<>]{2,}>')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
PERSONAL_KEYS = {'learner', 'learners', 'child', 'children', 'student', 'students', 'results', 'scores', 'name', 'email'}


class Report:
    def __init__(self):
        self.problems, self.warnings = [], []

    def bad(self, field, msg):
        self.problems.append((field, msg))

    def warn(self, field, msg):
        self.warnings.append((field, msg))


def load_graph(root):
    topics = {t['id']: t for t in json.loads((root / 'data/topics.json').read_text())['topics']}
    edges = json.loads((root / 'data/dependencies.json').read_text())['dependencies']
    return topics, edges


def known_activity_ids(dirs, skip):
    seen = {}
    for d in dirs:
        for p in sorted(pathlib.Path(d).rglob('*.json')):
            if p.resolve() == skip or 'broken' in p.relative_to(d).parts:
                continue  # deliberately broken examples never reserve an ID
            try:
                rec = json.loads(p.read_text())
            except (ValueError, OSError):
                continue
            if isinstance(rec, dict) and rec.get('kind') == 'activity' and isinstance(rec.get('id'), str):
                seen.setdefault(rec['id'], p)
    return seen


def walk_strings(value, path=''):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from walk_strings(v, f'{path}.{k}' if path else k)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from walk_strings(v, f'{path}[{i}]')
    elif isinstance(value, str):
        yield path, value


def need(rec, r, field, kind=str, nonempty=True, hint=''):
    v = rec.get(field)
    if v is None:
        r.bad(field, f'is missing. {hint}'.strip())
        return None
    if not isinstance(v, kind):
        r.bad(field, f'should be {"text" if kind is str else "a list" if kind is list else "an object" if kind is dict else kind.__name__}. {hint}'.strip())
        return None
    if nonempty and not v:
        r.bad(field, f'is empty. {hint}'.strip())
        return None
    return v


def check_topic(r, field, tid, topics, name=None):
    if isinstance(tid, str) and PLACEHOLDER.search(tid):
        return False  # already reported as template text
    if not isinstance(tid, str) or tid not in topics:
        r.bad(field, f'{tid!r} is not a topic in this graph. Search for the idea with the explorer '
                     '(explorer/index.html) or examples/quickstart.py and copy its ID, which starts with mt_.')
        return False
    if name is not None and name != topics[tid]['name']:
        r.bad(field.rsplit('.', 1)[0] + '.nameAtPin', f'says {name!r} but {tid} is called {topics[tid]["name"]!r}. '
              'Check you picked the right topic, then copy its current name.')
    return True


def check_sources(rec, r, key='sources', field=None):
    field = field or key
    sources = rec.get(key)
    if not isinstance(sources, list) or not sources:
        r.bad(field, 'needs at least one source: where the idea or wording comes from, with a short claim it supports. '
                     'For your own original idea, cite the graph topic it builds on.')
        return
    for i, s in enumerate(sources):
        if not isinstance(s, dict):
            r.bad(f'{field}[{i}]', 'should be an object with title and claim (and url if it is online).')
            continue
        if not s.get('title'):
            r.bad(f'{field}[{i}].title', 'is missing. Name the publication, page or graph topic.')
        if not s.get('claim'):
            r.bad(f'{field}[{i}].claim', 'is missing. Say in one sentence what this source supports.')
        url = s.get('url')
        if url is not None and not re.match(r'^https?://[^\s/]+\.[^\s]+$', str(url)):
            r.bad(f'{field}[{i}].url', f'{url!r} is not a web address. Use a full https:// link or leave url out.')


def check_license(rec, r):
    lic = rec.get('license')
    if not lic:
        r.bad('license', 'is missing. Use CC-BY-SA-4.0 to match the graph content, or another SPDX ID such as CC-BY-4.0.')
    elif lic == 'undecided':
        r.warn('license', 'is undecided. The contribution can be checked but not distributed until a licence is chosen.')
    elif lic not in LICENSES:
        r.warn('license', f'{lic!r} is not one of {", ".join(sorted(LICENSES))}. A maintainer will need to check it.')


def check_activity(rec, r, topics, path, known):
    rid = need(rec, r, 'id', hint='Use your own prefix and a number, for example EX-003.')
    if rid is not None:
        if not re.fullmatch(r'[A-Z]{2,6}-[0-9]{3,5}', rid):
            r.bad('id', f'{rid!r} should look like EX-003: 2–6 capital letters, a hyphen and 3–5 digits.')
        elif rid in known:
            free = next(f'{rid.split("-")[0]}-{n:03d}' for n in range(1, 100000)
                        if f'{rid.split("-")[0]}-{n:03d}' not in known and f'{rid.split("-")[0]}-{n:03d}' != rid)
            r.bad('id', f'{rid} is already used by {rel(known[rid])}. IDs never change once shared, so pick an unused one, for example {free}.')
    for f in ('title', 'question', 'changedCase'):
        need(rec, r, f)
    concepts = need(rec, r, 'concepts', list, hint='Add at least one graph topic with role "primary".')
    if concepts:
        roles = collections.Counter(c.get('role') for c in concepts if isinstance(c, dict))
        if roles['primary'] != 1:
            r.bad('concepts', f'needs exactly one concept with role "primary" (found {roles["primary"]}). Mark the others "supporting".')
        ids = [c.get('id') for c in concepts if isinstance(c, dict)]
        if len(ids) != len(set(ids)):
            r.bad('concepts', 'lists the same topic twice. Keep one entry per topic.')
        for i, c in enumerate(concepts):
            if not isinstance(c, dict):
                r.bad(f'concepts[{i}]', 'should be an object with id, role and nameAtPin.')
                continue
            if c.get('role') not in ('primary', 'supporting'):
                r.bad(f'concepts[{i}].role', 'should be "primary" or "supporting".')
            if not isinstance(c.get('nameAtPin'), str) or not c['nameAtPin']:
                hint = f" It is {topics[c['id']]['name']!r}." if c.get('id') in topics else ''
                r.bad(f'concepts[{i}].nameAtPin', 'is missing. Copy the topic name so readers can check the ID.' + hint)
                check_topic(r, f'concepts[{i}].id', c.get('id'), topics)
            else:
                check_topic(r, f'concepts[{i}].id', c.get('id'), topics, c['nameAtPin'])
    g = need(rec, r, 'graph', dict, hint='Add {"revision": "<graph version or commit>"}.')
    if g is not None and not g.get('revision'):
        r.bad('graph.revision', 'is missing. Give the graph version (see RELEASE-MANIFEST.json) or commit you checked the IDs against.')
    age = need(rec, r, 'ageEstimate', dict)
    if age:
        lo, hi = age.get('min'), age.get('max')
        if not isinstance(lo, int) or not isinstance(hi, int):
            r.bad('ageEstimate', 'needs whole-number min and max, for example {"min": 6, "max": 9}.')
        elif not 3 <= lo <= hi <= 18:
            r.bad('ageEstimate', f'min {lo} and max {hi} should satisfy 3 ≤ min ≤ max ≤ 18. Did you swap them?')
    t = need(rec, r, 'timeMinutes', dict)
    if t and not (isinstance(t.get('total'), int) and t['total'] > 0):
        r.bad('timeMinutes.total', 'should be the whole activity time in minutes, for example 25.')
    mats = need(rec, r, 'materials', list, hint='List what a family needs, each with item and quantity.')
    for i, m in enumerate(mats or []):
        if not isinstance(m, dict) or not m.get('item') or not m.get('quantity'):
            r.bad(f'materials[{i}]', 'needs item and quantity, for example {"item": "paper cups", "quantity": "4"}.')
    task = need(rec, r, 'task', dict, hint='Add predict and at least two steps.')
    if task:
        if not task.get('predict'):
            r.bad('task.predict', 'is missing. Ask the learner to guess before trying.')
        if not isinstance(task.get('steps'), list) or len(task['steps']) < 2:
            r.bad('task.steps', 'needs at least two steps the learner carries out.')
    need(rec, r, 'observe', list, hint='List things an adult can see or hear the learner do. Not scores.')
    need(rec, r, 'evidenceLimits', list, hint='Say what completing the activity does not show.')
    for i, f in enumerate(rec.get('files') or []):
        p = (path.parent / str(f.get('path', ''))) if isinstance(f, dict) else None
        if p is None or not f.get('path'):
            r.bad(f'files[{i}]', 'needs a path relative to this file and a role.')
        elif pathlib.PurePosixPath(f['path']).is_absolute() or '..' in pathlib.PurePosixPath(f['path']).parts:
            r.bad(f'files[{i}].path', 'must stay inside the activity folder (no leading / and no ..).')
        elif not p.is_file():
            r.bad(f'files[{i}].path', f'{f["path"]} was not found next to {path.name}. Add the file or remove this entry.')
    prov = need(rec, r, 'provenance', dict, hint='Add author, created, originality and sources.')
    if prov:
        for f in ('author', 'originality'):
            if not prov.get(f):
                r.bad(f'provenance.{f}', 'is missing.' + (' Say what is original and what is adapted, and from where.' if f == 'originality' else ''))
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(prov.get('created', ''))):
            r.bad('provenance.created', 'should be a date like 2026-12-21.')
        check_sources(prov, r, 'sources', 'provenance.sources')
    check_license(rec, r)
    reviews = need(rec, r, 'review', list, hint='Add at least {"kind": "desk", "status": "done", "date": ..., "by": ...}.')
    for i, v in enumerate(reviews or []):
        if not isinstance(v, dict):
            continue
        if v.get('kind') not in ('desk', 'physical', 'child', 'educator'):
            r.bad(f'review[{i}].kind', 'should be desk, physical, child or educator.')
        if v.get('status') not in ('done', 'unrun', 'planned'):
            r.bad(f'review[{i}].status', 'should be done, unrun or planned.')
        if v.get('status') == 'done' and not (v.get('date') and v.get('by')):
            r.bad(f'review[{i}]', f'says the {v.get("kind")} review is done but gives no date or reviewer. Add both, or set status to "unrun".')
    if rec.get('fictional'):
        r.warn('fictional', 'is true: this is a format example, not an activity for use with children.')


def check_explanation(rec, r, topics):
    check_topic(r, 'topicId', rec.get('topicId'), topics)
    if rec.get('audience') not in ('child', 'adult'):
        r.bad('audience', 'should be "child" or "adult". Keep answers for adults out of child explanations.')
    text = need(rec, r, 'text')
    if text and len(text.split()) > 180:
        r.warn('text', f'is {len(text.split())} words. Aim for 120 or fewer so it fits a printed guide.')
    check_sources(rec, r)
    need(rec, r, 'author')
    check_license(rec, r)


def check_misconception(rec, r, topics):
    check_topic(r, 'topicId', rec.get('topicId'), topics)
    p = need(rec, r, 'pattern', hint='Write the wrong idea the way a child would say it.')
    if p and not re.search(r'\b(I|it|they|we|you|my|the|a)\b', p, re.I):
        r.warn('pattern', 'reads like a label. Write it in a child\'s words, for example "Heavy things always sink."')
    need(rec, r, 'revealedBy', hint='What does the child say or do that shows this idea?')
    need(rec, r, 'nextMove', hint='What should the adult try next?')
    pre = rec.get('reteachPrerequisiteId')
    if pre is not None:
        check_topic(r, 'reteachPrerequisiteId', pre, topics)
    check_sources(rec, r)
    need(rec, r, 'author')
    check_license(rec, r)


def creates_cycle(edges, topic, prereq):
    """Adding topic-depends-on-prereq makes a cycle if topic is already (indirectly) a prerequisite of prereq."""
    children = collections.defaultdict(list)
    for e in edges:
        children[e['prerequisiteId']].append(e['topicId'])
    stack, seen = [topic], set()
    while stack:
        n = stack.pop()
        if n == prereq:
            return True
        if n not in seen:
            seen.add(n)
            stack.extend(children[n])
    return False


def check_connection(rec, r, topics, edges):
    change = rec.get('change')
    if change not in ('add', 'remove', 'reverse', 'strength'):
        r.bad('change', 'should be add, remove, reverse or strength.')
    a, b = rec.get('topicId'), rec.get('prerequisiteId')
    ok = check_topic(r, 'topicId', a, topics) & check_topic(r, 'prerequisiteId', b, topics)
    if ok and a == b:
        r.bad('prerequisiteId', 'is the same as topicId. A topic cannot depend on itself.')
        ok = False
    existing = {(e['topicId'], e['prerequisiteId']): e for e in edges}
    if ok and change == 'add':
        if (a, b) in existing:
            r.bad('change', f'{topics[a]["name"]} already depends on {topics[b]["name"]}. Use "strength" to change how strong the link is.')
        elif creates_cycle(edges, a, b):
            r.bad('prerequisiteId', f'would make a loop: {topics[b]["name"]} already builds on {topics[a]["name"]}. Use "reverse" if the existing direction is wrong.')
    if ok and change in ('remove', 'strength', 'reverse') and (a, b) not in existing:
        r.bad('change', f'there is no existing link where {topics[a]["name"]} depends on {topics[b]["name"]}. Check the direction: topicId is the later idea.')
    if ok and change == 'reverse' and (a, b) in existing:
        rest = [e for e in edges if (e['topicId'], e['prerequisiteId']) != (a, b)]
        if creates_cycle(rest, b, a):
            r.bad('change', 'reversing this link would make a loop through other links.')
    if change in ('add', 'strength', 'reverse') and rec.get('strength') not in ('hard', 'soft'):
        r.bad('strength', 'should be "hard" (needed first) or "soft" (helpful background).')
    need(rec, r, 'reason', hint='Say why the later idea needs or benefits from the earlier one.')
    need(rec, r, 'counterexample', hint='Describe a case where a learner could manage without it, or say why none exists. This keeps "needed" links honest.')
    check_sources(rec, r)
    need(rec, r, 'author')
    check_license(rec, r)


def rel(p):
    p = pathlib.Path(p).resolve()
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def validate(path, topics, edges, known_dirs):
    path = pathlib.Path(path).resolve()
    r = Report()
    try:
        rec = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        r.bad('file', 'was not found.')
        return None, r
    except ValueError as e:
        r.bad('file', f'is not valid JSON ({e.msg} at line {e.lineno}, column {e.colno}). Check for a missing comma or quote there.')
        return None, r
    if not isinstance(rec, dict):
        r.bad('file', 'should contain one JSON object.')
        return None, r
    if rec.get('schemaVersion') != 1:
        r.bad('schemaVersion', 'should be 1.')
    kind = rec.get('kind')
    if kind not in KINDS:
        r.bad('kind', f'should be one of {", ".join(KINDS)}.')
        return rec, r
    for field, text in walk_strings(rec):
        if PLACEHOLDER.search(text):
            r.bad(field, f'still has template text {PLACEHOLDER.search(text).group(0)}. Replace it with your own words.')
        if EMAIL.search(text):
            r.bad(field, 'contains an email address. Leave contact details and learner information out of contributions.')
    for k in rec:
        if k.lower() in PERSONAL_KEYS:
            r.bad(k, 'looks like learner or personal information. Contributions describe activities, never children or their results.')
    if kind == 'activity':
        check_activity(rec, r, topics, path, known_activity_ids(known_dirs, path))
    elif kind == 'explanation':
        check_explanation(rec, r, topics)
    elif kind == 'misconception':
        check_misconception(rec, r, topics)
    else:
        check_connection(rec, r, topics, edges)
    return rec, r


def preview(rec, topics):
    k = rec.get('kind')
    out = []
    if k == 'activity':
        out += [f"{rec.get('id')} · {rec.get('title')}", f"Question: {rec.get('question')}"]
        age, t = rec.get('ageEstimate') or {}, rec.get('timeMinutes') or {}
        out.append(f"Ages {age.get('min')}–{age.get('max')} (estimate) · about {t.get('total')} minutes")
        out.append('Topics: ' + '; '.join(f"{topics.get(c.get('id'), {}).get('name', c.get('id'))} ({c.get('role')})" for c in rec.get('concepts') or []))
        out.append('You need: ' + '; '.join(f"{m.get('quantity')} × {m.get('item')}" for m in rec.get('materials') or []))
        task = rec.get('task') or {}
        out.append(f"Predict: {task.get('predict')}")
        out += [f"  {i}. {s}" for i, s in enumerate(task.get('steps') or [], 1)]
        out.append('Listen and look for:')
        out += [f"  - {s}" for s in rec.get('observe') or []]
        out.append(f"Try a changed case: {rec.get('changedCase')}")
        out.append('This does not show: ' + ' '.join(rec.get('evidenceLimits') or []))
    elif k == 'connection':
        a, b = topics.get(rec.get('topicId'), {}), topics.get(rec.get('prerequisiteId'), {})
        out.append(f"{rec.get('change')}: {a.get('name')} ← {b.get('name')} ({rec.get('strength')})")
        out.append(f"Why: {rec.get('reason')}")
        out.append(f"Countercase: {rec.get('counterexample')}")
    else:
        out.append(f"{k} for {topics.get(rec.get('topicId'), {}).get('name', rec.get('topicId'))}")
        for f in ('audience', 'text', 'pattern', 'revealedBy', 'nextMove'):
            if rec.get(f):
                out.append(f"{f}: {rec[f]}")
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+', type=pathlib.Path)
    ap.add_argument('--preview', action='store_true', help='print a readable preview of each file that passes')
    ap.add_argument('--graph', type=pathlib.Path, default=ROOT, help='graph folder (default: this one)')
    ap.add_argument('--known', type=pathlib.Path, action='append',
                    help='folder of existing activities whose IDs are taken (default: examples/activities)')
    args = ap.parse_args(argv)
    topics, edges = load_graph(args.graph)
    known_dirs = args.known or [ROOT / 'examples/activities']
    failed = 0
    for f in args.files:
        rec, r = validate(f, topics, edges, known_dirs)
        status = 'OK' if not r.problems else f'{len(r.problems)} problem' + ('s' if len(r.problems) != 1 else '')
        print(f'{f}: {status}')
        for field, msg in r.problems:
            print(f'  ✗ {field}: {msg}')
        for field, msg in r.warnings:
            print(f'  ! {field}: {msg}')
        if r.problems:
            failed += 1
        elif args.preview and rec:
            print('\n' + '\n'.join('  ' + line for line in preview(rec, topics).splitlines()) + '\n')
    print(f'{len(args.files)} checked, {len(args.files) - failed} passed, {failed} with problems.')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
