"""Changing the seed pairing must conserve every single-response grade."""
import unittest

from examples import arithmetic_sensitivity as check


def pair(seed, x, y):
    return dict(issue='fixture', pair=1, boundary='reversal', seed=seed,
                x_key='TTT', y_key='TTF', complete=True,
                raw_x='TT'+x, raw_y='TT'+y)


class Sensitivity(unittest.TestCase):
    def test_stable_and_reversed_marginals(self):
        a = pair(61000, 'T', 'T')
        b = pair(71000, 'F', 'F')
        result = check.recombine([a], [b], 'raw')
        self.assertEqual(result['same']['success'], 0)
        self.assertEqual(result['same']['identical'], 2)
        self.assertEqual(result['cross']['success'], 1)
        self.assertEqual(result['cross']['reverse'], 1)
        self.assertEqual(result['changed'], 2)
        for key in ('right', 'wrong', 'abstain'):
            self.assertEqual(result['same'][key], result['cross'][key])

    def test_missing_or_inconsistent_pairs(self):
        a = pair(61000, 'T', 'U')
        b = pair(71000, 'U', 'F')
        result = check.recombine([a], [b], 'raw')
        self.assertEqual(result['same']['unknown'], 2)
        self.assertEqual(result['cross']['unknown'], 1)
        self.assertEqual(result['cross']['reverse'], 0)
        result = check.recombine([a], [dict(b, complete=False)], 'raw')
        self.assertEqual(result['same']['pairs'], 0)
        with self.assertRaises(ValueError):
            check.recombine([a], [a], 'raw')
        with self.assertRaises(ValueError):
            check.recombine([a], [dict(b, x_key=b['y_key'])], 'raw')
        with self.assertRaises(ValueError):
            check.assignment([('U', 'F', 'F', 'F')])

    def test_only_seed_and_model_vary(self):
        sets = []
        for key in check.BATCHES:
            study = check.trial.settings(*key)
            prompts = [study.messages(case, number, arm, seat, {})
                       for number, case, (seat,), order in study.plan() for arm in order]
            self.assertEqual(len({check.digest(p) for p in prompts}), 108)
            sets.append(prompts)
        for values in sets:
            self.assertEqual(values, sets[0])
        self.assertEqual(check.rule_control(), dict(correct=36, checks=36, successes=18, pairs=18))

    def test_decision_rule_requires_the_correct_direction(self):
        for _, case, _, _ in check.trial.plan():
            self.assertEqual(check.direct(case), case.key[2])
        with self.assertRaises(ValueError):
            list(check.trial.plan('remote'))
        with self.assertRaises(ValueError):
            list(check.trial.plan(series=True))
