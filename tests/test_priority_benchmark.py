"""Paired trial design, budget checks and offline replay."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples import priority_benchmark as batch


class PriorityBenchmarkTests(unittest.TestCase):
    def test_frozen_case_grid(self):
        cases = list(batch.cases())
        self.assertEqual(len(cases), 81)
        self.assertEqual(len({(seed, profile) for seed, profile, _ in cases}), 81)
        for size in (7, 11, 22):
            self.assertEqual(sum(len(spec['shifts']) == size for _, _, spec in cases), 27)
        for seed in (701, 801):
            profiles = {profile: spec for number, profile, spec in cases if number == seed}
            self.assertEqual(set(profiles), {'original', 'coupled', 'exception', 'fixed'})
            self.assertEqual(profiles['exception']['criteria'][1], dict(shift='A', field='delta', min=1, max=1))
            self.assertEqual([item['shift'] for item in profiles['fixed']['criteria']], list('ABCD'))

    def test_holdout_is_disjoint_and_checks_cross_strategy_evidence(self):
        original = {seed for seed, _, _ in batch.cases()}
        fresh = list(batch.cases((901, 1001)))
        self.assertEqual(len(fresh), 72)
        self.assertFalse(original & {seed for seed, _, _ in fresh})
        with tempfile.TemporaryDirectory() as tmp, patch.object(batch, 'cases', return_value=[fresh[0]]):
            folder = Path(tmp) / 'holdout'
            summary = batch.run(folder, 10000, strategies=True)
            self.assertEqual(set(summary['arms']), {'basic', 'pairs', 'tight-first', 'combined'})
            self.assertEqual(summary, batch.run(folder, 10000, strategies=True, verify_only=True))
            metrics = folder / 'metrics.csv'
            metrics.write_text(metrics.read_text().replace('basic', 'other'))
            with self.assertRaisesRegex(ValueError, 'metrics'):
                batch.run(folder, 10000, strategies=True, verify_only=True)

    def test_replay_compares_saved_receipts_and_timing(self):
        case = next(batch.cases())
        with tempfile.TemporaryDirectory() as tmp, patch.object(batch, 'cases', return_value=[case]):
            folder = Path(tmp) / 'run'
            summary = batch.run(folder, 200)
            self.assertEqual(summary['arms']['selective']['work_credits'], 1)
            self.assertEqual(summary['arms']['delegated']['work_credits'], 3)
            self.assertEqual(summary['arms']['selective']['skipped'], 1)
            self.assertEqual(summary, batch.run(folder, 200, verify_only=True))
            with self.assertRaises(FileExistsError):
                batch.run(folder, 200)
            with self.assertRaisesRegex(ValueError, 'limit'):
                batch.run(folder, 10000, verify_only=True)
            ledger = next(folder.glob('*-direct.sqlite3'))
            with closing(sqlite3.connect(ledger)) as db, db:
                db.execute('UPDATE benchmark_timing SET seconds=-1')
            with self.assertRaisesRegex(ValueError, 'timing'):
                batch.run(folder, 200, verify_only=True)
