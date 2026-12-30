"""A standalone, bilingual evidence explorer. Arguments are included only from a local replay."""
from dataclasses import asdict
import json
from pathlib import Path

from examples.civic_cases import ARMS, ISSUES, SEATS, truth
from examples.civic_compare import aggregate, trials, work


def view_data(rows, *, include_arguments=False):
    panels = trials(rows)
    overview = {}
    for group in ('all', 'direct', 'calculation', 'distributed'):
        selected = [p for p in panels if group == 'all' or p.issue.group == group]
        overview[group] = dict(paths={a: aggregate(selected, a) for a in ARMS},
                               complete=sum(len(p.common) == len(SEATS) for p in selected),
                               physical=work([r for p in selected for r in p.rows]))
    detail = {}
    for panel in panels:
        key = f'{panel.issue.name}-{panel.repeat}'
        seats = {}
        for seat in SEATS:
            record = {}
            for r in panel.rows:
                if r['member'] != seat:
                    continue
                turn = {k: r[k] for k in ('status', 'input', 'output', 'ms') if k in r}
                if 'answer' in r:
                    turn.update({k: v for k, v in r['answer'].items() if include_arguments or k != 'reason'})
                record[r['arm']] = turn
            seats[seat] = dict(paired=seat in panel.common, turns=record,
                               survey=panel.issue.visible(seat))
        detail[key] = dict(seats=seats, decisions=panel.decisions,
                           counts={a: panel.counts(a) for a in ARMS}, signal=panel.outcome())
    return dict(overview=overview, detail=detail, arms=ARMS, members=SEATS,
                issues={i.name: dict(**asdict(i), key=truth(i)) for i in ISSUES},
                work={s: work([r for r in rows if r['member'] == s]) for s in SEATS})


def render(rows, *, include_arguments=False, language='en'):
    if language not in ('en', 'zh'):
        raise ValueError('unsupported language')
    data = json.dumps(view_data(rows, include_arguments=include_arguments), ensure_ascii=True,
                      separators=(',', ':')).replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')
    template = Path(__file__).with_suffix('.html.in').read_text(encoding='utf8')
    return template.replace('__LANG__', language).replace('__CIVIC_DATA__', data)
