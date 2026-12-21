#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Developer examples and contribution checks work offline and agree with each other."""
import copy
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import validate_contribution as vc  # noqa: E402

FICTIONAL = ROOT / 'examples/activities/EX-001-cargo-raft/activity.json'
BROKEN = ROOT / 'examples/activities/broken/EX-002-broken.json'


def run(*cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)


class Quickstarts(unittest.TestCase):
    def test_python_and_javascript_print_the_expected_output_from_any_folder(self):
        expected = (ROOT / 'examples/expected-output.txt').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as elsewhere:
            py = run(sys.executable, '-I', str(ROOT / 'examples/quickstart.py'), cwd=elsewhere)
            js = run('node', str(ROOT / 'examples/quickstart.mjs'), cwd=elsewhere)
        self.assertEqual(py.returncode, 0, py.stderr)
        self.assertEqual(js.returncode, 0, js.stderr)
        self.assertEqual(py.stdout, expected, 'Rerun: python3 examples/quickstart.py > examples/expected-output.txt')
        self.assertEqual(js.stdout, py.stdout)

    def test_other_questions_agree_and_empty_search_explains_itself(self):
        for q in ['energy reserve', 'paper bridge', 'boyancy', 'zzzzqqq']:
            py = run(sys.executable, '-I', str(ROOT / 'examples/quickstart.py'), q, cwd=ROOT)
            js = run('node', str(ROOT / 'examples/quickstart.mjs'), q, cwd=ROOT)
            self.assertEqual((py.returncode, py.stdout), (js.returncode, js.stdout), q)
        empty = run(sys.executable, str(ROOT / 'examples/quickstart.py'), 'zzzzqqq', cwd=ROOT)
        self.assertEqual(empty.returncode, 1)
        self.assertIn('No match.', empty.stdout)


class Validator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topics, cls.edges = vc.load_graph(ROOT)

    def check(self, path, known=None):
        return vc.validate(path, self.topics, self.edges, known or [ROOT / 'examples/activities'])[1]

    def test_fictional_example_passes_and_matches_the_schema(self):
        from jsonschema import Draft202012Validator
        r = self.check(FICTIONAL)
        self.assertEqual(r.problems, [])
        schema = json.loads((ROOT / 'schema/sparks-activity-1.schema.json').read_text())
        Draft202012Validator(schema).validate(json.loads(FICTIONAL.read_text()))

    def test_broken_example_reports_each_problem_with_its_field(self):
        fields = [f for f, _ in self.check(BROKEN).problems]
        self.assertEqual(fields, ['id', 'concepts[0].id', 'concepts[1].nameAtPin', 'ageEstimate', 'files[0].path',
                                  'provenance.sources', 'license', 'review[0]'])
        out = run(sys.executable, str(ROOT / 'tools/validate_contribution.py'), str(BROKEN), cwd=ROOT)
        self.assertEqual(out.returncode, 1)
        self.assertIn('pick an unused one, for example EX-002', out.stdout)

    def test_filled_examples_pass_and_templates_ask_to_be_filled(self):
        for p in sorted((ROOT / 'examples/contributions').glob('*.json')):
            self.assertEqual(self.check(p).problems, [], p.name)
        for p in sorted((ROOT / 'contrib/templates').glob('*.json')):
            problems = self.check(p).problems
            self.assertTrue(problems, p.name)
            self.assertTrue(any('template text' in m for _, m in problems), p.name)

    def test_seeded_mistakes_are_rejected(self):
        base = json.loads(FICTIONAL.read_text())
        cases = {
            'absent sources': (lambda r: r['provenance'].__setitem__('sources', []), 'provenance.sources'),
            'bad link': (lambda r: r['provenance']['sources'][0].__setitem__('url', 'www.example'), 'provenance.sources[0].url'),
            'two primaries': (lambda r: r['concepts'][1].__setitem__('role', 'primary'), 'concepts'),
            'personal data': (lambda r: r.__setitem__('results', [{'name': 'Sam', 'score': 4}]), 'results'),
            'email': (lambda r: r['provenance'].__setitem__('author', 'pat@example.org'), 'provenance.author'),
            'bad id format': (lambda r: r.__setitem__('id', 'ex1'), 'id'),
            'missing topic name': (lambda r: r['concepts'][0].__setitem__('nameAtPin', None), 'concepts[0].nameAtPin'),
        }
        with tempfile.TemporaryDirectory() as d:
            for name, (mutate, field) in cases.items():
                rec = copy.deepcopy(base)
                mutate(rec)
                folder = pathlib.Path(d) / name.replace(' ', '-')
                shutil.copytree(FICTIONAL.parent, folder)
                (folder / 'activity.json').write_text(json.dumps(rec))
                fields = [f for f, _ in self.check(folder / 'activity.json', [pathlib.Path(d) / 'none']).problems]
                self.assertIn(field, fields, name)
            # A second activity reusing EX-001 in the same collection is a duplicate.
            dup = pathlib.Path(d) / 'dup'
            shutil.copytree(FICTIONAL.parent, dup)
            fields = [f for f, _ in self.check(dup / 'activity.json', [ROOT / 'examples/activities']).problems]
            self.assertEqual(fields, ['id'])

    def test_connection_changes_are_checked_against_the_graph(self):
        good = json.loads((ROOT / 'examples/contributions/connection-strength.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'c.json'
            def problems(**change):
                rec = dict(good, **change)
                p.write_text(json.dumps(rec))
                return [m for _, m in self.check(p).problems]
            # Adding the reverse of an existing link would make a loop.
            self.assertTrue(any('loop' in m for m in problems(change='add', topicId='mt_CDa5AVakLE', prerequisiteId='mt_e7179efcfaac8fe2')))
            self.assertTrue(any('already depends' in m for m in problems(change='add')))
            self.assertTrue(any('no existing link' in m for m in problems(change='remove', prerequisiteId='mt_0df627589564d732')))
            self.assertTrue(any('countercase' in m.lower() or 'manage without' in m for m in problems(counterexample='')))

    def test_unreadable_json_points_at_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'bad.json'
            p.write_text('{\n  "kind": "activity"\n  "id": "EX-003"\n}')
            msg = self.check(p).problems[0][1]
            self.assertIn('line 3', msg)


if __name__ == '__main__':
    unittest.main()
