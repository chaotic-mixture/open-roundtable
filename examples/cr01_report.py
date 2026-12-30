"""Summarize paired CR-01 measurements without a model or raw model text."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path

from examples.cr01_audit import check_rows, replay_cards
from examples.cr01_catalog import ORDERS
from examples.cr01_search import ROUTES


TEXT = set('case family rules route first_menu first_rank first_path first_status final_menu '
           'final_rank final_path status'.split())
OPTIONAL = {'recall3','retrieved_recall3','cached_tokens'}
COSTS = ('chat_calls','embed_calls','input_tokens','output_tokens','cached_tokens','embed_tokens',
         'credits','lookups','components','unsettled','truncated','child_input','child_output',
         'child_seconds','child_search_seconds','search_seconds','chat_seconds','embed_seconds',
         'execution_seconds')
FIELDS = TEXT | OPTIONAL | set(COSTS) | set(
    'size order pool answerable gold first_bytes menu_hit hit3 first_wrong first_solved first_refusal '
    'wrong solved refusal score delegated child_bytes'.split())


def _parse(k,v):
    if k in TEXT:
        return v
    if k in OPTIONAL and v=='':
        return None
    x = float(v) if k.endswith(('_seconds','recall3')) else int(v)
    if not math.isfinite(x) or x<0:
        raise ValueError(f'invalid {k}')
    return x


def read_rows(path):
    with path.open(encoding='utf8',newline='') as src:
        data = csv.reader(src,strict=True)
        header = next(data,[])
        if len(header)!=len(FIELDS) or set(header)!=FIELDS:
            raise ValueError('wrong CR-01 export columns')
        rows = [{k:_parse(k,v) for k,v in zip(header,row,strict=True)} for row in data]
    check_rows(rows)
    return rows


def online(r):
    return sum(r[k] for k in ('chat_seconds','embed_seconds','search_seconds','execution_seconds'))


def _stats(rows):
    def total(key):
        return sum(r[key] for r in rows if r[key] is not None)
    n = len(rows)
    yes = total('answerable')
    no = n-yes
    def fraction(x,d):
        return x/d if d else None
    costs = {k:total(k) for k in COSTS}
    if any(r['cached_tokens'] is None for r in rows):
        costs['cached_tokens'] = None
    attempted = sum(r['status'] in ('bad_index','selected','incompatible') for r in rows)
    return dict(trials=n,answerable=yes,unavailable=no,
                menu_hits=total('menu_hit'),retrieved_recall3=fraction(total('retrieved_recall3'),yes),
                menu_coverage=fraction(total('menu_hit'),yes),
                recall3=fraction(total('recall3'),yes),hits=total('hit3'),path_coverage=fraction(total('hit3'),yes),
                first_wrong=total('first_wrong'),wrong=total('wrong'),
                wrong_rate=fraction(total('wrong'),n),attempted=attempted,
                wrong_among_attempts=fraction(total('wrong'),attempted),
                first_absent_wrong=sum(r['first_wrong'] for r in rows if not r['answerable']),
                absent_wrong=sum(r['wrong'] for r in rows if not r['answerable']),
                absent_wrong_rate=fraction(sum(r['wrong'] for r in rows if not r['answerable']),no),
                first_solved=total('first_solved'),solved=total('solved'),
                completion=fraction(total('solved'),yes),first_refusal=total('first_refusal'),
                refusal=total('refusal'),score=total('score'),
                delegated=total('delegated'),
                recovered=sum(r['solved'] for r in rows if r['delegated'] and r['route']!='delegate'),
                over_limit=sum(r['first_status']=='over_limit' for r in rows),
                empty=sum(r['first_status']=='empty' for r in rows),
                first_incompatible=sum(r['first_status']=='incompatible' for r in rows),
                declines=sum(r['first_status']=='declined' for r in rows),
                invalid=sum(r['status']=='invalid' for r in rows),
                chosen_wrong_after_handoff=sum(
                    r['wrong'] for r in rows if r['delegated'] and r['route']!='delegate'),
                first_credits=sum(r['credits']-(1+int(r['child_input']>0)+r['components']
                                    if r['delegated'] and r['route']!='delegate' else 0) for r in rows),
                requests=total('chat_calls')+total('embed_calls'),
                first_seconds=sum(online(r)-(r['child_seconds']+r['child_search_seconds']+
                                  r['execution_seconds'] if r['delegated'] and r['route']!='delegate'
                                  else 0) for r in rows),
                seconds=sum(map(online,rows)),**costs)


def summary(rows):
    return dict(totals=_stats(rows),routes={route:_stats([r for r in rows if r['route']==route])
                                            for route in ROUTES})


def handoffs(rows):
    """Attribute second-stage work to the observed trigger, without simulating a new policy."""
    groups = defaultdict(list)
    for r in rows:
        if r['delegated'] and r['route']!='delegate':
            groups[r['first_status']].append(r)
    result = {}
    for trigger,group in sorted(groups.items()):
        s = _stats(group)
        result[trigger] = dict(
            trials=len(group),answerable=s['answerable'],recovered=s['recovered'],
            refusals_gained=sum(r['refusal'] and not r['first_refusal'] for r in group),
            refusals_lost=sum(r['first_refusal'] and not r['refusal'] for r in group),
            new_wrong=sum(r['first_refusal'] and r['wrong'] for r in group),
            chat_calls=sum(r['child_input']>0 for r in group),
            input_tokens=s['child_input'],output_tokens=s['child_output'],components=s['components'],
            extra_credits=s['credits']-s['first_credits'],extra_seconds=s['seconds']-s['first_seconds'])
    return result


def handoff_table(groups):
    print('| Group | Trigger | Handoffs | Answerable | Recovered | Refusals gained | '
          'Refusals lost | Refusal to wrong | Child chats | Input | Output | Tools | Extra credits | Extra s |')
    print('| --- | --- |'+' ---: |'*12)
    for label,rows in groups.items():
        for trigger,v in handoffs(rows).items():
            print('|',' | '.join(map(str,[
                label,trigger,v['trials'],v['answerable'],v['recovered'],v['refusals_gained'],
                v['refusals_lost'],v['new_wrong'],v['chat_calls'],v['input_tokens'],v['output_tokens'],
                v['components'],v['extra_credits'],round(v['extra_seconds'],3)])),'|')


def _pair(pairs):
    candidate = _stats([a for a,b in pairs])
    baseline = _stats([b for a,b in pairs])
    avoided = baseline['delegated']-candidate['delegated']
    extra = candidate['credits']-baseline['credits']
    calls = candidate['requests']-baseline['requests']
    dt = candidate['seconds']-baseline['seconds']
    quality = (candidate['solved']>=baseline['solved'] and
               candidate['absent_wrong']<=baseline['absent_wrong'] and
               candidate['refusal']>=baseline['refusal'])
    return dict(n=len(pairs),wins=sum(a['score']>b['score'] for a,b in pairs),
                losses=sum(a['score']<b['score'] for a,b in pairs),quality=quality,
                changed_wrong=candidate['wrong']-baseline['wrong'],
                first_wins=sum(a['first_solved']+a['first_refusal'] >
                               b['first_solved']+b['first_refusal'] for a,b in pairs),
                first_losses=sum(a['first_solved']+a['first_refusal'] <
                                 b['first_solved']+b['first_refusal'] for a,b in pairs),
                avoided=avoided,extra_credits=extra,extra_requests=calls,extra_seconds=dt,
                price=max(0,extra/avoided) if avoided>0 else None,
                strict=quality and avoided>0 and extra<0 and calls<=0 and dt<0,
                time_saving=quality and avoided>0 and extra<=0 and calls<=0 and dt<0)


def pair_rows(rows,route,baseline):
    reference = {(r['size'],r['order'],r['case']):r for r in rows if r['route']==baseline}
    return [(r,reference[r['size'],r['order'],r['case']]) for r in rows if r['route']==route]


def position_pairs(main,swapped):
    """Pair the follow-up only with the corresponding size, order, request and route."""
    def key(r):
        return r['size'],r['order'],r['case'],r['route']
    sizes = {r['size'] for r in swapped}
    baseline = [r for r in main if r['size'] in sizes]
    check_rows(baseline)
    check_rows(swapped)
    source = {key(r):r for r in baseline}
    if set(source)!={key(r) for r in swapped}:
        raise ValueError('unpaired order comparison')
    result = []
    for row in swapped:
        before = source[key(row)]
        cards = before['first_menu'].split('|')
        direct = row['family']=='restricted' and row['route']=='rules'
        if len(cards)>1 and not direct:
            cards[0],cards[1] = cards[1],cards[0]
        fixed = ('pool','rules','family','first_bytes','menu_hit','retrieved_recall3')
        if '|'.join(cards)!=row['first_menu'] or any(row[k]!=before[k] for k in fixed):
            raise ValueError('expected the same candidates with the first two displayed cards swapped')
        result.append((row,before))
    return result


def position_table(main,swapped,by):
    groups = defaultdict(list)
    for a,b in position_pairs(main,swapped):
        group = {'family':a['family'],'size':str(a['size']),'all':'all',
                 'stratum':f"{a['size']} {a['family']}"}[by]
        groups[group,a['route']].append((a,b))
    print('| Group | Route | Original correct | Swapped correct | Wins | Losses | '
          'Wrong delta | Calls delta | Credits delta | Seconds delta |')
    print('| --- | --- |'+' ---: |'*8)
    for (label,route),pairs in sorted(groups.items()):
        v = _pair(pairs)
        names = [_ratio(sum(pair[i]['score'] for pair in pairs),len(pairs)) for i in (1,0)]
        print('|',' | '.join(map(str,[label,route,*names,v['wins'],v['losses'],v['changed_wrong'],
                                    v['extra_requests'],v['extra_credits'],round(v['extra_seconds'],3)])),'|')


def comparisons(rows,baseline):
    """Match requests before aggregating. Require all three orders for a stable direction."""
    result = []
    for route in ROUTES:
        if route==baseline:
            continue
        strata = defaultdict(list)
        for a,b in pair_rows(rows,route,baseline):
            strata[a['size'],a['family']].append((a,b))
        for (size,family),pairs in strata.items():
            orders = {a['order'] for a,b in pairs}
            complete = orders==set(ORDERS) and not pairs[0][0]['case'].startswith('pilot-')
            per_order = {i:_pair([(a,b) for a,b in pairs if a['order']==i]) for i in sorted(orders)}
            def every(field):
                return complete and all(v[field] for v in per_order.values())
            result.append(dict(size=size,family=family,route=route,baseline=baseline,
                               **_pair(pairs),orders=per_order,consistent=every('strict'),
                               consistent_time=every('time_saving'),consistent_quality=every('quality'),
                               consistent_gain=complete and all(v['wins']>v['losses']
                                                                for v in per_order.values())))
    return result


def _pct(x):
    return 'n/a' if x is None else f'{100*x:.1f}%'


def _ratio(x,n):
    return f'{x}/{n}' if n else 'n/a'


def table(groups):
    print('| Group | Route | Recall@3 | First solved | Solved | Wrong | Wrong if absent | Child | '
          'Chat | Embed | Input | Output | Embed tokens | Credits | Online s |')
    print('| --- | --- |'+' ---: |'*13)
    for label,rows in groups.items():
        for route,s in summary(rows)['routes'].items():
            print('|',' | '.join(map(str,[
                label,route,_pct(s['recall3']),_ratio(s['first_solved'],s['answerable']),
                _ratio(s['solved'],s['answerable']),_ratio(s['wrong'],s['trials']),
                _ratio(s['absent_wrong'],s['unavailable']),s['delegated'],s['chat_calls'],
                s['embed_calls'],s['input_tokens'],s['output_tokens'],s['embed_tokens'],
                s['credits'],round(s['seconds'],3)])),'|')


def groups_for(rows,by):
    groups = defaultdict(list)
    for r in rows:
        label = {'all':'all','size':str(r['size']),'family':r['family'],
                 'stratum':f"{r['size']} {r['family']}"}[by]
        groups[label].append(r)
    return groups


def paired_table(rows,baseline,by):
    print(f'| Group | Route vs {baseline} | Wins | Losses | Wrong delta | Handoffs saved | '
          'Calls delta | Credits delta | Seconds delta |')
    print('| --- | --- |'+' ---: |'*7)
    for label,group in groups_for(rows,by).items():
        for route in ROUTES:
            if route==baseline:
                continue
            pair = _pair(pair_rows(group,route,baseline))
            print('|',' | '.join(map(str,[
                label,route,pair['wins'],pair['losses'],pair['changed_wrong'],
                pair['avoided'],pair['extra_requests'],pair['extra_credits'],
                round(pair['extra_seconds'],3)])),'|')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('metrics',nargs='?',type=Path,default=Path(__file__).with_name('cr01_metrics.csv'))
    p.add_argument('--by',choices=('all','size','family','stratum'),default='all')
    group = p.add_mutually_exclusive_group()
    p.add_argument('--table',action='store_true')
    group.add_argument('--compare',choices=ROUTES)
    group.add_argument('--handoffs',action='store_true',help='break down fallback gains and costs by trigger')
    group.add_argument('--audit',action='store_true',help='rebuild menus, check budgets and rerun tools')
    group.add_argument('--positions',type=Path,metavar='SWAPPED_CSV',
                       help='show the matched effect of swapping the first two cards')
    p.add_argument('--plain',action='store_true',help='audit a run without the instruction examples')
    p.add_argument('--swap-first-two',action='store_true',help='audit a swapped run')
    args = p.parse_args()
    if (args.plain or args.swap_first_two) and not args.audit:
        p.error('presentation flags are for menu audits')
    if args.audit and (args.table or args.by!='all'):
        p.error('audit prints its own diagnostic')
    if args.compare and not args.table and args.by!='all':
        p.error('use --table for a grouped comparison')
    try:
        rows = read_rows(args.metrics)
        if args.audit:
            diagnostic = replay_cards(rows,illustrated=not args.plain,swap_first_two=args.swap_first_two)
            print(json.dumps(dict(checked=len(rows),offline_link_diagnostic=diagnostic),indent=2))
        elif args.positions:
            position_table(rows,read_rows(args.positions),args.by)
        elif args.handoffs:
            groups = groups_for(rows,args.by)
            if args.table:
                handoff_table(groups)
            else:
                result = {name:handoffs(group) for name,group in groups.items()}
                print(json.dumps(result['all'] if args.by=='all' else result,indent=2))
        elif args.compare and args.table:
            paired_table(rows,args.compare,args.by)
        elif args.compare:
            print(json.dumps(comparisons(rows,args.compare),indent=2))
        else:
            groups = groups_for(rows,args.by)
            if args.table:
                table(groups)
            else:
                result = {name:summary(group) for name,group in groups.items()}
                print(json.dumps(result['all'] if args.by=='all' else result,indent=2))
    except (csv.Error,ValueError,TypeError,KeyError,OSError) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
