"""The priority check is conditional, separately registered and uses the original sources."""
from collections import Counter
from contextlib import closing, redirect_stdout
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples import revote_priorities as study, revote_run as parent
from examples import revote_report as report, revote_verify, revote_view
from examples.civic_cases import SEATS, canonical
from open_roundtable.core import Kernel


def ballot(vote):
    return canonical(dict(vote=vote, q1='T', q2='F', q3='U', reason='reach'))


class PriorityChecks(unittest.TestCase):
    def test_order_and_emphasis_alternate_without_revealing_assignments(self):
        cases = Counter()
        roles = {case: {s: set() for s in SEATS} for case in study.CASES}
        for rep, b, seats, arms in study.plan():
            cases[b.case, arms[1]] += 1
            self.assertEqual(len({s for s in seats}), 6)
            first = {s: study.STUDY.parse(ballot('A' if i < 3 else 'B')) for i, s in enumerate(seats)}
            self.assertEqual(Counter(study.emphasis(b.case, rep, s) for s in seats), {'reach': 3, 'equity': 3})
            for s in seats:
                key = study.emphasis(b.case, rep, s)
                roles[b.case][s].add(key)
                left, right = (study.messages(b, rep, a, s, first) for a in arms[1:])
                self.assertEqual(left, right)
                for a in arms:
                    text = study.messages(b, rep, a, s, first)
                    before = study.base.messages(b, rep, a, s, first)
                    payload = json.loads(text[1]['content'])
                    self.assertEqual(payload.pop('service_priority'), study.EMPHASIS[key]+study.REMINDER)
                    self.assertEqual(json.loads(before[1]['content']), payload)
                    self.assertFalse(any(t in text[1]['content'] for t in SEATS))
                    self.assertEqual(set(payload['source_cards']), set('AB'))
        self.assertEqual(len(cases), 4)
        self.assertTrue(all(v == 1 for v in cases.values()))
        self.assertTrue(all(values == {'reach', 'equity'} for c in roles.values() for values in c.values()))

    def test_qualification_includes_the_boundary_and_physical_limit(self):
        def panels(n):
            return [SimpleNamespace(trigger=dict(selective=i<n),
                                    rows=[dict(member=s, attempted=True) for s in SEATS]*(2+int(i<n)))
                    for i in range(24)]
        study.qualify(panels(3))
        for group in (panels(0)[:-1], panels(4)):
            with self.assertRaises(ValueError):
                study.qualify(group)
        too_many = panels(3)
        too_many[0].rows.append(dict(member=SEATS[0], attempted=True))
        with self.assertRaises(ValueError):
            study.qualify(too_many)

    def test_original_ledger_unchanged_and_dual_review_validated(self):
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()), patch('socket.socket.connect', side_effect=AssertionError):
            root = Path(temp)
            source = root/'source'
            source.mkdir()
            folder = root/'extra'
            parent_plan = parent.read_registration()
            plan = study.freeze(root/'extra.json', parent_plan)
            self.assertEqual(study.registered(parent_plan, root/'extra.json'), plan)

            def agree(name, prompt, row, **kw):
                row.update(attempted=True, input=11, output=9, total=20)
                return ballot('A')

            original = source/'ledger.sqlite3'
            with (closing(sqlite3.connect(source/'receipts.sqlite3')) as db,
                  closing(Kernel(':memory:')) as k, closing(sqlite3.connect(original)) as target):
                parent.initialize(db, 'model-for-test', parent_plan)
                main = parent.collect(db, k, parent_plan, agree, study=replace(parent.STUDY, before_reservation=None))
                k.db.backup(target)
            old = sha256(original.read_bytes()).digest()
            calls = []

            def respond(name, prompt, row, **kw):
                calls.append(name)
                row.update(attempted=True, input=14, output=9, total=23)
                if 'your_initial_ballot' in prompt[1]['content']:
                    return ballot('B')
                return ballot('A' if SEATS.index(name) < 3 else 'B')

            # collect() binds its reservation callback at import. Give both the preflight
            # and the saved callback the same off-peak time, regardless of the host clock.
            with (patch.object(study.evidence_run, 'datetime') as clock,
                  patch.object(study.run, 'preflight', return_value='model-for-test'),
                  patch.object(study.primary.transport, 'request', side_effect=respond)):
                clock.now.side_effect = lambda zone: datetime(2027, 1, 1, 21, tzinfo=zone)
                rows, _, _ = study.execute(folder, source, parent_plan, plan, live=True)
                self.assertGreater(clock.now.call_count, 1)
                with self.assertRaises(ValueError):
                    study.execute(folder, source, parent_plan, plan, live=True, resume=True)
            self.assertEqual(len(calls), 72)
            self.assertTrue(all(x.trigger['selective'] for x in study.panels(rows)))
            self.assertEqual(sha256(original.read_bytes()).digest(), old)
            self.assertEqual(study.execute(folder, source, parent_plan, plan)[0], rows)
            panels = study.trials(main)
            timing = dict(source_ns={c.name: 1 for c in study.base.CASES}, span_ms=2000)
            exports = report.published(panels, timing, parent_plan)
            extras = study.panels(rows)
            more = report.published(extras, dict(source_ns={}, span_ms=500), plan, study=study.STUDY)
            exports.update(more)
            exports['revote_registration.json'] = json.dumps(parent_plan)
            exports['revote_priority_registration.json'] = json.dumps(plan)
            for name, text in exports.items():
                (root/name).write_text(text, encoding='utf8')
            self.assertEqual(revote_verify.verify(root, priority=True)[1]['calls'], 72)
            reread, outputs = report.priority_export(panels, parent_plan, root)
            data = report.results(panels, exports)
            check = report.priority_results(panels, reread, outputs)
            data['priority_check'] = check
            self.assertEqual(check['combined_physical']['calls'], 360)
            self.assertEqual(check['usage']['expert_credits'], 0)
            self.assertEqual(check['usage']['citations'], 12)
            self.assertEqual(check['alignment']['full'], dict(matched=24, reason=12, vote=12))
            self.assertIn('Separate exploratory', report.markdown(data))
            self.assertIn('优先级冲突', report.markdown(data, 'zh'))
            page = revote_view.render(panels, data['usage'], extra=reread, check=check)
            self.assertIn('"roles":', page)
            self.assertNotIn('model-for-test', page)
            exports.update({'index.html': page, 'summary.md': report.markdown(data), 'summary.json': json.dumps(data)})
            revote_view.bundle(root/'report.zip', exports)
            with closing(sqlite3.connect(folder/'ledger.sqlite3')) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM citations').fetchone()[0], 60)
                self.assertEqual(db.execute("SELECT count(*) FROM topics WHERE title LIKE 'Calculation / %'").fetchone()[0], 3)
                self.assertEqual(db.execute('SELECT sum(cost) FROM messages').fetchone()[0], 288+3+72)
            with closing(sqlite3.connect(folder/'receipts.sqlite3')) as db:
                db.execute("UPDATE gates SET created='2999-01-01'")
                db.commit()
                with self.assertRaisesRegex(ValueError, 'late'):
                    study.inspect(db, plan)
