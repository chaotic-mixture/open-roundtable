import unittest

from examples.ballot_experiment import enumerate_votes, trial


class BallotExperimentTests(unittest.TestCase):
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
