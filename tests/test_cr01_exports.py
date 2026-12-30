"""Sanitized public measurements must reconcile independently of the live model."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import unittest

from examples.cr01_catalog import ORDERS, SIZES, tasks
from examples.cr01_report import comparisons, handoffs, position_pairs, read_rows, summary
from examples.cr01_vectors import digest
from examples.cr01_view import render


ROOT = Path(__file__).resolve().parents[1]/'examples'


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = [read_rows(ROOT/(name+'_metrics.csv')) for name in ('cr01','cr01_position')]

    def test_chooser_evidence_and_billing_for_each_cohort(self):
        for name,rows,swapped in zip(('cr01','cr01_position'),self.data,[False,True],strict=True):
            with self.subTest(cohort=name):
                rep = json.loads((ROOT/(name+'_run.json')).read_text(encoding='utf8'))
                csv = (ROOT/(name+'_metrics.csv')).read_text(encoding='utf8')
                self.assertEqual(rep['csv_sha256_lf'],sha256(csv.encode()).hexdigest())
                self.assertEqual(rep['task_hash'],digest([asdict(t) for t in tasks()]))
                self.assertEqual(rep['scope']['orders'],list(ORDERS))
                self.assertEqual(rep['scope']['sizes'],[100] if swapped else list(SIZES))
                self.assertEqual(rep['chooser']['model'],'qwen3.5:4b')
                self.assertEqual(rep['index']['profile']['model'],'all-minilm:22m')
                self.assertTrue(rep['illustrated'])
                self.assertEqual(rep['swap_first_two'],swapped)
                self.assertEqual(rep['rows'],len(rows))
                self.assertEqual(len(rows),945 if swapped else 3780)
                s = summary(rows)
                total = s['totals']
                self.assertEqual(sum(rep['dispatches'].values()),total['requests'])
                self.assertEqual(rep['dispatches']['vector'],len(rows)*2//7)
                self.assertEqual(rep['dispatches']['vector'],total['embed_calls'])
                self.assertEqual(rep['prompt_tokens']['vector'],total['embed_tokens'])
                self.assertEqual(rep['prompt_tokens']['parent']+rep['prompt_tokens']['child'],
                                 total['input_tokens'])
                self.assertEqual(rep['work'],dict(index=total['lookups'],vector=total['embed_calls'],
                                                   chooser=total['chat_calls'],executor=total['components']))
                bill = rep['billing']
                self.assertEqual(bill['charged'],total['credits'])
                self.assertEqual(bill['pending'],total['unsettled'])
                self.assertEqual(bill['remaining']+total['credits'],7*len(rows))
                self.assertEqual(bill['transferred']+bill['pending'],2*total['delegated'])
                self.assertAlmostEqual(rep['timing']['online_seconds'],total['seconds'],places=6)
                self.assertTrue(all(g['trials']==len(rows)//7 for g in s['routes'].values()))
                self.assertEqual(s['routes']['full']['over_limit'],0 if swapped else 216)
                self.assertEqual(total['over_limit'],s['routes']['full']['over_limit'])

    def test_handoff_costs_exclude_immediate_delegation_and_preserve_refusal_losses(self):
        for rows in self.data:
            triggers = handoffs(rows)
            v = [r for r in rows if r['route']!='delegate']
            s = summary(v)['totals']
            self.assertEqual(handoffs([r for r in rows if r['route']=='delegate']),{})
            self.assertEqual(sum(g['trials'] for g in triggers.values()),s['delegated'])
            self.assertEqual(sum(g['chat_calls'] for g in triggers.values()),s['delegated'])
            self.assertEqual(sum(g['extra_credits'] for g in triggers.values()),
                             sum(2+r['components'] for r in v if r['delegated']))
            self.assertEqual(sum(g['recovered']+g['refusals_gained']-g['refusals_lost']
                                 for g in triggers.values()),
                             s['score']-s['first_solved']-s['first_refusal'])
            self.assertAlmostEqual(sum(g['extra_seconds'] for g in triggers.values()),
                                   s['seconds']-s['first_seconds'])
        decline = handoffs(self.data[0])['declined']
        self.assertEqual((decline['trials'],decline['recovered'],decline['new_wrong']),(672,2,51))

    def test_offline_explorer_keeps_original_and_swapped_measurements_separate(self):
        html = render()
        self.assertNotIn('/*DATA*/',html)
        self.assertNotIn('<script src=',html)
        self.assertIn("default-src 'none'",html)
        head = 'const data = '
        data = json.loads(next(s[len(head):-1] for s in html.splitlines() if s.startswith(head)))
        self.assertNotIn('messages',data['fields'])
        for key,expected in zip(('main','swapped'),self.data,strict=True):
            cohort = [dict(zip(data['fields'],values,strict=True)) for values in data[key]]
            self.assertEqual(len(cohort),len(expected))
            for actual,r in zip(cohort,expected,strict=True):
                seconds = actual.pop('seconds')
                self.assertEqual(actual,{k:r[k] for k in actual})
                self.assertAlmostEqual(seconds,sum(r[k] for k in ('search_seconds','chat_seconds',
                                                                   'embed_seconds','execution_seconds')))

    def test_matched_order_followup_and_rule_shortcuts(self):
        main,swapped = self.data
        pairs = position_pairs(main,swapped)
        self.assertEqual(len(pairs),945)
        self.assertTrue(any(a['first_menu']!=b['first_menu'] for a,b in pairs))
        self.assertTrue(all(a['menu_hit']==b['menu_hit'] for a,b in pairs))
        self.assertEqual(sum(r['answerable'] for r in main),432*7)
        for r in main+swapped:
            if r['route']=='rules' and r['family']=='restricted':
                self.assertEqual((r['chat_calls'],r['embed_calls'],r['credits'],r['solved']),(0,0,2,1))
        c = comparisons(main,'delegate')
        self.assertEqual(len(c),4*5*6)
        self.assertTrue(all(t['n']==27 for t in c))
        self.assertTrue(all(t['consistent'] for t in c
                            if t['route']=='rules' and t['family']=='restricted'))
