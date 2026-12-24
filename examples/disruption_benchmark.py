"""Compare two local draft budgets against the same saved priority decision."""
import argparse
import csv
import json
import math
from pathlib import Path
import sqlite3
from time import perf_counter

from examples.priority_benchmark import cases
from examples.priority_review import review
from examples.reduce_disruption import build_draft, effects
from examples.verify_priority_review import verify


LIMITS = (200, 10000)


def paired_rows(seed, profile, spec, decision):
    if (decision['mode'], decision['strategy'], decision['review_limit']) != ('selective', 'combined', 10000):
        raise ValueError('unexpected source decision settings')
    original = spec['shifts']
    before = effects(original, decision['schedule'])
    common = dict(seed=seed, profile=profile, shifts=len(original), source_status=decision['status'],
                  source_credits=decision['account']['work_credits'],
                  flags=''.join('1' if f else '0' for f in decision['criteria_met']))
    previous = decision['schedule']
    for limit in LIMITS:
        if decision['status'] == 'unknown':
            after, chosen, checks, finished, seconds = before, previous, 0, 'skipped', 0.0
        else:
            start = perf_counter()
            result = build_draft(decision, spec, limit)
            seconds = perf_counter() - start
            chosen = result['schedule']
            after, checks, finished = result['after'], result['checks'], result['search_status']
            if (result['new_work_credits'] or result['criteria_met'] != decision['criteria_met']
                    or result['before'] != before or not 0 <= checks <= limit
                    or any(abs(a['start'] - o['start']) > abs(b['start'] - o['start'])
                           for a, b, o in zip(chosen, previous, original, strict=True))):
                raise ValueError('draft comparison failed')
        previous = chosen
        yield dict(**common, limit=limit, checks=checks, search_status=finished,
                   changes_before=before['changed_shifts'], changes_after=after['changed_shifts'],
                   hours_before=before['total_start_displacement_hours'], hours_after=after['total_start_displacement_hours'],
                   worst_before=before['max_start_displacement_hours'], worst_after=after['max_start_displacement_hours'],
                   starts=' '.join(str(s['start']) for s in chosen), seconds=seconds)


def summarize(rows):
    return dict(cases=len(rows), skipped=sum(r['search_status'] == 'skipped' for r in rows),
                cutoff=sum(r['search_status'] == 'limit_reached' for r in rows),
                improved=sum(r['hours_after'] < r['hours_before'] for r in rows),
                fewer_changes=sum(r['changes_after'] < r['changes_before'] for r in rows),
                smaller_worst=sum(r['worst_after'] < r['worst_before'] for r in rows),
                **{k: sum(r[k] for r in rows) for k in ('changes_before', 'changes_after', 'hours_before',
                                                       'hours_after', 'checks', 'source_credits', 'seconds')})


def run(directory, *, verify_only=False):
    if not verify_only:
        directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for seed, profile, spec in cases((1101, 1201)):
        path = directory / f'{seed}-{profile}.sqlite3'
        if not verify_only:
            review(spec, path)
        decision = verify(path, expected_input=spec)
        rows.extend(paired_rows(seed, profile, spec, decision))
    metrics = directory / 'metrics.csv'
    if verify_only:
        with metrics.open(encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(rows[0]):
                raise ValueError('invalid draft metrics header')
            for row, saved in zip(rows, reader, strict=True):
                seconds = float(saved['seconds'] or 'nan')
                if not math.isfinite(seconds) or seconds < 0:
                    raise ValueError('invalid recorded draft time')
                # Runtime is observational. Recompute every other column.
                row['seconds'] = seconds
                if saved != {k: str(v) for k, v in row.items()}:
                    raise ValueError('draft metrics differ from replay')
    else:
        with metrics.open('x', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return {limit: summarize([r for r in rows if r['limit'] == limit]) for limit in LIMITS}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--verify-only', action='store_true', help='replay the ledgers and drafts without writing')
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.directory, verify_only=args.verify_only), indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
