"""Check public CR-01B rows, paired contrasts and usage without a provider."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import unittest

from examples.cr01_vectors import digest
from examples.cr01b_cases import cases
from examples.cr01b_policy import LIVE
from examples.cr01b_report import check_costs, contrast, read_rows, stats, summary, word_check
from examples.cr01b_transport import MODELS, PAYLOAD_HASH, public_payloads


HERE = Path(__file__).resolve().parents[1]/'examples'


class PublishedCohorts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/'cr01b_usage.json').read_text(encoding='utf8'))
        cls.rows = read_rows(HERE/'cr01b_local.csv')

    def test_reconcile_frozen_inputs_and_totals_by_stage(self):
        signed = self.data
        protocol = (HERE.parent/'docs'/'CR01B_PROTOCOL.md').read_text(encoding='utf8')
        self.assertEqual(sha256(protocol.encode()).hexdigest(),signed['protocol_sha256_lf'])
        self.assertEqual(signed['messages_hash'],digest(public_payloads()))
        self.assertEqual(signed['messages_hash'],PAYLOAD_HASH)
        self.assertTrue(signed['local']['main']['complete'])
        for provider,model in MODELS.items():
            cohort = signed[provider]
            self.assertIn('pilot',cohort)
            if 'main' in cohort:
                self.assertTrue(cohort['pilot']['complete'])
            for stage in ('pilot','main'):
                pilot = stage=='pilot'
                path = HERE/('cr01b_'+provider+('_pilot' if pilot else '')+'.csv')
                if stage not in cohort:
                    self.assertFalse(path.exists())
                    continue
                u = cohort[stage]
                self.assertEqual(u['model'],model)
                self.assertEqual(u['case_hash'],digest([asdict(c) for c in cases(pilot)]))
                self.assertEqual(u['engine_hash'],digest(cohort['engine']))
                self.assertIsNone(u['account_statement_cny'])
                self.assertEqual(u['listed_inference_cny'],0 if provider=='bigmodel' else None)
                self.assertEqual(u['inference_attempts'],sum(u['status'].values()))
                self.assertLessEqual(u['inference_attempts'],7 if pilot else 288)
                self.assertEqual(u['returned'],u['status'].get('returned',0))
                self.assertEqual(u['inference_attempts']-u['missing_usage'],u['returned'])
                self.assertEqual(u['returned'],u['closed']['chats']+u['unclosed_receipts'])
                self.assertEqual(u['closed_credits'],u['closed']['credits'])
                if not u['complete']:
                    self.assertFalse(path.exists())
                    self.assertNotIn('metrics_sha256_lf',u)
                    continue
                self.assertEqual(sha256(path.read_text(encoding='utf8').encode()).hexdigest(),
                                 u['metrics_sha256_lf'])
                rows = read_rows(path,pilot=pilot)
                self.assertEqual(len(rows),u['closed_trials'])
                self.assertEqual(u['unclosed_receipts'],0)
                self.assertTrue(all(r['model']==model for r in rows))
                actual = stats(rows)
                for k,v in actual.items():
                    if isinstance(v,float):
                        self.assertAlmostEqual(v,u['closed'][k],places=7)
                    else:
                        self.assertEqual(v,u['closed'][k])
                self.assertAlmostEqual(actual['chat_seconds'],u['response_seconds'])
                for k in ('prompt','generated','cached'):
                    name = {'prompt':'input','generated':'output','cached':'cached'}[k]
                    self.assertEqual(actual[k],u[name+'_tokens'])

    def test_same_tasks_and_seven_credits_for_each_arm(self):
        rows = self.rows
        self.assertEqual({p:sum(r['policy']==p for r in rows) for p in LIVE},dict.fromkeys(LIVE,72))
        self.assertEqual(len({r['case'] for r in rows}),72)
        for r in rows:
            cost = sum(r[k] for k in ('chats','components','lookups','checks'))
            self.assertEqual(cost,r['credits'])
            self.assertLessEqual(cost,7)
            self.assertEqual(r['unsettled'],2*int(r['delegated'] and r['status'] not in ('declined','selected')))
            self.assertEqual(r['score'],r['solved']+r['refusal'])
            self.assertFalse(r['score'] and r['wrong'])
        with self.assertRaises(ValueError):
            contrast(rows+[next(r for r in rows if r['policy']=='automatic')],'selective')
        with self.assertRaises(ValueError):
            contrast([r for r in rows if r['policy']!='automatic'],'selective')
        for group in ('condition','order','scope'):
            report = summary(rows,group)
            for p in LIVE[1:]:
                pairs = [g['paired'][p] for g in report.values()]
                self.assertEqual(sum(r['matches'] for r in pairs),72)
                self.assertEqual(sum(r['wins']-r['losses'] for r in pairs),
                                 sum(r['extra_solved']+r['extra_refusals'] for r in pairs))
                self.assertEqual(sum(r['extra_credits'] for r in pairs),contrast(rows,p)['extra_credits'])

    def test_interrupted_run_is_counted_separately_and_never_pooled(self):
        earlier = self.data['interrupted_local']
        partial = earlier['main']
        full = self.data['local']['main']
        self.assertTrue(earlier['pilot']['complete'])
        self.assertFalse(partial['complete'])
        self.assertNotIn('metrics_sha256_lf',partial)
        self.assertEqual(partial['engine_hash'],full['engine_hash'])
        self.assertEqual(partial['case_hash'],full['case_hash'])
        self.assertLess(partial['closed_trials'],full['closed_trials'])
        self.assertEqual(partial['closed_trials'],earlier['overlap']['closed_matches'])
        self.assertEqual(partial['inference_attempts'],partial['returned']+1)
        self.assertEqual(partial['reservations_without_outcome'],1)
        self.assertIsNone(partial['unreturned_seconds'])
        self.assertEqual(sum(r['chats'] for r in self.rows),full['returned'])

    def test_shadow_calls_are_never_added_to_the_measured_total(self):
        live = summary(self.rows)['all']['measures']
        shadow = summary(self.rows,diagnostic=True)['all']
        self.assertEqual(live['automatic'],shadow['measures']['automatic'])
        for policy,delta in shadow['paired'].items():
            self.assertLessEqual(delta['extra_chats'],0)
            self.assertNotIn('online_seconds',shadow['measures'][policy])
        self.assertEqual(sum(r['chats'] for r in live.values()),self.data['local']['main']['returned'])
        self.assertEqual(live['contract']['score'],72)
        self.assertEqual(live['contract']['chats'],0)
        self.assertEqual(word_check(self.rows)['totals']['score'],68)

    def test_missing_input_savings_are_only_a_projection(self):
        arms = summary(self.rows)['all']['measures']
        costs = check_costs(self.rows)['groups']
        for key,n in costs['all'].items():
            self.assertEqual(n,costs['0'][key]+costs['1'][key])
        s = costs['all']
        self.assertEqual(s['checks'],arms['selective']['checks'])
        self.assertEqual(s['repaired'],arms['selective']['repaired'])
        self.assertEqual(s['projected_floor']+s['missing_input'],arms['selective']['credits'])
        self.assertEqual(s['projected_floor']+s['room_to_tie'],arms['automatic']['credits'])
        self.assertEqual(s['missing_input'],sum(r['checked'] for r in self.rows
                         if r['policy']=='selective' and r['condition'] in ('wider','denied')))
