"""Run the public discussion examples from the bundled exports alone."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DiscussionReleaseTests(unittest.TestCase):
    def cli(self, module, *args, code=0):
        run = subprocess.run([sys.executable, '-E', '-B', '-m', 'examples.'+module, *args],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout if code==0 else run.stderr

    def test_reference_summary_distinguishes_missing_evidence_from_no_gain(self):
        result = json.loads(self.cli('discussion_report'))
        self.assertEqual(result['cost']['rows'], 1004)
        self.assertEqual(result['cost']['calls'], 7352)
        self.assertEqual(result['cost']['expert_calls'], 96)
        self.assertEqual(result['cost']['credits'], 7448)
        self.assertEqual(result['main']['9B']['direct']['correct'], 24)
        self.assertEqual(result['main']['27B']['delegated']['unresolved'], 5)
        self.assertEqual(result['splits']['9B'], {})
        split = result['splits']['27B']['direct']
        self.assertEqual((split['cases'], split['correct_before'], split['correct']), (11,5,7))
        self.assertEqual((split['gains'],split['losses']), (5,3))
        self.assertEqual(result['screens']['9B']['cases'], 96)
        self.assertEqual(len(result['screens']['27B']['splits']), 11)
        extra = split['second_round']
        self.assertEqual((extra['calls'], extra['credits']), (55,55))
        self.assertEqual((extra['input_tokens'],extra['output_tokens']), (26566,2319))
        self.assertEqual(round(extra['seconds'],1), 289.7)
        self.assertIsNone(result['replicated_on_own_splits'])
        self.assertEqual(result['evidence']['27B']['unsupported_correct'],7)
        self.assertEqual(result['evidence']['9B']['ratified'],5)
        table = self.cli('discussion_report','--table')
        self.assertIn('9B has no eligible split cases',table)
        self.assertIn('7,448',table)
        self.assertIn('55 extra calls',table)
        self.assertIn('5 / 7',table)

    def test_exported_vote_and_rule_check_on_both_sides_of_one_hour(self):
        for case, answer, gap in [('109-shared','release',[]),('112-shared','revise',['a@35-42'])]:
            with self.subTest(case=case):
                record = json.loads(self.cli('discussion_analysis','examples/discussion_27b_confirm.csv',
                                             '--case',case,'--mode','direct'))
                self.assertNotIn('seats',record)
                self.assertEqual(record['metrics']['answer'],answer)
                self.assertEqual(record['metrics']['decision'],'release')
                self.assertEqual(record['findings']['R'],gap)
                self.assertEqual(record['metrics']['final'],'YNYYN')
                self.assertIn('Raz:31-35',record['shifts'])

    def test_exported_case_must_belong_to_the_selected_batch(self):
        error = self.cli('discussion_analysis','examples/discussion_9b_metrics.csv',
                         '--case','112-shared',code=2)
        self.assertIn('unknown case or mode',error)
