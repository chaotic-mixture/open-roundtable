"""Advisory counts inform an identical motion without creating a seat or a vote."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest

from open_roundtable.core import Kernel
from open_roundtable.decisions import decision_report


def table(kernel, members, motion='private proposal'):
    topic = kernel.create('private title', len(members))
    for member in members:
        kernel.join(topic, member, kind='expert')
    kernel.start(topic)
    kernel.propose(topic, motion, previous_version=0)
    return topic


class BallotAdviceTests(unittest.TestCase):
    def setUp(self):
        self.k = Kernel(':memory:')
        self.addCleanup(self.k.close)
        self.source = table(self.k, ['person-a', 'person-b'])
        self.target = table(self.k, ['person-c'])

    def observe(self):
        return self.k.observe(self.target, self.source, target_version=1, source_version=1)

    def test_dissent_and_retries_leave_budgets_and_decision_rights_alone(self):
        k = self.k
        k.vote(self.source, 'person-a', False, version=1)
        k.vote(self.source, 'person-b', True, version=1)
        before = decision_report(k.db, self.target)
        first = self.observe()
        self.assertEqual(first, self.observe())
        after = decision_report(k.db, self.target)
        self.assertEqual(before['account'], after['account'])
        self.assertEqual(before['root'], after['root'])
        self.assertEqual(after['advice'], [first])
        self.assertEqual((first['yes'], first['no'], first['uncast']), (1, 1, 0))
        self.assertFalse(first['approved'])
        self.assertNotIn('private', json.dumps(first))
        self.assertNotIn('person-', json.dumps(first))
        self.assertEqual(after['leaf_ballots']['seats'], 1)
        self.assertEqual(after['leaf_ballots']['yes'], 0)
        k.vote(self.target, 'person-c', True, version=1)
        self.assertEqual(k.get(self.target)['state'], 'RESOLVED')
        self.assertNotEqual(k.get(self.source)['state'], 'RESOLVED')

    def test_an_observation_does_not_evolve_with_its_source(self):
        k = self.k
        k.vote(self.source, 'person-a', True, version=1)
        first = self.observe()
        self.assertEqual(first['uncast'], 1)
        k.vote(self.source, 'person-b', True, version=1)
        second = self.observe()
        self.assertTrue(second['approved'])
        entries = decision_report(k.db, self.target)['advice']
        self.assertEqual([r['matches_current_ballot'] for r in entries], [False, True])
        self.assertEqual([r['yes'] for r in entries], [1, 2])
        k.propose(self.target, 'next version', previous_version=1)
        revised = decision_report(k.db, self.target)
        self.assertEqual(revised['advice'], [])
        self.assertEqual(revised['prior_advice'], entries)
        self.assertEqual(k.db.execute('SELECT COUNT(*) FROM ballot_advice').fetchone()[0], 2)
        with self.assertRaisesRegex(ValueError, 'version'):
            self.observe()

    def test_requires_same_explicit_text_current_versions_and_actual_votes(self):
        k = self.k
        with self.assertRaisesRegex(ValueError, 'ballot'):
            self.observe()
        k.vote(self.source, 'person-a', False, version=1)
        with self.assertRaisesRegex(ValueError, 'separate'):
            k.observe(self.source, self.source, target_version=1, source_version=1)
        with self.assertRaisesRegex(ValueError, 'identical'):
            k.observe(table(k, ['seat'], 'private proposal '), self.source, target_version=1, source_version=1)
        self.observe()
        k.propose(self.source, 'private proposal', previous_version=1)
        self.assertFalse(decision_report(k.db, self.target)['advice'][0]['matches_current_ballot'])
        for version in [0, True, 1, 1.5]:
            with self.assertRaisesRegex(ValueError, 'version'):
                k.observe(self.target, self.source, target_version=1, source_version=version)
        k.vote(self.source, 'person-b', False, version=2)
        k.vote(self.target, 'person-c', True, version=1)
        with self.assertRaisesRegex(ValueError, 'closed'):
            k.observe(self.target, self.source, target_version=1, source_version=2)

    def test_observation_cannot_override_an_unsettled_delegation(self):
        k = self.k
        parent = k.create('parent', 2)
        child = k.delegate(parent, 'panel', 'child', 2)
        k.join(child, 'expert', kind='expert')
        for topic in (parent, child):
            k.start(topic)
            k.propose(topic, 'private proposal', previous_version=0)
        k.vote(child, 'expert', False, version=1)
        k.observe(parent, child, target_version=1, source_version=1)
        self.assertEqual(decision_report(k.db, parent)['root']['status'], 'awaiting_settlement')
        with self.assertRaisesRegex(ValueError, 'settle'):
            k.vote(parent, 'panel', True, version=1)

    def test_impossible_support_cannot_be_attributed_to_a_past_ballot(self):
        k = self.k
        k.vote(self.source, 'person-a', False, version=1)
        self.observe()
        k.propose(self.source, 'new motion', previous_version=1)
        with k.db as db:
            db.execute('UPDATE ballot_advice SET yes=1,no=0')
        with self.assertRaisesRegex(ValueError, 'snapshot'):
            decision_report(k.db, self.target)

    def test_cli_persists_snapshot_without_copying_message_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'advice.db'
            with closing(Kernel(path)) as k:
                source = table(k, ['one', 'two'])
                target = table(k, ['other'])
                k.post(source, 'one', 'private message')
                k.vote(source, 'one', False, version=1)
            cli = [sys.executable, '-m', 'open_roundtable']
            args = ['observe-vote', str(path), target, source, '--target-version', '1', '--source-version', '1']
            note = subprocess.check_output(cli + args)
            self.assertNotIn(b'private', note)
            self.assertEqual(note, subprocess.check_output(cli + args))
            report = json.loads(subprocess.check_output(cli + ['explain-vote', str(path), target]))
            self.assertEqual(report['advice'], [json.loads(note)])

    def test_concurrent_observers_preserve_only_one_unchanged_tally(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'advice.db'
            with closing(Kernel(path)) as k:
                source = table(k, ['one', 'two'])
                target = table(k, ['other'])
                k.vote(source, 'one', False, version=1)
            barrier = Barrier(2)

            def read_once(_):
                with closing(Kernel(path)) as k:
                    barrier.wait(timeout=10)
                    return k.observe(target, source, target_version=1, source_version=1)

            with ThreadPoolExecutor(2) as pool:
                first, second = pool.map(read_once, range(2))
            self.assertEqual(first, second)
            with closing(Kernel(path)) as k:
                self.assertEqual(decision_report(k.db, target)['advice'], [first])
