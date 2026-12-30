"""Measure information, error, preference and cost without changing anyone's voting rights."""
from collections import Counter

from examples.civic_audit import validate
from examples.civic_compare import BallotPanel, PENDING, grades, noninferior, work
from examples.civic_run import majority
from examples.evidence_run import (
    ARMS, INDEPENDENT, ISSUES, LIMIT, REPEATS, REVIEWS, SEATS, STUDY, plan, side, truth,
)

# Treatment, comparison. Only a review vs first is an actual change of mind.
CONTRASTS = (
    ('facts', 'private'), ('both', 'views'), ('views', 'private'), ('both', 'facts'),
    ('pooled', 'facts'), ('pooled', 'first'), ('facts', 'first'),
)
FULL = ('facts', 'both', 'pooled')
SOURCES = ('own', 'other', 'joint')
LABELS = dict(C='correct', W='wrong', U='unknown')


class Panel(BallotPanel):
    def __init__(self, issue, repeat, rows):
        super().__init__(issue, repeat, rows, truth(issue), ARMS, INDEPENDENT)
        self.complete = len(self.common) == len(SEATS)
        self.within_limit = self.common - {r['member'] for r in rows if r.get('output', LIMIT+1) > LIMIT}

    def sources(self, seat):
        own = side(self.issue, self.repeat, seat)
        return ('own', 'other', 'joint') if own == 0 else ('other', 'own', 'joint')

    def score(self, arm, seats=None, reference='first'):
        seats = self.common if seats is None else self.common.intersection(seats)
        out = super().score(arm, seats, reference)
        # Use "different" for both parallel samples and temporal changes.
        out['vote_differences'] = out.pop('changes')
        out['priority_differences'] = sum(
            self.answers[reference][s]['reason'] != self.answers[arm][s]['reason'] for s in seats)
        unsupported = Counter()
        for s in seats:
            codes = grades(self.answers[arm][s]['facts'], self.key)
            for source, status in zip(self.sources(s), codes):
                if source != 'own' and arm not in FULL:
                    unsupported[status] += 1
        out.update(unsupported_correct=unsupported['C'], unsupported_wrong=unsupported['W'],
                   appropriate_unknown=unsupported['U'],
                   supported_correct=out['correct']-unsupported['C'],
                   supported_wrong=out['wrong']-unsupported['W'],
                   supported_unknown=out['unknown']-unsupported['U'])
        return out

    def tally(self, arm):
        counts = self.counts(arm)
        decision = self.decisions[arm]
        common = majority({s: self.answers[arm][s] for s in self.common})
        return dict(A=counts['A'], B=counts['B'], missing=counts['missing'],
                    all_correct=counts['all_correct'], all_wrong=counts['all_wrong'],
                    all_unknown=counts['all_unknown'], ties=int(decision == 'tie'),
                    incomplete=int(decision == 'incomplete'), pending_on_common=int(common in PENDING))

    def signal(self, arm, base):
        if not self.complete:
            return 'partial'
        current, before = self.score(arm), self.score(base)
        if not noninferior(current, before):
            return 'deterioration'
        return 'equal' if noninferior(before, current) else 'gain'

    def comparison(self, arm, base):
        old, new = self.decisions[base], self.decisions[arm]
        before = self.score(base)
        after = self.score(arm, reference=base)
        x, y = work(self.path(arm)), work(self.path(base))
        changes = {f'delta_{k}': after[k] - before[k] for k in ('correct', 'wrong', 'unknown', 'pending')}
        changes['delta_missing'] = len(self.answers[base]) - len(self.answers[arm])
        costs = {f'delta_{k}': x[k]-y[k] for k in ('calls', 'credits', 'tokens', 'ms')}
        return dict(**after, **changes, **costs, resolved=int(old in PENDING and new not in PENDING),
                    lost=int(old not in PENDING and new in PENDING),
                    reversed=int(old not in PENDING and new not in PENDING and old != new),
                    cheaper_noninferior=int(self.complete and noninferior(after, before)
                                            and x['calls'] < y['calls']))


def trials(rows, *, checkpoint=False):
    validate(rows, STUDY, allow_prefix=checkpoint)
    size = len(SEATS) * len(ARMS)
    if not rows or len(rows) % size:
        raise ValueError('only whole trials can be scored')
    return [Panel(issue, rep, rows[i*size:(i+1)*size])
            for i, (rep, issue, _, _) in enumerate(plan()) if (i+1)*size <= len(rows)]


def split_checkpoint(rows):
    """Keep unfinished trials in physical work only. Never fabricate missing slots."""
    validate(rows, STUDY, allow_prefix=True)
    size = len(SEATS) * len(ARMS)
    end = len(rows)//size*size
    if not end:
        raise ValueError('no whole trial yet, inspect --progress')
    return rows[:end], rows[end:]


def metrics(panels):
    for p in panels:
        for arm in ARMS:
            yield dict(issue=p.issue.name, repeat=p.repeat, arm=arm,
                       complete=int(p.complete), decision=p.decisions[arm],
                       **p.tally(arm), **p.score(arm), **work(p.path(arm)))


def aggregate(panels, arm):
    totals = Counter()
    paths = []
    for p in panels:
        totals.update(p.score(arm))
        totals.update(p.tally(arm))
        paths.extend(p.path(arm))
    return dict(panels=len(panels), complete=sum(p.complete for p in panels), **totals, **work(paths))


def review_triggers(first):
    """Exploratory decisions use only the initial ballots, never the key or the later response."""
    if len(first) < 2:
        return dict(pending=False, conflict=False)
    conflict = any({'T', 'F'} <= {v['facts'][i] for v in first.values()} for i in range(3))
    return dict(pending=majority(first) in PENDING, conflict=conflict)


def conditional_reviews(panels):
    """Replay an entire branch or stop. A failed review cannot be exchanged for the first vote."""
    events = [review_triggers(p.answers['first']) for p in panels]
    data = {}
    for trigger in ('pending', 'conflict'):
        chosen = [e[trigger] for e in events]
        selected = [dict(issue=p.issue.name, repeat=p.repeat)
                    for p, apply in zip(panels, chosen, strict=True) if apply]
        policies = {}
        for branch in REVIEWS:
            totals, path = Counter(), []
            for p, apply in zip(panels, chosen, strict=True):
                arm = branch if apply else 'first'
                before, after = p.decisions['first'], p.decisions[arm]
                totals.update(p.score(arm))
                totals.update(p.tally(arm))
                totals.update(resolved=int(before in PENDING and after not in PENDING),
                              lost=int(before not in PENDING and after in PENDING),
                              reversed=int(before not in PENDING and after not in PENDING and before != after))
                path.extend(p.path(arm))
            policies[branch] = dict(**totals, **work(path))
        data[trigger] = dict(selected=selected, paths=policies)
    return data


def contrast(panels, arm, base):
    signals, totals = Counter(), Counter()
    for p in panels:
        signals[p.signal(arm, base)] += 1
        totals.update(p.comparison(arm, base))
    single = len(panels) == REPEATS and len({p.issue for p in panels}) == 1
    repeated = (signals['gain'] >= 3 and not signals['deterioration'] and not signals['partial'])
    return dict(arm=arm, base=base, panels=len(panels), **totals,
                signals={k: signals[k] for k in ('gain', 'equal', 'deterioration', 'partial')},
                repeatable=repeated if single else None)


def missing_bounds(a, b):
    """Bound one total at a time while holding every recorded response fixed."""
    bounds = {}
    for key in ('correct', 'wrong', 'unknown'):
        observed = a['all_'+key] - b['all_'+key]
        bounds[key] = [observed-3*b['missing'], observed+3*a['missing']]
    # With six seats, each incomplete ballot can finish tied or with a majority.
    bounds['pending'] = [a['ties']-b['pending'], a['pending']-b['ties']]
    return bounds


def block(panels):
    paths = {a: aggregate(panels, a) for a in ARMS}
    interaction = {k: paths['both'][k] - paths['facts'][k] - paths['views'][k] + paths['private'][k]
                   for k in ('correct', 'wrong', 'unknown', 'pending', 'tokens')}
    return dict(paths=paths, interaction=interaction,
                bounds={a+'-'+b: missing_bounds(paths[a], paths[b]) for a, b in CONTRASTS},
                comparisons={a+'-'+b: contrast(panels, a, b) for a, b in CONTRASTS})


def paired(panels, seats):
    """Change only the population for individual outcomes. Do not retally a smaller panel."""
    totals = {a: Counter() for a in ARMS}
    for p in panels:
        selected = seats(p)
        for arm in ARMS:
            scores = p.score(arm, selected)
            del scores['pending']
            totals[arm].update(scores)
    return {a: dict(v) for a, v in totals.items()}


def by_source(panels):
    counts = {s: {a: Counter(dict(correct=0, wrong=0, unknown=0,
                                  **{x+y: 0 for x in 'CWU' for y in 'CWU'}))
                  for a in ARMS} for s in SOURCES}
    for p in panels:
        for seat in sorted(p.common):
            scores = {a: grades(p.answers[a][seat]['facts'], p.key) for a in ARMS}
            for index, source in enumerate(p.sources(seat)):
                for arm in ARMS:
                    before, after = scores['first'][index], scores[arm][index]
                    counts[source][arm][LABELS[after]] += 1
                    counts[source][arm][before+after] += 1
    return counts


def summary(rows, *, checkpoint=False):
    panels = trials(rows, checkpoint=checkpoint)
    complete = [p for p in panels if p.complete]
    members = {}
    for name in SEATS:
        subset = [r for r in rows if r['member'] == name]
        members[name] = dict(statuses=dict(Counter(r['status'] for r in subset)),
                             work=work(subset), paired=paired(panels, lambda p: {name}))
    return dict(**block(panels), physical=work(rows),
                phases={a: work([r for r in rows if r['arm'] == a]) for a in ARMS},
                statuses=dict(Counter(r['status'] for r in rows)),
                topics={i.name: block([p for p in panels if p.issue == i]) for i in ISSUES
                        if any(p.issue == i for p in panels)},
                complete=block(complete) if complete else None,
                within_limit=paired(panels, lambda p: p.within_limit),
                members=members, by_source=by_source(panels),
                without={s: paired(panels, lambda p: p.common-{s}) for s in SEATS})
