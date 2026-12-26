"""Replay a whole mini-batch without network access."""
import csv
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples.discussion_experiment import run, verify
from examples.discussion_analysis import analyze, read_metrics, inspect_case, table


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
        self.assertEqual(read_metrics(self.folder/'metrics.csv'),rows)
        overview = analyze(rows)
        report = table(overview)
        self.assertIn('shared',report)
        self.assertIn('distributed',report)
        self.assertIn('direct',report)
        self.assertIn('102',report)
        self.assertEqual(overview['cost']['calls'],102)
        self.assertEqual(overview['cost']['credits'],102)
        self.assertEqual(overview['cost']['output_tokens'],1938)
        self.assertEqual(overview['routing']['stop']['credits'],10)
        self.assertEqual(overview['routing']['split_only']['credits'],10)
        self.assertEqual(overview['routing']['pool_missing']['credits'],15)
        self.assertEqual(overview['routing']['pool_missing']['input_tokens'],1515)
        self.assertEqual(overview['routing']['pool_missing']['extra_calls'],5)
        self.assertEqual(overview['conditions']['shared']['direct']['second_round']['output_tokens'],95)
        direct = overview['conditions']['shared']['direct']
        self.assertEqual(direct['changes'],5)
        self.assertEqual(direct['fixes']+direct['regressions'],5)
        self.assertEqual(direct['cases'],1)
        self.assertEqual(direct['second_round']['credits'],5)
        self.assertEqual(direct['second_round']['input_tokens'],505)
        self.assertEqual(direct['vs_evidence']['gains'] + direct['vs_evidence']['losses'],1)
        turns = inspect_case(self.folder,'01-shared','delegated')
        self.assertEqual(turns['seats']['A'][0]['opinion']['decision'],'release')
        self.assertEqual(turns['seats']['A'][1]['opinion']['decision'],'revise')
        self.assertEqual(turns['metrics']['ballots'],6)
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
        bad = self.folder/'altered.csv'
        metrics = (self.folder/'metrics.csv').read_text(encoding='utf-8')
        bad.write_text(metrics.replace('YYYYY','NYNNY',1),encoding='utf-8')
        with self.assertRaises(ValueError):
            read_metrics(bad)
        for field,value in [('unsettled',1), ('ballots',9), ('advice',2), ('status','accepted-late'),
                            ('truncated',5),('first_output',641),('changes',0)]:
            with self.subTest(field):
                with bad.open('w', encoding='utf8',newline='') as output:
                    writer = csv.DictWriter(output,fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows([dict(rows[0],**{field:value}),*rows[1:]])
                with self.assertRaises(ValueError):
                    read_metrics(bad)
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

    def test_reconstruct_after_saved_turn_before_charging(self):
        with patch('examples.discussion_experiment.Panel.record',side_effect=RuntimeError('interrupted')):
            with self.assertRaisesRegex(RuntimeError,'interrupted'):
                run(self.folder,'fake',rosters=1,provider=self.api,progress=False)
        self.assertEqual(len(self.calls),1)
        def changed(path, payload=None):
            result = self.api(path,payload)
            if path == '/api/tags':
                result['models'][0]['digest'] = 'f'*64
            return result
        with self.assertRaisesRegex(ValueError,'profile changed'):
            run(self.folder,resume=True,provider=changed)
        self.assertEqual(len(self.calls),1)
        results = run(self.folder,resume=True,provider=self.api,progress=False)
        self.assertEqual(len(self.calls),102)
        self.assertEqual(sum(item['credits'] for item in results),102)
        self.assertEqual(verify(self.folder),results)

    def test_device_options_persist_but_never_raise_the_inference_budget(self):
        rows = run(self.folder,'fake',rosters=1,provider=self.api,progress=False,
                   gpu_layers=8,request_timeout=720,evidence_check=True)
        for payload in self.calls:
            self.assertEqual(payload['options']['num_gpu'],8)
            self.assertEqual(payload['options']['num_ctx'],4096)
            self.assertEqual(payload['options']['num_predict'],128)
        self.assertEqual(rows,verify(self.folder))
        for option in [dict(gpu_layers=9), dict(rosters=24), dict(evidence_check=False),
                       dict(request_timeout=300), dict(thinking='on'), dict(effort='on')]:
            with self.subTest(option=option), self.assertRaises(ValueError):
                run(self.folder,'fake',resume=True,provider=self.api,**option)
        self.assertEqual(run(self.folder,resume=True,provider=self.api,progress=False),rows)
        self.assertEqual(len(self.calls),2)

    def test_evidence_follow_up_requires_the_right_example(self):
        def cite(path, payload=None):
            reply = self.api(path,payload)
            if path == '/api/chat':
                data = json.loads(payload['messages'][-1]['content'])
                self.assertEqual(set(data['shifts'][0]), {'id','room','worker','start','end'})
                if 'ids' in payload['format']['properties']:
                    reply['message']['content'] = json.dumps(
                        dict(decision='revise',rule='V',ids=['C','F']))
                else:
                    reply['message']['content'] = json.dumps(
                        dict(decision='revise',reason='Check the roster.'))
            return reply
        rows = run(self.folder,'fake',rosters=1,provider=cite,progress=False,evidence_check=True)
        self.assertEqual(verify(self.folder),rows)
        self.assertEqual(read_metrics(self.folder/'metrics.csv'),rows)
        self.assertEqual(analyze(rows)['evidence']['witness']['unsupported_correct'],1)
        self.assertIn('witness', table(analyze(rows)))
        self.assertEqual(len(self.calls),2)
        self.assertEqual([r['credits'] for r in rows],[2,2])
        self.assertEqual([r['correct'] for r in rows],[1,1])
        self.assertEqual([r['ratified'] for r in rows],[1,0])
        path = self.folder/'metrics.csv'
        changed = self.folder/'citation.csv'
        changed.write_text(path.read_text(encoding='utf8').replace(',CF,',',MR,'), encoding='utf8')
        with self.assertRaises(ValueError):
            read_metrics(changed)

    def test_truncated_claim_is_charged_and_cannot_be_ratified(self):
        def truncate(path, payload=None):
            reply = self.api(path,payload)
            if path=='/api/chat':
                reply.update(done_reason='length',eval_count=128)
            return reply
        rows = run(self.folder,'fake',rosters=1,provider=truncate,progress=False,evidence_check=True)
        self.assertEqual(rows,read_metrics(self.folder/'metrics.csv'))
        self.assertEqual(rows,verify(self.folder))
        for row in rows:
            self.assertEqual((row['credits'],row['truncated'],row['ratified']),(2,1,0))
            self.assertEqual(row['status'],'awaiting_votes')
            self.assertIsNone(row['decision'])
