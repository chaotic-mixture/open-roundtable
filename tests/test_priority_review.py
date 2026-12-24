"""Check the stopping rule against independently enumerated schedules."""
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from examples.overnight_score import expected
from examples.priority_review import priority_bound, review, search_priorities
from examples.verify_priority_review import verify
from examples.user_consult import validate_roster


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'consult_input.en.json'


def bound_flags(rows, rules, *, pairs=False):
    flags, _ = priority_bound(rows, rules, pairs=pairs)
    return flags


class PrioritySearchTests(unittest.TestCase):
    def test_pair_bound_keeps_a_gap_that_another_shift_can_fill(self):
        rows = [('Axy', 1, 2), ('Bxy', 5, 2), ('Cxy', 3, 2)]
        rules = [(i, 'delta', 0, 0) for i in range(3)]
        self.assertEqual(bound_flags(rows, rules, pairs=True), [True, True, True])
        self.assertEqual(search_priorities(rows, rules, [1, 5, 3], 1)['status'], 'optimal')
        for start, possible in [(2, False), (3, True), (7, True), (8, False), (11, True)]:
            with self.subTest(start=start):
                other = (1, 'start', start, start)
                self.assertEqual(bound_flags(rows, [rules[0], other], pairs=True), [True, possible])

    def test_pair_bound_catches_room_conflicts_but_cannot_certify_a_full_roster(self):
        rows = [('Axa', 1, 1), ('Bya', 1, 1), ('Cza', 1, 1)]
        rules = [(i, 'start', 1, 1) for i in range(3)]
        self.assertEqual(bound_flags(rows, rules, pairs=True), [True, False, False])
        flexible = [(i, 'start', 1, 2) for i in range(3)]
        self.assertEqual(bound_flags(rows, flexible, pairs=True), [True, True, True])
        result = search_priorities(rows, flexible, [1, 2, 3], 100, tight_first=True)
        self.assertEqual(result['criteria_met'], [True, True, False])
        self.assertEqual(result['status'], 'optimal')

    def test_ordering_keeps_original_shift_identity(self):
        rows = [('Axa', 1, 2), ('Bya', 1, 2), ('Cza', 1, 2)]
        rules = [(2, 'start', 1, 1)]
        original = [1, 3, 5]
        self.assertEqual(search_priorities(rows, rules, original, 20)['status'], 'unknown')
        ordered = search_priorities(rows, rules, original, 20, tight_first=True)
        self.assertEqual(ordered['status'], 'optimal')
        self.assertEqual(ordered['starts'], [3, 5, 1])

    def test_independent_bound_accounts_for_same_shift_exceptions(self):
        rows = [('Axy', 22, 6)]
        rules = [(0, 'day', 0, 0), (0, 'end', 30, 31), (0, 'delta', 0, 0),
                 (0, 'hour', 23, 23), (0, 'hour', 22, 22)]
        self.assertEqual(bound_flags(rows, rules), [True, False, True, False, True])
        self.assertEqual(bound_flags(rows, [(0, 'start', 163, 168)]), [False])

    def test_budget_exhaustion_stops_at_first_undecided_priority(self):
        rows = [('Axy', 8, 6), ('Bxy', 12, 6)]
        rules = [(0, 'start', 8, 8), (1, 'start', 12, 12), (0, 'end', 14, 14)]
        self.assertEqual(bound_flags(rows, rules), [True, True, True])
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
            self.assertLessEqual(best, bound_flags(rows, rules))
            tighter = bound_flags(rows, rules, pairs=True)
            self.assertLessEqual(best, tighter)
            self.assertLessEqual(tighter, bound_flags(rows, rules))

    def test_three_shift_prefixes_against_exhaustive_small_domains(self):
        # The first three flags confine every optimum to the enumerated
        # hours, since there is already a witness satisfying all three.
        rng = random.Random(47)
        for keys in [('Axa', 'Bxa', 'Cxa'), ('Axa', 'Bya', 'Cza'), ('Axa', 'Byb', 'Cxb')]:
            feasible = []
            for starts in product(range(8), repeat=3):
                shifts = [f'{key}:{h}-{h+2}' for key, h in zip(keys, starts)]
                if not any(expected(shifts).values()):
                    feasible.append(starts)
            initial = feasible[0]
            rows = [(key, h, 2) for key, h in zip(keys, initial)]
            for _ in range(12):
                rules = [(i, 'start', 0, 7) for i in range(3)]
                for _ in range(4):
                    lo, hi = sorted(rng.choices(range(8), k=2))
                    rules.append((rng.randrange(3), 'start', lo, hi))

                def score(starts):
                    return [lo <= starts[i] <= hi for i, _, lo, hi in rules]

                best = max(map(score, feasible))
                bound = bound_flags(rows, rules, pairs=True)
                self.assertLessEqual(best, bound)
                self.assertLessEqual(bound, bound_flags(rows, rules))
                for ordered in (True, False):
                    for budget in (4, 10000):
                        result = search_priorities(rows, rules, initial, budget, tight_first=ordered)
                        flags = score(result['starts'])
                        length = result['optimal_prefix']
                        self.assertIn(tuple(result['starts']), feasible)
                        self.assertLessEqual(result['review_nodes'], budget)
                        self.assertEqual(flags[:length], best[:length])
                        self.assertGreaterEqual(flags, score(initial))
                        if budget == 10000:
                            self.assertEqual(length, len(rules))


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
        result = review(self.spec, path, review_nodes=1, strategy='basic')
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
            result = review(self.spec, path, mode=mode, strategy='basic')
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
               '--db', str(path), '--strategy', 'basic', '--review-nodes', '1']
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
                review(self.spec, path, mode='direct')
        self.assertFalse(path.exists())
        with self.assertRaisesRegex(ValueError, 'criteria'):
            review(dict(self.spec, criteria=[]), path)
        self.assertFalse(path.exists())

    def test_pair_filter_avoids_provably_unnecessary_search(self):
        self.spec['criteria'] = [dict(shift=item['id'], field='delta', min=0, max=0)
                                 for item in self.spec['shifts']]
        for strategy, route in [('basic', 'delegated'), ('pairs', 'bound_attained'),
                                ('tight-first', 'delegated'), ('combined', 'bound_attained')]:
            path = self.folder / (strategy + '.db')
            result = review(self.spec, path, strategy=strategy)
            self.assertEqual(result['route'], route)
            self.assertEqual(result['criteria_met'], [True, False])
            self.assertEqual(result, verify(path))

    def test_default_explains_rejected_pair_and_disruption(self):
        path = self.folder / 'combined.db'
        command = [sys.executable, '-m', 'open_roundtable', 'review-priorities', str(EXAMPLE), '--db', str(path)]
        result = json.loads(subprocess.check_output(command))
        self.assertEqual(result['strategy'], 'combined')
        self.assertEqual(result['account']['work_credits'], 1)
        self.assertEqual(result['bound_exclusions'], [
            dict(criterion=1, shift='late', reason='incompatible_pair', other_shift='early', given=[0])
        ])
        self.assertEqual(result['total_start_displacement_hours'], 10)
        self.assertEqual(result['changes'], [dict(id='late', old_start=12, old_end=18, new_start=22, new_end=28)])
        self.assertEqual(verify(path), result)

    def test_replay_rejects_replacing_initial_funding_with_a_later_deposit(self):
        path = self.folder / 'funding.db'
        result = review(self.spec, path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE funding_entries SET amount=2 WHERE kind='opening'")
            db.execute("INSERT INTO funding_entries(topic,kind,amount) VALUES (?,'top_up',1)", (result['topic'],))
        with self.assertRaisesRegex(ValueError, 'funding'):
            verify(path)
