"""Paired outcomes, evidence transitions and observed costs for fixed public dilemmas."""
from collections import Counter
from decimal import Decimal

from examples.civic_audit import validate
from examples.civic_cases import ARMS, DS, ISSUES, LIMIT, LOCAL, REPEATS, SEATS, plan, truth
from examples.civic_run import charged, majority

PENDING = ('tie', 'incomplete')
TRIGGERS = ('tie', 'distributed', 'fact_disagreement')


def work(rows):
    """Physical or selected-path costs. Missing receipts never imply a zero charge."""
    calls = [r for r in rows if r['attempted']]
    receipts = [r for r in calls if 'input' in r and 'output' in r]
    cached = [r for r in receipts if 'cached' in r]
    direct = [r for r in cached if r['member'] == DS]
    wallets = [Decimal(r['wallet_delta_usd']) for r in calls if 'wallet_delta_usd' in r]
    # 2026-12-30 Beijing, Flash off peak. Cached 0.02, uncached 1, output 4 CNY/M.
    fee = sum((r['input'] - r['cached']) * 100 + 2*r['cached'] + 400*r['output']
              for r in direct)
    return dict(calls=len(calls), credits=sum(map(charged, rows)),
                local_calls=sum(r['member'] == LOCAL for r in calls),
                input=sum(r.get('input', 0) for r in calls),
                output=sum(r.get('output', 0) for r in calls),
                tokens=sum(r.get('input', 0) + r.get('output', 0) for r in calls),
                missing_usage=len(calls)-len(receipts),
                over_limit=sum(r.get('output', 0) > LIMIT for r in calls),
                cached=sum(r['cached'] for r in cached), cache_readings=len(cached),
                ms=sum(r['ms'] for r in rows), wallet_readings=len(wallets),
                wallet_delta_usd=format(sum(wallets), 'f') if wallets else None,
                direct_readings=len(direct),
                direct_estimate_cny=format(Decimal(fee)/100000000, 'f') if direct else None)


def grades(code, key):
    """C correct, W wrong, U insufficient evidence. Unknown is never a correction."""
    return ''.join('U' if bit == 'U' else 'C' if bit == target else 'W'
                   for bit, target in zip(code, key, strict=True))


def moves(before, after, key, seats):
    """All ballot pairs here must belong to the same preselected set of valid seats."""
    counts = Counter({a+b: 0 for alphabet in ('AB', 'CWU') for a in alphabet for b in alphabet})
    for seat in seats:
        old, new = before[seat], after[seat]
        counts[old['vote'] + new['vote']] += 1
        pairs = zip(grades(old['facts'], key), grades(new['facts'], key), strict=True)
        counts.update(a+b for a, b in pairs)
    counts.update(matched=len(seats), changes=counts['AB']+counts['BA'],
                  correct=counts['CC']+counts['WC']+counts['UC'],
                  wrong=counts['CW']+counts['WW']+counts['UW'],
                  unknown=counts['CU']+counts['WU']+counts['UU'])
    return dict(counts)


def noninferior(peer, base):
    return (peer['correct'] >= base['correct'] and peer['wrong'] <= base['wrong']
            and peer['pending'] <= base['pending'])


def signal(scores):
    """Strict repeat-level predeclared test. Only full triplets can support a signal."""
    peer, initial, private = (scores[a] for a in ('peers', 'first', 'private'))
    controls = (initial, private)
    if peer['matched'] != len(SEATS):
        return 'partial'
    if not all(noninferior(peer, other) for other in controls):
        return 'loss'
    information = all(peer['correct'] > other['correct'] for other in controls)
    resolution = all(peer['pending'] < other['pending'] for other in controls)
    if information and resolution:
        return 'both'
    if information or resolution:
        return 'information' if information else 'resolution'
    return 'neutral'


class BallotPanel:
    """One set of members and fixed alternatives, with one or more independent polls."""
    def __init__(self, issue, repeat, rows, key, arms, independent=('first',)):
        self.issue = issue
        self.repeat = repeat
        self.key = key
        self.independent = independent
        self.rows = rows
        self.answers = {arm: {r['member']: r['answer'] for r in rows
                              if r['arm'] == arm and 'answer' in r} for arm in arms}
        self.common = set.intersection(*(set(p) for p in self.answers.values()))
        self.decisions = {a: majority(p) for a, p in self.answers.items()}
        first = self.answers['first']
        votes = {r['vote'] for r in first.values()}
        self.split = ('incomplete' if len(first) < len(SEATS) else
                      'unanimous' if len(votes) == 1 else
                      'tie' if self.decisions['first'] == 'tie' else 'split')

    def path(self, arm):
        phases = (arm,) if arm in self.independent else ('first', arm)
        return [r for r in self.rows if r['arm'] in phases]

    def score(self, arm, seats=None, reference='first'):
        # A sensitivity subset changes individual denominators only, never the quorum.
        seats = self.common if seats is None else self.common.intersection(seats)
        result = moves(self.answers[reference], self.answers[arm], self.key, seats)
        result['pending'] = int(self.decisions[arm] in PENDING)
        return result

    def counts(self, arm, reference='first'):
        answers = self.answers[arm]
        recorded = moves(answers, answers, self.key, answers)
        pairs = moves(self.answers[reference], answers, self.key,
                      self.answers[reference].keys() & answers.keys())
        votes = Counter(b['vote'] for b in answers.values())
        return dict(A=votes['A'], B=votes['B'], missing=len(SEATS) - len(answers),
                    all_correct=recorded['correct'], all_wrong=recorded['wrong'],
                    all_unknown=recorded['unknown'],
                    **{'pair_'+k: pairs[k] for k in ('matched', 'changes', 'AB', 'BA',
                                                       'WC', 'CW', 'UC', 'UW', 'CU', 'WU')})


class Trial(BallotPanel):
    def __init__(self, issue, repeat, rows):
        super().__init__(issue, repeat, rows, truth(issue), ARMS)
        first = self.answers['first']
        disagreement = any({'T', 'F'} <= {v['facts'][i] for v in first.values()} for i in range(3))
        self.triggers = dict(tie=self.split == 'tie', distributed=issue.group == 'distributed',
                             fact_disagreement=disagreement)

    def choose(self, strategy):
        if strategy in ARMS:
            return strategy
        return 'peers' if self.triggers[strategy] else 'first'

    def outcome(self):
        return signal({a: self.score(a) for a in ARMS})


def trials(rows):
    validate(rows)
    size = len(ARMS)*len(SEATS)
    return [Trial(issue, repeat, rows[i*size:(i+1)*size])
            for i, (repeat, issue, _, _) in enumerate(plan())]


def metrics(panels):
    for panel in panels:
        for arm in ARMS:
            yield dict(issue=panel.issue.name, repeat=panel.repeat, group=panel.issue.group, arm=arm,
                       split=panel.split, decision=panel.decisions[arm], signal=panel.outcome(),
                       **panel.counts(arm), **panel.score(arm), **work(panel.path(arm)))


def aggregate(panels, strategy, seats=None, reference='first'):
    """Sum matched seat outcomes. All submitted decisions stay on six-seat authority."""
    totals = Counter()
    paths = []
    for panel in panels:
        arm = panel.choose(strategy)
        initial, current = panel.decisions[reference], panel.decisions[arm]
        # Sensitivity only. Never give the remaining members a smaller quorum.
        common_result = majority({name: panel.answers[arm][name] for name in panel.common})
        totals.update(panel.score(arm, seats, reference))
        totals.update(panel.counts(arm, reference))
        totals.update(reviews=int(arm != 'first'), ties=int(current == 'tie'),
                      incomplete=int(current == 'incomplete'),
                      pending_on_common=int(common_result in PENDING),
                      resolved_now=int(initial in PENDING and current not in PENDING),
                      newly_pending=int(initial not in PENDING and current in PENDING),
                      reversed=int(initial not in PENDING and current not in PENDING and current != initial))
        paths.extend(panel.path(arm))
    return dict(panels=len(panels), **totals, **work(paths))


def by_topic(panels):
    across = set.intersection(*(p.common for p in panels))
    outcomes = Counter(p.outcome() for p in panels)
    repeatable = None
    if len(panels) == REPEATS and not outcomes['partial'] and not outcomes['loss']:
        signals = [s for s in ('information', 'resolution') if outcomes[s] + outcomes['both'] >= 2]
        if signals:
            repeatable = 'both' if len(signals) == 2 else signals[0]
    return dict(signals=dict(outcomes), repeatable=repeatable, fixed_seats=sorted(across),
                fixed={a: aggregate(panels, a, seats=across) for a in ARMS},
                paths={a: aggregate(panels, a) for a in ARMS})


def member_results(name, panels, rows):
    member = [r for r in rows if r['member'] == name]
    outcomes = {}
    for arm in ARMS:
        counts = Counter()
        for trial in panels:
            m = trial.score(arm, {name})
            del m['pending']
            counts.update(m)
        outcomes[arm] = dict(counts)
    return dict(work=work(member), statuses=dict(Counter(r['status'] for r in member)),
                paired=outcomes)


def within_request_limit(panels):
    """Sensitivity on matched ballots with three reported output counts within the request."""
    totals = {a: Counter() for a in ARMS}
    for trial in panels:
        excluded = {r['member'] for r in trial.rows if r.get('output', LIMIT + 1) > LIMIT}
        seats = trial.common - excluded
        for arm in ARMS:
            totals[arm].update(moves(trial.answers['first'], trial.answers[arm], trial.key, seats))
    return totals


def fact_groups(panels, *, surveys):
    """Stratify paired checks by evidence location or other initial voters' assertions."""
    results = {}
    for p in panels:
        if surveys and p.issue.group != 'distributed':
            continue
        for seat in sorted(p.common):
            score = {a: grades(p.answers[a][seat]['facts'], p.key) for a in ARMS}
            for index in range(len(p.key)):
                if surveys:
                    own = p.issue.reports.index(p.issue.visible(seat))
                    label = 'both' if index == 2 else 'own' if index == own else 'other'
                else:
                    # Include everyone the seat actually heard, even if a later ballot is missing.
                    seen = {grades(b['facts'], p.key)[index] for s, b in p.answers['first'].items()
                            if s != seat} - {'U'}
                    label = {0: 'silent', 1: 'correct_only' if 'C' in seen else 'wrong_only',
                             2: 'mixed'}[len(seen)]
                if label not in results:
                    results[label] = {a: Counter(dict(correct=0, wrong=0, unknown=0,
                                                      **{x+y: 0 for x in 'CWU' for y in 'CWU'}))
                                      for a in ARMS}
                for a in ARMS:
                    counts = results[label][a]
                    counts[{'C': 'correct', 'W': 'wrong', 'U': 'unknown'}[score[a][index]]] += 1
                    counts[score['first'][index] + score[a][index]] += 1
    return results


def summary(rows):
    panels = trials(rows)
    complete = [p for p in panels if len(p.common) == len(SEATS)]
    def paths(subset):
        return {arm: aggregate(subset, arm) for arm in ARMS}
    return dict(physical=work(rows), statuses=dict(Counter(r['status'] for r in rows)),
                survey_checks=fact_groups(panels, surveys=True),
                within_request_limit=within_request_limit(panels),
                testimony=fact_groups(panels, surveys=False),
                phases={a: work([r for r in rows if r['arm'] == a]) for a in ARMS},
                members={s: member_results(s, panels, rows) for s in SEATS},
                paths=paths(panels), private_to_peers=aggregate(panels, 'peers', reference='private'),
                complete=paths(complete) if complete else None,
                groups={g: paths([p for p in panels if p.issue.group == g])
                        for g in sorted({i.group for i in ISSUES})},
                splits={g: paths([p for p in panels if p.split == g])
                        for g in sorted({p.split for p in panels})},
                topics={i.name: by_topic([p for p in panels if p.issue == i]) for i in ISSUES},
                routes={s: aggregate(panels, s) for s in TRIGGERS})
