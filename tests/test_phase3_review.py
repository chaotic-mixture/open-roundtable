"""v0.0.10 release replay. Use only the public files and temporary ledgers."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from examples import evidence_route as evidence, phase3_review as review
from examples import revote_report as votes, yi_report as yi


class ReleaseReview(TestCase):
    def test_local_release_keeps_duration_and_discards_precise_start(self):
        original = yi.l.read()
        example = dict(original[0], started_utc='2027-01-01T09:09:59.999+00:00')
        published = yi.public_times([example])
        self.assertEqual(published, [dict(example, started_utc='2027-01-01T09:09+00:00')])
        self.assertIn('59.999', example['started_utc'])
        for field in ['invalid', '2027-01-01T09:09:25', '2027-01-01T09:09:25+08:00']:
            with self.assertRaises(ValueError):
                yi.public_times([dict(example, started_utc=field)])
        for rows in (original, yi.l.read(yi.h.QUESTIONS)):
            self.assertEqual(yi.public_times(rows), rows)

    def test_gate_source_and_ballot_must_belong_to_the_same_trial(self):
        panels, _ = votes.read_public(votes.HERE, votes.run.read_registration())
        gates = list(votes.gate_rows(panels))
        replay = evidence.replay()
        linked = review.join_first(gates[::-1], replay)
        self.assertEqual(linked, dict(polls=24, triggers=4, informed_errors_in_settled=11,
                                      informed_errors_in_ties=0, split_guesses=13))
        for field in ('source', 'first_sha256', 'A', 'B', 'selective', 'valid'):
            wrong = deepcopy(gates)
            wrong[0][field] = 'changed'
            with self.assertRaises(ValueError):
                review.join_first(wrong, replay)
        for data in (gates[:-1], gates[:-1]+[gates[0]]):
            with self.assertRaises(ValueError):
                review.join_first(data, replay)

    def test_replay_database_verifier_rejects_alterations_even_when_totals_match(self):
        edits = [
            "UPDATE evidence_advice SET body='{}' WHERE rowid=1",
            "UPDATE messages SET body='{}' WHERE id=(SELECT max(id) FROM messages)",
            "UPDATE votes SET agree=1-agree WHERE rowid=1",
            "UPDATE topics SET credits=credits+1 WHERE rowid=1",
            "UPDATE citations SET source=(SELECT source FROM citations ORDER BY rowid DESC LIMIT 1) WHERE rowid=1",
        ]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            fresh = root/'original.sqlite3'
            with self.assertRaises(sqlite3.Error):
                review.verify_ledger(fresh)
            self.assertFalse(fresh.exists())
            evidence.replay(fresh)
            before = fresh.read_bytes()
            self.assertEqual(review.verify_ledger(fresh)['replay_credits'], 147)
            self.assertEqual(before, fresh.read_bytes())
            for i, sql in enumerate(edits):
                changed = root/f'copy{i}.sqlite3'
                changed.write_bytes(before)
                with closing(sqlite3.connect(changed)) as db, db:
                    self.assertEqual(db.execute(sql).rowcount, 1)
                with self.subTest(edit=i), self.assertRaises(ValueError):
                    review.verify_ledger(changed)

    def test_release_replay_is_offline_bilingual_and_does_not_sum_overlapping_work(self):
        with (TemporaryDirectory() as tmp, patch('socket.socket.connect', side_effect=AssertionError),
              patch.object(yi.l, 'run', side_effect=AssertionError), patch.object(yi.q, 'run', side_effect=AssertionError)):
            dest = Path(tmp)/'public'
            result = review.replay(dest)
            self.assertEqual(result, json.loads((dest/'summary.json').read_text(encoding='utf8')))
            self.assertEqual(result['six_seats']['physical']['calls'], 312)
            self.assertEqual(result['six_seats']['ledger_credits'], 313)
            self.assertEqual(result['six_seats']['physical']['missing_usage'], 2)
            self.assertEqual(result['first_vote_replay']['new_model_calls'], 0)
            self.assertEqual(result['first_vote_replay']['replay_credits'], 147)
            self.assertEqual(result['yi']['usage']['all']['slots'], 672)
            self.assertEqual(result['yi']['posthoc']['148']['correct'], 2592)
            self.assertEqual(result['yi']['posthoc']['152']['justified'], 864)
            self.assertEqual(result['priority_check'], 'ineligible')
            for suffix in ('', '.zh'):
                text = (dest/('summary'+suffix+'.md')).read_text(encoding='utf8')
                for name in ('revote/index'+suffix+'.html', 'yi/index'+suffix+'.html'):
                    self.assertIn(name, text)
                    self.assertTrue((dest/name).is_file())
                for value in ('219,265', '150,917', '313', '147', '2,592'):
                    self.assertIn(value, text)
            with ZipFile(dest/'revote.zip') as archive:
                self.assertIn('phase3-revote/verify.py', archive.namelist())
                self.assertFalse(any(s.endswith('.sqlite3') for s in archive.namelist()))
            path = dest/'yi/replay.sqlite3'
            old = sha256(path.read_bytes()).digest()
            with self.assertRaises(FileExistsError):
                review.replay(dest)
            self.assertEqual(sha256(path.read_bytes()).digest(), old)
