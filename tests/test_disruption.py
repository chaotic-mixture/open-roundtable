"""The optional follow-up draft has its own checks and never inherits a vote."""
import json
from pathlib import Path
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from examples.disruption_benchmark import run
from examples.priority_review import review
from examples.reduce_disruption import build_draft, closer_starts, draft
from examples.verify_priority_review import verify


EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'consult_input.en.json'


class DisruptionTests(unittest.TestCase):
    def test_later_move_opens_an_earlier_slot_and_cutoffs_preserve_progress(self):
        rows = [('Axa', 1, 1), ('Bya', 2, 1)]
        # B initially occupies A's preferred hour. A can return after B moves.
        initial = [0, 1]
        for budget, expected, checked, finished in [
            (1, [0, 1], 1, False), (2, [0, 2], 2, False), (3, [1, 2], 3, True),
            (10, [1, 2], 3, True),
        ]:
            with self.subTest(budget=budget):
                self.assertEqual(closer_starts(rows, [], initial, budget), (expected, checked, finished))
        self.assertEqual(initial, [0, 1])

    def test_swapped_starts_have_no_strictly_closer_single_move(self):
        rows = [('Axa', 9, 1), ('Bya', 10, 1)]
        self.assertEqual(closer_starts(rows, [], [10, 9], 2), ([10, 9], 2, True))

    def test_preserve_false_flags_and_break_a_distance_tie_by_earlier_hour(self):
        rows = [('Axa', 24, 2)]
        rules = [(0, 'start', 24, 24), (0, 'end', 25, 28)]
        self.assertEqual(closer_starts(rows, rules, [26], 1), ([26], 1, False))
        self.assertEqual(closer_starts(rows, rules, [26], 20), ([23], 3, True))
        self.assertEqual(closer_starts([('Axa', 0, 1)], [], [167], 1), ([0], 1, True))
        self.assertEqual(closer_starts([('Axa', 167, 1)], [], [0], 1), ([167], 1, True))

    def test_rest_continuity_and_weekly_bounds(self):
        rows = [('Axa', 0, 6), ('Bxb', 6, 6)]
        # A touching start would form a 12-hour block. 14 is the earliest legal hour.
        self.assertEqual(closer_starts(rows, [], [0, 30], 100)[0], [0, 14])
        for limit in (0, -1, True, 2.5):
            with self.assertRaises(ValueError):
                closer_starts(rows, [], [0, 14], limit)

    def test_read_only_cli_and_refusal_of_paused_or_tampered_decisions(self):
        spec = json.loads(EXAMPLE.read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'review.db'
            result = review(spec, source)
            before = source.read_bytes()
            cmd = [sys.executable, '-m', 'open_roundtable', 'reduce-disruption', str(source), '--checks', '2']
            output = json.loads(subprocess.check_output(cmd))
            self.assertEqual(output['source_topic'], result['topic'])
            self.assertEqual(output['criteria_met'], result['criteria_met'])
            self.assertEqual(output['checks'], 2)
            self.assertEqual(output['search_status'], 'limit_reached')
            self.assertEqual(output['new_work_credits'], 0)
            self.assertEqual(output['schedule'], result['schedule'])
            self.assertEqual(before, source.read_bytes())
            self.assertEqual(verify(source), result)
            paused = root / 'paused.db'
            review(spec, paused, strategy='basic', review_nodes=1)
            with self.assertRaisesRegex(ValueError, 'completed'):
                draft(paused)
            with closing(sqlite3.connect(source)) as db, db:
                db.execute('UPDATE proposals SET body=?', ('{}',))
            with self.assertRaisesRegex(ValueError, 'proposal'):
                draft(source)

    def test_changed_schedule_has_no_approval_and_is_measured_against_both_inputs(self):
        spec = json.loads(EXAMPLE.read_bytes())
        selected = [spec['shifts'][0], dict(spec['shifts'][1], start=48, end=54)]
        decision = dict(topic='example', state='RESOLVED', status='optimal', criteria_met=[True, False],
                        schedule=selected, account={'work_credits': 1})
        result = build_draft(decision, spec, 1000)
        self.assertEqual(result['proposal_status'], 'draft')
        self.assertNotIn('votes', result)
        self.assertEqual(result['revisions'], [dict(id='late', old_start=48, old_end=54, new_start=22, new_end=28)])
        self.assertEqual(result['before']['total_start_displacement_hours'], 36)
        self.assertEqual(result['after']['total_start_displacement_hours'], 10)
        self.assertEqual(result['after']['max_start_displacement_hours'], 10)
        self.assertEqual(result['after']['changed_shifts'], 1)
        self.assertEqual(decision['schedule'][1]['start'], 48)
        with patch('examples.reduce_disruption.closer_starts', return_value=([8, 49], 1, True)):
            with self.assertRaisesRegex(ValueError, 'worsens'):
                build_draft(decision, spec, 1000)

    def test_paired_summary_replays_and_detects_csv_changes(self):
        grid = [(99, 'fixture', json.loads(EXAMPLE.read_bytes()))]
        with patch('examples.disruption_benchmark.cases', return_value=grid), tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'batch'
            result = run(output)
            self.assertEqual(result[200]['cases'], 1)
            self.assertEqual(result[10000]['source_credits'], 1)
            self.assertEqual(result, run(output, verify_only=True))
            with self.assertRaises(FileExistsError):
                run(output)
            path = output / 'metrics.csv'
            path.write_text(path.read_text(encoding='utf-8').replace('8 22', '8 23'), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'replay'):
                run(output, verify_only=True)
