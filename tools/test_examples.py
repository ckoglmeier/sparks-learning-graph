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

    def cli(self, rec, folder):
        """Run the real command on a copy of the example with this record; return (exit code, output)."""
        path = pathlib.Path(folder) / 'raft' / 'activity.json'
        shutil.rmtree(path.parent, ignore_errors=True)
        shutil.copytree(FICTIONAL.parent, path.parent)
        path.write_text(rec if isinstance(rec, str) else json.dumps(rec))
        r = run(sys.executable, '-I', str(ROOT / 'tools/validate_contribution.py'), str(path), '--known', str(path.parent / 'none'), cwd=folder)
        self.assertNotIn('Traceback', r.stdout + r.stderr)
        return r.returncode, r.stdout

    def test_unexpected_fields_and_wrong_types_name_the_exact_field(self):
        base = json.loads(FICTIONAL.read_text())
        cases = {
            'nested scores': (lambda r: r['task'].__setitem__('scores', [1, 2]), 'task.scores', 'learner or personal'),
            'nested learner name': (lambda r: r['task'].__setitem__('learnerName', 'Test Child'), 'task.learnerName', 'learner or personal'),
            'topic ID in a list': (lambda r: r['concepts'][0].__setitem__('id', [r['concepts'][0]['id']]), 'concepts[0].id', 'should be text, not a list'),
            'topic ID as an object': (lambda r: r['concepts'][1].__setitem__('id', {'id': 'x'}), 'concepts[1].id', 'should be text, not an object'),
            'role in a list': (lambda r: r['concepts'][0].__setitem__('role', ['primary']), 'concepts[0].role', 'should be text'),
            'licence in a list': (lambda r: r.__setitem__('license', ['MIT']), 'license', 'should be text'),
            'concept as text': (lambda r: r['concepts'].__setitem__(1, 'mt_x'), 'concepts[1]', 'should be an object'),
            'step as an object': (lambda r: r['task']['steps'].__setitem__(1, {'do': 'x'}), 'task.steps[1]', 'should be text'),
            'files as text': (lambda r: r.__setitem__('files', 'child.md'), 'files', 'should be a list'),
            'file path as a number': (lambda r: r['files'][0].__setitem__('path', 4), 'files[0].path', 'should be text'),
            'age as true': (lambda r: r['ageEstimate'].__setitem__('min', True), 'ageEstimate.min', 'should be a whole number'),
            'review as text': (lambda r: r['review'].__setitem__(0, 'done'), 'review[0]', 'should be an object'),
            'extra review field': (lambda r: r['review'][0].__setitem__('mood', 'x'), 'review[0].mood', 'not part of the format'),
            'extra source field': (lambda r: r['provenance']['sources'][0].__setitem__('student_id', 7), 'provenance.sources[0].student_id', 'learner or personal'),
            'extra top-level field': (lambda r: r.__setitem__('stepz', []), 'stepz', 'not part of the format'),
            'empty step': (lambda r: r['task']['steps'].__setitem__(0, ''), 'task.steps[0]', 'is empty'),
            'unknown file role': (lambda r: r['files'][0].__setitem__('role', 'poster'), 'files[0].role', 'child-sheet'),
        }
        with tempfile.TemporaryDirectory() as d:
            code, out = self.cli(base, d)
            self.assertEqual(code, 0, out)
            for name, (mutate, field, advice) in cases.items():
                with self.subTest(name):
                    rec = copy.deepcopy(base)
                    mutate(rec)
                    code, out = self.cli(rec, d)
                    self.assertEqual(code, 1, out)
                    line = [l for l in out.splitlines() if l.startswith(f'  ✗ {field}: ')]
                    self.assertEqual(len(line), 1, out)
                    self.assertIn(advice, line[0])
                    self.assertNotIn('Test Child', out)  # a reported name is not repeated

    def test_other_contribution_kinds_reject_unexpected_fields_and_types(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ('misconception-floating', 'connection-strength'):
                base = json.loads((ROOT / f'examples/contributions/{name}.json').read_text())
                self.assertEqual(self.cli(base, d)[0], 0, name)
                for change, field in [({'learnerName': 'x'}, 'learnerName'), ({'topicId': [base['topicId']]}, 'topicId'),
                                      ({'author': {'name': 'x'}}, 'author'), ({'license': []}, 'license'),
                                      ({'sources': [dict(base['sources'][0], scores=[1])]}, 'sources[0].scores')]:
                    code, out = self.cli(dict(base, **change), d)
                    self.assertEqual(code, 1, out)
                    self.assertIn(f'  ✗ {field}: ', out)

    def test_nothing_the_schema_rejects_gets_through_and_nothing_crashes(self):
        """Put a wrong value at every place in the example, and an extra field in every object."""
        from jsonschema import Draft202012Validator
        schema = Draft202012Validator(json.loads((ROOT / 'schema/sparks-activity-1.schema.json').read_text()))
        base = json.loads(FICTIONAL.read_text())

        def places(value, path=()):
            yield path
            for k, v in (value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()):
                yield from places(v, path + (k,))

        def at(rec, path):
            for k in path:
                rec = rec[k]
            return rec
        tried = 0
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d) / 'raft'
            shutil.copytree(FICTIONAL.parent, folder)
            p = folder / 'activity.json'
            for path in places(base):
                variants = []
                if path:
                    for wrong in (None, True, -1, 1.5, '', 'x', [], [1, 2], {}, {'a': 1}, [[]], '\u0000', 'x' * 5000):
                        rec = copy.deepcopy(base)
                        at(rec, path[:-1])[path[-1]] = wrong
                        variants.append(rec)
                if isinstance(at(base, path), dict):
                    rec = copy.deepcopy(base)
                    at(rec, path)['extra'] = 1
                    variants.append(rec)
                for rec in variants:
                    p.write_text(json.dumps(rec))
                    problems = self.check(p, [pathlib.Path(d) / 'none']).problems
                    tried += 1
                    if not schema.is_valid(rec):
                        self.assertTrue(problems, (path, str(rec)[:80]))
        self.assertGreater(tried, 800)

    def test_unreadable_files_are_explained(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'x.json'
            for data, words in [(b'\xff\xfe{}', 'UTF-8'), (b'[' * 100000, 'nested'), (b'{"schemaVersion": NaN}', 'NaN'),
                                (b'{"kind": "activity", "kind": "activity"}', 'twice'), (b'[]', 'one JSON object')]:
                p.write_bytes(data)
                self.assertIn(words, self.check(p).problems[0][1])
            self.assertIn('folder', self.check(pathlib.Path(d)).problems[0][1])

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
