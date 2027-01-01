"""Prospective decisions, actual second dispatches, expert citations and crash recovery."""
from collections import Counter
from contextlib import closing, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples import civic_audit, civic_run, revote_design as design, revote_run as study
from examples.civic_cases import SEATS, canonical
from examples.evidence_run import parse
from open_roundtable.core import Kernel

OFFLINE = replace(design.STUDY, before_reservation=None)


def accepted(vote='A', facts='TUF'):
    return canonical(dict(vote=vote, q1=facts[0], q2=facts[1], q3=facts[2], reason='reach'))


def ballots(votes):
    return {seat: parse(accepted(vote)) for seat, vote in zip(SEATS, votes)}


class ProspectiveDesign(unittest.TestCase):
    def test_gate_uses_only_first_vote_and_keeps_threshold(self):
        for pattern, full, selective, outcome in (
                ('', False, False, 'incomplete'), ('A', False, False, 'incomplete'),
                ('AA', True, True, 'incomplete'), ('AAABB', True, True, 'incomplete'),
                ('AAABBB', True, True, 'tie'), ('AAAA', True, False, 'A'),
                ('BBBBB', True, False, 'B'), ('ABBBBA', True, False, 'B')):
            first = ballots(pattern)
            self.assertEqual(design.gate(first), dict(A=pattern.count('A'), B=pattern.count('B'),
                             valid=len(pattern), full=full, selective=selective, decision=outcome))
            self.assertEqual(design.gate(first), design.gate({s: {'vote': v['vote']} for s, v in first.items()}))
        with self.assertRaises(ValueError):
            design.gate({'unlisted': {'vote': 'A'}})

    def test_counterbalance_and_numeric_keys(self):
        rows = list(design.plan())
        self.assertEqual(len(rows), 24)
        self.assertEqual(design.design()['maximum_model_calls'], 432)
        self.assertEqual(design.design()['credits_per_path'], 12)
        for case in design.CASES:
            pair = [b.condition for _, b, _, _ in rows[::2] if b.case == case]
            self.assertEqual(Counter(pair), {'split': 2, 'ready': 2})
            for condition in design.CONDITIONS:
                group = [(r, b, seats, arms) for r, b, seats, arms in rows
                         if b.case == case and b.condition == condition]
                self.assertEqual(Counter(a[1] for _, _, _, a in group), {'full': 2, 'selective': 2})
                for seat in SEATS:
                    self.assertEqual(Counter(design.side(case, r, seat) for r, *_ in group), {'A': 2, 'B': 2})
            data = design.calculate(case)
            a, b = (data['records'][k]['target_count'] for k in 'AB')
            checks = {'languages': (a >= 1320, b > 1300, b > a),
                      'repairs': (a >= 1080, b > 1080, a > b),
                      'swimming': (a > 1250, b < 1050, a > b)}
            self.assertEqual(''.join('T' if c else 'F' for c in checks[case.name]), design.KEYS[case.name])
            self.assertNotIn('facts', data)
            data['records']['A']['target_count'] += 1
            with self.assertRaises(ValueError):
                design.check_note(case, data)
            with self.assertRaises(ValueError):
                design.calculate(replace(case, unit='another unit'))

    def test_only_projected_cards_and_anonymous_initial_choices(self):
        for repeat, block, seats, _ in design.plan():
            first = ballots('AAABBB')
            for name in seats:
                msg = design.messages(block, repeat, 'first', name, first)
                payload = json.loads(msg[1]['content'])
                visible = design.side(block.case, repeat, name) if block.condition == 'split' else 'AB'
                self.assertEqual(set(payload['source_cards']), set(visible))
                self.assertNotIn('your_initial_ballot', payload)
                self.assertNotIn('anonymous_initial_preferences', payload)
                two = design.messages(block, repeat, 'selective', name, first)
                self.assertEqual(two, design.messages(block, repeat, 'full', name, first))
                info = json.loads(two[1]['content'])
                self.assertEqual(set(info['source_cards']), set('AB'))
                self.assertEqual(len(info['anonymous_initial_preferences']), 5)
                self.assertTrue(all(set(p) == {'vote', 'reason'} for p in info['anonymous_initial_preferences']))
                self.assertTrue(all(s not in canonical(two) for s in SEATS))
                self.assertNotIn(design.KEYS[block.case.name], canonical(two))
        with self.assertRaisesRegex(ValueError, 'unfunded'):
            design.messages(block, repeat, 'selective', SEATS[0], ballots('AAAABB'))

    def test_registration_is_exclusive_and_a_change_blocks_live_mode(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)/'registration.json'
            info = study.freeze(p)
            self.assertEqual(study.read_registration(p, live=True), info)
            with self.assertRaises(FileExistsError):
                study.freeze(p)
            info['modules_sha256_lf']['revote_run'] = 'changed'
            p.write_text(json.dumps(info), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'changed'):
                study.read_registration(p, live=True)


class LiveJournal(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.record = study.freeze(self.folder/'registration.json')
        self.db = sqlite3.connect(self.folder/'receipts.sqlite3')
        self.addCleanup(self.db.close)
        study.initialize(self.db, 'test-local', self.record)
        self.calls = []
        self.fail = None

    def dispatch(self, name, prompt, row, **kw):
        slot, = self.db.execute('SELECT slot FROM turns WHERE receipt IS NULL').fetchone()
        r, issue, arm, member = slot.split('/')
        if member != name or slot in self.calls:
            raise AssertionError('dispatch mismatch')
        self.calls.append(slot)
        row.update(attempted=True)
        if self.fail == 'crash':
            raise KeyboardInterrupt
        if self.fail == 'timeout':
            self.fail = None
            raise study.transport.Stop('transport_error')
        row.update(input=17, output=19, total=36)
        if arm == 'first':
            return accepted('A' if issue.endswith('ready') or SEATS.index(member) < 3 else 'B')
        if arm == 'selective':
            return accepted('B', 'TTF')
        return accepted('A', 'FTT')

    def collect(self):
        with closing(Kernel(':memory:')) as kernel, redirect_stdout(StringIO()):
            rows = study.collect(self.db, kernel, self.record, self.dispatch, study=OFFLINE)
            with closing(sqlite3.connect(self.folder/'ledger.sqlite3')) as target:
                kernel.db.backup(target)
            return rows

    def test_committed_trigger_precedes_live_branch_and_skipped_review_costs_nothing(self):
        seen = []
        initial = self.dispatch

        def watch(name, prompt, row, **kw):
            if 'your_initial_ballot' in prompt[1]['content']:
                with closing(civic_audit.read_only(self.folder/'receipts.sqlite3')) as other:
                    slot = other.execute('SELECT slot FROM turns WHERE receipt IS NULL').fetchone()[0]
                    r, issue, arm, _ = slot.split('/')
                    snap = other.execute('SELECT snapshot FROM gates WHERE block=?', (r+'/'+issue,)).fetchone()
                    seen.append(bool(snap and json.loads(snap[0])[arm]))
            return initial(name, prompt, row, **kw)
        self.dispatch = watch
        with patch.object(study, 'calculate', wraps=study.calculate) as compute:
            rows = self.collect()
            self.assertEqual(compute.call_count, 3)
        self.assertEqual(len(seen), 216)
        self.assertTrue(all(seen))
        self.assertEqual(len(rows), 432)
        self.assertEqual(len(self.calls), 360)
        self.assertEqual(len(set(self.calls)), 360)
        self.assertEqual(sum(r['status'] == 'skipped' for r in rows), 72)
        self.assertEqual({r['answer']['vote'] for r in rows if r['arm']=='selective' and 'answer' in r}, {'B'})
        with (patch.object(study.transport, '_read', side_effect=AssertionError),
              patch.object(study, 'calculate', side_effect=AssertionError)):
            recovered, timing = study.replay(self.folder, self.record)
            self.assertEqual(study.progress(self.folder, self.record)['gates'], 24)
        self.assertEqual(recovered, rows)
        self.assertEqual(set(timing), set(design.KEYS))
        with closing(sqlite3.connect(self.folder/'ledger.sqlite3')) as db:
            self.assertEqual(db.execute('SELECT sum(cost) FROM messages').fetchone(), (363,))
            self.assertEqual(db.execute('SELECT count(*) FROM citations').fetchone(), (60,))
            db.execute('DELETE FROM citations WHERE rowid=(SELECT min(rowid) FROM citations)')
            db.commit()
        with self.assertRaisesRegex(ValueError, 'ledger differs'):
            study.replay(self.folder, self.record)

    def test_dispatch_uncertain_never_repeated(self):
        self.fail = 'crash'
        with self.assertRaises(KeyboardInterrupt):
            self.collect()
        self.assertIsNotNone(study.progress(self.folder, self.record)['reserved'])
        with self.assertRaisesRegex(ValueError, 'uncertain dispatch'):
            self.collect()
        with patch.object(civic_run, 'preflight', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, 'uncertain dispatch'):
                study.live(self.folder, True, self.record)
        self.assertEqual(len(self.calls), 1)

    def test_recorded_timeout_retained_on_resume_and_gate_tampering_detected(self):
        self.fail = 'timeout'
        with self.assertRaisesRegex(ValueError, 'inspect'):
            self.collect()
        with patch.object(study, 'calculate', wraps=study.calculate) as compute:
            rows = self.collect()
            self.assertEqual(compute.call_count, 2)
        self.assertEqual(rows[0]['status'], 'transport_error')
        self.assertEqual(self.calls.count(self.calls[0]), 1)
        self.assertEqual(rows[6]['status'], 'skipped')
        self.assertEqual(rows[12]['status'], 'skipped')
        self.assertEqual(study.replay(self.folder, self.record)[0], rows)
        with self.db:
            self.db.execute('UPDATE gates SET cutoff=cutoff+1')
        with self.assertRaisesRegex(ValueError, 'changed trigger'):
            study.replay(self.folder, self.record)

    def test_bad_source_rejected_before_more_calls(self):
        self.fail = 'timeout'
        with self.assertRaises(ValueError):
            self.collect()
        with self.db:
            self.db.execute("UPDATE sources SET body='{}'")
        with self.assertRaisesRegex(ValueError, 'unbound'):
            self.collect()
        self.assertEqual(len(self.calls), 1)

    def test_late_gate_blocked_before_resume_preflight(self):
        fake = self.dispatch

        def stop_after_poll(name, prompt, row, **options):
            if len(self.calls) == len(SEATS):
                self.fail = 'timeout'
            return fake(name, prompt, row, **options)
        self.dispatch = stop_after_poll
        with self.assertRaisesRegex(ValueError, 'inspect'):
            self.collect()
        current = study.progress(self.folder, self.record)
        self.assertEqual((current['recorded'], current['gates'], current['triggered']), (7, 1, 1))
        with self.db:
            self.db.execute("UPDATE gates SET created='2099-12-31T00:00:00.000+00:00'")
        with patch.object(civic_run, 'preflight', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, 'late or changed'):
                study.live(self.folder, True, self.record)
        self.assertEqual(len(self.calls), 7)

    def test_malformed_choices_cannot_buy_a_second_poll(self):
        def wrong(name, prompt, row, **options):
            row.update(attempted=True, input=2, output=3)
            self.calls.append(name)
            return 'unusable reply'
        self.dispatch = wrong
        rows = self.collect()
        self.assertEqual(len(self.calls), 144)
        self.assertEqual(sum(map(civic_run.charged, rows)), 144)
        self.assertEqual(Counter(r['status'] for r in rows), {'invalid': 144, 'skipped': 288})
        self.assertEqual(study.progress(self.folder, self.record)['triggered'], 0)
        with closing(sqlite3.connect(self.folder/'ledger.sqlite3')) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM citations').fetchone(), (24,))
