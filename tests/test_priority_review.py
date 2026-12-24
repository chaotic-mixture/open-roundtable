"""Check the stopping rule against independently enumerated schedules."""
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from examples.priority_review import priority_bound, review, search_priorities
from examples.verify_priority_review import verify
from examples.user_consult import validate_roster


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'consult_input.en.json'


class PrioritySearchTests(unittest.TestCase):
    def test_independent_bound_accounts_for_same_shift_exceptions(self):
        rows = [('Axy', 22, 6)]
        rules = [(0, 'day', 0, 0), (0, 'end', 30, 31), (0, 'delta', 0, 0),
                 (0, 'hour', 23, 23), (0, 'hour', 22, 22)]
        self.assertEqual(priority_bound(rows, rules), [True, False, True, False, True])
        self.assertEqual(priority_bound(rows, [(0, 'start', 163, 168)]), [False])

    def test_budget_exhaustion_stops_at_first_undecided_priority(self):
        rows = [('Axy', 8, 6), ('Bxy', 12, 6)]
        rules = [(0, 'start', 8, 8), (1, 'start', 12, 12), (0, 'end', 14, 14)]
        self.assertEqual(priority_bound(rows, rules), [True, True, True])
        initial = [8, 22]
        result = search_priorities(rows, rules, initial, 1)
        self.assertEqual((result['status'], result['optimal_prefix'], result['review_nodes']), ('unknown', 1, 1))
        self.assertEqual(result['starts'], initial)
        self.assertEqual(result['steps'][-1]['status'], 'unknown')
        proven = search_priorities(rows, rules, initial, 2)
        self.assertEqual((proven['status'], proven['optimal_prefix']), ('optimal', 3))
        self.assertEqual(proven['criteria_met'], [True, False, True])
        self.assertEqual([step['status'] for step in proven['steps']], ['witness', 'infeasible', 'witness'])

    def test_improvement_survives_later_interruption(self):
        rows = [('Axa', 0, 1), ('Byb', 1, 1), ('Czc', 2, 1)]
        rules = [(0, 'start', 10, 10), (1, 'start', 11, 11), (2, 'start', 2, 2)]
        initial = [0, 1, 2]
        result = search_priorities(rows, rules, initial, 4)
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['criteria_met'], [True, False, True])
        self.assertEqual(result['starts'], [10, 1, 2])
        self.assertEqual([step['nodes'] for step in result['steps']], [3, 1])
        self.assertEqual(initial, [0, 1, 2])
        for limit in (0, -1, False, 1.5):
            with self.assertRaises(ValueError):
                search_priorities(rows, rules, initial, limit)

    def test_higher_priority_can_displace_a_lower_one(self):
        spec = json.loads(EXAMPLE.read_bytes())
        rows, rules = validate_roster(spec)
        result = search_priorities(rows, rules, [26, 12], 10000)
        self.assertEqual(result['criteria_met'], [True, False])
        self.assertEqual(result['status'], 'optimal')
        self.assertEqual([step['status'] for step in result['steps']], ['improved', 'infeasible'])

    def test_two_shift_optimum_against_hourly_enumeration(self):
        # Independent reference for two six-hour shifts. Touching makes a
        # twelve-hour block, so for one worker a full eight-hour gap is needed.
        for key, separation in [('Bxy', 14), ('Bzy', 6), ('Bzw', 0)]:
            rows = [('Axy', 22, 6), (key, 26, 6)]
            rules = [(0, 'hour', 22, 23), (1, 'day', 1, 1), (0, 'delta', 0, 0),
                     (1, 'end', 30, 34), (1, 'start', 26, 28)]
            scores = { (a, b): [a % 24 >= 22, b // 24 == 1, a == 22, 30 <= b + 6 <= 34, 26 <= b <= 28]
                       for a, b in product(range(163), repeat=2) if abs(a - b) >= separation }
            best = max(scores.values())
            result = search_priorities(rows, rules, [0, 50], 100000)
            self.assertEqual(result['status'], 'optimal')
            self.assertEqual(result['criteria_met'], best)
            self.assertEqual(scores[tuple(result['starts'])], best)
            self.assertLessEqual(best, priority_bound(rows, rules))


class PriorityPanelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.spec = json.loads(EXAMPLE.read_bytes())

    def test_selective_skips_an_attained_bound_with_a_conflict(self):
        self.spec['criteria'] = [dict(shift='early', field='delta', min=i, max=i) for i in (0, 1)]
        path = self.folder / 'skipped.db'
        with patch('examples.priority_review.search_priorities', side_effect=AssertionError):
            result = review(self.spec, path)
        self.assertEqual(result['criteria_met'], [True, False])
        self.assertEqual(result['status'], 'optimal')
        self.assertEqual(result['route'], 'bound_attained')
        self.assertIsNone(result['child'])
        self.assertEqual(result['account']['work_credits'], 1)
        self.assertEqual(result['account']['available_credits'], 2)
        self.assertEqual(result, verify(path))

    def test_exhausted_review_retains_a_paused_child_and_counts_its_work(self):
        path = self.folder / 'pending.db'
        result = review(self.spec, path, review_nodes=1)
        self.assertEqual((result['status'], result['state'], result['child_state']), ('unknown', 'PAUSED', 'PAUSED'))
        self.assertEqual(result['optimal_prefix'], 1)
        self.assertEqual(result['account']['work_credits'], 3)
        self.assertEqual(result['account']['posted_credits'], 1)
        self.assertEqual(result['account']['unsettled_work_credits'], 2)
        self.assertEqual(result, verify(path))
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM votes').fetchone(), (0,))
            self.assertEqual(db.execute('SELECT spent FROM delegations').fetchone(), (None,))
            self.assertEqual(db.execute('SELECT topic FROM proposals').fetchall(), [(result['child'],)])

    def test_compare_arms_and_detect_altered_search_evidence(self):
        results = {}
        for mode in ('ranked', 'direct', 'delegated', 'selective'):
            path = self.folder / (mode + '.db')
            result = review(self.spec, path, mode=mode)
            self.assertEqual(result['state'], 'RESOLVED')
            self.assertEqual(result['account']['accounted_credits'], 3)
            self.assertEqual(result['account']['work_credits'], 1 if mode == 'ranked' else 3)
            self.assertEqual(result['account']['unsettled_work_credits'], 0)
            self.assertEqual(verify(path), result)
            results[mode] = result
        self.assertEqual(results['ranked']['status'], 'ranked')
        for mode in ('direct', 'delegated', 'selective'):
            self.assertEqual(results[mode]['schedule'], results['direct']['schedule'])
            self.assertEqual(results[mode]['status'], 'optimal')
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE messages SET body='{}' WHERE member='searcher'")
        with self.assertRaisesRegex(ValueError, 'search'):
            verify(path)

    def test_cli_rejects_overwrite_and_preserves_partial_result(self):
        path = self.folder / 'review.db'
        cmd = [sys.executable, '-m', 'open_roundtable', 'review-priorities', str(EXAMPLE),
               '--db', str(path), '--review-nodes', '1']
        result = subprocess.run(cmd, capture_output=True)
        self.assertEqual(result.returncode, 4, result.stderr)
        saved = path.read_bytes()
        self.assertEqual(json.loads(result.stdout)['status'], 'unknown')
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
        verified = subprocess.check_output([sys.executable, '-m', 'open_roundtable', 'verify-priorities', str(path)])
        self.assertEqual(json.loads(verified), json.loads(result.stdout))
        self.assertEqual(saved, path.read_bytes())

    def test_failed_review_never_publishes_a_partial_ledger(self):
        path = self.folder / 'failed.db'
        with patch('examples.priority_review.search_priorities', side_effect=RuntimeError('interruption')):
            with self.assertRaises(RuntimeError):
                review(self.spec, path)
        self.assertFalse(path.exists())
        with self.assertRaisesRegex(ValueError, 'criteria'):
            review(dict(self.spec, criteria=[]), path)
        self.assertFalse(path.exists())
