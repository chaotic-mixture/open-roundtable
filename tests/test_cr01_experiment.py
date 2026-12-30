"""Run every CR-01 route on isolated fixtures and replay without inference."""
import json
from contextlib import nullcontext
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from examples.cr01_vectors import build, load_index
from examples.cr01_experiment import run, verify
from examples.cr01_report import read_rows, summary, comparisons, position_pairs
from examples.cr01_audit import check_rows, replay_cards
from examples.discussion_experiment import _csv


class Fake:
    def __init__(self):
        self.calls = []
        self.fail = False
        self.choice = dict(rank=[1],use=1)

    def __call__(self, path, req=None):
        if path=='/api/tags':
            return dict(models=[dict(name=m,digest=i*64) for m,i in [('chat','a'),('vectors','b')]])
        if path=='/api/show':
            embed = req['model']=='vectors'
            return dict(capabilities=['embedding'] if embed else ['completion','thinking'],
                        model_info={'general.architecture':'local','local.embedding_length':2,
                                    'local.context_length':16384})
        if path=='/api/version':
            return dict(version='fixture')
        if path=='/api/ps':
            return dict(models=[])
        self.calls.append(path)
        if self.fail:
            raise OSError('no receipt')
        if path=='/api/embed':
            return dict(model='vectors', embeddings=[[len(s),1] for s in req['input']],
                        prompt_eval_count=6*len(req['input']))
        if path!='/api/chat':
            raise AssertionError(path)
        return dict(model='chat',done=True,done_reason='stop',prompt_eval_count=200,
                    eval_count=13,prompt_eval_cached_count=4,
                    message=dict(content=json.dumps(self.choice),thinking='not journal material'))


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.index = self.root/'idx'
        self.batch = self.root/'test'
        self.fake = Fake()
        build(self.index,model='vectors',size=100,provider=self.fake)
        self.fake.calls.clear()

    def start(self):
        return run(self.batch,self.index,model='chat',sizes=(100,),orders=(0,),
                   pilot=True,provider=self.fake)

    def test_rotated_groups_caps_and_offline_ledger_replay(self):
        rows = self.start()
        self.assertEqual(len(rows),35)
        self.assertEqual(sum(r['chat_calls']+r['embed_calls'] for r in rows),len(self.fake.calls))
        for r in rows:
            self.assertLessEqual(r['credits'],7)
            self.assertEqual(r['credits'],sum(r[k] for k in ('lookups','embed_calls','chat_calls','components')))
            self.assertEqual(r['embed_calls'],int(r['route'] in ('semantic','relations')))
            self.assertEqual(r['lookups'],1+int(r['delegated'] and r['route']!='delegate'))
            self.assertEqual(r['unsettled'],0 if r['status']!='incompatible' else 2)
        self.assertEqual(rows,verify(self.batch,self.index))
        self.assertEqual(rows,read_rows(self.batch/'metrics.csv'))
        self.assertEqual(summary(rows)['totals']['trials'],35)
        self.fake.calls.clear()
        self.assertEqual(rows,run(self.batch,self.index,resume=True,provider=self.fake))
        self.assertEqual(self.fake.calls,[])
        blob = (self.batch/'journal.sqlite3').read_bytes()
        self.assertNotIn(b'not journal material',blob)
        with self.assertRaises(ValueError):
            self.start()

    def test_decline_is_paid_and_only_succeeds_for_absent_services(self):
        self.fake.choice = dict(rank=[],use=0)
        rows = self.start()
        for r in rows:
            direct = r['route']=='rules' and r['family']=='restricted'
            self.assertEqual(r['delegated'],int(not direct))
            self.assertEqual(r['solved'],int(direct))
            self.assertEqual(r['refusal'],int(r['family']=='unavailable'))
            self.assertEqual(r['wrong'],0)
            self.assertEqual(r['components'],int(direct))
            self.assertEqual(r['unsettled'],0)
            skipped = r['route']=='delegate' or r['first_status']=='empty'
            self.assertEqual(r['chat_calls'],0 if direct else 1 if skipped else 2)

    def test_unknown_outcome_stops_resume_and_cannot_be_rebilled(self):
        self.fake.fail = True
        with self.assertRaises(OSError):
            self.start()
        self.assertEqual(len(self.fake.calls),1)
        self.fake.fail = False
        with self.assertRaisesRegex(ValueError,'unknown dispatch'):
            run(self.batch,self.index,resume=True,provider=self.fake)
        self.assertEqual(len(self.fake.calls),1)

    def test_serial_models_no_embedding_reuse_or_double_charge(self):
        chooser = Fake()
        chooser.engine = {'backend':'fixture'}
        rows = run(self.batch,self.index,model='chat',sizes=(100,),orders=(1,),
                   pilot=True,provider=self.fake,chooser=nullcontext(chooser))
        self.assertEqual(self.fake.calls, ['/api/embed']*10)
        self.assertEqual(chooser.calls, ['/api/chat']*sum(r['chat_calls'] for r in rows))
        self.assertEqual(sum(r['embed_tokens'] for r in rows),60)
        self.assertEqual(rows,verify(self.batch,self.index))
        self.fake.calls.clear()
        chooser.calls.clear()
        run(self.batch,self.index,resume=True,provider=self.fake,chooser=nullcontext(chooser))
        self.assertFalse(self.fake.calls or chooser.calls)
        chooser.engine['backend'] = 'changed'
        with self.assertRaisesRegex(ValueError,'changed'):
            run(self.batch,self.index,resume=True,provider=self.fake,chooser=nullcontext(chooser))
        self.assertFalse(self.fake.calls or chooser.calls)

    def test_order_check_preserves_sets_rebuilds_links_and_reissues_requests(self):
        main = self.start()
        second = self.root/'swapped'
        self.fake.calls.clear()
        swapped = run(second,self.index,model='chat',sizes=(100,),orders=(0,),pilot=True,
                      provider=self.fake,swap_first_two=True)
        self.assertEqual(len(self.fake.calls),sum(r['chat_calls']+r['embed_calls'] for r in swapped))
        self.assertEqual(swapped,verify(second,self.index))
        replay_cards(swapped,illustrated=False,swap_first_two=True)
        with self.assertRaises(ValueError):
            replay_cards(swapped,illustrated=False)
        pairs = position_pairs(main,swapped)
        self.assertEqual(len(pairs),35)
        for after,before in pairs:
            self.assertEqual(before['menu_hit'],after['menu_hit'])
            self.assertEqual(before['pool'],after['pool'])
            self.assertEqual(before['first_bytes'],after['first_bytes'])
            if before['family']=='restricted' and before['route']=='rules':
                self.assertEqual(before['first_path'],after['first_path'])
        with self.assertRaises(ValueError):
            position_pairs(main,main)
        with self.assertRaises(ValueError):
            position_pairs(main,swapped[1:])
        with self.assertRaises(ValueError):
            run(second,self.index,resume=True,provider=self.fake,swap_first_two=False)

    def test_wrong_index_cannot_be_counted_as_abstention(self):
        self.fake.choice = dict(rank=[500],use=1)
        failed = [r for r in self.start() if r['family']=='unavailable']
        for r in failed:
            self.assertEqual((r['wrong'],r['refusal'],r['components'],r['unsettled']),(1,0,0,2))

    def test_detect_modified_evidence_and_charge(self):
        self.start()
        p = self.batch/'metrics.csv'
        original = p.read_bytes()
        p.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ValueError,'export'):
            verify(self.batch,self.index)
        p.write_bytes(original)
        db = sqlite3.connect(self.batch/'journal.sqlite3')
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE trials SET ledger='{}' WHERE rowid=1")
        with self.assertRaisesRegex(ValueError,'ledger'):
            verify(self.batch,self.index)

    def test_index_integrity_and_unknown_batch(self):
        db = sqlite3.connect(self.index/'index.sqlite3')
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE batches SET tokens=tokens+1")
        with self.assertRaisesRegex(ValueError,'evidence'):
            load_index(self.index)
        with db:
            db.execute("UPDATE batches SET data=NULL")
        with self.assertRaisesRegex(ValueError,'unknown'):
            build(self.index,resume=True,provider=self.fake)
        self.assertEqual(self.fake.calls,[])

    def test_public_export_must_be_paired_complete_and_reconciled(self):
        rows = self.start()
        replay_cards(rows,illustrated=False)
        for damaged in (rows[:-1],rows+[rows[0]],rows[1:]+[rows[1]]):
            with self.assertRaises(ValueError):
                check_rows(damaged)
        item = next(r for r in rows if r['family']=='restricted' and r['route']=='rules')
        for update in (dict(credits=7),dict(solved=0),dict(recall3=0.2),dict(first_rank='9'),
                       dict(child_input=1),dict(status='declined'),dict(chat_seconds=-0.1),
                       dict(lookups=2),dict(first_menu='1|1'),dict(unsettled=2),dict(first_bytes=50)):
            bad = [dict(r,**update) if r is item else r for r in rows]
            path = self.root/'damaged.csv'
            path.write_bytes(_csv(bad))
            with self.assertRaises(ValueError,msg=update):
                read_rows(path)
        changed = [dict(r,pool=999) if r is item else r for r in rows]
        with self.assertRaises(ValueError):
            replay_cards(changed,illustrated=False)

    def test_no_savings_claim_from_one_order_or_lost_answers(self):
        self.fake.choice = dict(rank=[],use=0)
        rows = self.start()
        pairs = comparisons(rows,'delegate')
        direct = next(s for s in pairs if s['family']=='restricted' and s['route']=='rules')
        self.assertEqual((direct['wins'],direct['losses'],direct['avoided']),(1,0,1))
        self.assertFalse(direct['consistent'])
        reverse = next(s for s in comparisons(rows,'rules')
                       if s['family']=='restricted' and s['route']=='delegate')
        self.assertEqual((reverse['wins'],reverse['losses']),(0,1))
        self.assertFalse(reverse['quality'])
