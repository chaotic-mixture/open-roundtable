"""Small, deliberately separate fixtures for the synthetic timing experiment."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from examples import yi_cases as c
from examples import yi_channel as y


class SyntheticChecks(TestCase):
    def setUp(self):
        self.scene = c.scene(316, 'regular', 1)
        self.profile = y.calibrate('position', c.references(4))
        self.configs = [c.Setting('position', 176, True, name) for name in c.ARMS]

    def test_closed_channel_before_any_question(self):
        order = []
        original = y.Inbox.close
        def close(box):
            order.append('closed')
            return original(box)
        ask = c.questions
        def spy(*args):
            order.append('asked')
            return ask(*args)
        with patch.object(y.Inbox, 'close', close), patch.object(c, 'questions', spy):
            trial = c.prepare(self.scene, {'position': self.profile}, self.configs)
        self.assertEqual(order, ['closed']*(len(c.ARMS)-1)+['asked'])
        self.assertEqual(len(trial.records), len(c.ARMS))
        self.assertEqual(c.questions(self.scene), trial.queries)
        left = c.prepare(self.scene, {'position': self.profile}, self.configs[::-1])
        self.assertEqual(trial.gold, left.gold)
        self.assertEqual(left.queries, trial.queries)
        self.assertEqual({k: v.values for k, v in left.records.items()},
                         {k: v.values for k, v in trial.records.items()})

    def test_visibility_and_missing_counterexamples(self):
        for regime in c.REGIMES:
            scene = c.scene(318, regime, 0)
            queries = c.questions(scene)
            self.assertEqual(len(scene.marks), 128)
            self.assertEqual(scene.pulses.count(None), 8)
            self.assertEqual(scene.marks.count(None), 8)
            self.assertNotEqual(scene.pulses, scene.donor)
            self.assertEqual(Counter(q.kind for q in queries), {k: 4 for k in c.RELATIONS})
            self.assertEqual(len(set(queries)), 12)
            for kind in c.RELATIONS:
                subset = [q for q in queries if q.kind == kind]
                expected = c.oracle(scene, subset)
                self.assertEqual(expected.count('U'), 1)
                self.assertEqual(c.solve(scene.pulses, scene.marks, subset), expected)
                for q in subset:
                    if c.oracle(scene, [q]) != 'U':
                        continue
                    # Two completions of exactly the same incomplete observation have opposite answers.
                    possible = set()
                    for sign in (1, -1):
                        p, m = list(scene.pulses), list(scene.marks)
                        for t, index in enumerate(q.indices):
                            gap = sign*(3 if t == 0 else -3) if kind != 'near' else (3 if sign > 0 else 0)
                            if p[index] is None:
                                p[index] = m[index]-gap
                            elif m[index] is None:
                                m[index] = p[index]+gap
                        possible.add(c.solve(p, m, [q]))
                    self.assertEqual(possible, {'T', 'F'})

    def test_integer_boundaries_and_signed_lag(self):
        p = (7, 7, 7, 7, None)
        m = (7, 5, 10, 9, 7)
        queries = [c.Query('before', (0,)), c.Query('near', (1,)), c.Query('near', (2,)),
                   c.Query('near', (3,)), c.Query('rise', (0, 1)), c.Query('rise', (1, 3)),
                   c.Query('rise', (0, 4))]
        self.assertEqual(c.solve(p, m, queries), 'FTFTFTU')
        self.assertEqual(c.solve((7, 8), (8, 9), [c.Query('rise', (0, 1))]), 'F')

    def test_disconnect_and_no_message_are_separate(self):
        trial = c.prepare(self.scene, {'position': self.profile}, self.configs)
        by_arm = {k.arm: v for k, v in trial.records.items()}
        for arm, record in by_arm.items():
            sent = 0 if arm == 'none' else 176
            self.assertEqual(record.sent, sent)
            self.assertEqual(record.payload+record.headers+record.padding, sent)
            self.assertEqual(record.received, sent if arm != 'drop' else sent//2)
        self.assertEqual(by_arm['drop'].values[:64], by_arm['residual'].values[:64])
        self.assertEqual(by_arm['drop'].values[64:], (None,)*64)
        self.assertEqual(by_arm['none'].values, (None,)*128)
        record = c.prepare(self.scene, {'position': self.profile},
                           [c.Setting('position', 176, False, 'drop')])
        self.assertEqual(next(iter(record.records.values())).received, 0)
        with self.assertRaises(ValueError):
            c.prepare(self.scene, {'position': self.profile}, [c.Setting('line', 176, True, 'base')])

    def test_answers_score_unknowns_repairs_and_regressions_separately(self):
        qs = [c.Query('rise', (i, i+1)) for i in range(6)]
        row = c.measure('TFTFUU', 'TUTFTU', qs, baseline='FTTUUU', table='TFFUUU')
        self.assertEqual([row[k] for k in ('correct', 'wrong', 'abstain', 'justified', 'unsupported')],
                         [3, 0, 1, 1, 1])
        self.assertEqual(row['supported'], 4)
        self.assertEqual(row['rise_correct'], 3)
        self.assertEqual(row['fixed'], 1)
        self.assertEqual(row['recovered'], 1)
        self.assertEqual(row['lost'], 0)
        self.assertEqual(row['table_gain'], 2)
        self.assertEqual(row['table_loss'], 1)
        self.assertEqual(c.measure('TT', 'FU', qs[:2], 'TT', 'TT')['lost'], 2)
        for answers in ('T', 'T?', 'TFT'):
            with self.assertRaises(ValueError):
                c.measure('TT', answers, qs[:2], 'TT', 'TT')
