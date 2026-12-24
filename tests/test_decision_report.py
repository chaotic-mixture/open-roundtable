"""Explain only current, recorded votes on explicit proposals."""
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from open_roundtable.core import Kernel
from open_roundtable.decisions import decision_report


class DecisionReportTests(unittest.TestCase):
    def setUp(self):
        self.k = Kernel(':memory:')
        self.addCleanup(self.k.close)

    def nested(self):
        k = self.k
        root = k.create('parent', 3)
        child = k.delegate(root, 'panel', 'child', 2)
        k.join(root, 'C', kind='expert')
        for seat in 'AB':
            k.join(child, seat, kind='expert')
        for topic in [root, child]:
            k.start(topic)
            k.propose(topic, 'motion', previous_version=0)
        return root, child

    def test_flat_yes_does_not_imply_a_parent_majority(self):
        k = self.k
        root, child = self.nested()
        k.vote(child, 'A', True, version=1)
        waiting = decision_report(k.db, root)
        self.assertEqual(waiting['root']['status'], 'awaiting_settlement')
        self.assertEqual(waiting['descendants'][0]['delivery'], 'waiting_for_decision')
        self.assertEqual(waiting['leaf_ballots']['uncast'], 2)
        k.vote(child, 'B', True, version=1)
        ready = decision_report(k.db, root)
        self.assertEqual(ready['root']['status'], 'awaiting_settlement')
        self.assertEqual(ready['descendants'][0]['delivery'], 'ready_to_settle')
        k.settle(child)
        self.assertEqual(decision_report(k.db, child)['root']['delivery'], 'settled')
        k.vote(root, 'C', False, version=1)
        k.vote(root, 'panel', True, version=1)
        report = decision_report(k.db, root)
        self.assertEqual(report['root']['status'], 'insufficient_support')
        self.assertEqual(report['root']['additional_yes_needed'], 1)
        self.assertEqual(report['root']['yes'], 1)
        self.assertEqual(report['leaf_ballots']['seats'], 3)
        self.assertEqual(report['leaf_ballots']['yes'], 2)
        self.assertEqual(report['leaf_ballots']['support'], 'majority')

    def test_replacement_preserves_only_the_new_vote_and_withholds_different_text(self):
        k = self.k
        root, child = self.nested()
        for seat in 'AB':
            k.vote(child, seat, True, version=1)
        k.settle(child)
        k.vote(root, 'C', False, version=1)
        k.propose(root, 'motion ', previous_version=1)
        k.vote(root, 'C', True, version=2)
        k.vote(root, 'panel', True, version=2)
        report = decision_report(k.db, root)
        self.assertEqual(report['root']['status'], 'accepted')
        self.assertEqual(report['root']['version'], 2)
        self.assertEqual(report['root']['no'], 0)
        self.assertIsNone(report['leaf_ballots'])
        self.assertEqual(report['comparison_issues'], [dict(topic=child, reason='different_proposal')])

    def test_voting_with_no_balance_and_unused_seats(self):
        k = self.k
        topic = k.create('readiness')
        self.assertEqual(decision_report(k.db, topic)['root']['status'], 'draft')
        for member in 'ABC':
            k.join(topic, member, kind='human')
        k.start(topic)
        k.propose(topic, 'motion', previous_version=0)
        k.vote(topic, 'A', True, version=1)
        current = decision_report(k.db, topic)
        self.assertEqual(current['root']['state'], 'PAUSED')
        self.assertEqual(current['root']['status'], 'awaiting_votes')
        self.assertEqual(current['leaf_ballots']['support'], 'undecided')
        k.vote(topic, 'B', True, version=1)
        closed = decision_report(k.db, topic)
        self.assertEqual(closed['root']['uncast'], 1)
        self.assertEqual(closed['root']['no'], 0)
        self.assertEqual(closed['root']['additional_yes_needed'], 0)
        self.assertEqual(closed['leaf_ballots']['support'], 'majority')
        with k.db as db:
            db.execute('INSERT INTO votes VALUES (?,?,1)', (topic, 'C'))
        with self.assertRaisesRegex(ValueError, 'majority'):
            decision_report(k.db, topic)

    def test_unlinked_panels_and_implicit_proposals_do_not_supply_leaf_evidence(self):
        k = self.k
        topic = k.create('unspecified', 1)
        k.join(topic, 'external', kind='roundtable', source='outside')
        k.start(topic)
        k.vote(topic, 'external', True)
        result = decision_report(k.db, topic)
        self.assertEqual(result['root']['status'], 'accepted')
        self.assertIsNone(result['leaf_ballots'])
        self.assertEqual({i['reason'] for i in result['comparison_issues']}, {'missing_proposal', 'unlinked_panel'})

    def test_invalid_approval_or_premature_parent_ballot_fails(self):
        k = self.k
        root, child = self.nested()
        with k.db as db:
            db.execute('INSERT INTO votes VALUES (?,?,1)', (root, 'C'))
        with self.assertRaisesRegex(ValueError, 'settlement'):
            decision_report(k.db, root)
        with k.db as db:
            db.execute('DELETE FROM votes')
            db.execute("UPDATE topics SET state='RESOLVED' WHERE id=?", (child,))
        with self.assertRaisesRegex(ValueError, 'majority'):
            decision_report(k.db, root)

    def test_read_only_cli_excludes_message_and_proposal_text(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'saved.db'
            with closing(Kernel(path)) as k:
                topic = k.create('hidden-title', 1)
                k.join(topic, 'hidden-member', kind='expert')
                k.start(topic)
                k.post(topic, 'hidden-member', 'hidden-report')
                k.propose(topic, 'hidden-proposal', previous_version=0)
                k.vote(topic, 'hidden-member', True, version=1)
                expected = decision_report(k.db, topic)
            before = path.read_bytes()
            cmd = [sys.executable, '-m', 'open_roundtable', 'explain-vote', str(path), topic]
            raw = subprocess.check_output(cmd)
            self.assertNotIn(b'hidden-', raw)
            self.assertEqual(json.loads(raw), expected)
            self.assertEqual(path.read_bytes(), before)
