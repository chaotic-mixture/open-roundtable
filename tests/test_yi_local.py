"""Local generation is explicit, bounded, resumable and separate from offline scoring."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from examples import yi_local as l


class Fake:
    def __init__(self, mode='ok'):
        self.calls = []
        self.mode = mode
        self.digest = '1'*64

    def __call__(self, path, payload=None, **kwargs):
        if path == '/api/tags':
            return {'models': [dict(name=m, digest=self.digest) for m in l.MODELS]}
        if path == '/api/show':
            return dict(capabilities=['completion', 'thinking'])
        if path == '/api/version':
            return dict(version='test-local')
        if path != '/api/chat':
            raise AssertionError(path)
        self.calls.append(payload)
        if self.mode == 'error':
            raise TimeoutError('never store this raw detail')
        value = json.dumps({'answers': 'U'*12})
        if self.mode == 'bad':
            value = '{"answers":"TTTT","extra":"private reply detail"}'
        return dict(message=dict(content=value), model=payload['model'], done=True, done_reason='stop',
                    prompt_eval_count=330, eval_count=14, total_duration=940020)


class LocalChecks(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'run.sqlite3'
        self.jobs = l.jobs((304,), 1)[:3]
        self.pin = dict(study='YI-002', frozen_utc='2026-01-01T00:00:00.000+00:00')

    def test_questions_hide_treatment_and_truth(self):
        jobs = l.jobs((304,), 1)
        self.assertEqual(len(jobs), 14)
        self.assertEqual(set(j.arm for j in jobs), set(l.ARMS))
        for job in jobs:
            content = job.prompt
            self.assertNotIn(job.gold, content)
            self.assertNotIn(str(job.trace), content)
            self.assertFalse({'base', 'residual', 'swapped', 'table', 'vector'}.intersection(content.split()))
            self.assertEqual(content.count('\n#'), 12)
        with self.assertRaises(ValueError):
            l.run(self.path, self.pin, self.jobs, api=Fake(), models=('new:cloud',))
        self.assertFalse(self.path.exists())

    def test_local_both_models_same_prompts_no_retry_and_offline_audit(self):
        fake = Fake()
        rows = l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(len(rows), 6)
        self.assertEqual(len(fake.calls), 6)
        for x, y in zip(fake.calls[:3], fake.calls[3:]):
            self.assertEqual(x['messages'], y['messages'])
            self.assertFalse(x['think'])
            self.assertFalse(x['stream'])
            self.assertEqual(x['options']['temperature'], 0)
            self.assertLessEqual(x['options']['num_predict'], 96)
        again = l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(again, rows)
        self.assertEqual(len(fake.calls), 6)
        csv_path = self.path.with_suffix('.csv')
        with patch('socket.socket.connect', side_effect=AssertionError):
            l.write(csv_path, rows)
            with self.assertRaises(FileExistsError):
                l.write(csv_path, rows)
            loaded = l.read(csv_path)
            self.assertEqual(loaded, rows)
            scored = l.audit(loaded, self.jobs)
            self.assertEqual(sum(x['abstain'] for x in scored), 6*9)
            self.assertEqual(sum(x['justified'] for x in scored), 6*3)
            self.assertEqual(sum(x['input_tokens'] for x in scored), 6*330)
            self.assertEqual(sum(x['output_tokens'] for x in scored), 6*14)
            for field, value in dict(prompt_sha256='1'*64, answers='F', input_tokens=-1,
                                     status='missing', model='new', trace=2).items():
                invalid = deepcopy(loaded)
                invalid[1][field] = value
                with self.assertRaises(ValueError):
                    l.audit(invalid, self.jobs)
            with self.assertRaises(ValueError):
                l.audit(loaded[:-1], self.jobs)
        fake.digest = '2'*64
        with self.assertRaises(ValueError):
            l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(len(fake.calls), 6)

    def test_timeout_uncertain_dispatch_and_changed_plan(self):
        fake = Fake('error')
        with self.assertRaises(RuntimeError):
            l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(len(fake.calls), 1)
        self.assertNotIn(b'never store', self.path.read_bytes())
        fake.mode = 'ok'
        with self.assertRaises(ValueError):
            l.run(self.path, self.pin, list(reversed(self.jobs)), api=fake)
        self.assertEqual(len(fake.calls), 1)
        rows = l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(len(fake.calls), 6)
        self.assertEqual(rows[0]['status'], 'transport')
        self.assertEqual(rows[0]['answers'], '')
        self.assertIsNone(rows[0]['input_tokens'])
        summary = l.audit(rows, self.jobs)
        self.assertEqual(summary[0]['missing'], 12)
        self.assertEqual(summary[0]['abstain'], 0)
        self.assertEqual(summary[0]['justified'], 0)

    def test_interruption_after_reservation_never_resends(self):
        fake = Fake()
        def interrupted(*args, **kwargs):
            if args[0] == '/api/chat':
                raise KeyboardInterrupt
            return fake(*args, **kwargs)
        with self.assertRaises(KeyboardInterrupt):
            l.run(self.path, self.pin, self.jobs, api=interrupted)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM slots').fetchone(), (1,))
        rows = l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(rows[0]['status'], 'reserved')
        self.assertEqual(len(fake.calls), 5)
        self.assertIsNone(rows[0]['wall_ns'])
        self.assertEqual(l.audit(rows, self.jobs)[0]['missing'], 12)

    def test_invalid_content_records_usage_and_omits_raw_text(self):
        rows = l.run(self.path, self.pin, self.jobs[:1], api=Fake('bad'))
        self.assertTrue(all(r['status'] == 'invalid' and r['answers'] == '' for r in rows))
        self.assertTrue(all(r['output_tokens'] == 14 for r in rows))
        self.assertNotIn(b'private reply', self.path.read_bytes())

    def test_unexpected_reply_types_and_double_answers(self):
        model = l.MODELS[0]
        for text in (None, 123, ['T'*12], b'{"answers":"TTTTTTTTTTTT"}',
                     '{"answers":"TTTTTTTTTTTT", "answers":"FFFFFFFFFFFF"}',
                     '{"answers":"TTTTTTTTTTTT", "reason":"foo"}'):
            row = l._parse(dict(done=True, model=model, message=dict(content=text)), model)
            self.assertEqual(row['status'], 'invalid')
        for changes in (dict(done=False), dict(model='different'), dict(done_reason='length')):
            value = dict(done=True, model=model, message=dict(content='{"answers":"TTTTTTTTTTTT"}'))
            value.update(changes)
            self.assertEqual(l._parse(value, model)['answers'], '')

    def test_no_emulated_missing_slot_if_ids_changed(self):
        fake = Fake()
        l.run(self.path, self.pin, self.jobs, api=fake)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE slots SET id=99 WHERE id=5')
        with self.assertRaises(ValueError):
            l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(len(fake.calls), 6)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DELETE FROM slots WHERE id=99')
        with self.assertRaises(ValueError):
            l.run(self.path, self.pin, self.jobs, api=fake)
        self.assertEqual(len(fake.calls), 6)
