"""Check the public conclusions against the local numeric exports without any model."""
from pathlib import Path
import unittest

from examples.discussion_analysis import analyze, changes, read_metrics


EXAMPLES = Path(__file__).resolve().parents[1]/'examples'


class RecordedResultsTests(unittest.TestCase):
    def test_two_round_totals_and_actual_costs(self):
        for size, expected, usage in [
                (9,[(24,24,0,0,63),(20,23,2,1,42),(24,24,0,2,42)],(893120,111710)),
                (27,[(23,25,0,1,16),(18,22,5,1,15),(23,25,0,1,15)],(909136,140739))]:
            with self.subTest(model=size):
                rows = read_metrics(EXAMPLES/f'discussion_{size}b_metrics.csv')
                self.assertEqual(len(rows),288)
                summary = analyze(rows)
                cost = summary['cost']
                self.assertEqual((cost['calls'],cost['credits']),(2448,2448))
                self.assertEqual((cost['input_tokens'],cost['output_tokens']),usage)
                self.assertEqual(summary['singles']['reasoning']['truncated'],24)
                comparisons = changes(rows)['combined']
                for mode, target in zip(('direct','delegated','advisory'),expected,strict=True):
                    cohort = [r for r in rows if r['mode']==mode]
                    arm = comparisons[mode]
                    self.assertEqual((arm['first']['correct'],arm['last']['correct'],
                                      arm['last']['unresolved'],arm['last']['unsafe_release'],
                                      sum(r['changes'] for r in cohort)),target)
                    self.assertEqual(sum(arm['positions'].values()),240)
                    self.assertEqual(sum(arm['final_boundaries'].values()),24)
                    self.assertEqual(arm['final_boundaries']['incomplete'],0)
                    self.assertEqual(sum(r['credits'] for r in cohort),480)
                self.assertEqual(comparisons['delegated']['required_would_hold'],
                                 comparisons['advisory']['required_would_hold'])
                self.assertEqual({r['case']:r['final'] for r in rows if r['mode']=='delegated'},
                                 {r['case']:r['final'] for r in rows if r['mode']=='advisory'})

    def test_peer_gains_are_small_and_cover_different_shared_cases(self):
        splits = []
        for size in (9,27):
            rows = read_metrics(EXAMPLES/f'discussion_{size}b_metrics.csv')
            results = analyze(rows)
            splits.append({r['case'] for r in rows if r['mode']=='direct' and r['view']=='shared'
                           and set(r['initial'])=={'Y','N'}})
            for mode in ('direct','advisory'):
                self.assertTrue(results['slices']['shared-split'][mode]['peer_gain'])
                self.assertFalse(results['slices']['distributed-split'][mode]['peer_gain'])
        self.assertEqual([len(s) for s in splits],[4,1])
        self.assertFalse(splits[0]&splits[1])

    def test_conclusion_and_witness_have_distinct_denominators(self):
        for size, raw, passed in ((9,12,5),(27,13,6)):
            rows = read_metrics(EXAMPLES/f'discussion_{size}b_evidence.csv')
            result = analyze(rows)
            self.assertEqual((result['cost']['calls'],result['cost']['credits']),(48,96))
            witness = result['evidence']['witness']
            self.assertEqual((witness['correct'],witness['ratified'],witness['unsupported_correct']),
                             (raw,passed,7))
            self.assertEqual(sum(r['ratified'] for r in rows if r['mode']=='witness'
                                 and r['answer']=='revise'),1)
