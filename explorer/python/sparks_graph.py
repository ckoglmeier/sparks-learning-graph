# SPDX-License-Identifier: MIT
"""Sparks Learning Graph toolkit for Python 3.8+. Standard library only, no network.

    from sparks_graph import open_folder
    graph = open_folder('explorer/data')
    hit = graph.search('Why do boats float?')['results'][0]
    graph.guide(hit['id'])

The search matches explorer/sparks-graph.js exactly; explorer/tests/search-cases.json checks both.
"""
import json
import pathlib
import re
import unicodedata

FORMAT = 'sparks-graph-explorer/1'
WEIGHTS = [10, 9, 3, 4, 2, 1.5]  # name, alias, prompt, activity, text, misconception
FIELDS = ['name', 'alias', 'prompt', 'activity', 'text', 'misconception']
STOPWORDS = set('''a about after an and any are as at be because been being but by can could did do does doing
for from get gets had has have how i if in into is it its me my of on or our should so some than that the their
them then there these they thing things this those to us was we were what when where which who why will with
would you your child children kid kids learner learners student students teach teaching learn learning
make makes made idea ideas'''.split())


def normalize(text):
    text = unicodedata.normalize('NFKD', str('' if text is None else text).lower())
    text = ''.join(c for c in text if not ('\u0300' <= c <= '\u036f'))
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def stem(w):
    if w in ('caring', 'cared'):
        return 'care'  # not “car”
    if len(w) <= 3:
        return w
    if w.endswith('ies') and len(w) > 4:
        return w[:-3] + 'y'
    for suf in ('ing', 'ed'):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[:-len(suf)]
            if len(w) >= 4 and w[-1] == w[-2] and w[-1] not in 'lsz':
                w = w[:-1]
            return w
    for suf in ('sses', 'shes', 'ches', 'xes', 'zes'):
        if w.endswith(suf):
            return w[:-2]
    if w.endswith('s') and not w.endswith('ss') and not w.endswith('us') and not w.endswith('is'):
        return w[:-1]
    return w


def tokens(text):
    return [stem(w) for w in normalize(text).split(' ') if len(w) > 1 and w not in STOPWORDS]


def shard_of(topic_id, shards=256):
    h = 0x811C9DC5
    for b in topic_id.encode('utf-8'):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h % shards


def parse_container(text):
    lines = text.split('\n')
    if len(lines) < 4 or lines[1] != 'SparksGraphData.receive(' or lines[3] != ');':
        raise ValueError('Not a SparksGraphData file')
    return json.loads(lines[2])


def _round3(x):
    import math
    return math.floor(x * 1000 + 0.5) / 1000


def _distance(a, b, limit):
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i]
        for j in range(1, len(b) + 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1)))
        prev = cur
    return prev[len(b)]


def _unique(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


class Graph:
    def __init__(self, index, load_shard=None):
        if (index.get('version') or {}).get('format') != FORMAT:
            raise ValueError('Unsupported index format')
        self.index = index
        self.version = index['version']
        self.attribution = index['attribution']
        self.subjects = index['subjects']
        self._load_shard = load_shard
        self._shards = {}
        self._topics, self._pre, self._next, self._df = {}, {}, {}, {}
        for t in index['topics']:
            sets = [set(f.split(' ')) if f else set() for f in t['f']]
            self._topics[t['id']] = dict(t, sets=sets, phrases=[set(tokens(p)) for p in t['ph'][1:]])
            self._pre[t['id']], self._next[t['id']] = [], []
            for w in set().union(*sets):
                self._df[w] = self._df.get(w, 0) + 1
        for to, frm, strength, reason in index['edges']:
            e = {'to': to, 'from': frm, 'strength': 'needed' if strength == 'h' else 'helpful', 'reason': reason}
            self._pre[to].append(e)
            self._next[frm].append(e)

    def __len__(self):
        return len(self._topics)

    @staticmethod
    def _brief(t):
        return {'id': t['id'], 'name': t['n'], 'subject': t['s'], 'domain': t['d'], 'ages': t['a'],
                'connected': t['c'], 'sparks': t['sp']}

    def topic(self, topic_id):
        t = self._topics.get(topic_id)
        return self._brief(t) if t else None

    def topics(self):
        return [self._brief(t) for t in self._topics.values()]

    def _links(self, edges, key):
        out = [{'id': e[key], 'name': self._topics[e[key]]['n'], 'strength': e['strength'], 'reason': e['reason']} for e in edges]
        return sorted(out, key=lambda l: (l['strength'] != 'needed', l['name'], l['id']))

    def prerequisites(self, topic_id):
        return self._links(self._pre[topic_id], 'from') if topic_id in self._pre else None

    def what_next(self, topic_id):
        return self._links(self._next[topic_id], 'to') if topic_id in self._next else None

    def _suggest(self, qt):
        out = []
        for q in qt:
            if q in self._df:
                out.append(q)
                continue
            limit = 2 if len(q) >= 6 else 1
            best = None
            for w, n in self._df.items():
                if len(w) < 3:
                    continue
                d = _distance(q, w, limit)
                if d <= limit and (best is None or d < best[1] or (d == best[1] and (n > best[2] or (n == best[2] and w < best[0])))):
                    best = (w, d, n)
            out.append(best[0] if best else None)
        if any(w and w != qt[i] for i, w in enumerate(out)):
            return [' '.join(w for w in out if w)]
        return []

    def search(self, query, subject=None, age=None, limit=10):
        norm = normalize(query)
        qt = _unique(tokens(query))
        base = {'query': '' if query is None else str(query), 'terms': qt, 'results': [], 'ambiguous': False,
                'note': None, 'suggestions': [], 'version': self.version['dataset']}
        if not qt:
            base['note'] = ('Every word in that search is very common. Add the idea you are looking for, such as “floating” or “fair test”.'
                            if norm else 'Type a word or a question.')
            return base
        weights = [1 + 50 / (self._df.get(q, 0) + 5) for q in qt]
        total, terms = 0, set(qt)
        for w in weights:  # added in order, like the JavaScript twin (sum() rounds differently from Python 3.12)
            total += w
        hits, hit_terms = [], set()
        for t in self._topics.values():
            if subject and t['s'] != subject:
                continue
            if age is not None and not (t['a'][0] <= age <= t['a'][1]):
                continue
            matched, score, named, named_words, reasons = 0, 0, 0, 0, []
            # A reviewed phrase names the topic only when all its words are in the search: “rolling dice” is not “rolling stops”.
            phrase_words = set().union(*(p for p in t['phrases'] if p <= terms))
            for i, q in enumerate(qt):
                best, field = 0, -1
                for f in range(6):
                    words = t['sets'][f]
                    w = 0
                    if q in words:
                        w = WEIGHTS[f]
                    elif len(q) >= 4:
                        for x in words:
                            if len(x) >= 4 and (x.startswith(q) or q.startswith(x)):
                                w = WEIGHTS[f] * 0.5
                                break
                    if w > best:
                        best, field = w, f
                if best > 0:
                    matched += 1
                    score += best * weights[i]
                    if field == 0 or q in phrase_words:
                        named += weights[i]
                        named_words += 1
                    reasons.append({'term': q, 'field': FIELDS[field]})
                    hit_terms.add(q)
            bonus, exact = 0, False
            ph = t['ph']
            if norm == ph[0]:
                bonus, exact = 1000, True
                reasons.insert(0, {'term': norm, 'field': 'exact name'})
            elif norm in ph[1:]:
                bonus = 500
                reasons.insert(0, {'term': norm, 'field': 'reviewed phrase'})
            elif norm in t['at']:
                bonus = 300
                reasons.insert(0, {'term': norm, 'field': 'activity title'})
            elif ' ' in norm and norm in ph[0]:
                bonus = 50
            elif ' ' in norm and any(norm in p for p in ph[1:]):
                bonus = 40
            if not matched and not bonus:
                continue
            if bonus >= 300:
                matched = len(qt)
            # Direct: the topic's name or reviewed phrases cover half the words of the search, or a third of it by how
            # telling each word is. One common word is not enough: “slow” alone does not make a question about a bike
            # slowing down a question about Fast & Slow Earth Changes.
            direct = bonus > 0 or named_words * 2 >= len(qt) or named * 3 >= total
            hits.append({'t': t, 'matched': matched, 'score': score + bonus, 'reasons': reasons, 'exact': exact,
                         'strong': bonus >= 300, 'direct': direct, 'named': bonus > 0 or any(r['field'] in ('name', 'alias') for r in reasons)})
        # When some topics are named for the search, leave out ones that only mention part of it in passing.
        if any(h['direct'] for h in hits):
            hits = [h for h in hits if h['named'] or h['matched'] == len(qt)]
        hits.sort(key=lambda h: (-h['direct'], -h['matched'], -h['score'], h['t']['a'][0], h['t']['n'], h['t']['id']))
        results = [dict(self._brief(h['t']), score=_round3(h['score']), matched=h['matched'], of=len(qt),
                        exact=h['exact'], direct=h['direct'], reasons=h['reasons']) for h in hits[:limit]]
        out = dict(base, results=results)
        if not results:
            out['suggestions'] = self._suggest(qt)
            out['note'] = ('Nothing matches with these filters. Try clearing the subject or age.'
                           if (subject or age is not None) else 'No topic matches that search.')
        else:
            missed = [q for q in qt if q not in hit_terms]
            if missed:
                out['note'] = 'No topic mentions “' + '”, “'.join(missed) + '”. Showing matches for the other words.'
            if len(hits) > 1:
                a, b = hits[0], hits[1]
                if not a['strong'] and a['direct'] == b['direct'] and a['matched'] == b['matched'] and b['score'] >= 0.85 * a['score'] and a['t']['s'] != b['t']['s']:
                    out['ambiguous'] = True
                    out['note'] = ((out['note'] + ' ') if out['note'] else '') + \
                        f"This matches ideas in {a['t']['s']} and {b['t']['s']}. Choose the one you mean, or filter by subject."
        return out

    def resolve(self, query, **opts):
        r = self.search(query, limit=1, **opts)['results']
        return r[0]['id'] if r else None

    def guide(self, topic_id):
        if topic_id not in self._topics:
            return None
        n = shard_of(topic_id, self.index['shards'])
        if n not in self._shards:
            if not self._load_shard:
                raise RuntimeError('No shard loader: guides need the files in data/guides/')
            self._shards[n] = self._load_shard(n)
        return self._shards[n]['guides'].get(topic_id)

    def activities(self, topic_id):
        g = self.guide(topic_id)
        return g and [dict(a, start=a['id'] == g['start']) for a in g['activities']]

    def misconceptions(self, topic_id):
        g = self.guide(topic_id)
        return g and g['misconceptions']


def open_folder(path):
    root = pathlib.Path(path)
    read = lambda name: parse_container((root / name).read_text(encoding='utf-8'))
    return Graph(read('index.js'), lambda n: read(f'guides/g{n:03d}.js'))
