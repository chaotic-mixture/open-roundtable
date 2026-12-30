"""Verify the fork and paid-run controls using synthetic replies only."""
from collections import Counter
from contextlib import closing, redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
from itertools import pairwise, permutations
import json
import sqlite3
import unittest
from unittest.mock import patch

from examples import civic_audit as audit, civic_run as run, evidence_run as exp
from examples import transit_debate as transport
from examples.civic_cases import canonical, digest
from open_roundtable.core import Kernel


def vote(choice='A', facts='UTF', reason='equity'):
    return dict(vote=choice, facts=facts, reason=reason)


def response(name, msg, row, *, limit, local_digest):
    if limit != 512 or local_digest != 'fixed':
        raise AssertionError('unexpected dispatch')
    row.update(attempted=True, input=97, output=15, total=112)
    return canonical(exp.ballot(vote()))


class EvidenceDesign(unittest.TestCase):
    def test_cases_and_preregistered_design(self):
        self.assertEqual([exp.truth(i) for i in exp.ISSUES], ['FTF', 'TFT', 'TFF'])
        self.assertEqual(3600 * 45, 2000 * 81)
        self.assertEqual(digest(exp.design()), '7068b51748a03bd6b5c042e758761e65ed051cfd465446b08a6622f0d2984ec4')
        self.assertNotEqual(exp.PROBE.design(), exp.STUDY.design())
        self.assertEqual(len(list(exp.PROBE.plan())), 1)
        self.assertNotIn(exp.PRACTICE, exp.ISSUES)

    def test_balance_sources_positions_and_neighbors(self):
        schedule = list(exp.plan())
        self.assertEqual(len(schedule), 12)
        self.assertEqual(Counter(order[0] for _, _, order, _ in schedule), {s: 2 for s in exp.SEATS})
        for issue in exp.ISSUES:
            block = [p for p in schedule if p[1] == issue]
            self.assertEqual([p[0] for p in block], [1, 2, 3, 4])
            self.assertEqual(sum(arms[0] == 'pooled' for *_, arms in block), 2)
            reviews = []
            for rep, case, seats, arms in block:
                self.assertCountEqual(seats, exp.SEATS)
                self.assertCountEqual(arms, exp.ARMS)
                self.assertEqual(sum(exp.side(case, rep, s) for s in seats), 3)
                self.assertIn(arms.index('pooled'), (0, 5))
                self.assertEqual(next(a for a in arms if a != 'pooled'), 'first')
                reviews.append([a for a in arms if a in exp.REVIEWS])
            for position in zip(*reviews):
                self.assertCountEqual(position, exp.REVIEWS)
            self.assertCountEqual([p for r in reviews for p in pairwise(r)], permutations(exp.REVIEWS, 2))
            for s in exp.SEATS:
                self.assertEqual(sum(exp.side(issue, r, s) for r in range(1, 5)), 2)

    def test_factorial_prompts_only_the_intended_fields_can_differ(self):
        first = {s: vote('AB'[i % 2], 'FTU', list(exp.PRIORITIES)[i % 4])
                 for i, s in enumerate(exp.SEATS)}
        for rep, issue, seats, _ in exp.plan():
            for s in seats:
                def body(arm):
                    msg = exp.messages(issue, rep, arm, s, first)
                    self.assertEqual(msg[0]['content'], exp.RULE)
                    self.assertFalse(any(k in str(msg) for k in (*seats, 'truth', 'grades', 'score')))
                    return json.loads(msg[1]['content'])
                one, private, facts, views, both, pooled = map(body, exp.ARMS)
                own = exp.side(issue, rep, s)
                self.assertEqual(one['local_source'], issue.reports[own])
                other = issue.reports[1 - own]
                self.assertNotIn(other, str([one, private, views]))
                self.assertEqual(pooled, dict(one, additional_source=other))
                self.assertEqual(private, dict(one, task=exp.TASK, your_initial_ballot=exp.ballot(first[s])))
                self.assertEqual(facts, dict(private, additional_source=other))
                self.assertEqual(both, dict(views, additional_source=other))
                shared = views.pop('anonymous_initial_preferences')
                self.assertEqual(views, private)
                self.assertCountEqual(shared, [dict(vote=a['vote'], reason=a['reason'])
                                               for k, a in first.items() if k != s])
                self.assertEqual(exp.messages(issue, rep, 'pooled', s, first),
                                 exp.messages(issue, rep, 'pooled', s, {}))

    def test_missing_peer_cannot_create_a_survey_or_fabricate_a_vote(self):
        seat, other = exp.SEATS[0], exp.SEATS[2]
        first = {seat: vote('A'), other: vote('B')}
        issue = exp.ISSUES[0]
        self.assertEqual(exp.side(issue, 1, seat), exp.side(issue, 1, other))
        body = json.loads(exp.messages(issue, 1, 'both', seat, first)[1]['content'])
        self.assertEqual(body['additional_source'], issue.reports[1])
        self.assertEqual(body['anonymous_initial_preferences'], [dict(vote='B', reason='equity')])
        first[other].update(reason='external text')
        with self.assertRaises(ValueError):
            exp.messages(issue, 1, 'views', seat, first)

    def test_ballot_rejects_ambiguity_and_unapproved_text(self):
        data = exp.ballot(vote())
        self.assertEqual(exp.parse(canonical(dict(data, reason='EQUITY', q2='t'))), vote())
        for raw in ('null', '[]', '0', '{}', 'x' * 513, canonical(data)[:-1] + ',"vote":"A"}',
                    *(canonical(dict(data, **bad)) for bad in (
                        {'vote': 'AB'}, {'vote': ''}, {'q1': False}, {'q1': 'TF'},
                        {'q3': 'unknown'}, {'reason': 'more people'}, {'extra': 'text'}))):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                exp.parse(raw)

    @patch.object(transport, 'RELAY_HOST_SHA256', sha256(b'relay.example').hexdigest())
    def test_no_inference_retry_or_rotation(self):
        seat = exp.SEATS[0]
        directory = dict(data=[dict(id=seat)])
        cfg = dict(policy=transport.POLICY, relays={'panel': dict(
            dashboard='https://relay.example', allow_key_rotation=False,
            api_keys=['fixture'+str(i) for i in range(6)])})
        with (patch.object(transport, '_read', return_value=cfg),
              patch.object(transport.time, 'sleep'),
              patch.object(transport, 'lookup', side_effect=[TimeoutError(), directory]) as lookup,
              patch.object(transport, 'balance', return_value=None),
              patch.object(transport, '_https', side_effect=transport.Stop('transport_error')) as wire):
            row = {}
            with self.assertRaisesRegex(transport.Stop, 'transport_error'):
                transport.request(seat, [], row, limit=512, directory_checks=2, inference_timeout=90)
            self.assertTrue(row['attempted'])
            self.assertEqual([c.args for c in lookup.call_args_list], [('fixture0', '/v1/models')] * 2)
            self.assertEqual([c.kwargs['host'] for c in lookup.call_args_list], ['relay.example'] * 2)
            self.assertEqual(wire.call_args.args[0], 'relay.example')
            self.assertEqual(wire.call_count, 1)
            self.assertEqual(wire.call_args.kwargs['timeout'], 90)
            self.assertEqual(wire.call_args.args[-1], 'fixture0')

    def test_local_schema_and_incomplete_output(self):
        output = dict(model=transport.LOCAL, done=True, done_reason='length',
                      prompt_eval_count=71, eval_count=512, message={'content': 'irrelevant'})
        with (patch.object(transport, 'installed_profile', return_value={'digest': 'fixed'}),
              patch.object(transport, 'api', return_value=output) as local):
            row = {}
            with self.assertRaisesRegex(transport.Stop, 'unfinished'):
                transport.request(transport.LOCAL, [], row, limit=512, local_format=exp.SCHEMA)
            self.assertEqual(row['output'], 512)
            payload = local.call_args.args[1]
            self.assertEqual(payload['format']['required'], ['vote', 'q1', 'q2', 'q3', 'reason'])
            self.assertEqual(set(payload['format']['properties']['reason']['enum']), set(exp.PRIORITIES))
            self.assertEqual(payload['options']['num_predict'], 512)
            self.assertFalse(payload['think'])


class EvidenceJournal(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.enterContext(redirect_stdout(io.StringIO()))
        run.initialize(self.db, 'fixed', exp.STUDY)

    def collect(self, dispatch=None):
        with closing(Kernel(':memory:')) as kernel:
            rows = run.collect(self.db, kernel, dispatch, exp.STUDY)
            self.assertEqual(len(kernel.list_topics()), 72)
            self.assertEqual(sum(run.charged(r) for r in rows),
                             kernel.db.execute('SELECT SUM(cost) FROM messages').fetchone()[0])
        return rows

    def test_full_replay_and_isolation_across_studies(self):
        rows = self.collect(response)
        self.assertEqual(len(rows), 432)
        self.assertEqual(rows, self.collect())
        audit.validate(rows, exp.STUDY)
        for study in (run.ORIGINAL, exp.PROBE):
            with self.assertRaisesRegex(ValueError, 'protocol mismatch'):
                run.read_design(self.db, study)
        rows[0]['answer']['reason'] = 'unapproved text'
        with self.assertRaisesRegex(ValueError, 'priority'):
            audit.export_turns(rows, exp.STUDY)
        self.db.execute('UPDATE turns SET request_hash=? WHERE rowid=130', ('tampering',))
        with self.assertRaisesRegex(ValueError, 'no replay'):
            self.collect()

    def test_a_failed_first_vote_skips_only_its_four_children(self):
        def reject(name, msg, row, **kwargs):
            valid = response(name, msg, row, **kwargs)
            payload = json.loads(msg[1]['content'])
            independent = 'your_initial_ballot' not in payload and 'additional_source' not in payload
            return 'bad' if independent and name == exp.SEATS[0] else valid
        rows = self.collect(reject)
        self.assertEqual(Counter(r['status'] for r in rows), dict(invalid=12, skipped=48, ok=372))
        self.assertEqual(sum(run.charged(r) for r in rows), 384)
        self.assertTrue(all(r['status'] == 'ok' for r in rows if r['arm'] == 'pooled'))
        audit.validate(rows, exp.STUDY)
        self.assertEqual(rows, self.collect())
        skipped = next(r for r in rows if r['status'] == 'skipped')
        skipped.update(status='ok', answer=vote(), attempted=True)
        with self.assertRaisesRegex(ValueError, 'extra review'):
            audit.validate(rows, exp.STUDY)

    def test_only_one_valid_first_vote_still_allows_independent_poll(self):
        self.assertFalse(exp.STUDY.eligible('private', exp.SEATS[0], {exp.SEATS[0]}))
        self.assertTrue(exp.STUDY.eligible('pooled', exp.SEATS[0], set()))
        self.assertTrue(exp.STUDY.eligible('first', exp.SEATS[0], set()))

    def test_price_window_pause_precedes_reservation_but_never_blocks_replay(self):
        zone = timezone(timedelta(hours=8))
        at = datetime(2026, 12, 30, 8, 56, 58, tzinfo=zone)
        for moment in (at, at.replace(hour=9), at.replace(hour=13), at.replace(hour=17)):
            with self.assertRaisesRegex(ValueError, 'pause'):
                exp.check_window(transport.DS, moment)
            exp.check_window(transport.LOCAL, moment)
        for moment in (at-timedelta(seconds=1), at.replace(hour=12), at.replace(hour=18),
                       datetime(2027, 1, 2, 10, tzinfo=zone)):
            exp.check_window(transport.DS, moment)
        guarded = replace(exp.STUDY, before_reservation=lambda s: exp.check_window(s, at))
        args = (self.db, 'fixed-slot', transport.DS, [], 'fixed', response)
        with self.assertRaisesRegex(ValueError, 'pause'):
            run.turn(*args, guarded)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM turns').fetchone()[0], 0)
        original = run.turn(*args, exp.STUDY)
        self.assertEqual(run.turn(*args, guarded), original)
