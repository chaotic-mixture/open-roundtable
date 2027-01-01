"""Source work may be reused without duplicate votes, charges or silent ballot edits."""
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples import evidence_citations as ec
from examples.civic_audit import accounts
from open_roundtable.core import Kernel
from tests.test_evidence_compare import fixture, lookup


class ArithmeticSource(unittest.TestCase):
    def test_public_only_calculation_and_frozen_inputs(self):
        x, y, z = [ec.calculate(i) for i in ec.ISSUES]
        self.assertEqual([c['facts'] for c in (x, y, z)], ['FTF', 'TFT', 'TFF'])
        self.assertEqual([x['records'][k]['target_count'] for k in 'AB'], [1200,1440])
        self.assertEqual([y['records'][k]['target_count'] for k in 'BA'], [2600,2340])
        self.assertEqual([z['records'][k]['target_count'] for k in 'AB'], [1620,1620])
        item = ec.ISSUES[0]
        for modified in (replace(item, reports=(item.reports[0], 'private')),
                         replace(item, reports=item.reports[::-1]),
                         replace(item, claims=item.claims[::-1]),
                         replace(item, brief='unknown context')):
            with self.assertRaisesRegex(ValueError, 'registered public'):
                ec.calculate(modified)
        with self.assertRaisesRegex(ValueError, 'registered format'):
            ec.decode('3.8 units, 99% persons', '{} units, {}% persons')

    def test_repeated_citation_never_transfers_membership_or_debits(self):
        rows = fixture()
        for i in (3,4,5):
            lookup(rows, 'pooled', i)['answer']['vote'] = 'B'
        lookup(rows, 'pooled', 2)['answer']['facts'] = 'TTU'
        frozen = deepcopy(rows)
        with (closing(Kernel(':memory:')) as k,
              patch.object(ec, 'calculate', wraps=ec.calculate) as calculator):
            out = ec.build(rows, k)
            self.assertEqual(out['expert_credits'], 3)
            self.assertEqual(out['references'], 12)
            self.assertEqual(out['avoided_duplicate_posts'], 9)
            self.assertEqual(out['replay_ledger_credits'], 75)
            self.assertEqual(out['new_model_calls'], 0)
            self.assertEqual((out['wrong'], out['unknown']), (1, 1))
            self.assertEqual(out['trials'][0]['decision'], 'tie')
            self.assertEqual(calculator.call_count, 3)
            topics = accounts(k.db, include_citations=True)
            self.assertEqual(len(topics), 15)
            for name, info in topics.items():
                if name.startswith('Replay'):
                    self.assertEqual(len(info['citations']), 1)
                    self.assertEqual({m['id'] for m in info['members']}, set(ec.SEATS))
                    self.assertNotIn(ec.EXPERT, [v['member'] for v in info['votes']])
            with self.assertRaisesRegex(ValueError, 'unexpected ledger'):
                accounts(k.db)
        self.assertEqual(rows, frozen)

    def test_attach_twice_and_reject_wrong_issue(self):
        with closing(Kernel(':memory:')) as k:
            cache = {}
            source = ec.publish(k, ec.ISSUES[0], cache)
            self.assertEqual(source, ec.publish(k, ec.ISSUES[0], cache))
            topic = k.create('target', credits=6)
            with self.assertRaisesRegex(ValueError, 'different input'):
                ec.attach(k, topic, source, ec.ISSUES[1])
            self.assertEqual(len(k.get(topic)['citations']), 0)
            for _ in range(2):
                ec.attach(k, topic, source, ec.ISSUES[0])
            self.assertEqual(len(k.get(topic)['citations']), 1)
            self.assertEqual(k.get(topic)['credits'], 6)
            self.assertEqual(k.get(topic)['members'], [])

    def test_missing_answer_cannot_be_filled_by_an_expert(self):
        rows = fixture()
        for i in range(3):
            r = lookup(rows, 'pooled', i)
            for field in ('input', 'output', 'total', 'answer'):
                del r[field]
            r['status'] = 'transport_error'
        out = ec.run(rows)
        self.assertEqual(out['replayed_credits'], 69)
        self.assertEqual(out['missing'], 3)
        self.assertEqual(out['trials'][0]['decision'], 'incomplete')

    def test_changed_post_or_scope_is_rejected_before_linking(self):
        with closing(Kernel(':memory:')) as k:
            issue = ec.ISSUES[0]
            source = ec.publish(k, issue, {})
            topic = k.create('target', credits=6)
            value = json.loads(k.get(source)['proposals'][0]['body'])
            value['version'] = 'different-version'
            changed = json.dumps(value)
            with k.db:
                k.db.execute('UPDATE proposals SET body=? WHERE topic=?', (changed, source))
            with self.assertRaisesRegex(ValueError, 'post and proposal'):
                ec.attach(k, topic, source, issue)
            with k.db:
                k.db.execute('UPDATE messages SET body=? WHERE topic=?', (changed, source))
            with self.assertRaisesRegex(ValueError, 'different input'):
                ec.attach(k, topic, source, issue)
            self.assertEqual(k.get(topic)['citations'], [])

    def test_balanced_but_altered_replay_charges_are_rejected(self):
        rows = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'balanced-tamper.sqlite3'
            ec.run(rows, save=path)
            with closing(sqlite3.connect(path)) as db, db:
                topic, message = db.execute(
                    "SELECT t.id, m.id FROM topics t JOIN messages m ON m.topic=t.id "
                    "WHERE t.title LIKE 'Replay / %' ORDER BY t.title, m.id LIMIT 1").fetchone()

                def balance():
                    funds = db.execute('SELECT SUM(amount) FROM funding_entries WHERE topic=?',
                                       (topic,)).fetchone()[0]
                    spent = db.execute('SELECT SUM(cost) FROM messages WHERE topic=?',
                                       (topic,)).fetchone()[0]
                    left = db.execute('SELECT credits FROM topics WHERE id=?', (topic,)).fetchone()[0]
                    return funds - spent, left

                before = balance()
                self.assertEqual(before[0], before[1])
                db.execute("UPDATE funding_entries SET amount=amount+1 "
                           "WHERE topic=? AND kind='opening'", (topic,))
                db.execute('UPDATE messages SET cost=cost+1 WHERE id=?', (message,))
                self.assertEqual(balance(), before)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            # Arithmetic balance and SQLite integrity alone do not authenticate
            # the original recorded charge. The exact replay must still reject it.
            altered = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'ledger mismatch'):
                ec.run(rows, verify=path)
            self.assertEqual(path.read_bytes(), altered)

    def test_saved_ledger_read_only_comparison_detects_changes(self):
        rows = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for number, statement in enumerate((
                    "UPDATE proposals SET body='changed' WHERE topic IN "
                    "(SELECT source FROM citations)",
                    "DELETE FROM citations WHERE rowid=1",
                    "UPDATE votes SET agree=0 WHERE member!='public-arithmetic'")):
                path = root/f'fixture-{number}.sqlite3'
                initial = ec.run(rows, save=path)
                before = path.read_bytes()
                self.assertEqual(ec.run(rows, verify=path), initial)
                self.assertEqual(path.read_bytes(), before)
                with self.assertRaises(FileExistsError):
                    ec.run(rows, save=path)
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute(statement)
                with self.assertRaisesRegex(ValueError, 'ledger mismatch'):
                    ec.run(rows, verify=path)

    def test_swapped_sources_preserve_counts_but_fail_exact_replay(self):
        rows = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'swapped.sqlite3'
            initial = ec.run(rows, save=path)
            self.assertEqual(ec.run(rows, verify=path), initial)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('PRAGMA foreign_keys=ON')

                def links():
                    return dict(db.execute('SELECT topic, source FROM citations'))

                before = links()
                first, second = db.execute(
                    'SELECT MIN(topic), source, version FROM citations '
                    'GROUP BY source, version ORDER BY source LIMIT 2').fetchall()
                self.assertNotEqual(first[1], second[1])
                for target, donor in ((first, second), (second, first)):
                    db.execute('UPDATE citations SET source=?, version=? WHERE topic=?',
                               (donor[1], donor[2], target[0]))
                after = links()
                self.assertEqual(before.keys(), after.keys())
                self.assertCountEqual(before.values(), after.values())
                self.assertEqual(sum(before[t] != after[t] for t in before), 2)
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

            altered = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'ledger mismatch'):
                ec.run(rows, verify=path)
            self.assertEqual(path.read_bytes(), altered)
