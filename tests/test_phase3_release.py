"""Run the offline Phase 3 release examples through the public commands."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.priority_benchmark import cases


ROOT = Path(__file__).resolve().parents[1]
WEEKEND = 'examples/consult_input.en.json'
COUPLED = 'examples/priority_903.en.json'


class Phase3ReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def cli(self, *args, module='open_roundtable', code=0):
        result = subprocess.run([sys.executable, '-m', module, *args], cwd=ROOT, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return json.loads(result.stdout)

    def review(self, source, name, *options, code=0):
        db = self.folder / (name + '.sqlite3')
        result = self.cli('review-priorities', source, '--db', db, *options, code=code)
        self.assertEqual(self.cli('verify-priorities', db), result)
        self.assertEqual(self.cli('account', db, result['topic'], '--expected-credits', '3'), result['account'])
        return result

    def test_selective_review_reaches_out_only_for_the_coupled_case(self):
        generated = next(spec for seed, profile, spec in cases((901,)) if (seed, profile) == (903, 'coupled'))
        self.assertEqual(json.loads((ROOT / COUPLED).read_bytes()), generated)
        weekend = self.review(WEEKEND, 'weekend')
        self.assertEqual((weekend['route'], weekend['account']['work_credits']), ('bound_attained', 1))
        coupled = self.review(COUPLED, 'coupled')
        self.assertEqual((coupled['route'], coupled['account']['work_credits']), ('delegated', 3))
        self.assertEqual(coupled['initial_criteria_met'], [True, True, False, False])
        self.assertEqual(coupled['criteria_met'], [True, True, True, False])
        self.assertEqual((coupled['initial_changed_shifts'], coupled['changed_shifts']), (5, 5))
        self.assertEqual((coupled['status'], coupled['state']), ('optimal', 'RESOLVED'))

    def test_required_review_spends_even_when_the_weekend_bound_is_attained(self):
        completed = self.review(WEEKEND, 'required', '--mode', 'delegated')
        self.assertEqual(completed['criteria_met'], [True, False])
        self.assertEqual(completed['child_state'], 'RESOLVED')
        self.assertEqual(completed['account']['work_credits'], 3)
        pending = self.review(WEEKEND, 'short', '--mode', 'delegated', '--review-nodes', '1', code=4)
        self.assertEqual((pending['status'], pending['optimal_prefix']), ('unknown', 1))
        self.assertEqual((pending['account']['posted_credits'], pending['account']['unsettled_work_credits']), (1, 2))
        vote = self.cli('explain-vote', self.folder / 'short.sqlite3', pending['topic'])
        self.assertEqual(vote['root']['status'], 'awaiting_settlement')
        self.assertEqual(vote['descendants'][0]['delivery'], 'waiting_for_decision')

    def test_unchanged_positions_have_different_decision_rights(self):
        for name, options in [('required', []), ('advisory', ['--advisory'])]:
            with self.subTest(name=name):
                db = self.folder / (name + '.sqlite3')
                result = self.cli('--layout', 'two_pairs', '--positions', '10101', '--db', db,
                                  *options, module='examples.ballot_experiment')
                report = self.cli('explain-vote', db, result['root']['topic'])
                self.assertEqual(report['root'], result['root'])
                self.assertEqual(result['experiment']['work_credits'], 5)
                if name == 'required':
                    self.assertEqual(report['root']['status'], 'awaiting_settlement')
                    self.assertEqual(report['root']['pending_children'], 2)
                    self.assertEqual(result['experiment']['ballots'], 4)
                else:
                    self.assertEqual(report['root']['status'], 'accepted')
                    self.assertEqual((report['root']['yes'], report['root']['no']), (3, 2))
                    self.assertEqual([(note['yes'], note['no']) for note in report['advice']], [(1, 1), (1, 1)])
                    self.assertEqual(result['experiment']['ballots'], 9)
