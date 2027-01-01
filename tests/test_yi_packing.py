"""A post hoc ordinary-table witness for the two conditional YI-003 cells."""
from unittest import TestCase

from examples import yi_packing as p


class PackingChecks(TestCase):
    def test_exact_spread_bound_and_ordinary_header(self):
        row = (0, 62, None, 31)*8
        for total in (148, 152):
            for part in range(4):
                packet = p.encode(row, 123, part, total)
                self.assertEqual(len(packet)*4, total)
                self.assertEqual(p.decode(packet, 123, part, total), row)
                for bad in [packet[:-1], packet+b'x', bytes([packet[0]^1])+packet[1:],
                            packet[:-2]+bytes([packet[-2]^4])+packet[-1:]]:
                    with self.assertRaises(ValueError):
                        p.decode(bad, 123, part, total)
                with self.assertRaises(ValueError):
                    p.decode(packet, 123, (part+1) % 4, total)
                with self.assertRaises(ValueError):
                    p.decode(packet, 124, part, total)

    def test_outside_domain_never_claimed_lossless(self):
        for row in ((0, 63)*16, (0, 254)*16, (False,)*32, (255,)*32, (2,)*30):
            with self.assertRaises(ValueError):
                p.encode(row, 1, 0, 148)
        for row in ((None,)*32, (254,)*32, (192, 254)*16):
            packet = p.encode(row, 1, 0, 148)
            self.assertEqual(p.decode(packet, 1, 0, 148), row)
        for args in ((1, 4, 148), (1, 0, 144), (-1, 1, 148), (True, 1, 148)):
            with self.assertRaises(ValueError):
                p.encode((1,)*32, *args)

    def test_paired_replay_reuses_cases_and_rejects_missing_frames(self):
        rows = p.check(seeds=(412,), repeats=2)
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row['traces'], 2)
            self.assertEqual(row['frames'], 8)
            self.assertEqual(row['sent'], 2*row['budget'])
            self.assertEqual(row['correct'], 18)
            self.assertEqual(row['justified'], 6)
            self.assertEqual(row['rise_correct'], 6)
            self.assertEqual(row['wrong']+row['unsupported'], 0)
