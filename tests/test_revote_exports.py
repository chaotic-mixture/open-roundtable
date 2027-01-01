"""Reproduce the prospective six-seat results from the public archive, without a network."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from examples import revote_priorities, revote_report, revote_run, revote_verify
from examples.civic_cases import SEATS
from examples.revote_compare import PATHS

HERE = Path(__file__).resolve().parents[1]/'examples'


class RecordedReview(TestCase):
    @classmethod
    def setUpClass(cls):
        with (patch('socket.socket.connect', side_effect=AssertionError('must be offline')),
              patch.object(revote_run.transport, '_read', side_effect=AssertionError('no operator settings'))):
            cls.registration = revote_run.read_registration()
            cls.panels, outputs = revote_report.read_public(HERE, cls.registration)
            cls.results = revote_report.results(cls.panels, outputs)
            cls.totals, cls.physical, cls.citations = revote_verify.verify(HERE)

    def test_whole_study_and_independent_reconstruction_agree(self):
        study = self.results['usage']
        self.assertEqual(self.registration['design_sha256'], revote_verify.DESIGN)
        self.assertEqual(study['statuses'], {'skipped': 120, 'ok': 310, 'transport_error': 2})
        self.assertEqual((self.citations, study['expert_credits'], study['avoided_repeat_posts']), (52, 3, 49))
        self.assertEqual((study['ledger_credits'], study['model_credits_left']), (313, 2))
        self.assertEqual([self.physical[k] for k in ('calls', 'local_calls', 'credits', 'tokens', 'ms')],
                         [312, 52, 310, 219265, 1597375])
        self.assertEqual(self.physical['wallet_delta_usd'], Decimal('0.00525154'))
        self.assertEqual(self.physical['direct_estimate_cny'], Decimal('0.02138396'))
        self.assertEqual((self.physical['wallet_readings'], self.physical['direct_readings']), (52, 50))
        self.assertEqual(study['timing']['span_ms'], 1696068)
        self.assertEqual(set(study['by_member']), set(SEATS))
        for bill in study['by_member'].values():
            self.assertEqual(bill['calls'], 52)
        for mode, group in self.results['conditions'].items():
            for path in PATHS:
                for key, value in self.totals[mode+'/'+path].items():
                    self.assertEqual(group['paths'][path][key], value, (mode, path, key))
        # Pooled is the ready first poll. Only actual first polls and dispatched reviews count.
        actual = study['phases']
        self.assertEqual(sum(v['calls'] for branch in actual.values() for v in branch.values()), 312)
        self.assertEqual(sum(branch['first']['calls'] for branch in actual.values()), 144)
        self.assertEqual(sum(branch['full']['calls'] for branch in actual.values()), 144)
        self.assertEqual(sum(branch['selective']['calls'] for branch in actual.values()), 24)

    def test_all_review_positions_follow_the_first_votes(self):
        fired = [p for p in self.panels if p.trigger['selective']]
        self.assertEqual(Counter(p.block.name for p in fired), {'repairs-ready': 3, 'swimming-split': 1})
        self.assertTrue(all(p.trigger['A'] == p.trigger['B'] == 3 for p in fired))
        self.assertTrue(all(p.complete for p in fired))
        self.assertEqual(sum(p.metrics['full']['settled'] for p in fired), 2)
        self.assertEqual(sum(p.metrics['selective']['settled'] for p in fired), 3)
        for p in self.panels:
            if p.trigger['selective']:
                self.assertEqual(sum(r['attempted'] for r in p.rows), 18)
            else:
                self.assertEqual(p.answers['first'], p.answers['selective'])
                self.assertTrue(all(r['status'] == 'skipped' for r in p.polls['selective']))
                self.assertEqual(p.work['selective']['calls'], 6)
        delta = self.results['selective_minus_full']
        self.assertEqual(sum(v['stop']['calls'] for v in delta.values()), -120)
        self.assertEqual(sum(v['review']['calls'] for v in delta.values()), 0)
        self.assertEqual(delta['ready']['stop']['pending'], -1)
        self.assertEqual(delta['ready']['review']['pending'], -1)
        # The optional, separately registered check required fewer than four triggers.
        self.assertEqual(revote_priorities.registered(self.registration)['parent'],
                         self.results['usage']['registration_sha256'])
        with self.assertRaisesRegex(ValueError, 'do not qualify'):
            revote_priorities.qualify(self.panels)

    def test_unknown_fills_are_not_corrections_or_guarantees(self):
        split, ready = (self.results['conditions'][k] for k in ('split', 'ready'))
        self.assertEqual((split['complete'], ready['complete']), (12, 10))
        fields = 'correct wrong unknown WC CW UC UW pending missing calls credits tokens'.split()
        for group, path, expected in [
                (split, 'pooled', (189, 11, 16, 0, 0, 0, 0, 3, 0, 72, 72, 46169)),
                (split, 'full', (194, 19, 3, 9, 2, 129, 10, 1, 0, 144, 144, 101671)),
                (split, 'selective', (71, 17, 128, 2, 0, 11, 0, 0, 0, 78, 78, 49741)),
                (ready, 'pooled', (183, 11, 16, 0, 0, 0, 0, 3, 0, 72, 72, 46169)),
                (ready, 'full', (189, 10, 11, 5, 3, 14, 2, 3, 2, 144, 142, 99666)),
                (ready, 'selective', (190, 13, 7, 0, 2, 9, 0, 1, 0, 90, 90, 59658))]:
            self.assertEqual(tuple(group['paths'][path][k] for k in fields), expected)
        self.assertEqual(ready['paths']['full']['possible_correct'], [189, 195])
        self.assertEqual(ready['paths']['selective']['all_correct'], 196)
        self.assertEqual(ready['cases']['languages']['contrasts']['full_vs_pooled']['gain'], 3)
        self.assertFalse(any(value['repeatable'] for group in (split, ready)
                             for case in group['cases'].values() for value in case['contrasts'].values()))
        buckets = self.results['availability']['split']['full']
        self.assertEqual(buckets['other']['UC']+buckets['joint']['UC'], 123)
        self.assertEqual(sum(x['WC'] for x in buckets.values()), 9)
        claims = self.results['by_claim']
        self.assertEqual([r['CW'] for r in claims['repairs-ready']['selective']], [0, 2, 0])
        self.assertEqual([r['CW'] for r in claims['swimming-ready']['full']], [0, 3, 0])
        self.assertEqual([r['W'] for r in claims['languages-ready']['pooled']], [3, 3, 2])
        self.assertIn('Neither review policy', revote_report.markdown(self.results))

    def test_failed_calls_keep_their_seats_and_unknown_usage(self):
        rows = [r for t in self.panels for r in t.rows]
        failures = [r for r in rows if r['attempted'] and 'answer' not in r]
        self.assertEqual([(r['member'], r['issue'], r['repeat'], r['arm']) for r in failures],
                         [('deepseek-flash', 'languages-ready', 2, 'full'),
                          ('deepseek-flash', 'swimming-ready', 3, 'full')])
        self.assertTrue(all(not {'input', 'output'}.intersection(r) for r in failures))
        self.assertEqual(self.physical['missing_usage'], 2)
        self.assertEqual(Counter(r['member'] for r in rows if r.get('output', 0) > 512),
                         {'gemini-4-neon': 9})
        complete = self.results['conditions']['ready']['complete_only']
        self.assertEqual([complete['paths'][k]['pending'] for k in ('pooled', 'full', 'selective')], [3, 2, 1])
        self.assertEqual([complete['paths'][k]['wrong'] for k in ('pooled', 'full', 'selective')], [9, 7, 11])
