"""Exhaust five-seat positions on one motion under six SQLite voting layouts."""
import argparse
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import sqlite3

from open_roundtable.core import Kernel
from open_roundtable.decisions import decision_report


MOTION = 'Adopt the synthetic proposal.'
LAYOUTS = {
    'flat': ('A', 'B', 'C', 'D', 'E'),
    'pair': (('A', 'B'), 'C', 'D', 'E'),
    'trio': (('A', 'B', 'C'), 'D', 'E'),
    'quartet': (('A', 'B', 'C', 'D'), 'E'),
    'two_pairs': (('A', 'B'), ('C', 'D'), 'E'),
    'nested': ((('A', 'B'), 'C'), 'D', 'E'),
}


def predicted(layout, bits):
    """Independent arithmetic from the thresholds, without inspecting the tree."""
    a, b, c, d, e = map(int, bits)
    ready, enough = {
        'flat': (True, a + b + c + d + e >= 3),
        'pair': (a and b, c + d + e >= 2),
        'trio': (a + b + c >= 2, d or e),
        'quartet': (a + b + c + d >= 3, e),
        'two_pairs': (a and b and c and d, True),
        'nested': (a and b and c, d or e),
    }[layout]
    if not ready:
        return 'awaiting_settlement'
    return 'accepted' if enough else 'insufficient_support'


def _size(group):
    return 1 if isinstance(group, str) else sum(_size(item) for item in group)


def _prepare(kernel, topic, group, positions):
    children = {}
    votes = {}
    for index, seat in enumerate(group):
        if isinstance(seat, str):
            kernel.join(topic, seat, kind='expert')
            votes[seat] = positions[seat]
        else:
            panel = f'panel-{index}'
            child = kernel.delegate(topic, panel, 'Synthetic child', _size(seat))
            children[panel] = _prepare(kernel, child, seat, positions)
    kernel.start(topic)
    for seat, supports in votes.items():
        body = json.dumps(dict(synthetic=True, supports=supports))
        if not kernel.post(topic, seat, body):
            raise ValueError('missing synthetic position')
    version = kernel.propose(topic, MOTION, previous_version=0)
    return topic, version, votes, children


def _vote(kernel, table):
    topic, version, votes, children = table
    for panel, child in children.items():
        if _vote(kernel, child):
            kernel.settle(child[0])
            votes[panel] = True
    if not children.keys() <= votes.keys():
        return False
    # Dissent is recorded first. Closure can leave later supporters uncast.
    for seat, supports in sorted(votes.items(), key=lambda item: item[1]):
        kernel.vote(topic, seat, supports, version=version)
        if kernel.get(topic)['state'] == 'RESOLVED':
            return True
    return False


def trial(layout, bits, database=None):
    if layout not in LAYOUTS or len(bits) != 5 or set(bits) - set('01'):
        raise ValueError('choose a layout and five binary positions in order A through E')
    positions = {name: bit == '1' for name, bit in zip('ABCDE', bits, strict=True)}
    if database is not None:
        database.touch(exist_ok=False)
    with closing(Kernel(database if database is not None else ':memory:')) as kernel:
        root = kernel.create('Synthetic ballot experiment', credits=5)
        table = _prepare(kernel, root, LAYOUTS[layout], positions)
        _vote(kernel, table)
        report = decision_report(kernel.db, root)
    status = report['root']['status']
    account = report['account']
    leaves = report['leaf_ballots']
    if (status != predicted(layout, bits) or leaves is None or leaves['seats'] != 5
            or leaves['yes'] > bits.count('1') or leaves['no'] > bits.count('0')
            or any(account[k] != 5 for k in ('work_messages', 'work_credits', 'accounted_credits'))
            or (status == 'accepted' and (leaves['yes'] < 3 or bits.count('1') < 3))):
        raise ValueError(f'ballot experiment mismatch for {layout}/{bits}')
    return report


def enumerate_votes():
    results = {}
    for layout in LAYOUTS:
        approvals = set()
        counts = dict(accepted=0, awaiting_settlement=0, insufficient_support=0,
                      flat_pass_blocked=0, flat_pass_short=0, work_credits=0)
        for values in product('01', repeat=5):
            bits = ''.join(values)
            report = trial(layout, bits)
            status = report['root']['status']
            if status == 'accepted':
                approvals.add(bits)
            counts[status] += 1
            counts['work_credits'] += report['account']['work_credits']
            if bits.count('1') >= 3 and status != 'accepted':
                counts['flat_pass_blocked' if status == 'awaiting_settlement' else 'flat_pass_short'] += 1
        # Each seat has 16 assignments of the other four positions. Count
        # those where switching just this position changes the root outcome.
        counts['pivotal_assignments'] = {}
        for i, seat in enumerate('ABCDE'):
            changes = 0
            for rest in product('01', repeat=4):
                prefix, suffix = ''.join(rest[:i]), ''.join(rest[i:])
                changes += ((prefix + '0' + suffix in approvals) != (prefix + '1' + suffix in approvals))
            counts['pivotal_assignments'][seat] = changes
        results[layout] = counts
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layout', choices=LAYOUTS)
    parser.add_argument('--positions', help='five binary positions A through E, e.g. 11100')
    parser.add_argument('--db', type=Path, help='new database for a single case')
    args = parser.parse_args()
    try:
        if args.layout is None and args.positions is None and args.db is None:
            result = enumerate_votes()
        elif args.layout is not None and args.positions is not None:
            result = trial(args.layout, args.positions, args.db)
        else:
            parser.error('supply both --layout and --positions for a single case')
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
