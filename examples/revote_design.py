"""Public, fixed inputs for a prospective six-seat review experiment."""
from dataclasses import asdict, dataclass

from examples import civic_run, evidence_run
from examples.arithmetic_advice import supplement
from examples.civic_cases import BUDGET, LIMIT, MAJORITY, SEATS, canonical, digest

VERSION = 'selective-review-1'
CALCULATION = 'whole-priority-count-1'
REPEATS = 4
CONDITIONS = ('split', 'ready')
REVIEWS = ('full', 'selective')
N = len(SEATS)
TRIGGER = '2+ valid first votes and neither A nor B has 4 votes'
RULE = (evidence_run.RULE + ' A source card is a public report with an exact, non-voting '
        'calculation. target_count is the number of priority participants, not a policy '
        'recommendation. If a card is absent, its numbers are unknown.')


@dataclass(frozen=True)
class Case:
    name: str
    options: tuple[str, str]
    brief: str
    unit: str
    figures: tuple[tuple[int, int], tuple[int, int]]
    claims: tuple[str, str, str]


CASES = (
    Case('languages', ('Translated notices', 'Live interpreters'),
         'A mails translated notices in the twelve most common languages. B provides real-time '
         'interpreters in any language at municipal appointments. A covers routine information, '
         'B allows questions about individual cases. Priority households have no fluent reader '
         'of the municipal language. Each report counts distinct households served per year.',
         'households', ((5200, 25), (2400, 55)),
         ('A serves at least 1320 priority households.',
          'B serves more than 1300 priority households.',
          'B serves strictly more priority households than A.')),
    Case('repairs', ('Permanent repair desks', 'Mobile repair workshops'),
         'A opens permanent desks at the central reuse hall with same-day repairs. B visits '
         'outlying neighborhoods monthly and teaches people how to repair their own devices. '
         'Priority residents have no car. Each report counts distinct residents served per year.',
         'residents', ((2250, 48), (1500, 72)),
         ('A serves at least 1080 priority residents.',
          'B serves more than 1080 priority residents.',
          'A serves strictly more priority residents than B.')),
    Case('swimming', ('Small-group lessons', 'Free weekend entry'),
         'A offers a term of instructor-led swimming lessons. B waives pool admission fees '
         'every weekend, with no lessons. Priority children live in households below the '
         'city income threshold. Each report counts distinct children served per year.',
         'children', ((1800, 75), (4200, 25)),
         ('A serves more than 1250 priority children.',
          'B serves fewer than 1050 priority children.',
          'A serves strictly more priority children than B.')),
)
# Separate scoring key. Neither the expert nor a model receives it.
KEYS = {'languages': 'FTT', 'repairs': 'TFF', 'swimming': 'TFT'}


@dataclass(frozen=True)
class Block:
    case: Case
    condition: str

    @property
    def name(self):
        return self.case.name + '-' + self.condition

    @property
    def options(self):
        return self.case.options


def source_id(case):
    if case not in CASES:
        raise ValueError('unregistered public input')
    return digest([CALCULATION, asdict(case)])


def calculate(case):
    key = source_id(case)
    fields = {option: dict(total=n, target_percent=share)
              for option, (n, share) in zip('AB', case.figures, strict=True)}
    return dict(source=key, version=CALCULATION, **supplement('counts', fields, case.unit))


def check_note(case, note):
    """Validate the binding and integer identities without inferring a claim or a vote."""
    if (not isinstance(note, dict) or set(note) != {'source', 'unit', 'version', 'records'}
            or note['source'] != source_id(case) or note['version'] != CALCULATION
            or note['unit'] != case.unit or not isinstance(note['records'], dict)
            or set(note['records']) != {'A', 'B'}):
        raise ValueError('unbound calculation')
    for option, (n, percent) in zip('AB', case.figures, strict=True):
        row = note['records'][option]
        if (not isinstance(row, dict) or set(row) != {'total', 'target_count', 'target_percent'}
                or any(type(v) is not int for v in row.values()) or row['total'] != n
                or row['target_percent'] != percent or row['target_count']*100 != n*percent):
            raise ValueError('incorrect calculation')


def side(case, repeat, seat):
    return 'AB'[(SEATS.index(seat) + CASES.index(case) + int(repeat in (2, 3))) % 2]


def plan():
    """Cross source visibility and review order, with all four combinations per case."""
    for repeat in range(1, REPEATS + 1):
        start = (repeat-1) % len(CASES)
        for case in CASES[start:] + CASES[:start]:
            offset = (repeat-1 + CASES.index(case)) % 4
            modes = CONDITIONS if offset % 2 == 0 else CONDITIONS[::-1]
            pos = (repeat-1 + 2*CASES.index(case)) % N
            seats = SEATS[pos:] + SEATS[:pos]
            for condition in modes:
                order = REVIEWS if (offset < 2) == (condition == 'split') else REVIEWS[::-1]
                yield repeat, Block(case, condition), seats, ('first', *order)


def gate(first):
    """Resolve this before either review. Do not consult another poll, facts or grades."""
    if not set(first) <= set(SEATS) or any(a['vote'] not in ('A', 'B') for a in first.values()):
        raise ValueError('invalid first ballot')
    enough = len(first) >= 2
    decision = civic_run.majority(first)
    return dict(valid=len(first), A=sum(a['vote'] == 'A' for a in first.values()),
                B=sum(a['vote'] == 'B' for a in first.values()), decision=decision,
                full=enough, selective=enough and decision in ('tie', 'incomplete'))


def messages(block, repeat, arm, seat, first, *, note=None):
    """A closed protocol. A first voter cannot see a missing source, the gate or peer facts."""
    if (block.condition not in CONDITIONS or seat not in SEATS or arm not in ('first', *REVIEWS)
            or type(repeat) is not int or not 1 <= repeat <= REPEATS):
        raise ValueError('unregistered request')
    case = block.case
    if note is None:
        note = calculate(case)
    check_note(case, note)
    own = side(case, repeat, seat)
    options = 'AB' if block.condition == 'ready' or arm != 'first' else own
    payload = dict(options=dict(zip('AB', case.options)), brief=case.brief,
                   claims=dict(zip(('q1', 'q2', 'q3'), case.claims)),
                   priorities=evidence_run.PRIORITIES, unit=note['unit'],
                   source_cards={option: note['records'][option] for option in options})
    if arm != 'first':
        if seat not in first or not gate(first)[arm]:
            raise ValueError('unfunded review')
        peers = [s for s in SEATS if s != seat and s in first]
        peers.sort(key=lambda s: digest([case.name, repeat, seat, s]))
        votes = [evidence_run.ballot(first[s]) for s in peers]
        payload.update(your_initial_ballot=evidence_run.ballot(first[seat]), task=evidence_run.TASK,
                       anonymous_initial_preferences=[dict(vote=v['vote'], reason=v['reason']) for v in votes])
    return [dict(role='system', content=RULE), dict(role='user', content=canonical(payload))]


def design():
    return dict(version=VERSION, cases=[asdict(c) for c in CASES], keys=KEYS,
                calculation=CALCULATION, rule=RULE, task=evidence_run.TASK, trigger=TRIGGER,
                priorities=evidence_run.PRIORITIES, schema=evidence_run.SCHEMA,
                seats=SEATS, repeats=REPEATS, calls_per_path=BUDGET, credits_per_path=BUDGET,
                majority=MAJORITY, output_limit=LIMIT, timeout=evidence_run.TIMEOUT,
                shared_source_credits=len(CASES), maximum_model_calls=sum(len(arms)*N for *_, arms in plan()),
                order=[(r, block.name, seats, arms, [side(block.case, r, s) for s in seats])
                       for r, block, seats, arms in plan()])


class ProspectiveStudy(civic_run.Study):
    def eligible(self, arm, name, first):
        return arm == 'first' or (name in first and gate(first)[arm])


STUDY = ProspectiveStudy(design, plan, messages, evidence_run.parse, ('first',),
                         tuple(evidence_run.PRIORITIES), preflight_checks=2,
                         before_reservation=evidence_run.check_window)
