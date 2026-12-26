"""Replay a whole mini-batch without network access."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from examples.discussion_experiment import run, verify
from open_roundtable.local_model import installed_profile


class RunTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)/'batch'
        self.calls = []

    def api(self, path, payload=None):
        if path == '/api/show':
            return {'capabilities':['completion','thinking'],'thinking':{'values':[True,False]}}
        if path == '/api/tags':
            return {'models':[{'name':'fake','digest':'0'*64}]}
        if path == '/api/version':
            return {'version':'fixture'}
        self.assertEqual(path,'/api/chat')
        self.calls.append(payload)
        data = json.loads(payload['messages'][-1]['content'])
        decision = 'revise' if data.get('peers') else 'release'
        return dict(model='fake',done=True,done_reason='stop',prompt_eval_count=101,
                    eval_count=19,message=dict(content=json.dumps(dict(decision=decision,reason='Check X.')),
                                               thinking='discard this trace'))

    def test_equal_counts_and_replay_without_inference(self):
        rows = run(self.folder, 'fake', rosters=1, provider=self.api, progress=False)
        self.assertEqual(len(rows),12)
        self.assertEqual(len(self.calls),102)
        self.assertEqual(sum(r['credits'] for r in rows),102)
        self.assertEqual(verify(self.folder),rows)
        self.assertNotIn(b'discard this trace',(self.folder/'journal.sqlite3').read_bytes())
        self.assertEqual(run(self.folder, resume=True, provider=self.api, progress=False),rows)
        self.assertEqual(len(self.calls),102)
        for r in rows:
            panel = r['mode'] not in ('solo','reasoning')
            self.assertEqual(r['calls'],10 if panel else 1)
            self.assertEqual(r['input_tokens'], 101*r['calls'])
            self.assertEqual(r['output_tokens'], 19*r['calls'])
            self.assertEqual(r['changes'],5 if r['mode'] in ('direct','advisory','delegated') else 0)
        with self.assertRaises(FileExistsError):
            run(self.folder, 'fake', rosters=1, provider=self.api)
        with sqlite3.connect(self.folder/'01-shared-direct.sqlite3') as db:
            db.execute('UPDATE messages SET cost=2 WHERE id=1')
        db.close()
        with self.assertRaises(ValueError):
            verify(self.folder)

    def test_interruption_before_a_receipt_does_not_spend_twice(self):
        def lost(path, payload=None):
            reply = self.api(path,payload)
            if path=='/api/chat':
                raise TimeoutError()
            return reply
        with self.assertRaises(TimeoutError):
            run(self.folder,'fake',rosters=1,provider=lost)
        with self.assertRaisesRegex(ValueError,'unknown'):
            run(self.folder,resume=True,provider=self.api)
        self.assertEqual(len(self.calls),1)
        with self.assertRaises(ValueError):
            verify(self.folder)
