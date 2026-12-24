"""Reconcile independent deposits, retries and legacy roots."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest

from open_roundtable.accounting import budget_report
from open_roundtable.core import Kernel, MAX_CREDITS


class FundingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'funding.db'
        self.k = Kernel(self.path)
        self.addCleanup(self.k.close)

    def test_recorded_funding_detects_balance_change_and_unfunded_work(self):
        k = self.k
        root = k.create('test', 10)
        child = k.delegate(root, 'specialist', 'check', 4)
        k.top_up(root, 5)
        k.top_up(root, 5)
        funding = budget_report(k.db, root)['funding']
        self.assertEqual(funding, dict(source='entries', opening_credits=10, top_ups=2,
                                       top_up_credits=10, recorded_credits=20))
        self.assertEqual(budget_report(k.db, child)['funding']['source'], 'delegation')
        with k.db as db:
            db.execute('UPDATE topics SET credits=credits+1 WHERE id=?', (root,))
        with self.assertRaisesRegex(ValueError, 'funding'):
            budget_report(k.db, root)
        with k.db as db:
            db.execute('UPDATE topics SET credits=credits-1 WHERE id=?', (root,))
            db.execute("INSERT INTO funding_entries(topic,kind,amount) VALUES (?,'top_up',1)", (child,))
        with self.assertRaisesRegex(ValueError, 'funding'):
            budget_report(k.db, root)

    def test_replay_after_use_restart_and_resolution_cannot_mint_more(self):
        k = self.k
        root = k.create('recovery')
        k.join(root, 'voter', kind='human')
        k.start(root)
        self.assertTrue(k.top_up(root, 2, request_id='retry'))
        k.post(root, 'voter', 'done', cost=2)
        with closing(Kernel(self.path)) as other:
            self.assertFalse(other.top_up(root, 2, request_id='retry'))
            self.assertEqual(other.get(root)['state'], 'PAUSED')
            other.vote(root, 'voter', True)
        self.assertFalse(k.top_up(root, 2, request_id='retry'))
        with self.assertRaisesRegex(ValueError, 'amount'):
            k.top_up(root, 3, request_id='retry')
        with self.assertRaisesRegex(ValueError, 'closed'):
            k.top_up(root, 1, request_id='another')
        self.assertEqual(budget_report(k.db, root)['funding']['recorded_credits'], 2)
        other_root = k.create('another')
        self.assertTrue(k.top_up(other_root, 3, request_id='retry'))

    def test_concurrent_request_commits_once(self):
        root = self.k.create('concurrent', 4)
        barrier = Barrier(4)

        def apply(_):
            with closing(Kernel(self.path)) as other:
                barrier.wait(timeout=10)
                return other.top_up(root, 7, request_id='deposit')

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(apply, range(4))), [False, False, False, True])
        result = budget_report(self.k.db, root)
        self.assertEqual(result['available_credits'], 11)
        self.assertEqual(result['funding']['top_ups'], 1)

    def test_failed_deposit_does_not_consume_the_request_id(self):
        k = self.k
        root = k.create('max', MAX_CREDITS)
        with self.assertRaises(ValueError):
            k.top_up(root, 1, request_id='retry')
        k.join(root, 'speaker', kind='human')
        k.start(root)
        k.post(root, 'speaker', 'message', cost=1)
        self.assertTrue(k.top_up(root, 1, request_id='retry'))
        # Historic issuance can exceed a single SQLite balance.
        self.assertEqual(budget_report(k.db, root)['funding']['recorded_credits'], MAX_CREDITS + 1)
        for bad in [True, '', '   ', 42]:
            with self.assertRaises(ValueError):
                k.top_up(root, 1, request_id=bad)

    def test_legacy_opening_is_unknown_even_after_a_new_top_up(self):
        legacy = self.path.with_name('legacy.db')
        with closing(sqlite3.connect(legacy)) as db, db:
            db.execute('CREATE TABLE topics(id TEXT PRIMARY KEY,title TEXT,state TEXT,credits INTEGER,kind TEXT,priority TEXT)')
            db.execute("INSERT INTO topics VALUES ('old','question','DRAFT',3,'discussion','normal')")
        with closing(Kernel(legacy)) as k:
            k.top_up('old', 2, request_id='known')
            result = budget_report(k.db, 'old')
            self.assertEqual(result['accounted_credits'], 5)
            self.assertEqual(result['funding'], dict(source='reconstructed', opening_credits=None,
                                                     top_ups=1, top_up_credits=2, recorded_credits=None))

    def test_failed_funding_record_rolls_back_balance_and_resume(self):
        k = self.k
        topic = k.create('paused')
        k.join(topic, 'voter', kind='human')
        k.start(topic)
        with k.db as db:
            db.execute("""CREATE TEMP TRIGGER stop_funding BEFORE INSERT ON funding_entries
                          BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'simulated failure'):
            k.top_up(topic, 5, request_id='failed')
        self.assertEqual(k.get(topic)['state'], 'PAUSED')
        self.assertEqual(budget_report(k.db, topic)['available_credits'], 0)
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'simulated failure'):
            k.create('failed', 2)
        self.assertEqual(len(k.list_topics()), 1)

    def test_cli_reports_duplicate_and_checks_an_external_total(self):
        root = self.k.create('test', 5)
        base = [sys.executable, '-m', 'open_roundtable']
        increase = base + ['top-up', str(self.path), root, '3', '--request-id', 'topup-a']
        self.assertTrue(json.loads(subprocess.check_output(increase))['top_up_applied'])
        self.assertFalse(json.loads(subprocess.check_output(increase))['top_up_applied'])
        cmd = base + ['account', str(self.path), root, '--expected-credits']
        self.assertEqual(json.loads(subprocess.check_output(cmd + ['8']))['available_credits'], 8)
        self.assertEqual(subprocess.run(cmd + ['11'], capture_output=True).returncode, 2)
