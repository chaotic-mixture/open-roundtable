"""A calculator can spend a credit and supply a fact without becoming a second voter."""
from collections import Counter
from contextlib import closing, redirect_stdout
from fractions import Fraction
import io
from itertools import permutations
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples import arithmetic_advice as task, arithmetic_report as report
from examples.civic_audit import accounts, read_turns
from examples.civic_cases import LOCAL, canonical, digest
from examples.evidence_run import SCHEMA, ballot
from open_roundtable.core import Kernel


def fixed(name, msg, row, *, seed, limit, local_digest):
    if name != LOCAL or not 61000 <= seed < 61018 or limit != 512 or local_digest != 'fixed':
        raise AssertionError('settings mismatch')
    row.update(attempted=True, input=120, output=18)
    return canonical(ballot(dict(vote='A', reason='equity', facts='TFT')))


class ArithmeticDesign(unittest.TestCase):
    def test_balanced_pairs_and_independent_labels(self):
        self.assertEqual(digest(task.design()), 'b102233d16bc2ff80d23d4c269a9bc556044191c67e3ba810bd5cbd56b2c5866')
        schedule = list(task.plan())
        self.assertEqual(len(schedule), 36)
        self.assertEqual(len({c.reports for _, c, _, _ in schedule}), 36)
        for name in task.CENTERS:
            block = [(c, order) for _, c, _, order in schedule if c.theme == name]
            self.assertCountEqual([o for c, o in block[::2]], permutations(task.ARMS))
            self.assertEqual(sum(c.higher for c, _ in block[::2]), 3)
            for (x, order), (y, reverse) in zip(block[::2], block[1::2]):
                self.assertEqual(order[::-1], reverse)
                self.assertEqual(x.seed, y.seed)
                self.assertEqual(x.theme, y.theme)
                self.assertEqual(x.boundary, y.boundary)
                self.assertEqual(x.values[::2], y.values[::2])
                self.assertEqual(sum(a != b for a, b in zip(x.values, y.values)), 1)
                self.assertNotEqual(x.key[-1], y.key[-1])
                for case in (x, y):
                    a, xpc, b, ypc = case.values
                    left, right = a * Fraction(xpc, 100), b * Fraction(ypc, 100)
                    if case.theme == 'shade':
                        local = (a < 4000, Fraction(ypc, 100) >= Fraction(1, 2))
                    elif case.theme == 'internet':
                        local = (left >= 2000, b >= 3000)
                    else:
                        local = (left >= 1600, right < 1620)
                    self.assertEqual(case.key, ''.join('T' if v else 'F' for v in (*local, left > right)))
                    if not case.higher:
                        self.assertEqual(left == right, case.boundary == 'equality')
        self.assertEqual(Counter(c.boundary for _, c, _, _ in schedule), dict(equality=18, reversal=18))

    def test_prompts_only_differ_by_ungraded_supplement(self):
        for number, case, seats, arms in task.plan():
            self.assertEqual(seats, (LOCAL,))
            texts = {}
            for arm in arms:
                messages = task.messages(case, number, arm, LOCAL, {})
                self.assertFalse(any(k in str(messages) for k in (
                    'answer_key', 'higher', 'boundary', 'seed', 'your_initial_ballot', case.name)))
                texts[arm] = json.loads(messages[1]['content'])
            extract, counts = (texts[a].pop('supplement') for a in ('extract', 'counts'))
            self.assertEqual(texts['raw'], texts['extract'])
            self.assertEqual(texts['raw'], texts['counts'])
            self.assertEqual(extract['records'], case.records)
            for key, record in counts['records'].items():
                self.assertEqual(record.pop('target_count'), record['total'] * record['target_percent'] // 100)
                self.assertIn(str(record['total']), next(t for t in case.reports if 'for '+key in t))
            self.assertEqual(counts, extract)
        with self.assertRaises(ValueError):
            task.messages(case, number, 'counts', 'remote', {})
        with self.assertRaises(ValueError):
            task.messages(case, number, 'counts', LOCAL, {'injected': 3})

    def test_calculator_accepts_only_whole_counts(self):
        for x in (-1, True, 101, 4.5, '25', 1):
            records = dict(A=dict(total=42, target_percent=x), B=dict(total=4000, target_percent=60))
            with self.assertRaises(ValueError):
                task.supplement('counts', records, 'people')

    def test_generation_is_local_and_pinned(self):
        with patch.object(task.transit_debate, 'request', return_value='ok') as invoke:
            with self.assertRaises(ValueError):
                task.local('remote', [], {}, limit=512, local_digest='fixed', seed=11)
            invoke.assert_not_called()
            task.local(LOCAL, [], {}, limit=512, local_digest='fixed', seed=11)
            self.assertEqual(invoke.call_args.args[0], LOCAL)
            self.assertEqual(invoke.call_args.kwargs['local_seed'], 11)
            self.assertEqual(invoke.call_args.kwargs['local_format'], SCHEMA)

    def test_second_checkpoint_checks_its_own_digest_and_stays_local(self):
        adapter = task.transit_debate
        name = 'qwen3.5:9b'
        result = dict(done=True, done_reason='stop', prompt_eval_count=80, eval_count=31,
                      model=name, message={'content': 'ballot'})
        with (patch.object(adapter, 'installed_profile', return_value={'digest': 'heavy'}) as profile,
              patch.object(adapter, '_read', side_effect=AssertionError('remote settings')),
              patch.object(adapter, 'api', return_value=result) as invoke):
            row = dict(attempted=False)
            self.assertEqual(task.local(name, [], row, limit=512, local_digest='heavy', seed=61000),
                             'ballot')
            profile.assert_called_once_with(invoke, name)
            payload = invoke.call_args.args[1]
            self.assertEqual(payload['model'], name)
            self.assertEqual(payload['options']['seed'], 61000)
            rejected = dict(attempted=False)
            with self.assertRaisesRegex(adapter.Stop, 'local_model_changed'):
                task.local(name, [], rejected, limit=512, local_digest='other', seed=61000)
            self.assertFalse(rejected['attempted'])
            self.assertEqual(invoke.call_count, 1)


class ArithmeticLedger(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.enterContext(redirect_stdout(io.StringIO()))
        task.journal.initialize(self.db, 'fixed', task.STUDY)
        self.kernel = self.enterContext(closing(Kernel(':memory:')))
        self.rows = task.collect(self.db, self.kernel, fixed)

    def test_budget_and_no_expert_policy_vote(self):
        data = report.summary(self.rows)
        self.assertEqual(len(self.kernel.list_topics()), 180)
        self.assertEqual(self.kernel.db.execute('SELECT SUM(cost) FROM messages').fetchone()[0], 180)
        self.assertEqual(self.kernel.db.execute('SELECT COUNT(*) FROM votes').fetchone()[0], 108)
        self.assertIsNone(self.kernel.db.execute("SELECT 1 FROM votes WHERE member='arithmetic'").fetchone())
        self.assertEqual(data['physical']['credits'], 180)
        self.assertEqual(data['physical']['model_credits'], 108)
        for arm in task.ARMS:
            self.assertEqual(data['work'][arm]['calls'], 36)
            self.assertEqual(data['work'][arm]['credits'], 36 if arm == 'raw' else 72)
            self.assertEqual(data['paths'][arm]['success'], 0)
            self.assertEqual(data['paths'][arm]['third_correct'], 18)
        self.assertFalse(data['consistent'])
        with closing(Kernel(':memory:')) as copy:
            self.assertEqual(self.rows, task.collect(self.db, copy))
            self.assertEqual(accounts(copy.db), accounts(self.kernel.db))

    def test_ledger_and_portable_roundtrip_reject_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, db in [('ledger', self.kernel.db), ('receipts', self.db)]:
                with closing(sqlite3.connect(folder/(name+'.sqlite3'))) as out:
                    db.backup(out)
            self.assertEqual(task.replay(folder), self.rows)
            files = report.files(self.rows)
            path = folder/'arithmetic_turns.csv'
            path.write_text(files[path.name], encoding='utf8', newline='')
            self.assertEqual(files, report.files(read_turns(path, task.STUDY)))
            with closing(sqlite3.connect(folder/'ledger.sqlite3')) as target, target:
                target.execute("UPDATE messages SET body='altered' WHERE member='arithmetic'")
            with self.assertRaisesRegex(ValueError, 'ledger'):
                task.replay(folder)

    def test_gain_must_beat_both_controls_and_survive_missingness(self):
        labels = {(c.name, r): c.key for r, c, _, _ in task.plan()}
        for r in self.rows:
            if r['arm'] == 'counts':
                r['answer']['facts'] = labels[r['issue'], r['repeat']]
        out = report.summary(self.rows)
        self.assertEqual(out['paths']['counts']['success'], 18)
        self.assertTrue(out['consistent'])
        missing = self.rows[0]
        missing.pop('answer')
        missing['status'] = 'invalid'
        out = report.summary(self.rows)
        self.assertEqual(out['complete'], 17)
        self.assertFalse(out['consistent'])
        self.assertEqual(out['physical']['credits'], 180)
        self.assertEqual(out['paths']['counts']['success'], 17)
