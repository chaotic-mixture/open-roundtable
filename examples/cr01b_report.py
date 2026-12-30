"""Offline paired scores for CR-01B. Reconstruct decisions and check tool outcomes locally."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import median

from examples.cr01_catalog import BRANCHES, execute
from examples.cr01_search import BRANCH_TITLES, overlap, terms
from examples.cr01b_cases import cases, verified
from examples.cr01b_policy import LIVE, SHADOW, contract_pick, evaluate
from examples.cr01b_run import _validate, schedule
from examples.cr01b_transport import MODELS


TEXT = set('case condition scope policy model first_status first_rank first_path last_rank '
           'last_path status parent_stop child_stop'.split())
TIMES = ('search_seconds','execution_seconds')
STAGES = ('parent','child')


def _read(k,v):
    if v=='' and k.startswith(('parent_','child_')):
        return None
    if k in TEXT:
        return v
    n = float(v) if k.endswith('_seconds') else int(v)
    if n<0 or not math.isfinite(n):
        raise ValueError('invalid measurement')
    return n


def _pick(row,case,slot):
    parent = slot=='parent'
    prefix = 'first_' if parent else 'last_'
    state = row['first_status' if parent else 'status']
    menu = case.first if parent else case.child
    positions = {str(card.id):i for i,card in enumerate(menu,1)}
    if state=='invalid':
        return None
    if state=='bad_index':
        # Invalid indices were discarded at the public boundary. Recreate the same error.
        return dict(rank=[0],use=1)
    rank = [positions[i] for i in row[prefix+'rank'].split('|') if i]
    path = row[prefix+'path']
    return dict(rank=rank,use=len(path.split('|')) if path else 0)


def _replay(row,case,policy):
    def ask(slot,request):
        data = {k:row[slot+'_'+k] for k in ('prompt','generated','cached','seconds','stop')}
        data['opinion'] = _pick(row,case,slot)
        _validate(data)
        return data
    result,_ = evaluate(case,policy,row['model'],ask,account=False)
    for name in TIMES:
        result[name] = None if policy in SHADOW else row[name]
    return result


def read_rows(path,*,pilot=False):
    expected = {(c.key,p):c for c,p in schedule(pilot)}
    fields = set(evaluate(cases()[0],'contract',MODELS['local'],None,account=False)[0])
    with Path(path).open(encoding='utf8',newline='') as stream:
        reader = csv.reader(stream,strict=True)
        header = next(reader,[])
        if set(header)!=fields or len(header)!=len(fields):
            raise ValueError('wrong metrics header')
        rows = [{k:_read(k,v) for k,v in zip(header,line,strict=True)} for line in reader]
    if not rows or len({r['model'] for r in rows})!=1 or rows[0]['model'] not in MODELS.values():
        raise ValueError('require one complete model cohort')
    for row in rows:
        case = expected.pop((row['case'],row['policy']),None)
        if case is None:
            raise ValueError('duplicate or unknown case')
        if _replay(row,case,row['policy'])!=row:
            raise ValueError('inconsistent plan, score or charges')
    if expected:
        raise ValueError('incomplete cohort')
    return rows


def shadows(rows):
    """Use the same first and child decisions. No replay may add a chooser call."""
    by_case = {c.key:c for c in cases()}
    for row in rows:
        if row['policy']=='automatic':
            for policy in SHADOW:
                out = _replay(row,by_case[row['case']],policy)
                if out['chats']>row['chats']:
                    raise ValueError('unobserved chooser call')
                yield out


def stats(rows):
    n = len(rows)
    if not n:
        raise ValueError('no rows')
    def total(k):
        return sum(r[k] for r in rows)
    def calls(k):
        return [r[s+'_'+k] for r in rows for s in STAGES if r[s+'_prompt'] is not None]
    def rate(x,d):
        return x/d if d else None
    yes = total('answerable')
    no = n-yes
    wrong_absent = sum(r['wrong'] for r in rows if not r['answerable'])
    result = {k:total(k) for k in ('score','solved','refusal','wrong','chats','delegated','checks',
                                   'checked','repaired','lost_refusal','recovered','components',
                                   'lookups','credits','unsettled')}
    result.update(n=n,yes=yes,no=no,completion=rate(total('solved'),yes),
                  wrong_rate=rate(total('wrong'),n),absent_wrong=wrong_absent,
                  absent_wrong_rate=rate(wrong_absent,no),refusal_rate=rate(total('refusal'),no))
    keys = ('prompt','generated','cached')
    for k in keys:
        values = calls(k)
        result[k] = sum(values) if None not in values else None
    if rows[0]['policy'] not in SHADOW:
        latencies = sorted(calls('seconds'))
        result.update(online_seconds=sum(latencies)+sum(total(k) for k in TIMES),
                      chat_seconds=sum(latencies),median_seconds=median(latencies) if latencies else None,
                      p95_seconds=latencies[math.ceil(0.95*len(latencies))-1] if latencies else None,
                      output_limit=calls('stop').count('length'))
    return result


def contrast(rows,candidate,baseline='automatic'):
    groups = [{r['case']:r for r in rows if r['policy']==p} for p in (candidate,baseline)]
    a,b = groups
    if not a or a.keys()!=b.keys() or 2*len(a)!=sum(r['policy'] in (candidate,baseline) for r in rows):
        raise ValueError('unmatched comparison')
    earlier = ('first_rank','first_path','first_status')
    def delta(field):
        return sum(a[k][field]-b[k][field] for k in a)
    return dict(matches=len(a),wins=sum(a[k]['score']>b[k]['score'] for k in a),
                losses=sum(a[k]['score']<b[k]['score'] for k in a),
                changed_first=sum(any(a[k][f]!=b[k][f] for f in earlier) for k in a),
                extra_solved=delta('solved'),extra_refusals=delta('refusal'),
                extra_wrong=delta('wrong'),extra_chats=delta('chats'),extra_credits=delta('credits'),
                handoffs_avoided=-delta('delegated'))


def word_check(rows):
    """Replace only the explicit output field with the original tree's word match.

    This exploratory diagnostic runs local tools and uses no new model calls.
    Keep the original task, allowed menus and sealed score unchanged.
    """
    controls = {r['case']:r for r in rows if r['policy']=='contract'}
    outcomes = []
    for case in cases():
        tokens = terms(case.task.need)
        guessed = max(BRANCHES,key=lambda b:overlap(tokens,terms(BRANCH_TITLES[b])))
        pick = contract_pick(case.task,guessed,case.first)
        handoff = pick.status=='declined'
        if handoff:
            pick = contract_pick(case.task,guessed,case.child)
        result = execute(case.task,pick.path) if pick.path else None
        solved = verified(case,pick.path,result)
        refused = not case.targets and pick.status=='declined'
        correct = int(solved or refused)
        # One additional test credit for extracting the type from the request.
        credits = 1+2*(1+int(handoff))+len(pick.path)
        if credits>7:
            raise ValueError('over budget')
        outcomes.append(dict(case=case.key,condition=case.condition,guess=guessed,
                             answerable=bool(case.targets),solved=solved,refusal=refused,
                             wrong=bool(pick.path) and not solved,score=correct,credits=credits,
                             delegated=handoff,change=correct-controls[case.key]['score']))
    totals = {k:sum(r[k] for r in outcomes) for k in
              ('answerable','solved','refusal','wrong','score','delegated','credits')}
    return dict(diagnostic='word_match',n=len(outcomes),totals=totals,
                changed=[r for r in outcomes if r['change']])


def check_costs(rows):
    """Post hoc upper bound on savings from reusing the existing 'after missing' marker."""
    index = {c.key:c for c in cases()}
    result = {}
    for name in ('all','0','1'):
        group = [r for r in rows if name=='all' or str(r['order'])==name]
        base = sum(r['credits'] for r in group if r['policy']=='automatic')
        live = [r for r in group if r['policy']=='selective']
        charged = sum(r['credits'] for r in live)
        missing = failed_visible = repaired = 0
        for r in live:
            if not r['checked']:
                continue
            cards = {c.id:c for c in index[r['case']].first}
            source = cards[int(r['first_path'])].source
            if source not in cards:
                if r['repaired'] or not r['delegated']:
                    raise ValueError('missing producer cannot be repaired')
                missing += 1
            elif r['repaired']:
                repaired += 1
            else:
                failed_visible += 1
        result[name] = dict(n=len(live),checks=repaired+missing+failed_visible,
                            repaired=repaired,missing_input=missing,visible_but_failed=failed_visible,
                            automatic_credits=base,selective_credits=charged,
                            projected_floor=charged-missing,room_to_tie=base-(charged-missing))
    return dict(diagnostic='missing_input_marker',groups=result)


def summary(rows,by='all',*,diagnostic=False):
    buckets = defaultdict(list)
    policies = ('automatic',*SHADOW) if diagnostic else LIVE
    if diagnostic:
        rows = [r for r in rows if r['policy']=='automatic']+list(shadows(rows))
    for r in rows:
        label = 'all' if by=='all' else str(r[by])
        buckets[label].append(r)
    result = {}
    for label,group in buckets.items():
        measures = {p:stats([r for r in group if r['policy']==p]) for p in policies}
        paired = {p:contrast(group,p) for p in policies[1:]}
        result[label] = dict(measures=measures,paired=paired)
    return result


def table(report):
    print('| Group | Policy | Solved | Absent wrong | Refused | Wrong | Handoffs | Fixed | Calls | '
          'Input | Output | Credits | Online s | Wins / losses vs automatic |')
    print('| --- | --- |'+' ---: |'*12)
    def ratio(n,d):
        return f'{n}/{d}' if d else '-'
    for label,bucket in report.items():
        for policy,v in bucket['measures'].items():
            pair = bucket['paired'].get(policy)
            cells = [label,policy,ratio(v['solved'],v['yes']),ratio(v['absent_wrong'],v['no']),
                     ratio(v['refusal'],v['no']),ratio(v['wrong'],v['n']),v['delegated'],v['repaired'],
                     v['chats'],v['prompt'],v['generated'],v['credits'],
                     round(v['online_seconds'],3) if 'online_seconds' in v else '-',
                     f"{pair['wins']} / {pair['losses']}" if pair else '-']
            print('|',' | '.join(map(str,cells)),'|')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('metrics',nargs='?',type=Path,default=Path(__file__).with_name('cr01b_local.csv'))
    p.add_argument('--by',choices=('all','order','condition','scope'),default='all')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--diagnostic',action='store_true',help='project the automatic replies through the interventions')
    mode.add_argument('--word-check',action='store_true',help='infer the output from words for the typed control')
    mode.add_argument('--check-costs',action='store_true',help='estimate savings from the missing-input marker')
    p.add_argument('--table',action='store_true')
    a = p.parse_args()
    try:
        rows = read_rows(a.metrics)
        if a.word_check or a.check_costs:
            if a.table or a.by!='all':
                p.error('this diagnostic returns one JSON report')
            print(json.dumps(word_check(rows) if a.word_check else check_costs(rows),indent=2))
            return
        report = summary(rows,a.by,diagnostic=a.diagnostic)
        if a.table:
            if a.diagnostic:
                print('Projected work from Automatic receipts. No extra inference.')
                print()
            table(report)
        else:
            print(json.dumps(dict(model=rows[0]['model'],diagnostic=a.diagnostic,groups=report),indent=2))
    except (ValueError,TypeError,KeyError,OSError,csv.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
