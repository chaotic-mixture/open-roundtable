"""Standalone cross-check of the registered design, vote counts and costs. Standard library only."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

DESIGN = '07377e1e2d55ed74f102a422a55072e91ed30decf28829bbc0bb247449f22629'
PRIORITY_DESIGN = 'd30125c0890565fb5aa7254324a4604273c0357f2767d6f9cfc5971ef424c3f6'
SEATS = ('gpt-6.2-sol', 'claude-sonnet-4-6', 'gemini-4-neon', 'glm-5.3-flash', 'deepseek-flash', 'qwen3.5:4b')
KEYS = {'languages': 'FTT', 'repairs': 'TFF', 'swimming': 'TFT'}
BILLS = ('calls', 'credits', 'tokens', 'ms', 'missing_usage', 'over_limit')
TRANSITIONS = tuple(x+y for letters in ('AB', 'CWU') for x in letters for y in letters)
SCORES = ('correct', 'wrong', 'unknown')


def check(ok, context):
    if not ok:
        raise ValueError(context)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'))


def digest(obj):
    return sha256(canonical(obj).encode()).hexdigest()


def arithmetic(cases):
    """Independently check the exact comparisons in the registered text, including equality."""
    predicates = {
        'languages': lambda a, b: (a >= 1320, b > 1300, b > a),
        'repairs': lambda a, b: (a >= 1080, b > 1080, a > b),
        'swimming': lambda a, b: (a > 1250, b < 1050, a > b),
    }
    for name, test in predicates.items():
        values = [divmod(total*share, 100) for total, share in cases[name]['figures']]
        check(all(r == 0 for _, r in values), 'fractional participant')
        labels = ''.join('T' if bit else 'F' for bit in test(*(n for n, _ in values)))
        check(labels == KEYS[name], 'incorrect calculation or key in '+name)


def request(plan, case, member, side, initial, review, repeat):
    """Reconstruct the public request without importing any of the dispatcher."""
    cards = {}
    for option, (total, percent) in zip('AB', case['figures'], strict=True):
        if option in side:
            count, remainder = divmod(total*percent, 100)
            check(not remainder, 'fractional participant')
            cards[option] = dict(total=total, target_percent=percent, target_count=count)
    data = dict(brief=case['brief'], options=dict(zip('AB', case['options'])),
                claims=dict(zip(('q1', 'q2', 'q3'), case['claims'])), source_cards=cards,
                unit=case['unit'], priorities=plan['priorities'])
    if review:
        own = initial[member]
        peers = sorted(set(initial)-{member}, key=lambda p: digest([case['name'], repeat, member, p]))
        data.update(task=plan['task'], your_initial_ballot=dict(
            vote=own['vote'], reason=own['reason'], q1=own['facts'][0], q2=own['facts'][1], q3=own['facts'][2]),
            anonymous_initial_preferences=[dict(vote=initial[p]['vote'], reason=initial[p]['reason']) for p in peers])
    return [dict(role='system', content=plan['rule']), dict(role='user', content=canonical(data))]


def read(folder, name):
    with (folder/name).open(encoding='utf8', newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        check(rows and len(set(reader.fieldnames)) == len(reader.fieldnames), name)
        check(all(None not in r and None not in r.values() for r in rows), 'malformed ' + name)
        return rows


def bill(rows):
    attempts = [r for r in rows if r['attempted'] == '1']
    complete = [r for r in attempts if r['input'] and r['output']]
    wallets = [Decimal(r['wallet_delta_usd']) for r in attempts if r['wallet_delta_usd']]
    cached = [r for r in complete if r['cached']]
    direct = [r for r in cached if r['member'] == 'deepseek-flash']
    estimate = sum(Decimal(r['input']) - Decimal('.98')*Decimal(r['cached'])
                   + 4*Decimal(r['output']) for r in direct)/Decimal(1000000)
    charged = sum(bool(r['vote'] or r['input'] or r['output']) for r in rows)
    tokens_in = sum(int(r['input'] or 0) for r in rows)
    tokens_out = sum(int(r['output'] or 0) for r in rows)
    return dict(calls=len(attempts), credits=charged, tokens=tokens_in+tokens_out,
                input=tokens_in, output=tokens_out, ms=sum(int(r['ms']) for r in rows),
                cache_readings=len(cached), cached=sum(int(r['cached']) for r in cached),
                local_calls=sum(r['member'] == SEATS[-1] for r in attempts),
                missing_usage=len(attempts)-len(complete), over_limit=sum(int(r['output']) > 512 for r in attempts if r['output']),
                wallet_readings=len(wallets), wallet_delta_usd=sum(wallets) if wallets else None,
                direct_readings=len(direct), direct_estimate_cny=estimate if direct else None)


def match(actual, expected, context):
    for k, v in expected.items():
        raw = actual[k]
        if isinstance(v, Decimal):
            raw = Decimal(raw)
        elif type(v) is int and isinstance(raw, str):
            raw = int(raw)
        elif v is None and raw == '':
            raw = None
        check(v == raw and (type(v) is not int or type(raw) is int), f'{context} differs in {k}')


def decision(voters):
    counts = Counter(row['vote'] for row in voters.values())
    if counts['A'] >= 4 or counts['B'] >= 4:
        return counts.most_common(1)[0][0]
    return 'tie' if len(voters) == 6 else 'incomplete'


def accepted(rows):
    return {r['member']: r for r in rows if r['status'] == 'ok'}


def grade(value, correct):
    return 'U' if value == 'U' else 'C' if value == correct else 'W'


def paired(before, after, common, truth):
    score = Counter()
    for seat in common:
        old, new = before[seat], after[seat]
        score[old['vote']+new['vote']] += 1
        score['changes'] += old['vote'] != new['vote']
        score['priority_changes'] += old['reason'] != new['reason']
        for a, b, correct in zip(old['facts'], new['facts'], truth, strict=True):
            start, end = grade(a, correct), grade(b, correct)
            score[start+end] += 1
            score[{'U': 'unknown', 'W': 'wrong', 'C': 'correct'}[end]] += 1
    score['matched'] = len(common)
    return score


def outcomes(before, after, common, limited, truth, reviewed, partial):
    base = paired(before, after, common, truth)
    available = paired(before, after, before.keys() & after.keys(), truth)
    within = paired(before, after, limited, truth)
    results = {k: base[k] for k in (*TRANSITIONS, *SCORES, 'matched', 'changes', 'priority_changes')}
    results.update({'pair_'+k: available[k] for k in ('matched', 'changes', 'WC', 'CW', 'UC', 'UW', 'CU', 'WU')})
    results.update({'within_'+k: within[k] for k in ('matched', *SCORES)})
    unsupported, all_checks, votes = Counter(), Counter(), Counter()
    for member, row in after.items():
        votes[row['vote']] += 1
        for index, (value, key) in enumerate(zip(row['facts'], truth, strict=True)):
            mark = grade(value, key)
            all_checks[mark] += 1
            if partial and member in common and index != 'AB'.index(partial[member]):
                unsupported[mark] += 1
    for mark, label in zip('CWU', SCORES):
        results['unsupported_'+label] = unsupported[mark]
        results['all_'+label] = all_checks[mark]
    old, state = decision(before), decision(after)
    start, end = old in ('A', 'B'), state in ('A', 'B')
    results.update(A=votes['A'], B=votes['B'], missing=6-len(after), pending=int(not end),
                   ties=int(state == 'tie'), incomplete=int(state == 'incomplete'), reviews=int(reviewed),
                   settled=int(not start and end), lost=int(start and not end),
                   reversed=int(start and end and state != old))
    return results


def verify(folder, *, priority=False):
    prefix = 'revote_priority_' if priority else 'revote_'
    expected_design = PRIORITY_DESIGN if priority else DESIGN
    record = json.loads((folder/(prefix+'registration.json')).read_text(encoding='utf8'))
    manifest = json.loads((folder/(prefix+'usage.json')).read_text(encoding='utf8'))
    check(record['design_sha256'] == expected_design and digest(record) == manifest['registration_sha256'],
          'registration')
    plan_text = (folder/(prefix+'plan.json')).read_text(encoding='utf8')
    schedule = json.loads(plan_text)
    plan = json.loads((folder/'revote_plan.json').read_text(encoding='utf8')) if priority else schedule
    check(sha256(plan_text.encode()).hexdigest() == manifest['files_sha256_lf'][prefix+'plan.json']
          and digest(schedule) == expected_design and digest(plan) == DESIGN and plan['keys'] == KEYS,
          'registered inputs')
    if priority:
        parent = json.loads((folder/'revote_registration.json').read_text(encoding='utf8'))
        check(record['parent'] == digest(parent) and schedule['parent_design'] == DESIGN, 'parent identity')
        gates = read(folder, 'revote_gates.csv')
        check(len(gates) == 24 and sum(int(g['selective']) for g in gates) <= 3, 'conditional follow-up')
    cases = {case['name']: case for case in plan['cases']}
    arithmetic(cases)
    tables = []
    for suffix in ('turns', 'gates', 'metrics'):
        name = prefix + suffix + '.csv'
        actual = sha256((folder/name).read_text(encoding='utf8').encode()).hexdigest()
        check(actual == manifest['files_sha256_lf'][name], name + ' fingerprint')
        tables.append(read(folder, name))
    turns, decisions, metrics = tables
    n = 4 if priority else 24
    check((len(turns), len(decisions), len(metrics)) == (18*n, n, 4*n), 'incomplete study')
    for r in turns:
        valid = r['status'] == 'ok'
        check(r['attempted'] in ('0', '1') and r['member'] in SEATS, 'unknown turn')
        check((r['vote'] in ('A', 'B') and re.fullmatch('[TFU]{3}', r['facts'])
               and r['reason'] in ('reach', 'timing', 'equity', 'quality')) if valid else
              not (r['vote'] or r['facts'] or r['reason']), 'ballot encoding')
        if r['attempted'] == '0':
            check(not (valid or r['input'] or r['output'] or r['wallet_delta_usd']), 'unattempted work')
    groups = {}
    sources = {}
    requests = []
    polls = 0
    for index, marker in enumerate(decisions):
        case, rep, mode = marker['issue'], int(marker['repeat']), marker['condition']
        check(case in KEYS and rep in range(1, 5) and mode in ('split', 'ready'), 'unexpected trial')
        check((case, rep, mode) not in groups, 'duplicate trial')
        number, name, seats, order, sides = schedule['order'][index]
        check(number == rep and name == case+'-'+mode, 'registered order')
        visible = dict(zip(seats, sides, strict=True))
        base = 18*index
        rows = turns[base:base+18]
        phases = {r['arm']: [] for r in rows}
        check(set(phases) == {'first', 'full', 'selective'} and rows[0]['arm'] == 'first', 'phase identities')
        for r in rows:
            check((r['issue'], r['repeat']) == (case+'-'+mode, str(rep)), 'trial identity')
            phases[r['arm']].append(r)
        for j, (arm, block) in enumerate(phases.items()):
            check(block == rows[6*j:6*j+6] and {v['member'] for v in block} == set(SEATS), 'poll membership')
            check(order[j] == arm and seats == [v['member'] for v in block], 'registered seat order')
        initial = accepted(phases['first'])
        votes = Counter(v['vote'] for v in initial.values())
        full = len(initial) >= 2
        review = full and votes['A'] < 4 and votes['B'] < 4
        polls += 1 + int(full) + int(review)
        pre = {k: {f: v[f] for f in ('vote', 'reason', 'facts')} for k, v in initial.items()}
        match(marker, dict(cutoff=base+6, first_sha256=digest(pre), valid=len(initial),
                           A=votes['A'], B=votes['B'], decision=decision(initial), full=int(full),
                           selective=int(review), full_attempts=bill(phases['full'])['calls'],
                           selective_attempts=bill(phases['selective'])['calls']), 'trigger')
        check(sources.setdefault(case, marker['source']) == marker['source'], 'changed source')
        check(marker['source'] == digest([plan['calculation'], cases[case]]), 'calculation identity')
        for arm, block in phases.items():
            for r in block:
                expected = arm == 'first' or (r['member'] in initial and (full if arm == 'full' else review))
                check((r['status'] == 'skipped') != expected, 'dispatch violates gate')
                member = r['member']
                side = visible[member] if arm == 'first' and mode == 'split' else 'AB'
                prompt = request(plan, cases[case], member, side, initial, arm != 'first', rep) if expected else None
                if priority and prompt:
                    data = json.loads(prompt[1]['content'])
                    data['service_priority'] = schedule['instructions'][visible[member]] + schedule['reminder']
                    prompt[1]['content'] = canonical(data)
                requests.append([f'{rep}/{name}/{arm}/{member}', digest([member, prompt, plan['output_limit']])])
                if not expected:
                    check(r['attempted'] == '0' and int(r['ms']) == 0, 'charged skip')
        groups[case, rep, mode] = (phases, full, review, visible)
    check(digest(requests) == manifest['requests_sha256'], 'request fingerprint')
    check(len(set(sources.values())) == (2 if priority else 3), 'merged source')
    totals = {}
    for index, ((case, rep, mode), (parts, full, review, visible)) in enumerate(groups.items()):
        pooled = groups[case, rep, 'ready'][0]['first']
        initial = accepted(parts['first'])
        answers = dict(pooled=accepted(pooled), first=initial,
                       full=accepted(parts['full']) if full else initial,
                       selective=accepted(parts['selective']) if review else initial)
        seats = set(SEATS).intersection(*answers.values())
        limited = seats.copy()
        for block in (pooled, *parts.values()):
            for row in block:
                if row['attempted'] == '1' and (not row['input'] or not row['output'] or int(row['output']) > 512):
                    limited.discard(row['member'])
        for j, (arm, after) in enumerate(answers.items()):
            path = pooled if arm == 'pooled' else parts['first'] + (parts[arm] if arm != 'first' else [])
            reviewed = (arm == 'full' and full) or (arm == 'selective' and review)
            partial = visible if mode == 'split' and arm != 'pooled' and not reviewed else {}
            result = outcomes(after if arm == 'pooled' else initial, after, seats, limited, KEYS[case], reviewed, partial)
            cost = bill(path)
            check(0 <= cost['credits'] <= cost['calls'] <= 12, 'path ceiling')
            expected = dict(issue=case, repeat=rep, condition=mode, path=arm, trigger=int(review),
                            complete=int(len(seats)==6), decision=decision(after), **result, **cost)
            check(set(metrics[4*index+j]) == set(expected), 'metric fields')
            match(metrics[4*index+j], expected, f'{case}/{rep}/{mode}/{arm}')
            total = totals.setdefault(mode+'/'+arm, Counter())
            total.update(result)
            total.update({k: cost[k] for k in BILLS})
    physical = bill(turns)
    match(manifest['physical'], physical, 'physical spending')
    for member in SEATS:
        match(manifest['by_member'][member], bill([r for r in turns if r['member'] == member]), member)
    for mode in (('ready',) if priority else ('split', 'ready')):
        for arm in ('first', 'full', 'selective'):
            subset = [r for r in turns if r['issue'].endswith('-'+mode) and r['arm'] == arm]
            match(manifest['phases'][mode][arm], bill(subset), mode+'/'+arm)
    posts = 0 if priority else 3
    match(manifest, dict(citations=polls, polls=polls, expert_credits=posts, avoided_repeat_posts=polls-posts,
                         ledger_credits=physical['credits']+posts, model_credits_left=6*polls-physical['credits'],
                         unfunded_slots=len(turns)-6*polls, slots=len(turns)), 'reconstructed charges')
    check(manifest['statuses'] == dict(Counter(r['status'] for r in turns)), 'turn statuses')
    return totals, physical, polls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', default=Path(__file__).resolve().parent)
    folder = parser.parse_args().folder
    try:
        totals, physical, polls = verify(folder)
        extra = verify(folder, priority=True) if (folder/'revote_priority_usage.json').exists() else None
        if extra:
            calls = physical['calls'] + extra[1]['calls']
            local = physical['local_calls'] + extra[1]['local_calls']
            check(calls <= 378 and calls-local <= 315, 'combined call limit')
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError, IndexError) as exc:
        parser.error(str(exc))
    print('Verified 24 decisions to review or stop and 96 path rows.')
    print('Path               C/W/U      Pending  Missing  Calls  Credits    Tokens')
    for key, v in totals.items():
        cwu = '{correct}/{wrong}/{unknown}'.format(**v)
        print(f"{key:<18} {cwu:<10} {v['pending']:>4}/12 {v['missing']:>6}/72 {v['calls']:>5} "
              f"{v['credits']:>8} {v['tokens']:>9,}")
    print('Actual requests = {calls}, model credits = {credits}, known tokens = {tokens:,}.'.format(**physical))
    print(f'Expert posts = 3, citations = {polls}.')
    if extra:
        print('Verified 4 additional priority trials, separately.')
        for key, v in extra[0].items():
            print(key, 'C/W/U = {correct}/{wrong}/{unknown}, pending = {pending}/4, calls = {calls}'.format(**v))
        print(f"Combined requests = {calls}, credits including experts = {physical['credits']+extra[1]['credits']+3}, "
              f"citations = {polls+extra[2]}.")
    print('Public consistency only. Dispatch order in real time, source identity and final fees require private evidence.')


if __name__ == '__main__':
    main()
