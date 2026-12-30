"""No live API, model or private journal needed."""
from contextlib import closing, redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
import sqlite3
import tempfile
import unittest

from examples import civic_cases as cases, civic_run as run
from examples import civic_audit as audit, civic_compare as analysis
from examples import civic_report as report, civic_view as view
from examples import civic_format as formats
from tests.test_civic_run import fake, vote


class ScoringTests(unittest.TestCase):
    def test_three_fact_states_and_two_vote_directions(self):
        old = {'x': vote('A', 'FTU'), 'y': vote('B', 'TTU'), 'z': vote('B', 'FFU')}
        new = {'x': vote('B', 'TFF'), 'y': vote('A', 'UTT'), 'z': vote('B', 'FUU')}
        # x wrong→correct, correct→wrong, unknown→correct.
        # y correct→unknown, correct→correct, unknown→wrong.
        # z wrong→wrong, wrong→unknown, unknown→unknown.
        result = analysis.moves(old, new, 'TTF', old)
        for pair in ('AB', 'BA', 'BB', 'CC', 'CW', 'CU', 'WC', 'WW', 'WU', 'UC', 'UW', 'UU'):
            self.assertEqual(result[pair], 1, pair)
        self.assertEqual(result['changes'], 2)
        self.assertEqual(result['correct'], 3)
        self.assertEqual(result['wrong'], 3)
        self.assertEqual(result['unknown'], 3)

    def test_quorum_resolution_is_not_fact_correction(self):
        def score(c, w, p):
            return dict(correct=c, wrong=w, pending=p, matched=6)
        scores = dict(first=score(15, 0, 1), private=score(15, 0, 1), peers=score(15, 0, 0))
        self.assertEqual(analysis.signal(scores), 'resolution')
        scores['peers'] = score(16, 0, 0)
        self.assertEqual(analysis.signal(scores), 'both')
        scores['first'] = score(15, 0, 0)
        self.assertEqual(analysis.signal(scores), 'information')
        scores['peers'] = score(16, 1, 0)
        self.assertEqual(analysis.signal(scores), 'loss')
        scores['peers']['matched'] = 5
        self.assertEqual(analysis.signal(scores), 'partial')

    def test_matched_denominator_and_trigger(self):
        rows = []
        for arm in cases.ARMS:
            for i, seat in enumerate(cases.SEATS):
                if arm == 'private' and i == 0:
                    continue
                v = 'A' if i < 3 else 'B'
                rows.append(dict(member=seat, arm=arm, answer=vote(v, 'FTF' if i == 0 else 'TTF')))
        panel = analysis.Trial(cases.ISSUES[0], 1, rows)
        self.assertEqual(panel.score('first')['matched'], 5)
        self.assertEqual(panel.score('first')['wrong'], 0)
        self.assertEqual(panel.counts('first')['all_wrong'], 1)
        self.assertEqual(panel.counts('private')['pair_matched'], 5)
        self.assertEqual(panel.counts('peers')['pair_matched'], 6)
        self.assertEqual(panel.decisions, dict(first='tie', private='incomplete', peers='tie'))
        self.assertEqual(panel.choose('fact_disagreement'), 'peers')
        self.assertEqual(panel.choose('tie'), 'peers')
        self.assertEqual(panel.choose('distributed'), 'first')

    def test_do_not_invent_money_or_count_cache_twice(self):
        work = analysis.work([
            dict(member=cases.DS, input=200, cached=100, output=100, attempted=True, ms=24),
            dict(member=cases.SEATS[0], wallet_delta_usd='0.00008001', attempted=True, ms=39),
            dict(member=cases.LOCAL, input=45, output=513, attempted=True, ms=99),
        ])
        self.assertEqual(work['calls'], 3)
        self.assertEqual(work['credits'], 2)
        self.assertEqual(work['missing_usage'], 1)
        self.assertEqual(work['tokens'], 858)
        self.assertEqual(work['wallet_delta_usd'], '0.00008001')
        self.assertEqual(work['direct_estimate_cny'], '0.000502')
        self.assertEqual(work['over_limit'], 1)
        self.assertIsNone(analysis.work([])['direct_estimate_cny'])
        self.assertIsNone(analysis.work([])['wallet_delta_usd'])

    def test_testimony_excludes_self_and_unknowns(self):
        issue = cases.ISSUES[-2]
        rows = [dict(member=cases.SEATS[i], arm=arm, answer=vote('A', text))
                for arm in cases.ARMS for i, text in enumerate(('FUU', 'TTU'))]
        panel = analysis.Trial(issue, 1, rows)
        evidence = analysis.fact_groups([panel], surveys=False)
        self.assertEqual(evidence['wrong_only']['first']['correct'], 1)
        self.assertEqual(evidence['correct_only']['first']['wrong'], 1)
        self.assertEqual(evidence['silent']['first']['unknown'], 2)
        source = analysis.fact_groups([panel], surveys=True)
        self.assertEqual(source['own']['first']['correct'], 2)
        self.assertEqual(source['both']['peers']['unknown'], 2)

    def test_four_vote_rule_in_matched_sensitivity(self):
        rows = [dict(member=s, arm=arm, attempted=True, answer=vote(), ms=10)
                for arm in cases.ARMS for s in (cases.SEATS[:3] if arm=='private' else cases.SEATS)]
        panel = analysis.Trial(cases.ISSUES[0], 1, rows)
        result = analysis.aggregate([panel], 'peers')
        self.assertEqual(result['pending'], 0)
        self.assertEqual(result['pending_on_common'], 1)

    def test_output_overrun_removes_one_triplet_but_never_refunds_work(self):
        rows = [dict(member=s, arm=arm, attempted=True, answer=vote(), ms=1,
                     input=21, output=513 if arm=='peers' and i==0 else 512)
                for arm in cases.ARMS for i, s in enumerate(cases.SEATS)]
        panel = analysis.Trial(cases.ISSUES[0], 1, rows)
        bounded = analysis.within_request_limit([panel])
        self.assertEqual([s['matched'] for s in bounded.values()], [5, 5, 5])
        self.assertEqual(analysis.work(rows)['credits'], 18)
        self.assertEqual(panel.score('peers')['matched'], 6)


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.folder = Path(directory.name)
        with (closing(sqlite3.connect(':memory:')) as db,
              closing(run.Kernel(':memory:')) as kernel,
              redirect_stdout(io.StringIO())):
            run.initialize(db, 'fixed')
            cls.rows = run.collect(db, kernel, fake)
            for origin, name in ((db, 'receipts'), (kernel.db, 'ledger')):
                with closing(sqlite3.connect(cls.folder / (name + '.sqlite3'))) as saved:
                    origin.backup(saved)

    def test_shared_cost_and_export_round_trip(self):
        path = self.folder / 'turns.csv'
        text = audit.export_turns(self.rows)
        self.assertNotIn('income', text)
        path.write_text(text, encoding='utf8')
        summary = analysis.summary(audit.read_turns(path))
        self.assertEqual(summary, analysis.summary(self.rows))
        self.assertEqual(summary['physical']['calls'], 324)
        self.assertEqual(summary['paths']['private']['calls'], 216)
        self.assertEqual(summary['paths']['first']['credits'], 108)
        self.assertEqual(summary['paths']['peers']['credits'], 216)
        self.assertEqual(summary['routes']['distributed']['calls'], 144)
        self.assertEqual(summary['phases']['private']['calls'], 108)
        self.assertEqual(summary['private_to_peers']['changes'], 0)
        self.assertEqual(summary['physical']['tokens'],
                         sum(s['tokens'] for s in summary['phases'].values()))
        for item in summary['paths'].values():
            self.assertEqual(item['correct']+item['wrong']+item['unknown'], 3*item['matched'])
            self.assertEqual(item['pending'], item['ties']+item['incomplete'])

    def test_viewer_and_metrics_keep_reasons_private_by_default(self):
        text = view.render(self.rows)
        self.assertNotIn('Some riders would save', text)
        self.assertIn('Some riders would save', view.render(self.rows, include_arguments=True))
        self.assertIn('default-src', text)
        self.assertNotIn('src="https://', text)
        self.assertNotIn('__CIVIC_DATA__', text)
        exports = report.files(self.rows)
        self.assertEqual(len(exports['civic_metrics.csv'].splitlines()), 55)
        self.assertTrue(all('Some riders would save' not in v for v in exports.values()))

    def test_local_diagnostic_frozen_pair_inputs(self):
        requests = list(formats.requests(self.rows))
        self.assertEqual(len(requests), 108)
        for index in range(0, len(requests), 2):
            (tag, one), (other, two) = requests[index:index+2]
            self.assertEqual(one.pop('format'), 'json' if index % 4 == 0 else formats.SCHEMA)
            self.assertNotEqual(tag['variant'], other['variant'])
            two.pop('format')
            self.assertEqual(one, two)
            self.assertEqual(one['model'], cases.LOCAL)
        result = dict(model=cases.LOCAL, done=True, done_reason='stop', message={'content':'{}'})
        self.assertEqual(formats.classify(result), 'field_set')

    def test_replay_and_tamper_detection(self):
        self.assertEqual(audit.replay(self.folder), self.rows)
        with closing(sqlite3.connect(self.folder / 'ledger.sqlite3')) as db:
            db.execute('UPDATE messages SET cost=0 WHERE id=1')
            db.commit()
        with self.assertRaisesRegex(ValueError, 'ledger mismatch'):
            audit.replay(self.folder)

    def test_missing_or_contaminated_export(self):
        for rows in (self.rows[:-1], self.rows[::-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                audit.export_turns(rows)
        for change in (dict(wallet_delta_usd='nan'), dict(ms=-1), dict(total=0),
                       dict(status='skipped'), dict(member='other'), dict(returned_model='other'),
                       dict(status='=formula'), dict(attempted=False)):
            rows = deepcopy(self.rows)
            rows[0].update(change)
            with self.assertRaises(ValueError):
                audit.export_turns(rows)
