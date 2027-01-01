"""Independent short frame and uncertainty checks, using construction examples only."""
from itertools import product
from unittest import TestCase

from examples import yi_cases as c, yi_channel as y, yi_framing as f


class FramingChecks(TestCase):
    def setUp(self):
        self.profile = y.calibrate('position', ((100,)*32,))
        self.row = tuple([80, 130, None, 91]+[100]*28)

    def test_reference_cost_is_charged_only_when_used(self):
        for arm, size in [('table20', 20), ('table15', 15), ('table13', 13),
                          ('residual20', 20), ('residual18', 18)]:
            frame = f.send(arm, self.row, self.profile, trace=17, part=0, budget=176)
            self.assertEqual(len(frame), 44)
            r = f.receive(frame, self.profile, trace=17, part=0, budget=176)
            self.assertEqual(r.arm, arm)
            self.assertEqual(r.header, size)
            self.assertLessEqual(r.used+r.header, 44)
            self.assertIsNone(r.values[2])
            if arm in ('table13', 'table15'):
                self.assertEqual(r.values, self.row)
                self.assertEqual(f.receive(frame, None, 17, 0, 176), r)

    def test_bad_lengths_crc_and_stale_identity(self):
        for arm in f.ARMS:
            frame = f.send(arm, self.row, self.profile, 17, 0, 176)
            for invalid in (frame[1:], frame+b' ', bytes([frame[0]^4])+frame[1:],
                            frame[:-1]+bytes([frame[-1]^1])):
                with self.assertRaises(ValueError):
                    f.receive(invalid, self.profile, 17, 0, 176)
            with self.assertRaises(ValueError):
                f.receive(frame, self.profile, 17, 1, 176)
            with self.assertRaises(ValueError):
                f.receive(frame, self.profile, 21, 0, 176)
        msg = f.send('residual18', self.row, self.profile, 17, 0, 176)
        for model in (None, y.calibrate('line', ((100,)*32,))):
            with self.assertRaises(ValueError):
                f.receive(msg, model, 17, 0, 176)

    def test_choose_table_first_then_only_exact_residual_or_fall_back(self):
        prior = tuple([80, 120]+[100]*30)
        model = y.calibrate('position', (prior,))
        # Choose a value between representable bins of the compact table.
        row = next(prior[:2]+(x,)+prior[3:] for x in range(97, 104)
                   if self.loop('table13', prior[:2]+(x,)+prior[3:], model, 148).values[2] != x)
        chosen = self.loop('guard', row, model, 148)
        self.assertEqual(chosen.arm, 'residual18')
        self.assertEqual(chosen.values, row)
        for other in (None, self.profile):
            self.assertEqual(self.loop('guard', row, other, 148).arm, 'table13')
        self.assertEqual(self.loop('guard', row, model, 176).arm, 'table13')
        self.assertEqual(self.loop('guard', (None,)*32, model, 148).arm, 'table13')

    def loop(self, arm, row, model, budget):
        return f.receive(f.send(arm, row, model, 31, 3, budget), model, 31, 3, budget)

    def test_reported_intervals_include_every_original_code(self):
        for budget in f.BUDGETS:
            for offset in range(0, 255, 27):
                row = (0, 254, None)+tuple((i+offset) % 255 for i in range(29))
                for arm in f.ARMS:
                    r = self.loop(arm, row, self.profile, budget)
                    for value, span, decoded in zip(row, r.bounds, r.values, strict=True):
                        if span is None:
                            self.assertIsNone(decoded)
                        else:
                            self.assertLessEqual(span[0], value)
                            self.assertLessEqual(value, span[1])

    def test_certified_checks_require_all_completions_to_agree(self):
        qs = [c.Query('before', (0,)), c.Query('near', (0,)), c.Query('rise', (0, 1))]
        for a, b in product(((0, 1), (1, 5), (2, 2), (9, 12)), repeat=2):
            answers = [c.solve(p, (3, 2), qs)
                       for p in product(range(a[0], a[1]+1), range(b[0], b[1]+1))]
            expected = ''.join(v[0] if len(set(v)) == 1 else 'U' for v in zip(*answers))
            self.assertEqual(f.certify((a, b), (3, 2), qs), expected)
        self.assertEqual(f.certify((None, (9, 9)), (3, 2), qs), 'UUU')

    def test_holdout_and_scoring_on_a_fixture(self):
        self.assertTrue(set(f.SEEDS).isdisjoint(c.SEEDS))
        matrix = f.collect(seeds=(411,), repeats=1, budgets=(148,))
        self.assertEqual(len(matrix), len(c.METHODS)*len(f.ARMS)*len(f.REGIMES))
        for r in matrix:
            self.assertEqual(r['sent'], 148)
            self.assertEqual(r['supported'], 9)
            self.assertEqual(r['justified'], 3)
            self.assertEqual(r['cert_wrong'], 0)
            self.assertEqual(r['cert_correct']+r['cert_unknown'], 9)
            if r['arm'] == 'guard':
                self.assertEqual(r['cert_lost'], 0)
                self.assertEqual(r['table_frames']+r['residual_frames'], 4)
