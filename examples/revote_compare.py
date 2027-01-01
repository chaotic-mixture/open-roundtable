"""Compare observed reviews with both the shared first poll and one fully informed vote."""
from collections import Counter
from itertools import chain

from examples.civic_audit import validate
from examples.civic_cases import BUDGET, LIMIT, SEATS
from examples.civic_compare import PENDING, grades, moves, noninferior, work
from examples.civic_run import majority
from examples.revote_design import (
    CASES, CONDITIONS, KEYS, N, REPEATS, REVIEWS, STUDY, gate, plan, side,
)

PATHS = ('pooled', 'first', *REVIEWS)
CONTRASTS = (('full', 'pooled'), ('selective', 'pooled'), ('selective', 'full'),
             ('full', 'selective'), ('full', 'first'), ('selective', 'first'))


def valid(rows):
    return {r['member']: r['answer'] for r in rows if r['status'] == 'ok'}


class Trial:
    """One first poll and its two live policies. The ready first poll is always the pooled control."""
    def __init__(self, repeat, block, rows, pooled):
        self.repeat = repeat
        self.block = block
        self.key = KEYS[block.case.name]
        self.rows = rows
        self.polls = {'pooled': pooled}
        self.polls.update({arm: [row for row in rows if row['arm'] == arm] for arm in ('first', *REVIEWS)})
        self.initial = valid(self.polls['first'])
        self.trigger = gate(self.initial)
        self.initial_result = self.trigger['decision'] if self.trigger['decision'] in PENDING else 'majority'
        self.paths = {arm: self.polls[arm] for arm in ('first', 'pooled')}
        self.answers = {arm: valid(self.polls[arm]) for arm in self.paths}
        for arm in REVIEWS:
            self.paths[arm] = self.polls['first'] + self.polls[arm]
            self.answers[arm] = valid(self.polls[arm]) if self.trigger[arm] else self.initial
        self.decisions = {arm: majority(a) for arm, a in self.answers.items()}
        self.common = set.intersection(*(set(a) for a in self.answers.values()))
        self.within = self.common - {
            r['member'] for r in chain(rows, pooled)
            if r['attempted'] and ('input' not in r or r.get('output', LIMIT + 1) > LIMIT)}
        self.complete = len(self.common) == N
        self.work = {arm: work(path) for arm, path in self.paths.items()}
        for bill in self.work.values():
            if not 0 <= bill['credits'] <= bill['calls'] <= BUDGET:
                raise ValueError('path exceeded the registered budget')
        self.metrics = {arm: self.tally(arm) for arm in PATHS}

    def tally(self, arm):
        before = self.initial if arm in REVIEWS else self.answers[arm]
        answers = self.answers[arm]
        paired = moves(before, answers, self.key, self.common)
        limited = moves(before, answers, self.key, self.within)
        available = moves(before, answers, self.key, before.keys() & answers.keys())
        counts = Counter()
        reviewed = arm in REVIEWS and self.trigger[arm]
        partial = self.block.condition == 'split' and arm != 'pooled' and not reviewed
        for seat, answer in answers.items():
            score = grades(answer['facts'], self.key)
            counts.update(score)
            if partial and seat in self.common:
                own = 'AB'.index(side(self.block.case, self.repeat, seat))
                counts.update('unsupported_' + c for j, c in enumerate(score) if j != own)
        old, new = majority(before), self.decisions[arm]
        votes = Counter(a['vote'] for a in answers.values())
        # The official policy uses all valid final ballots even outside the matched sample.
        return dict(**paired, A=votes['A'], B=votes['B'], missing=N-len(answers),
                    pending=int(new in PENDING), ties=int(new == 'tie'), incomplete=int(new == 'incomplete'),
                    settled=int(old in PENDING and new not in PENDING),
                    lost=int(old not in PENDING and new in PENDING),
                    reversed=int(old not in PENDING and new not in PENDING and old != new),
                    reviews=int(reviewed), all_correct=counts['C'], all_wrong=counts['W'], all_unknown=counts['U'],
                    unsupported_correct=counts['unsupported_C'], unsupported_wrong=counts['unsupported_W'],
                    unsupported_unknown=counts['unsupported_U'],
                    priority_changes=sum(before[s]['reason'] != answers[s]['reason'] for s in self.common),
                    **{'within_'+k: limited[k] for k in ('matched', 'correct', 'wrong', 'unknown')},
                    **{'pair_'+k: available[k] for k in ('matched', 'changes', 'WC', 'CW', 'UC', 'UW', 'CU', 'WU')})

    def compare(self, arm, base):
        if not self.complete:
            return 'partial'
        a, b = self.metrics[arm], self.metrics[base]
        if not noninferior(a, b):
            return 'deterioration'
        if not noninferior(b, a):
            return 'gain'
        return 'saving' if self.work[arm]['calls'] < self.work[base]['calls'] else 'equal'


def trials(rows):
    validate(rows, STUDY)
    blocks, controls = [], {}
    pos = 0
    for repeat, block, seats, arms in plan():
        stop = pos + len(seats)*len(arms)
        chunk = rows[pos:stop]
        blocks.append((repeat, block, chunk))
        if block.condition == 'ready':
            controls[repeat, block.case] = chunk[:N]
        pos = stop
    return [Trial(r, b, chunk, controls[r, b.case]) for r, b, chunk in blocks]


def totals(group, arm):
    counts = Counter()
    for trial in group:
        counts.update(trial.metrics[arm])
    actual = work(list(chain.from_iterable(t.paths[arm] for t in group)))
    # Bound missing final answers without imputing a vote, a peer response or its influence.
    return dict(**counts, **actual, trials=len(group), complete=sum(t.complete for t in group),
                possible_correct=[counts['all_correct'], counts['all_correct'] + 3*counts['missing']])


def contrast(group, arm, base):
    labels = Counter(t.compare(arm, base) for t in group)
    result = {k: labels[k] for k in ('gain', 'saving', 'equal', 'deterioration', 'partial')}
    result['repeatable'] = (len({t.block for t in group}) == 1 and len(group) == REPEATS
                            and not labels['partial'] and not labels['deterioration']
                            and labels['gain'] >= 3)
    result['extra_calls'] = sum(t.work[arm]['calls']-t.work[base]['calls'] for t in group)
    for metric in ('correct', 'wrong', 'unknown', 'pending', 'missing'):
        result['delta_'+metric] = sum(t.metrics[arm][metric]-t.metrics[base][metric] for t in group)
    return result


def describe(group):
    if not group:
        return None
    return dict(trials=len(group), complete=sum(t.complete for t in group),
                selected=sum(t.trigger['selective'] for t in group),
                paths={k: totals(group, k) for k in PATHS},
                contrasts={arm+'_vs_'+base: contrast(group, arm, base) for arm, base in CONTRASTS})


def members(group):
    """Scores alone change here. A missing member's influence cannot be removed retrospectively."""
    out = {}
    for name in SEATS:
        item = {}
        for path in PATHS:
            counts = Counter()
            for t in group:
                answers = t.answers[path]
                if name in t.common:
                    counts.update(grades(answers[name]['facts'], t.key))
            rows = [r for t in group for r in t.paths[path] if r['member'] == name]
            item[path] = dict(correct=counts['C'], wrong=counts['W'], unknown=counts['U'],
                              missing=sum(name not in t.answers[path] for t in group), **work(rows))
        out[name] = item
    return out


def summary(panels):
    result = {}
    for mode in CONDITIONS:
        group = [t for t in panels if t.block.condition == mode]
        result[mode] = dict(
            **describe(group),
            cases={c.name: describe([t for t in group if t.block.case == c]) for c in CASES},
            by_gate={k: describe([t for t in group if t.trigger['selective'] == active])
                     for k, active in (('review', True), ('stop', False))},
            by_first={k: describe([t for t in group if t.initial_result == k])
                      for k in ('majority', 'tie', 'incomplete')},
            complete_only=describe([t for t in group if t.complete]),
            members=members(group))
    return result
