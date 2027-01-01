"""Offline audit checks without inspecting the held-out cells during design."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from examples import yi_benchmark as b
from examples import yi_cases as c


class BenchmarkChecks(TestCase):
    def test_freeze_is_exclusive_and_source_changes_are_detected(self):
        with TemporaryDirectory() as folder:
            target = Path(folder)/'pin.json'
            path = Path(folder)/'source'
            path.write_bytes(b'demo\r\n')
            with patch.object(b, 'PINNED', {'source': path}):
                pin = b.freeze(target)
                with self.assertRaises(FileExistsError):
                    b.freeze(target)
                path.write_bytes(b'demo\n')
                self.assertEqual(b.registration(target), pin)
                path.write_bytes(b'change')
                with self.assertRaises(ValueError):
                    b.registration(target)

    def test_offline_archive_is_replayable_and_measured_time_is_separate(self):
        opts = dict(seeds=[302], repeats=1, budgets=[176])
        with patch('socket.socket.connect', side_effect=AssertionError):
            rows, meta = b.collect(**opts)
        self.assertEqual(len(rows), 2*2*2*len(c.ARMS))
        for row in rows:
            self.assertEqual(row['supported'], 9)
            self.assertEqual(row['correct']+row['wrong']+row['abstain'], 9)
            self.assertEqual(row['justified']+row['unsupported'], 3)
            self.assertEqual(row['sent'], 0 if row['arm'] == 'none' else 176)
        self.assertEqual(meta['calibration']['position']['covered'], 32*30)
        self.assertEqual(meta['calibration']['line']['card']['reference'],
                         meta['calibration']['position']['card']['reference'])
        with TemporaryDirectory() as folder:
            target = Path(folder)/'trial'
            b.write(target, rows, meta)
            with self.assertRaises(FileExistsError):
                b.write(target, rows, meta)
            archived, info = b.read(target)
            self.assertEqual(archived, rows)
            self.assertEqual(info, meta)
        b.verify(archived, info, **opts)
        archived[3]['encode_ns'] += 100
        b.verify(archived, info, **opts)
        archived[3]['correct'] += 1
        with self.assertRaises(ValueError):
            b.verify(archived, info, **opts)
        info['calibration']['line']['card']['offsets'][5] += 1
        with self.assertRaises(ValueError):
            b.verify(rows, info, **opts)

    def test_preference_requires_repeatability_and_safe_controls(self):
        rows = [dict(method=m, regime=r, budget=176, streaming=1, seed=s, arm=a,
                     correct=12 if a == 'residual' else 11, wrong=1, unsupported=0,
                     rise_correct=4)
                for m in c.METHODS for r in c.REGIMES for s in c.SEEDS for a in c.ARMS]
        self.assertTrue(b.prefer(rows, 176, True))
        one = next(row for row in rows if row['arm'] == 'residual')
        one['correct'] = 11
        self.assertTrue(b.prefer(rows, 176, True))
        for k, value in dict(wrong=2, rise_correct=3, unsupported=1, correct=10).items():
            old = one[k]
            one[k] = value
            self.assertFalse(b.prefer(rows, 176, True))
            one[k] = old
        for a in ('base', 'swapped', 'table'):
            control = deepcopy(rows)
            for row in control:
                if row['arm'] == a and row['regime'] == 'shifted':
                    row['correct'] = 12
            self.assertFalse(b.prefer(control, 176, True))
        with self.assertRaises(ValueError):
            b.prefer(rows[1:], 176, True)
        with self.assertRaises(ValueError):
            b.prefer(rows+rows[:1], 176, True)
