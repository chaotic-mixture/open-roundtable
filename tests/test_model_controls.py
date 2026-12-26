"""Optional model controls for the existing repair command."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples.compare_panel_receipts import compare
from examples.user_consult import consult


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT/'examples/consult_input.en.json'


class ModelControlTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.requests = []

    def service(self, path, payload=None):
        if path == '/api/version':
            return {'version':'fixture'}
        if path == '/api/tags':
            return {'models':[{'name':'named:7','digest':'e'*64}]}
        if path == '/api/show':
            return dict(capabilities=['completion','thinking'],
                        thinking=dict(values=['low','medium','high'],default='medium'),
                        model_info={'arch.context_length':32768})
        self.assertEqual(path,'/api/chat')
        self.requests.append(payload)
        return dict(model='named:7', done=True, done_reason='stop',
                    message={'role':'assistant','content':'{"plan":0}','thinking':'private-trace'},
                    prompt_eval_count=321,prompt_eval_cached_count=45,eval_count=26)

    def test_named_effort_in_direct_and_nested_consultations(self):
        paths = [self.folder/'direct.db', self.folder/'nested.db']
        with patch('examples.user_consult.api',self.service):
            for i,path in enumerate(paths):
                result = consult(INPUT,path,'named:7',nested=bool(i),thinking='low',max_output_tokens=200)
                self.assertEqual(result['selected'],0)
                self.assertEqual(result['usage']['output_tokens'],26)
                self.assertEqual(result['usage']['cached_tokens'],45)
                self.assertTrue(result['usage']['thinking_observed'])
                self.assertEqual(result['usage']['model_digest'],'e'*64)
                self.assertNotIn(b'private-trace',path.read_bytes())
                with closing(sqlite3.connect(path)) as db:
                    raw, = db.execute('SELECT response FROM attempts').fetchone()
                    self.assertNotIn('thinking',json.loads(raw)['message'])
        self.assertEqual(len(self.requests),2)
        for request in self.requests:
            self.assertEqual(request['think'],'low')
            self.assertEqual(request['options']['num_predict'],200)
            self.assertIn(0,request['format']['properties']['plan']['enum'])
        self.assertTrue(compare(*paths)['same_schedule'])

    def test_mismatched_control_or_context_stops_before_creating_a_ledger(self):
        path = self.folder/'rejected.db'
        with patch('examples.user_consult.api',self.service):
            for thinking,cap in [('off',200),('high',0),('high',32768)]:
                with self.assertRaises(ValueError):
                    consult(INPUT,path,'named:7',thinking=thinking,max_output_tokens=cap)
        self.assertFalse(path.exists())
        self.assertFalse(self.requests)

    def test_over_limit_return_is_charged_but_cannot_vote(self):
        path = self.folder/'limited.db'
        with patch('examples.user_consult.api',self.service):
            result = consult(INPUT,path,'named:7',thinking='low',max_output_tokens=20)
        self.assertTrue(result['fallback'])
        self.assertEqual(result['state'],'PAUSED')
        self.assertEqual(result['usage']['output_tokens'],26)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute('SELECT sum(cost) FROM messages').fetchone(), (2,))
            self.assertEqual(db.execute('SELECT member FROM votes').fetchall(), [('expert',)])

    def test_invalid_return_cannot_vote_or_avoid_the_work_charge(self):
        for index, change in enumerate([{'message':None}, {'prompt_eval_cached_count':400},
                                        {'prompt_eval_count':False}, {'model':'unexpected'}]):
            def provider(path, payload=None):
                reply = self.service(path,payload)
                if path=='/api/chat':
                    reply.update(change,thinking='extra trace')
                return reply
            path = self.folder/f'invalid-{index}.db'
            with self.subTest(index=index), patch('examples.user_consult.api',provider):
                result = consult(INPUT,path,'named:7',thinking='low')
                self.assertEqual(result['state'],'PAUSED')
                self.assertTrue(result['fallback'])
                self.assertTrue(result['usage']['thinking_observed'])
                self.assertNotIn(b'extra trace',path.read_bytes())
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute('SELECT sum(cost) FROM messages').fetchone(), (2,))
                    self.assertEqual(db.execute('SELECT member FROM votes').fetchall(), [('expert',)])

    def test_legacy_request_is_unchanged(self):
        with patch('examples.user_consult.api',self.service):
            result = consult(INPUT,self.folder/'legacy.db','named:7')
        self.assertNotIn('usage',result)
        self.assertEqual(self.requests[0]['format'],'json')
        self.assertIs(self.requests[0]['think'],False)
        self.assertEqual(self.requests[0]['options'],{'temperature':0})
