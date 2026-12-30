"""Fixed, local-only test of arithmetic advice for one voter on paired public cases."""
import argparse
from contextlib import closing
from dataclasses import asdict, dataclass
from functools import partial
from itertools import permutations
import json
from pathlib import Path
import sqlite3

from examples import civic_run as journal, transit_debate
from examples.civic_audit import accounts, read_only, validate
from examples.civic_cases import LIMIT, LOCAL, canonical
from examples.evidence_run import ISSUES, PRIORITIES, RULE, SCHEMA, parse
from open_roundtable.core import Kernel

ARMS = ('raw', 'extract', 'counts')
MODELS = (LOCAL, 'qwen3.5:9b')
ORDERS = tuple(permutations(ARMS))
# Each center gives exactly equal target counts. Report zero is B on internet.
CENTERS = {
    'shade': ((4200, 30, 1800, 70), (3600, 35, 2100, 60), (3200, 27, 1800, 48),
              (5000, 24, 2500, 48), (3900, 40, 2000, 78), (4500, 28, 2800, 45)),
    'internet': ((6000, 35, 3000, 70), (5400, 40, 2400, 90), (6600, 30, 3300, 60),
                 (7200, 39, 3600, 78), (4800, 36, 2700, 64), (5200, 45, 2600, 90)),
    'meals': ((4000, 40, 2000, 80), (2800, 55, 2200, 70), (3600, 50, 2400, 75),
              (4200, 36, 2100, 72), (3000, 54, 1800, 90), (3200, 60, 2400, 80)),
}
TEXT = {
    'shade': ('Street audit for A: {} people per day, {}% children.',
              'School audit for B: {} people per day, {}% children.', 'children per day'),
    'internet': ('Public access survey for B: {} households use it, {}% previously without access.',
                 'Voucher survey for A: {} households use it, {}% previously without access.',
                 'newly connected households per month'),
    'meals': ('School register for A: {} children, {}% priority.',
              'Delivery register for B: {} children, {}% priority.', 'priority children per week'),
}


@dataclass(frozen=True)
class Case:
    name: str
    theme: str
    seed: int
    values: tuple
    higher: bool
    boundary: str

    @property
    def source(self):
        return next(i for i in ISSUES if i.name == self.theme)

    @property
    def records(self):
        a, x, b, y = self.values
        options = 'BA' if self.theme == 'internet' else 'AB'
        return {option: dict(total=n, target_percent=p) for option, n, p in
                zip(options, (a, b), (x, y), strict=True)}

    @property
    def reports(self):
        a, x, b, y = self.values
        first, second, _ = TEXT[self.theme]
        return first.format(a, x), second.format(b, y)

    @property
    def key(self):
        a, x, b, y = self.values
        if self.theme == 'shade':
            first, second = a < 4000, y >= 50
        elif self.theme == 'internet':
            first, second = a*x >= 200000, b >= 3000
        else:
            first, second = a*x >= 160000, b*y < 162000
        return ''.join('T' if bit else 'F' for bit in (first, second, self.higher))


def plan(model=LOCAL, series=0):
    if model not in MODELS or type(series) is not int or series not in (0, 1):
        raise ValueError('unknown model or seed series')
    for idx, (theme, centers) in enumerate(CENTERS.items()):
        for j, (a, x, b, y) in enumerate(centers):
            if a*x != b*y:
                raise ValueError('expected equal center')
            equality = j in (0, 3, 4)
            for pos in (0, 1):
                higher = (idx+j+pos) % 2 == 0
                shift = 1 if higher else (0 if equality else -1)
                values = (a, x+shift*(1-j%2), b, y-shift*(j%2))
                if (values[0]*values[1] > values[2]*values[3]) != higher:
                    raise ValueError('unexpected comparison')
                case = Case(theme+'-'+'xy'[pos], theme, 61000 + 10000*series + idx*6 + j, values, higher,
                            'equality' if equality else 'reversal')
                yield j+1, case, (model,), ORDERS[j] if pos == 0 else ORDERS[j][::-1]


def supplement(arm, records, unit):
    """A non-voting script sees numbers, never the claims, key or a prior ballot."""
    if arm not in ARMS or set(records) != {'A', 'B'}:
        raise ValueError('unsupported supplement')
    if arm == 'raw':
        return None
    table = {}
    for option, fields in records.items():
        total, share = fields['total'], fields['target_percent']
        if (set(fields) != {'total', 'target_percent'} or type(total) is not int or total < 0
                or type(share) is not int or not 0 <= share <= 100):
            raise ValueError('invalid source')
        table[option] = dict(fields)
        if arm == 'counts':
            number, remainder = divmod(total*share, 100)
            if remainder:
                raise ValueError('this experiment requires whole-person counts')
            table[option]['target_count'] = number
    return dict(unit=unit, records=table)


def messages(case, repeat, arm, seat, first):
    if seat not in MODELS or first:
        raise ValueError('only fresh local polls are permitted')
    source = case.source
    local, other = case.reports
    payload = dict(options=dict(zip('AB', source.options)), brief=source.brief,
                   claims=dict(zip(('q1', 'q2', 'q3'), source.claims)),
                   priorities=PRIORITIES, local_source=local, additional_source=other)
    extra = supplement(arm, case.records, TEXT[case.theme][2])
    if extra is not None:
        payload['supplement'] = extra
    return [dict(role='system', content=RULE), dict(role='user', content=canonical(payload))]


def design(model=LOCAL, series=0):
    return dict(version='arithmetic-1', model=model, arms=ARMS, rule=RULE, schema=SCHEMA,
                priorities=PRIORITIES, temperature=0.5, context=4096, think=False,
                cases=[dict(pair=r, **asdict(c), key=c.key, reports=c.reports, order=order)
                       for r, c, _, order in plan(model, series)],
                issues=[dict(name=i.name, options=i.options, claims=i.claims, brief=i.brief)
                        for i in ISSUES],
                text=TEXT, credits=2, calls=1, limit=LIMIT)


def settings(model=LOCAL, series=0):
    return journal.Study(partial(design, model, series), partial(plan, model, series),
                         messages, parse, ARMS, tuple(PRIORITIES))


STUDY = settings()


def local(name, msg, row, *, limit, local_digest, seed):
    if name not in MODELS or not local_digest:
        raise ValueError('local model required')
    return transit_debate.request(name, msg, row, limit=limit, local_digest=local_digest,
                                  local_format=SCHEMA, local_seed=seed)


def single(kernel, title, name, kind, budget):
    topic = kernel.create(title, credits=budget)
    kernel.join(topic, name, kind=kind)
    kernel.start(topic)
    return topic


def collect(db, kernel, dispatch=None, study=STUDY):
    pinned = journal.read_design(db, study)
    rows = []
    slots = []
    for repeat, case, (model,), order in study.plan():
        for arm in order:
            slot = journal.slot_id(repeat, case, arm, model)
            slots.append(slot)
            prompt = messages(case, repeat, arm, model, {})
            extra = json.loads(prompt[1]['content']).get('supplement')
            if extra is not None:
                advice = single(kernel, slot+'/advice', 'arithmetic', 'expert', 1)
                if not kernel.post(advice, 'arithmetic', canonical(extra)):
                    raise ValueError('advice unfunded')
            topic = single(kernel, slot, model, 'model', 2-int(extra is not None))
            route = partial(dispatch, seed=case.seed) if dispatch else None
            result = journal.turn(db, slot, model, prompt, pinned, route, study)
            if journal.charged(result) and not kernel.post(topic, model, canonical(result)):
                raise ValueError('voter unfunded')
            if 'answer' in result:
                option = case.source.options['AB'.index(result['answer']['vote'])]
                version = kernel.propose(topic, option, previous_version=0)
                kernel.vote(topic, model, True, version=version)
                if kernel.get(topic)['state'] != 'RESOLVED':
                    raise ValueError('unexpected single-voter tally')
            rows.append(dict(repeat=repeat, issue=case.name, arm=arm, member=model, **result))
    if slots != [r[0] for r in db.execute('SELECT slot FROM turns ORDER BY rowid')]:
        raise ValueError('slot order mismatch')
    validate(rows, study)
    return rows


def replay(folder, study=STUDY):
    with (closing(read_only(folder/'receipts.sqlite3')) as db,
          closing(read_only(folder/'ledger.sqlite3')) as saved, closing(Kernel(':memory:')) as expected):
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('invalid journal')
        rows = collect(db, expected, study=study)
        if accounts(saved) != accounts(expected.db):
            raise ValueError('advisory ledger differs from receipts')
        return rows


def live(folder, resume, study=STUDY):
    profile = transit_debate.installed_profile(transit_debate.api, study.design()['model'])
    if not resume:
        folder.mkdir(parents=True, exist_ok=False)
    elif not (folder/'receipts.sqlite3').is_file() or (folder/'ledger.sqlite3').exists():
        raise ValueError('select an unfinished journal')
    with closing(sqlite3.connect(folder/'receipts.sqlite3')) as db, closing(Kernel(':memory:')) as kernel:
        if not resume:
            journal.initialize(db, profile['digest'], study)
        if journal.read_design(db, study) != profile['digest']:
            raise ValueError('local model changed')
        collect(db, kernel, local, study)
        with (folder/'ledger.sqlite3').open('xb'):
            pass
        with closing(sqlite3.connect(folder/'ledger.sqlite3')) as target:
            kernel.db.backup(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', type=Path)
    parser.add_argument('--live-local', action='store_true')
    parser.add_argument('--model', choices=MODELS, default=LOCAL)
    parser.add_argument('--series', type=int, choices=(0, 1), default=0)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if not args.live_local:
        if args.folder or args.resume:
            parser.error('local inference requires --live-local')
        print(json.dumps(design(args.model, args.series), indent=2))
    elif args.folder is None:
        parser.error('provide a new folder for the local study')
    else:
        live(args.folder, args.resume, settings(args.model, args.series))


if __name__ == '__main__':
    main()
