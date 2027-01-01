"""Read-only advice for two-option polls with checkable integer comparisons.

The caller supplies vetted counts and the fields each voter actually received.
A sharing recommendation identifies missing fields. It confers no permission.
"""
from collections import Counter
from dataclasses import dataclass
from operator import eq, ge, gt, le, lt

_OPERATORS = {'==': eq, '>=': ge, '>': gt, '<=': le, '<': lt}


def _name(x):
    return isinstance(x, str) and bool(x.strip())


def _count(x):
    if type(x) is not int or x < 0:
        raise ValueError('a nonnegative integer is required')
    return x


@dataclass(frozen=True)
class Comparison:
    left: str
    op: str
    right: str | int

    def __post_init__(self):
        if not _name(self.left) or not _name(self.op) or self.op not in _OPERATORS:
            raise ValueError('invalid comparison')
        if not _name(self.right):
            _count(self.right)

    @property
    def fields(self):
        return {self.left, self.right} if isinstance(self.right, str) else {self.left}

    def check(self, counts):
        """Return U if either operand is missing, preserving zero as a known count."""
        for k in self.fields.intersection(counts):
            _count(counts[k])
        if self.fields.difference(counts):
            return 'U'
        other = counts[self.right] if isinstance(self.right, str) else self.right
        return 'T' if _OPERATORS[self.op](counts[self.left], other) else 'F'


def advise(*, roster, claims, counts, visible, ballots, calls_left, credits_left):
    """Separate missing inputs, factual discrepancies and a possible preference vote.

    Only valid first voters are eligible to review. The threshold uses the whole
    roster. The proposed review costs one call and one message credit per voter.
    This pure function cannot submit a message, reserve funds or replace a vote.
    """
    _count(calls_left)
    _count(credits_left)
    if (not isinstance(roster, (tuple, list)) or not roster or not all(map(_name, roster))
            or len(set(roster)) != len(roster)):
        raise ValueError('a distinct fixed roster is required')
    if not isinstance(claims, (tuple, list)) or not claims or not all(isinstance(c, Comparison) for c in claims):
        raise ValueError('expected a nonempty ordered list of comparisons')
    if (not all(isinstance(x, dict) for x in (counts, visible, ballots))
            or not set(ballots) <= set(visible) <= set(roster)):
        raise ValueError('unknown voter or missing visibility record')
    fields = set().union(*(c.fields for c in claims))
    if set(counts) - fields:
        raise ValueError('unexpected input field')
    for n in counts.values():
        _count(n)
    for seen in visible.values():
        if (not isinstance(seen, (list, tuple, set, frozenset)) or not all(map(_name, seen))
                or not set(seen) <= set(counts) or len(seen) != len(set(seen))):
            raise ValueError('visibility must name distinct available inputs')

    votes = Counter()
    marks = Counter()
    gaps, checks = {}, {}
    for member, ballot in ballots.items():
        if (not isinstance(ballot, dict) or ballot.get('vote') not in ('A', 'B')
                or not isinstance(ballot.get('facts'), str) or len(ballot['facts']) != len(claims)
                or set(ballot['facts']) - set('TFU')):
            raise ValueError('invalid ballot')
        votes[ballot['vote']] += 1
        local = {k: counts[k] for k in visible[member]}
        if needed := fields.difference(local):
            gaps[member] = sorted(needed)
        checks[member] = ''.join(c.check(local) for c in claims)
        for reported, verified in zip(ballot['facts'], checks[member], strict=True):
            if verified == 'U':
                marks['unsupported_unknown' if reported == 'U' else 'unsupported_definite'] += 1
            elif reported == 'U':
                marks['supported_unknown'] += 1
            else:
                marks['supported_correct' if reported == verified else 'supported_wrong'] += 1

    unavailable = sorted(fields.difference(counts))
    evidence = 'request' if unavailable else 'share' if gaps else 'ready'
    threshold = len(roster)//2 + 1
    majority = next((name for name in ('A', 'B') if votes[name] >= threshold), None)
    valid = len(ballots)
    if majority:
        preference = 'settled'
    elif valid < max(2, threshold):
        preference = 'await_voters'
    elif evidence != 'ready':
        preference = 'await_evidence'
    elif min(calls_left, credits_left) < valid:
        preference = 'budget'
    else:
        preference = 'review'
    categories = ('supported_correct', 'supported_wrong', 'supported_unknown',
                  'unsupported_definite', 'unsupported_unknown')
    return dict(threshold=threshold, A=votes['A'], B=votes['B'], majority=majority,
                missing_votes=len(roster)-valid, evidence=evidence, unavailable=unavailable,
                missing_by_member=gaps, checks=checks, counts={k: marks[k] for k in categories},
                preference=preference, calls_proposed=valid if preference == 'review' else 0)
