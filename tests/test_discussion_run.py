"""Replay a whole mini-batch without network access."""
import csv
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples.discussion_experiment import run, verify, audit_batches
from examples.discussion_analysis import analyze, read_metrics, inspect_case, table, screen_union, changes
from examples.discussion_confirmation import compare, table as confirmation_table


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

    def test_totals_include_expert_work_and_exclude_parent_settlements(self):
        checks = self.folder.parent/'checks'
        run(self.folder,'fake',provider=self.api,progress=False,rosters=1)
        run(checks,'fake',provider=self.api,progress=False,rosters=1,evidence_check=True)
        totals = audit_batches([self.folder,checks])
        self.assertEqual((totals['batches'],totals['trials']),(2,14))
        self.assertEqual((totals['calls'],totals['expert_calls'],totals['credits']),(104,2,106))
        self.assertEqual((totals['settlements'],totals['settlement_credits']),(4,16))
        self.assertEqual(totals['unsettled_work_credits'],0)
        self.assertIsNone(totals['cached_tokens'])
        self.assertEqual(totals['input_tokens'],104*101)
        self.assertEqual(len(self.calls),104)
        with self.assertRaisesRegex(ValueError,'distinct'):
            audit_batches([checks,checks.parent/'checks'])

    def test_bad_controls_allow_a_corrected_launch_at_the_same_path(self):
        for options in (dict(thinking='high'),dict(effort='low'),dict(screen=True,thinking='on')):
            with self.subTest(options), self.assertRaises(ValueError):
                run(self.folder,'fake',provider=self.api,progress=False,**options)
            self.assertFalse(self.folder.exists())
        self.assertFalse(self.calls)
        rows = run(self.folder,'fake',provider=self.api,progress=False,evidence_check=True,rosters=1)
        self.assertEqual(len(rows),2)
        self.assertEqual(len(self.calls),2)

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

    def test_screens_trigger_a_fresh_matched_comparison_without_charging_twice(self):
        def poll(path, payload=None):
            reply = self.api(path,payload)
            if path=='/api/chat':
                seed = payload['options']['seed']
                if seed==1750:
                    reply['message']['content'] = '{"decision":"revise","reason":"Review."}'
                if seed==1760:
                    reply['done_reason'] = 'length'
            return reply
        first = run(self.folder,'fake',provider=poll,screen=True,progress=False)
        self.assertEqual(len(self.calls),480)
        self.assertEqual(first,verify(self.folder))
        self.assertEqual(first,read_metrics(self.folder/'metrics.csv'))
        self.assertEqual(analyze(first)['screen'],dict(cases=96,splits=['25-shared'],invalid=1))
        self.assertIn('1 split polls',table(analyze(first)))
        self.assertEqual(first,run(self.folder,resume=True,provider=poll,progress=False))
        self.assertEqual(len(self.calls),480)
        # A second screen with no splits cannot erase the split in the first screen.
        other = self.folder/'other.csv'
        other.write_text((self.folder/'metrics.csv').read_text(encoding='utf8').replace(
            'NYYYY,1,','YYYYY,0,'),encoding='utf8')
        sources = [self.folder/'metrics.csv',other]
        self.assertEqual(screen_union(sources),['25-shared'])
        self.assertEqual(screen_union(sources[::-1]),['25-shared'])
        with self.assertRaises(ValueError):
            screen_union([other,other])
        directory = self.folder/'confirmation'
        confirm = run(directory,'fake',provider=poll,progress=False,confirm=sources)
        self.assertEqual(len(self.calls),580)
        self.assertEqual(confirm,verify(directory))
        self.assertEqual(confirm,read_metrics(directory/'metrics.csv'))
        self.assertEqual(set(r['answer'] for r in confirm),{'release','revise'})
        self.assertEqual(len(confirm),10)
        self.assertTrue(all(r['calls']==r['credits']==10 for r in confirm))
        self.assertEqual(changes(confirm)['shared']['direct']['final_boundaries']['both_revise'],1)
        self.assertEqual(analyze(confirm)['singles'],{})
        other_screen = read_metrics(other)
        result = compare(first,other_screen,confirm,confirm)
        self.assertIsNone(result['replicated_on_own_splits'])
        self.assertIsNone(result['replicated_on_common_splits'])
        self.assertEqual(result['models']['second']['own_splits'],{})
        self.assertEqual(result['models']['second']['initial_mismatches']['direct'],1)
        self.assertEqual(result['models']['first']['own_splits']['advisory']['cases'],1)
        self.assertEqual(result['models']['second']['all_selected']['direct']['cases'],2)
        self.assertIn('no eligible cases',confirmation_table(result))
        with self.assertRaisesRegex(ValueError,'unpaired'):
            compare(first,other_screen,confirm,confirm[:-1])
        both = compare(first,first,confirm,confirm)
        self.assertEqual(both['both_split'],['25-shared'])
        self.assertEqual(both['replicated_on_common_splits'],both['replicated_on_own_splits'])
        invalid = self.folder/'invalid.csv'
        invalid.write_text(other.read_text(encoding='utf8').replace('YYYYY,0,','YYYYY,1,',1),encoding='utf8')
        with self.assertRaisesRegex(ValueError,'invalid screen'):
            read_metrics(invalid)
