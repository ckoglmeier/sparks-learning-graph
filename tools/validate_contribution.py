#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check one contribution before you send it: an activity, an explanation, a misconception
or a connection correction. Works offline with the graph in this folder.

  python3 tools/validate_contribution.py my-activity.json
  python3 tools/validate_contribution.py my-activity.json --preview
  python3 tools/validate_contribution.py contrib/templates/misconception.json

Every problem names the field and says how to fix it. Exit code 0 means no problems
(warnings are allowed); 1 means at least one problem, including a file that could not be read.
Fields that are not part of the format are rejected wherever they appear, so nothing about a learner slips in.
Text made only of spaces, tabs, line breaks or invisible characters counts as empty.
Templates are in contrib/templates/. The activity format is schema/sparks-activity-1.schema.json.
"""
import argparse
import collections
import json
import pathlib
import re
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[1]
KINDS = ('activity', 'explanation', 'misconception', 'connection')
LICENSES = {'CC-BY-SA-4.0', 'CC-BY-4.0', 'CC0-1.0', 'ODbL-1.0', 'MIT', 'undecided'}
PLACEHOLDER = re.compile(r'<[^<>]{2,}>')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
PERSONAL_WORDS = {'learner', 'learners', 'child', 'children', 'student', 'students', 'pupil', 'pupils', 'kid', 'kids', 'result', 'results',
                  'score', 'scores', 'grade', 'grades', 'name', 'names', 'email', 'phone', 'address', 'birthday', 'dob'}

# The activity format is schema/sparks-activity-1.schema.json. The three smaller kinds are described here in the same
# terms. check_shape understands only the schema words used in these two places.
TEXT = {'type': 'string', 'minLength': 1}
SOURCES = {'type': 'array', 'minItems': 1, 'items': {'type': 'object', 'required': ['title', 'claim'], 'additionalProperties': False,
           'properties': {'title': TEXT, 'url': {'type': 'string'}, 'claim': TEXT}}}
COMMON = {'schemaVersion': {'const': 1}, 'kind': TEXT, 'topicId': TEXT, 'sources': SOURCES, 'author': TEXT, 'license': TEXT}


def small(**fields):
    return {'type': 'object', 'additionalProperties': False, 'properties': dict(COMMON, **fields)}


SMALL_KINDS = {
    'explanation': small(audience=TEXT, text=TEXT),
    'misconception': small(pattern=TEXT, revealedBy=TEXT, nextMove=TEXT, reteachPrerequisiteId={'type': ['string', 'null']}),
    'connection': small(change=TEXT, prerequisiteId=TEXT, strength=TEXT, reason=TEXT, counterexample=TEXT),
}
TYPE_NAMES = {'string': 'text', 'array': 'a list', 'object': 'an object', 'integer': 'a whole number', 'boolean': 'true or false', 'null': 'null'}


class Report:
    def __init__(self):
        self.problems, self.warnings = [], []
        self.blanks = set()  # fields that were filled in, but only with spaces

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
                # Only string IDs matter here. Reserve them even if a numeric
                # field exceeds this interpreter's integer conversion limit.
                rec = json.loads(p.read_text(encoding='utf-8'), parse_int=lambda _: None)
            except (ValueError, OSError, RecursionError):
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


def type_of(value):
    if value is None:
        return 'null'
    for kind, name in ((bool, 'boolean'), (int, 'integer'), (float, 'number'), (str, 'string'), (list, 'array'), (dict, 'object')):
        if isinstance(value, kind):
            return name


# Characters Unicode says to draw as nothing, with the places it reserves for more of them (Default_Ignorable_Code_Point),
# and the empty Braille cell.
INVISIBLE = re.compile('[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\u2800\u3164\ufe00-\ufe0f'
                       '\ufeff\uffa0\ufff0-\ufff8\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e0fff]')


def is_blank(text):
    """True when nothing in the text can be seen: spaces of any alphabet, tabs, line breaks, control and formatting
    characters, and characters that are drawn as nothing."""
    return all(c.isspace() or INVISIBLE.match(c) or unicodedata.category(c) in ('Cc', 'Cf', 'Zs', 'Zl', 'Zp') for c in text)


def join_path(path, key):
    if isinstance(key, int):
        return f'{path}[{key}]'
    if not re.fullmatch(r'[A-Za-z_][\w-]*', key):
        return f'{path}[{json.dumps(key)}]'
    return f'{path}.{key}' if path else key


def looks_personal(key):
    words = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', key)
    return any(w in PERSONAL_WORDS for w in re.split(r'[^a-z]+', words.lower()))


def check_shape(value, schema, r, path=''):
    """Report unexpected fields and wrong types, and return a copy without them, so later checks never meet a value
    of the wrong kind. A list item of the wrong type becomes None, which keeps the other items' numbers right.
    Blank text becomes '', so every later check treats it as empty."""
    want = schema.get('type') or ('string' if 'enum' in schema else None)  # every list of allowed values here is text
    if want is not None:
        want = want if isinstance(want, list) else [want]
        got = type_of(value)
        if got not in want:
            found = {'number': 'a number', 'integer': 'a number', 'null': 'empty (null)'}.get(got) or TYPE_NAMES[got]
            r.bad(path, f'should be {" or ".join(TYPE_NAMES[w] for w in want)}, not {found}.' + (' Give one value in quotes, without the [ ].' if got == 'array' and 'string' in want else ''))
            return None
    if isinstance(value, str) and value and is_blank(value):
        r.blanks.add(path)
        return ''
    if isinstance(value, dict) and 'properties' in schema:
        clean, allowed = {}, schema['properties']
        for k, v in value.items():
            where = join_path(path, k)
            if k in allowed:
                kept = check_shape(v, allowed[k], r, where)
                if kept is not None or v is None:
                    clean[k] = kept
            elif looks_personal(k):
                r.bad(where, 'looks like learner or personal information. Contributions describe activities, never children or their results. Remove it.')
            else:
                r.bad(where, f'is not part of the format. Remove it, or check the spelling. Fields allowed here: {", ".join(allowed)}.')
        return clean
    if isinstance(value, list) and 'items' in schema:
        return [check_shape(v, schema['items'], r, join_path(path, i)) for i, v in enumerate(value)]
    return value


def check_limits(value, schema, r, path=''):
    """The rest of the schema: required fields, allowed values, lengths and patterns. Runs last, and only speaks up
    about fields nothing else has reported, because the checks above give more specific advice."""
    reported = [f for f, _ in r.problems]

    def related(a, b):
        return a == b or a.startswith((b + '.', b + '[')) or b.startswith((a + '.', a + '['))

    def bad(where, msg):
        if not any(related(where, f) for f in reported):
            r.bad(where or 'file', msg)

    def walk(value, schema, path):
        if value is None:
            return
        if 'const' in schema and (value != schema['const'] or isinstance(value, bool)):
            bad(path, f'should be {schema["const"]}.')
        if 'enum' in schema and value not in schema['enum']:
            bad(path, f'should be one of {", ".join(schema["enum"])}.')
        if isinstance(value, str):
            if not value and schema.get('minLength'):
                bad(path, 'is empty. ' + ('Write it, or remove this entry.' if path.endswith(']') else 'Fill it in.'))
            elif len(value.strip()) < schema.get('minLength', 0):
                bad(path, f'is too short. Use at least {schema["minLength"]} characters.')
            elif len(value) > schema.get('maxLength', len(value)):
                bad(path, f'is too long. Use at most {schema["maxLength"]} characters.')
            elif 'pattern' in schema and not re.search(schema['pattern'], value):
                bad(path, 'is not in the expected form. ' + schema.get('description', 'See the filled examples in examples/.'))
        elif isinstance(value, int) and not isinstance(value, bool):
            if value < schema.get('minimum', value) or value > schema.get('maximum', value):
                bad(path, f'should be {schema["minimum"]} or more.' if 'maximum' not in schema else f'should be from {schema["minimum"]} to {schema["maximum"]}.')
        elif isinstance(value, list):
            if len(value) < schema.get('minItems', 0):
                bad(path, f'needs at least {schema["minItems"]} item' + ('s.' if schema['minItems'] > 1 else '.'))
            for i, v in enumerate(value):
                walk(v, schema.get('items', {}), join_path(path, i))
        elif isinstance(value, dict):
            for k in schema.get('required', []):
                if value.get(k) is None:
                    bad(join_path(path, k), 'is missing.')
            for k, v in value.items():
                walk(v, schema.get('properties', {}).get(k, {}), join_path(path, k))
    walk(value, schema, path)


def need(rec, r, field, kind=str, nonempty=True, hint=''):
    v = rec.get(field)
    if v is None:
        r.bad(field, f'is missing. {hint}'.strip())
        return None
    if not isinstance(v, kind):
        r.bad(field, f'should be {"text" if kind is str else "a list" if kind is list else "an object" if kind is dict else kind.__name__}. {hint}'.strip())
        return None
    if nonempty and not v:
        r.bad(field, f'is empty. {hint or "Fill it in."}')
        return None
    return v


def check_topic(r, field, tid, topics, name=None):
    if isinstance(tid, str) and PLACEHOLDER.search(tid):
        return False  # already reported as template text
    if tid == '':
        r.bad(field, 'is empty. Search for the idea with the explorer (explorer/index.html) or examples/quickstart.py and copy its ID, which starts with mt_.')
        return False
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
        if url == '':
            r.bad(f'{field}[{i}].url', 'is empty. Use a full https:// link or leave url out.')
        elif url is not None and not re.match(r'^https?://[^\s/]+\.[^\s]+$', str(url)):
            r.bad(f'{field}[{i}].url', f'{url!r} is not a web address. Use a full https:// link or leave url out.')


def check_license(rec, r):
    lic = rec.get('license')
    if not lic:
        r.bad('license', 'is missing. Use CC-BY-SA-4.0 to match the graph content, or another SPDX ID such as CC-BY-4.0.')
    elif lic == 'undecided':
        r.warn('license', 'is undecided. The contribution can be checked but not distributed until a licence is chosen.')
    elif lic not in LICENSES:
        r.warn('license', f'{lic!r} is not one of {", ".join(sorted(LICENSES))}. A maintainer will need to check it.')


def is_file(p):
    try:
        return p.is_file()
    except (OSError, ValueError):  # a name too long for the disk, or with characters no file can have
        return False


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
        ids = [c['id'] for c in concepts if isinstance(c, dict) and c.get('id')]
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
        if not isinstance(m, dict) or m.get('item') is None or m.get('quantity') is None:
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
        if p is not None and f.get('path') == '':
            r.bad(f'files[{i}].path', 'is empty. Give a path relative to this file, or remove this entry.')
        elif p is None or not f.get('path'):
            r.bad(f'files[{i}]', 'needs a path relative to this file and a role.')
        elif pathlib.PurePosixPath(f['path']).is_absolute() or '..' in pathlib.PurePosixPath(f['path']).parts:
            r.bad(f'files[{i}].path', 'must stay inside the activity folder (no leading / and no ..).')
        elif not is_file(p):
            r.bad(f'files[{i}].path', f'{f["path"]} was not found next to {path.name}. Add the file or remove this entry.')
    prov = need(rec, r, 'provenance', dict, hint='Add author, created, originality and sources.')
    if prov:
        for f in ('author', 'originality'):
            if not prov.get(f):
                r.bad(f'provenance.{f}', 'is missing.' + (' Say what is original and what is adapted, and from where.' if f == 'originality' else ' Name who wrote it.'))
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
        empty = [f for f in ('date', 'by') if v.get(f) == '']
        if v.get('status') == 'done' and empty:
            for f in empty:
                r.bad(f'review[{i}].{f}', ('is empty. Give the review date, like 2026-12-21' if f == 'date' else 'is empty. Say who did the review') + ', or set status to "unrun".')
        elif v.get('status') == 'done' and not (v.get('date') and v.get('by')):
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


class NotJson(Exception):
    pass


def no_repeats(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise NotJson(f'gives {json.dumps(k)} twice in the same object, so one value would be ignored. Keep one.')
        out[k] = v
    return out


# Match the default Python 3.11+ conversion limit on older interpreters too.
MAX_INTEGER_DIGITS = 4300


def contribution_integer(token):
    if len(token.lstrip('-')) > MAX_INTEGER_DIGITS:
        raise NotJson(f'contains a whole number with more than {MAX_INTEGER_DIGITS} digits. Use a shorter number.')
    return int(token)


def no_constant(word):
    raise NotJson(f'contains {word}, which is not valid JSON. Use an ordinary number.')


def validate(path, topics, edges, known_dirs):
    path = pathlib.Path(path).resolve()
    r = Report()
    try:
        rec = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=no_repeats,
                         parse_constant=no_constant, parse_int=contribution_integer)
    except FileNotFoundError:
        r.bad('file', 'was not found.')
        return None, r
    except OSError as e:
        r.bad('file', 'is a folder. Give the .json file inside it.' if path.is_dir() else f'could not be read ({e.strerror}).')
        return None, r
    except UnicodeDecodeError:
        r.bad('file', 'is not saved as UTF-8 text. Save it again with UTF-8 encoding.')
        return None, r
    except RecursionError:
        r.bad('file', 'is nested too deeply to be a contribution.')
        return None, r
    except NotJson as e:
        r.bad('file', str(e))
        return None, r
    except json.JSONDecodeError as e:
        r.bad('file', f'is not valid JSON ({e.msg} at line {e.lineno}, column {e.colno}). Check for a missing comma or quote there.')
        return None, r
    except ValueError:  # The interpreter may have a stricter integer conversion limit.
        r.bad('file', 'contains a number with too many digits to read. Use an ordinary number.')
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
        if any('\ud800' <= c <= '\udfff' for c in text):
            r.bad(field, 'contains half of a character, often a cut-off emoji, which cannot be saved. Delete it or type it again.')
    schema = SMALL_KINDS.get(kind) or json.loads((ROOT / 'schema/sparks-activity-1.schema.json').read_text(encoding='utf-8'))
    start = len(r.problems)
    rec = check_shape(rec, schema, r)
    before = len(r.problems)
    wrong_type = [f for f, m in r.problems[start:] if m.startswith('should be')]
    if kind == 'activity':
        check_activity(rec, r, topics, path, known_activity_ids(known_dirs, path))
    elif kind == 'explanation':
        check_explanation(rec, r, topics)
    elif kind == 'misconception':
        check_misconception(rec, r, topics)
    else:
        check_connection(rec, r, topics, edges)
    # A value of the wrong type was set aside, so it now looks missing. Report it once, with its exact path.
    r.problems[before:] = [(f, m) for f, m in r.problems[before:] if not any(w == f or w.startswith((f + '.', f + '[')) for w in wrong_type)]
    check_limits(rec, schema, r)
    # Someone looking at a field full of spaces should not be told it is missing.
    r.problems = [(f, re.sub(r'^is (missing|empty)\.', 'is blank: it has only spaces, line breaks or invisible characters.', m) if f in r.blanks else m) for f, m in r.problems]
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
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='backslashreplace')  # a character this terminal cannot show must not stop the check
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
