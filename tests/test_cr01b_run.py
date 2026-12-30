"""A synthetic provider drives the full journal and replay with no API access."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.cr01b_run import run, verify
from examples.cr01b_transport import Stop
from examples.cr01b_report import read_rows, summary, shadows, word_check
from examples.cr01b_usage import usage
from examples.cr01_vectors import digest
from examples.discussion_experiment import _csv


class Stub:
    def __init__(self,errors=None):
        self.questions = []
        self.errors = errors or {}

    def ready(self,request):
        pass

    def __call__(self,request):
        self.questions.append(request)
        error = self.errors.get(len(self.questions))
        if error:
            raise error
        return dict(opinion=dict(rank=[1],use=1),prompt=78,generated=12,stop='stop',cached=0)


class RunTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.db = self.root/'pilot'/'journal.sqlite3'
        self.engine = dict(mode='test-only')

    def pilot(self,stub,**opts):
        return run(self.root,True,'bigmodel',self.engine,stub,**opts)

    def test_live_replay_and_export_checks_do_not_need_credentials(self):
        stub = Stub()
        with self.assertRaises(ValueError):
            run(self.root,False,'bigmodel',self.engine,stub)
        self.assertEqual(stub.questions,[])
        pilot = self.pilot(stub)
        self.assertEqual(len(pilot),5)
        with self.assertRaisesRegex(ValueError,'exact route'):
            run(self.root,False,'local',self.engine,stub)
        rows = run(self.root,False,'bigmodel',self.engine,stub)
        self.assertEqual(len(rows),216)
        self.assertEqual(len(stub.questions),5+sum(r['chats'] for r in rows))
        with patch('examples.cr01b_transport._read',side_effect=AssertionError('credential accessed')):
            self.assertEqual(verify(self.root/'main',False)[1],rows)
            self.assertEqual(read_rows(self.root/'main'/'metrics.csv'),rows)
            self.assertEqual(read_rows(self.root/'pilot'/'metrics.csv',pilot=True),pilot)
        s = summary(rows)['all']
        self.assertEqual(s['measures']['contract']['solved'],36)
        self.assertEqual(s['measures']['contract']['refusal'],36)
        self.assertEqual(s['measures']['contract']['chats'],0)
        counter = usage(self.root,False)
        self.assertEqual(counter['closed_credits'],sum(r['credits'] for r in rows))
        self.assertEqual(counter['returned'],len(stub.questions)-5)
        self.assertEqual(counter['unclosed_receipts'],0)
        self.assertEqual(counter['missing_usage'],0)
        self.assertIsNone(counter['account_statement_cny'])
        r = summary(rows,diagnostic=True)['all']
        self.assertEqual(r['paired']['combined_replay']['matches'],72)
        self.assertEqual(len(list(shadows(rows))),216)
        self.assertEqual(r['measures']['combined_replay']['score'],s['measures']['selective']['score'])
        self.assertNotIn('online_seconds',r['measures']['combined_replay'])
        words = word_check(rows)
        self.assertEqual(words['totals']['solved'],32)
        self.assertEqual(words['totals']['wrong'],4)
        self.assertEqual(words['totals']['refusal'],36)
        self.assertEqual({c['condition'] for c in words['changed']},{'counts'})
        self.assertEqual(words['totals']['credits'],s['measures']['contract']['credits']+72)
        public = self.root/'main'/'metrics.csv'
        for modified in (rows[:-1],[rows[1],*rows[1:]],
                         [dict(rows[0],credits=0),*rows[1:]],
                         [dict(rows[0],score=1-rows[0]['score']),*rows[1:]],
                         [dict(rows[0],model='changed'),*rows[1:]],
                         [dict(rows[0],parent_seconds=float('nan')),*rows[1:]]):
            public.write_bytes(_csv(modified))
            with self.assertRaises(ValueError):
                read_rows(public)

    def test_changing_a_receipt_or_ledger_is_detected(self):
        self.pilot(Stub())
        with closing(sqlite3.connect(self.db)) as db:
            sql, = db.execute('SELECT ledger FROM trials WHERE rowid=1').fetchone()
            with db:
                db.execute("UPDATE trials SET ledger='{}' WHERE rowid=1")
            with self.assertRaisesRegex(ValueError,'ledger'):
                verify(self.root/'pilot',True)
            with db:
                db.execute('UPDATE trials SET ledger=? WHERE rowid=1',(sql,))
                db.execute('UPDATE attempts SET seconds=seconds+1 WHERE rowid=1')
            with self.assertRaisesRegex(ValueError,'duration'):
                verify(self.root/'pilot',True)

    def test_unknown_dispatch_does_not_leak_or_allow_recovery(self):
        fixture = Stub({1:OSError('sensitive transport text')})
        with self.assertRaisesRegex(Stop,'unknown_dispatch'):
            self.pilot(fixture)
        self.assertNotIn(b'sensitive transport text',self.db.read_bytes())
        for action in (False,True):
            with self.assertRaisesRegex(Stop,'unresolved_dispatch'):
                self.pilot(fixture,resume=True,recover=action)
        self.assertEqual(len(fixture.questions),1)
        self.assertEqual(usage(self.root,True)['status'],{'unresolved':1})

    def test_power_loss_inference_is_unknown_and_partial_ledgers_are_still_checked(self):
        fixture = Stub({2:OSError('interrupted')})
        with self.assertRaises(Stop):
            self.pilot(fixture)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE attempts SET status='reserved',seconds=NULL WHERE status!='returned'")
        record = usage(self.root,True)
        self.assertEqual((record['returned'],record['reservations_without_outcome']),(1,1))
        self.assertEqual((record['http_rejections'],record['missing_usage']),(0,1))
        self.assertIsNone(record['unreturned_seconds'])
        self.assertIsNone(record['first_to_last_seconds'])
        with self.assertRaisesRegex(Stop,'unresolved'):
            self.pilot(fixture,resume=True,recover=True)
        self.assertEqual(len(fixture.questions),2)
        with closing(sqlite3.connect(self.db)) as db, db:
            key,raw,ledger,_ = db.execute('SELECT * FROM trials').fetchone()
            raw = json.dumps(dict(json.loads(raw),credits=0))
            db.execute('UPDATE trials SET metrics=?,checksum=?',(raw,digest([key,raw,ledger])))
        with self.assertRaisesRegex(ValueError,'partial batch'):
            usage(self.root,True)

    def test_clean_pause_between_parent_and_child_never_repeats_the_first_call(self):
        class Paused(Stub):
            parked = False
            def ready(self,request):
                if not self.parked and len(self.questions)==1:
                    self.parked = True
                    raise ValueError('pause before child')
        self.pilot(Stub())
        fixture = Paused()
        with self.assertRaisesRegex(ValueError,'pause before child'):
            run(self.root,False,'bigmodel',self.engine,fixture)
        before = usage(self.root,False)
        self.assertEqual((before['returned'],before['unclosed_receipts'],before['closed_trials']),(1,1,0))
        rows = run(self.root,False,'bigmodel',self.engine,fixture,resume=True)
        self.assertEqual((rows[0]['chats'],rows[0]['delegated']),(2,1))
        self.assertEqual(len(fixture.questions),sum(r['chats'] for r in rows))
        self.assertNotEqual(fixture.questions[0],fixture.questions[1])

    def test_only_rate_or_load_refusals_allow_a_single_explicit_cooled_replacement(self):
        fixture = Stub({2:Stop('http_429_1305')})
        with self.assertRaisesRegex(Stop,'1305'):
            self.pilot(fixture)
        with self.assertRaisesRegex(Stop,'paused'):
            self.pilot(fixture,resume=True,recover=True)
        with patch('examples.cr01b_run.stamp',return_value='2099-01-01T00:05:01.000+00:00'), \
                patch('examples.cr01b_run._age',return_value=301):
            with self.assertRaisesRegex(Stop,'paused'):
                self.pilot(fixture,resume=True)
            rows = self.pilot(fixture,resume=True,recover=True)
        self.assertEqual((len(fixture.questions),len(rows)),(6,5))
        self.assertEqual(fixture.questions[1],fixture.questions[2])
        self.assertEqual(verify(self.root/'pilot',True)[1],rows)
        self.assertEqual(self.pilot(fixture,resume=True),rows)
        self.assertEqual(len(fixture.questions),6)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM attempts WHERE status!='returned'").fetchone()[0],1)

    def test_legacy_pilot_preserves_both_rejections_and_rechecks_three_questions_first(self):
        fixture = Stub({2:Stop('http_429'),3:Stop('http_429_1305')})
        with self.assertRaises(Stop):
            self.pilot(fixture)
        with patch('examples.cr01b_run._age',return_value=400), \
                patch('examples.cr01b_run.stamp',return_value='2097-04-01T00:00:00.000+00:00'):
            with self.assertRaisesRegex(Stop,'1305'):
                self.pilot(fixture,resume=True,recover=True)
        stamps = [f'2097-04-01T00:10:{i:02d}.000+00:00' for i in range(12)]
        with patch('examples.cr01b_run._age',return_value=400),patch('examples.cr01b_run.stamp',side_effect=stamps):
            rows = self.pilot(fixture,resume=True,recover=True)
        self.assertEqual(verify(self.root/'pilot',True)[1],rows)
        self.assertEqual(len(fixture.questions),7)
        self.assertEqual(fixture.questions[1],fixture.questions[-1])
        self.assertEqual(fixture.questions[2],fixture.questions[3])
        snapshot = usage(self.root,True)
        self.assertEqual((snapshot['inference_attempts'],snapshot['returned'],snapshot['missing_usage']),(7,5,2))
        self.assertEqual(snapshot['status'],{'http_429':1,'http_429_1305':1,'returned':5})

    def test_quota_or_unknown_status_never_retries(self):
        fixture = Stub({1:Stop('http_429_denied')})
        with self.assertRaisesRegex(Stop,'denied'):
            self.pilot(fixture)
        with patch('examples.cr01b_run._age',return_value=900):
            with self.assertRaisesRegex(Stop,'unresolved'):
                self.pilot(fixture,resume=True,recover=True)
        self.assertEqual(len(fixture.questions),1)
