"""Separate search exhaustion, constructive witnesses and capacity proofs.

A NO_PLAN receipt records a provider's reported outcome; validate_receipt
checks its structure and charge, not an independently verifiable search proof.
The fixtures below recheck the roster itself without a model or peer service.
"""
import unittest
from unittest.mock import patch

from examples.overnight_score import expected
from examples.refine_schedule import feasibility
from examples.repair_benchmark import schedule
from examples.user_consult import NoFeasibleCandidate, prepare_candidates, validate_roster


def crowded_week(count, duration, separate_workers=False):
    return dict(title='crowded week', preference='keep starts', search_nodes=1,
                shifts=[dict(id=str(i), worker=str(i) if separate_workers else 'w',
                             room='r', start=8, end=8 + duration) for i in range(count)])


class NoPlanSemanticsTests(unittest.TestCase):
    def test_search_limit_does_not_rule_out_witness(self):
        spec = crowded_week(11, 8)
        rows, rules = validate_roster(spec)
        with self.assertRaises(NoFeasibleCandidate) as caught:
            prepare_candidates(spec, rows, rules)
        self.assertEqual((caught.exception.status, caught.exception.nodes), ('unknown', 1))

        # Even the default exact-search budget cannot guarantee a result.
        # Permit a future search improvement to find the witness sooner.
        limited = feasibility(rows, lambda _: True, 10000)
        self.assertIn(limited['status'], ('unknown', 'feasible'))
        if limited['status'] == 'unknown':
            self.assertEqual(limited, dict(status='unknown', nodes=10000, plan=None))
        else:
            self.assertLessEqual(limited['nodes'], 10000)
            self.assertFalse(any(expected(schedule(rows, limited['plan'])).values()))

        # Same shifts, workers, rooms and durations; only starts change.
        # Eleven disjoint 8-hour blocks and ten 8-hour rests fit exactly.
        starts = list(range(0, 161, 16))
        self.assertEqual(len(starts), len(rows))
        self.assertEqual(starts[-1] + rows[-1][2], 168)
        self.assertFalse(any(expected(schedule(rows, starts)).values()))

    def test_capacity_proof_is_distinct_from_search_exhaustion(self):
        for count, duration, separate_workers, lower_bound in [
            (22, 8, True, 176),
            (14, 5, False, 174),
        ]:
            with self.subTest(count=count, separate_workers=separate_workers):
                spec = crowded_week(count, duration, separate_workers)
                rows, rules = validate_roster(spec)
                # A room needs 176 occupied hours; a worker with 14 shifts
                # longer than four hours needs 70 work + 104 rest hours.
                self.assertEqual(sum(row[2] for row in rows)
                                 + (0 if separate_workers else 8 * (count - 1)), lower_bound)
                self.assertGreater(lower_bound, 168)
                with patch('examples.user_consult.candidates') as generate:
                    with self.assertRaises(NoFeasibleCandidate) as caught:
                        prepare_candidates(spec, rows, rules)
                    generate.assert_not_called()
                self.assertEqual((caught.exception.status, caught.exception.nodes), ('infeasible', 0))
                self.assertEqual(feasibility(rows, lambda _: True, 1),
                                 dict(status='infeasible', nodes=0, plan=None))


if __name__ == '__main__':
    unittest.main()
