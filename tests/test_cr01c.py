"""Local-only CR-01C cases, intent boundaries, accounting, persistence and public replay."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.cr01b_transport import Stop
from examples.cr01c_intent import OUTPUTS, evaluate, request, samples, word_type
from examples.cr01c_report import read_rows, summary
from examples.cr01c_run import paired, run, verify
from examples.discussion_experiment import _csv


def receipt(n):
    return dict(opinion=dict(rank=[n],use=1),prompt=120,generated=8,cached=0,stop='stop',seconds=0.4)


class Fake:
    def __init__(self,fail=None):
        self.calls = 0
        self.fail = fail

    def ready(self,request):
        pass

    def __call__(self,request):
        self.calls += 1
        if self.calls==self.fail:
            raise OSError('sensitive text')
        data = receipt(2)
        data.pop('seconds')
        return data


class IntentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {c.key:(s,c) for s,c in samples()}

    def test_challenge_is_separate_and_the_model_sees_only_the_sentence(self):
        seen = {}
        for name,case in self.cases.values():
            data = request(case.task.need)
            self.assertEqual(data['messages'][1:], [dict(role='user',content=case.task.need)])
            self.assertTrue(all(x not in str(data) for x in case.task.shifts))
            seen.setdefault(name,set()).add(case.task.need)
            out,_ = paired(name,case,receipt(OUTPUTS.index(case.output)+1),account=False)
            self.assertEqual((out[1]['score'],out[1]['recognized']),(1,1))
            self.assertEqual(out[1]['chats'],1)
            for r in out:
                self.assertEqual(r['credits'],r['chats']+r['word_checks']+2*r['lookups']+r['components'])
                self.assertLessEqual(r['credits'],7)
        self.assertEqual((len(self.cases),len(seen['repeat']),len(seen['challenge'])),(102,9,30))
        self.assertFalse(seen['repeat'] & seen['challenge'])

    def test_a_wrong_output_can_execute_but_never_earn_a_correct_delivery(self):
        sample,case = self.cases['new-1-2']
        got = evaluate(sample,case,'model',lambda req:receipt(1))[0]
        self.assertEqual((got['wrong'],got['detail'],got['score'],got['credits']),(1,1,0,4))
        changed = replace(case,targets=((11,),),output='findings')
        second = evaluate(sample,changed,'model',lambda req:receipt(1))[0]
        self.assertEqual((got['guess'],got['path']),(second['guess'],second['path']))
        self.assertEqual(second['score'],1)

    def test_clarification_decline_and_invalid_output_are_distinct(self):
        for name,choice,score in [('new-1-5',5,1),('new-1-5',4,0),('new-1-4',5,0),('new-1-4',4,1)]:
            got = evaluate(*self.cases[name],'model',lambda req:receipt(choice))[0]
            self.assertEqual(got['score'],score)
            self.assertFalse(got['components'])
        for opinion in (None,dict(rank=[6],use=1),dict(rank=[1,2],use=1),dict(rank=[],use=0)):
            r = evaluate(*self.cases['new-1-5'],'model',lambda req:dict(receipt(1),opinion=opinion))[0]
            self.assertEqual((r['status'],r['score'],r['credits']),('invalid',0,1))

    def test_gating_pays_for_both_decisions_and_stops_before_partial_execution(self):
        self.assertFalse(word_type('Findings please')[1])
        for phrase in ('Unclear','Pay or findings','No findings','Don’t list','Skip totals'):
            self.assertTrue(word_type(phrase)[1])
        sample,case = self.cases['new-2-3']
        rows,ledgers = paired(sample,case,receipt(3))
        model,gate = rows[1:]
        self.assertEqual((model['path'],model['credits'],model['score']),('11|12',7,1))
        self.assertEqual((gate['chats'],gate['blocked'],gate['components'],gate['credits']),(1,1,0,6))
        self.assertEqual(len(ledgers),2)
        self.assertIsNone(gate['local_seconds'])

    def test_resume_replay_and_tamper(self):
        with TemporaryDirectory() as d:
            root = Path(d)/'intent'
            stub = Fake()
            rows = run(root,'fixture',stub)
            self.assertEqual(verify(root)[1],rows)
            self.assertEqual(run(root,'fixture',stub,resume=True),rows)
            self.assertEqual(stub.calls,102)
            path = root/'metrics.csv'
            self.assertEqual(read_rows(path),rows)
            self.assertEqual(summary(rows)['challenge']['model']['n'],30)
            with self.assertRaises(ValueError):
                run(root,'other',stub,resume=True)
            for bad in (rows[:-1],[dict(rows[0],credits=0),*rows[1:]],
                        [rows[0],rows[1],dict(rows[2],credits=0),*rows[3:]]):
                path.write_bytes(_csv(bad))
                with self.assertRaises(ValueError):
                    read_rows(path)
            with self.assertRaises(ValueError):
                verify(root)

    def test_no_replay_of_a_dispatch_without_a_receipt(self):
        with TemporaryDirectory() as d:
            root = Path(d)/'intent'
            stub = Fake(fail=2)
            with self.assertRaises(Stop):
                run(root,'fixture',stub)
            with self.assertRaisesRegex(Stop,'unresolved_dispatch'):
                run(root,'fixture',stub,resume=True)
            self.assertEqual(stub.calls,2)
            self.assertNotIn(b'sensitive text',(root/'journal.sqlite3').read_bytes())
