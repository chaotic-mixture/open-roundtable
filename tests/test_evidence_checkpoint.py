"""The five-trial archive remains independently reproducible after resuming the main study."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from examples import civic_audit as audit, evidence_citations as cite, evidence_compare as scores
from examples import evidence_report as report, evidence_run as exp, evidence_view as view

ROOT = Path(__file__).resolve().parents[1]/'examples'/'evidence_checkpoint'


class FrozenCheckpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.read_turns(ROOT/'evidence_turns.csv', exp.STUDY, allow_prefix=True)
        cls.probe = audit.read_turns(ROOT/'evidence_probe.csv', exp.PROBE)

    def test_require_explicit_partial_input(self):
        with self.assertRaisesRegex(ValueError, 'incomplete export'):
            audit.read_turns(ROOT/'evidence_turns.csv', exp.STUDY)
        with self.assertRaisesRegex(ValueError, 'incomplete export'):
            report.files(self.rows, self.probe)
        with self.assertRaisesRegex(ValueError, 'whole trials'):
            scores.summary(self.rows, checkpoint=True)
        with self.assertRaisesRegex(ValueError, 'no whole trial'):
            scores.split_checkpoint(self.rows[:35])
        with self.assertRaisesRegex(ValueError, 'unexpected slot'):
            scores.split_checkpoint(self.rows[:37]+self.rows[38:])
        self.assertEqual(report.input_source(checkpoint=True), (ROOT, True))

    def test_reproduction_and_unfinished_work(self):
        with patch.object(exp.transit_debate, '_read', side_effect=AssertionError('credentials')):
            files = report.files(self.rows, self.probe, checkpoint=True)
        for name, data in files.items():
            if name.startswith('evidence_'):
                self.assertEqual(data, (ROOT/name).read_text(encoding='utf8'))
        data = json.loads(files['summary.json'])
        info = data['checkpoint']
        self.assertEqual((info['recorded'], info['scored_slots'], info['without_receipts']), (181,180,251))
        self.assertEqual((info['unfinished_work']['calls'], info['unfinished_work']['missing_usage']), (1,1))
        self.assertEqual(info['total_recorded_work']['credits'], 172)
        self.assertEqual(info['total_recorded_work']['calls'], 177)
        self.assertEqual(info['total_recorded_work']['tokens'], 268828)
        self.assertEqual(data['physical']['calls'], 176)
        self.assertEqual([data['paths'][a]['correct'] for a in exp.ARMS], [22,26,59,20,56,55])
        self.assertEqual([data['paths'][a]['pending'] for a in exp.ARMS], [3,2,2,2,1,0])
        self.assertTrue(all(c['repeatable'] is None for topic in data['topics'].values()
                            for c in topic['comparisons'].values()))
        self.assertTrue(files['summary.md'].startswith('> **Checkpoint.**'))
        self.assertEqual(len(files['evidence_metrics.csv'].splitlines()), 31)

    def test_view_and_citation_do_not_promote_partial_trial(self):
        data = view.view_data(self.rows, checkpoint=True)
        self.assertEqual(len(data['panels']), 5)
        self.assertEqual(data['checkpoint']['tail']['calls'], 1)
        self.assertEqual(data['overview']['all']['paths']['pooled']['calls'], 30)
        self.assertNotIn('exploratory_reviews', data['overview']['all'])
        skipped = [v for p in data['panels'] for v in p['votes'].values()
                   if v['turns']['views']['status'] == 'skipped']
        self.assertTrue(skipped)
        self.assertTrue(all(not v['peers'] and not v['turns']['views']['attempted'] for v in skipped))
        single = view.view_data(self.rows[:40], checkpoint=True)
        self.assertEqual(set(single['overview']), {'all','shade'})
        out = cite.run(self.rows, checkpoint=True)
        self.assertTrue(out['checkpoint'])
        self.assertEqual((out['references'], out['expert_credits'], out['replayed_credits']), (5,3,30))
        self.assertEqual((out['correct'], out['wrong'], out['unknown']), (74,10,6))

    def test_self_contained_verifier_and_tamper_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for p in ROOT.iterdir():
                if p.suffix in ('.json','.csv','.py'):
                    (folder/p.name).write_bytes(p.read_bytes())
            command = [sys.executable, '-I', '-B', 'verify.py']
            result = subprocess.run(command, cwd=folder, capture_output=True, check=True)
            self.assertIn(b'Verified 5 finished trials', result.stdout)
            with (folder/'evidence_turns.csv').open('ab') as f:
                f.write(b'changed')
            result = subprocess.run(command, cwd=folder, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'verification failed', result.stderr)
