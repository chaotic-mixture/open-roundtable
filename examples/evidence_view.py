"""Generate a self-contained bilingual viewer from the six fixed paths."""
from dataclasses import asdict
import json
from pathlib import Path

from examples.civic_compare import work
from examples.evidence_compare import CONTRASTS, block, by_source, conditional_reviews, split_checkpoint, trials
from examples.evidence_run import ARMS, ISSUES, PRIORITIES, SEATS, messages, side, truth


def view_data(rows, *, checkpoint=False):
    scoring, tail = split_checkpoint(rows) if checkpoint else (rows, [])
    panels = trials(scoring, checkpoint=checkpoint)
    overview = {}
    for name in ['all', *(i.name for i in ISSUES)]:
        group = [p for p in panels if name == 'all' or p.issue.name == name]
        if not group:
            continue
        overview[name] = dict(**block(group), sources=by_source(group),
                              physical=work([r for p in group for r in p.rows]))
        if not checkpoint:
            overview[name]['exploratory_reviews'] = conditional_reviews(group)
    details = []
    for p in panels:
        votes = {}
        for name in SEATS:
            turns = {}
            for r in p.rows:
                if r['member'] != name:
                    continue
                item = {key: r[key] for key in ('status', 'attempted', 'input', 'output', 'ms') if key in r}
                item.update(r.get('answer', {}))
                turns[r['arm']] = item
            peers = []
            if any(turns[a]['attempted'] for a in ('views', 'both')):
                prompt = messages(p.issue, p.repeat, 'views', name, p.answers['first'])
                peers = json.loads(prompt[1]['content'])['anonymous_initial_preferences']
            votes[name] = dict(side=side(p.issue, p.repeat, name), matched=name in p.common,
                               peers=peers, turns=turns)
        details.append(dict(issue=p.issue.name, repeat=p.repeat, decisions=p.decisions,
                            totals={a: p.tally(a) for a in ARMS}, votes=votes))
    return dict(overview=overview, panels=details, arms=ARMS, seats=SEATS, contrasts=CONTRASTS,
                checkpoint=dict(tail=work(tail), physical=work(rows)) if checkpoint else None,
                priorities=PRIORITIES, issues={i.name: dict(**asdict(i), key=truth(i)) for i in ISSUES})


def render(rows, language='en', *, checkpoint=False):
    if language not in ('en', 'zh'):
        raise ValueError('unsupported viewer language')
    data = json.dumps(view_data(rows, checkpoint=checkpoint), ensure_ascii=True, separators=(',', ':'))
    template = Path(__file__).with_suffix('.html.in').read_text(encoding='utf8')
    return (template.replace('__LANG__', language)
            .replace('__EVIDENCE_DATA__', data.replace('<', r'\u003c').replace('&', r'\u0026')))
