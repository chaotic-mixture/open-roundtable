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
from examples.priority_review import MODES, review
from examples.verify_priority_review import verify


def cases():
    def keep(shift):
        return dict(shift=shift, field='delta', min=0, max=0)

    for first in (501, 701, 801):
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


def measure(path, spec, mode, limit, position):
    start = perf_counter()
    review(spec, path, mode=mode, review_nodes=limit)
    seconds = perf_counter() - start
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE benchmark_timing (position INTEGER, seconds REAL)')
        db.execute('INSERT INTO benchmark_timing VALUES (?,?)', (position, seconds))


def read_case(path, spec, mode, limit, position):
    result = verify(path, expected_input=spec)
    if result['mode'] != mode or result['review_limit'] != limit:
        raise ValueError(f'{path.name}: wrong mode or review limit')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        timing = db.execute('SELECT position, seconds FROM benchmark_timing').fetchall()
    if (len(timing) != 1 or timing[0][0] != position or type(timing[0][1]) is not float
            or not math.isfinite(timing[0][1]) or timing[0][1] < 0):
        raise ValueError(f'{path.name}: invalid benchmark timing')
    result.update(position=position, seconds=timing[0][1])
    return result


def compare(seed, profile, spec, results):
    baseline = results['ranked']
    reference = results['direct']
    for mode, item in results.items():
        if (item['initial_criteria_met'] != baseline['criteria_met']
                or item['initial_changed_shifts'] != baseline['changed_shifts']
                or item['criteria_met'] < baseline['criteria_met']):
            raise ValueError(f'{seed}/{profile}: inconsistent baseline or priority loss')
        if mode != 'ranked' and any(item[key] != reference[key] for key in
                                    ('schedule', 'status', 'criteria_met', 'optimal_prefix', 'state')):
            raise ValueError(f'{seed}/{profile}: panel outcomes differ')
        account = item['account']
        expected = 1 if item['route'] in ('ranked', 'bound_attained') else 3
        if (account['accounted_credits'] != 3 or account['work_credits'] != expected
                or account['work_messages'] != expected or item['review_nodes'] > item['review_limit']):
            raise ValueError(f'{seed}/{profile}: invalid cost or budget')
        flags = item['criteria_met']
        gains = [i for i, (before, after) in enumerate(zip(baseline['criteria_met'], flags, strict=True), 1)
                 if before != after]
        yield dict(seed=seed, profile=profile, shifts=len(spec['shifts']), mode=mode, position=item['position'],
                   route=item['route'], status=item['status'], state=item['state'],
                   flags=''.join('1' if flag else '0' for flag in flags), optimal_prefix=item['optimal_prefix'],
                   first_gain=gains[0] if gains else 0, changed_shifts=item['changed_shifts'],
                   extra_changes=item['changed_shifts'] - baseline['changed_shifts'],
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


def run(directory, limit, *, verify_only=False):
    if type(limit) is not int or limit < 1:
        raise ValueError('review limit must be positive')
    if not verify_only:
        directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for index, (seed, profile, spec) in enumerate(cases()):
        # Rotate within each profile as well as within the same fresh roster.
        offset = (index if profile == 'historical' else seed + index) % len(MODES)
        order = MODES[offset:] + MODES[:offset]
        results = {}
        for position, mode in enumerate(order, 1):
            path = directory / f'{seed}-{profile}-{mode}.sqlite3'
            if not verify_only:
                measure(path, spec, mode, limit, position)
            results[mode] = read_case(path, spec, mode, limit, position)
        rows.extend(compare(seed, profile, spec, results))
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
    selective = [r for r in rows if r['mode'] == 'selective']
    return dict(review_limit=limit,
                arms={mode: summarize([r for r in rows if r['mode'] == mode]) for mode in MODES},
                selective_by_profile={p: summarize([r for r in selective if r['profile'] == p])
                                      for p in sorted({r['profile'] for r in selective})})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--review-nodes', type=int, default=10000)
    parser.add_argument('--verify-only', action='store_true', help='check all saved ledgers and the CSV without writing')
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.directory, args.review_nodes, verify_only=args.verify_only), indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
