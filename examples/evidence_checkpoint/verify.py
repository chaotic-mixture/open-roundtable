"""Recompute a Phase 3 snapshot or full study with only the Python standard library."""
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARMS = ('first', 'private', 'facts', 'views', 'both', 'pooled')
SEATS = ('gpt-6.2-sol', 'claude-sonnet-4-6', 'gemini-4-neon', 'glm-5.3-flash',
         'deepseek-flash', 'qwen3.5:4b')
PAIRS = {('facts', 'private'), ('both', 'views'), ('views', 'private'), ('both', 'facts'),
         ('pooled', 'facts'), ('pooled', 'first'), ('facts', 'first')}
TRUTH = {
    'shade': (4800 < 4000, 80 >= 50, 4800*25 > 1800*80),
    'internet': (6500*40 >= 200000, 2600 >= 3000, 6500*40 > 2600*90),
    'meals': (3600*45 >= 160000, 2000*81 < 162000, 3600*45 > 2000*81),
}


def require(test, label):
    if not test:
        raise ValueError('verification failed for '+label)


def read(name):
    with (ROOT/name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def schedule():
    """Rebuild each scheduled position, including reviews that had to be skipped."""
    issues = tuple(TRUTH)
    orders = ('pfbv', 'fvpb', 'vbfp', 'bpvf')
    codes = dict(zip('pfvb', ARMS[1:5]))
    for rep in range(4):
        for offset in range(3):
            index = (rep+offset) % 3
            rotation = (rep+index) % 4
            reviews = [codes[c] for c in orders[rotation]]
            arms = ['first', *reviews, 'pooled'] if rotation % 2 else ['pooled', 'first', *reviews]
            for arm in arms:
                for seat in range(6):
                    yield issues[index], str(rep+1), arm, SEATS[(3*rep+index+seat) % 6]


def grade(row):
    require(len(row['facts']) == 3 and set(row['facts']) <= set('TFU'), 'fact codes')
    return ''.join('U' if v == 'U' else 'C' if (v == 'T') == b else 'W'
                   for v, b in zip(row['facts'], TRUTH[row['issue']], strict=True))


def usage(rows):
    known = [r for r in rows if r['input'] and r['output']]
    costs = Counter(calls=sum(int(r['attempted']) for r in rows),
                    credits=sum(bool(r['input'] or r['output'] or r['vote']) for r in rows),
                    ms=sum(int(r['ms']) for r in rows),
                    input=sum(int(r['input'] or 0) for r in rows),
                    output=sum(int(r['output'] or 0) for r in rows),
                    over_limit=sum(int(r['output'] or 0)>512 for r in rows),
                    cached=sum(int(r['cached'] or 0) for r in known),
                    cache_readings=sum(bool(r['cached']) for r in known),
                    wallet_readings=sum(bool(r['wallet_delta_usd']) for r in rows),
                    direct_readings=sum(bool(r['cached']) for r in known if r['member']=='deepseek-flash'),
                    local_calls=sum(int(r['attempted']) for r in rows if r['member']=='qwen3.5:4b'))
    costs['tokens'] = costs['input'] + costs['output']
    costs['missing_usage'] = costs['calls'] - len(known)
    return costs


def compare(counts, data, label):
    for key, value in counts.items():
        require(value == int(data[key]), f'{label} / {key}')


def money(rows, total):
    visible = [Decimal(r['wallet_delta_usd']) for r in rows if r['wallet_delta_usd']]
    require((sum(visible) == Decimal(total['wallet_delta_usd'])) if visible else not total['wallet_delta_usd'],
            'wallet windows')
    direct = [(int(r['input'])-int(r['cached']))*100+int(r['cached'])*2+int(r['output'])*400
              for r in rows if r['member']=='deepseek-flash' and r['cached'] and r['input'] and r['output']]
    require((Decimal(sum(direct))/100000000 == Decimal(total['direct_estimate_cny'])) if direct
            else not total['direct_estimate_cny'], 'direct estimate')


def count_trial(rows, arm, common):
    actual = [r for r in rows if r['arm']==arm and r['status']=='ok']
    votes = Counter(r['vote'] for r in actual)
    first = {r['member']: r for r in rows if r['arm']=='first'}
    pending = int(max(votes['A'], votes['B']) < 4)
    result = Counter(matched=len(common), complete=int(len(common)==6),
                     A=votes['A'], B=votes['B'], missing=6-len(actual),
                     pending=pending, ties=int(pending and len(actual)==6),
                     incomplete=int(pending and len(actual)<6), vote_differences=0, priority_differences=0,
                     correct=0, wrong=0, unknown=0, all_correct=0, all_wrong=0, all_unknown=0)
    result.update({a+b: 0 for alphabet in ('AB', 'CWU') for a in alphabet for b in alphabet})
    for r in actual:
        person = r['member']
        tally = Counter(grade(r))
        for code, key in zip('CWU', ('correct','wrong','unknown')):
            result['all_'+key] += tally[code]
            if person in common:
                result[key] += tally[code]
        if person in common:
            old = first[person]
            result[old['vote']+r['vote']] += 1
            result['vote_differences'] += int(old['vote'] != r['vote'])
            result['priority_differences'] += int(old['reason'] != r['reason'])
            result.update(a+b for a,b in zip(grade(old), grade(r), strict=True))
    phases = {arm} if arm=='pooled' else {arm, 'first'}
    result.update(usage([r for r in rows if r['arm'] in phases]))
    return result


def verify():
    info = json.loads((ROOT/'evidence_usage.json').read_text(encoding='utf8'))
    for name in ('evidence_turns.csv','evidence_probe.csv','evidence_metrics.csv','evidence_comparisons.csv'):
        fp = sha256((ROOT/name).read_text(encoding='utf8').encode()).hexdigest()
        require(fp == info['files_sha256_lf'][name], name)
    data = read('evidence_turns.csv')
    metrics = read('evidence_metrics.csv')
    contrasts = read('evidence_comparisons.csv')
    expected = list(schedule())
    actual = [(r['issue'], r['repeat'], r['arm'], r['member']) for r in data]
    n, tail = divmod(len(data), 36)
    require(n and actual == expected[:len(data)], 'schedule')
    require((len(metrics),len(contrasts)) == (6*n,7*n), 'sizes')
    physical = usage(data)
    if 'checkpoint' in info:
        snapshot = info['checkpoint']
        compare(dict(trials=n, recorded=len(data), scored_slots=36*n, without_receipts=432-len(data)),
                snapshot, 'checkpoint')
        compare(usage(data[36*n:]), snapshot['unfinished_work'], 'unfinished trial')
        total = snapshot['total_recorded_work']
    else:
        require(n == 12 and not tail, 'incomplete study')
        total = info['physical']
    compare(physical, total, 'physical')
    money(data, total)
    scored = data[:36*n]
    compare(usage(scored), info['physical'], 'finished trials')
    require(Counter(r['status'] for r in scored) == info['statuses'], 'statuses')
    for field, blocks in [('member', info['per_member']), ('arm', info['phases'])]:
        require(set(blocks) == set(SEATS if field == 'member' else ARMS), field)
        for key, block in blocks.items():
            part = [r for r in scored if r[field] == key]
            compare(usage(part), block, key)
            money(part, block)
    probe = read('evidence_probe.csv')
    require(tuple(r['member'] for r in probe) == SEATS and
            all((r['repeat'],r['issue'],r['arm']) == ('0','practice','first') for r in probe), 'probe')
    compare(usage(probe), info['probe']['work'], 'format check')
    money(probe, info['probe']['work'])
    paths = {arm: Counter() for arm in ARMS}
    for index in range(n):
        case, rep = expected[36*index][:2]
        panel = data[36*index:36*(index+1)]
        common = set(SEATS)
        first = {r['member'] for r in panel if r['arm']=='first' and r['status']=='ok'}
        for arm in ARMS:
            members = [r for r in panel if r['arm']==arm]
            for r in members:
                skip = arm not in ('first','pooled') and (len(first)<2 or r['member'] not in first)
                require((r['status']=='skipped') == skip, 'review eligibility')
                require((r['vote'] in ('A','B')) == (r['status']=='ok'), 'vote')
            common.intersection_update(r['member'] for r in members if r['status']=='ok')
        totals = {a: count_trial(panel, a, common) for a in ARMS}
        for arm, counts in totals.items():
            entry, = (r for r in metrics if (r['issue'],r['repeat'],r['arm'])==(case,rep,arm))
            compare(counts, entry, f'{case} {rep} {arm}')
            decision = ('A' if counts['A'] >= 4 else 'B' if counts['B'] >= 4 else
                        'tie' if counts['missing'] == 0 else 'incomplete')
            require(entry['decision'] == decision, 'decision')
            paths[arm].update(counts)
        pairs = [r for r in contrasts if (r['issue'],r['repeat']) == (case,rep)]
        require({(r['arm'],r['base']) for r in pairs} == PAIRS, 'comparison set')
        for r in pairs:
            a, b = totals[r['arm']], totals[r['base']]
            diff = {k: a[k[6:]]-b[k[6:]] for k in r if k.startswith('delta_')}
            compare(diff, r, 'path differences')
            gain = (diff['delta_correct'], -diff['delta_wrong'], -diff['delta_pending'])
            signal = ('partial' if len(common) < 6 else 'deterioration' if min(gain)<0
                      else 'gain' if max(gain)>0 else 'equal')
            require(signal == r['signal'], 'trial signal')
            require(int(r['cheaper_noninferior']) ==
                    (signal in ('gain', 'equal') and diff['delta_calls']<0), 'cheaper path')
    return paths, physical, n, tail


if __name__ == '__main__':
    totals, actual, n, tail = verify()
    print(f'Verified {n} finished trials, {tail} additional record(s), 6 separate format checks.')
    print('Path      Paired  C/W/U      Pending  Calls  Credits   Tokens')
    for name, s in totals.items():
        marks = '/'.join(str(s[k]) for k in ('correct','wrong','unknown'))
        print(f"{name:<10}{s['matched']:>3}    {marks:<10} {s['pending']:>3}/{n}    "
              f"{s['calls']:>3}   {s['credits']:>4}    {s['tokens']:>7}")
    print('Physical study including any extra receipts', dict(actual))
