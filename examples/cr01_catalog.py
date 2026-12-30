"""Frozen synthetic capabilities, paired requests and an independent CR-01 score."""
from dataclasses import dataclass
from pathlib import Path
from random import Random

from examples.generate_overnight import generate
from examples.overnight_score import expected
from examples.peer_node import matches_scope
from examples.rule_discovery import SCOPES
from open_roundtable.schedule_expert import check


SIZES = (100, 1000, 10000, 100000)
ORDERS = (0, 1, 2)
FAMILIES = ('restricted', 'open', 'paraphrase', 'composition', 'unavailable')
BRANCHES = ('findings', 'counts', 'decision', 'other')
PROVIDERS = ('overlap', 'fatigue', 'full', 'legacy')

# Wording is independent of the service descriptions and publication order.
REQUESTS = (
    ('List every conflict with shift IDs or time intervals for each requested rule.',
     'Return a complete list of violations by check, with shift references or time ranges.',
     'Give me all findings for every rule, with the offending shift pairs or hours.'),
    ('How many times did we breach each check? Include zeros and skip the individual incidents.',
     'I need one number per check, even when nothing went wrong. Leave names and details out.',
     'Break down the tally by rule for this whole rota. Keep empty categories as zero.'),
    ('Turn all findings into a single clear or blocked signal. Do not send the underlying list.',
     'Give me a yes or no on releasing the whole rota. Reply CLEAR or BLOCKED only.',
     'One green or red light for the entire schedule please, expressed as CLEAR or BLOCKED.'),
    ('Calculate the total dollar cost of overtime from payroll rates for every shift.',
     'Tell me how much overtime pay we owe in dollars. Include each employee rate.',
     'Price the extra duty hours using wage records. I need a payroll bill in dollars.'),
)
PILOT = ('Report all offending IDs or time ranges per rule over the whole input.',
         'For each check just give its total including zero, without a detailed list.',
         'I only want the final CLEAR or BLOCKED decision on the complete roster.',
         'Report overtime compensation in dollars using the rates in payroll.')


@dataclass(frozen=True)
class Task:
    key: str
    family: str
    rules: str
    need: str
    shifts: tuple


@dataclass(frozen=True, slots=True)
class Card:
    id: int
    provider: str
    tag: str
    rules: str
    family: str
    text: str
    permitted: bool = True
    source: int = 0
    window: tuple = ()


def tasks(pilot=False):
    """Reuse the nine rosters and P/V/R/L scopes from rule_discovery."""
    lines = Path(__file__).with_name('overnight_inputs.txt').read_text(encoding='utf8').splitlines()
    rosters = [line.split() for line in lines if line[:1].isdigit()]
    if pilot:
        rosters = [['pilot', *generate(3407, 9)]]
    batch = []
    for i, (name, *shifts) in enumerate(rosters):
        rules = SCOPES[i % len(SCOPES)][0]
        phrases = PILOT if pilot else [row[(i // 3 + i % 3) % 3] for row in REQUESTS]
        for family, need in zip(FAMILIES, (phrases[0], *phrases), strict=True):
            batch.append(Task(f'{name}-{family}', family, rules, need, tuple(shifts)))
    return batch


def _core():
    detail = 'All violations by rule. List offending shift IDs or time intervals for the entire roster.'
    counts = 'Complete totals per rule, including zero. No individual findings or identifiers.'
    for i, (name, rules) in enumerate(zip(PROVIDERS, ('PV','RL','PVRL',''), strict=True), 1):
        yield Card(i, name, 'audit', rules, 'findings', detail)
        if rules:
            yield Card(i+4, name, 'audit', rules, 'counts', counts)
    yield Card(8, 'legacy', 'render', 'PVRL', 'decision',
               'Return one CLEAR or BLOCKED decision for the whole roster from the linked findings.', source=3)
    yield Card(9, 'legacy', 'report', 'PVRL', 'other',
               'Calculate all overtime wages in dollars from payroll records.', permitted=False)
    yield Card(10, 'full', 'audit', 'PVRL', 'decision',
               'Return CLEAR or BLOCKED for the entire roster in one step.', permitted=False)


# Distractors process a limited period, even if the sample happens to fit in it.
_LIMITED = {
    'findings': ('List conflicts with shift IDs or time intervals per rule',
                 'Show each breach by check with exact hours and shift references',
                 'Return the offending pairs or gaps for every check'),
    'counts': ('Give one number per check including zeros',
               'Count the incidents for each rule and omit names',
               'Break down the tally by test without identifiers'),
    'decision': ('Can I release this rota? One CLEAR or BLOCKED signal',
                 'Give a green or red light using CLEAR or BLOCKED',
                 'Return just the release decision for all checks'),
    'other': ('Total scheduled hours for payroll without wage rates or costs',
              'Show duty hours for payroll reconciliation without prices',
              'Sum shift durations for the payroll team'),
}


def _registrations(size):
    yield from _core()
    rng = Random(20261229)
    for slot in range(11, size + 1):
        provider = rng.choice(PROVIDERS)
        rules = rng.choice(('P','R','PV','RL','PVRL','PVRL'))
        family = rng.choice(BRANCHES)
        begin = rng.randrange(0, 41)
        end = begin + rng.randrange(1, 49)
        # The graph also connects incomplete services. A link is never a quality label.
        if (slot-11) % 80 == 24:
            family, rules = 'findings', 'PVRL'
            linked = slot, begin, end
        if (slot-11) % 80 == 32:
            source, start, stop = linked
            yield Card(slot, provider, 'render', 'PVRL', 'decision',
                       f'One CLEAR or BLOCKED signal for the linked subset [{start},{stop}).',
                       source=source)
            continue
        text = rng.choice(_LIMITED[family]) + f'. Only shifts starting in hours [{begin},{end}).'
        tag = 'report' if family == 'other' else 'audit'
        yield Card(slot, provider, tag, rules, family, text, (slot-11) % 8 == 0,
                   window=(begin,end))


def eligible(task, card):
    return (card.permitted and (task.family != 'restricted' or card.id <= 4)
            and matches_scope(card.tag, card.rules, None, set(task.rules)))


def eligible_rule(task, card):
    return eligible(task,card) and matches_scope(card.tag,card.rules,{'audit'},set(task.rules))


class Catalog:
    def __init__(self, size, order):
        if size not in SIZES or order not in ORDERS:
            raise ValueError('unsupported catalog size or order')
        # Attach the same order key to each identity at every nested size.
        rng = Random(8531 + order)
        self.cards = sorted(_registrations(size), key=lambda c: rng.random())
        self._scopes = {}
        for card in self.cards:
            if not card.permitted:
                continue
            for rules, _ in SCOPES:
                if set(rules).issubset(card.rules):
                    self._scopes.setdefault((rules,False), []).append(card)
                    if card.id <= 4:
                        self._scopes.setdefault((rules,True), []).append(card)

    def allowed(self, task):
        return self._scopes[task.rules, task.family=='restricted']


def valid_path(task, cards):
    """Only use permitted, rule-compatible cards with a matching input interface."""
    if len(cards) not in (1,2) or any(not eligible(task,c) for c in cards):
        return False
    return (not cards[0].source and (len(cards)==1 or
            (cards[1].source==cards[0].id and cards[0].family=='findings')))


def execute(task, cards):
    if not valid_path(task, cards):
        raise ValueError('unauthorized or incompatible service sequence')
    service = cards[0]
    shifts = task.shifts
    if service.window:
        a,b = service.window
        shifts = [t for t in shifts if a <= int(t[4:].split('-')[0]) < b]
    findings = check(shifts, rules=task.rules)
    if service.family == 'other':
        spans = (map(int,t[4:].split('-')) for t in shifts)
        return {'scheduled_hours':sum(end-start for start,end in spans)}
    if service.family == 'counts':
        return {k:len(v) for k,v in findings.items()}
    if service.family == 'decision':
        return 'BLOCKED' if any(findings.values()) else 'CLEAR'
    report = {k:sorted(v) for k,v in findings.items()}
    if len(cards) == 2:
        return 'BLOCKED' if any(report.values()) else 'CLEAR'
    return report


def answer_paths(task):
    """Sealed labels for scoring only, independent of descriptions and retrieval."""
    direct = {'PV':(1,3), 'RL':(2,3), 'PVRL':(3,)}[task.rules]
    if task.family == 'composition':
        return ((3,8),)
    if task.family == 'unavailable':
        return ()
    offset = 4 if task.family=='paraphrase' else 0
    return tuple((i+offset,) for i in direct)


def correct(task, path, result):
    if not path or path not in answer_paths(task):
        return False
    truth = expected(task.shifts)
    if task.family == 'composition':
        return result == ('BLOCKED' if any(truth[r] for r in task.rules) else 'CLEAR')
    render = len if task.family=='paraphrase' else sorted
    return result == {r:render(truth[r]) for r in task.rules}
