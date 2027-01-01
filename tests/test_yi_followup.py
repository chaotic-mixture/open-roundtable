"""Archiving and decision rules for the independent framing and response diagnostics."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from examples import yi_followup as h, yi_framing as f


class FollowUpChecks(TestCase):
    def test_archive_exclusive_and_tamper_detection(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/'scores.csv'
            options = dict(seeds=(414,), repeats=1, budgets=(176,))
            with patch('socket.socket.connect', side_effect=AssertionError):
                rows = f.collect(**options)
                h.write(path, rows)
                with self.assertRaises(FileExistsError):
                    h.write(path, rows)
                other = h.read(path)
                self.assertEqual(rows, other)
                h.verify(other, **options)
                other[0]['certify_ns'] += 50
                h.verify(other, **options)
                other[0]['cert_correct'] -= 1
                with self.assertRaises(ValueError):
                    h.verify(other, **options)
            path = Path(temp)/'inputs.json'
            source = Path(temp)/'mock'
            source.write_bytes(b'baseline\n')
            with patch.object(h, 'FILES', {'file': source}), patch.object(h.b, 'registration', return_value={}):
                frozen = h.freeze(path)
                self.assertEqual(frozen, h.registration(path))
                source.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    h.registration(path)

    def test_no_lucky_seed_or_uncertified_win(self):
        cells = [dict(seed=s, regime='regular', method='position', budget=148, arm='guard',
                      cert_gain=1, cert_lost=0, cert_wrong=0, cert_unsupported=0)
                 for s in f.SEEDS]
        self.assertTrue(h.useful(cells))
        cells[0]['cert_gain'] = 0
        self.assertTrue(h.useful(cells))
        for key in ('cert_lost', 'cert_wrong', 'cert_unsupported'):
            cells[2][key] = 1
            self.assertFalse(h.useful(cells))
            cells[2][key] = 0
        cells[1]['cert_gain'] = 0
        self.assertFalse(h.useful(cells))
        with self.assertRaises(ValueError):
            h.useful(cells[:3])
        cells[0]['regime'] = 'mixed'
        with self.assertRaises(ValueError):
            h.useful(cells)
