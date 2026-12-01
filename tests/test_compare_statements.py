import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class StatementAcceptanceTests(unittest.TestCase):
    def test_zero_charge_requires_two_matching_settled_receipts(self):
        job = '1' * 64
        settled = dict(job=job, provider='B', credits=0, receipt='2' * 64)
        pending = dict(settled, receipt=None)
        cases = [
            ([settled], [settled], 0, 0, 0),
            ([settled], [settled], 1, 1, 0),
            ([pending], [pending], 0, 1, None),
            ([pending], [settled], 0, 1, None),
            ([], [], 0, 1, None),
        ]
        with tempfile.TemporaryDirectory() as directory:
            local, partner = [Path(directory)/name for name in ('A.json', 'B.json')]
            for left, right, expected, status, observed in cases:
                with self.subTest(left=left, right=right, expected=expected):
                    local.write_text(json.dumps(dict(format=1, node='A', partner='B', entries=left)))
                    partner.write_text(json.dumps(dict(format=1, node='B', partner='A', entries=right)))
                    result = subprocess.run([sys.executable, '-m', 'examples.compare_statements',
                                             local, partner, '--require-job', job, '--expect-credits', str(expected)],
                                            capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, status, result.stderr)
                    required = json.loads(result.stdout)['required_job']
                    self.assertEqual(required, dict(job=job, matched=observed is not None,
                                                    expected_credits=expected, settled_credits=observed,
                                                    credits_match=observed == expected))
