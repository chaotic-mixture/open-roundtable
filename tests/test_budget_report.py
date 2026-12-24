"""Read work and settlements at different points in a delegation tree."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from open_roundtable.accounting import budget_report
from open_roundtable.core import Kernel


class BudgetReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'panel.sqlite3'
        self.kernel = Kernel(self.path)
        self.addCleanup(self.kernel.close)
        k = self.kernel
        self.root = k.create('root', 10)
        self.child = k.delegate(self.root, 'panel', 'subtask', 6)
        self.leaf = k.delegate(self.child, 'specialist', 'find a witness', 4)
        for topic in (self.root, self.child, self.leaf):
            k.join(topic, 'expert', kind='expert')
            k.start(topic)
            k.post(topic, 'expert', 'work', cost=2 if topic == self.leaf else 1)

    def resolve(self, topic):
        k = self.kernel
        version = k.propose(topic, 'report', previous_version=0)
        for member in k.get(topic)['members']:
            k.vote(topic, member['id'], True, version=version)
        k.settle(topic)

    def test_nested_work_counted_once_even_before_delivery(self):
        k = self.kernel
        for step, posted, reserved, pending, available in [
            (None, 1, 6, 3, 3), (self.leaf, 1, 6, 3, 3), (self.child, 4, 0, 0, 6)
        ]:
            if step:
                self.resolve(step)
            report = budget_report(k.db, self.root)
            self.assertEqual(report['work_credits'], 4)
            self.assertEqual(report['work_messages'], 3)
            self.assertEqual(report['accounted_credits'], 10)
            self.assertEqual(report['posted_credits'], posted)
            self.assertEqual(report['reserved_credits'], reserved)
            self.assertEqual(report['unsettled_work_credits'], pending)
            self.assertEqual(report['available_credits'], available)
            self.assertEqual(report['delegated_available_credits'], 6 - available)
        k.top_up(self.root, 5)
        self.assertEqual(budget_report(k.db, self.root)['accounted_credits'], 15)
        leaf = budget_report(k.db, self.leaf)
        self.assertEqual((leaf['accounted_credits'], leaf['refunded_credits']), (4, 2))

    def test_inconsistent_subtree_or_delivery_fails(self):
        db = self.kernel.db
        with db:
            db.execute('UPDATE topics SET credits=3 WHERE id=?', (self.leaf,))
        with self.assertRaisesRegex(ValueError, 'budget'):
            budget_report(db, self.root)
        with db:
            db.execute('UPDATE topics SET credits=2 WHERE id=?', (self.leaf,))
        self.resolve(self.leaf)
        with db:
            db.execute("UPDATE messages SET body='different' WHERE member='specialist'")
        with self.assertRaisesRegex(ValueError, 'settlement'):
            budget_report(db, self.root)

    def test_duplicate_or_unrelated_delivery_is_not_a_second_charge(self):
        self.resolve(self.leaf)
        db = self.kernel.db
        with db:
            db.execute("""INSERT INTO messages(topic,member,body,cost)
                          SELECT topic,member,body,cost FROM messages WHERE member='specialist'""")
        with self.assertRaisesRegex(ValueError, 'settlement'):
            budget_report(db, self.root)
        independent = self.kernel.create('other', 8)
        self.assertEqual(budget_report(db, independent)['accounted_credits'], 8)

    def test_zero_cost_delivery_refunds_in_full(self):
        k = self.kernel
        root = k.create('read-only opinion', 4)
        child = k.delegate(root, 'panel', 'vote', 4)
        k.join(child, 'member', kind='human')
        k.start(root)
        k.start(child)
        version = k.propose(child, 'no message charge', previous_version=0)
        k.vote(child, 'member', True, version=version)
        k.settle(child)
        self.assertEqual(budget_report(k.db, child)['refunded_credits'], 4)
        self.assertEqual(budget_report(k.db, root)['work_messages'], 0)
        self.assertEqual(budget_report(k.db, root)['available_credits'], 4)

    def test_changed_delegated_seat_is_not_valid_evidence(self):
        with self.kernel.db as db:
            db.execute("UPDATE members SET source='elsewhere' WHERE topic=? AND id='panel'", (self.root,))
        with self.assertRaisesRegex(ValueError, 'seat'):
            budget_report(self.kernel.db, self.root)

    def test_cli_reads_without_modifying_ledger(self):
        before = self.path.read_bytes()
        cmd = [sys.executable, '-m', 'open_roundtable', 'account', str(self.path)]
        result = json.loads(subprocess.check_output(cmd + [self.root]))
        self.assertEqual(result['work_credits'], 4)
        self.assertEqual(subprocess.run(cmd + ['missing'], capture_output=True).returncode, 2)
        self.assertEqual(self.path.read_bytes(), before)

    def test_legacy_ledger_without_delegations(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript("""
                CREATE TABLE topics (id TEXT, credits INTEGER);
                CREATE TABLE messages (topic TEXT, member TEXT, cost INTEGER, body TEXT);
                INSERT INTO topics VALUES ('old', 3);
                INSERT INTO messages VALUES ('old','expert',1,'done');
            """)
            report = budget_report(db, 'old')
            self.assertEqual((report['work_credits'], report['accounted_credits']), (1, 4))
