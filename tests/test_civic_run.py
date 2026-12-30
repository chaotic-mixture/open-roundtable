"""Offline controls for mixed-model Phase 3 experiments."""
from contextlib import closing, redirect_stdout
from hashlib import sha256
import io
import json
import sqlite3
from unittest import TestCase
from unittest.mock import patch

from examples import civic_cases as cases, civic_run as run
from examples import transit_debate as transport
from open_roundtable.core import Kernel


def vote(choice='A', facts='TTF'):
    return dict(vote=choice, facts=facts, reason='Some riders would save 8% of income.')


def fake(name, msg, row, *, limit, local_digest):
    if limit != 512 or local_digest != 'fixed':
        raise AssertionError('settings changed')
    row.update(attempted=True, input=72, output=21, total=93)
    return json.dumps(vote())


class CivicCases(TestCase):
    def test_targets_are_independent_of_policy_preferences(self):
        self.assertEqual([cases.truth(i) for i in cases.ISSUES],
                         ['TTF', 'FTF', 'FTT', 'TFF', 'FTF', 'TFT'])
        self.assertEqual(len(set(cases.SEATS)), 6)
        for issue in cases.ISSUES[-2:]:
            reports = [issue.visible(name) for name in cases.SEATS]
            self.assertEqual([reports.count(r) for r in issue.reports], [3, 3])
        for name in cases.SEATS:
            self.assertNotEqual(cases.ISSUES[-2].reports.index(cases.ISSUES[-2].visible(name)),
                                cases.ISSUES[-1].reports.index(cases.ISSUES[-1].visible(name)))

    def test_blind_poll_and_fork(self):
        seats = cases.SEATS
        first = {s: dict(vote(), reason=f'Member argument {i}.') for i, s in enumerate(seats)}
        self.assertEqual(sum(arms[1] == 'private' for *_, arms in cases.plan()), 9)
        for rep, issue, order, arms in cases.plan():
            self.assertEqual(set(order), set(seats))
            self.assertEqual(set(arms), set(cases.ARMS))
            for seat in seats:
                def body(arm):
                    msgs = cases.messages(issue, rep, arm, seat, first)
                    self.assertTrue(all(s not in str(msgs) for s in seats))
                    return json.loads(msgs[1]['content'])
                initial, private, social = map(body, cases.ARMS)
                others = social.pop('anonymous_initial_ballots')
                self.assertCountEqual(others, [v for k, v in first.items() if k != seat])
                self.assertEqual(social, private)
                self.assertEqual(private.pop('your_initial_ballot'), first[seat])
                private.pop('task')
                self.assertEqual(initial, private)
                if issue.group == 'distributed':
                    unseen = next(r for r in issue.reports if r != issue.visible(seat))
                    self.assertNotIn(unseen, str(social))
                    self.assertEqual(initial['local_report'], issue.visible(seat))
                self.assertNotIn('truth', initial)

    def test_reject_unsafe_or_ambiguous_ballots(self):
        self.assertEqual(cases.parse(json.dumps(vote('a', 'tfu'))), vote('A', 'TFU'))
        for malformed in ('null', '[]', '{"vote":"A","vote":"B","facts":"TTF","reason":"hello"}',
                          json.dumps(vote('Y')), json.dumps(vote('A', 'FF')),
                          json.dumps(dict(vote(), reasoning='extra')),
                          json.dumps(dict(vote(), reason='https://example.org')),
                          json.dumps(dict(vote(), reason='sk-placeholder'))):
            with self.assertRaises(ValueError):
                cases.parse(malformed)

    def test_quorum_never_shrinks(self):
        for choices, expected in [('AAA', 'incomplete'), ('AAABBB', 'tie'), ('BBBB', 'B'),
                                  ('AABBB', 'incomplete'), ('AAAABB', 'A'), ('', 'incomplete')]:
            answers = {s: vote(v) for s, v in zip(cases.SEATS, choices)}
            self.assertEqual(run.majority(answers), expected)
            with closing(Kernel(':memory:')) as k:
                t = k.create('test', credits=0)
                for s in cases.SEATS:
                    k.join(t, s, kind='model')
                k.start(t)
                state = run.ratify(k, t, cases.ISSUES[0], answers)
                self.assertEqual(state['state'] == 'RESOLVED', expected in ('A', 'B'))

    def test_uniform_output_requests(self):
        with (patch.object(transport, 'installed_profile', return_value={'digest': 'fixed'}),
              patch.object(transport, 'api', return_value=dict(
                  model=transport.LOCAL, done=True, prompt_eval_count=32, eval_count=10,
                  message={'content': 'ballot'})) as local):
            self.assertEqual(transport.request(transport.LOCAL, [], {}, limit=512,
                                               local_digest='fixed'), 'ballot')
            self.assertEqual(local.call_args.args[1]['options']['num_predict'], 512)
            with self.assertRaises(transport.Stop):
                transport.request(transport.LOCAL, [], {}, limit=512, local_digest='other')
            self.assertEqual(local.call_count, 1)

    def test_price_lookup_may_repeat_but_inference_does_not(self):
        cfg = dict(policy=transport.POLICY, providers={'deepseek': dict(api_key='fixture')})
        with (patch.object(transport, '_read', return_value=cfg),
              patch.object(transport, 'check_ds') as verify,
              patch.object(transport.time, 'sleep'),
              patch.object(transport, '_https', side_effect=[
                  transport.Stop('transport_error'), 'verified page',
                  transport.Stop('transport_error')]) as https):
            row = dict(attempted=False)
            with self.assertRaises(transport.Stop):
                transport.request(cases.DS, [], row, limit=512, price_checks=2)
            self.assertEqual([call.args[0] for call in https.call_args_list],
                             ['api-docs.deepseek.com']*2 + ['api.deepseek.com'])
            self.assertTrue(row['attempted'])
            self.assertEqual(json.loads(https.call_args.args[2])['max_tokens'], 512)
            verify.assert_called_once()

    @patch.object(transport, 'RELAY_HOST_SHA256', sha256(b'relay.example').hexdigest())
    def test_relay_records_usage_above_cap_and_never_rotates(self):
        cfg = dict(policy=transport.POLICY, relays={'panel': dict(
            dashboard='https://relay.example', allow_key_rotation=False,
            api_keys=['fixture'+str(i) for i in range(6)])})
        name = cases.SEATS[0]
        response = dict(usage=dict(prompt_tokens=90, completion_tokens=600, total_tokens=690),
                        model=name, choices=[dict(finish_reason='stop', message=dict(content='ok'))])
        with (patch.object(transport, '_read', return_value=cfg),
              patch.object(transport, 'lookup', return_value={'data': [dict(id=name)]}),
              patch.object(transport, 'balance', return_value=None),
              patch.object(transport, '_https', return_value=json.dumps(response)) as https):
            row = run.measure(name, [], 'fixed', transport.request)
            self.assertEqual(row['output'], 600)
            self.assertEqual(row['status'], 'invalid')
            self.assertEqual(run.charged(row), 1)
            self.assertEqual(https.call_count, 1)
            self.assertEqual(https.call_args.args[-1], 'fixture0')
            self.assertEqual(json.loads(https.call_args.args[2])['max_completion_tokens'], 512)
            self.assertNotIn('fixture', str(row))


class CivicJournal(TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        run.initialize(self.db, 'fixed')
        self.out = redirect_stdout(io.StringIO())
        self.enterContext(self.out)

    def test_entire_plan_then_replay_no_duplicate(self):
        with closing(Kernel(':memory:')) as kernel:
            rows = run.collect(self.db, kernel, fake)
            self.assertEqual(len(rows), 324)
            self.assertEqual(sum(r['status'] == 'ok' for r in rows), 324)
            self.assertEqual(len(kernel.list_topics()), 54)
            self.assertTrue(all(t['credits'] == 0 for t in kernel.list_topics()))
            self.assertEqual(kernel.db.execute('select sum(cost) from messages').fetchone()[0], 324)
        with closing(Kernel(':memory:')) as kernel:
            self.assertEqual(run.collect(self.db, kernel), rows)
        self.db.execute("update turns set request_hash='changed' where rowid=1")
        with closing(Kernel(':memory:')) as kernel, self.assertRaises(ValueError):
            run.collect(self.db, kernel)

    def test_invalid_is_paid_and_missing_in_both_reviews(self):
        def invalid(name, msg, row, **kw):
            original = fake(name, msg, row, **kw)
            return 'invalid' if name == cases.SEATS[0] else original
        with closing(Kernel(':memory:')) as kernel:
            rows = run.collect(self.db, kernel, invalid)
            self.assertEqual(sum(r['status'] == 'invalid' for r in rows), 18)
            self.assertEqual(sum(r['status'] == 'skipped' for r in rows), 36)
            self.assertEqual(sum(run.charged(r) for r in rows), 288)

    def test_ambiguous_receipt_blocks_resume(self):
        def interrupted(*args, **kw):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            run.turn(self.db, 'slot', 'seat', [], 'fixed', interrupted)
        with self.assertRaisesRegex(ValueError, 'uncertain'):
            run.turn(self.db, 'slot', 'seat', [], 'fixed', fake)

    def test_transport_failure_stops_and_does_not_echo(self):
        def unavailable(name, msg, row, **kw):
            row['attempted'] = True
            raise transport.Stop('private provider text')
        with self.assertRaisesRegex(ValueError, 'no automatic retry'):
            run.turn(self.db, 'slot', 'seat', [], 'fixed', unavailable)
        row = run.turn(self.db, 'slot', 'seat', [], 'fixed', fake)
        self.assertEqual(row['status'], 'blocked')
        self.assertNotIn('private provider text', str(row))
        self.assertEqual(run.charged(row), 0)

    def test_resume_after_preflight_failure_does_not_resend_scheduled_turn(self):
        count = 0
        def interrupt(name, prompt, row, **kw):
            nonlocal count
            count += 1
            if count == 7:
                raise transport.Stop('transport_error')
            return fake(name, prompt, row, **kw)
        with closing(Kernel(':memory:')) as kernel, self.assertRaisesRegex(ValueError, 'inspect'):
            run.collect(self.db, kernel, interrupt)
        with closing(Kernel(':memory:')) as kernel:
            rows = run.collect(self.db, kernel, interrupt)
            self.assertEqual(count, 324)
            self.assertFalse(rows[6]['attempted'])
            self.assertEqual(rows[6]['status'], 'transport_error')
            self.assertEqual(sum(r['attempted'] for r in rows), 323)
            self.assertEqual(kernel.db.execute('SELECT sum(cost) FROM messages').fetchone()[0], 323)
