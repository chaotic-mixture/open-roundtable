"""Reproduce the portable local study and its seed sensitivity without a local service."""
from pathlib import Path
import unittest
from unittest.mock import patch

from examples import arithmetic_report as report, arithmetic_sensitivity as check


HERE = Path(__file__).resolve().parents[1]/'examples'


class Portable(unittest.TestCase):
    def test_regenerate_records_and_model_costs(self):
        with patch.object(check.trial.transit_debate, 'api', side_effect=AssertionError('inference')):
            batches = check.public()
            base = batches[check.BATCHES[0]]
            for outputs in (report.files(base), check.files(batches)):
                for filename, data in outputs.items():
                    if filename != 'summary.md':
                        self.assertEqual(data, (HERE/filename).read_text(encoding='utf8'))
            result = check.analyze(batches)
        self.assertEqual([len(b) for b in batches.values()], [108]*4)
        physical = result['physical']
        self.assertEqual([physical[k] for k in ('calls', 'local_calls', 'credits', 'tokens')],
                         [432, 432, 720, 187334])
        for batch in result['batches'].values():
            self.assertEqual(batch['complete'], 18)
            self.assertEqual(batch['statuses'], {'ok': 108})
            self.assertFalse(batch['consistent'])
            self.assertTrue(all(path['success'] == 0 for path in batch['paths'].values()))
        for model in result['combinations'].values():
            for pair in model.values():
                for key in ('pairs', 'right', 'wrong', 'abstain'):
                    self.assertEqual(pair['same'][key], pair['cross'][key])
        self.assertEqual(sum(pair['cross']['success'] for m in result['combinations'].values()
                             for pair in m.values()), 5)
        self.assertEqual(sum(pair['cross']['reverse'] for m in result['combinations'].values()
                             for pair in m.values()), 6)
