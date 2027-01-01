"""Advisory evidence routing must never fabricate a fact, a ballot or a debit."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from open_roundtable.evidence import Comparison, advise


def inputs(votes='AAABBB'):
    roster = tuple('abcdef')
    return dict(roster=roster, counts={'A': 1080, 'B': 1080},
                claims=(Comparison('A', '>=', 1080), Comparison('B', '>', 1080),
                        Comparison('A', '>', 'B')),
                visible={seat: ('A', 'B') for seat in roster},
                ballots={s: dict(vote=v, facts='TFF') for s, v in zip(roster, votes)},
                calls_left=6, credits_left=6)


class AdvisoryChecks(TestCase):
    def test_strict_boundaries_zero_and_missing(self):
        for op, value in [('>', 'F'), ('>=', 'T'), ('==', 'T'), ('<', 'F'), ('<=', 'T')]:
            claim = Comparison('x', op, 0)
            self.assertEqual(claim.check({'x': 0}), value)
            self.assertEqual(claim.check({}), 'U')
        self.assertEqual(Comparison('x', '>', 'y').check({'x': 0}), 'U')
        for bad in (False, -1, 1.0, ''):
            with self.assertRaises(ValueError):
                Comparison('x', '<', bad)
            with self.assertRaises(ValueError):
                Comparison('x', '>', 1).check({'x': bad})
        with self.assertRaises(ValueError):
            Comparison('x', 'or True', 1)

    def test_agreeing_guess_still_needs_evidence(self):
        data = inputs('AAAAAA')
        data['visible']['a'] = ('A',)
        data['ballots']['b']['facts'] = 'TTU'
        old = deepcopy(data)
        result = advise(**data)
        self.assertEqual(result['majority'], 'A')
        self.assertEqual(result['evidence'], 'share')
        self.assertEqual(result['missing_by_member'], {'a': ['B']})
        self.assertEqual(result['preference'], 'settled')
        self.assertEqual(result['checks']['a'], 'TUU')
        self.assertEqual(result['counts']['unsupported_definite'], 2)
        self.assertEqual(result['counts']['supported_wrong'], 1)
        self.assertEqual(result['counts']['supported_unknown'], 1)
        self.assertEqual(result['calls_proposed'], 0)
        self.assertEqual(data, old)

    def test_organizer_cannot_share_an_unavailable_source(self):
        data = inputs()
        del data['counts']['B']
        data['visible'] = {k: ['A'] for k in data['visible']}
        data['ballots']['b']['facts'] = 'TUU'
        result = advise(**data)
        self.assertEqual(result['unavailable'], ['B'])
        self.assertEqual(result['evidence'], 'request')
        self.assertEqual(result['preference'], 'await_evidence')
        self.assertEqual(result['counts']['unsupported_unknown'], 2)
        self.assertEqual(result['calls_proposed'], 0)
        data['counts']['B'] = 1080
        self.assertEqual(advise(**data)['evidence'], 'share')
        self.assertEqual(advise(**data)['preference'], 'await_evidence')

    def test_only_preferences_can_request_a_poll_and_no_minority_quorum(self):
        for votes, action, calls in [('AAABBB', 'review', 6), ('AAABB', 'review', 5),
                                     ('AAAA', 'settled', 0), ('AAB', 'await_voters', 0),
                                     ('', 'await_voters', 0)]:
            result = advise(**inputs(votes))
            self.assertEqual((result['preference'], result['calls_proposed']), (action, calls))
            self.assertEqual(result['missing_votes'], 6-len(votes))
            self.assertEqual(result['threshold'], 4)
        data = inputs('AAAABB')
        for ballot in data['ballots'].values():
            ballot['facts'] = 'FTT'
        self.assertEqual(advise(**data)['calls_proposed'], 0)
        self.assertEqual(advise(**data)['counts']['supported_wrong'], 18)
        for k in ('credits_left', 'calls_left'):
            data = inputs()
            data[k] = 5
            result = advise(**data)
            self.assertEqual((result['preference'], result['calls_proposed']), ('budget', 0))

    def test_invalid_inputs_fail_closed(self):
        data = inputs()
        for override in ({'roster': ('a', 'a')}, {'roster': ()}, {'credits_left': True},
                         {'calls_left': -1}, {'visible': {}}, {'counts': {'B': 1}},
                         {'visible': {**data['visible'], 'a': ['Z']}},
                         {'ballots': {'z': {'vote': 'A', 'facts': 'UUU'}}},
                         {'ballots': {'b': {'vote': 'A', 'facts': 'TT'}}},
                         {'ballots': {'a': {'vote': 'C', 'facts': 'TFF'}}},
                         {'claims': ()}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                advise(**{**data, **override})


class EvidenceReplay(TestCase):
    def test_existing_ballots_offline_and_three_distinct_sources(self):
        from examples import evidence_route
        with TemporaryDirectory() as tmp, patch('socket.socket.connect', side_effect=AssertionError):
            target = Path(tmp)/'replay.sqlite3'
            report = evidence_route.replay(target)
            with self.assertRaises(FileExistsError):
                evidence_route.replay(target)
            with closing(sqlite3.connect(target)) as db:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(), ('ok',))
                self.assertEqual(db.execute('SELECT count(*) FROM citations').fetchone()[0], 24)
                self.assertEqual(db.execute('SELECT count(DISTINCT source) FROM citations').fetchone()[0], 3)
                self.assertEqual(db.execute('SELECT sum(cost) FROM messages').fetchone()[0], 147)
                self.assertEqual(db.execute('SELECT count(*) FROM evidence_advice').fetchone()[0], 24)
        self.assertEqual(report['new_model_calls'], 0)
        self.assertEqual(report['original_first_calls'], 144)
        self.assertEqual(len(report['polls']), 24)
        split, ready = (report['conditions'][k] for k in ('split', 'ready'))
        self.assertEqual((split['share'], split['settled'], split['await_evidence']), (12, 11, 1))
        self.assertEqual((ready['review'], ready['calls_proposed']), (3, 18))
        self.assertEqual((split['unsupported_definite'], split['unsupported_unknown']), (13, 131))
        self.assertEqual((split['supported_wrong'], ready['supported_wrong']), (9, 11))
        self.assertEqual((split['supported_unknown'], ready['supported_unknown']), (8, 16))
        reviews = [r for r in report['polls'] if r['preference'] == 'review']
        self.assertEqual([r['issue'] for r in reviews], ['repairs']*3)
        self.assertTrue(all(r['counts']['supported_wrong'] == 0 for r in reviews))
        majority_errors = sum(r['counts']['supported_wrong'] for r in report['polls']
                              if r['condition'] == 'ready' and r['majority'])
        self.assertEqual(majority_errors, 11)

    def test_reject_future_answers_or_duplicate_members_before_opening_poll(self):
        from examples import evidence_route as e
        trials, _ = e.revote_report.read_public(e.revote_report.HERE, e.revote_run.read_registration())
        t = trials[0]
        original = t.polls['first']
        for rows in (t.polls['full'], original[:-1], original[:-1]+[original[0]],
                     [dict(original[0], repeat=9)]+original[1:]):
            with self.assertRaises(ValueError):
                e._one(None, None, t.repeat, t.block, rows)

    def test_replay_uses_no_review_content_and_preserves_ledger_identity(self):
        from examples import evidence_route as e
        trials, _ = e.revote_report.read_public(e.revote_report.HERE, e.revote_run.read_registration())
        originals = e.replay()
        for trial in trials:
            for key in tuple(trial.polls):
                if key != 'first':
                    trial.polls[key] = None
        with patch.object(e.revote_report, 'read_public', return_value=(trials, {})):
            self.assertEqual(e.replay(), originals)

    def test_expert_checks_use_input_numbers_not_the_stored_answer_key(self):
        from examples import evidence_route
        from examples import revote_design
        for case in revote_design.CASES:
            note = revote_design.calculate(case)
            with patch.dict(revote_design.KEYS, {case.name: 'UUU'}):
                checks = evidence_route.checked(case, note)
                self.assertNotIn('U', checks)
            self.assertEqual(checks, revote_design.KEYS[case.name])
            note['records']['A']['target_count'] += 1
            with self.assertRaises(ValueError):
                evidence_route.checked(case, note)
