"""Rebuild and compare the two measured CR-01C routes and the offline gate projection."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

from examples.cr01b_run import _validate
from examples.cr01c_intent import OUTPUTS, POLICIES, samples
from examples.cr01c_run import paired
from examples.discussion_experiment import _csv


def _turn(row):
    choice = row['guess']
    opinion = None if choice=='invalid' else dict(rank=[OUTPUTS.index(choice)+1],use=1)
    turn = dict(opinion=opinion,stop=row['stop'],seconds=float(row['seconds']),
                prompt=int(row['prompt']),generated=int(row['generated']),
                cached=int(row['cached']) if row['cached'] else None)
    _validate(turn)
    return turn


def read_rows(path):
    source = Path(path)
    with source.open(encoding='utf8',newline='') as f:
        rows = list(csv.DictReader(f,strict=True))
    expected = []
    for i,(sample,case) in enumerate(samples()):
        group = rows[3*i:3*i+3]
        if len(group)!=3:
            raise ValueError('incomplete group')
        replay,_ = paired(sample,case,_turn(group[1]),account=False)
        for row,record in zip(replay,group,strict=True):
            if row['policy']!='gate':
                value = float(record['local_seconds'])
                if not math.isfinite(value) or value<0:
                    raise ValueError('invalid operation time')
                row['local_seconds'] = value
            expected.append(row)
    if _csv(expected)!=source.read_text(encoding='utf8').encode():
        raise ValueError('unexpected plan, order, budget, score or receipt')
    return expected


def stats(rows):
    totals = ('recognized answerable ambiguous absent solved refused clarified score strict wrong detail '
              'blocked delegated chats word_checks lookups components credits').split()
    out = {k:sum(r[k] for r in rows) for k in totals}
    out['n'] = len(rows)
    out['invalid'] = sum(r['guess']=='invalid' for r in rows)
    out['requested_clarification'] = sum(r['guess']=='clarify' for r in rows)
    turns = [r for r in rows if r['chats']]
    for k in ('prompt','generated','cached'):
        out[k] = sum(r[k] for r in turns) if all(r[k] is not None for r in turns) else None
    if rows[0]['policy']!='gate':
        latency = sorted(r['seconds'] for r in turns)
        out.update(model_seconds=sum(latency),online_seconds=sum(latency)+sum(r['local_seconds'] for r in rows),
                   median_seconds=median(latency) if turns else None,
                   p95_seconds=latency[math.ceil(.95*len(turns))-1] if turns else None)
    return out


def summary(rows,by='sample'):
    result = {}
    for label in dict.fromkeys(r[by] for r in rows):
        data = [r for r in rows if r[by]==label]
        arms = {p:{r['case']:r for r in data if r['policy']==p} for p in POLICIES}
        if len(data)!=3*len(arms['model']) or any(d.keys()!=arms['model'].keys() for d in arms.values()):
            raise ValueError('unmatched answers')
        for p,items in arms.items():
            s = stats(list(items.values()))
            s['wins_over_words'] = sum(r['score']>arms['words'][k]['score'] for k,r in items.items())
            s['losses_to_words'] = sum(r['score']<arms['words'][k]['score'] for k,r in items.items())
            result.setdefault(label,{})[p] = s
    return result


def table(data):
    print('| Sample | Route | Intent | Delivered | Refused | Clarified | Overall | Wrong | Detail | '
          'Blocked | Chats | In | Out | Credits | Online s |')
    print('| --- | --- |'+' ---: |'*13)
    for label,arms in data.items():
        for p,s in arms.items():
            def ratio(a,b):
                return f'{s[a]}/{s[b]}' if s[b] else '-'
            cells = [label,'gate (projected)' if p=='gate' else p,
                     ratio('recognized','n'),ratio('solved','answerable'),ratio('refused','absent'),
                     ratio('clarified','ambiguous'),ratio('score','n'),
                     *[s[k] for k in ('wrong','detail','blocked','chats','prompt','generated','credits')],
                     '-' if p=='gate' else round(s['online_seconds'],4)]
            print('|',' | '.join(map(str,cells)),'|')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('metrics',type=Path,nargs='?',default=Path(__file__).with_name('cr01c_local.csv'))
    p.add_argument('--sample',choices=('repeat','challenge'))
    p.add_argument('--by',choices=('sample','condition','expected'),default='sample')
    p.add_argument('--table',action='store_true')
    a = p.parse_args()
    if a.by!='sample' and not a.sample:
        p.error('choose one sample before grouping the requests')
    try:
        rows = read_rows(a.metrics)
        data = summary([r for r in rows if not a.sample or r['sample']==a.sample],a.by)
        if a.table:
            table(data)
        else:
            print(json.dumps(dict(projected=['gate'],groups=data),indent=2,allow_nan=False))
    except (TypeError,ValueError,KeyError,csv.Error,OSError) as exc:
        p.error('invalid export ('+type(exc).__name__+')')


if __name__=='__main__':
    main()
