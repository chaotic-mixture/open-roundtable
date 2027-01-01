"""A local control for answer scope and format on new traces."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from examples import yi_questions as q


class ModelStub:
    def __init__(self):
        self.inferences = []
        self.fault = False

    def __call__(self, path, payload=None, **kw):
        if path == '/api/version':
            return dict(version='test')
        if path == '/api/tags':
            return dict(models=[dict(name=m, digest='e'*64) for m in q.MODELS])
        if path == '/api/show':
            return dict(capabilities=['completion', 'thinking'])
        if path != '/api/chat':
            raise AssertionError(path)
        self.inferences.append(payload)
        if self.fault:
            raise TimeoutError('sensitive body')
        keys = payload['format']['required']
        content = {'answers': 'U'*12} if keys == ['answers'] else dict.fromkeys(keys, 'U')
        return dict(model=payload['model'], done=True, message=dict(content=json.dumps(content)),
                    prompt_eval_count=100, eval_count=17, total_duration=23000)


class QuestionChecks(TestCase):
    def setUp(self):
        self.batch = q.jobs((427,))
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'local.sqlite3'
        self.pin = dict(frozen_utc='2026-12-31T12:34:56.111+00:00')

    def test_same_pairs_and_slots_repeat_for_both_models(self):
        self.assertEqual(len(self.batch), 56)
        for arm in ('none', 'table13'):
            group = [j for j in self.batch if j.arm == arm and j.regime == 'regular']
            self.assertEqual(Counter(j.layout for j in group), {'packed': 1, 'keyed': 1, 'single': 12})
            def checks(job):
                return {line for line in job.prompt.splitlines() if line.startswith('#')}
            a, b = [j for j in group if j.layout != 'single']
            self.assertEqual(checks(a), checks(b))
            self.assertEqual(set.union(*(checks(j) for j in group if j.layout == 'single')), checks(a))
            self.assertEqual(a.expected, b.expected)
            self.assertEqual(a.expected.count('U'), 3 if arm == 'table13' else 12)
            for j in group:
                self.assertNotIn(str(j.trace), j.prompt)
                self.assertNotIn('table13', j.prompt)
                self.assertIn(len(j.expected), (1, 12))

    def test_exact_keys_checked_and_reordered(self):
        job = next(j for j in self.batch if j.layout == 'keyed')
        keys = job.schema['required']
        content = {k: value for k, value in zip(keys, 'TUF'*4)}
        self.assertEqual(q.extract(job, json.dumps(dict(reversed(content.items())))), 'TUF'*4)
        for raw in ('{}', '{"q01":"U","q01":"U"}', json.dumps(dict(content, extra='U')),
                    json.dumps(dict(content, q01='UT')), json.dumps(dict(content, q01=True))):
            with self.assertRaises(ValueError):
                q.extract(job, raw)
        job = next(j for j in self.batch if j.layout == 'packed')
        with self.assertRaises(ValueError):
            q.extract(job, json.dumps({'answers': 'T'*11}))

    def test_journal_resume_usage_no_calls_on_verification(self):
        service = ModelStub()
        rows = q.run(self.path, self.pin, self.batch, api=service)
        self.assertEqual(len(rows), 112)
        again = q.run(self.path, self.pin, self.batch, api=service)
        self.assertEqual(again, rows)
        self.assertEqual(len(service.inferences), 112)
        for x, y in zip(service.inferences[:56], service.inferences[56:]):
            self.assertEqual(x['messages'], y['messages'])
            self.assertEqual(x['format'], y['format'])
            self.assertFalse(x['think'])
            self.assertEqual(x['options']['num_predict'], 192)
        with patch('socket.socket.connect', side_effect=AssertionError):
            path = self.path.with_suffix('.csv')
            q.export(self.path, self.pin, self.batch, path)
            self.assertEqual(q.read(path), rows)
            scored = q.audit(rows, self.batch)
            self.assertEqual(sum(r['answered'] for r in scored), 288)
            self.assertEqual(sum(r['justified'] for r in scored), 180)
            self.assertEqual(sum(r['abstain'] for r in scored), 108)
            self.assertEqual(sum(r['input_tokens'] for r in scored), 11200)
            self.assertEqual(sum(r['missing'] for r in scored), 0)
            with self.assertRaises(ValueError):
                q.audit(rows[::-1], self.batch)
            with self.assertRaises(ValueError):
                q.audit(rows[:-1], self.batch)
            for field, value in (('answers', 'U'*13), ('status', 'invalid'), ('input_tokens', True),
                                 ('service_ns', -1), ('started_utc', 'yesterday'), ('wall_ns', None)):
                with self.assertRaises(ValueError):
                    q.audit([dict(rows[0], **{field: value})]+rows[1:], self.batch)
            with self.assertRaises(FileExistsError):
                q.export(self.path, self.pin, self.batch, path)

    def test_transport_unknown_and_resume_never_manufactures_an_answer(self):
        service = ModelStub()
        service.fault = True
        with self.assertRaises(RuntimeError):
            q.run(self.path, self.pin, self.batch, api=service)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM slots').fetchone(), (1,))
        self.assertNotIn(b'sensitive body', self.path.read_bytes())
        service.fault = False
        with self.assertRaises(ValueError):
            q.run(self.path, self.pin, self.batch[1:], api=service)
        rows = q.run(self.path, self.pin, self.batch, api=service)
        self.assertEqual(len(service.inferences), 112)
        score = q.audit(rows, self.batch)[0]
        self.assertEqual(score['missing'], len(self.batch[0].expected))
        self.assertEqual(score['answered']+score['justified'], 0)
        self.assertIsNone(score['input_tokens'])
