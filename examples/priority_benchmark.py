"""Paired, offline comparison of ranked, flat, delegated and selective repairs."""
import argparse
from contextlib import closing
import csv
import json
import math
from pathlib import Path
import sqlite3
from time import perf_counter

from examples.nested_benchmark import CASE_SIZES
from examples.paired_panel_benchmark import seeded_spec
from examples.priority_review import MODES, STRATEGIES, review
from examples.verify_priority_review import verify


def cases(batches=(501, 701, 801)):
    def keep(shift):
        return dict(shift=shift, field='delta', min=0, max=0)

    for first in batches:
        for seed, size in enumerate(CASE_SIZES, first):
            spec = seeded_spec(seed, size)
            if first == 501:
                yield seed, 'historical', spec
                continue
            yield seed, 'original', spec
            early, morning = spec['criteria']
            yield seed, 'coupled', dict(spec,
                preference='In order, keep A, start B before noon, keep C, and start D on day 1.',
                criteria=[early, morning, keep('C'), dict(shift='D', field='day', min=1, max=1)])
            yield seed, 'exception', dict(spec,
                preference='Keep A. Failing that, start it one hour later. Then prefer B before noon.',
                criteria=[early, dict(shift='A', field='delta', min=1, max=1), morning])
            yield seed, 'fixed', dict(spec,
                preference='Preserve the original starts of A, B, C and D, in that priority order.',
                criteria=[keep(shift) for shift in 'ABCD'])


def measure(path, spec, mode, strategy, limit, position):
    start = perf_counter()
    review(spec, path, mode=mode, strategy=strategy, review_nodes=limit)
    seconds = perf_counter() - start
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE benchmark_timing (position INTEGER, seconds REAL)')
        db.execute('INSERT INTO benchmark_timing VALUES (?,?)', (position, seconds))


def read_case(path, spec, mode, strategy, limit, position):
    result = verify(path, expected_input=spec)
    if result['mode'] != mode or result['strategy'] != strategy or result['review_limit'] != limit:
        raise ValueError(f'{path.name}: wrong mode, strategy or review limit')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        timing = db.execute('SELECT position, seconds FROM benchmark_timing').fetchall()
    if (len(timing) != 1 or timing[0][0] != position or type(timing[0][1]) is not float
            or not math.isfinite(timing[0][1]) or timing[0][1] < 0):
        raise ValueError(f'{path.name}: invalid benchmark timing')
    result.update(position=position, seconds=timing[0][1])
    return result


def check_strategies(results):
    for weaker, tighter in [('basic', 'pairs'), ('tight-first', 'combined')]:
        if results[tighter]['account']['work_credits'] > results[weaker]['account']['work_credits']:
            raise ValueError('pair checks increased the number of consultations')
    best = max(result['criteria_met'] for result in results.values())
    for result in results.values():
        length = result['optimal_prefix']
        if result['criteria_met'][:length] != best[:length]:
            raise ValueError('another witness contradicts a certified priority prefix')


def compare_tied_plans(seed, profile, results):
    first, second = results['basic'], results['combined']
    if first['criteria_met'] != second['criteria_met'] or first['schedule'] == second['schedule']:
        return None
    changed_ids = [a['id'] for a, b in zip(first['schedule'], second['schedule'], strict=True)
                   if a['start'] != b['start']]
    return dict(seed=seed, profile=profile, differing_start_ids=changed_ids,
                basic_displacement_hours=first['total_start_displacement_hours'],
                combined_displacement_hours=second['total_start_displacement_hours'])


def compare(seed, profile, spec, results, strategies):
    if strategies:
        check_strategies(results)
    else:
        reference = results['direct']
        for mode in ('delegated', 'selective'):
            if any(results[mode][key] != reference[key] for key in
                   ('schedule', 'status', 'criteria_met', 'optimal_prefix', 'state')):
                raise ValueError(f'{seed}/{profile}: panel outcomes differ')
    first = next(iter(results.values()))
    baseline = first['initial_criteria_met']
    for arm, item in results.items():
        if (item['initial_criteria_met'] != baseline
                or item['initial_changed_shifts'] != first['initial_changed_shifts']
                or item['criteria_met'] < baseline):
            raise ValueError(f'{seed}/{profile}: inconsistent baseline or priority loss')
        account = item['account']
        expected = 1 if item['route'] in ('ranked', 'bound_attained') else 3
        if (account['accounted_credits'] != 3 or account['work_credits'] != expected
                or account['work_messages'] != expected or item['review_nodes'] > item['review_limit']):
            raise ValueError(f'{seed}/{profile}: invalid cost or budget')
        flags = item['criteria_met']
        gains = [i for i, (before, after) in enumerate(zip(baseline, flags, strict=True), 1)
                 if before != after]
        label = {'strategy': arm} if strategies else {'mode': arm}
        yield dict(seed=seed, profile=profile, shifts=len(spec['shifts']), **label, position=item['position'],
                   route=item['route'], status=item['status'], state=item['state'],
                   flags=''.join('1' if flag else '0' for flag in flags), optimal_prefix=item['optimal_prefix'],
                   first_gain=gains[0] if gains else 0, changed_shifts=item['changed_shifts'],
                   extra_changes=item['changed_shifts'] - item['initial_changed_shifts'],
                   review_limit=item['review_limit'], review_nodes=item['review_nodes'],
                   work_messages=account['work_messages'], work_credits=account['work_credits'],
                   reserved_credits=account['reserved_credits'], unsettled_work_credits=account['unsettled_work_credits'],
                   seconds=item['seconds'])


def summarize(rows):
    totals = {key: sum(row[key] for row in rows) for key in
              ('changed_shifts', 'extra_changes', 'review_nodes', 'work_messages', 'work_credits',
               'reserved_credits', 'unsettled_work_credits', 'seconds')}
    return dict(cases=len(rows), skipped=sum(r['route'] == 'bound_attained' for r in rows),
                improved=sum(bool(r['first_gain']) for r in rows),
                completed_improvements=sum(bool(r['first_gain']) and r['status'] == 'optimal' for r in rows),
                unknown=sum(r['status'] == 'unknown' for r in rows),
                all_met=sum('0' not in r['flags'] for r in rows), **totals)


def run(directory, limit, *, verify_only=False, strategies=False):
    if type(limit) is not int or limit < 1:
        raise ValueError('review limit must be positive')
    if not verify_only:
        directory.mkdir(parents=True, exist_ok=False)
    rows = []
    tied_plans = []
    arms = STRATEGIES if strategies else MODES
    grid = cases((901, 1001)) if strategies else cases()
    for index, (seed, profile, spec) in enumerate(grid):
        # Rotate within each profile as well as within the same fresh roster.
        offset = (index if profile == 'historical' else seed + index) % len(arms)
        order = arms[offset:] + arms[:offset]
        results = {}
        for position, arm in enumerate(order, 1):
            mode, strategy = ('selective', arm) if strategies else (arm, 'basic')
            path = directory / f'{seed}-{profile}-{arm}.sqlite3'
            if not verify_only:
                measure(path, spec, mode, strategy, limit, position)
            results[arm] = read_case(path, spec, mode, strategy, limit, position)
        rows.extend(compare(seed, profile, spec, results, strategies))
        if strategies:
            difference = compare_tied_plans(seed, profile, results)
            if difference:
                tied_plans.append(difference)
    metrics = directory / 'metrics.csv'
    if verify_only:
        with metrics.open(encoding='utf-8', newline='') as stream:
            saved = csv.DictReader(stream)
            if saved.fieldnames != list(rows[0]) or list(saved) != [{k: str(v) for k, v in r.items()} for r in rows]:
                raise ValueError('metrics differ from verified ledgers')
    else:
        with metrics.open('x', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    label, focus = ('strategy', 'combined') if strategies else ('mode', 'selective')
    selected = [r for r in rows if r[label] == focus]
    summary = dict(review_limit=limit, arms={arm: summarize([r for r in rows if r[label] == arm]) for arm in arms})
    summary[focus + '_by_profile'] = {p: summarize([r for r in selected if r['profile'] == p])
                                      for p in sorted({r['profile'] for r in selected})}
    if strategies:
        summary['different_plans_at_equal_priority'] = tied_plans
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--review-nodes', type=int, default=10000)
    parser.add_argument('--compare-strategies', action='store_true', help='compare four selective strategies on new rosters')
    parser.add_argument('--verify-only', action='store_true', help='check all saved ledgers and the CSV without writing')
    args = parser.parse_args()
    try:
        result = run(args.directory, args.review_nodes, verify_only=args.verify_only, strategies=args.compare_strategies)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
