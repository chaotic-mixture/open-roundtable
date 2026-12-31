"""Small controlled counterexamples, with all six votes and actual work counted separately."""
from collections import Counter
import unittest

from examples import evidence_compare as ec, evidence_run as exp


def fixture():
    """One local answer until the second source is available. The vote deliberately stays put."""
    rows = []
    for repeat, issue, seats, arms in exp.plan():
        for arm in arms:
            for name in seats:
                key = exp.truth(issue)
                side = exp.side(issue, repeat, name)
                facts = ''.join(v if k == side or arm in ec.FULL else 'U' for k, v in enumerate(key))
                rows.append(dict(repeat=repeat, issue=issue.name, member=name, arm=arm, status='ok',
                                 attempted=True, input=20, output=10, total=30, ms=10,
                                 answer=dict(vote='A', facts=facts, reason='reach')))
    return rows


def lookup(rows, arm, index=0, repeat=1, issue='shade'):
    return next(r for r in rows if r['arm'] == arm and r['member'] == exp.SEATS[index]
                and r['repeat'] == repeat and r['issue'] == issue)


class EvidenceCompare(unittest.TestCase):
    def test_conditional_reviews_use_only_first_votes_and_keep_the_same_quorum(self):
        self.assertEqual(ec.review_triggers({}), dict(pending=False, conflict=False))
        self.assertEqual(ec.review_triggers({'one': dict(vote='A', facts='FFF')}),
                         dict(pending=False, conflict=False))
        rows = fixture()
        # Contradict a claim on a decisive first ballot. The second case has a tie but no T/F clash.
        lookup(rows, 'first')['answer']['facts'] = 'TUU'
        for i in range(3):
            lookup(rows, 'first', i, issue='internet')['answer']['vote'] = 'B'
        for i in range(4):
            row = lookup(rows, 'views', i, issue='internet')
            row.pop('answer')
            row['status'] = 'invalid'
        panels = ec.trials(rows)
        simulated = ec.conditional_reviews(panels)
        self.assertEqual(simulated['pending']['selected'], [dict(issue='internet', repeat=1)])
        self.assertEqual(simulated['conflict']['selected'], [dict(issue='shade', repeat=1)])
        for branch in simulated.values():
            self.assertEqual(set(branch['paths']), set(exp.REVIEWS))
            for v in branch['paths'].values():
                self.assertEqual((v['calls'], v['credits'], v['tokens']), (78, 78, 2340))
                self.assertEqual(v['matched'], 68)
        pending = simulated['pending']['paths']
        self.assertEqual((pending['facts']['resolved'], pending['facts']['pending']), (1, 0))
        # Keep the four invalid reviews, even though those voters submitted first ballots.
        self.assertEqual((pending['views']['pending'], pending['views']['missing']), (1, 4))
        self.assertEqual(simulated['conflict']['paths']['views']['missing'], 0)
        # A different later vote or answer key cannot change which case triggers.
        panels[0].key = 'UUU'
        panels[0].answers['both'][exp.SEATS[0]]['vote'] = 'B'
        self.assertEqual(ec.conditional_reviews(panels)['conflict']['selected'],
                         simulated['conflict']['selected'])

    def test_conflict_review_can_lose_or_reverse_a_decision_at_equal_cost(self):
        rows = fixture()
        lookup(rows, 'first')['answer']['facts'] = 'TUU'
        for i in range(4):
            lookup(rows, 'views', i)['answer']['vote'] = 'B'
            invalid = lookup(rows, 'facts', i)
            invalid.pop('answer')
            invalid['status'] = 'invalid'
        panel = ec.trials(rows)[0]
        self.assertEqual(panel.decisions['first'], 'A')
        replay = ec.conditional_reviews([panel])
        self.assertEqual(replay['pending']['selected'], [])
        self.assertEqual(replay['conflict']['selected'], [dict(issue='shade', repeat=1)])
        for branch, expected in [('facts', (1, 0, 1, 4)), ('views', (0, 1, 0, 0))]:
            with self.subTest(branch=branch):
                stop = replay['pending']['paths'][branch]
                review = replay['conflict']['paths'][branch]
                self.assertEqual((stop['calls'], stop['credits'], stop['pending']), (6, 6, 0))
                self.assertEqual((review['calls'], review['credits']), (12, 12))
                self.assertEqual(review['resolved'], 0)
                self.assertEqual((review['lost'], review['reversed'], review['pending'],
                                  review['missing']), expected)

    def test_sources_gain_without_error_or_persuasion(self):
        data = ec.summary(fixture())
        for arm, path in data['paths'].items():
            self.assertEqual(path['matched'], 72)
            self.assertEqual(path['wrong'], 0)
            self.assertEqual(path['vote_differences'], 0)
            self.assertEqual(path['correct'], 216 if arm in ec.FULL else 72)
            self.assertEqual(path['appropriate_unknown'], 0 if arm in ec.FULL else 144)
            self.assertEqual(path['supported_unknown'], 0)
        comparison = data['comparisons']['facts-private']
        self.assertEqual((comparison['UC'], comparison['WC'], comparison['CW']), (144, 0, 0))
        self.assertEqual(comparison['signals']['gain'], 12)
        self.assertIsNone(comparison['repeatable'])
        for topic in data['topics'].values():
            self.assertTrue(topic['comparisons']['facts-private']['repeatable'])
            self.assertFalse(topic['comparisons']['both-facts']['repeatable'])
            self.assertEqual(topic['comparisons']['pooled-facts']['cheaper_noninferior'], 4)
        for arm in exp.ARMS:
            sources = data['by_source']
            self.assertEqual(sources['own'][arm]['correct'], 72)
            for key in ('other', 'joint'):
                self.assertEqual(sources[key][arm]['unknown'], 0 if arm in ec.FULL else 72)

    def test_parallel_and_sequential_changes(self):
        rows = fixture()
        lookup(rows, 'first')['answer'].update(facts='TUF', vote='B', reason='quality')
        lookup(rows, 'facts')['answer'].update(facts='FTT', vote='A', reason='reach')
        p = ec.trials(rows)[0]
        result = p.score('facts')
        self.assertEqual([result[k] for k in ('BA', 'AB', 'priority_differences', 'CW', 'WC', 'UC')],
                         [1, 0, 1, 1, 1, 11])
        self.assertEqual(p.score('first')['unsupported_correct'], 1)
        self.assertEqual(p.score('first')['supported_wrong'], 1)
        self.assertEqual(p.score('views')['vote_differences'], 1)
        self.assertEqual(p.comparison('views', 'private')['vote_differences'], 0)
        self.assertEqual(p.signal('facts', 'private'), 'deterioration')

    def test_one_loss_or_missing_ballot_blocks_repetition(self):
        rows = fixture()
        for i in range(3):
            lookup(rows, 'facts', i)['answer']['vote'] = 'B'
        papers = [p for p in ec.trials(rows) if p.issue.name == 'shade']
        contrast = ec.contrast(papers, 'facts', 'private')
        self.assertFalse(contrast['repeatable'])
        self.assertEqual((contrast['signals']['gain'], contrast['signals']['deterioration']), (3, 1))
        self.assertEqual(contrast['lost'], 1)
        lookup(rows, 'facts', 2)['answer']['vote'] = 'A'
        missing = lookup(rows, 'views', 4)
        del missing['answer']
        missing['status'] = 'invalid'
        papers = [p for p in ec.trials(rows) if p.issue.name == 'shade']
        contrast = ec.contrast(papers, 'facts', 'private')
        self.assertFalse(contrast['repeatable'])
        self.assertEqual(contrast['signals']['partial'], 1)
        self.assertEqual(contrast['matched'], 23)
        self.assertEqual(papers[0].tally('views')['missing'], 1)
        self.assertEqual(papers[0].tally('facts')['missing'], 0)
        self.assertEqual(ec.aggregate(papers, 'views')['credits'], 48)

    def test_only_three_strict_and_one_neutral_can_still_qualify(self):
        rows = fixture()
        for i in range(6):
            lookup(rows, 'private', i)['answer']['facts'] = 'FTF'
        papers = [p for p in ec.trials(rows) if p.issue.name == 'shade']
        comparison = ec.contrast(papers, 'facts', 'private')
        self.assertTrue(comparison['repeatable'])
        self.assertEqual(comparison['signals']['equal'], 1)

    def test_work_aggregation_and_limited_subset(self):
        rows = fixture()
        lookup(rows, 'both').update(output=600, total=620)
        data = ec.summary(rows)
        self.assertEqual(data['physical']['over_limit'], 1)
        for name in exp.SEATS:
            self.assertEqual(data['without'][name]['both']['matched'], 60)
        for arm, path in data['paths'].items():
            self.assertEqual(data['within_limit'][arm]['matched'], 71)
            self.assertEqual(path['credits'], 72 if arm in exp.INDEPENDENT else 144)
            self.assertEqual(path['calls'], path['credits'])
            self.assertEqual(data['phases'][arm]['calls'], 72)
        for field in ('calls', 'credits', 'tokens', 'ms'):
            self.assertEqual(sum(v[field] for v in data['phases'].values()), data['physical'][field])
        self.assertEqual(data['physical']['calls'], 432)
        self.assertEqual(data['physical']['tokens'], 432*30 + 590)
        self.assertEqual(data['comparisons']['pooled-facts']['delta_calls'], -72)
        self.assertEqual(data['comparisons']['both-facts']['delta_tokens'], 590)

    def test_transport_failure_only_charges_work_to_the_selected_review_path(self):
        rows = fixture()
        failed = lookup(rows, 'both')
        for field in ('input', 'output', 'total', 'answer'):
            del failed[field]
        failed['status'] = 'transport_error'

        def counts(trigger):
            path = ec.conditional_reviews(ec.trials(rows))[trigger]['paths']['both']
            return tuple(path[k] for k in ('calls', 'credits', 'missing_usage', 'missing', 'tokens'))

        # All twelve first rounds stand. A failure in an unused arm is not replayed.
        baseline = (72, 72, 0, 0, 72 * 30)
        self.assertEqual(counts('conflict'), baseline)
        lookup(rows, 'first')['answer']['facts'] = 'TUU'
        # Conflict but no tie: six extra attempts, five recorded answers, no fallback.
        self.assertEqual(counts('conflict'), (78, 77, 1, 1, 77 * 30))
        self.assertEqual(counts('pending'), baseline)

    def test_missing_usage_and_unknown_fees(self):
        rows = fixture()
        failed = lookup(rows, 'both')
        for field in ('input', 'output', 'total', 'answer'):
            del failed[field]
        failed['status'] = 'transport_error'
        data = ec.summary(rows)
        x = data['physical']
        self.assertEqual((x['calls'], x['credits'], x['missing_usage']), (432, 431, 1))
        self.assertIsNone(x['wallet_delta_usd'])
        self.assertIsNone(x['direct_estimate_cny'])
        self.assertEqual(data['complete']['paths']['first']['panels'], 11)
        self.assertEqual(data['paths']['pooled']['matched'], 71)
        self.assertEqual(data['paths']['pooled']['all_correct'], 216)
        self.assertEqual(data['bounds']['both-facts']['correct'], [-3, 0])
        self.assertEqual(data['bounds']['both-facts']['wrong'], [0, 3])
        self.assertEqual(data['bounds']['both-facts']['pending'], [0, 0])

    def test_three_valid_votes_never_win_and_separate_missingness(self):
        rows = fixture()
        for i in (1, 2, 3):
            r = lookup(rows, 'pooled', i)
            del r['answer']
            r['status'] = 'invalid'
        p = ec.trials(rows)[0]
        self.assertEqual(p.decisions['pooled'], 'incomplete')
        self.assertEqual(p.tally('pooled')['incomplete'], 1)
        self.assertEqual(p.decisions['first'], 'A')
        self.assertEqual(p.tally('first')['pending_on_common'], 1)
        self.assertEqual(p.tally('first')['missing'], 0)
        self.assertEqual(p.score('first')['matched'], 3)
        interval = ec.block([p])['bounds']['pooled-first']
        self.assertEqual(interval['pending'], [0, 1])
        self.assertEqual(interval['correct'], [3, 12])

    def test_full_coverage_gives_exact_bounds_and_zero_interaction_on_fixture(self):
        block = ec.block(ec.trials(fixture()))
        self.assertTrue(all(n == 0 for n in block['interaction'].values()))
        for key, values in block['bounds'].items():
            for column, (lower, upper) in values.items():
                self.assertEqual(lower, upper)
                self.assertEqual(lower, block['comparisons'][key]['delta_'+column])

    def test_unexpected_turns_and_reordered_answers_fail_closed(self):
        rows = fixture()
        for broken in (rows[1:], rows + rows[-1:], rows[::-1]):
            with self.assertRaises(ValueError):
                ec.trials(broken)
        self.assertEqual(Counter(row['arm'] for row in ec.metrics(ec.trials(rows))),
                         {arm: 12 for arm in exp.ARMS})
