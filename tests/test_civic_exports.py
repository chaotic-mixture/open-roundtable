"""Rebuild the public civic snapshot entirely offline."""
import csv
from pathlib import Path
import unittest

from examples import civic_report as report, civic_compare as compare, civic_audit as audit
from examples.civic_cases import ARMS, LOCAL, SEATS
from examples.civic_format import FIELDS


HERE = Path(__file__).resolve().parents[1]/'examples'


class MeasuredComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.read_turns(HERE/'civic_turns.csv')
        cls.summary = compare.summary(cls.rows)

    def test_reproduce_lf_normalized_artifacts(self):
        outputs = report.files(self.rows)
        for filename in ('civic_turns.csv', 'civic_metrics.csv', 'civic_usage.json'):
            self.assertEqual(outputs[filename], (HERE/filename).read_text(encoding='utf8'))
        self.assertEqual(len(self.rows), 324)
        self.assertEqual(len(compare.trials(self.rows)), 18)
        self.assertEqual(set(self.summary['members']), set(SEATS))

    def test_each_physical_call_once_and_all_three_branches(self):
        paths, physical = self.summary['paths'], self.summary['physical']
        for key in ('calls', 'input', 'output', 'tokens', 'credits', 'ms', 'missing_usage'):
            self.assertEqual(physical[key],
                             paths['private'][key]+paths['peers'][key]-paths['first'][key])
        self.assertEqual((physical['calls'], physical['credits'], physical['tokens']),
                         (312, 310, 381879))
        self.assertEqual([paths[a]['pending'] for a in ARMS], [6,11,6])
        self.assertEqual([paths[a]['correct'] for a in ARMS], [149,158,170])
        for arm in ARMS:
            score = paths[arm]
            self.assertEqual(score['correct']-paths['first']['correct'],
                             score['WC']-score['CW']+score['UC']-score['CU'])
            self.assertEqual(score['correct']+score['wrong']+score['unknown'], 3*score['matched'])
            self.assertLessEqual(score['calls'], 12*18)
            self.assertLessEqual(score['credits'], score['calls'])
            self.assertGreaterEqual(score['pending_on_common'], score['pending'])
            self.assertEqual(score['pending'], score['ties']+score['incomplete'])
            self.assertEqual(score['A']+score['B']+score['missing'], 108)
        self.assertEqual([paths[a]['changes'] for a in ARMS], [0,4,7])

    def test_local_diagnostic_kept_separate(self):
        with (HERE/'civic_format.csv').open(encoding='utf8', newline='') as file:
            reader = csv.DictReader(file)
            self.assertEqual(reader.fieldnames, list(FIELDS))
            rows = list(reader)
        expected = [r for r in self.rows if r['member'] == LOCAL and r['attempted']]
        self.assertEqual(len(rows), 2*len(expected))
        for i, src in enumerate(expected):
            pair = rows[2*i:2*i+2]
            self.assertEqual({r['variant'] for r in pair}, {'json','schema'})
            for r in pair:
                self.assertEqual(r['seed'], str(30000+i))
                self.assertTrue(all(str(src[k])==r[k] for k in ('repeat','issue','arm')))
                self.assertIn(r['status'], ('ok','unfinished','invalid_json','field_content','field_type','field_set'))
                self.assertTrue(all(int(r[k])>=0 for k in ('input','output','ms')))
        self.assertEqual([sum(r['status']=='ok' for r in rows if r['variant']==v)
                          for v in ('json','schema')], [26,46])
