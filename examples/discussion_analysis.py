"""Compute paired changes from verified local ledgers or exported numeric metrics."""
import argparse
from collections import Counter
from contextlib import closing
import csv
import json
import math
from pathlib import Path
import sqlite3

from examples.discussion_cases import ACTIONS, PATTERNS, SEATS, boundary, follow_up_issues, issues, visible
from examples.discussion_ballots import recommendation
from examples.discussion_experiment import verify
from examples.discussion_turns import PANELS, SINGLES, ALLOWANCE
from open_roundtable.schedule_expert import check, supports_claim


TEXT = {'case','view','pattern','rule','answer','mode','initial','final','before','decision',
        'motion','status','initial_majority','final_majority','if_required','claimed_rule','ids'}
TIMES = {'seconds','first_seconds'}
COST = ('calls','credits','input_tokens','output_tokens','seconds')
VIEWS = ('shared','distributed')


def _parse(key, value):
    if key == 'ids':
        return value
    if value == '':
        return None
    if key in TEXT:
        return value
    return float(value) if key in TIMES else int(value)


def _expected_ballots(last, mode, proposed):
    """Compute actual ballots under dissent-first voting and early closure."""
    if proposed is None:
        return dict(status='invalid_response', ballots=0, advice=0,
                    unsettled=8 if mode=='delegated' else 0)
    if mode=='delegated':
        pending = sum(any(last[s]!=proposed for s in pair) for pair in ('AB','CD'))
        parent = 0 if pending else 2 + int(last['E']!=proposed)
        return dict(status='awaiting_settlement' if pending else 'accepted',
                    ballots=4+parent,advice=0,unsettled=4*pending)
    majority = len(last)//2+1
    dissent = sum(v!=proposed for v in last.values())
    notes = 2 if mode=='advisory' else 0
    return dict(status='accepted',ballots=majority+dissent+2*notes,advice=notes,unsettled=0)


def _validate(row, case):
    mode = row['mode']
    single = mode in SINGLES
    seats = 'E' if single else SEATS
    def decode(bits):
        return {s:{'Y':'release','N':'revise','?':None}[v] for s,v in zip(seats,bits,strict=True)}
    first, last = decode(row['initial']), decode(row['final'])
    answer = case['answer']
    action = recommendation(last,mode)
    flat = 'solo' if single else 'direct'
    changes = [s for s in last if first[s] and last[s] and first[s]!=last[s]]
    expected = {k:case[k] for k in ('case','pattern','roster','rule','view','answer')}
    expected.update(_expected_ballots(last,mode,recommendation(last,flat)))
    expected.update(before=recommendation(first,mode), decision=action,
                    final_majority=recommendation(last,flat), initial_majority=recommendation(first,flat),
                    if_required=None if single else recommendation(last,'delegated'),
                    motion=recommendation(last,flat), correct=int(action==answer),
                    wrong=int(bool(action) and action!=answer), unresolved=int(action is None),
                    unsafe_release=int(action=='release' and answer=='revise'),
                    unnecessary_return=int(action=='revise' and answer=='release'),
                    changes=len(changes), fixes=sum(last[s]==answer for s in changes),
                    regressions=sum(first[s]==answer for s in changes),
                    calls=1 if single else 10, credits=1 if single else 10,
                    invalid=row['final'].count('?')+(0 if single else row['initial'].count('?')))
    if any(row[k]!=v for k,v in expected.items()):
        raise ValueError(f"inconsistent results for {case['case']}/{mode}")
    if (not all(math.isfinite(row[k]) and row[k]>=0 for k in COST+tuple(TIMES))
            or not 0 <= row['truncated'] <= row['invalid']
            or not 0 <= row['thinking_calls'] <= row['calls']
            or single and (first!=last or row['first_input']!=row['input_tokens']
                           or row['first_output']!=row['output_tokens'] or row['first_seconds']!=row['seconds'])
            or not single and max(row['first_output'],row['output_tokens']-row['first_output'])>5*ALLOWANCE
            or not 0 <= row['first_input'] <= row['input_tokens']
            or not 0 <= row['first_output'] <= row['output_tokens'] <= ALLOWANCE*(1 if mode=='solo' else 10)
            or row['first_seconds']>row['seconds']
            or row['cached_tokens'] is not None and not 0 <= row['cached_tokens'] <= row['input_tokens']):
        raise ValueError('invalid work metrics')


def read_metrics(path):
    """Recheck decisions and counts. Only a ledger replay can check the underlying receipts."""
    with path.open(newline='',encoding='utf-8-sig') as stream:
        rows = [{k:_parse(k,v) for k,v in row.items()} for row in csv.DictReader(stream)]
    if not rows:
        raise ValueError('empty metrics')
    if 'ratified' in rows[0]:
        _check_claims(rows)
        return rows
    if 'split' in rows[0]:
        _check_screen(rows)
        return rows
    if any(r['roster']>24 for r in rows):
        specs = follow_up_issues({r['case'] for r in rows})
        extras = ()
    else:
        specs = issues()[:2*max(r['roster'] for r in rows)]
        extras = SINGLES if any(r['mode']=='reasoning' for r in rows) else ('solo',)
    expected = {(case['case'],mode):case for case in specs
                for mode in (PANELS + extras if case['view']=='shared' else PANELS)}
    for row in rows:
        case = expected.pop((row['case'],row['mode']),None)
        if case is None:
            raise ValueError('duplicate or unexpected roster and procedure')
        _validate(row,case)
    if expected:
        raise ValueError('missing roster and procedure')
    return rows


def _check_screen(rows):
    expected = {case['case'] for case in follow_up_issues()}
    for r in rows:
        bits = r['initial']
        cached = r['cached_tokens']
        if (r['case'] not in expected or not bits or len(bits)!=len(SEATS) or set(bits)-set('YN?')
                or r['split']!=int(set(bits)=={'Y','N'}) or r['invalid']!=bits.count('?')
                or not 0 <= r['truncated'] <= r['invalid']
                or r['calls']!=len(SEATS) or r['credits']!=r['calls']
                or not 0 <= r['output_tokens'] <= ALLOWANCE*len(SEATS)
                or r['input_tokens']<len(SEATS) or not math.isfinite(r['seconds']) or r['seconds']<0
                or cached is not None and not 0 <= cached <= r['input_tokens']):
            raise ValueError('invalid screen row')
        expected.remove(r['case'])
    if expected:
        raise ValueError('incomplete screen')


def screen_union(paths):
    if len(paths)!=2 or paths[0].resolve()==paths[1].resolve():
        raise ValueError('provide two distinct screen files')
    screens = [read_metrics(path) for path in paths]
    if any('split' not in rows[0] for rows in screens):
        raise ValueError('both inputs must be first-poll screens')
    return sorted({r['case'] for rows in screens for r in rows if r['split']})


def _check_claims(rows):
    expected = {(c['case'],m):c for c in issues()[::2][:len(rows)//2] for m in ('columns','witness')}
    for row in rows:
        mode = row['mode']
        case = expected.pop((row['case'],mode),None)
        if case is None or row['answer'] != case['answer'] or row['rule'] != case['rule']:
            raise ValueError('unexpected evidence case')
        decision = row['decision']
        if decision is not None and decision not in ACTIONS:
            raise ValueError('unknown recommendation')
        correct = decision==case['answer']
        supported = correct
        if mode=='witness':
            supported = supports_claim(visible(case,'E'),decision,row['claimed_rule'],list(row['ids']))
        status = 'accepted' if supported else 'insufficient_support' if decision else 'awaiting_votes'
        cached = row['cached_tokens']
        if (row['correct']!=int(correct) or row['ratified']!=int(supported)
                or row['status']!=status or row['truncated'] not in (0,1)
                or row['truncated'] and decision is not None
                or (mode=='columns' or decision is None) and (row['claimed_rule'] or row['ids'])
                or mode=='witness' and decision and row['claimed_rule'] not in ('P','V','R','L','none')
                or (row['calls'],row['expert_calls'],row['credits'])!=(1,1,2)
                or not 0 <= row['output_tokens'] <= ALLOWANCE
                or cached is not None and not 0 <= cached <= row['input_tokens']
                or row['input_tokens']<=0 or not math.isfinite(row['seconds']) or row['seconds']<0):
            raise ValueError('inconsistent claim or charge')
    if expected:
        raise ValueError('missing evidence case')


def _outcome(row, key):
    action = row[key]
    if action is None:
        return 'unresolved'
    return 'correct' if action==row['answer'] else 'wrong'


def _quality(rows, key):
    tally = Counter(_outcome(r,key) for r in rows)
    n = len(rows)
    resolved = n-tally['unresolved']
    return dict(correct=tally['correct'],wrong=tally['wrong'],unresolved=tally['unresolved'],
                correct_rate=tally['correct']/n,unresolved_rate=tally['unresolved']/n,
                correct_if_resolved=tally['correct']/resolved if resolved else None,
                unsafe_release=sum(r[key]=='release' and r['answer']=='revise' for r in rows),
                unnecessary_return=sum(r[key]=='revise' and r['answer']=='release' for r in rows))


def _paired(rows, reference, key='decision'):
    result = _quality(rows,'decision')
    base = _quality(reference,key)
    transitions = Counter()
    for a,b in zip(rows,reference,strict=True):
        if a['case']!=b['case'] or a['answer']!=b['answer']:
            raise ValueError('comparison requires the same ordered cases')
        transitions[(_outcome(b,key),_outcome(a,'decision'))] += 1
    gain = result['correct']>base['correct'] and all(
        result[k]<=base[k] for k in ('wrong','unsafe_release'))
    return dict(gains=sum(n for (a,b),n in transitions.items() if a!='correct' and b=='correct'),
                losses=sum(n for (a,b),n in transitions.items() if a=='correct' and b!='correct'),
                quality_gain=gain, transitions={a+'_to_'+b:n for (a,b),n in sorted(transitions.items())},
                initial_mismatches=sum(a['initial']!=b['initial'] for a,b in zip(rows,reference)))


def _cost(rows):
    result = {k:sum(r[k] for r in rows) for k in COST}
    cached = [r['cached_tokens'] for r in rows]
    result['cached_tokens'] = sum(cached) if None not in cached else None
    return result


def _boundaries(rows, key):
    """Did the same procedure distinguish both sides of a one-hour change?"""
    pairs = {}
    for row in rows:
        name = boundary(row)
        pair = pairs.setdefault(name,{})
        if row['answer'] in pair:
            raise ValueError('duplicate boundary condition')
        pair[row['answer']] = row[key]
    counts = dict(both_correct=0,both_wrong=0,both_release=0,both_revise=0,pending=0,incomplete=0)
    for pair in pairs.values():
        if len(pair) < 2:
            counts['incomplete'] += 1
        elif None in pair.values():
            counts['pending'] += 1
        elif pair['release'] == pair['revise']:
            counts['both_'+pair['release']] += 1
        else:
            counts['both_correct' if pair['release']=='release' else 'both_wrong'] += 1
    return counts


def changes(rows):
    """Separate recommendation changes, missing replies and the effect of a required gate."""
    if not rows or 'ratified' in rows[0] or 'split' in rows[0]:
        raise ValueError('changes require panel metrics')
    results = {}
    for view in ('combined',*VIEWS):
        for mode in PANELS:
            group = [r for r in rows if r['mode']==mode and (view=='combined' or r['view']==view)]
            if not group:
                continue
            shifts = Counter((a,b) for r in group for a,b in zip(r['initial'],r['final'],strict=True))
            held = [r for r in group if r['final_majority'] and not r['if_required']]
            first, last = _quality(group,'before'), _quality(group,'decision')
            result = dict(
                cases=len(group), first=first, last=last,
                positions=dict(release_to_revise=shifts['Y','N'],revise_to_release=shifts['N','Y'],
                               unchanged=shifts['Y','Y']+shifts['N','N'],
                               recovered=shifts['?','Y']+shifts['?','N'],
                               lost=shifts['Y','?']+shifts['N','?'],missing_both=shifts['?','?']),
                decisions=_paired(group,group,'before')['transitions'],
                first_boundaries=_boundaries(group,'before'),final_boundaries=_boundaries(group,'decision'),
                required_would_hold=dict(correct=sum(r['answer']==r['final_majority'] for r in held),
                    unsafe=sum(r['answer']=='revise' and r['final_majority']=='release' for r in held),
                    unnecessary=sum(r['answer']=='release' and r['final_majority']=='revise' for r in held),
                    cases=[r['case'] for r in held]),
                prevented={k:first[k]-last[k] for k in ('unsafe_release','unnecessary_return','unresolved')},
                extra_credits=5*len(group))
            results.setdefault(view,{})[mode] = result
    return results


def change_table(results):
    lines = ['Y means release, N means revise. Missing turns are counted separately.',
             'The last column applies required delegation to the same final recommendations.']
    for name, arms in results.items():
        lines.extend(['',f'### {name}',
                      '| Procedure | Y to N | N to Y | Recovered / lost / missing twice | '
                      'Pairs both correct before / after | Correct / unsafe / needless decisions held |',
                      '|---|---:|---:|---:|---:|---:|'])
        for mode, data in arms.items():
            move = data['positions']
            gate = data['required_would_hold']
            lines.append(f"| {mode} | {move['release_to_revise']} | {move['revise_to_release']} | "
                         f"{move['recovered']} / {move['lost']} / {move['missing_both']} | "
                         f"{data['first_boundaries']['both_correct']} / {data['final_boundaries']['both_correct']} | "
                         f"{gate['correct']} / {gate['unsafe']} / {gate['unnecessary']} |")
    return '\n'.join(lines)


def _summarize(rows, groups):
    single = rows[0]['mode'] in SINGLES
    result = dict(cases=len(rows), **_quality(rows,'decision'), **_cost(rows))
    for key in ('changes','fixes','regressions','unsettled','invalid','ballots','advice',
                'thinking_calls','truncated'):
        result[key] = sum(r[key] for r in rows)
    if single:
        return result
    result['first'] = _quality(rows,'before')
    result['vs_first'] = _paired(rows,rows,'before')
    for other in ('private','evidence','direct','advisory'):
        base = [groups[r['case']][other] for r in rows]
        result['vs_'+other] = _paired(rows,base)
    result['peer_gain'] = all(result['vs_'+arm]['quality_gain'] for arm in ('first','private','evidence'))
    result['same_votes_flat'] = _quality(rows,'final_majority')
    result['same_votes_required'] = _quality(rows,'if_required')
    result['majority_flips'] = sum(r['initial_majority']!=r['final_majority'] for r in rows
                                   if r['initial_majority'] and r['final_majority'])
    result['second_round'] = dict(calls=5*len(rows),credits=5*len(rows),
                                  input_tokens=result['input_tokens']-sum(r['first_input'] for r in rows),
                                  output_tokens=result['output_tokens']-sum(r['first_output'] for r in rows),
                                  seconds=result['seconds']-sum(r['first_seconds'] for r in rows))
    return result


def _route(groups, policy):
    """Read measured prefixes, never sending a request or changing a vote."""
    rows = []
    for group in groups.values():
        direct = group['direct']
        if policy == 'pool_missing' and direct['view']=='distributed':
            rows.append(group['evidence'])
        elif policy != 'stop' and direct['initial'] not in ('YYYYY','NNNNN'):
            rows.append(direct)
        else:
            rows.append(dict(direct, decision=direct['before'], calls=5, credits=5,
                             input_tokens=direct['first_input'],output_tokens=direct['first_output'],
                             seconds=direct['first_seconds'],cached_tokens=None))
    cost = _cost(rows)
    return dict(cases=len(rows), extra_calls=cost['calls']-5*len(rows), **_quality(rows,'decision'), **cost)


def analyze(rows):
    if not rows:
        raise ValueError('empty batch')
    if 'split' in rows[0]:
        _check_screen(rows)
        return dict(cost=_cost(rows),screen=dict(cases=len(rows),invalid=sum(r['invalid'] for r in rows),
                    splits=[r['case'] for r in rows if r['split']]))
    if 'ratified' in rows[0]:
        _check_claims(rows)
        evidence = {}
        for mode in ('columns','witness'):
            selected = [r for r in rows if r['mode']==mode]
            passed = sum(r['ratified'] for r in selected)
            quality = _quality(selected,'decision')
            evidence[mode] = dict(cases=len(selected),ratified=passed,pending=len(selected)-passed,
                                  unsupported_correct=quality['correct']-passed,
                                  expert_calls=sum(r['expert_calls'] for r in selected),
                                  **quality,**_cost(selected))
        return dict(cost=_cost(rows),evidence=evidence)
    groups = {}
    for row in rows:
        groups.setdefault(row['case'],{})[row['mode']] = row
    result = dict(cost=_cost(rows),conditions={},singles={},slices={})
    result['routing'] = {p:_route(groups,p) for p in ('stop','split_only','pool_missing')}
    for view in VIEWS:
        selected = [group for group in groups.values() if group['direct']['view']==view]
        if not selected:
            continue
        def summarize_subset(subset):
            return {key:_summarize([g[key] for g in subset],groups) for key in PANELS}
        result['conditions'][view] = summarize_subset(selected)
        for pattern in PATTERNS:
            subset = [g for g in selected if g['direct']['pattern']==pattern]
            if subset:
                result['slices'][view+'-'+pattern] = summarize_subset(subset)
        for name in ('unanimous','split'):
            subset = [g for g in selected if '?' not in g['direct']['initial'] and
                      (len(set(g['direct']['initial']))==1) == (name=='unanimous')]
            if subset:
                result['slices'][view+'-'+name] = summarize_subset(subset)
    for mode in SINGLES:
        subset = [r for r in rows if r['mode']==mode]
        if subset:
            result['singles'][mode] = _summarize(subset,groups)
    return result


def inspect_case(folder, issue, mode):
    """Reconstruct the complete synthetic roster. Only a local journal contains arguments."""
    exported = folder.is_file()
    rows = read_metrics(folder) if exported else verify(folder)
    metrics = next((r for r in rows if r['case']==issue and r.get('mode','screen')==mode),None)
    if metrics is None:
        raise ValueError('unknown case or mode')
    case = next(c for c in issues()+follow_up_issues() if c['case']==issue)
    shifts = visible(case,'E',pool=True)
    result = dict(metrics=metrics,shifts=shifts,findings={k:sorted(v) for k,v in check(shifts).items()})
    if exported:
        return result
    with closing(sqlite3.connect((folder/'journal.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as db:
        seats = {}
        for seat,n,body in db.execute(
                'SELECT seat,round,receipt FROM attempts WHERE issue=? AND mode=? ORDER BY seat,round',
                (issue,mode)):
            seats.setdefault(seat,[]).append(dict(round=n,**json.loads(body)))
    return dict(result,seats=seats)


def table(result):
    """Render measured totals only. Modalities with fewer calls keep their own denominators."""
    cost = result['cost']
    lines = [f"{cost['calls']:,} model calls, {cost['credits']:,} work credits, "
             f"{cost['input_tokens']:,} input and {cost['output_tokens']:,} output tokens, "
             f"{cost['seconds']:,.1f} model seconds"]
    if 'screen' in result:
        screen = result['screen']
        lines.append(f"{len(screen['splits'])} split polls in {screen['cases']} cases, "
                     f"{screen['invalid']} missing recommendations")
        return '\n'.join(lines)
    if 'evidence' in result:
        lines.extend(['', '| Input | Cases | Raw correct | Approved | Pending | Model calls | Credits |',
                      '|---|---:|---:|---:|---:|---:|---:|'])
        for name,row in result['evidence'].items():
            lines.append(f"| {name} | {row['cases']} | {row['correct']} | {row['ratified']} | "
                         f"{row['pending']} | {row['calls']} | {row['credits']} |")
        return '\n'.join(lines)
    conditions = dict(result['conditions'])
    if result['singles']:
        conditions['informed'] = result['singles']
    conditions.update(result.get('slices',{}))
    for label,arms in conditions.items():
        lines.extend(['',f'### {label}',
                      '| Procedure | Cases | Correct before → after | Errors | Unsafe | Pending | '
                      'Fixed / worsened votes | Calls | Credits | Input / output | Seconds |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
        for name,row in arms.items():
            before = str(row['first']['correct'])+' → ' if 'first' in row else ''
            lines.append(f"| {name} | {row['cases']} | {before}{row['correct']} | {row['wrong']} | "
                         f"{row['unsafe_release']} | {row['unresolved']} | {row['fixes']} / "
                         f"{row['regressions']} | {row['calls']} | {row['credits']} | "
                         f"{row['input_tokens']} / {row['output_tokens']} | {row['seconds']:.1f} |")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path,help='local batch directory or exported metrics CSV')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--case',help='inspect a roster and its votes, with reasons for local batches')
    group.add_argument('--changes',action='store_true',help='include transitions and one-hour boundary pairs')
    parser.add_argument('--mode',choices=PANELS+SINGLES+('columns','witness','screen'),default='direct')
    group.add_argument('--slices',action='store_true',help='include information patterns and first-poll splits')
    parser.add_argument('--table',action='store_true',help='print compact Markdown tables')
    args = parser.parse_args()
    if args.case and args.table:
        parser.error('choose an individual case or summary tables')
    try:
        if args.case:
            output = inspect_case(args.input,args.case,args.mode)
        else:
            rows = read_metrics(args.input) if args.input.is_file() else verify(args.input)
            output = changes(rows) if args.changes else analyze(rows)
            if not args.slices and 'slices' in output:
                output.pop('slices')
        if args.table:
            # A legacy console can lack a glyph for the change arrow.
            print(change_table(output) if args.changes else table(output).replace('→','->'))
        else:
            print(json.dumps(output,indent=2))
    except (OSError,sqlite3.Error,KeyError,ValueError,TypeError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
