from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from examples.ballot_experiment import enumerate_votes, trial
from open_roundtable.core import Kernel
from open_roundtable.decisions import decision_report


class BallotExperimentTests(unittest.TestCase):
    def test_advisory_pair_ties_do_not_control_the_final_vote(self):
        required = trial('two_pairs', '10101')
        advisory = trial('two_pairs', '10101', advisory=True)
        self.assertEqual(required['root']['status'], 'awaiting_settlement')
        self.assertEqual(advisory['root']['status'], 'accepted')
        self.assertEqual((advisory['root']['yes'], advisory['root']['no']), (3, 2))
        self.assertEqual(advisory['experiment']['ballots'], 9)
        self.assertEqual(advisory['experiment']['work_credits'], 5)
        self.assertEqual(advisory['experiment']['unresolved_observations'], 2)
        self.assertEqual(len(advisory['advice']), 2)
        self.assertEqual(trial('two_pairs', '10100', advisory=True)['root']['status'], 'insufficient_support')

    def test_advisory_groups_keep_the_flat_electorate_and_add_ballots(self):
        result = enumerate_votes(advisory=True)
        for layout, item in result.items():
            self.assertEqual(item['accepted'], 16)
            self.assertEqual(item['work_credits'], 160)
            self.assertEqual(item['awaiting_settlement'], 0)
            self.assertEqual(item['pivotal_assignments'], dict.fromkeys('ABCDE', 6))
            if layout != 'flat':
                self.assertGreater(item['ballots'], result['flat']['ballots'])
                self.assertGreater(item['approved_with_unresolved_advice'], 0)

    def test_saved_nested_trial_keeps_every_advisory_level_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'trial.db'
            result = trial('nested', '10101', path, advisory=True)
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                trial('nested', '11111', path, advisory=True)
            self.assertEqual(path.read_bytes(), before)
            with closing(Kernel(path)) as k:
                report = decision_report(k.db, result['root']['topic'])
                self.assertEqual(report['advice'], result['advice'])
                middle = decision_report(k.db, report['advice'][0]['source'])
                self.assertEqual(len(middle['advice']), 1)
                self.assertEqual(middle['advice'][0]['no'], 1)

    def test_three_supporters_can_fail_at_either_stage(self):
        self.assertEqual(trial('flat', '11100')['root']['status'], 'accepted')
        trio = trial('trio', '11100')
        self.assertEqual(trio['root']['status'], 'insufficient_support')
        self.assertEqual(trio['leaf_ballots']['uncast'], 1)
        self.assertEqual(trio['leaf_ballots']['yes'], 2)
        blocked = trial('trio', '10011')
        self.assertEqual(blocked['root']['status'], 'awaiting_settlement')
        self.assertEqual(blocked['account']['work_credits'], 5)
        self.assertEqual(blocked['account']['unsettled_work_credits'], 3)
        self.assertEqual(blocked['leaf_ballots']['yes'], 1)
        self.assertEqual(blocked['leaf_ballots']['uncast'], 2)

    def test_exhaustive_results_match_approval_counts(self):
        result = enumerate_votes()
        counts = {key: item['accepted'] for key, item in result.items()}
        self.assertEqual(counts, dict(flat=16, pair=4, trio=12, quartet=5, two_pairs=2, nested=3))
        self.assertEqual(result['flat']['pivotal_assignments'], dict.fromkeys('ABCDE', 6))
        self.assertEqual(result['two_pairs']['pivotal_assignments'], dict(A=2, B=2, C=2, D=2, E=0))
        for entry in result.values():
            self.assertEqual(entry['work_credits'], 160)
            self.assertEqual(entry['accepted'] + entry['awaiting_settlement'] + entry['insufficient_support'], 32)
            self.assertEqual(entry['accepted'] + entry['flat_pass_blocked'] + entry['flat_pass_short'], 16)
