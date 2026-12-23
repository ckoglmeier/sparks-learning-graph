# SPDX-License-Identifier: MIT
"""Checks for the explorer data, the Python toolkit and its agreement with the JavaScript toolkit."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'explorer' / 'python'))
sys.path.insert(0, str(ROOT / 'tools'))
import build_explorer_data  # noqa: E402
from sparks_graph import Graph, open_folder  # noqa: E402

DATA = ROOT / 'explorer' / 'data'
CASES = json.loads((ROOT / 'explorer' / 'tests' / 'search-cases.json').read_text())['cases']


def opts(case):
    return {k: case[k] for k in ('subject', 'age') if k in case}


class ExplorerData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = open_folder(DATA)
        cls.topics = json.loads((ROOT / 'data' / 'topics.json').read_text())['topics']

    def test_generated_files_are_current_and_deterministic(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix='sparks-explorer-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        build_explorer_data.build(ROOT, tmp)
        built = sorted(p.relative_to(tmp) for p in tmp.rglob('*.js'))
        committed = sorted(p.relative_to(DATA) for p in DATA.rglob('*.js'))
        self.assertEqual(built, committed)
        for rel in built:
            self.assertEqual((tmp / rel).read_bytes(), (DATA / rel).read_bytes(), str(rel))

    def test_every_topic_is_indexed_including_unconnected(self):
        self.assertEqual(len(self.graph), len(self.topics))
        unconnected = [t for t in self.graph.topics() if not t['connected']]
        self.assertGreater(len(unconnected), 0)
        for t in unconnected:
            self.assertEqual(self.graph.search(t['name'])['results'][0]['id'], t['id'], t['name'])

    def test_shared_cases(self):
        for case in CASES:
            with self.subTest(query=case['query']):
                r = self.graph.search(case['query'], **opts(case))
                ids = [x['id'] for x in r['results']]
                if case.get('empty'):
                    self.assertEqual(ids, [])
                    self.assertTrue(r['note'])
                if 'first' in case:
                    self.assertEqual(ids[0], case['first'])
                if 'top' in case:
                    self.assertEqual(ids[:len(case['top'])], case['top'])
                for absent in case.get('absent', []):
                    self.assertNotIn(absent, ids)
                if 'suggestion' in case:
                    self.assertIn(case['suggestion'], r['suggestions'])
                if 'noteIncludes' in case:
                    self.assertIn(case['noteIncludes'], r['note'])
                if case.get('notAmbiguous'):
                    self.assertFalse(r['ambiguous'])
                if 'connected' in case:
                    self.assertEqual(r['results'][0]['connected'], case['connected'])

    def test_one_shared_word_in_a_name_does_not_outrank_a_whole_question(self):
        g = Graph(json.loads((ROOT / 'explorer/tests/ranking-index.json').read_text()))
        self.assertEqual(g.search('What slows my bike down?')['results'][0]['id'], 'mt_bike')
        self.assertEqual(g.search('slow changes')['results'][0]['id'], 'mt_earth')
        self.assertEqual(g.search('slow')['results'][0]['id'], 'mt_earth')

    def test_resource_warnings(self):
        for words in ['No voting simulation is required', 'Draw a virtual image',
                      'Explain drag and lift', 'Slide the screen on an optical bench',
                      'Optional interactive version: drag a slider', 'Turn off a dripping tap',
                      'Use a paper diagram instead of a simulation']:
            self.assertFalse(build_explorer_data.mentions_digital_tool(words), words)
        for words in ['Use the simulation to model tides', 'Drag the slider on-screen',
                      'Tap the button in the app', 'Using a draggable optical-bench model']:
            self.assertTrue(build_explorer_data.mentions_digital_tool(words), words)
        mixed = [dict(screen=True, missing=False), dict(screen=False, missing=True)]
        warning = build_explorer_data.file_warning(mixed)
        self.assertIn('Some activities', warning)
        self.assertNotIn('screen', warning)
        self.assertIn('All activities', build_explorer_data.file_warning([mixed[1]]))
        self.assertIsNone(build_explorer_data.file_warning([mixed[0]]))

    def test_discussion_resources(self):
        records = [self.graph.guide(t['id']) for t in self.topics]
        guides = [g for g in records if not g['start']]
        self.assertEqual(len(guides), 6)
        for g in guides:
            for a in g['activities']:
                self.assertEqual(a['missing'], g['id'] in {'mt_Ns6Jw8Q4rB','mt_7pFq2NwV8s'})
                self.assertEqual(a['screen'], a['id'] == 'activity_0e3211addbc798e49fa32c48', a['title'])
        for g in records:
            self.assertFalse(any('Every recorded activity uses' in f['note'] for f in g['flags']))

    def test_guides_are_complete_and_links_resolve(self):
        ids = {t['id'] for t in self.topics}
        starts = related_guides = 0
        for t in self.topics:
            g = self.graph.guide(t['id'])
            self.assertIsNotNone(g, t['id'])
            self.assertTrue(g['check']['task'] and g['check']['answer'], t['id'])
            if g['start']:
                starts += 1
                self.assertIn(g['start'], {a['id'] for a in g['activities']})
            else:
                self.assertTrue(any(f['code'] == 'discussion-start' for f in g['flags']), t['id'])
            for link in g['background'] + g['next'] + g['related']:
                self.assertIn(link['id'], ids)
            # Related ideas only fill an empty next step, never repeat the topic or its own links.
            if g['next']:
                self.assertEqual(g['related'], [], t['id'])
            own = {t['id']} | {x['id'] for x in g['background']}
            self.assertFalse(own & {x['id'] for x in g['related']}, t['id'])
            if g['related']:
                related_guides += 1
            for e in g['misconceptions']:
                self.assertTrue(e['response'], t['id'])
                if e['revisit']:
                    self.assertIn(e['revisit']['id'], ids)
            self.assertEqual([x['id'] for x in g['background']], [x['id'] for x in self.graph.prerequisites(t['id'])])
            self.assertEqual([x['id'] for x in g['next']], [x['id'] for x in self.graph.what_next(t['id'])])
        self.assertGreater(starts, len(self.topics) * 0.99)
        self.assertGreater(related_guides, 300)  # most topics with no recorded next step get neighbours

    def test_pilot_guides_are_reviewed(self):
        for tid in ['mt_0df627589564d732', 'mt_84988393c9e342de', 'mt_d1f48410cd8b4254', 'mt_9401faebe1804335', 'mt_qgb76wHN2X']:
            g = self.graph.guide(tid)
            self.assertEqual(g['review']['status'], 'reviewed')
            self.assertEqual(g['start'], g['review']['startActivityId'])

    def test_unknown_alias_or_review_target_is_rejected(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix='sparks-explorer-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        for name in ['data', 'extensions', 'RELEASE-MANIFEST.json']:
            src = ROOT / name
            (shutil.copytree if src.is_dir() else shutil.copy)(src, tmp / name)
        aliases = tmp / 'extensions/sparks/search-aliases.json'
        doc = json.loads(aliases.read_text())
        doc['aliases'].append({'topicId': 'mt_missing', 'phrases': ['x'], 'reason': 'seeded'})
        aliases.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, 'unknown topic'):
            build_explorer_data.build(tmp, tmp / 'out')


@unittest.skipUnless(shutil.which('node'), 'Node is not installed')
class Agreement(unittest.TestCase):
    """The JavaScript and Python toolkits return identical results."""

    def test_same_results(self):
        graph = open_folder(DATA)
        queries = [[c['query'], opts(c)] for c in CASES]
        topics = sorted(graph.topics(), key=lambda t: t['id'])
        for i, t in enumerate(topics[::12]):
            queries.append([t['name'], {}])
            queries.append([' '.join(t['name'].split()[:1]) + ' why', {'age': t['ages'][0]} if i % 2 else {}])
        tmp = pathlib.Path(tempfile.mkdtemp(prefix='sparks-agree-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / 'q.json').write_text(json.dumps(queries))
        out = subprocess.run(['node', str(ROOT / 'explorer/tests/run-search.js'), str(tmp / 'q.json')],
                             check=True, capture_output=True, text=True).stdout
        js = json.loads(out)
        py = [json.loads(json.dumps(graph.search(q, **o), sort_keys=True)) for q, o in queries]
        self.assertEqual(len(js), len(py))
        for a, b, q in zip(py, js, queries):
            self.assertEqual(a, b, q)


if __name__ == '__main__':
    unittest.main()
