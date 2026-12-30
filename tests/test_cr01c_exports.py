"""Normalized CR-01C evidence and local interactive viewer are checked without an engine."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from examples.cr01_vectors import digest
from examples.cr01c_report import read_rows, summary
from examples.cr01c_run import parameters
from examples.cr01_followup_view import MEASURED, compare, criteria, load, render


HERE = Path(__file__).resolve().parents[1]/'examples'


class IntentExports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = HERE/'cr01c_local.csv'
        cls.rows = read_rows(cls.source)
        cls.meta = json.loads((HERE/'cr01c_usage.json').read_text(encoding='utf8'))

    def test_profiles_prompts_and_observed_credits(self):
        profile = json.loads((HERE/'cr01b_usage.json').read_text(encoding='utf8'))['local']['engine']
        p = parameters(profile)
        m = self.meta
        self.assertEqual(m['engine_hash'],digest(profile))
        self.assertEqual((m['model'],m['messages_hash'],m['case_hash']),(p['model'],p['prompts'],p['cases']))
        protocol = HERE.parent/'docs'/'CR01C_PROTOCOL.md'
        self.assertEqual(m['protocol_sha256_lf'],sha256(protocol.read_text(encoding='utf8').encode()).hexdigest())
        self.assertEqual(m['metrics_sha256_lf'],sha256(self.source.read_text(encoding='utf8').encode()).hexdigest())
        self.assertEqual(m['observed'],['words','model'])
        self.assertEqual(m['projected'],['gate'])
        live = [r for r in self.rows if r['policy'] in m['observed']]
        self.assertEqual(len(live),204)
        self.assertEqual(sum(r['chats'] for r in live),m['completed_chats'])
        self.assertEqual(m['completed_chats'],102)
        self.assertEqual(sum(r['credits'] for r in live),m['observed_credits'])
        self.assertLessEqual(sum(r['seconds'] or 0 for r in live),m['first_to_last_seconds']+0.01)
        for r in self.rows:
            self.assertEqual(r['credits'],r['chats']+r['word_checks']+2*r['lookups']+r['components'])
            self.assertLessEqual(r['credits'],7)

    def test_outputs_and_denominators_match(self):
        result = summary(self.rows)
        self.assertEqual(result,self.meta['groups'])
        for name,count,n,m,k in [('repeat',72,36,36,0),('challenge',30,18,6,6)]:
            group = result[name]
            self.assertNotIn('online_seconds',group['gate'])
            for p,s in group.items():
                self.assertEqual((s['n'],s['answerable'],s['absent'],s['ambiguous']),(count,n,m,k))
                self.assertEqual(s['solved']+s['refused']+s['clarified'],s['score'])
                self.assertLessEqual(s['strict'],s['score'])
                self.assertLessEqual(s['strict'],s['recognized'])
                self.assertEqual(s['wins_over_words']-s['losses_to_words'],s['score']-group['words']['score'])

    def test_offline_viewer_separates_projections_and_preserves_rows(self):
        doc = render('zh')
        self.assertIn("default-src 'none'",doc)
        self.assertNotIn('<script src=',doc)
        self.assertNotIn('/*DATA*/',doc)
        data = json.loads(doc.split('const data = ',1)[1].split(';\n',1)[0])
        self.assertEqual(data['language'],'zh')
        self.assertEqual(len(data['items']),102)
        seen = {r['key']:r['choices'] for r in data['items']}
        self.assertEqual(len(seen),102)
        for choices in seen.values():
            self.assertTrue({'words','model','gate'}<=choices.keys())
            self.assertEqual(choices['model']['calls'],1)
            self.assertEqual(choices['words']['calls'],0)
            self.assertIsNone(choices['gate']['seconds'])
            if 'automatic' in choices:
                self.assertEqual(len(choices),9)
                self.assertIsNone(choices['combined_replay']['seconds'])
                self.assertIsNotNone(choices['selective']['seconds'])
            else:
                self.assertEqual(len(choices),3)
        with self.assertRaises(ValueError):
            render('unsupported')

    def test_cross_experiment_table_uses_only_shared_measured_requests(self):
        items = load()
        totals = {r['route']:r for r in compare(items,baseline='words')}
        self.assertEqual(set(totals),set(MEASURED))
        self.assertEqual(totals['model']['calls'],72)
        self.assertEqual(totals['model']['delivered'].split('/')[1],'36')
        self.assertEqual(totals['model']['refused'].split('/')[1],'36')
        self.assertEqual(totals['words']['calls'],0)
        self.assertEqual(totals['contract']['calls'],0)
        for by in ('condition','scope','order'):
            groups = list(compare(items,by,baseline='words'))
            for name,t in totals.items():
                for k in ('score','wins','losses','wrong_execution','calls','tokens','credits'):
                    self.assertEqual(sum(r[k] for r in groups if r['route']==name),t[k])
                self.assertEqual(t['wins']-t['losses'],t['score']-totals['words']['score'])
        for data,base in ((items[1:],'model'),(items,'gate')):
            with self.assertRaises(ValueError):
                list(compare(data,baseline=base))

    def test_replacement_needs_each_group_to_pass(self):
        items = load()
        result = criteria(items)
        self.assertFalse(result['selective']['projected'])
        self.assertTrue(result['gate']['projected'])
        for name,data in result.items():
            self.assertEqual(data['meets_all_conditions'],all(not g['failed'] for g in data['groups'].values()))
            for g in data['groups'].values():
                d = g['delta']
                if name=='selective':
                    self.assertEqual('credits' in g['failed'],d['credits']>=0)
                else:
                    self.assertEqual('calls' in g['failed'],d['calls']>=0)
                    self.assertEqual('credits' in g['failed'],d['credits']>0)
        # Even a large saving on the second order cannot compensate for a tie on the first.
        for row in items:
            if row['sample']=='repeat':
                a = row['choices']['automatic']
                row['choices']['selective'] = dict(a,credits=a['credits']-row['order'])
        self.assertFalse(criteria(items)['selective']['meets_all_conditions'])
        with self.assertRaises(ValueError):
            criteria(items[:-1])
