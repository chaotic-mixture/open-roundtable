"""Verify local published tables, then recompute core totals without the experiment scorer."""
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from examples import civic_audit, evidence_citations, evidence_report, evidence_run

HERE = Path(__file__).resolve().parents[1]/'examples'
KEYS = {'shade': 'FTF', 'internet': 'TFT', 'meals': 'TFF'}
ARMS = ('first', 'private', 'facts', 'views', 'both', 'pooled')


def read(name):
    with (HERE/name).open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def independent(data, arm):
    """Use only the public turn columns, including all failed and skipped entries."""
    matched = set()
    for key in {(row['issue'], row['repeat'], row['member']) for row in data}:
        cohort = [r for r in data if (r['issue'], r['repeat'], r['member']) == key]
        if len(cohort) == 6 and all(r['status'] == 'ok' for r in cohort):
            matched.add(key)
    cover = ('first', arm) if arm not in ('first', 'pooled') else (arm,)
    costs = [r for r in data if r['arm'] in cover]
    votes = [r for r in data if r['arm'] == arm and r['status'] == 'ok']
    valid = [r for r in votes if (r['issue'], r['repeat'], r['member']) in matched]
    classified = Counter()
    for row in valid:
        for k, v in zip(KEYS[row['issue']], row['facts'], strict=True):
            classified['unknown' if v == 'U' else 'correct' if k == v else 'wrong'] += 1
    pending = 0
    for case in KEYS:
        for repeat in '1234':
            count = Counter(r['vote'] for r in votes if (r['issue'], r['repeat']) == (case, repeat))
            pending += max(count.values(), default=0) < 4
    return dict(matched=len(matched), correct=classified['correct'], wrong=classified['wrong'],
                unknown=classified['unknown'], pending=pending, missing=72-len(votes),
                calls=sum(int(r['attempted']) for r in costs),
                credits=sum(bool(r['input'] or r['output'] or r['vote']) for r in costs),
                tokens=sum(int(r['input'] or 0)+int(r['output'] or 0) for r in costs),
                ms=sum(int(r['ms']) for r in costs))


class Measurements(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read('evidence_turns.csv')
        cls.metrics = read('evidence_metrics.csv')
        cls.rows = civic_audit.read_turns(HERE/'evidence_turns.csv', evidence_run.STUDY)
        cls.probe = civic_audit.read_turns(HERE/'evidence_probe.csv', evidence_run.PROBE)

    def test_normalized_and_private_free_reproduction(self):
        with patch.object(evidence_run.transit_debate, '_read', side_effect=AssertionError('live access')):
            files = evidence_report.files(self.rows, self.probe)
            for name, value in files.items():
                if name.startswith('evidence_'):
                    self.assertEqual(value, (HERE/name).read_text(encoding='utf8'))
        self.assertEqual(len(self.data), 432)
        self.assertEqual(len(self.metrics), 72)
        self.assertEqual(len(self.probe), 6)
        self.assertEqual(len(read('evidence_comparisons.csv')), 84)
        self.assertEqual(sha256((HERE.parent/'docs'/'EVIDENCE_PROTOCOL.md').read_text(encoding='utf8').encode()).hexdigest(),
                         '342c3440195ecb800e3e71b7edd640d6140937b4bd406a821786931790fb8854')

    def test_continuity_with_published_checkpoint(self):
        snapshot = HERE/'evidence_checkpoint'
        old = (snapshot/'evidence_turns.csv').read_text(encoding='utf8')
        self.assertTrue((HERE/'evidence_turns.csv').read_text(encoding='utf8').startswith(old))
        for name in ('evidence_metrics.csv', 'evidence_comparisons.csv', 'evidence_probe.csv'):
            prefix = (snapshot/name).read_text(encoding='utf8')
            self.assertTrue((HERE/name).read_text(encoding='utf8').startswith(prefix))
        self.assertEqual(sha256(old.encode()).hexdigest(),
                         '76f7666de7e75cd6dd3650e04d2660a6c646724ac47f16c3b0d11ee89f0719c8')

    def test_independent_totals_and_physical_work(self):
        result = evidence_report.summary(self.rows)
        for arm in ARMS:
            expected = independent(self.data, arm)
            subset = [row for row in self.metrics if row['arm'] == arm]
            self.assertEqual(len(subset), 12)
            for key, count in expected.items():
                self.assertEqual(result['paths'][arm][key], count)
                self.assertEqual(sum(int(m[key]) for m in subset), count)
            for m in subset:
                self.assertLessEqual(int(m['credits']), int(m['calls']))
                self.assertLessEqual(int(m['calls']), 6 if arm in ('first', 'pooled') else 12)
        for key in ('calls', 'credits', 'tokens', 'input', 'output', 'missing_usage', 'ms'):
            self.assertEqual(result['physical'][key], sum(p[key] for p in result['phases'].values()))
            self.assertEqual(result['physical'][key],
                             sum(p[key] for p in result['paths'].values())-4*result['paths']['first'][key])
        available = [Decimal(r['wallet_delta_usd']) for r in self.data if r['wallet_delta_usd']]
        self.assertEqual(Decimal(result['physical']['wallet_delta_usd']), sum(available))
        direct = sum((Decimal(r['input'])-Decimal(r['cached']))+Decimal('0.02')*Decimal(r['cached'])+
                     Decimal(4)*Decimal(r['output']) for r in self.data if
                     r['member']=='deepseek-flash' and r['cached'] and r['input'] and r['output'])
        self.assertEqual(Decimal(result['physical']['direct_estimate_cny']), direct/1000000)

    def test_original_ballots_are_never_overwritten(self):
        replay = evidence_citations.run(self.rows)
        pooled = [m for m in self.metrics if m['arm'] == 'pooled']
        self.assertEqual(replay['expert_credits'], 3)
        self.assertEqual(replay['references'], 12)
        self.assertEqual(replay['replayed_credits'], sum(int(m['credits']) for m in pooled))
        self.assertEqual(replay['new_model_calls'], 0)
        self.assertEqual([p['decision'] for p in replay['trials']], [p['decision'] for p in pooled])
        for key in ('correct', 'wrong', 'unknown'):
            self.assertEqual(replay[key], sum(int(m['all_'+key]) for m in pooled))

    def test_reported_counts_and_costs(self):
        observed = evidence_report.summary(self.rows)
        self.assertEqual(observed['statuses'], dict(ok=410, invalid=7, skipped=8, transport_error=7))
        self.assertEqual(observed['paths']['first']['matched'], 60)
        self.assertEqual(observed['paths']['first']['complete'], 3)
        self.assertEqual(observed['within_limit']['first']['matched'], 47)
        self.assertEqual(observed['physical']['over_limit'], 81)
        self.assertEqual(observed['physical']['missing_usage'], 7)
        self.assertTrue(all(c['repeatable'] is False for group in observed['topics'].values()
                            for c in group['comparisons'].values()))
        self.assertEqual([observed['paths'][a]['correct'] for a in ARMS], [66, 63, 146, 58, 147, 149])
        self.assertEqual([observed['paths'][a]['wrong'] for a in ARMS], [12, 14, 20, 18, 17, 18])
        self.assertEqual([observed['paths'][a]['pending'] for a in ARMS], [6, 7, 2, 4, 2, 0])
        self.assertEqual([observed['physical'][k] for k in ('calls','credits','tokens')], [424, 417, 594905])

    def test_exploratory_replay_can_be_rebuilt_from_the_initial_vote_counts(self):
        cases = [r for r in self.metrics if r['arm'] == 'first']
        keys = {(r['issue'], r['repeat']) for r in cases if max(int(r['A']), int(r['B'])) < 4}
        by_case = {(r['issue'], r['repeat']): r for r in cases}
        panels = evidence_report.trials(self.rows)
        reviews = evidence_report.conditional_reviews(panels)
        self.assertEqual(len(keys), 6)
        self.assertEqual(len(reviews['conflict']['selected']), 7)
        self.assertEqual(keys, {(v['issue'], str(v['repeat'])) for v in reviews['pending']['selected']})
        for branch in ('facts', 'both', 'views', 'private'):
            selected = dict(by_case)
            for r in self.metrics:
                key = r['issue'], r['repeat']
                if r['arm'] == branch and key in keys:
                    selected[key] = r
            computed = reviews['pending']['paths'][branch]
            for field in ('WC','CW','correct','wrong','unknown','pending','calls','credits','ms','tokens'):
                self.assertEqual(computed[field], sum(int(v[field]) for v in selected.values()))
            self.assertEqual(computed['calls'], 106)
            self.assertEqual(computed['lost'], 0)
        self.assertEqual(reviews['pending']['paths']['both']['resolved'], 5)
